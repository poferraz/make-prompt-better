#!/usr/bin/env python3
"""Synchronize and verify two-tier package and published release metadata."""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, NamedTuple, Sequence

ROOT = Path(__file__).resolve().parents[1]
SEMVER_RE = re.compile(r'^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$')
ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TOML_SECTION_RE = re.compile(r'^\s*\[([^\[\]#]+)\]\s*(?:#.*)?$')
TOML_KV_STR_RE = re.compile(r'^(\s*)([A-Za-z0-9_-]+)(\s*=\s*")([^"\r\n]*)("\s*(?:#.*)?\r?\n?)$')
CITATION_DATE_RE = re.compile(r'(?m)^(date-released: )(\S+)($)')
CHANGELOG_RELEASE_RE = re.compile(r'(?m)^## \[(\d+\.\d+\.\d+)\](?: - (\S+))?[ \t]*$')
CHANGELOG_UNRELEASED_RE = re.compile(r'(?m)^## Unreleased[ \t]*$')
VERSION_TOKEN = r'(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)'


class SyncVersionError(ValueError):
    """Raised when version metadata is malformed, drifted, or unsafe to mutate."""


class RegexSlot(NamedTuple):
    rel_path: str
    label: str
    pattern: re.Pattern[str]
    expected_count: int = 1


def _slot(rel_path: str, label: str, prefix: str, suffix: str, count: int = 1) -> RegexSlot:
    return RegexSlot(
        rel_path=rel_path,
        label=label,
        pattern=re.compile(f'{prefix}{VERSION_TOKEN}{suffix}'),
        expected_count=count,
    )


PACKAGE_TEXT_SLOTS: tuple[RegexSlot, ...] = (
    _slot('CITATION.cff', 'CITATION.cff version', r'(?m)^(version: )', r'($)'),
    _slot('install.sh', 'install.sh VERSION', r'(?m)^(VERSION="v)', r'(")$'),
    _slot(
        'make-prompt-better/SKILL.md',
        'SKILL.md H1 heading',
        r'(?m)^(# Make Prompt Better \(v)',
        r'(\))$',
    ),
    _slot(
        'make-prompt-better/SKILL.md',
        'SKILL.md compiler receipt',
        r'(\[COMPILER RECEIPT // make-prompt-better v)',
        r'(\])',
    ),
    _slot(
        'AGENTS.md',
        'AGENTS.md contract header',
        r'(?m)^(# make-prompt-better Agent Operating Contract \(v)',
        r'(\))$',
    ),
    _slot('CLAUDE.md', 'CLAUDE.md skill version', r'(optimization skill \(`v)', r'(`\))'),
    _slot(
        'make-prompt-better/references/domain-templates.md',
        'domain-templates.md header',
        r'(Reference library for the `make-prompt-better` skill \(v)',
        r'(\)\.)',
    ),
    _slot(
        'research/benchmark/v4/run_ollama_benchmarks.py',
        'run_ollama_benchmarks.py metrics version',
        r'("slug": slug,\n\s*"version": ")',
        r'(",)',
    ),
)

PUBLISHED_TEXT_SLOTS: tuple[RegexSlot, ...] = (
    _slot('README.md', 'README guided npx', r'(?m)^(npx make-prompt-better@)', r'($)'),
    _slot(
        'README.md',
        'README published prose',
        r'(Version )',
        r'( is the published package\.)',
    ),
    _slot(
        'README.md',
        'README scripted install',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( install --runtime codex --project --copy)$',
    ),
    _slot(
        'README.md',
        'README scripted check',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( check --runtime codex --project --copy)$',
    ),
    _slot(
        'README.md',
        'README git clone tag',
        r'(?m)^(git clone --branch v)',
        r'( --depth 1 https://github\.com/poferraz/make-prompt-better\.git)$',
    ),
    _slot(
        'README.md',
        'README release link',
        r'(\[Source release\]\(https://github\.com/poferraz/make-prompt-better/releases/tag/v)',
        r'(\))',
    ),
    _slot(
        'docs/quickstart.md',
        'quickstart npx install',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( install --runtime codex --global --copy)$',
    ),
    _slot(
        'docs/quickstart.md',
        'quickstart npx check',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( check --runtime codex --global --copy)$',
    ),
    _slot(
        'docs/quickstart.md',
        'quickstart release label',
        r'(Install the \[v)',
        r'( source release\]\()',
    ),
    _slot(
        'docs/quickstart.md',
        'quickstart release URL',
        r'( source release\]\(https://github\.com/poferraz/make-prompt-better/releases/tag/v)',
        r'(\):)',
    ),
    _slot(
        'docs/quickstart.md',
        'quickstart git clone tag',
        r'(?m)^(git clone --branch v)',
        r'( --depth 1 https://github\.com/poferraz/make-prompt-better\.git)$',
    ),
    _slot(
        'docs/installation.md',
        'installation published prose',
        r'(The published release is v)',
        r'(\.)',
    ),
    _slot(
        'docs/installation.md',
        'installation npx install',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( install --runtime codex --global --copy)$',
    ),
    _slot(
        'docs/installation.md',
        'installation npx check (install & update)',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( check --runtime codex --global --copy)$',
        count=2,
    ),
    _slot(
        'docs/installation.md',
        'installation npx update',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( update --runtime codex --global --copy)$',
    ),
    _slot(
        'docs/installation.md',
        'installation future release prose',
        r'(For a future release, replace `)',
        r'(` in both commands with the desired published version\.)',
    ),
    _slot(
        'docs/installation.md',
        'installation npx uninstall dry-run',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( uninstall --runtime codex --global --dry-run)$',
    ),
    _slot(
        'docs/installation.md',
        'installation npx uninstall',
        r'(?m)^(npx --yes make-prompt-better@)',
        r'( uninstall --runtime codex --global)$',
    ),
    _slot(
        'docs/installation.md',
        'installation select tag prose',
        r'(Select v)',
        r'( with these commands:)',
    ),
    _slot(
        'docs/installation.md',
        'installation git fetch tag',
        r'(?m)^(git fetch --depth 1 origin tag v)',
        r'($)',
    ),
    _slot(
        'docs/installation.md',
        'installation git switch tag',
        r'(?m)^(git switch --detach v)',
        r'($)',
    ),
    _slot(
        'docs/installation.md',
        'installation different release prose',
        r'(For a different release, replace `v)',
        r'(` in both Git commands with its published tag\.)',
    ),
)

PACKAGE_JSON_FILES: tuple[str, ...] = (
    'package.json',
    '.claude-plugin/plugin.json',
    '.claude-plugin/marketplace.json',
)


def parse_semver(version: Any) -> tuple[int, int, int]:
    if not isinstance(version, str):
        raise SyncVersionError(f'Version must be a string, got {version!r}')
    match = SEMVER_RE.fullmatch(version)
    if match is None:
        raise SyncVersionError(f'Invalid strict SemVer (expected X.Y.Z): {version!r}')
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def validate_iso_date(value: Any) -> str:
    if not isinstance(value, str) or not ISO_DATE_RE.fullmatch(value):
        raise SyncVersionError(f'Invalid ISO date (expected YYYY-MM-DD): {value!r}')
    try:
        datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise SyncVersionError(f'Invalid calendar date: {value!r}') from exc
    return value


def _validate_root(root: Path) -> Path:
    if root.is_symlink():
        raise SyncVersionError(f'Refusing symlinked repository root: {root}')
    if not root.exists() or not root.is_dir():
        raise SyncVersionError(f'Repository root is not an existing directory: {root}')
    return root.resolve(strict=True)


def _safe_surface_path(root: Path, rel_path: str) -> Path:
    resolved_root = _validate_root(root)
    if not rel_path or '\x00' in rel_path or '\\' in rel_path:
        raise SyncVersionError(f'Invalid relative surface path: {rel_path!r}')
    rel_obj = Path(rel_path)
    if rel_obj.is_absolute() or '..' in rel_obj.parts:
        raise SyncVersionError(f'Unsafe relative surface path: {rel_path!r}')
    current = resolved_root
    for part in rel_obj.parts:
        current = current / part
        if current.is_symlink():
            raise SyncVersionError(f'Refusing symlinked release surface: {rel_path}')
    if not current.exists() or not current.is_file():
        raise SyncVersionError(f'Missing release surface file: {rel_path}')
    resolved_target = current.resolve(strict=True)
    if not resolved_target.is_relative_to(resolved_root):
        raise SyncVersionError(f'Release surface escapes repository root: {rel_path}')
    return current


def _read_surface(root: Path, rel_path: str) -> str:
    path = _safe_surface_path(root, rel_path)
    try:
        return path.read_text(encoding='utf-8')
    except (OSError, UnicodeDecodeError) as exc:
        raise SyncVersionError(f'Failed reading {rel_path}: {exc}') from exc


def atomic_write_text(path: Path, content: str) -> None:
    if path.is_symlink() or path.parent.is_symlink():
        raise SyncVersionError(f'Refusing atomic write through symlink: {path}')
    existing_mode = stat.S_IMODE(path.lstat().st_mode) if path.exists() else 0o644
    fd, tmp_name = tempfile.mkstemp(prefix=f'.{path.name}.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(tmp_name, existing_mode)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)


def parse_pyproject_metadata(text: str) -> dict[str, str]:
    section = ''
    found: dict[str, str] = {}
    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        sec_match = TOML_SECTION_RE.match(raw_line)
        if sec_match is not None:
            section = sec_match.group(1).strip()
            continue
        kv_match = TOML_KV_STR_RE.match(raw_line)
        if kv_match is None:
            continue
        key, val = kv_match.group(2), kv_match.group(4)
        target_field: str | None = None
        if section == 'project' and key == 'version':
            target_field = 'project_version'
        elif section == 'tool.make-prompt-better':
            if key not in {'published_version', 'release_state'}:
                raise SyncVersionError(
                    f'Unexpected key {key!r} in [tool.make-prompt-better] at line {line_no}'
                )
            target_field = key
        if target_field is not None:
            if target_field in found:
                raise SyncVersionError(
                    f'Duplicate {target_field} in pyproject.toml at line {line_no}'
                )
            found[target_field] = val

    required = ('project_version', 'published_version', 'release_state')
    missing = [field for field in required if field not in found]
    if missing:
        raise SyncVersionError(f'pyproject.toml missing required metadata: {", ".join(missing)}')
    parse_semver(found['project_version'])
    parse_semver(found['published_version'])
    if found['release_state'] not in {'released', 'dev'}:
        raise SyncVersionError(
            f'Invalid release_state in pyproject.toml: {found["release_state"]!r}'
        )
    return found


def update_pyproject_metadata(
    text: str,
    *,
    project_version: str,
    published_version: str,
    release_state: str,
) -> str:
    parse_semver(project_version)
    parse_semver(published_version)
    if release_state not in {'released', 'dev'}:
        raise SyncVersionError(f'Invalid release_state: {release_state!r}')
    parse_pyproject_metadata(text)

    section = ''
    counts = {'project_version': 0, 'published_version': 0, 'release_state': 0}
    out_lines: list[str] = []
    for raw_line in text.splitlines(keepends=True):
        sec_match = TOML_SECTION_RE.match(raw_line)
        if sec_match is not None:
            section = sec_match.group(1).strip()
            out_lines.append(raw_line)
            continue
        kv_match = TOML_KV_STR_RE.match(raw_line)
        if kv_match is not None:
            indent, key, sep, _, tail = kv_match.groups()
            if section == 'project' and key == 'version':
                out_lines.append(f'{indent}{key}{sep}{project_version}{tail}')
                counts['project_version'] += 1
                continue
            if section == 'tool.make-prompt-better' and key == 'published_version':
                out_lines.append(f'{indent}{key}{sep}{published_version}{tail}')
                counts['published_version'] += 1
                continue
            if section == 'tool.make-prompt-better' and key == 'release_state':
                out_lines.append(f'{indent}{key}{sep}{release_state}{tail}')
                counts['release_state'] += 1
                continue
        out_lines.append(raw_line)

    if any(count != 1 for count in counts.values()):
        raise SyncVersionError(f'Failed updating pyproject.toml metadata cleanly: {counts}')
    return ''.join(out_lines)


def _extract_json_version(rel_path: str, text: str) -> str:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SyncVersionError(f'Invalid JSON in {rel_path}: {exc}') from exc
    if not isinstance(payload, dict):
        raise SyncVersionError(f'Expected JSON object in {rel_path}')
    if rel_path == '.claude-plugin/marketplace.json':
        plugins = payload.get('plugins')
        if (
            not isinstance(plugins, list)
            or len(plugins) != 1
            or not isinstance(plugins[0], dict)
        ):
            raise SyncVersionError(f'Missing plugins[0] object in {rel_path}')
        raw_plugin_ver = plugins[0].get('version')
        if not isinstance(raw_plugin_ver, str):
            raise SyncVersionError(f'Missing plugins[0].version in {rel_path}')
        version = raw_plugin_ver
    else:
        raw_ver = payload.get('version')
        if not isinstance(raw_ver, str):
            raise SyncVersionError(f'Missing string version in {rel_path}')
        version = raw_ver
    parse_semver(version)
    return version


def _update_json_version(rel_path: str, text: str, new_version: str) -> str:
    parse_semver(new_version)
    _extract_json_version(rel_path, text)
    payload = json.loads(text)
    if rel_path == '.claude-plugin/marketplace.json':
        payload['plugins'][0]['version'] = new_version
    else:
        payload['version'] = new_version
    return json.dumps(payload, indent=2) + '\n'


def _check_slots(
    texts: dict[str, str],
    slots: Sequence[RegexSlot],
    expected_version: str,
) -> None:
    for slot in slots:
        content = texts[slot.rel_path]
        matches = list(slot.pattern.finditer(content))
        if len(matches) != slot.expected_count:
            raise SyncVersionError(
                f'{slot.rel_path} ({slot.label}): expected {slot.expected_count} match(es), '
                f'found {len(matches)}'
            )
        for match in matches:
            actual = match.group(2)
            if actual != expected_version:
                raise SyncVersionError(
                    f'{slot.rel_path} ({slot.label}): expected v={expected_version}, '
                    f'found v={actual}'
                )


def _apply_slots(
    texts: dict[str, str],
    slots: Sequence[RegexSlot],
    new_version: str,
) -> None:
    parse_semver(new_version)
    for slot in slots:
        content = texts[slot.rel_path]
        updated, count = slot.pattern.subn(
            lambda m: f'{m.group(1)}{new_version}{m.group(3)}',
            content,
        )
        if count != slot.expected_count:
            raise SyncVersionError(
                f'{slot.rel_path} ({slot.label}): expected to update {slot.expected_count} '
                f'occurrence(s), updated {count}'
            )
        texts[slot.rel_path] = updated


def _check_citation_date(citation_text: str) -> str:
    matches = list(CITATION_DATE_RE.finditer(citation_text))
    if len(matches) != 1:
        raise SyncVersionError(
            f'CITATION.cff: expected 1 date-released line, found {len(matches)}'
        )
    return validate_iso_date(matches[0].group(2))


def _update_citation_date(citation_text: str, release_date: str) -> str:
    validate_iso_date(release_date)
    _check_citation_date(citation_text)
    updated, count = CITATION_DATE_RE.subn(
        lambda m: f'{m.group(1)}{release_date}{m.group(3)}',
        citation_text,
    )
    if count != 1:
        raise SyncVersionError('CITATION.cff: failed updating date-released')
    return updated


def check_changelog(
    text: str,
    *,
    package_version: str,
    published_version: str,
    release_state: str,
) -> list[str]:
    release_matches = list(CHANGELOG_RELEASE_RE.finditer(text))
    if not release_matches:
        raise SyncVersionError('CHANGELOG.md contains no numbered release headings')
    versions: list[str] = []
    for match in release_matches:
        ver = match.group(1)
        parse_semver(ver)
        if match.group(2) is not None:
            validate_iso_date(match.group(2))
        versions.append(ver)

    if versions[0] != published_version:
        raise SyncVersionError(
            f'CHANGELOG.md top release [{versions[0]}] does not match '
            f'published_version {published_version}'
        )

    unreleased_matches = list(CHANGELOG_UNRELEASED_RE.finditer(text))
    if len(unreleased_matches) > 1:
        raise SyncVersionError('CHANGELOG.md contains multiple ## Unreleased headings')
    if unreleased_matches and unreleased_matches[0].start() > release_matches[0].start():
        raise SyncVersionError('CHANGELOG.md ## Unreleased must precede numbered releases')

    if release_state == 'dev':
        if not unreleased_matches:
            raise SyncVersionError('CHANGELOG.md must include ## Unreleased when in dev state')
        if package_version != published_version and package_version in versions:
            raise SyncVersionError(
                f'CHANGELOG.md already lists [{package_version}] while release_state is dev'
            )
    return versions


def ensure_changelog_unreleased(text: str) -> str:
    release_matches = list(CHANGELOG_RELEASE_RE.finditer(text))
    if not release_matches:
        raise SyncVersionError('CHANGELOG.md contains no numbered release headings')
    unreleased_matches = list(CHANGELOG_UNRELEASED_RE.finditer(text))
    if len(unreleased_matches) > 1:
        raise SyncVersionError('CHANGELOG.md contains multiple ## Unreleased headings')
    first_release_pos = release_matches[0].start()
    if unreleased_matches:
        if unreleased_matches[0].start() > first_release_pos:
            raise SyncVersionError('CHANGELOG.md ## Unreleased must precede numbered releases')
        return text
    return f'{text[:first_release_pos]}## Unreleased\n\n{text[first_release_pos:]}'


def promote_changelog_release(text: str, new_version: str, release_date: str) -> str:
    parse_semver(new_version)
    validate_iso_date(release_date)
    release_matches = list(CHANGELOG_RELEASE_RE.finditer(text))
    if not release_matches:
        raise SyncVersionError('CHANGELOG.md contains no numbered release headings')
    versions = [m.group(1) for m in release_matches]
    if new_version in versions:
        raise SyncVersionError(f'CHANGELOG.md already contains release [{new_version}]')
    first_release_pos = release_matches[0].start()
    unreleased_matches = list(CHANGELOG_UNRELEASED_RE.finditer(text))
    if len(unreleased_matches) > 1:
        raise SyncVersionError('CHANGELOG.md contains multiple ## Unreleased headings')

    if unreleased_matches:
        unrel = unreleased_matches[0]
        if unrel.start() > first_release_pos:
            raise SyncVersionError('CHANGELOG.md ## Unreleased must precede numbered releases')
        body = text[unrel.end() : first_release_pos].strip()
        replacement = (
            f'## Unreleased\n\n## [{new_version}] - {release_date}\n\n{body}\n\n'
            if body
            else f'## Unreleased\n\n## [{new_version}] - {release_date}\n\n'
        )
        return f'{text[:unrel.start()]}{replacement}{text[first_release_pos:]}'

    replacement = f'## Unreleased\n\n## [{new_version}] - {release_date}\n\n'
    return f'{text[:first_release_pos]}{replacement}{text[first_release_pos:]}'


def _check_cli_version(safe_root: Path, expected_package_version: str) -> None:
    cli_path = _safe_surface_path(safe_root, 'bin/cli.mjs')
    try:
        proc = subprocess.run(
            ['node', str(cli_path), '--version'],
            cwd=safe_root,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SyncVersionError(f'Failed executing node bin/cli.mjs --version: {exc}') from exc
    if proc.returncode != 0:
        raise SyncVersionError(
            f'node bin/cli.mjs --version failed (exit {proc.returncode}): {proc.stderr.strip()}'
        )
    actual = proc.stdout.strip()
    if actual != expected_package_version:
        raise SyncVersionError(
            f'CLI --version mismatch: expected {expected_package_version}, got {actual!r}'
        )


def _check_git_tags(
    safe_root: Path,
    *,
    published_version: str,
    release_state: str,
    changelog_versions: Sequence[str],
    require_tag: bool,
) -> None:
    git_entry = safe_root / '.git'
    if git_entry.is_symlink():
        raise SyncVersionError(f'Refusing symlinked .git metadata: {git_entry}')
    if not git_entry.exists():
        if require_tag:
            raise SyncVersionError('Cannot verify git tags: .git directory is absent')
        return

    try:
        proc = subprocess.run(
            ['git', 'tag', '-l'],
            cwd=safe_root,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SyncVersionError(f'Failed listing git tags: {exc}') from exc
    if proc.returncode != 0:
        raise SyncVersionError(f'git tag -l failed: {proc.stderr.strip()}')

    semver_tags: dict[str, tuple[int, int, int]] = {}
    for raw_tag in proc.stdout.splitlines():
        tag = raw_tag.strip()
        if not tag.startswith('v'):
            continue
        try:
            semver_tags[tag] = parse_semver(tag[1:])
        except SyncVersionError:
            continue

    pub_tag = f'v{published_version}'
    if require_tag:
        if pub_tag not in semver_tags:
            raise SyncVersionError(f'Required git tag {pub_tag} is missing')
        return

    if not semver_tags:
        return

    if release_state == 'dev':
        if pub_tag not in semver_tags:
            raise SyncVersionError(
                f'Published release tag {pub_tag} is missing from local git tags'
            )
        return

    if pub_tag in semver_tags:
        return

    max_tagged = max(semver_tags.values())
    is_newer = parse_semver(published_version) > max_tagged
    predecessor_tagged = (
        len(changelog_versions) < 2 or f'v{changelog_versions[1]}' in semver_tags
    )
    if not (is_newer and predecessor_tagged):
        raise SyncVersionError(
            f'Release tag {pub_tag} is missing from git tags (and not a valid successor release)'
        )


def _all_tracked_surface_paths() -> tuple[str, ...]:
    ordered: list[str] = [
        *PACKAGE_JSON_FILES,
        'pyproject.toml',
        'CHANGELOG.md',
    ]
    for slot in (*PACKAGE_TEXT_SLOTS, *PUBLISHED_TEXT_SLOTS):
        if slot.rel_path not in ordered:
            ordered.append(slot.rel_path)
    return tuple(ordered)


def check_repository(root: Path, *, require_tag: bool = False) -> dict[str, str]:
    safe_root = _validate_root(root)
    texts = {rel: _read_surface(safe_root, rel) for rel in _all_tracked_surface_paths()}

    package_version = _extract_json_version('package.json', texts['package.json'])
    for json_rel in PACKAGE_JSON_FILES[1:]:
        other_ver = _extract_json_version(json_rel, texts[json_rel])
        if other_ver != package_version:
            raise SyncVersionError(
                f'{json_rel}: expected version {package_version}, found {other_ver}'
            )

    toml_meta = parse_pyproject_metadata(texts['pyproject.toml'])
    if toml_meta['project_version'] != package_version:
        raise SyncVersionError(
            f'pyproject.toml [project].version ({toml_meta["project_version"]}) '
            f'does not match package.json ({package_version})'
        )
    published_version = toml_meta['published_version']
    release_state = toml_meta['release_state']

    if release_state == 'released' and package_version != published_version:
        raise SyncVersionError(
            f'release_state is "released" but package_version ({package_version}) != '
            f'published_version ({published_version})'
        )
    if release_state == 'dev' and parse_semver(package_version) < parse_semver(published_version):
        raise SyncVersionError(
            f'package_version ({package_version}) cannot be lower than '
            f'published_version ({published_version})'
        )

    _check_citation_date(texts['CITATION.cff'])
    _check_slots(texts, PACKAGE_TEXT_SLOTS, package_version)
    _check_slots(texts, PUBLISHED_TEXT_SLOTS, published_version)
    changelog_versions = check_changelog(
        texts['CHANGELOG.md'],
        package_version=package_version,
        published_version=published_version,
        release_state=release_state,
    )
    _check_cli_version(safe_root, package_version)
    _check_git_tags(
        safe_root,
        published_version=published_version,
        release_state=release_state,
        changelog_versions=changelog_versions,
        require_tag=require_tag,
    )
    return {
        'package_version': package_version,
        'published_version': published_version,
        'release_state': release_state,
    }


def prepare_dev(root: Path, target_version: str = '') -> dict[str, str]:
    safe_root = _validate_root(root)
    texts = {rel: _read_surface(safe_root, rel) for rel in _all_tracked_surface_paths()}
    toml_meta = parse_pyproject_metadata(texts['pyproject.toml'])
    published_version = toml_meta['published_version']
    current_package_version = _extract_json_version('package.json', texts['package.json'])
    next_package_version = target_version if target_version else current_package_version
    parse_semver(next_package_version)

    if parse_semver(next_package_version) < parse_semver(published_version):
        raise SyncVersionError(
            f'Cannot prepare dev version {next_package_version} below '
            f'published_version {published_version}'
        )

    for json_rel in PACKAGE_JSON_FILES:
        texts[json_rel] = _update_json_version(json_rel, texts[json_rel], next_package_version)
    texts['pyproject.toml'] = update_pyproject_metadata(
        texts['pyproject.toml'],
        project_version=next_package_version,
        published_version=published_version,
        release_state='dev',
    )
    _apply_slots(texts, PACKAGE_TEXT_SLOTS, next_package_version)
    _check_slots(texts, PUBLISHED_TEXT_SLOTS, published_version)
    texts['CHANGELOG.md'] = ensure_changelog_unreleased(texts['CHANGELOG.md'])
    check_changelog(
        texts['CHANGELOG.md'],
        package_version=next_package_version,
        published_version=published_version,
        release_state='dev',
    )

    for rel, updated_content in texts.items():
        surface_path = _safe_surface_path(safe_root, rel)
        if surface_path.read_text(encoding='utf-8') != updated_content:
            atomic_write_text(surface_path, updated_content)

    return check_repository(safe_root)


def cut_release(root: Path, new_version: str, release_date: str | None = None) -> dict[str, str]:
    parse_semver(new_version)
    effective_date = (
        datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')
        if release_date is None
        else validate_iso_date(release_date)
    )
    safe_root = _validate_root(root)
    texts = {rel: _read_surface(safe_root, rel) for rel in _all_tracked_surface_paths()}
    toml_meta = parse_pyproject_metadata(texts['pyproject.toml'])
    published_version = toml_meta['published_version']
    current_package_version = _extract_json_version('package.json', texts['package.json'])

    if parse_semver(new_version) <= parse_semver(published_version):
        raise SyncVersionError(
            f'New release {new_version} must exceed published_version {published_version}'
        )
    if parse_semver(new_version) < parse_semver(current_package_version):
        raise SyncVersionError(
            f'New release {new_version} cannot downgrade package_version {current_package_version}'
        )

    for json_rel in PACKAGE_JSON_FILES:
        texts[json_rel] = _update_json_version(json_rel, texts[json_rel], new_version)
    texts['pyproject.toml'] = update_pyproject_metadata(
        texts['pyproject.toml'],
        project_version=new_version,
        published_version=new_version,
        release_state='released',
    )
    _apply_slots(texts, PACKAGE_TEXT_SLOTS, new_version)
    _apply_slots(texts, PUBLISHED_TEXT_SLOTS, new_version)
    texts['CITATION.cff'] = _update_citation_date(texts['CITATION.cff'], effective_date)
    texts['CHANGELOG.md'] = promote_changelog_release(
        texts['CHANGELOG.md'], new_version, effective_date
    )
    check_changelog(
        texts['CHANGELOG.md'],
        package_version=new_version,
        published_version=new_version,
        release_state='released',
    )

    for rel, updated_content in texts.items():
        surface_path = _safe_surface_path(safe_root, rel)
        if surface_path.read_text(encoding='utf-8') != updated_content:
            atomic_write_text(surface_path, updated_content)

    return check_repository(safe_root)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='Repository root directory')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        '--check',
        action='store_true',
        help='Verify package and published release metadata consistency (default)',
    )
    mode.add_argument(
        '--prepare-dev',
        nargs='?',
        const='',
        default=None,
        metavar='X.Y.Z',
        help='Switch repository to dev state (optionally bumping package surfaces to X.Y.Z)',
    )
    mode.add_argument(
        '--cut-release',
        default=None,
        metavar='X.Y.Z',
        help='Promote package and published surfaces and CHANGELOG.md to release X.Y.Z',
    )
    parser.add_argument(
        '--date',
        default=None,
        metavar='YYYY-MM-DD',
        help='Release date for --cut-release (defaults to current UTC date)',
    )
    parser.add_argument(
        '--require-tag',
        action='store_true',
        help='Require git tag v<published_version> to exist locally during --check',
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.date is not None and args.cut_release is None:
            raise SyncVersionError('--date may only be used with --cut-release')
        if args.require_tag and (args.prepare_dev is not None or args.cut_release is not None):
            raise SyncVersionError('--require-tag may only be used with --check')

        if args.prepare_dev is not None:
            state = prepare_dev(args.root, args.prepare_dev)
            print(
                f'[PASS] Prepared dev metadata: package v{state["package_version"]}, '
                f'published tag v{state["published_version"]}'
            )
            return 0

        if args.cut_release is not None:
            state = cut_release(args.root, args.cut_release, release_date=args.date)
            print(f'[PASS] Cut release metadata for v{state["published_version"]}')
            return 0

        state = check_repository(args.root, require_tag=args.require_tag)
        if state['release_state'] == 'dev':
            print(
                f'[PASS] Release metadata and CLI agree on v{state["package_version"]} '
                f'(dev; published tag v{state["published_version"]})'
            )
        else:
            print(f'[PASS] Release metadata and CLI agree on v{state["package_version"]}')
        return 0
    except SyncVersionError as exc:
        print(f'[FAIL] {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
