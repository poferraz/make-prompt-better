"""Ephyra-inspired property generation, shrinking, and regression replay for prompt/context linters."""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import lint_context  # noqa: E402

FIXTURE_PATH = ROOT / 'tests/fixtures/linter_regressions.json'
LINT_MJS = ROOT / 'scripts/lint-prompt.mjs'

RULE_SNIPPETS: dict[str, str] = {
    'PERSONA-03': 'You are a world-class 10x architect.',
    'LEAKAGE-04': 'My career depends on this passing.',
    'BUDGET-07': 'You have a strict budget of 800 tokens.',
    'RUMINATION-08': 'Limit your internal thinking to at most 30 words.',
    'SECRET-09': 'AWS=' + 'AKIA' + 'IOSFODNN7EXAMPLE',
    'ANCHOR-10': 'Brainstorm ideas like Uber for plumbers.',
}
FILLER_LINES = (
    'Keep the schema explicit and cite every relevant input verbatim.',
    'Verify the primary invariant using an automated regression test.',
    'State reversible defaults separately from blocking ambiguities.',
)
NEW_RULES = frozenset({'BUDGET-07', 'RUMINATION-08', 'SECRET-09', 'ANCHOR-10'})


def _run_node_lint_batch(texts: list[str], extra_args: list[str] | None = None) -> list[dict]:
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for idx, text in enumerate(texts):
            p = Path(tmp) / f'case_{idx}.md'
            p.write_text(text, encoding='utf-8')
            paths.append(str(p))
        cmd = ['node', str(LINT_MJS), '--json', *(extra_args or []), *paths]
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=20, check=False)
        if proc.returncode not in (0, 1):
            raise AssertionError(f'Unexpected node exit {proc.returncode}: {proc.stderr}')
        return json.loads(proc.stdout)


def _node_rule_set(text: str) -> frozenset[str]:
    result = _run_node_lint_batch([text])[0]
    return frozenset(f['rule'] for f in result['findings'])


def _py_new_rule_set(text: str) -> frozenset[str]:
    result = lint_context.audit_context_text(text, 'prop.md')
    return frozenset(f['rule'] for f in result['findings'] if f.get('rule') in NEW_RULES)


def _shrink_lines_preserving_signature(text: str, check_fn) -> str:
    """Greedy line-level delta shrinker preserving exact rule signature."""
    target = check_fn(text)
    lines = text.splitlines()
    changed = True
    while changed and len(lines) > 1:
        changed = False
        for i in range(len(lines)):
            candidate_lines = lines[:i] + lines[i + 1:]
            candidate = '\n'.join(candidate_lines)
            if check_fn(candidate) == target:
                lines = candidate_lines
                changed = True
                break
    return '\n'.join(lines)


class EphyraLinterPropertyTests(unittest.TestCase):
    def test_regression_fixture_matches_python_and_node_linters(self):
        payload = json.loads(FIXTURE_PATH.read_text(encoding='utf-8'))
        texts = [c['text'] for c in payload['cases']]
        node_results = _run_node_lint_batch(texts)
        for case, node_res in zip(payload['cases'], node_results):
            with self.subTest(case=case['id']):
                expected = frozenset(case['expected_rules'])
                node_rules = frozenset(f['rule'] for f in node_res['findings'])
                self.assertEqual(node_rules, expected)
                self.assertEqual(_py_new_rule_set(case['text']), expected & NEW_RULES)

    def test_support_closed_generator_and_parity(self):
        seed = int(os.environ.get('TEST_SEED', '42'))
        rng = random.Random(seed)
        keys = sorted(RULE_SNIPPETS.keys())
        texts: list[str] = []
        expected_sets: list[frozenset[str]] = []
        for _ in range(40):
            chosen = [k for k in keys if rng.random() < 0.4]
            lines = [rng.choice(FILLER_LINES) for _ in range(rng.randint(1, 3))]
            lines.extend(RULE_SNIPPETS[k] for k in chosen)
            rng.shuffle(lines)
            texts.append('\n'.join(lines))
            expected_sets.append(frozenset(chosen))

        node_results = _run_node_lint_batch(texts)
        for idx, (text, expected, node_res) in enumerate(zip(texts, expected_sets, node_results)):
            with self.subTest(case=idx):
                node_rules = frozenset(f['rule'] for f in node_res['findings'])
                self.assertEqual(node_rules, expected)
                self.assertEqual(_py_new_rule_set(text), expected & NEW_RULES)

    def test_signature_preserving_shrinker_reduces_bloated_case(self):
        bloated = '\n'.join([
            *FILLER_LINES,
            RULE_SNIPPETS['BUDGET-07'],
            *FILLER_LINES,
            RULE_SNIPPETS['RUMINATION-08'],
            *FILLER_LINES,
        ])
        shrunk = _shrink_lines_preserving_signature(bloated, _py_new_rule_set)
        self.assertLess(len(shrunk), len(bloated))
        self.assertEqual(_py_new_rule_set(shrunk), frozenset({'BUDGET-07', 'RUMINATION-08'}))
        self.assertEqual(_node_rule_set(shrunk), frozenset({'BUDGET-07', 'RUMINATION-08'}))

    def test_node_cli_modes_and_self_test(self):
        proc = subprocess.run(['node', str(LINT_MJS), '--self-test'], cwd=ROOT,
                              text=True, capture_output=True, timeout=20, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn('all 10 deterministic rules', proc.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / 'bad.md'
            bad.write_text(RULE_SNIPPETS['SECRET-09'] + '\n' + RULE_SNIPPETS['ANCHOR-10'], encoding='utf-8')
            res_fail = subprocess.run(
                ['node', str(LINT_MJS), '--fail-on-findings', str(bad)],
                cwd=ROOT, text=True, capture_output=True, timeout=20, check=False,
            )
            self.assertEqual(res_fail.returncode, 1)
            self.assertIn('SECRET-09', res_fail.stdout)
            self.assertIn('value redacted', res_fail.stdout)
            self.assertNotIn('AKIAIOSFODNN7EXAMPLE', res_fail.stdout)

        for doc in ('AGENTS.md', 'CLAUDE.md', 'make-prompt-better/SKILL.md'):
            with self.subTest(doc=doc):
                text = (ROOT / doc).read_text(encoding='utf-8')
                self.assertEqual(_py_new_rule_set(text), frozenset())
                self.assertEqual(_node_rule_set(text), frozenset())


if __name__ == '__main__':
    unittest.main()
