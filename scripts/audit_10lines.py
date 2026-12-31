#!/usr/bin/env python3
"""Slice, record, and verify contiguous 10-line sequential code review windows."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER_REL = PurePosixPath('.private/audits/10-line-review-ledger.json')
SCHEMA_VERSION = 1
WINDOW_SIZE = 10
MAX_FILE_BYTES = 2 * 1024 * 1024
SHA256_RE = re.compile(r'^[0-9a-f]{64}$')
ISO8601_UTC_RE = re.compile(
    r'^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:[Zz]|[+-]\d{2}:\d{2})$'
)
MANDATORY_CHECKS: tuple[str, ...] = (
    'boundary_conditions',
    'error_propagation',
    'path_symlink_safety',
    'injection_handling',
    'regex_safety',
    'test_coverage',
)
RECORD_REQUIRED_KEYS = frozenset({
    'path',
    'file_sha256',
    'start_line',
    'end_line',
    'window_sha256',
    'reviewer',
    'checks',
    'notes',
})
RECORD_ALLOWED_KEYS = RECORD_REQUIRED_KEYS | {'reviewed_at'}
STORED_WINDOW_KEYS = frozenset({
    'start_line',
    'end_line',
    'window_sha256',
    'reviewer',
    'reviewed_at',
    'checks',
    'notes',
})
STORED_FILE_KEYS = frozenset({
    'path',
    'file_sha256',
    'line_count',
    'window_size',
    'windows',
})


class AuditError(ValueError):
    """Raised when a 10-line slice, record, or verification invariant fails."""


def _normalize_lexical_path(path: Path, base: Path | None = None) -> Path:
    anchor = Path.cwd() if base is None else base
    lexical = path if path.is_absolute() else anchor / path
    if sys.platform == 'darwin':
        for name in ('var', 'tmp'):
            alias, target = Path('/') / name, Path('/private') / name
            if lexical.is_relative_to(alias) and alias.is_symlink():
                if alias.readlink() in (target, Path('private') / name):
                    lexical = target / lexical.relative_to(alias)
                break
    return lexical


def safe_nonsymlink_path(path: Path, base: Path | None = None) -> Path:
    lexical = _normalize_lexical_path(path, base=base)
    for component in (lexical, *lexical.parents):
        if component.is_symlink():
            raise AuditError(f'Symlinked paths are not accepted: {path}')
    absolute = Path(os.path.abspath(lexical))
    for component in (absolute, *absolute.parents):
        if component.is_symlink():
            raise AuditError(f'Symlinked paths are not accepted: {path}')
    return absolute


def validate_repo_root(root: Path) -> Path:
    raw = str(root)
    if not raw or '\x00' in raw or '\\' in raw:
        raise AuditError(f'Invalid repository root path: {root!r}')
    safe_root = safe_nonsymlink_path(root)
    if not safe_root.is_dir():
        raise AuditError(f'Repository root is not a directory: {root}')
    return safe_root


def validate_ledger_path(ledger: Path | None, safe_root: Path) -> Path:
    if ledger is None:
        candidate = safe_root / Path(DEFAULT_LEDGER_REL)
    else:
        raw = str(ledger)
        if not raw or '\x00' in raw or '\\' in raw or '..' in ledger.parts:
            raise AuditError(f'Invalid ledger path: {ledger!r}')
        candidate = ledger if ledger.is_absolute() else safe_root / ledger
    safe_ledger = safe_nonsymlink_path(candidate, base=safe_root)
    if safe_ledger.exists() and safe_ledger.is_dir():
        raise AuditError(f'Ledger path is a directory: {safe_ledger}')
    return safe_ledger


def resolve_target_file(
    safe_root: Path,
    raw_path: str | Path,
    safe_ledger: Path | None = None,
) -> tuple[str, Path]:
    if not isinstance(raw_path, (str, Path)):
        raise AuditError('Target file path must be a string or Path')
    raw_str = str(raw_path)
    if not raw_str or '\x00' in raw_str or '\\' in raw_str:
        raise AuditError(f'Invalid file path: {raw_path!r}')
    path_obj = Path(raw_path)
    if '..' in path_obj.parts:
        raise AuditError(f'Parent directory traversal is prohibited: {raw_path}')
    candidate = safe_nonsymlink_path(path_obj, base=safe_root)
    if not candidate.exists():
        raise AuditError(f'Target file does not exist: {raw_path}')
    if not candidate.is_file():
        raise AuditError(f'Target path is not a regular file: {raw_path}')
    resolved = candidate.resolve(strict=True)
    try:
        rel = resolved.relative_to(safe_root)
    except ValueError as exc:
        raise AuditError(f'Path escapes repository root: {raw_path}') from exc
    if rel.parts[0] == '.git':
        raise AuditError(f'Git metadata files cannot be audited: {rel.as_posix()}')
    if safe_ledger is not None and resolved == Path(
        os.path.abspath(_normalize_lexical_path(safe_ledger, base=safe_root))
    ):
        raise AuditError('Ledger file cannot audit itself')
    return rel.as_posix(), resolved


def slice_file(
    safe_root: Path,
    raw_path: str | Path,
    safe_ledger: Path | None = None,
) -> dict[str, Any]:
    rel_posix, target = resolve_target_file(safe_root, raw_path, safe_ledger=safe_ledger)
    with target.open('rb') as stream:
        raw = stream.read(MAX_FILE_BYTES + 1)
    if len(raw) > MAX_FILE_BYTES:
        raise AuditError(f'File exceeds {MAX_FILE_BYTES} byte limit: {rel_posix}')
    if b'\x00' in raw:
        raise AuditError(f'Binary NUL byte prohibited in audited file: {rel_posix}')
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise AuditError(f'Non-UTF-8 file cannot be audited: {rel_posix}') from exc
    file_sha256 = hashlib.sha256(raw).hexdigest()
    raw_lines = text.splitlines(keepends=True)
    line_count = len(raw_lines)
    if line_count == 0:
        windows: list[dict[str, Any]] = [{
            'window_index': 1,
            'start_line': 0,
            'end_line': 0,
            'window_sha256': file_sha256,
            'lines': [],
        }]
    else:
        windows = []
        for window_index, offset in enumerate(range(0, line_count, WINDOW_SIZE), start=1):
            start_line = offset + 1
            end_line = min(offset + WINDOW_SIZE, line_count)
            chunk = raw_lines[offset:end_line]
            window_sha256 = hashlib.sha256(''.join(chunk).encode('utf-8')).hexdigest()
            lines = [
                {'line': line_no, 'text': line_text.rstrip('\r\n')}
                for line_no, line_text in enumerate(chunk, start=start_line)
            ]
            windows.append({
                'window_index': window_index,
                'start_line': start_line,
                'end_line': end_line,
                'window_sha256': window_sha256,
                'lines': lines,
            })
    return {
        'path': rel_posix,
        'file_sha256': file_sha256,
        'line_count': line_count,
        'window_size': WINDOW_SIZE,
        'windows': windows,
    }


def validate_checks(checks: Any) -> dict[str, bool]:
    if not isinstance(checks, dict):
        raise AuditError('Checks must be a JSON object mapping all 6 mandatory axes to true')
    expected = set(MANDATORY_CHECKS)
    actual = set(checks.keys())
    if actual != expected:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise AuditError(f'Checks mismatch (missing={missing}, extra={extra})')
    for key in MANDATORY_CHECKS:
        val = checks[key]
        if type(val) is not bool or val is not True:
            raise AuditError(f'Check {key!r} must be strictly boolean true')
    return {key: True for key in MANDATORY_CHECKS}


def parse_checks_arg(raw: Any) -> dict[str, bool]:
    if isinstance(raw, dict):
        return validate_checks(raw)
    if not isinstance(raw, str) or not raw.strip():
        raise AuditError('Checks argument must be a non-empty comma list or JSON object')
    stripped = raw.strip()
    if stripped.startswith('{'):
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise AuditError(f'Invalid checks JSON: {exc}') from exc
        return validate_checks(parsed)
    names = [part.strip() for part in stripped.split(',') if part.strip()]
    if len(names) != len(set(names)):
        raise AuditError('Duplicate check names in comma-separated checks argument')
    return validate_checks({name: True for name in names})


def validate_reviewer(value: Any) -> str:
    if not isinstance(value, str):
        raise AuditError('Reviewer must be a non-empty string')
    if '\x00' in value or '\r' in value or '\n' in value:
        raise AuditError('Reviewer cannot contain control or newline characters')
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= 200:
        raise AuditError('Reviewer must be 1..200 non-whitespace characters')
    return cleaned


def validate_notes(value: Any) -> str:
    if not isinstance(value, str):
        raise AuditError('Notes must be a non-empty string')
    if '\x00' in value:
        raise AuditError('Notes cannot contain NUL characters')
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= 4000:
        raise AuditError('Notes must be 1..4000 non-whitespace characters')
    return cleaned


def validate_sha256(value: Any, label: str) -> str:
    if not isinstance(value, str) or not SHA256_RE.fullmatch(value):
        raise AuditError(f'Invalid {label} SHA-256 hex digest: {value!r}')
    return value


def validate_iso8601_utc(value: Any) -> str:
    if not isinstance(value, str) or not ISO8601_UTC_RE.fullmatch(value):
        raise AuditError(f'Invalid ISO-8601 UTC timestamp: {value!r}')
    normalized = value[:-1] + '+00:00' if value.endswith(('Z', 'z')) else value
    try:
        parsed = datetime.datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise AuditError(f'Invalid ISO-8601 calendar timestamp: {value!r}') from exc
    if parsed.tzinfo is None or parsed.utcoffset() != datetime.timedelta(0):
        raise AuditError(f'Timestamp must use UTC (+00:00 or Z): {value!r}')
    return parsed.astimezone(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


def utc_now_iso() -> str:
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    return now.isoformat().replace('+00:00', 'Z')


def load_ledger(safe_ledger: Path, allow_missing: bool) -> dict[str, Any]:
    safe_nonsymlink_path(safe_ledger)
    if not safe_ledger.exists():
        if allow_missing:
            return {'schema_version': SCHEMA_VERSION, 'files': {}}
        raise AuditError(f'Ledger file not found: {safe_ledger}')
    if not safe_ledger.is_file():
        raise AuditError(f'Ledger path is not a regular file: {safe_ledger}')
    with safe_ledger.open('rb') as stream:
        raw = stream.read(MAX_FILE_BYTES * 4 + 1)
    if len(raw) > MAX_FILE_BYTES * 4:
        raise AuditError(f'Ledger file exceeds size limit: {safe_ledger}')
    try:
        payload = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AuditError(f'Invalid ledger JSON in {safe_ledger}: {exc}') from exc
    if (
        not isinstance(payload, dict)
        or set(payload.keys()) != {'schema_version', 'files'}
        or type(payload['schema_version']) is not int
        or payload['schema_version'] != SCHEMA_VERSION
        or not isinstance(payload['files'], dict)
    ):
        raise AuditError('Ledger JSON does not match schema_version 1 structure')
    return payload


def atomic_write_ledger(safe_ledger: Path, ledger: dict[str, Any]) -> None:
    safe_ledger.parent.mkdir(parents=True, exist_ok=True)
    safe_nonsymlink_path(safe_ledger)
    sorted_files: dict[str, Any] = {}
    for rel_path in sorted(ledger['files'].keys()):
        file_entry = dict(ledger['files'][rel_path])
        file_entry['windows'] = sorted(
            file_entry['windows'],
            key=lambda item: (item['start_line'], item['end_line']),
        )
        sorted_files[rel_path] = file_entry
    normalized = {'schema_version': SCHEMA_VERSION, 'files': sorted_files}
    serialized = json.dumps(normalized, indent=2) + '\n'
    fd, tmp_name = tempfile.mkstemp(prefix='.ledger-', suffix='.tmp', dir=safe_ledger.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp_name, safe_ledger)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def _validate_stored_window(raw_window: Any) -> dict[str, Any]:
    if not isinstance(raw_window, dict) or set(raw_window.keys()) != STORED_WINDOW_KEYS:
        raise AuditError('Stored ledger window fields differ from schema')
    start_line = raw_window['start_line']
    end_line = raw_window['end_line']
    if type(start_line) is not int or type(end_line) is not int:
        raise AuditError('Stored ledger window line bounds must be integers')
    return {
        'start_line': start_line,
        'end_line': end_line,
        'window_sha256': validate_sha256(raw_window['window_sha256'], 'window'),
        'reviewer': validate_reviewer(raw_window['reviewer']),
        'reviewed_at': validate_iso8601_utc(raw_window['reviewed_at']),
        'checks': validate_checks(raw_window['checks']),
        'notes': validate_notes(raw_window['notes']),
    }


def record_windows(
    safe_root: Path,
    safe_ledger: Path,
    raw_records: Sequence[Any],
) -> dict[str, Any]:
    if not isinstance(raw_records, Sequence) or isinstance(raw_records, (str, bytes)):
        raise AuditError('Batch records must be a non-empty list of window objects')
    if not raw_records:
        raise AuditError('At least one window record is required')
    ledger = load_ledger(safe_ledger, allow_missing=True)
    sliced_cache: dict[str, dict[str, Any]] = {}
    staged_by_file: dict[str, dict[tuple[int, int], dict[str, Any]]] = {}
    seen_batch_keys: set[tuple[str, int, int]] = set()

    for raw in raw_records:
        if not isinstance(raw, dict):
            raise AuditError('Each window record must be a JSON object')
        keys = set(raw.keys())
        if not RECORD_REQUIRED_KEYS <= keys or not keys <= RECORD_ALLOWED_KEYS:
            raise AuditError(f'Record keys invalid: {sorted(keys)}')
        start_line = raw['start_line']
        end_line = raw['end_line']
        if type(start_line) is not int or type(end_line) is not int:
            raise AuditError('start_line and end_line must be integers')
        file_sha256 = validate_sha256(raw['file_sha256'], 'file')
        window_sha256 = validate_sha256(raw['window_sha256'], 'window')
        reviewer = validate_reviewer(raw['reviewer'])
        checks = parse_checks_arg(raw['checks'])
        notes = validate_notes(raw['notes'])
        reviewed_at_raw = raw.get('reviewed_at')
        reviewed_at = (
            utc_now_iso() if reviewed_at_raw is None else validate_iso8601_utc(reviewed_at_raw)
        )

        rel_posix, _ = resolve_target_file(safe_root, raw['path'], safe_ledger=safe_ledger)
        if rel_posix not in sliced_cache:
            sliced_cache[rel_posix] = slice_file(safe_root, rel_posix, safe_ledger=safe_ledger)
        sliced = sliced_cache[rel_posix]
        if file_sha256 != sliced['file_sha256']:
            raise AuditError(
                f'Stale file_sha256 for {rel_posix}: expected {sliced["file_sha256"]}, '
                f'got {file_sha256}'
            )
        canonical_map = {(w['start_line'], w['end_line']): w for w in sliced['windows']}
        bounds = (start_line, end_line)
        if bounds not in canonical_map:
            raise AuditError(
                f'Non-canonical 10-line window L{start_line}-L{end_line} for {rel_posix}'
            )
        canonical_window = canonical_map[bounds]
        if window_sha256 != canonical_window['window_sha256']:
            raise AuditError(
                f'Stale window_sha256 for {rel_posix} L{start_line}-L{end_line}: '
                f'expected {canonical_window["window_sha256"]}, got {window_sha256}'
            )
        batch_key = (rel_posix, start_line, end_line)
        if batch_key in seen_batch_keys:
            raise AuditError(
                f'Duplicate window record in batch: {rel_posix} L{start_line}-L{end_line}'
            )
        seen_batch_keys.add(batch_key)
        staged_by_file.setdefault(rel_posix, {})[bounds] = {
            'start_line': start_line,
            'end_line': end_line,
            'window_sha256': window_sha256,
            'reviewer': reviewer,
            'reviewed_at': reviewed_at,
            'checks': checks,
            'notes': notes,
        }

    for rel_posix, new_windows in staged_by_file.items():
        sliced = sliced_cache[rel_posix]
        canonical_map = {(w['start_line'], w['end_line']): w for w in sliced['windows']}
        merged: dict[tuple[int, int], dict[str, Any]] = {}
        existing = ledger['files'].get(rel_posix)
        if isinstance(existing, dict) and isinstance(existing.get('windows'), list):
            for stored in existing['windows']:
                try:
                    valid_stored = _validate_stored_window(stored)
                except AuditError:
                    continue
                bounds = (valid_stored['start_line'], valid_stored['end_line'])
                cw = canonical_map.get(bounds)
                if cw is not None and valid_stored['window_sha256'] == cw['window_sha256']:
                    merged[bounds] = valid_stored
        merged.update(new_windows)
        ledger['files'][rel_posix] = {
            'path': rel_posix,
            'file_sha256': sliced['file_sha256'],
            'line_count': sliced['line_count'],
            'window_size': WINDOW_SIZE,
            'windows': list(merged.values()),
        }

    atomic_write_ledger(safe_ledger, ledger)
    return {
        'status': 'recorded',
        'recorded_window_count': len(seen_batch_keys),
        'updated_files': sorted(staged_by_file.keys()),
    }


def _verify_single_file(
    safe_root: Path,
    safe_ledger: Path,
    ledger_files: dict[str, Any],
    raw_path: str | Path,
) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        sliced = slice_file(safe_root, raw_path, safe_ledger=safe_ledger)
    except AuditError as exc:
        return None, [f'{raw_path}: {exc}']

    rel_posix = sliced['path']
    entry = ledger_files.get(rel_posix)
    if entry is None:
        return None, [f'{rel_posix}: missing from review ledger']
    if not isinstance(entry, dict) or set(entry.keys()) != STORED_FILE_KEYS:
        return None, [f'{rel_posix}: malformed ledger file entry schema']
    if (
        entry['path'] != rel_posix
        or entry['file_sha256'] != sliced['file_sha256']
        or type(entry['line_count']) is not int
        or entry['line_count'] != sliced['line_count']
        or type(entry['window_size']) is not int
        or entry['window_size'] != WINDOW_SIZE
        or not isinstance(entry['windows'], list)
    ):
        return None, [f'{rel_posix}: stale or mismatched file metadata in ledger']

    recorded_by_bounds: dict[tuple[int, int], dict[str, Any]] = {}
    errors: list[str] = []
    for raw_window in entry['windows']:
        try:
            valid_window = _validate_stored_window(raw_window)
        except AuditError as exc:
            errors.append(f'{rel_posix}: {exc}')
            continue
        bounds = (valid_window['start_line'], valid_window['end_line'])
        if bounds in recorded_by_bounds:
            errors.append(f'{rel_posix}: duplicate window L{bounds[0]}-L{bounds[1]} in ledger')
        else:
            recorded_by_bounds[bounds] = valid_window

    for cw in sliced['windows']:
        bounds = (cw['start_line'], cw['end_line'])
        rw = recorded_by_bounds.get(bounds)
        if rw is None:
            errors.append(f'{rel_posix}: missing review window L{bounds[0]}-L{bounds[1]}')
        elif rw['window_sha256'] != cw['window_sha256']:
            errors.append(f'{rel_posix}: stale window_sha256 for L{bounds[0]}-L{bounds[1]}')

    canonical_bounds = {(cw['start_line'], cw['end_line']) for cw in sliced['windows']}
    extra_bounds = sorted(set(recorded_by_bounds.keys()) - canonical_bounds)
    for bounds in extra_bounds:
        errors.append(f'{rel_posix}: unexpected extra window L{bounds[0]}-L{bounds[1]} in ledger')

    if errors:
        return None, errors
    return {
        'path': rel_posix,
        'file_sha256': sliced['file_sha256'],
        'line_count': sliced['line_count'],
        'window_count': len(sliced['windows']),
    }, []


def verify_paths(
    safe_root: Path,
    safe_ledger: Path,
    paths: Sequence[str | Path],
    *,
    require_non_empty: bool = False,
    allow_missing_when_empty: bool = False,
) -> dict[str, Any]:
    if not paths and require_non_empty:
        return {
            'status': 'failed',
            'verified_file_count': 0,
            'verified_window_count': 0,
            'files': [],
            'errors': ['No files provided or discovered for verification'],
        }
    allow_missing = allow_missing_when_empty and len(paths) == 0
    ledger = load_ledger(safe_ledger, allow_missing=allow_missing)
    verified_files: list[dict[str, Any]] = []
    errors: list[str] = []
    total_windows = 0
    seen: set[str] = set()
    for raw_path in paths:
        key = str(raw_path)
        if key in seen:
            continue
        seen.add(key)
        summary, file_errors = _verify_single_file(
            safe_root, safe_ledger, ledger['files'], raw_path
        )
        if file_errors:
            errors.extend(file_errors)
        elif summary is not None:
            verified_files.append(summary)
            total_windows += summary['window_count']
    return {
        'status': 'failed' if errors else 'passed',
        'verified_file_count': len(verified_files),
        'verified_window_count': total_windows,
        'files': verified_files,
        'errors': errors,
    }


def _run_git(safe_root: Path, args: Sequence[str]) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            ['git', *args],
            cwd=safe_root,
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AuditError(f'Git command failed ({args[0]}): {exc}') from exc


def discover_changed_files(
    safe_root: Path,
    base: str | None = None,
    safe_ledger: Path | None = None,
) -> tuple[str, list[str]]:
    inside = _run_git(safe_root, ['rev-parse', '--is-inside-work-tree'])
    if inside.returncode != 0 or inside.stdout.decode('utf-8', errors='replace').strip() != 'true':
        raise AuditError(f'Not inside a git working tree: {safe_root}')

    if base is not None:
        if not isinstance(base, str) or not base.strip() or base.lstrip().startswith('-'):
            raise AuditError(f'Invalid git base revision: {base!r}')
        rev_proc = _run_git(
            safe_root, ['rev-parse', '--verify', '--quiet', f'{base.strip()}^{{commit}}']
        )
        if rev_proc.returncode != 0:
            raise AuditError(f'Invalid git base revision: {base}')
        base_sha = rev_proc.stdout.decode('utf-8').strip()
    else:
        head_proc = _run_git(safe_root, ['rev-parse', '--verify', '--quiet', 'HEAD^{commit}'])
        if head_proc.returncode != 0:
            raise AuditError('Repository HEAD has no commits')
        head_sha = head_proc.stdout.decode('utf-8').strip()
        main_proc = _run_git(
            safe_root, ['rev-parse', '--verify', '--quiet', 'refs/heads/main^{commit}']
        )
        if main_proc.returncode == 0:
            mb_proc = _run_git(safe_root, ['merge-base', 'HEAD', 'refs/heads/main'])
            base_sha = (
                mb_proc.stdout.decode('utf-8').strip() if mb_proc.returncode == 0 else head_sha
            )
        else:
            base_sha = head_sha

    queries: tuple[list[str], ...] = (
        ['diff', '-z', '--name-only', '--diff-filter=ACMRT', base_sha, '--'],
        ['diff', '-z', '--name-only', '--diff-filter=ACMRT', '--cached', '--'],
        ['diff', '-z', '--name-only', '--diff-filter=ACMRT', '--'],
        ['ls-files', '-z', '--others', '--exclude-standard'],
    )
    discovered: set[str] = set()
    for query in queries:
        proc = _run_git(safe_root, query)
        if proc.returncode != 0:
            stderr = proc.stderr.decode('utf-8', errors='replace').strip()
            raise AuditError(f'Git discovery failed (git {" ".join(query)}): {stderr}')
        for raw_item in proc.stdout.split(b'\x00'):
            if not raw_item:
                continue
            try:
                decoded = raw_item.decode('utf-8')
            except UnicodeDecodeError as exc:
                raise AuditError('Non-UTF-8 path discovered in git working tree') from exc
            discovered.add(decoded)

    filtered: list[str] = []
    for rel_path in sorted(discovered):
        parts = PurePosixPath(rel_path).parts
        if not parts or parts[0] in {'.private', '.git'}:
            continue
        lexical = _normalize_lexical_path(Path(rel_path), base=safe_root)
        if not lexical.exists() and not lexical.is_symlink():
            continue
        if (
            not lexical.is_symlink()
            and safe_ledger is not None
            and Path(os.path.abspath(lexical))
            == Path(os.path.abspath(_normalize_lexical_path(safe_ledger, base=safe_root)))
        ):
            continue
        filtered.append(rel_path)
    return base_sha, filtered


def _load_batch_payload(batch_arg: str) -> list[Any]:
    if batch_arg == '-':
        raw_text = sys.stdin.read(MAX_FILE_BYTES * 2 + 1)
        if len(raw_text.encode('utf-8')) > MAX_FILE_BYTES * 2:
            raise AuditError('Batch stdin payload exceeds size limit')
    else:
        batch_path = Path(batch_arg)
        if '\x00' in batch_arg or '\\' in batch_arg or '..' in batch_path.parts:
            raise AuditError(f'Invalid batch file path: {batch_arg!r}')
        safe_batch = safe_nonsymlink_path(batch_path)
        if not safe_batch.is_file():
            raise AuditError(f'Batch file does not exist: {batch_arg}')
        with safe_batch.open('rb') as stream:
            raw_bytes = stream.read(MAX_FILE_BYTES * 2 + 1)
        if len(raw_bytes) > MAX_FILE_BYTES * 2:
            raise AuditError(f'Batch file exceeds size limit: {batch_arg}')
        try:
            raw_text = raw_bytes.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise AuditError(f'Batch file is not valid UTF-8: {batch_arg}') from exc
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AuditError(f'Invalid batch JSON: {exc}') from exc
    if isinstance(payload, dict):
        if set(payload.keys()) != {'records'} or not isinstance(payload['records'], list):
            raise AuditError('Batch JSON object must contain only a "records" array')
        return payload['records']
    if isinstance(payload, list):
        return payload
    raise AuditError('Batch JSON must be a list of records or {"records": [...]}')


def _print_slice_text(sliced_files: Sequence[dict[str, Any]]) -> None:
    for item in sliced_files:
        print(
            f'FILE {item["path"]} '
            f'(lines={item["line_count"]}, file_sha256={item["file_sha256"]})'
        )
        for window in item['windows']:
            bounds = f'L{window["start_line"]}-L{window["end_line"]}'
            print(
                f'  WINDOW {window["window_index"]} [{bounds}] '
                f'window_sha256={window["window_sha256"]}'
            )
            if not window['lines']:
                print('    (empty file)')
            for line in window['lines']:
                print(f'    {line["line"]}: {line["text"]}')


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='Repository root directory')
    parser.add_argument('--ledger', type=Path, default=None, help='Path to 10-line review ledger')
    parser.add_argument('--json', action='store_true', dest='as_json', help='Emit JSON output')

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        '--slice', nargs='+', metavar='PATH', help='Slice file(s) into 10-line blocks'
    )
    mode.add_argument('--record', action='store_true', help='Record one reviewed 10-line window')
    mode.add_argument(
        '--record-batch', metavar='JSON_FILE_OR_-', help='Record multiple reviewed windows'
    )
    mode.add_argument('--verify', nargs='+', metavar='PATH', help='Verify file(s) against ledger')
    mode.add_argument(
        '--verify-all', action='store_true', help='Verify all git-changed/untracked files'
    )

    parser.add_argument('--file', dest='record_file', help='Target file for --record')
    parser.add_argument('--start-line', type=int, help='Window start_line for --record')
    parser.add_argument('--end-line', type=int, help='Window end_line for --record')
    parser.add_argument('--file-sha256', help='Expected file SHA-256 for --record')
    parser.add_argument('--window-sha256', help='Expected window SHA-256 for --record')
    parser.add_argument('--reviewer', help='Reviewer identifier for --record')
    parser.add_argument('--checks', help='Comma list or JSON object of 6 checks for --record')
    parser.add_argument('--notes', help='Review summary notes for --record')
    parser.add_argument('--reviewed-at', help='Optional ISO-8601 UTC timestamp for --record')

    parser.add_argument('--base', default=None, help='Git base revision for --verify-all')
    parser.add_argument(
        '--require-non-empty',
        action='store_true',
        help='Fail --verify-all if zero changed files are discovered',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        safe_root = validate_repo_root(args.root)
        safe_ledger = validate_ledger_path(args.ledger, safe_root)

        if args.slice is not None:
            sliced = [slice_file(safe_root, p, safe_ledger=safe_ledger) for p in args.slice]
            if args.as_json:
                print(json.dumps({'schema_version': SCHEMA_VERSION, 'files': sliced}, indent=2))
            else:
                _print_slice_text(sliced)
            return 0

        if args.record:
            required_fields = (
                ('--file', args.record_file),
                ('--start-line', args.start_line),
                ('--end-line', args.end_line),
                ('--file-sha256', args.file_sha256),
                ('--window-sha256', args.window_sha256),
                ('--reviewer', args.reviewer),
                ('--checks', args.checks),
                ('--notes', args.notes),
            )
            missing = [flag for flag, val in required_fields if val is None]
            if missing:
                raise AuditError(f'--record missing required arguments: {", ".join(missing)}')
            record_obj: dict[str, Any] = {
                'path': args.record_file,
                'file_sha256': args.file_sha256,
                'start_line': args.start_line,
                'end_line': args.end_line,
                'window_sha256': args.window_sha256,
                'reviewer': args.reviewer,
                'checks': args.checks,
                'notes': args.notes,
            }
            if args.reviewed_at is not None:
                record_obj['reviewed_at'] = args.reviewed_at
            result = record_windows(safe_root, safe_ledger, [record_obj])
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(
                    f'[PASS] Recorded {result["recorded_window_count"]} window(s) for '
                    f'{", ".join(result["updated_files"])}'
                )
            return 0

        if args.record_batch is not None:
            records = _load_batch_payload(args.record_batch)
            result = record_windows(safe_root, safe_ledger, records)
            if args.as_json:
                print(json.dumps(result, indent=2))
            else:
                print(
                    f'[PASS] Recorded {result["recorded_window_count"]} window(s) across '
                    f'{len(result["updated_files"])} file(s)'
                )
            return 0

        if args.verify is not None:
            report = verify_paths(safe_root, safe_ledger, args.verify, require_non_empty=True)
        else:
            base_sha, changed = discover_changed_files(
                safe_root, base=args.base, safe_ledger=safe_ledger
            )
            report = verify_paths(
                safe_root,
                safe_ledger,
                changed,
                require_non_empty=args.require_non_empty,
                allow_missing_when_empty=not args.require_non_empty,
            )
            report['base_sha'] = base_sha

        if args.as_json:
            print(json.dumps(report, indent=2))
        elif report['status'] == 'passed':
            print(
                f'[PASS] Verified {report["verified_file_count"]} file(s) '
                f'({report["verified_window_count"]} 10-line window(s))'
            )
        else:
            for err in report['errors']:
                print(f'[FAIL] {err}', file=sys.stderr)
        return 0 if report['status'] == 'passed' else 1
    except AuditError as exc:
        if args.as_json:
            print(json.dumps({'status': 'error', 'error': str(exc)}, indent=2))
        else:
            print(f'[ERROR] {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
