"""The committed .xls fixtures are genuine BIFF8 workbooks, reproducible from their generator.

Sprint 1022 (pre-launch order 24, item 11C). The generator is
``scripts/generate_xls_fixtures.py``; see ``tests/fixtures/xls/README.md``.
"""

from __future__ import annotations

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
BACKEND = REPO / "backend"
FIXTURES = BACKEND / "tests" / "fixtures" / "xls"
OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def load_generator():
    spec = importlib.util.spec_from_file_location(
        "generate_xls_fixtures", REPO / "scripts" / "generate_xls_fixtures.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestGenerator:
    def test_committed_fixtures_match_the_generator(self) -> None:
        result = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "generate_xls_fixtures.py"), "--check"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    def test_every_listed_case_is_committed(self) -> None:
        gen = load_generator()
        committed = {p.name for p in FIXTURES.glob("*.xls")}
        assert committed == set(gen.committed_files())

    def test_biff_files_are_ole_containers_and_the_renamed_xlsx_is_a_zip(self) -> None:
        gen = load_generator()
        for name, data in gen.committed_files().items():
            if name == "corrupt_xlsx_renamed.xls":
                assert data.startswith(b"PK\x03\x04")
            else:
                assert data.startswith(OLE_MAGIC), name

    def test_over_limit_files_are_written_at_test_time(self, tmp_path: Path) -> None:
        gen = load_generator()
        one = gen.write_rows_xls(tmp_path / "one.xls", 30)
        two = gen.write_sheets_xls(tmp_path / "two.xls", [20, 15])
        assert one.read_bytes().startswith(OLE_MAGIC)
        assert two.read_bytes().startswith(OLE_MAGIC)


class TestWriterStaysOutOfTheApplication:
    def test_no_application_module_imports_xlwt(self) -> None:
        offenders = []
        tracked = subprocess.run(
            ["git", "ls-files", "*.py"], cwd=BACKEND, capture_output=True, text=True, check=True
        ).stdout.split()
        for rel in tracked:
            if rel.startswith("tests/"):
                continue
            path = BACKEND / rel
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=rel)
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                if any(n == "xlwt" or n.startswith("xlwt.") for n in names):
                    offenders.append(rel)
        assert offenders == []

    def test_xlwt_is_a_dev_requirement_only(self) -> None:
        runtime = (BACKEND / "requirements.txt").read_text(encoding="utf-8").lower()
        dev = (BACKEND / "requirements-dev.txt").read_text(encoding="utf-8").lower()
        assert "xlwt" not in runtime
        assert "xlwt==1.3.0" in dev
