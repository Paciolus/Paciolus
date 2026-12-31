#!/usr/bin/env python3
"""Fail when a comment line starts with a sprint number.

A comment explains the reason for the code. The sprint belongs in the commit message, where
``git blame`` finds it. The tree has no such line, so any match is a new one.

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


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True).stdout
    return [p for p in out.decode("utf-8").split("\0") if p]


def check(root: Path) -> list[str]:
    findings = []
    for path in filter(is_checked, tracked_files(root)):
        file = root / path
        if not file.is_file():  # deleted in the working tree
            continue
        for number, line in find_sprint_comments(file.read_text(encoding="utf-8", errors="replace")):
            findings.append(f"{path}:{number}: {line[:120]}")
    return findings


def main() -> int:
    findings = check(REPO_ROOT)
    if findings:
        print(f"{len(findings)} comment line(s) start with a sprint number:")
        print("\n".join(f"  {f}" for f in findings))
        print("Explain the reason in the comment. The sprint belongs in the commit message.")
        return 1
    print("OK: no comment line starts with a sprint number.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
