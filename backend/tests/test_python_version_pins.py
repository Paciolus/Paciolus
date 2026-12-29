"""Sprint 1138: CI tests the Python version that production runs.

Dependabot #497 moved the Dockerfile's base image alone. The site-packages COPY still named the
old version, so the image did not build, and CI would have gone on testing the old version.
"""

from __future__ import annotations

import re
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]
_WORKFLOWS = _BACKEND.parent / ".github" / "workflows"
_OLDEST = "backend-oldest-python-weekly.yml"
_PIN = re.compile(r"^\s*python-version:\s*\[?[\"']([\d.]+)[\"']\]?\s*$", re.MULTILINE)


def _production() -> str:
    versions = set(re.findall(r"^FROM \S*/python:([\d.]+)-", _dockerfile(), re.MULTILINE))
    assert len(versions) == 1, versions
    return versions.pop()


def _dockerfile() -> str:
    return (_BACKEND / "Dockerfile").read_text(encoding="utf-8")


def test_the_image_copies_site_packages_of_its_own_python():
    assert set(re.findall(r"python(\d\.\d+)/site-packages", _dockerfile())) == {_production()}


def test_every_workflow_but_the_oldest_version_job_uses_productions_python():
    pins = {p.name: set(_PIN.findall(p.read_text(encoding="utf-8"))) for p in _WORKFLOWS.glob("*.yml")}
    oldest = pins.pop(_OLDEST)
    used = {name: versions for name, versions in pins.items() if versions}
    assert "ci.yml" in used
    assert {name: v for name, v in used.items() if v != {_production()}} == {}
    assert oldest == {"3.12"}


def test_local_and_type_check_versions_match_production():
    assert (_BACKEND / ".python-version").read_text(encoding="utf-8").strip() == _production()
    assert f"python_version = {_production()}\n" in (_BACKEND / "mypy.ini").read_text(encoding="utf-8")


def test_the_required_check_keeps_its_name_and_only_one_job_has_it():
    """Branch protection requires exactly this name; see the comment on the job in ci.yml."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in _WORKFLOWS.glob("*.yml"))
    assert len(re.findall(r"^\s*name: Backend Tests \(Python 3\.12\)$", text, re.MULTILINE)) == 1


def test_the_required_check_job_has_no_matrix():
    """GitHub appends the matrix value to a job name that does not use it.

    With a matrix the check reported as "Backend Tests (Python 3.12) (3.15)" and the
    required check never arrived (PR #511).
    """
    text = (_WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    job = text.split("\n  backend-tests:\n", 1)[1].split("\n  backend-tests-postgres:", 1)[0]
    assert "matrix" not in job
