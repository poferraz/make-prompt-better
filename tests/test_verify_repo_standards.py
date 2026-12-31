"""Unit tests for scripts/verify_repo_standards.py."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_module():
    spec = importlib.util.spec_from_file_location(
        'verify_repo_standards', ROOT / 'scripts/verify_repo_standards.py'
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class VerifyRepoStandardsTests(unittest.TestCase):
    def setUp(self):
        self.mod = load_module()

    def test_current_repository_passes_standards(self):
        failures, notes = self.mod.check_target(ROOT)
        self.assertEqual(failures, [], f'Unexpected failures: {failures}')
        self.assertTrue(any(n.startswith('scanned=') for n in notes))

    def test_contrast_and_hygiene_helpers(self):
        self.assertGreater(self.mod.contrast_ratio('#ffffff', '#000000'), 20.0)
        self.assertLess(self.mod.contrast_ratio('#ffffff', '#eeeeee'), 1.5)
        self.assertEqual(self.mod.find_hygiene_issue('/Users/alice/repo'), 'local macOS path')
        self.assertEqual(self.mod.find_hygiene_issue('/home/bob/work'), 'local Linux path')
        self.assertEqual(self.mod.find_hygiene_issue('file:///tmp/x'), 'local file URI link')
        self.assertEqual(
            self.mod.find_hygiene_issue('BEGIN RSA ' + 'PRIVATE KEY-----'), 'private key block'
        )
        self.assertIsNone(self.mod.find_hygiene_issue('clean repository text'))

    def test_missing_dir_files_bad_json_env_jinja_svg_and_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / 'absent'
            failures, _ = self.mod.check_target(missing)
            self.assertIn('does not exist', failures[0])

            repo = Path(tmp) / 'repo'
            repo.mkdir()
            (repo / 'package.json').write_text('{bad json', encoding='utf-8')
            (repo / '.env.local').write_text('X=1\n', encoding='utf-8')
            wf = repo / '.github/workflows/ci.yml'
            wf.parent.mkdir(parents=True)
            wf.write_text('run: echo {{ unrendered }}\n', encoding='utf-8')
            svg = repo / 'assets/prompt-study.svg'
            svg.parent.mkdir(parents=True)
            svg.write_text('<svg>@import url(x);</svg>\n', encoding='utf-8')
            skill = repo / 'make-prompt-better/SKILL.md'
            skill.parent.mkdir(parents=True)
            skill.write_text('---\nname: wrong\n---\n', encoding='utf-8')
            bad_py = repo / 'app.py'
            bad_py.write_text('p = "/home/tester/secret"\n', encoding='utf-8')
            check_out = Path(tmp) / 'check.md'
            rc = self.mod.main([str(repo), '--check-out', str(check_out)])
            self.assertEqual(rc, 1)
            report = check_out.read_text(encoding='utf-8')
            self.assertTrue(report.startswith('fail: '))
            for snippet in (
                'missing required file',
                'invalid JSON in package.json',
                'forbidden env file',
                'unrendered Jinja',
                '@import',
                'frontmatter',
                'hygiene (local Linux path)',
            ):
                self.assertIn(snippet, report)

    def test_remote_seo_checks_and_cli_pass(self):
        with patch.object(subprocess, 'run') as run_mock:
            run_mock.return_value = subprocess.CompletedProcess(
                ['gh'], 0,
                stdout=json.dumps({
                    'description': 'Short valid repo description',
                    'repositoryTopics': [{'name': f't{i}'} for i in range(6)],
                    'isPrivate': False,
                }),
                stderr='',
            )
            failures, notes = self.mod.check_target(ROOT, check_remote='o/r')
            self.assertEqual(failures, [])
            self.assertTrue(any('topics=6' in n for n in notes))

        with patch.object(subprocess, 'run') as run_mock:
            run_mock.return_value = subprocess.CompletedProcess(
                ['gh'], 0,
                stdout=json.dumps({
                    'description': 'x' * 172,
                    'repositoryTopics': [{'name': f't{i}'} for i in range(15)],
                    'isPrivate': False,
                }),
                stderr='',
            )
            failures, _ = self.mod.check_target(ROOT, check_remote='o/r')
            self.assertTrue(any('172' in f for f in failures))
            self.assertTrue(any('15' in f for f in failures))

        with patch.object(subprocess, 'run') as run_mock:
            run_mock.return_value = subprocess.CompletedProcess(['gh'], 1, '', 'err')
            failures, _ = self.mod.check_target(ROOT, check_remote='o/r')
            self.assertIn('gh repo view failed for o/r', failures)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'pass.md'
            rc = self.mod.main([str(ROOT), '--check-out', str(out)])
            self.assertEqual(rc, 0)
            self.assertTrue(out.read_text(encoding='utf-8').startswith('pass\n'))

    def test_manifest_validation_edge_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / 'package.json').write_text(
                json.dumps({'version': 'bad', 'keywords': ['one']}), encoding='utf-8'
            )
            (repo / 'pyproject.toml').write_text('[project]\nname = "x"\n', encoding='utf-8')
            failures: list[str] = []
            self.mod.check_manifests(repo, failures)
            self.assertTrue(any('SemVer' in f for f in failures))
            self.assertTrue(any('keywords' in f for f in failures))
            self.assertTrue(any('pyproject.toml' in f for f in failures))

        proc = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/verify_repo_standards.py'), str(ROOT)],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


if __name__ == '__main__':
    unittest.main()
