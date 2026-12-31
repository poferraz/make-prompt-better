#!/usr/bin/env python3
"""Check the public release surfaces without network access or dependencies."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sync_version  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

raise SystemExit(sync_version.main(['--root', str(ROOT), '--check']))
