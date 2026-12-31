"""Unit and git-integration tests for scripts/audit_10lines.py."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('audit_10lines', ROOT / 'scripts/audit_10lines.py')
assert SPEC is not None and SPEC.loader is not None
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

ALL_CHECKS_CSV = ','.join(audit.MANDATORY_CHECKS)
ALL_CHECKS_DICT = {key: True for key in audit.MANDATORY_CHECKS}


def _run_cli(argv: list[str], stdin_text: str | None = None) -> tuple[int, str, str]:
    out_buf = io.StringIO()
    err_buf = io.StringIO()
    with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
        if stdin_text is not None:
            with mock.patch.object(sys, 'stdin', io.StringIO(stdin_text)):
                code = audit.main(argv)
        else:
            code = audit.main(argv)
    return code, out_buf.getvalue(), err_buf.getvalue()


def _make_records_for_file(
    root: Path, rel_path: str, ledger: Path | None = None
) -> list[dict[str, Any]]:
    safe_root = audit.validate_repo_root(root)
    safe_ledger = audit.validate_ledger_path(ledger, safe_root)
    sliced = audit.slice_file(safe_root, rel_path, safe_ledger=safe_ledger)
    return [
        {
            'path': sliced['path'],
            'file_sha256': sliced['file_sha256'],
            'start_line': w['start_line'],
            'end_line': w['end_line'],
            'window_sha256': w['window_sha256'],
            'reviewer': 'test-reviewer',
            'reviewed_at': '2026-12-31T08:00:00Z',
            'checks': dict(ALL_CHECKS_DICT),
            'notes': f'Verified {sliced["path"]} L{w["start_line"]}-L{w["end_line"]}.',
        }
        for w in sliced['windows']
    ]


class Audit10LinesSlicingTests(unittest.TestCase):
    def test_window_boundaries_for_0_1_10_11_and_25_lines(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-slice-') as tmp:
            root = Path(tmp)
            cases = [
                ('zero.txt', '', 0, [(0, 0)]),
                ('one.txt', 'alpha\n', 1, [(1, 1)]),
                (
                    'ten.txt',
                    ''.join(f'line-{i}\n' for i in range(1, 11)),
                    10,
                    [(1, 10)],
                ),
                (
                    'eleven.txt',
                    ''.join(f'line-{i}\n' for i in range(1, 12)),
                    11,
                    [(1, 10), (11, 11)],
                ),
                (
                    'twentyfive.txt',
                    ''.join(f'line-{i}\n' for i in range(1, 26)),
                    25,
                    [(1, 10), (11, 20), (21, 25)],
                ),
            ]
            safe_root = audit.validate_repo_root(root)
            for name, content, expected_count, expected_bounds in cases:
                with self.subTest(name=name):
                    (root / name).write_bytes(content.encode('utf-8'))
                    sliced = audit.slice_file(safe_root, name)
                    self.assertEqual(sliced['line_count'], expected_count)
                    actual_bounds = [(w['start_line'], w['end_line']) for w in sliced['windows']]
                    self.assertEqual(actual_bounds, expected_bounds)
                    if expected_count == 0:
                        self.assertEqual(
                            sliced['windows'][0]['window_sha256'], sliced['file_sha256']
                        )
                        self.assertEqual(sliced['windows'][0]['lines'], [])

            code, out_text, err_text = _run_cli(
                ['--root', str(root), '--slice', 'zero.txt', 'eleven.txt']
            )
            self.assertEqual(code, 0, err_text)
            self.assertIn('(empty file)', out_text)
            self.assertIn('[L11-L11]', out_text)

            code_json, out_json, _ = _run_cli(
                ['--root', str(root), '--json', '--slice', 'twentyfive.txt']
            )
            self.assertEqual(code_json, 0)
            payload = json.loads(out_json)
            self.assertEqual(len(payload['files'][0]['windows']), 3)

    def test_lf_crlf_and_trailing_newline_change_hashes(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-eol-') as tmp:
            root = Path(tmp)
            safe_root = audit.validate_repo_root(root)
            variants = {
                'lf_newline': b'first\nsecond\n',
                'lf_no_newline': b'first\nsecond',
                'crlf_newline': b'first\r\nsecond\r\n',
            }
            file_hashes = set()
            window_hashes = set()
            for label, raw in variants.items():
                path = root / f'{label}.txt'
                path.write_bytes(raw)
                sliced = audit.slice_file(safe_root, path.name)
                self.assertEqual(sliced['line_count'], 2)
                self.assertEqual(
                    [item['text'] for item in sliced['windows'][0]['lines']],
                    ['first', 'second'],
                )
                file_hashes.add(sliced['file_sha256'])
                window_hashes.add(sliced['windows'][0]['window_sha256'])
            self.assertEqual(len(file_hashes), 3)
            self.assertEqual(len(window_hashes), 3)


class Audit10LinesRecordAndVerifyTests(unittest.TestCase):
    def test_record_cli_incremental_merge_and_verify(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-record-') as tmp:
            root = Path(tmp)
            target = root / 'pkg/mod.py'
            target.parent.mkdir(parents=True)
            target.write_text(''.join(f'x_{i} = {i}\n' for i in range(1, 16)), encoding='utf-8')
            safe_root = audit.validate_repo_root(root)
            sliced = audit.slice_file(safe_root, 'pkg/mod.py')
            w1, w2 = sliced['windows']

            code, out1, err1 = _run_cli([
                '--root', str(root),
                '--record',
                '--file', 'pkg/mod.py',
                '--start-line', str(w1['start_line']),
                '--end-line', str(w1['end_line']),
                '--file-sha256', sliced['file_sha256'],
                '--window-sha256', w1['window_sha256'],
                '--reviewer', 'worker-0',
                '--checks', ALL_CHECKS_CSV,
                '--notes', 'Window 1 checked across all 6 axes.',
            ])
            self.assertEqual(code, 0, err1)
            self.assertIn('[PASS]', out1)

            # Partial recording (only 1 of 2 windows) must fail verification.
            v_code, _, v_err = _run_cli(['--root', str(root), '--verify', 'pkg/mod.py'])
            self.assertEqual(v_code, 1)
            self.assertIn('missing review window L11-L15', v_err)

            # Record second window with JSON checks and explicit Z timestamp.
            code2, out2, err2 = _run_cli([
                '--root', str(root),
                '--json',
                '--record',
                '--file', 'pkg/mod.py',
                '--start-line', str(w2['start_line']),
                '--end-line', str(w2['end_line']),
                '--file-sha256', sliced['file_sha256'],
                '--window-sha256', w2['window_sha256'],
                '--reviewer', 'worker-0',
                '--checks', json.dumps(ALL_CHECKS_DICT),
                '--notes', 'Window 2 checked across all 6 axes.',
                '--reviewed-at', '2026-12-31T08:15:00Z',
            ])
            self.assertEqual(code2, 0, err2)
            self.assertEqual(json.loads(out2)['recorded_window_count'], 1)

            # Duplicate verify targets are deduplicated and pass cleanly.
            v_ok, v_out, v_err_ok = _run_cli(
                ['--root', str(root), '--verify', 'pkg/mod.py', 'pkg/mod.py']
            )
            self.assertEqual(v_ok, 0, v_err_ok)
            self.assertIn('Verified 1 file(s) (2 10-line window(s))', v_out)

            # Mutating line 14 invalidates verification immediately.
            target.write_text(
                ''.join(f'x_{i} = {i * 2 if i == 14 else i}\n' for i in range(1, 16)),
                encoding='utf-8',
            )
            v_stale, v_stale_json, _ = _run_cli(
                ['--root', str(root), '--json', '--verify', 'pkg/mod.py']
            )
            self.assertEqual(v_stale, 1)
            self.assertEqual(json.loads(v_stale_json)['status'], 'failed')

            # Re-recording only the changed window 2 preserves unchanged window 1!
            resliced = audit.slice_file(safe_root, 'pkg/mod.py')
            rw2 = resliced['windows'][1]
            code3, _, err3 = _run_cli([
                '--root', str(root),
                '--record',
                '--file', 'pkg/mod.py',
                '--start-line', str(rw2['start_line']),
                '--end-line', str(rw2['end_line']),
                '--file-sha256', resliced['file_sha256'],
                '--window-sha256', rw2['window_sha256'],
                '--reviewer', 'worker-0',
                '--checks', ALL_CHECKS_CSV,
                '--notes', 'Re-verified updated window 2.',
            ])
            self.assertEqual(code3, 0, err3)
            self.assertEqual(_run_cli(['--root', str(root), '--verify', 'pkg/mod.py'])[0], 0)

    def test_record_batch_from_file_and_stdin_and_error_cases(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-batch-') as tmp:
            root = Path(tmp)
            (root / 'a.py').write_text('a = 1\n', encoding='utf-8')
            (root / 'b.py').write_text('b = 2\n', encoding='utf-8')
            rec_a = _make_records_for_file(root, 'a.py')
            rec_b = _make_records_for_file(root, 'b.py')

            batch_file = root / '.private/batch.json'
            batch_file.parent.mkdir(parents=True)
            batch_file.write_text(json.dumps({'records': rec_a}), encoding='utf-8')
            code_f, out_f, err_f = _run_cli(
                ['--root', str(root), '--record-batch', str(batch_file)]
            )
            self.assertEqual(code_f, 0, err_f)
            self.assertIn('Recorded 1 window(s)', out_f)

            code_s, out_s, err_s = _run_cli(
                ['--root', str(root), '--json', '--record-batch', '-'],
                stdin_text=json.dumps(rec_b),
            )
            self.assertEqual(code_s, 0, err_s)
            self.assertEqual(json.loads(out_s)['updated_files'], ['b.py'])
            self.assertEqual(
                _run_cli(['--root', str(root), '--verify', 'a.py', 'b.py'])[0], 0
            )

            # Duplicate record in same batch must fail without corrupting ledger.
            dup_code, dup_out, _ = _run_cli(
                ['--root', str(root), '--json', '--record-batch', '-'],
                stdin_text=json.dumps(rec_a + rec_a),
            )
            self.assertEqual(dup_code, 1)
            self.assertIn('Duplicate window record', json.loads(dup_out)['error'])

            # Invalid batch shapes / missing --record args.
            for bad_stdin in ('[]', '{}', '{"records": "nope"}', '"scalar"', '{bad'):
                bad_code, _, _ = _run_cli(
                    ['--root', str(root), '--record-batch', '-'],
                    stdin_text=bad_stdin,
                )
                self.assertEqual(bad_code, 1)
            miss_code, _, miss_err = _run_cli(['--root', str(root), '--record', '--file', 'a.py'])
            self.assertEqual(miss_code, 1)
            self.assertIn('missing required arguments', miss_err)


class Audit10LinesValidationAndSecurityTests(unittest.TestCase):
    def test_checks_timestamps_reviewer_notes_and_ledger_tampering_rejected(self) -> None:
        # Strict boolean True check: int 1, False, missing, and extra keys must fail.
        for bad_checks in (
            'not-a-dict-or-valid-csv',
            '{bad json',
            'boundary_conditions,boundary_conditions',
            {**ALL_CHECKS_DICT, 'test_coverage': False},
            {**ALL_CHECKS_DICT, 'test_coverage': 1},
            {**ALL_CHECKS_DICT, 'extra_axis': True},
            {k: True for k in audit.MANDATORY_CHECKS[:-1]},
            ['boundary_conditions'],
            '',
        ):
            with self.subTest(bad_checks=bad_checks):
                with self.assertRaises(audit.AuditError):
                    audit.parse_checks_arg(bad_checks)

        # Python 3.10-safe UTC timestamp parsing.
        self.assertEqual(
            audit.validate_iso8601_utc('2026-12-31T08:00:00Z'), '2026-12-31T08:00:00Z'
        )
        self.assertEqual(
            audit.validate_iso8601_utc('2026-12-31t08:00:00.500000+00:00'),
            '2026-12-31T08:00:00.500000Z',
        )
        for bad_ts in (
            None,
            123,
            '2026-12-31 08:00:00Z',
            '2026-12-31T08:00:00',
            '2026-12-31T08:00:00+02:00',
            '2026-02-30T08:00:00Z',
            '20261231T080000Z',
        ):
            with self.subTest(bad_ts=bad_ts):
                with self.assertRaises(audit.AuditError):
                    audit.validate_iso8601_utc(bad_ts)

        for bad_rev in (None, '', '   ', 'bad\nreviewer', 'bad\x00rev', 'x' * 201):
            with self.assertRaises(audit.AuditError):
                audit.validate_reviewer(bad_rev)
        for bad_note in (None, '', '   ', 'bad\x00note', 'x' * 4001):
            with self.assertRaises(audit.AuditError):
                audit.validate_notes(bad_note)

        # Tamper directly with stored ledger entries and confirm verify fails closed.
        with tempfile.TemporaryDirectory(prefix='audit-tamper-') as tmp:
            root = Path(tmp)
            (root / 'f.py').write_text('val = 1\n', encoding='utf-8')
            records = _make_records_for_file(root, 'f.py')
            safe_root = audit.validate_repo_root(root)
            safe_ledger = audit.validate_ledger_path(None, safe_root)
            audit.record_windows(safe_root, safe_ledger, records)
            baseline_ledger = json.loads(safe_ledger.read_text(encoding='utf-8'))

            # 1. Duplicate window + extra window + window hash mismatch + bad stored window schema.
            tampered = json.loads(json.dumps(baseline_ledger))
            w0 = dict(tampered['files']['f.py']['windows'][0])
            w_extra = dict(w0, start_line=11, end_line=20)
            w_bad_hash = dict(w0, window_sha256='0' * 64)
            tampered['files']['f.py']['windows'] = [w_bad_hash, dict(w_bad_hash), w_extra, {'x': 1}]
            safe_ledger.write_text(json.dumps(tampered), encoding='utf-8')
            report = audit.verify_paths(safe_root, safe_ledger, ['f.py'])
            self.assertEqual(report['status'], 'failed')
            joined = '\n'.join(report['errors'])
            self.assertIn('duplicate window', joined)
            self.assertIn('stale window_sha256', joined)
            self.assertIn('unexpected extra window', joined)
            self.assertIn('differ from schema', joined)

            # 2. Malformed file entry schema.
            bad_entry = json.loads(json.dumps(baseline_ledger))
            bad_entry['files']['f.py'] = {'unexpected': True}
            safe_ledger.write_text(json.dumps(bad_entry), encoding='utf-8')
            self.assertEqual(
                audit.verify_paths(safe_root, safe_ledger, ['f.py'])['status'], 'failed'
            )

            # 3. Bad top-level ledger schema.
            safe_ledger.write_text('{"schema_version": 2, "files": {}}', encoding='utf-8')
            with self.assertRaises(audit.AuditError):
                audit.load_ledger(safe_ledger, allow_missing=False)

    def test_symlinks_traversal_binary_special_paths_and_darwin_alias(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-sec-') as tmp:
            base = Path(tmp)
            root = base / 'repo'
            outside = base / 'outside'
            root.mkdir()
            outside.mkdir()
            (outside / 'secret.txt').write_text('secret\n', encoding='utf-8')
            (root / 'real.txt').write_text('hello\n', encoding='utf-8')
            (root / '.git').mkdir()
            (root / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')

            # Target file symlink, parent directory symlink, dangling symlink, ledger symlink.
            (root / 'file_link.txt').symlink_to(outside / 'secret.txt')
            (root / 'dir_link').symlink_to(outside)
            (root / 'dangling.txt').symlink_to(outside / 'does_not_exist.txt')
            (root / '.private/audits').mkdir(parents=True)
            ledger_file = root / '.private/audits/real-ledger.json'
            ledger_file.write_text('{"schema_version": 1, "files": {}}\n', encoding='utf-8')
            ledger_link = root / '.private/audits/link-ledger.json'
            ledger_link.symlink_to(ledger_file)
            root_link = base / 'repo-link'
            root_link.symlink_to(root)

            safe_root = audit.validate_repo_root(root)
            for bad_target in (
                'file_link.txt',
                'dir_link/secret.txt',
                'dangling.txt',
                '../outside/secret.txt',
                'sub/../real.txt',
                'bad\\slash.txt',
                '',
                str(outside / 'secret.txt'),
                '.git/HEAD',
                '.private/audits',
                'missing.txt',
            ):
                with self.subTest(bad_target=bad_target):
                    with self.assertRaises(audit.AuditError):
                        audit.slice_file(safe_root, bad_target, safe_ledger=ledger_file)

            # Ledger cannot audit itself; symlinked root and symlinked ledger must fail.
            with self.assertRaisesRegex(audit.AuditError, 'cannot audit itself'):
                audit.slice_file(safe_root, ledger_file, safe_ledger=ledger_file)
            with self.assertRaisesRegex(audit.AuditError, 'Symlinked'):
                audit.validate_repo_root(root_link)
            with self.assertRaisesRegex(audit.AuditError, 'Symlinked'):
                audit.validate_ledger_path(ledger_link, safe_root)

            # Binary NUL, non-UTF-8, and oversized file rejection.
            (root / 'nul.bin').write_bytes(b'line1\n\x00line2\n')
            (root / 'latin1.bin').write_bytes(b'\xff\xfe\xfd')
            with self.assertRaisesRegex(audit.AuditError, 'NUL'):
                audit.slice_file(safe_root, 'nul.bin')
            with self.assertRaisesRegex(audit.AuditError, 'Non-UTF-8'):
                audit.slice_file(safe_root, 'latin1.bin')
            with mock.patch.object(audit, 'MAX_FILE_BYTES', 3):
                with self.assertRaisesRegex(audit.AuditError, 'exceeds'):
                    audit.slice_file(safe_root, 'real.txt')

            # Record stale file_sha256 / stale window_sha256 / non-canonical bounds rejection.
            rec = _make_records_for_file(root, 'real.txt', ledger=ledger_file)[0]
            for patch_dict, pattern in (
                ({'file_sha256': 'a' * 64}, 'Stale file_sha256'),
                ({'window_sha256': 'b' * 64}, 'Stale window_sha256'),
                ({'start_line': 1, 'end_line': 5}, 'Non-canonical'),
                ({'start_line': True}, 'integers'),
                ({'extra': 1}, 'Record keys invalid'),
            ):
                with self.subTest(pattern=pattern):
                    with self.assertRaisesRegex(audit.AuditError, pattern):
                        audit.record_windows(
                            safe_root, ledger_file, [dict(rec, **patch_dict)]
                        )

            # Exercise macOS /var -> /private/var lexical normalization helper cleanly.
            with mock.patch.object(sys, 'platform', 'darwin'), mock.patch.object(
                Path, 'is_symlink', autospec=True, return_value=True
            ), mock.patch.object(
                Path, 'readlink', autospec=True, return_value=Path('/private/var')
            ):
                norm = audit._normalize_lexical_path(Path('/var/folders/xx/repo'))
                self.assertEqual(norm, Path('/private/var/folders/xx/repo'))


class Audit10LinesGitVerifyAllTests(unittest.TestCase):
    def _git(self, cwd: Path, *args: str) -> str:
        proc = subprocess.run(
            ['git', *args], cwd=cwd, check=True, capture_output=True, text=True
        )
        return proc.stdout.strip()

    def test_verify_all_across_committed_staged_unstaged_untracked_deleted_and_private(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-git-') as tmp:
            root = Path(tmp)
            self._git(root, 'init', '-q', '-b', 'main')
            self._git(root, 'config', 'user.email', 'test@example.com')
            self._git(root, 'config', 'user.name', 'Test User')
            (root / '.gitignore').write_text(
                '/.private/\n.coverage\n.coverage.*\n', encoding='utf-8'
            )
            (root / 'base.py').write_text('base = 0\n', encoding='utf-8')
            (root / 'to_delete.py').write_text('gone = 1\n', encoding='utf-8')
            self._git(root, 'add', '.')
            self._git(root, 'commit', '-q', '-m', 'Initial baseline')
            base_sha = self._git(root, 'rev-parse', 'HEAD')

            # Clean repo with zero changes passes --verify-all without ledger,
            # and fails --verify-all --require-non-empty.
            self.assertEqual(_run_cli(['--root', str(root), '--verify-all'])[0], 0)
            self.assertEqual(
                _run_cli(['--root', str(root), '--verify-all', '--require-non-empty'])[0], 1
            )

            # Switch to feature branch; commit a change, delete a file, stage a file,
            # modify an unstaged file, create an untracked file, and write under .private/.
            self._git(root, 'checkout', '-q', '-b', 'feat/test-wave0')
            (root / 'committed.py').write_text('c = 1\n', encoding='utf-8')
            (root / 'to_delete.py').unlink()
            self._git(root, 'add', '-A')
            self._git(root, 'commit', '-q', '-m', 'Committed feature file')

            (root / 'staged.py').write_text('s = 2\n', encoding='utf-8')
            self._git(root, 'add', 'staged.py')
            (root / 'base.py').write_text('base = 99\n', encoding='utf-8')
            (root / 'untracked.py').write_text('u = 3\n', encoding='utf-8')
            (root / '.coverage').write_bytes(b'SQLite format 3\x00binary')
            (root / '.private/notes').mkdir(parents=True)
            (root / '.private/notes/scratch.bin').write_bytes(b'\x00\xff')

            # Before recording, --verify-all must fail (both with explicit --base and default).
            self.assertEqual(
                _run_cli(['--root', str(root), '--verify-all', '--base', base_sha])[0], 1
            )

            # Record all 4 active changed files; .private/*, .coverage, and deleted to_delete.py
            # must be automatically ignored/skipped.
            all_records: list[dict[str, Any]] = []
            for rel in ('base.py', 'committed.py', 'staged.py', 'untracked.py'):
                all_records.extend(_make_records_for_file(root, rel))
            rec_code, _, rec_err = _run_cli(
                ['--root', str(root), '--record-batch', '-'],
                stdin_text=json.dumps(all_records),
            )
            self.assertEqual(rec_code, 0, rec_err)

            # Both explicit --base and omitted --base (via refs/heads/main merge-base) must pass!
            extra_cases = (['--base', base_sha, '--require-non-empty'], ['--require-non-empty'])
            for extra_args in extra_cases:
                code_ok, out_ok, err_ok = _run_cli(
                    ['--root', str(root), '--json', '--verify-all', *extra_args]
                )
                self.assertEqual(code_ok, 0, err_ok)
                report = json.loads(out_ok)
                self.assertEqual(report['status'], 'passed')
                self.assertEqual(report['verified_file_count'], 4)
                self.assertEqual(report['base_sha'], base_sha)

            # Invalid --base revisions (including flag injection) must fail closed.
            bad_bases = ('--base=deadbeefdeadbeef', '--base=--malicious-flag', '--base=   ')
            for bad_base_arg in bad_bases:
                self.assertEqual(
                    _run_cli(['--root', str(root), '--verify-all', bad_base_arg])[0], 1
                )

            # A dangling untracked symlink MUST NOT be silently skipped as deleted!
            (root / 'dangling_link.py').symlink_to(root / 'nonexistent_target.py')
            sym_code, sym_out, _ = _run_cli(
                ['--root', str(root), '--json', '--verify-all']
            )
            self.assertEqual(sym_code, 1)
            self.assertIn('Symlinked', json.dumps(json.loads(sym_out)['errors']))

    def test_non_git_dir_and_unborn_head_fail_cleanly(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-nongit-') as tmp:
            root = Path(tmp)
            self.assertEqual(_run_cli(['--root', str(root), '--verify-all'])[0], 1)
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            self.assertEqual(_run_cli(['--root', str(root), '--verify-all'])[0], 1)

    def test_additional_defensive_branches_and_single_branch_git(self) -> None:
        with tempfile.TemporaryDirectory(prefix='audit-defensive-') as tmp:
            root = Path(tmp)
            self._git(root, 'init', '-q', '-b', 'trunk')
            self._git(root, 'config', 'user.email', 'test@example.com')
            self._git(root, 'config', 'user.name', 'Test User')
            (root / 'keep.py').write_text('k = 1\n', encoding='utf-8')
            (root / 'unstaged_del.py').write_text('d = 1\n', encoding='utf-8')
            self._git(root, 'add', '.')
            self._git(root, 'commit', '-q', '-m', 'Trunk commit without main branch')

            # Delete tracked file in worktree without staging, create untracked .private file,
            # and store custom ledger inside repo outside .private/.
            (root / 'unstaged_del.py').unlink()
            (root / '.private').mkdir()
            (root / '.private/unignored.txt').write_text('secret\n', encoding='utf-8')
            (root / 'added.py').write_text('a = 1\n', encoding='utf-8')
            custom_ledger = root / 'custom-ledger.json'
            recs = _make_records_for_file(root, 'added.py', ledger=custom_ledger)
            safe_root = audit.validate_repo_root(root)
            audit.record_windows(safe_root, custom_ledger, recs)

            # Verify-all on non-main branch skips deleted file, .private file, and custom ledger!
            code, out, err = _run_cli([
                '--root', str(root), '--ledger', 'custom-ledger.json', '--json', '--verify-all'
            ])
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)['verified_file_count'], 1)

            # Missing file from existing ledger reports missing from review ledger.
            miss = audit.verify_paths(safe_root, custom_ledger, ['keep.py'])
            self.assertEqual(miss['status'], 'failed')
            self.assertIn('missing from review ledger', miss['errors'][0])

            # Corrupt stored window is pruned cleanly when re-recording; corrupt JSON fails.
            tampered = json.loads(custom_ledger.read_text(encoding='utf-8'))
            tampered['files']['added.py']['windows'].append({'corrupt': True})
            custom_ledger.write_text(json.dumps(tampered), encoding='utf-8')
            audit.record_windows(safe_root, custom_ledger, recs)
            verified_after = audit.verify_paths(safe_root, custom_ledger, ['added.py'])
            self.assertEqual(verified_after['status'], 'passed')

            custom_ledger.write_text('{not-json', encoding='utf-8')
            with self.assertRaisesRegex(audit.AuditError, 'Invalid ledger JSON'):
                audit.load_ledger(custom_ledger, allow_missing=False)

            # Root/ledger/batch/type validation guards.
            with self.assertRaisesRegex(audit.AuditError, 'not a directory'):
                audit.validate_repo_root(root / 'keep.py')
            with self.assertRaisesRegex(audit.AuditError, 'Invalid repository root'):
                audit.validate_repo_root(Path('bad\\root'))
            with self.assertRaisesRegex(audit.AuditError, 'Invalid ledger path'):
                audit.validate_ledger_path(Path('../bad.json'), safe_root)
            dir_ledger = root / 'ledger_dir'
            dir_ledger.mkdir()
            with self.assertRaisesRegex(audit.AuditError, 'is a directory'):
                audit.validate_ledger_path(dir_ledger, safe_root)
            with self.assertRaisesRegex(audit.AuditError, 'string or Path'):
                audit.resolve_target_file(safe_root, 123)
            with self.assertRaisesRegex(audit.AuditError, 'JSON object'):
                audit.validate_checks(['not-a-dict'])
            with self.assertRaisesRegex(audit.AuditError, 'SHA-256'):
                audit.validate_sha256('not-hex', 'file')
            with self.assertRaisesRegex(audit.AuditError, 'non-empty list'):
                audit.record_windows(safe_root, custom_ledger, 'not-a-sequence')
            with self.assertRaisesRegex(audit.AuditError, 'JSON object'):
                custom_ledger.unlink()
                audit.record_windows(safe_root, custom_ledger, ['not-a-dict'])

            for bad_batch_arg in ('../escape.json', str(root / 'missing-batch.json')):
                self.assertEqual(
                    _run_cli(['--root', str(root), '--record-batch', bad_batch_arg])[0], 1
                )


if __name__ == '__main__':
    unittest.main()
