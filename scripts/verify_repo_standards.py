#!/usr/bin/env python3
"""Deterministic outside-judge repository standards verifier (repo-factory aligned)."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REQUIRED_FILES = (
    'README.md', 'LICENSE', 'CODE_OF_CONDUCT.md', 'SECURITY.md', 'SUPPORT.md',
    'CHANGELOG.md', 'AGENTS.md', 'CLAUDE.md', 'package.json', 'pyproject.toml',
    '.editorconfig', '.gitignore', '.github/CONTRIBUTING.md',
    '.github/PULL_REQUEST_TEMPLATE.md', '.github/dependabot.yml',
    '.github/ISSUE_TEMPLATE/bug_report.yml',
    '.github/ISSUE_TEMPLATE/feature_request.yml',
    '.github/ISSUE_TEMPLATE/config.yml',
    '.github/workflows/validate-skill.yml',
    '.github/workflows/continuous-review.yml',
    '.github/workflows/recurring-tests.yml',
    '.github/workflows/scorecard.yml',
    'make-prompt-better/SKILL.md',
    'make-prompt-better/LICENSE',
    'assets/prompt-study.svg',
)

SKIP_DIRS = {'.git', '.private', 'node_modules', '.venv', '__pycache__', 'dist', 'build'}
TEXT_SUFFIXES = {'.md', '.txt', '.py', '.mjs', '.js', '.json', '.toml', '.yml', '.yaml', '.svg'}
JINJA_TOKENS = ('{{', '}}', '{%', '%}')
SEMVER_RE = re.compile(r'^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$')
FRONTMATTER_RE = re.compile(
    r'^---\nname: make-prompt-better\ndescription: "(Use when [^\n:"]+)"\n---\n'
)
HEX_COLOR_RE = re.compile(r'#[0-9A-Fa-f]{6}\b')
HYGIENE_RE = (
    ('local macOS path', re.compile(r'/Users/[A-Za-z0-9_.-]+/')),
    ('local Linux path', re.compile(r'/home/[A-Za-z0-9_.-]+/')),
    ('local file URI link', re.compile(r'file:///[^\s)`"\'<>]+')),
    ('private key block', re.compile(r'BEGIN [A-Z0-9 ]*PRIVATE KEY-----')),
)
HYGIENE_EXEMPT_PREFIXES = ('tests/', 'scripts/verify_repo_standards.py', 'scripts/npm_release.py')


def rel_luminance(hex_color: str) -> float:
    h = hex_color.lstrip('#')
    rgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(bg: str, fg: str) -> float:
    l1, l2 = rel_luminance(bg), rel_luminance(fg)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def check_svg_assets(root: Path, failures: list[str], notes: list[str]) -> None:
    svg_path = root / 'assets/prompt-study.svg'
    if not svg_path.is_file():
        return
    svg = svg_path.read_text(encoding='utf-8', errors='replace')
    if '@import' in svg:
        failures.append('external @import font found in assets/prompt-study.svg')
    pairs = (('#fafaf8', '#141413'), ('#e6e9d8', '#5e6c58'))
    for bg, fg in pairs:
        if bg in svg.lower() and fg in svg.lower():
            ratio = contrast_ratio(bg, fg)
            notes.append(f'contrast assets/prompt-study.svg {fg}/{bg}={ratio:.2f}:1')
            if ratio < 4.5:
                failures.append(f'WCAG AA contrast < 4.5:1 ({fg} on {bg}={ratio:.2f}:1)')
    if not HEX_COLOR_RE.search(svg):
        failures.append('no hex colors detected in assets/prompt-study.svg')


def check_manifests(root: Path, failures: list[str]) -> None:
    pkg_path = root / 'package.json'
    if pkg_path.is_file():
        try:
            pkg = json.loads(pkg_path.read_text(encoding='utf-8'))
        except json.JSONDecodeError:
            failures.append('invalid JSON in package.json')
            return
        if not SEMVER_RE.match(str(pkg.get('version', ''))):
            failures.append('package.json version is not valid SemVer')
        for key in ('name', 'description', 'license', 'repository'):
            if not pkg.get(key):
                failures.append(f'package.json missing required field: {key}')
        if len(pkg.get('keywords', [])) < 3:
            failures.append('package.json needs at least 3 keywords')
    pyproj_path = root / 'pyproject.toml'
    if pyproj_path.is_file():
        pyproj = pyproj_path.read_text(encoding='utf-8')
        for marker in ('keywords =', '[project.urls]', 'Repository ='):
            if marker not in pyproj:
                failures.append(f'pyproject.toml missing metadata marker: {marker}')


def check_skill_frontmatter(root: Path, failures: list[str]) -> None:
    skill_path = root / 'make-prompt-better/SKILL.md'
    if not skill_path.is_file():
        return
    text = skill_path.read_text(encoding='utf-8')
    match = FRONTMATTER_RE.match(text)
    if not match or len(match.group(1)) >= 450:
        failures.append('make-prompt-better/SKILL.md violates 2-field [I2] frontmatter')
    if len(skill_path.read_bytes()) > 15000:
        failures.append('make-prompt-better/SKILL.md exceeds 15,000-byte cap')


def find_hygiene_issue(text: str) -> str | None:
    for label, pattern in HYGIENE_RE:
        if pattern.search(text):
            return label
    return None


def scan_tree(root: Path, failures: list[str], notes: list[str]) -> None:
    scanned = 0
    for path in sorted(root.rglob('*')):
        rel = path.relative_to(root).as_posix()
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_symlink() or not path.is_file():
            continue
        if path.name == '.env' or (path.name.startswith('.env.') and path.name != '.env.example'):
            failures.append(f'forbidden env file present: {rel}')
            continue
        if path.suffix not in TEXT_SUFFIXES:
            continue
        scanned += 1
        text = path.read_text(encoding='utf-8', errors='replace')
        if rel.startswith('.github/workflows/'):
            cleaned = re.sub(r'\$\{\{.*?\}\}', '', text)
            if any(tok in cleaned for tok in JINJA_TOKENS):
                failures.append(f'unrendered Jinja syntax left in {rel}')
        if not rel.startswith(HYGIENE_EXEMPT_PREFIXES) and path.suffix != '.md':
            issue = find_hygiene_issue(text)
            if issue:
                failures.append(f'hygiene ({issue}) matched in {rel}')
    notes.append(f'scanned={scanned} files')


def check_remote_seo(repo: str, failures: list[str], notes: list[str]) -> None:
    proc = subprocess.run(
        ['gh', 'repo', 'view', repo, '--json', 'description,repositoryTopics,isPrivate'],
        capture_output=True, text=True, timeout=15,
    )
    if proc.returncode != 0:
        failures.append(f'gh repo view failed for {repo}')
        return
    data = json.loads(proc.stdout)
    desc = str(data.get('description') or '')
    topics = data.get('repositoryTopics') or []
    notes.append(f'remote={repo} desc_len={len(desc)} topics={len(topics)}')
    if not desc or len(desc) > 160:
        failures.append(f'remote description length invalid ({len(desc)}; want 1..160)')
    if not 5 <= len(topics) <= 10:
        failures.append(f'remote topic count invalid ({len(topics)}; want 5..10)')


def check_target(root: Path, check_remote: str | None = None) -> tuple[list[str], list[str]]:
    failures: list[str] = []
    notes: list[str] = []
    if not root.is_dir():
        return [f'target directory does not exist: {root}'], notes
    for rel in REQUIRED_FILES:
        if not (root / rel).is_file():
            failures.append(f'missing required file: {rel}')
    check_manifests(root, failures)
    check_skill_frontmatter(root, failures)
    check_svg_assets(root, failures, notes)
    scan_tree(root, failures, notes)
    if check_remote:
        check_remote_seo(check_remote, failures, notes)
    return failures, notes


def write_check_report(path: Path, failures: list[str], notes: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = 'pass' if not failures else f'fail: {failures[0]}'
    lines = [header, '', '## Details'] + [f'- {n}' for n in notes]
    if failures:
        lines += ['', '## Failures'] + [f'- {f}' for f in failures]
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target_dir', nargs='?', type=Path,
                        default=Path(__file__).resolve().parents[1])
    parser.add_argument('--check-out', type=Path)
    parser.add_argument('--check-remote', default='')
    args = parser.parse_args(argv)
    failures, notes = check_target(args.target_dir.resolve(), args.check_remote or None)
    if args.check_out:
        write_check_report(args.check_out, failures, notes)
    for note in notes:
        print(f'[info] {note}')
    if failures:
        print(f'FAIL ({len(failures)} issue(s)):')
        for item in failures:
            print(f'- {item}')
        return 1
    print('pass: repository standards verified')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
