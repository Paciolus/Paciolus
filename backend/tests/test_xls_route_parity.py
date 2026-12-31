""".xls gets the same results, checks and messages as .xlsx, route by route.

Every case from ``scripts/generate_xls_fixtures.py``
is posted as .xls and as the same data saved as .xlsx, to POST /audit/inspect-workbook,
POST /audit/trial-balance and a ledger tool (journal entry testing). Normal files must
give the same response; refusals the same status and wording, apart from the extension.

Two refusals cannot share wording, because the containers differ (ZIP for .xlsx, OLE2
for .xls): a broken container is refused at upload with
``XLS_CONTAINER_INVALID_MESSAGE``. They are listed in ``_XLS_OWN_MESSAGE``.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import zipfile
from typing import Any

import httpx
import pytest

from shared.upload_pipeline import XLS_CONTAINER_INVALID_MESSAGE
from tests.test_xls_fixtures import FIXTURES, load_generator

GEN = load_generator()

ROUTES: dict[str, tuple[str, dict[str, str]]] = {
    "inspect": ("/audit/inspect-workbook", {}),
    "trial_balance": ("/audit/trial-balance", {"force_resubmit": "true"}),
    "journal_entries": ("/audit/journal-entries", {}),
}

# Keys that legitimately differ between two uploads (identity, timing, the format name).
_VOLATILE = {
    "request_id",
    "preflight_token",
    "format",
    "filename",
    "timestamp",
    "generated_at",
    "uploaded_at",
    "run_at_utc",
}


def _pair(case: str) -> tuple[bytes, bytes]:
    """(.xls bytes, .xlsx bytes) holding the same case."""
    if case in GEN.CASES:
        return (FIXTURES / f"{case}.xls").read_bytes(), GEN.xlsx_bytes(GEN.CASES[case])
    if case == "empty":
        return (FIXTURES / "empty.xls").read_bytes(), GEN.xlsx_bytes(None)
    good_xlsx = GEN.xlsx_bytes(GEN.CASES["trial_balance"])
    if case == "corrupt_truncated":
        return (FIXTURES / "corrupt_truncated.xls").read_bytes(), good_xlsx[: len(good_xlsx) // 2]
    if case == "corrupt_no_workbook_stream":
        # The .xlsx counterpart: a valid container with no workbook part in it.
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("other.xml", "<x/>")
        return (FIXTURES / "corrupt_no_workbook_stream.xls").read_bytes(), z.getvalue()
    if case == "corrupt_renamed":
        # .xlsx renamed .xls, and its counterpart, .xls renamed .xlsx.
        return (FIXTURES / "corrupt_xlsx_renamed.xls").read_bytes(), (FIXTURES / "trial_balance.xls").read_bytes()
    raise KeyError(case)


#: The one difference in how the two are read, and the note that states it: an .xls is read from its first
#: sheet and an .xlsx from the sheet it opens on. In the fixtures that is the same sheet.
_SHEET_RULE_XLS = "Only the first, “January”, was read."
_SHEET_RULE_XLSX = "Only the sheet “January”, the one it opens on, was read."


def _normalise(value: Any) -> Any:
    if isinstance(value, str):
        return value.replace(_SHEET_RULE_XLSX, _SHEET_RULE_XLS)
    if isinstance(value, dict):
        return {k: _normalise(v) for k, v in value.items() if k not in _VOLATILE}
    if isinstance(value, list):
        return [_normalise(v) for v in value]
    return value


async def _post(route: str, name: str, content: bytes, extra: dict[str, str] | None = None) -> httpx.Response:
    from main import app

    path, data = ROUTES[route]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as client:
        return await client.post(
            path, files={"file": (name, content, "application/octet-stream")}, data={**data, **(extra or {})}
        )


NORMAL = ["trial_balance", "journal_entries", "multi_sheet", "formula_injection"]
REFUSED_OR_EMPTY = ["empty", "header_only", "corrupt_truncated", "corrupt_no_workbook_stream", "corrupt_renamed"]

#: (route, case) -> the .xls message, where the .xlsx wording names its own container.
_XLS_OWN_MESSAGE = {
    (route, case): XLS_CONTAINER_INVALID_MESSAGE
    for route in ROUTES
    for case in ("corrupt_truncated", "corrupt_no_workbook_stream")
}

#: (route, case) where the .xlsx response has an openpyxl quirk the .xls does not copy.
_XLSX_QUIRK = {
    # openpyxl reports an empty sheet as 1 column with data; xlrd reports 0 columns, no data.
    ("inspect", "empty"),
}


@pytest.mark.usefixtures("bypass_csrf")
class TestRouteParity:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", NORMAL)
    @pytest.mark.parametrize("route", list(ROUTES))
    async def test_normal_files_give_the_same_response(self, override_auth_verified, route: str, case: str) -> None:
        xls, xlsx = _pair(case)
        r_xls = await _post(route, "upload.xls", xls)
        r_xlsx = await _post(route, "upload.xlsx", xlsx)
        assert r_xls.status_code == r_xlsx.status_code == 200, (r_xls.text, r_xlsx.text)
        assert _normalise(r_xls.json()) == _normalise(r_xlsx.json())
        if case == "multi_sheet" and route in ("trial_balance", "journal_entries"):
            assert _SHEET_RULE_XLS in r_xls.text and _SHEET_RULE_XLSX in r_xlsx.text
        if route == "inspect":
            assert r_xls.json()["format"] == "xls"

    @pytest.mark.asyncio
    async def test_multi_sheet_selection_gives_the_same_trial_balance(self, override_auth_verified) -> None:
        xls, xlsx = _pair("multi_sheet")
        extra = {"selected_sheets": json.dumps(["January", "February"])}
        r_xls = await _post("trial_balance", "upload.xls", xls, extra)
        r_xlsx = await _post("trial_balance", "upload.xlsx", xlsx, extra)
        assert r_xls.status_code == r_xlsx.status_code == 200, r_xls.text
        assert _normalise(r_xls.json()) == _normalise(r_xlsx.json())
        assert r_xls.json()["row_count"] == 7

    @pytest.mark.asyncio
    @pytest.mark.parametrize("case", REFUSED_OR_EMPTY)
    @pytest.mark.parametrize("route", list(ROUTES))
    async def test_refusals_match_apart_from_the_extension(self, override_auth_verified, route: str, case: str) -> None:
        xls, xlsx = _pair(case)
        r_xls = await _post(route, "upload.xls", xls)
        r_xlsx = await _post(route, "upload.xlsx", xlsx)
        assert r_xls.status_code < 500, r_xls.text
        if (route, case) in _XLSX_QUIRK:
            assert r_xls.status_code == r_xlsx.status_code
            return
        if (route, case) in _XLS_OWN_MESSAGE:
            assert r_xls.status_code == 400
            assert r_xls.json()["detail"] == _XLS_OWN_MESSAGE[(route, case)]
            return
        assert r_xls.status_code == r_xlsx.status_code, (r_xls.text, r_xlsx.text)
        if r_xls.status_code == 200:
            assert _normalise(r_xls.json()) == _normalise(r_xlsx.json())
        else:
            assert (
                r_xls.json()["detail"].replace(".xls ", ".xlsx ").replace(".xls.", ".xlsx.")
                == (r_xlsx.json()["detail"])
            )


class TestCellValues:
    def test_leading_zero_codes_survive_the_ledger_path(self) -> None:
        from shared.upload_pipeline import parse_uploaded_file

        _cols, rows = parse_uploaded_file((FIXTURES / "trial_balance.xls").read_bytes(), "tb.xls")
        assert [r["Account Number"] for r in rows][:3] == ["0100", "0110", "0150"]

    @pytest.mark.parametrize("case", NORMAL)
    def test_ledger_rows_equal_the_xlsx_rows(self, case: str) -> None:
        from shared.upload_pipeline import parse_uploaded_file

        xls, xlsx = _pair(case)
        assert parse_uploaded_file(xls, "a.xls") == parse_uploaded_file(xlsx, "a.xlsx")

    def test_formula_like_text_stays_text_and_is_escaped_on_export(self) -> None:
        from shared.filenames import safe_csv_writer
        from shared.upload_pipeline import parse_uploaded_file

        _cols, rows = parse_uploaded_file((FIXTURES / "formula_injection.xls").read_bytes(), "f.xls")
        memos = [r["Memo"] for r in rows[:4]]
        assert memos == ["=1+1", "+SUM(A1:A2)", "-2+3", "@cmd"]
        assert rows[0]["Account Name"] == '=HYPERLINK("http://example.invalid","x")'

        out = io.StringIO()
        safe_csv_writer(out).writerows([[m] for m in memos])
        assert [row[0] for row in csv.reader(io.StringIO(out.getvalue()))] == [
            "'=1+1",
            "'+SUM(A1:A2)",
            "'-2+3",
            "'@cmd",
        ]

    def test_a_formula_cell_returns_its_cached_value(self) -> None:
        from shared.upload_pipeline import parse_uploaded_file

        _cols, rows = parse_uploaded_file((FIXTURES / "formula_injection.xls").read_bytes(), "f.xls")
        # The formula is C2+C3 (= 100 if evaluated); the file caches 1234.5.
        assert rows[4]["Debit"] == 1234.5


@pytest.mark.usefixtures("bypass_csrf")
class TestMissingReader:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("route", list(ROUTES))
    async def test_a_missing_reader_is_a_server_error_not_an_invalid_file(
        self, override_auth_verified, monkeypatch, caplog, route: str
    ) -> None:
        monkeypatch.setitem(sys.modules, "xlrd", None)  # `import xlrd` now raises ImportError
        response = await _post(route, "upload.xls", (FIXTURES / "trial_balance.xls").read_bytes())
        assert response.status_code == 500, response.text
        assert "could not be read" not in response.text
        assert "not a valid" not in response.text
        assert any(rec.levelname in ("ERROR", "CRITICAL") for rec in caplog.records)


class TestErrorMessagePattern:
    def test_reader_parse_errors_read_as_an_unreadable_file(self) -> None:
        from shared.error_messages import sanitize_error
        from shared.xls_reader import XlsReadError

        assert sanitize_error(XlsReadError("XlsReadError (IndexError)"), "upload") == (
            "The Excel file could not be read. Please verify it is a valid .xlsx or .xls file."
        )

    def test_an_import_error_naming_the_reader_is_not_an_invalid_file(self) -> None:
        from shared.error_messages import sanitize_error

        message = sanitize_error(ImportError("`Import xlrd` failed. Install xlrd >= 2.0.2"), "upload")
        assert "could not be read" not in message
