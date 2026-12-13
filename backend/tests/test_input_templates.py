"""Sprint 941 guard: every Excel input template is read cleanly by its own tool.

For each template: build it, copy its Example rows onto the data sheet (what a user
does), and upload the workbook — Instructions and Example tabs still in it —
through the tool's real route. Every template column must be detected as the field
it names, with no column warning, and only the data rows may be read.

A tool change that stops recognising a template header, or a reader change that
starts reading a guide tab, fails here.
"""

from __future__ import annotations

import io
import json
from datetime import UTC, datetime
from typing import Any

import httpx
import openpyxl
import pytest

from shared.input_templates import (
    XLSX_MEDIA_TYPE,
    InputTemplate,
    all_templates,
    get_template,
    template_bytes,
    template_slugs,
)
from shared.template_marker import (
    EXAMPLE_SHEET_TITLE,
    INSTRUCTIONS_SHEET_TITLE,
    guide_sheet_names,
    template_data_sheet,
)
from shared.xlsx_in_memory import workbook_to_bytes

TEMPLATE_SLUGS = [t.slug for t in all_templates()]
_YEAR = datetime.now(UTC).year - 1
_EXTRA_EXAMPLE_ROWS = 3

# Detection notes that are information, not a column warning.
_INFO_NOTE_PREFIXES = ("Dual-date detected", "Account type column detected", "Account name column detected")


def _example_rows(template: InputTemplate) -> list[list[Any]]:
    return template.example_rows(_YEAR)


def _filled_template(
    slug: str,
    *,
    active: str | None = None,
    move_data_sheet_last: bool = False,
) -> bytes:
    """The downloaded template with its Example rows copied onto the data sheet."""
    template = get_template(slug)
    assert template is not None
    wb = openpyxl.load_workbook(io.BytesIO(template_bytes(slug) or b""))
    data_ws = wb[template.data_sheet]
    example_ws = wb[EXAMPLE_SHEET_TITLE]
    example_rows = [list(row) for row in example_ws.iter_rows(min_row=2, values_only=True)]
    for row in example_rows:
        data_ws.append(row)
    # Lengthen the Example tab so a reader that wrongly reads it gets a different row count.
    for _ in range(_EXTRA_EXAMPLE_ROWS):
        example_ws.append(example_rows[0])
    if move_data_sheet_last:
        wb.move_sheet(data_ws, offset=len(wb.sheetnames) - 1)
    if active is not None:
        wb.active = wb.sheetnames.index(active)
    return workbook_to_bytes(wb)


def _column_warnings(notes: list[str]) -> list[str]:
    return [n for n in notes if not n.startswith(_INFO_NOTE_PREFIXES)]


def _assert_detected(template: InputTemplate, detection: dict[str, Any]) -> None:
    notes = detection.get("detection_notes") or []
    for column in template.columns:
        if column.field not in detection:
            # The TB response schema carries only account/debit/credit; the
            # supplementary name and type columns are reported in the notes.
            assert any(f"column detected: '{column.header}'" in note for note in notes), (
                f"{template.slug}: '{column.header}' ({column.field}) not reported as detected: {notes}"
            )
            continue
        assert detection.get(column.field) == column.header, (
            f"{template.slug}: '{column.header}' was not detected as {column.field} "
            f"(got {detection.get(column.field)!r})"
        )
    assert not detection.get("requires_mapping"), f"{template.slug}: detection asks for a column mapping"
    assert _column_warnings(detection.get("detection_notes") or []) == [], detection.get("detection_notes")


# ─────────────────────────────────────────────────────────────────────
# The template itself
# ─────────────────────────────────────────────────────────────────────


class TestTemplateDefinitions:
    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_every_detector_required_field_is_a_required_column(self, slug: str) -> None:
        template = get_template(slug)
        assert template is not None
        required_fields = {c.field_name for c in template.detector_configs if c.required}
        template_required = {c.field for c in template.columns if c.required}
        assert required_fields <= template_required, required_fields - template_required

    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_every_column_names_a_detector_field(self, slug: str) -> None:
        template = get_template(slug)
        assert template is not None
        fields = {c.field_name for c in template.detector_configs}
        assert {c.field for c in template.columns} <= fields

    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_tool_detector_recognises_every_header(self, slug: str) -> None:
        from column_detector import detect_columns as detect_tb
        from services.audit.ap_testing.analysis import detect_ap_columns
        from services.audit.ar_aging.analysis import detect_sl_columns
        from services.audit.fixed_asset_testing.analysis import detect_fa_columns
        from services.audit.je_testing.analysis import detect_gl_columns
        from services.audit.revenue_testing.analysis import detect_revenue_columns

        detectors = {
            "trial_balance": detect_tb,
            "journal_entry_testing": detect_gl_columns,
            "ap_testing": detect_ap_columns,
            "revenue_testing": detect_revenue_columns,
            "ar_aging": detect_sl_columns,
            "fixed_asset_testing": detect_fa_columns,
        }
        template = get_template(slug)
        assert template is not None
        detection = detectors[slug](template.headers).to_dict()
        for column in template.columns:
            assert detection.get(column.field) == column.header, (column.header, detection.get(column.field))
        assert not detection.get("requires_mapping")
        assert _column_warnings(detection.get("detection_notes") or []) == []

    def test_slugs_are_catalog_tools(self) -> None:
        import tools_registry

        for slug in template_slugs():
            assert tools_registry.is_registered(slug), slug

    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_layout_data_sheet_first_and_guides_marked(self, slug: str) -> None:
        template = get_template(slug)
        assert template is not None
        wb = openpyxl.load_workbook(io.BytesIO(template_bytes(slug) or b""), read_only=True)
        try:
            assert wb.sheetnames == [template.data_sheet, INSTRUCTIONS_SHEET_TITLE, EXAMPLE_SHEET_TITLE]
            assert wb.active is not None and wb.active.title == template.data_sheet
            assert guide_sheet_names(wb) == {INSTRUCTIONS_SHEET_TITLE, EXAMPLE_SHEET_TITLE}
            data_rows = list(wb[template.data_sheet].iter_rows(values_only=True))
            assert data_rows == [tuple(template.headers)], "the data sheet must hold only the header row"
            example = list(wb[EXAMPLE_SHEET_TITLE].iter_rows(values_only=True))
            assert list(example[0]) == template.headers
            assert 3 <= len(example) - 1 <= 6
        finally:
            wb.close()

    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_no_macros(self, slug: str) -> None:
        import zipfile

        names = zipfile.ZipFile(io.BytesIO(template_bytes(slug) or b"")).namelist()
        assert not any("vba" in n.lower() for n in names)

    @pytest.mark.parametrize("slug", TEMPLATE_SLUGS)
    def test_marker_survives_an_open_and_save(self, slug: str) -> None:
        template = get_template(slug)
        assert template is not None
        resaved = _filled_template(slug, move_data_sheet_last=True)
        assert template_data_sheet(resaved) == template.data_sheet

    def test_unmarked_workbook_is_unchanged(self) -> None:
        """A user's own workbook with a sheet called "Example" is read as before."""
        from shared.upload_pipeline import parse_uploaded_file

        wb = openpyxl.Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = "Data"
        ws.append(["Account", "Debit", "Credit"])
        ws.append(["Cash", 1, 0])
        example = wb.create_sheet(EXAMPLE_SHEET_TITLE)
        example.append(["Account", "Debit", "Credit"])
        example.append(["Bank", 5, 0])
        example.append(["Loan", 0, 5])
        wb.active = 1
        content = workbook_to_bytes(wb)
        assert template_data_sheet(content) is None
        _, rows = parse_uploaded_file(content, "own.xlsx")
        assert len(rows) == 2  # the active sheet, as always

    @pytest.mark.parametrize("slug", ["ap_testing", "trial_balance"])
    def test_template_with_only_guide_tabs_is_refused(self, slug: str) -> None:
        """Codex #436: data tab deleted, saved on Example — the example rows are never read."""
        from fastapi import HTTPException

        from security_utils import process_tb_chunked
        from shared.upload_pipeline import parse_uploaded_file

        template = get_template(slug)
        assert template is not None
        wb = openpyxl.load_workbook(io.BytesIO(template_bytes(slug) or b""))
        del wb[template.data_sheet]
        wb.active = wb.sheetnames.index(EXAMPLE_SHEET_TITLE)
        content = workbook_to_bytes(wb)

        with pytest.raises(ValueError):
            template_data_sheet(content)
        with pytest.raises(HTTPException) as excinfo:
            parse_uploaded_file(content, template.filename)
        assert excinfo.value.status_code == 400
        assert "Instructions and Example" in str(excinfo.value.detail)
        with pytest.raises(ValueError):
            list(process_tb_chunked(content, template.filename, 1000))

    def test_trial_balance_rows_with_a_name_and_no_number_are_analysed(self) -> None:
        """Codex #436: the template asks for a number or a name; name-only rows must count."""
        from audit.pipeline import audit_trial_balance_streaming

        wb = openpyxl.load_workbook(io.BytesIO(template_bytes("trial_balance") or b""))
        ws = wb["Trial Balance"]
        ws.append([None, "Cash - Operating Account", None, 100, None])
        ws.append(["3000", "Owner's Equity", None, None, 60])
        ws.append([None, "Retained Earnings", None, None, 40])
        result = audit_trial_balance_streaming(
            file_bytes=workbook_to_bytes(wb), filename="tb.xlsx", materiality_threshold=0
        )
        assert result["status"] != "failed", result.get("message")
        assert str(result["total_debits"]) == "100.00"
        assert str(result["total_credits"]) == "100.00"
        assert sum(result["classification_summary"].values()) == 3


# ─────────────────────────────────────────────────────────────────────
# The download endpoint
# ─────────────────────────────────────────────────────────────────────


class TestDownloadEndpoint:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("slug", template_slugs())
    async def test_downloads_a_blank_xlsx(self, slug: str) -> None:
        from main import app
        from shared.upload_pipeline import parse_uploaded_file

        template = get_template(slug)
        assert template is not None
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(f"/templates/{slug}.xlsx")
        assert response.status_code == 200
        assert response.headers["content-type"] == XLSX_MEDIA_TYPE
        assert response.headers["content-disposition"] == f'attachment; filename="{template.filename}"'
        assert template.filename.startswith("Paciolus_") and template.filename.endswith("_Template.xlsx")
        # The blank template holds no data rows: the reader finds the header and nothing
        # else — it does not fall through to the Example tab.
        with pytest.raises(Exception) as excinfo:
            parse_uploaded_file(response.content, template.filename)
        assert "no data rows" in str(getattr(excinfo.value, "detail", excinfo.value))

    @pytest.mark.asyncio
    async def test_unknown_tool_is_404(self) -> None:
        from main import app

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/templates/not_a_tool.xlsx")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_no_sign_in_needed(self) -> None:
        """No auth header, no cookie, no CSRF token: still a 200."""
        from main import app

        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/templates/trial_balance.xlsx")
        assert response.status_code == 200


# ─────────────────────────────────────────────────────────────────────
# Filled templates through each tool's real route
# ─────────────────────────────────────────────────────────────────────


async def _post(path: str, files: dict[str, Any], data: dict[str, Any] | None = None) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, files=files, data=data or {})


def _xlsx(name: str, content: bytes) -> tuple[str, bytes, str]:
    return (name, content, XLSX_MEDIA_TYPE)


@pytest.mark.usefixtures("bypass_csrf")
class TestTrialBalanceTemplateUpload:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("active", [None, EXAMPLE_SHEET_TITLE, INSTRUCTIONS_SHEET_TITLE])
    async def test_trial_balance_route_reads_only_the_data_sheet(self, override_auth_verified, active) -> None:
        template = get_template("trial_balance")
        assert template is not None
        content = _filled_template("trial_balance", active=active)
        response = await _post(
            "/audit/trial-balance",
            files={"file": _xlsx("tb.xlsx", content)},
            data={"force_resubmit": "true"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["row_count"] == len(_example_rows(template))
        _assert_detected(template, body["column_detection"])
        assert body["balanced"] is True

    @pytest.mark.asyncio
    async def test_data_sheet_moved_last_is_still_the_one_read(self, override_auth_verified) -> None:
        template = get_template("trial_balance")
        assert template is not None
        content = _filled_template("trial_balance", move_data_sheet_last=True)
        response = await _post(
            "/audit/trial-balance", files={"file": _xlsx("tb.xlsx", content)}, data={"force_resubmit": "true"}
        )
        assert response.status_code == 200, response.text
        assert response.json()["row_count"] == len(_example_rows(template))

    @pytest.mark.asyncio
    async def test_inspect_workbook_offers_no_sheet_choice(self, override_auth_verified) -> None:
        template = get_template("trial_balance")
        assert template is not None
        response = await _post(
            "/audit/inspect-workbook", files={"file": _xlsx("tb.xlsx", _filled_template("trial_balance"))}
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["sheet_count"] == 1
        assert body["requires_sheet_selection"] is False
        assert [s["name"] for s in body["sheets"]] == [template.data_sheet]
        assert body["total_rows"] == len(_example_rows(template))

    @pytest.mark.asyncio
    async def test_multi_sheet_selection_drops_the_guide_tabs(self, override_auth_verified) -> None:
        template = get_template("trial_balance")
        assert template is not None
        selected = [template.data_sheet, INSTRUCTIONS_SHEET_TITLE, EXAMPLE_SHEET_TITLE]
        response = await _post(
            "/audit/trial-balance",
            files={"file": _xlsx("tb.xlsx", _filled_template("trial_balance"))},
            data={"selected_sheets": json.dumps(selected), "force_resubmit": "true"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["sheet_count"] == 1
        assert body["row_count"] == len(_example_rows(template))

    @pytest.mark.asyncio
    async def test_selecting_only_guide_tabs_is_refused(self, override_auth_verified) -> None:
        response = await _post(
            "/audit/trial-balance",
            files={"file": _xlsx("tb.xlsx", _filled_template("trial_balance"))},
            data={"selected_sheets": json.dumps([EXAMPLE_SHEET_TITLE]), "force_resubmit": "true"},
        )
        assert response.status_code == 400


_TESTING_ROUTES = {
    "journal_entry_testing": "/audit/journal-entries",
    "ap_testing": "/audit/ap-payments",
    "revenue_testing": "/audit/revenue-testing",
    "fixed_asset_testing": "/audit/fixed-assets",
}


def _entry_count(body: dict[str, Any]) -> int | None:
    for holder in (body.get("composite_score") or {}, body.get("data_quality") or {}, body):
        if "total_entries" in holder:
            return int(holder["total_entries"])
    return None


@pytest.mark.usefixtures("bypass_csrf")
class TestTestingToolTemplateUploads:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("slug", sorted(_TESTING_ROUTES))
    @pytest.mark.parametrize("active", [None, EXAMPLE_SHEET_TITLE])
    async def test_filled_template_is_read_cleanly(self, override_auth_verified, slug: str, active) -> None:
        template = get_template(slug)
        assert template is not None
        content = _filled_template(slug, active=active)
        response = await _post(_TESTING_ROUTES[slug], files={"file": _xlsx(f"{slug}.xlsx", content)})
        assert response.status_code == 200, response.text
        body = response.json()
        _assert_detected(template, body["column_detection"])
        assert _entry_count(body) == len(_example_rows(template)), body.get("composite_score")

    @pytest.mark.asyncio
    @pytest.mark.parametrize("active", [None, EXAMPLE_SHEET_TITLE])
    async def test_ar_aging_trial_balance_plus_subledger(self, override_auth_verified, active) -> None:
        sl_template = get_template("ar_aging")
        tb_template = get_template("trial_balance")
        assert sl_template is not None and tb_template is not None
        response = await _post(
            "/audit/ar-aging",
            files={
                "tb_file": _xlsx("tb.xlsx", _filled_template("trial_balance", active=active)),
                "subledger_file": _xlsx("ar.xlsx", _filled_template("ar_aging", active=active)),
            },
            data={"as_of_date": f"{_YEAR}-12-31"},
        )
        assert response.status_code == 200, response.text
        body = response.json()
        _assert_detected(sl_template, body["sl_column_detection"])
        tb_detection = body["tb_column_detection"]
        assert tb_detection["account_number_column"] == "Account Number"
        assert tb_detection["account_name_column"] == "Account Name"
        assert tb_detection["debit_column"] == "Debit" and tb_detection["credit_column"] == "Credit"
        assert tb_detection["detection_notes"] == []
        quality = body["data_quality"]
        assert quality["total_subledger_entries"] == len(_example_rows(sl_template))
        assert quality["total_tb_accounts"] == len(_example_rows(tb_template))
