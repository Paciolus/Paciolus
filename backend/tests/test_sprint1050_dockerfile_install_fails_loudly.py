"""Sprint 1050 (pre-launch order 28, item 26B): a failed dependency install fails the image build.

The builder stage ran ``pip install ... && cp /install/bin/alembic /install/bin/alembic 2>/dev/null || true``.
The copy put a file onto itself, and the trailing ``|| true`` made the whole step succeed when pip failed
(reproduced: a requirement that doesn't exist left the builder stage exiting 0).
"""

from __future__ import annotations

import re
from pathlib import Path

_DOCKERFILE = Path(__file__).resolve().parent.parent / "Dockerfile"


def _run_instructions() -> list[str]:
    """Each RUN instruction with its continuation lines joined."""
    text = _DOCKERFILE.read_text(encoding="utf-8")
    joined = re.sub(r"\\\r?\n", " ", text)
    return [line.strip() for line in joined.splitlines() if line.strip().startswith("RUN ")]


def test_pip_install_step_exists():
    assert any("pip install" in run for run in _run_instructions())


def test_no_run_step_swallows_a_failure():
    offenders = [run for run in _run_instructions() if re.search(r"\|\|\s*(true|:)\b", run)]
    assert not offenders, f"a RUN step can succeed after its command failed: {offenders}"


def test_alembic_is_not_copied_onto_itself():
    offenders = [run for run in _run_instructions() if "cp /install/bin/alembic /install/bin/alembic" in run]
    assert not offenders, offenders
