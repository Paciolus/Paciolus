"""``scripts/check_comment_history.py`` refuses comment lines that start with a sprint number.

CI runs the script in the Lint Baseline Gate job. These tests pin what it matches and what it leaves
alone, and run it once against the real tree.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts" / "check_comment_history.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_comment_history", SCRIPT_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


cch = _load()

# Built from parts so this file does not contain the lines it tests for.
TAG = "Sprint " + "123"


@pytest.mark.parametrize(
    "line",
    [
        f"# {TAG}: cap the pool",
        f"    // {TAG} — cap the pool",
        f"/** {TAG}: cap the pool */",
        f" * {TAG}: cap the pool",
        "# sprint-" + "123 follow-up",
        "#SPRINT" + "123",
        "// Sprints " + "12 and 13",
    ],
)
def test_a_comment_that_starts_with_a_sprint_is_found(line):
    assert cch.find_sprint_comments(f"x = 1\n{line}\n") == [(2, line.strip())]


@pytest.mark.parametrize(
    "line",
    [
        "# Cap the pool: the search is quadratic without it.",
        "# Sprint commits need tasks/todo.md staged.",
        f'message = "{TAG}: a string, not a comment"',
        f"value = 1  # {TAG}",
    ],
)
def test_other_lines_are_left_alone(line):
    assert cch.find_sprint_comments(line) == []


@pytest.mark.parametrize(
    ("path", "checked"),
    [
        ("backend/main.py", True),
        ("frontend/src/app/page.tsx", True),
        ("frontend/.husky/pre-commit", True),
        (".github/workflows/ci.yml", True),
        ("backend/Dockerfile", True),
        ("backend/migrations/alembic/versions/0000_new.py", True),
        ("backend/migrations/alembic/versions/_archive/0000_old.py", False),
        ("backend/migrations/archive/0000_old.py", False),
        ("tasks/archive/tool.py", False),
        ("reports/tool.py", False),
        ("frontend/src/content/plans.generated.ts", False),
        ("docs/README.md", False),
    ],
)
def test_which_files_are_checked(path, checked):
    assert cch.is_checked(path) is checked


def test_a_new_tagged_comment_fails_the_check(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "a.py").write_text(f"x = 1\n# {TAG}: why\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.py"], cwd=tmp_path, check=True)
    assert cch.check(tmp_path) == [f"a.py:2: # {TAG}: why"]


def test_the_repository_passes():
    result = subprocess.run([sys.executable, str(SCRIPT_PATH)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
