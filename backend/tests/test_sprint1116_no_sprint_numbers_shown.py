"""Sprint 1116 (pre-launch order 44, item 44E): users never read "Sprint NNN".

The Reciprocal Entries description showed "Sprint 686" and the depreciation
recalculation text in the fixed asset memo showed "Sprint 682". This guard reads
every string constant in the backend (docstrings and comments are not strings a
user sees), the published policies and the frontend's rendered text.
"""

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND_SRC = ROOT / "frontend" / "src"
SPRINT = re.compile(r"\bsprints?[ -]?\d{2,4}", re.IGNORECASE)

SKIPPED_DIRS = {"tests", "scripts", "migrations", "venv", ".venv", "__pycache__", "node_modules"}

# Notes for maintainers that no route, memo or export prints. Each entry is the
# file and how many strings in it name a sprint: a new one must be looked at.
INTERNAL_NOTES = {
    "currency_engine.py": 3,  # ENGINE_CONTRACT descriptions
    "services/audit/ar_aging/analysis.py": 1,  # ENGINE_CONTRACT description
    "services/audit/payroll_testing/analysis.py": 1,  # ENGINE_CONTRACT description
    "shared/audit_figure_registry.py": 2,  # provenance notes
    "source_currency.py": 1,  # citation review note
    "standards_registry.py": 2,  # "usage" notes
    "tax_tables/ty2025.py": 1,  # verified_by
    "tax_tables/ty2026.py": 1,  # verified_by
}


def _sprint_strings(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    bare = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in bare
        and SPRINT.search(node.value)
    ]


def test_backend_strings_name_no_sprint() -> None:
    found: dict[str, int] = {}
    for path in BACKEND.rglob("*.py"):
        relative = path.relative_to(BACKEND)
        if SKIPPED_DIRS.intersection(relative.parts):
            continue
        if hits := _sprint_strings(path):
            found[relative.as_posix()] = len(hits)
    assert found == INTERNAL_NOTES


def test_published_policies_name_no_sprint() -> None:
    text = (FRONTEND_SRC / "content" / "policies.generated.ts").read_text(encoding="utf-8")
    # Links to archived versions keep the archive's file name.
    text = re.sub(r"archive/[\w.-]+|`[\w./-]+_pre-sprint-\d+[\w.-]*`", "", text)
    assert not SPRINT.findall(text)


def test_frontend_text_names_no_sprint() -> None:
    found = []
    for path in FRONTEND_SRC.rglob("*.ts*"):
        if "__tests__" in path.parts or path.name == "policies.generated.ts":
            continue
        text = re.sub(r"/\*.*?\*/", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
        text = re.sub(r"(^|\s)//[^\n]*", "", text)
        if SPRINT.search(text):
            found.append(path.relative_to(FRONTEND_SRC).as_posix())
    assert found == []
