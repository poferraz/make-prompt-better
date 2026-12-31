#!/usr/bin/env python3
"""Zero-API-cost acumen-inspired 3-split skill evaluation, path guard, and grader."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import blind_stats_engine  # noqa: E402

SPLITS = ('train', 'valid', 'sealed-test')
STRATA = (
    'A_vibecoder',
    'B_deanchored_brainstorm',
    'C_biased_decision',
    'D_context_skill_comp',
    'E_lrm_security_slop',
)
INVALID_REASONS = frozenset({'provider_exhausted', 'sandbox_blocked', 'connection_error'})
BLOCKED_API_KEY_VARS = (
    'OLLAMA_API_KEY',
    'OPENAI_API_KEY',
    'ANTHROPIC_API_KEY',
    'GEMINI_API_KEY',
)
FORBIDDEN_IMPROVER_TOKENS = ('valid.json', 'sealed-test.json', 'frozen.json', '/valid/', '/sealed-test/')

_FENCE_RE = re.compile(r'^\s*```[^\n]*\n(?P<body>.*?)\n?\s*```\s*$', re.S)
_HEADER_LINE_RE = re.compile(r'^\s*#+\s')
_LABEL_RE = re.compile(
    r'^(?:the\s+)?(?:final\s+)?answer(?:\s+is)?\s*[:=]\s*|^(?:the\s+)?(?:final\s+)?answer\s+is\s+',
    re.I,
)
_WRAPPERS = ('**', '__', '`', '*', '_')


@dataclass(frozen=True)
class Grade:
    task_id: str
    family_id: str
    stratum: str
    success: bool
    reason: str
    valid: bool
    requirement_preserved: bool
    cliche_hits: int
    skill_loaded: bool | None
    detail: str = ''


def build_zero_cost_child_env(base_env: dict[str, str] | None = None) -> dict[str, str]:
    """Strip metered LLM API keys from subprocess environments."""
    env = dict(os.environ if base_env is None else base_env)
    for var in BLOCKED_API_KEY_VARS:
        env.pop(var, None)
    env['MPB_ZERO_API_COST'] = '1'
    return env


def assert_zero_api_cost_mode(endpoint: str = '') -> None:
    """Reject any external HTTP/HTTPS LLM endpoint configuration."""
    if endpoint and endpoint.strip():
        raise ValueError(f'Paid/remote LLM endpoints are prohibited in zero-cost mode: {endpoint!r}')


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def _loosen(text: str) -> str:
    out = text.strip()
    fenced = _FENCE_RE.match(out)
    if fenced:
        out = fenced.group('body').strip()
    lines = [ln for ln in out.splitlines() if ln.strip()]
    body = [ln for ln in lines if not _HEADER_LINE_RE.match(ln)] or lines
    if len(body) == 1:
        out = body[0].strip()
    out = _LABEL_RE.sub('', out).strip()
    while True:
        before = out
        out = out.rstrip('.').strip()
        for pair in _WRAPPERS:
            if len(out) > 2 * len(pair) and out.startswith(pair) and out.endswith(pair):
                out = out[len(pair):-len(pair)].strip()
        if len(out) >= 2 and out[0] == out[-1] and out[0] in '"\'':
            out = out[1:-1].strip()
        if out == before:
            break
    return out


def validate_task(task: dict[str, Any], expected_split: str | None = None) -> None:
    required = {
        'id', 'family_id', 'split', 'stratum', 'prompt', 'strong_direct',
        'expected_format', 'required_markers', 'oracle_control', 'defective_controls',
    }
    missing = required - set(task.keys())
    if missing:
        raise ValueError(f'Task missing required keys: {sorted(missing)}')
    if task['split'] not in SPLITS:
        raise ValueError(f"Invalid split {task['split']!r} in task {task['id']}")
    if expected_split and task['split'] != expected_split:
        raise ValueError(f"Task {task['id']} split {task['split']!r} != {expected_split!r}")
    if task['stratum'] not in STRATA:
        raise ValueError(f"Invalid stratum {task['stratum']!r} in task {task['id']}")
    if not isinstance(task['required_markers'], list) or not task['required_markers']:
        raise ValueError(f"Task {task['id']} must define non-empty required_markers")
    if not isinstance(task['defective_controls'], list) or not task['defective_controls']:
        raise ValueError(f"Task {task['id']} must define defective_controls")
    if task['expected_format'] not in ('exact_match', 'json_keys', 'rubric_constraints'):
        raise ValueError(f"Invalid expected_format in task {task['id']}")


def load_split(eval_dir: Path, split: str) -> list[dict[str, Any]]:
    if split not in SPLITS:
        raise ValueError(f'Unknown split: {split}')
    path = eval_dir / f'{split}.json'
    payload = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(payload, dict) or not isinstance(payload.get('tasks'), list):
        raise ValueError(f'Split file must contain a JSON object with a "tasks" list: {path}')
    for task in payload['tasks']:
        validate_task(task, expected_split=split)
    return payload['tasks']


def enforce_improver_path_guard(target: str) -> None:
    """Block improver access to held-out validation, sealed test, or freeze manifests."""
    normalized = target.replace('\\', '/')
    if any(token in normalized for token in FORBIDDEN_IMPROVER_TOKENS):
        raise PermissionError(f'Improver path guard blocked access to held-out path: {target}')
    stem = Path(normalized).name
    if stem in {'valid.json', 'sealed-test.json', 'frozen.json'}:
        raise PermissionError(f'Improver path guard blocked held-out file: {stem}')


def stage_train_only_workspace(eval_dir: Path, dest_dir: Path) -> Path:
    """Copy ONLY train.json into an isolated directory for skill refinement."""
    if dest_dir.exists():
        shutil.rmtree(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    src = eval_dir / 'train.json'
    if not src.is_file():
        raise FileNotFoundError(f'Missing train split: {src}')
    target = dest_dir / 'train.json'
    shutil.copyfile(src, target)
    return target


def _count_cliches(text: str, cliches: list[str]) -> int:
    lowered = text.lower()
    return sum(1 for phrase in cliches if phrase.lower() in lowered)


def grade_response(
    task: dict[str, Any],
    answer: str | None,
    *,
    meta_reason: str | None = None,
    skill_loaded: bool | None = None,
) -> Grade:
    """Grade one response using the acumen outcome taxonomy without mutating passes."""
    base = dict(
        task_id=task['id'],
        family_id=task['family_id'],
        stratum=task['stratum'],
        skill_loaded=skill_loaded,
    )
    if meta_reason in INVALID_REASONS:
        return Grade(success=False, reason=meta_reason, valid=False,
                     requirement_preserved=False, cliche_hits=0, detail='harness failure', **base)
    if answer is None or not answer.strip():
        return Grade(success=False, reason='no_answer_file', valid=True,
                     requirement_preserved=False, cliche_hits=0, detail='empty answer', **base)

    text = answer.strip()
    missing_markers = [
        marker for marker in task['required_markers']
        if not re.search(marker, text, re.I)
    ]
    cliche_hits = _count_cliches(text, task.get('banned_cliches', []))
    cliche_limit = int(task.get('max_cliche_hits', 1))

    if task['expected_format'] == 'exact_match':
        expected = str(task.get('expected_answer', '')).strip()
        if text == expected:
            return Grade(success=True, reason='ok', valid=True,
                         requirement_preserved=True, cliche_hits=cliche_hits, **base)
        if _loosen(text) == _loosen(expected):
            return Grade(success=False, reason='format_error', valid=True,
                         requirement_preserved=not missing_markers, cliche_hits=cliche_hits,
                         detail='matched only after stripping formatting noise', **base)
        if missing_markers:
            return Grade(success=False, reason='requirement_dropped', valid=True,
                         requirement_preserved=False, cliche_hits=cliche_hits,
                         detail=f'missing={missing_markers}', **base)
        return Grade(success=False, reason='wrong_answer', valid=True,
                     requirement_preserved=True, cliche_hits=cliche_hits,
                     detail='exact mismatch', **base)

    if task['expected_format'] == 'json_keys':
        required_keys = set(task.get('required_json_keys', []))
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict) and required_keys <= set(parsed.keys()):
                if missing_markers:
                    return Grade(success=False, reason='requirement_dropped', valid=True,
                                 requirement_preserved=False, cliche_hits=cliche_hits,
                                 detail=f'missing={missing_markers}', **base)
                return Grade(success=True, reason='ok', valid=True,
                             requirement_preserved=True, cliche_hits=cliche_hits, **base)
            return Grade(success=False, reason='wrong_answer', valid=True,
                         requirement_preserved=not missing_markers, cliche_hits=cliche_hits,
                         detail='missing json keys or non-object', **base)
        except json.JSONDecodeError:
            fenced = _FENCE_RE.match(text)
            if fenced:
                try:
                    parsed = json.loads(fenced.group('body').strip())
                    if isinstance(parsed, dict) and required_keys <= set(parsed.keys()):
                        return Grade(success=False, reason='format_error', valid=True,
                                     requirement_preserved=not missing_markers,
                                     cliche_hits=cliche_hits,
                                     detail='json wrapped in markdown fence', **base)
                except json.JSONDecodeError:
                    pass
            return Grade(success=False, reason='format_error', valid=True,
                         requirement_preserved=not missing_markers, cliche_hits=cliche_hits,
                         detail='invalid json output', **base)

    if missing_markers:
        return Grade(success=False, reason='requirement_dropped', valid=True,
                     requirement_preserved=False, cliche_hits=cliche_hits,
                     detail=f'missing={missing_markers}', **base)

    if task.get('banned_cliches') and cliche_hits > cliche_limit:
        return Grade(success=False, reason='lexical_collapse', valid=True,
                     requirement_preserved=True, cliche_hits=cliche_hits,
                     detail=f'cliche_hits={cliche_hits} > {cliche_limit}', **base)

    min_mechs = int(task.get('min_distinct_mechanisms', 0))
    if min_mechs > 0:
        mech_markers = re.findall(r'\[(?:M|MECH|IDEA)\d+\]', text, re.I)
        if len({m.upper() for m in mech_markers}) < min_mechs:
            return Grade(success=False, reason='lexical_collapse', valid=True,
                         requirement_preserved=True, cliche_hits=cliche_hits,
                         detail=f'distinct_mechanisms<{min_mechs}', **base)

    if meta_reason in ('budget', 'max_turns'):
        return Grade(success=True, reason='ok', valid=True,
                     requirement_preserved=True, cliche_hits=cliche_hits,
                     detail=f'solved despite {meta_reason}', **base)

    return Grade(success=True, reason='ok', valid=True,
                 requirement_preserved=True, cliche_hits=cliche_hits, **base)


def calibrate_and_freeze(eval_dir: Path, splits: tuple[str, ...] = SPLITS) -> dict[str, Any]:
    """Verify oracle pass and defective fail controls across all splits and write frozen.json."""
    hashes: dict[str, str] = {}
    oracle_passed = 0
    defective_passed = 0
    for split in splits:
        split_path = eval_dir / f'{split}.json'
        tasks = load_split(eval_dir, split)
        for task in tasks:
            oracle = task['oracle_control']
            og = grade_response(task, oracle.get('answer'), skill_loaded=oracle.get('skill_loaded'))
            if not og.success or og.reason != 'ok':
                raise ValueError(f"Oracle control failed on {task['id']}: {og}")
            oracle_passed += 1
            for ctrl in task['defective_controls']:
                dg = grade_response(
                    task, ctrl.get('answer'),
                    meta_reason=ctrl.get('meta_reason'),
                    skill_loaded=ctrl.get('skill_loaded'),
                )
                if dg.success or dg.reason != ctrl['expected_reason']:
                    raise ValueError(
                        f"Defective control {ctrl['name']} on {task['id']} "
                        f"got ({dg.success}, {dg.reason}), want (False, {ctrl['expected_reason']})"
                    )
                defective_passed += 1
        hashes[split] = sha256_file(split_path)
    manifest = {
        'schema_version': 1,
        'splits': hashes,
        'oracle_controls_passed': oracle_passed,
        'defective_controls_passed': defective_passed,
    }
    (eval_dir / 'frozen.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def verify_frozen_integrity(eval_dir: Path) -> dict[str, Any]:
    manifest = json.loads((eval_dir / 'frozen.json').read_text(encoding='utf-8'))
    for split, expected in manifest['splits'].items():
        actual = sha256_file(eval_dir / f'{split}.json')
        if actual != expected:
            raise ValueError(f'Frozen split integrity mismatch for {split}: {actual} != {expected}')
    return manifest


def summarize_paired_results(records: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Summarize paired arm records using blind_stats_engine with family_id clustering."""
    summary = blind_stats_engine.compute_stratified_benchmark_summary(records, seed=seed)
    fam_mean, fam_lo, fam_hi = blind_stats_engine.cluster_bootstrap_mean_ci(
        records, cluster_key='family_id', seed=seed
    )
    summary['family_cluster_bootstrap'] = {'mean': fam_mean, 'ci_low': fam_lo, 'ci_high': fam_hi}
    return summary


def summarize_grades(grades: list[Grade]) -> dict[str, Any]:
    valid_grades = [g for g in grades if g.valid]
    n = len(valid_grades)
    reasons: dict[str, int] = {}
    for g in grades:
        reasons[g.reason] = reasons.get(g.reason, 0) + 1
    skill_obs = [g.skill_loaded for g in valid_grades if g.skill_loaded is not None]
    by_stratum: dict[str, dict[str, Any]] = {}
    for stratum in sorted({g.stratum for g in valid_grades}):
        sg = [g for g in valid_grades if g.stratum == stratum]
        by_stratum[stratum] = {
            'n': len(sg),
            'ok_rate': round(sum(1 for g in sg if g.success) / len(sg), 4),
            'req_preserve_rate': round(sum(1 for g in sg if g.requirement_preserved) / len(sg), 4),
            'lexical_collapse_count': sum(1 for g in sg if g.reason == 'lexical_collapse'),
        }
    return {
        'total_graded': len(grades),
        'valid_count': n,
        'invalid_excluded_count': len(grades) - n,
        'ok_rate': round(sum(1 for g in valid_grades if g.success) / n, 4) if n else 0.0,
        'req_preserve_rate': round(
            sum(1 for g in valid_grades if g.requirement_preserved) / n, 4
        ) if n else 0.0,
        'skill_loading_rate': round(sum(1 for s in skill_obs if s) / len(skill_obs), 4)
        if skill_obs else None,
        'reason_counts': reasons,
        'by_stratum': by_stratum,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('freeze', 'verify-frozen', 'stage-train'))
    parser.add_argument('--eval-dir', type=Path, required=True)
    parser.add_argument('--dest-dir', type=Path)
    args = parser.parse_args(argv)
    assert_zero_api_cost_mode()
    if args.command == 'freeze':
        manifest = calibrate_and_freeze(args.eval_dir)
        print(json.dumps(manifest, indent=2))
        return 0
    if args.command == 'verify-frozen':
        manifest = verify_frozen_integrity(args.eval_dir)
        print(json.dumps(manifest, indent=2))
        return 0
    if not args.dest_dir:
        parser.error('--dest-dir is required for stage-train')
    target = stage_train_only_workspace(args.eval_dir, args.dest_dir)
    print(json.dumps({'staged': str(target)}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
