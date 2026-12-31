"""Unit tests for research/benchmark/v4/acumen_eval.py."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parent
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))
import acumen_eval  # noqa: E402


class AcumenEvalTests(unittest.TestCase):
    def setUp(self):
        self.smoke = json.loads((BENCH / 'acumen_smoke_tasks.json').read_text(encoding='utf-8'))['tasks']

    def test_zero_cost_env_and_endpoint_guard(self):
        child = acumen_eval.build_zero_cost_child_env({
            'PATH': '/usr/bin',
            'GEMINI_API_KEY': 'secret',
            'OPENAI_API_KEY': 'secret2',
            'ANTHROPIC_API_KEY': 'secret3',
            'OLLAMA_API_KEY': 'secret4',
        })
        for key in acumen_eval.BLOCKED_API_KEY_VARS:
            self.assertNotIn(key, child)
        self.assertEqual(child['MPB_ZERO_API_COST'], '1')
        acumen_eval.assert_zero_api_cost_mode('')
        with self.assertRaises(ValueError):
            acumen_eval.assert_zero_api_cost_mode('https://api.example.com')

    def test_smoke_controls_calibrate_and_freeze(self):
        with tempfile.TemporaryDirectory() as tmp:
            eval_dir = Path(tmp) / 'eval'
            eval_dir.mkdir()
            for split in acumen_eval.SPLITS:
                tasks = [dict(t, split=split) for t in self.smoke]
                (eval_dir / f'{split}.json').write_text(json.dumps({'tasks': tasks}), encoding='utf-8')
            manifest = acumen_eval.calibrate_and_freeze(eval_dir)
            self.assertEqual(manifest['oracle_controls_passed'], 12)
            self.assertGreaterEqual(manifest['defective_controls_passed'], 24)
            verified = acumen_eval.verify_frozen_integrity(eval_dir)
            self.assertEqual(verified['splits'], manifest['splits'])

            staged = acumen_eval.stage_train_only_workspace(eval_dir, Path(tmp) / 'staged')
            self.assertEqual(staged.name, 'train.json')
            self.assertFalse((Path(tmp) / 'staged/valid.json').exists())
            self.assertFalse((Path(tmp) / 'staged/sealed-test.json').exists())

            (eval_dir / 'sealed-test.json').write_text('{"tasks": []}', encoding='utf-8')
            with self.assertRaises(ValueError):
                acumen_eval.verify_frozen_integrity(eval_dir)

    def test_path_guard_blocks_held_out_paths(self):
        for blocked in ('/repo/.private/acumen-eval/valid.json', 'sealed-test.json', 'a/frozen.json'):
            with self.assertRaises(PermissionError):
                acumen_eval.enforce_improver_path_guard(blocked)
        acumen_eval.enforce_improver_path_guard('.private/acumen-eval/train.json')

    def test_grader_taxonomy_and_summaries(self):
        vibe, brain, exact, js = self.smoke
        grades = [
            acumen_eval.grade_response(vibe, vibe['oracle_control']['answer'], skill_loaded=True),
            acumen_eval.grade_response(brain, 'Onboarding via gamification and badge.'),
            acumen_eval.grade_response(exact, '```\n"2"\n```'),
            acumen_eval.grade_response(exact, '9', meta_reason='sandbox_blocked'),
            acumen_eval.grade_response(js, '{"mode": "lite", "target": "x"}', meta_reason='max_turns'),
            acumen_eval.grade_response(vibe, 'Assumption [A1] sqlite test ok', meta_reason='budget'),
            acumen_eval.grade_response(js, 'not json'),
        ]
        summary = acumen_eval.summarize_grades(grades)
        self.assertEqual(summary['invalid_excluded_count'], 1)
        self.assertEqual(summary['reason_counts']['lexical_collapse'], 1)
        self.assertEqual(summary['reason_counts']['format_error'], 2)
        self.assertEqual(summary['skill_loading_rate'], 1.0)

        wrong_exact = acumen_eval.grade_response(
            dict(exact, required_markers=['.*']), '9'
        )
        self.assertEqual(wrong_exact.reason, 'wrong_answer')
        wrapped_exact = acumen_eval.grade_response(exact, '**2**.')
        self.assertEqual(wrapped_exact.reason, 'format_error')
        empty_ans = acumen_eval.grade_response(exact, '   ')
        self.assertEqual(empty_ans.reason, 'no_answer_file')
        dropped_exact = acumen_eval.grade_response(
            dict(exact, required_markers=['missing_token']), '9'
        )
        self.assertEqual(dropped_exact.reason, 'requirement_dropped')
        fenced_json = acumen_eval.grade_response(
            js, '```json\n{"mode": "lite", "target": "x"}\n```'
        )
        self.assertEqual(fenced_json.reason, 'format_error')
        missing_key_json = acumen_eval.grade_response(js, '{"mode": "lite"}')
        self.assertEqual(missing_key_json.reason, 'wrong_answer')
        dropped_json = acumen_eval.grade_response(
            dict(js, required_markers=['special_note']), '{"mode": "lite", "target": "x"}'
        )
        self.assertEqual(dropped_json.reason, 'requirement_dropped')
        few_mechs = acumen_eval.grade_response(
            dict(brain, banned_cliches=[], min_distinct_mechanisms=3),
            '[M1] single mechanism only ' + ' '.join(brain.get('required_markers', [])),
        )
        if few_mechs.requirement_preserved:
            self.assertEqual(few_mechs.reason, 'lexical_collapse')
        mech_task = {
            'id': 'm1',
            'family_id': 'fm1',
            'split': 'train',
            'stratum': 'B_deanchored_brainstorm',
            'prompt': 'p',
            'strong_direct': 's',
            'expected_format': 'rubric_constraints',
            'required_markers': ['mechanism'],
            'min_distinct_mechanisms': 3,
            'oracle_control': {'answer': '[M1] mechanism [M2] mechanism [M3] mechanism'},
            'defective_controls': [{'name': 'one_mech', 'answer': '[M1] mechanism', 'expected_reason': 'lexical_collapse'}],
        }
        self.assertEqual(acumen_eval.grade_response(mech_task, '[M1] mechanism').reason, 'lexical_collapse')
        self.assertEqual(acumen_eval.grade_response(mech_task, 'no marker').reason, 'requirement_dropped')
        for bad_patch in (
            {'split': 'bad'},
            {'stratum': 'bad'},
            {'required_markers': []},
            {'defective_controls': []},
            {'expected_format': 'bad'},
        ):
            with self.assertRaises(ValueError):
                acumen_eval.validate_task(dict(mech_task, **bad_patch))
        with self.assertRaises(ValueError):
            acumen_eval.validate_task({k: v for k, v in mech_task.items() if k != 'prompt'})
        with self.assertRaises(ValueError):
            acumen_eval.validate_task(mech_task, expected_split='valid')
        with self.assertRaises(ValueError):
            acumen_eval.load_split(BENCH, 'unknown')
        with self.assertRaises(FileNotFoundError):
            with tempfile.TemporaryDirectory() as tmp:
                acumen_eval.stage_train_only_workspace(Path(tmp), Path(tmp) / 'out')
        with self.assertRaises(SystemExit):
            acumen_eval.main(['stage-train', '--eval-dir', str(BENCH)])


    def test_paired_stats_and_cli_roundtrip(self):
        records = [
            {
                'model': 'subagent',
                'test_id': f't{i}',
                'task_id': f't{i}',
                'family_id': f'fam{i}',
                'baseline_total': 15 + (i % 2),
                'optimized_total': 20 + (i % 3),
                'baseline_tokens': 200,
                'optimized_tokens': 220,
                'position_swap_consistent': True,
            }
            for i in range(6)
        ]
        out = acumen_eval.summarize_paired_results(records, seed=42)
        self.assertIn('family_cluster_bootstrap', out)
        self.assertGreater(out['family_cluster_bootstrap']['mean'], 0.0)

        with tempfile.TemporaryDirectory() as tmp:
            eval_dir = Path(tmp) / 'eval'
            eval_dir.mkdir()
            for split in acumen_eval.SPLITS:
                tasks = [dict(t, split=split) for t in self.smoke]
                (eval_dir / f'{split}.json').write_text(json.dumps({'tasks': tasks}), encoding='utf-8')
            self.assertEqual(acumen_eval.main(['freeze', '--eval-dir', str(eval_dir)]), 0)
            self.assertEqual(acumen_eval.main(['verify-frozen', '--eval-dir', str(eval_dir)]), 0)
            self.assertEqual(
                acumen_eval.main([
                    'stage-train', '--eval-dir', str(eval_dir),
                    '--dest-dir', str(Path(tmp) / 'out'),
                ]),
                0,
            )


if __name__ == '__main__':
    unittest.main()
