"""Sprint 1049 (pre-launch order 39, item 39F): a local image build leaves local-only files out.

Order 19 (item 14): a local ``docker build backend/`` copied the developer's git-ignored ``venv/``
into the image, because ``backend/.dockerignore`` did not exclude it. The host builds from git,
where it doesn't exist, so production was unaffected; a local build measured the wrong image.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

_BACKEND = Path(__file__).resolve().parent.parent

LOCAL_ONLY = [
    "venv/",
    ".venv/",
    "env/",
    ".ruff_cache/",
    ".hypothesis/",
    "_pytest_tmp/",
    "htmlcov/",
    ".coverage",
    "coverage.json",
    "paciolus.db-shm",
    "paciolus.db-wal",
    "waitlist.csv",
    "node_modules/",
]


def _patterns() -> set[str]:
    lines = (_BACKEND / ".dockerignore").read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.strip().startswith("#")}


def test_local_only_paths_are_excluded():
    missing = [p for p in LOCAL_ONLY if p not in _patterns()]
    assert not missing, f"backend/.dockerignore does not exclude: {missing}"


def test_no_tracked_file_is_excluded_by_the_new_entries():
    """The new entries name local-only paths; none may drop a file the image is built from."""
    tracked = subprocess.run(
        ["git", "-C", str(_BACKEND), "ls-files", "--", "."], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    hits = [f for f in tracked for p in LOCAL_ONLY if (f == p.rstrip("/")) or (p.endswith("/") and f.startswith(p))]
    assert not hits, hits
