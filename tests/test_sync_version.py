"""Unit and fixture-integration tests for scripts/sync_version.py."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'scripts') not in sys.path:
    sys.path.insert(0, str(ROOT / 'scripts'))
SPEC = importlib.util.spec_from_file_location('sync_version', ROOT / 'scripts/sync_version.py')
assert SPEC is not None and SPEC.loader is not None
sync = importlib.util.module_from_spec(SPEC)
sys.modules['sync_version'] = sync
SPEC.loader.exec_module(sync)

FIXTURE_FILES: tuple[str, ...] = (
    'package.json',
    '.claude-plugin/plugin.json',
    '.claude-plugin/marketplace.json',
    'pyproject.toml',
    'CITATION.cff',
    'install.sh',
    'CHANGELOG.md',
    'README.md',
    'make-prompt-better/SKILL.md',
    'AGENTS.md',
    'CLAUDE.md',
    'make-prompt-better/references/domain-templates.md',
    'docs/quickstart.md',
    'docs/installation.md',
    'research/benchmark/v4/run_ollama_benchmarks.py',
    'bin/cli.mjs',
    'scripts/lint-prompt.mjs',
    'scripts/check-release.py',
    'scripts/sync_version.py',
)


def _copy_fixture_repo(dest: Path) -> Path:
    for rel in FIXTURE_FILES:
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    return dest


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        code = sync.main(argv)
    return code, out_buf.getvalue(), err_buf.getvalue()


class SyncVersionWorkflowTests(unittest.TestCase):
    def test_baseline_check_prepare_dev_and_cut_release_transitions(self) -> None:
        with tempfile.TemporaryDirectory(prefix='sync-ver-') as tmp:
            root = _copy_fixture_repo(Path(tmp))

            # 1. Baseline check passes at 4.5.3 (released).
            code0, out0, err0 = _run_cli(['--root', str(root), '--check'])
            self.assertEqual(code0, 0, err0)
            self.assertIn('[PASS] Release metadata and CLI agree on v4.5.3', out0)

            # 2. --prepare-dev without <X.Y.Z> flips release_state to dev at 4.5.3,
            # and inserts ## Unreleased if missing from CHANGELOG.md.
            changelog_path = root / 'CHANGELOG.md'
            stripped_cl = changelog_path.read_text(encoding='utf-8').replace(
                '## Unreleased\n\n', '', 1
            )
            changelog_path.write_text(stripped_cl, encoding='utf-8')
            code_dev0, out_dev0, err_dev0 = _run_cli(['--root', str(root), '--prepare-dev'])
            self.assertEqual(code_dev0, 0, err_dev0)
            self.assertIn('package v4.5.3, published tag v4.5.3', out_dev0)
            self.assertIn('## Unreleased\n\n', changelog_path.read_text(encoding='utf-8'))

            # 3. --prepare-dev 4.6.0 bumps all 11 PACKAGE_VERSION surfaces to 4.6.0 while
            # keeping README.md, docs/quickstart.md, docs/installation.md at 4.5.3
            # and preserving install.sh 0o755 executable permission!
            code_dev1, _, err_dev1 = _run_cli(['--root', str(root), '--prepare-dev', '4.6.0'])
            self.assertEqual(code_dev1, 0, err_dev1)
            code_chk_dev, out_chk_dev, err_chk_dev = _run_cli(['--root', str(root)])
            self.assertEqual(code_chk_dev, 0, err_chk_dev)
            self.assertIn(
                '[PASS] Release metadata and CLI agree on v4.6.0 (dev; published tag v4.5.3)',
                out_chk_dev,
            )

            install_mode = stat.S_IMODE((root / 'install.sh').lstat().st_mode)
            self.assertEqual(install_mode & 0o111, 0o111)
            self.assertEqual(install_mode, 0o755)
            self.assertEqual(
                json.loads((root / 'package.json').read_text(encoding='utf-8'))['version'],
                '4.6.0',
            )
            self.assertIn(
                '# Make Prompt Better (v4.6.0)',
                (root / 'make-prompt-better/SKILL.md').read_text(encoding='utf-8'),
            )
            self.assertIn(
                'npx make-prompt-better@4.5.3',
                (root / 'README.md').read_text(encoding='utf-8'),
            )
            self.assertIn(
                'git clone --branch v4.5.3',
                (root / 'docs/quickstart.md').read_text(encoding='utf-8'),
            )
            self.assertIn(
                'git switch --detach v4.5.3',
                (root / 'docs/installation.md').read_text(encoding='utf-8'),
            )

            # 4. --cut-release 4.6.0 --date 2026-12-31 promotes all surfaces and CHANGELOG.md,
            # updates CITATION.cff date-released, and preserves historical 4.5.3 evidence lines!
            code_rel, out_rel, err_rel = _run_cli(
                ['--root', str(root), '--cut-release', '4.6.0', '--date', '2026-12-31']
            )
            self.assertEqual(code_rel, 0, err_rel)
            self.assertIn('[PASS] Cut release metadata for v4.6.0', out_rel)

            self.assertIn(
                'date-released: 2026-12-31',
                (root / 'CITATION.cff').read_text(encoding='utf-8'),
            )
            cl_after = changelog_path.read_text(encoding='utf-8')
            self.assertIn('## Unreleased\n\n## [4.6.0] - 2026-12-31\n\n', cl_after)
            self.assertIn('## [4.5.3] - 2026-11-14', cl_after)
            self.assertIn(
                'npx make-prompt-better@4.6.0',
                (root / 'README.md').read_text(encoding='utf-8'),
            )
            inst_lines = (root / 'docs/installation.md').read_text(encoding='utf-8').splitlines()
            self.assertIn('The 4.5.3 release workflow verified', inst_lines[6])
            self.assertIn('The published 4.5.3 installer predates these changes.', inst_lines[89])
            self.assertIn('The published release is v4.6.0.', inst_lines[2])
            expected_check_cmd = (
                'npx --yes make-prompt-better@4.6.0 check --runtime codex --global --copy'
            )
            self.assertEqual(
                sum(1 for line in inst_lines if line == expected_check_cmd),
                2,
            )

    def test_git_tag_verification_modes(self) -> None:
        with tempfile.TemporaryDirectory(prefix='sync-git-') as tmp:
            root = _copy_fixture_repo(Path(tmp))

            # Without .git, --require-tag fails while normal --check passes; symlinked .git fails.
            self.assertEqual(_run_cli(['--root', str(root), '--require-tag'])[0], 1)
            (root / '.git').symlink_to(root)
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            (root / '.git').unlink()

            subprocess.run(['git', 'init', '-q', '-b', 'main', str(root)], check=True)
            subprocess.run(
                ['git', 'config', 'user.email', 'test@example.com'], cwd=root, check=True
            )
            subprocess.run(['git', 'config', 'user.name', 'Test User'], cwd=root, check=True)
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            subprocess.run(['git', 'commit', '-q', '-m', 'init'], cwd=root, check=True)

            # Shallow CI simulation (0 tags): normal --check passes, --require-tag fails.
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 0)
            self.assertEqual(_run_cli(['--root', str(root), '--check', '--require-tag'])[0], 1)

            # Add non-semver tag + older v4.5.2 tag: released 4.5.3 without predecessor v4.5.2
            # Wait: CHANGELOG.md[1] is 4.5.2! So v4.5.2 IS predecessor of 4.5.3 (Release PR pass).
            # Let's tag v4.4.0 ONLY (missing predecessor v4.5.2) -> must FAIL!
            subprocess.run(['git', 'tag', 'nightly-build'], cwd=root, check=True)
            subprocess.run(['git', 'tag', 'v4.4.0'], cwd=root, check=True)
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)

            # In dev state with published_version=4.5.3, missing v4.5.3 tag MUST fail!
            self.assertEqual(_run_cli(['--root', str(root), '--prepare-dev', '4.6.0'])[0], 1)

            # Once v4.5.3 is tagged, both released 4.5.3 (--require-tag), dev 4.6.0,
            # and pre-tag Release PR 4.6.0 pass!
            # Restore clean fixture files first, commit, and tag v4.5.3.
            _copy_fixture_repo(root)
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            subprocess.run(['git', 'tag', 'v4.5.3'], cwd=root, check=True)
            self.assertEqual(_run_cli(['--root', str(root), '--check', '--require-tag'])[0], 0)
            self.assertEqual(_run_cli(['--root', str(root), '--prepare-dev', '4.6.0'])[0], 0)
            self.assertEqual(_run_cli(['--root', str(root), '--cut-release', '4.6.0'])[0], 0)
            # Pre-tag Release PR passes --check, fails --require-tag until v4.6.0 is tagged.
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 0)
            self.assertEqual(_run_cli(['--root', str(root), '--check', '--require-tag'])[0], 1)
            subprocess.run(['git', 'tag', 'v4.6.0'], cwd=root, check=True)
            self.assertEqual(_run_cli(['--root', str(root), '--check', '--require-tag'])[0], 0)

    def test_negative_semver_date_toml_changelog_symlink_and_drift_cases(self) -> None:
        for bad_ver in (None, 123, '', '4.6', '4.6.0-dev', 'v4.6.0', '04.5.3', '4.05.3', '4.5.03'):
            with self.subTest(bad_ver=bad_ver):
                with self.assertRaises(sync.SyncVersionError):
                    sync.parse_semver(bad_ver)

        for bad_date in (None, 123, '2026/12/31', '2026-02-30', '2026-13-01', '26-12-31'):
            with self.subTest(bad_date=bad_date):
                with self.assertRaises(sync.SyncVersionError):
                    sync.validate_iso_date(bad_date)

        # TOML parser edge cases: comments, unrelated sections, duplicates, missing, bad state.
        valid_toml = (
            '# comment\n'
            '[project]\n'
            'version = "4.5.3" # inline\n'
            '[tool.mypy]\n'
            'python_version = "3.12"\n'
            '[tool.make-prompt-better]\n'
            'published_version = "4.5.3"\n'
            'release_state = "released"\n'
        )
        self.assertEqual(
            sync.parse_pyproject_metadata(valid_toml)['project_version'], '4.5.3'
        )
        for bad_toml in (
            valid_toml + '\nversion = "4.5.3"\n',
            '[project]\nversion = "4.5.3"\n[project]\nversion = "4.5.3"\n',
            '[project]\nname = "x"\n',
            valid_toml.replace('"released"', '"beta"'),
        ):
            with self.assertRaises(sync.SyncVersionError):
                sync.parse_pyproject_metadata(bad_toml)
        with self.assertRaises(sync.SyncVersionError):
            sync.update_pyproject_metadata(
                valid_toml,
                project_version='4.5.3',
                published_version='4.5.3',
                release_state='invalid',
            )

        # Changelog edge cases: empty body promotion, no unreleased promotion, bad ordering.
        base_cl = '# Changelog\n\n## [4.5.3] - 2026-11-14\n\n- Fixed x.\n'
        promoted_no_unrel = sync.promote_changelog_release(base_cl, '4.6.0', '2026-12-31')
        self.assertIn('## Unreleased\n\n## [4.6.0] - 2026-12-31\n\n## [4.5.3]', promoted_no_unrel)
        empty_unrel = '# Changelog\n\n## Unreleased\n\n## [4.5.3] - 2026-11-14\n'
        promoted_empty = sync.promote_changelog_release(empty_unrel, '4.6.0', '2026-12-31')
        self.assertIn('## Unreleased\n\n## [4.6.0] - 2026-12-31\n\n## [4.5.3]', promoted_empty)

        for bad_cl in (
            '# No releases here\n',
            '## [4.5.3]\n\n## Unreleased\n',
            '## Unreleased\n\n## Unreleased\n\n## [4.5.3]\n',
        ):
            with self.assertRaises(sync.SyncVersionError):
                sync.check_changelog(
                    bad_cl,
                    package_version='4.5.3',
                    published_version='4.5.3',
                    release_state='released',
                )
            with self.assertRaises(sync.SyncVersionError):
                sync.ensure_changelog_unreleased(bad_cl)
            with self.assertRaises(sync.SyncVersionError):
                sync.promote_changelog_release(bad_cl, '4.6.0', '2026-12-31')

        with self.assertRaises(sync.SyncVersionError):
            sync.check_changelog(
                base_cl,
                package_version='4.6.0',
                published_version='4.5.3',
                release_state='dev',
            )
        with self.assertRaises(sync.SyncVersionError):
            sync.check_changelog(
                '## Unreleased\n\n## [4.5.3]\n\n## [4.6.0]\n',
                package_version='4.6.0',
                published_version='4.5.3',
                release_state='dev',
            )
        with self.assertRaises(sync.SyncVersionError):
            sync.promote_changelog_release(base_cl, '4.5.3', '2026-12-31')

        # Fixture repo negative CLI, downgrade, drift, and symlink checks.
        with tempfile.TemporaryDirectory(prefix='sync-neg-') as tmp:
            base = Path(tmp)
            root = _copy_fixture_repo(base / 'repo')
            root_link = base / 'repo-link'
            root_link.symlink_to(root)

            self.assertEqual(_run_cli(['--root', str(root_link), '--check'])[0], 1)
            self.assertEqual(_run_cli(['--root', str(base / 'missing'), '--check'])[0], 1)
            self.assertEqual(_run_cli(['--root', str(root), '--date', '2026-12-31'])[0], 1)
            self.assertEqual(
                _run_cli(['--root', str(root), '--prepare-dev', '4.6.0', '--require-tag'])[0], 1
            )
            # Downgrade rejections.
            self.assertEqual(_run_cli(['--root', str(root), '--prepare-dev', '4.5.2'])[0], 1)
            self.assertEqual(_run_cli(['--root', str(root), '--cut-release', '4.5.3'])[0], 1)
            self.assertEqual(_run_cli(['--root', str(root), '--prepare-dev', '4.7.0'])[0], 0)
            self.assertEqual(_run_cli(['--root', str(root), '--cut-release', '4.6.0'])[0], 1)

            # Symlinked surface file and unsafe surface paths rejected.
            with self.assertRaises(sync.SyncVersionError):
                sync._safe_surface_path(root, '../escape')
            with self.assertRaises(sync.SyncVersionError):
                sync._safe_surface_path(root, 'bad\\path')
            readme = root / 'README.md'
            outside = base / 'outside.md'
            outside.write_text(readme.read_text(encoding='utf-8'), encoding='utf-8')
            readme.unlink()
            readme.symlink_to(outside)
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            with self.assertRaises(sync.SyncVersionError):
                sync.atomic_write_text(readme, 'blocked')

    def test_surface_drift_missing_files_and_json_errors(self) -> None:
        # JSON extractor edge cases.
        for rel, bad_json in (
            ('package.json', '{bad'),
            ('package.json', '[]'),
            ('package.json', '{"version": 123}'),
            ('.claude-plugin/marketplace.json', '{"plugins": []}'),
            ('.claude-plugin/marketplace.json', '{"plugins": [{"version": 1}]}'),
        ):
            with self.subTest(rel=rel, bad_json=bad_json):
                with self.assertRaises(sync.SyncVersionError):
                    sync._extract_json_version(rel, bad_json)

        with tempfile.TemporaryDirectory(prefix='sync-drift-') as tmp:
            root = _copy_fixture_repo(Path(tmp))

            # 1. JSON drift between package.json and plugin.json.
            plugin_path = root / '.claude-plugin/plugin.json'
            orig_plugin = plugin_path.read_text(encoding='utf-8')
            plugin_path.write_text(orig_plugin.replace('4.5.3', '9.9.9'), encoding='utf-8')
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            plugin_path.write_text(orig_plugin, encoding='utf-8')

            # 2. pyproject.toml [project].version drift, released mismatch, and dev downgrade.
            toml_path = root / 'pyproject.toml'
            orig_toml = toml_path.read_text(encoding='utf-8')
            for mutated in (
                orig_toml.replace('version = "4.5.3"', 'version = "9.9.9"', 1),
                orig_toml.replace('published_version = "4.5.3"', 'published_version = "4.5.2"'),
                orig_toml.replace('published_version = "4.5.3"', 'published_version = "9.9.9"')
                .replace('release_state = "released"', 'release_state = "dev"'),
            ):
                toml_path.write_text(mutated, encoding='utf-8')
                self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            toml_path.write_text(orig_toml, encoding='utf-8')

            # 3. Slot version mismatch, missing slot, missing CITATION date, changelog top drift.
            readme_path = root / 'README.md'
            orig_readme = readme_path.read_text(encoding='utf-8')
            readme_path.write_text(
                orig_readme.replace('npx make-prompt-better@4.5.3', 'npx make-prompt-better@9.9.9'),
                encoding='utf-8',
            )
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            readme_path.write_text(
                orig_readme.replace('npx make-prompt-better@4.5.3\n', ''),
                encoding='utf-8',
            )
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            readme_path.write_text(orig_readme, encoding='utf-8')

            cit_path = root / 'CITATION.cff'
            orig_cit = cit_path.read_text(encoding='utf-8')
            cit_path.write_text(
                orig_cit.replace('date-released: 2026-11-14\n', ''), encoding='utf-8'
            )
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            cit_path.write_text(orig_cit, encoding='utf-8')

            cl_path = root / 'CHANGELOG.md'
            orig_cl = cl_path.read_text(encoding='utf-8')
            cl_path.write_text(orig_cl.replace('## [4.5.3]', '## [9.9.9]', 1), encoding='utf-8')
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            cl_path.write_text(orig_cl, encoding='utf-8')

            # 4. CLI --version mismatch and CLI failure, plus missing surface file.
            cli_path = root / 'bin/cli.mjs'
            orig_cli = cli_path.read_text(encoding='utf-8')
            cli_path.write_text('console.log("0.0.0");\n', encoding='utf-8')
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            cli_path.write_text('process.exit(2);\n', encoding='utf-8')
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)
            cli_path.write_text(orig_cli, encoding='utf-8')

            readme_path.unlink()
            self.assertEqual(_run_cli(['--root', str(root), '--check'])[0], 1)


if __name__ == '__main__':
    unittest.main()
