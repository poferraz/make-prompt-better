"""Check branch-aware per-module floors against coverage.py JSON output."""
import json
import sys

FLOORS = {
    'lint_context.py': 68,
    'research/benchmark/v4/acumen_eval.py': 85,
    'research/benchmark/v4/aggregate_results.py': 83,
    'research/benchmark/v4/blind_stats_engine.py': 87,
    'research/benchmark/v4/downstream_protocol.py': 85,
    'research/benchmark/v4/downstream_reanalysis.py': 85,
    'research/benchmark/v4/downstream_design.py': 85,
    'research/benchmark/v4/downstream_evaluation.py': 80,
    'research/benchmark/v4/rejudge_saved_outputs.py': 89,
    'research/benchmark/v4/run_ollama_benchmarks.py': 70,
    'research/benchmark/v4/summarize_runs.py': 75,
    'scripts/audit_10lines.py': 85,
    'scripts/check-release.py': 98,
    'scripts/npm_release.py': 80,
    'scripts/public_npm_smoke.py': 75,
    'scripts/review_code.py': 85,
    'scripts/sync_version.py': 85,
    'scripts/validate_repo.py': 90,
    'scripts/verify_repo_standards.py': 85,
}
report = json.load(open(sys.argv[1], encoding='utf-8'))['files']
failed = False
for name, floor in FLOORS.items():
    if name not in report:
        print(f'MISSING coverage: {name}')
        failed = True
        continue
    actual = report[name]['summary']['percent_covered']
    print(f'{name}: {actual:.1f}% (minimum {floor}%)')
    failed |= actual < floor
raise SystemExit(1 if failed else 0)
