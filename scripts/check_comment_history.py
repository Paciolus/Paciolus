#!/usr/bin/env python3
"""Fail when a comment line, a test or a code file name carries a sprint number.

A comment explains the reason for the code. The sprint belongs in the commit message, where
``git blame`` finds it. The same goes for names: a test file, class, function or title says what it
protects. The tree has none of these, so any match is a new one.

Not checked: migrations that already exist and the historical records (their text is part of the
record), generated files (their headers come from a generator's strings) and prose documents.

Pure stdlib + ``git``. Exit 0 on pass, 1 on any match. Run from anywhere:
``python scripts/check_comment_history.py``.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

REPO_ROOT = Path(__file__).resolve().parents[1]

SPRINT_COMMENT = re.compile(r"^\s*(?:#|//|/\*+|\*)\s*(?:sprints?\s*[-#:. ]?\d+)", re.IGNORECASE)

# ``test_sprint_12_x``, ``TestSprint12``, ``Sprint12.test.ts``, ``test_prelaunch20_x``, ``test_x_2026_04_20``.
HISTORY_NAME = re.compile(r"(?:sprint|prelaunch)[-_ ]?\d|(?<!\d)20\d\d[-_]\d\d[-_]\d\d(?!\d)", re.IGNORECASE)
PYTHON_NAME = re.compile(r"^\s*(?:async\s+def|def|class)\s+(\w+)")
TEST_TITLE = re.compile(r"""^\s*(?:test\.)?(?:describe|it|test)(?:\.\w+)?\(\s*(['"`])(.*)\1""")

CODE_SUFFIXES = frozenset(
    ".py .pyi .js .jsx .ts .tsx .mjs .cjs .css .sh .ps1 .yml .yaml .toml .ini .cfg .txt .sql .mako .example".split()
)
CODE_NAMES = frozenset({"Dockerfile", ".gitignore", ".dockerignore", ".gitattributes", "CODEOWNERS"})
CODE_FOLDERS = ("frontend/.husky/",)

HISTORICAL_FOLDERS = (
    "tasks/",
    "reports/",
    "docs/archive/",
    "backend/migrations/archive/",
    "backend/migrations/alembic/versions/_archive/",
)


def is_checked(path: str) -> bool:
    """Whether ``path`` (repo-relative, forward slashes) is a file whose comments are checked."""
    if path.startswith(HISTORICAL_FOLDERS):
        return False
    name = PurePosixPath(path).name
    if ".generated." in name:
        return False
    return PurePosixPath(path).suffix in CODE_SUFFIXES or name in CODE_NAMES or path.startswith(CODE_FOLDERS)


def find_sprint_comments(text: str) -> list[tuple[int, str]]:
    """The 1-based line number and text of each comment line that starts with a sprint number."""
    return [(n, line.strip()) for n, line in enumerate(text.splitlines(), 1) if SPRINT_COMMENT.match(line)]


def has_history_name(path: str) -> bool:
    """Whether a code file's own name carries a sprint number or a date. Migration names are fixed."""
    if path.startswith((*HISTORICAL_FOLDERS, "backend/migrations/")):
        return False
    return is_checked(path) and bool(HISTORY_NAME.search(PurePosixPath(path).name))


def find_history_names(path: str, text: str) -> list[tuple[int, str]]:
    """The line number and text of each Python name or JS/TS test title that carries a sprint number."""
    suffix = PurePosixPath(path).suffix
    if path.startswith("backend/migrations/"):
        return []
    if suffix == ".py":
        pattern, group = PYTHON_NAME, 1
    elif suffix in {".js", ".jsx", ".ts", ".tsx"}:
        pattern, group = TEST_TITLE, 2
    else:
        return []
    return [
        (n, line.strip())
        for n, line in enumerate(text.splitlines(), 1)
        if (m := pattern.match(line)) and HISTORY_NAME.search(m[group])
    ]


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def check(root: Path) -> list[str]:
    findings = []
    for path in filter(is_checked, tracked_files(root)):
        file = root / path
        if not file.is_file():  # deleted in the working tree
            continue
        if has_history_name(path):
            findings.append(f"{path}: the file name carries a sprint number or a date")
        text = file.read_text(encoding="utf-8", errors="replace")
        for number, line in sorted(find_sprint_comments(text) + find_history_names(path, text)):
            findings.append(f"{path}:{number}: {line[:120]}")
    return findings


def main() -> int:
    findings = check(REPO_ROOT)
    if findings:
        print(f"{len(findings)} comment(s) or name(s) carry a sprint number:")
        print("\n".join(f"  {f}" for f in findings))
        print("Explain the reason in the comment, and name a test for what it protects. The sprint belongs in the commit message.")
        return 1
    print("OK: no comment line, test or file name carries a sprint number.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
