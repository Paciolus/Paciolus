"""Sprint 1088 (pre-launch order 22, CHG-19): the methodology record of journal entry testing.

The engine builds one immutable record per run from the config and constants its tests read; the
API returns it and the memo and the CSV print that record, never today's defaults.
"""

from __future__ import annotations

import ast
import csv
import dataclasses
import inspect
import io
import json
import random
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

import standards_registry
from services.audit.je_testing import analysis as je
from shared import methodology_record as mr
from shared.methodology_je_testing import JE_METHODOLOGY
from shared.methodology_specs import SPECS
from tools_registry import JE_BATTERY

COLUMNS = ["Entry ID", "Posting Date", "Account", "Description", "Debit", "Credit"]
MEMO, CSV_ROUTE = "/export/je-testing-memo", "/export/csv/je-testing"


def _rows(entries: int) -> list[dict]:
    rng = random.Random(1088)
    rows = []
    for i in range(entries):
        day = (date(2025, 1, 1) + timedelta(days=i * 360 // entries)).isoformat()
        amount = round(10 ** rng.uniform(1, 5), 2)
        for debit, credit, account in ((amount, 0, "Cash"), (0, amount, "Sales")):
            rows.append(dict(zip(COLUMNS, (f"JE-{i + 1:04d}", day, account, "Monthly entry", debit, credit))))
    return rows


def _record(entries: int = 40, config: je.JETestingConfig | None = None) -> dict[str, Any]:
    result = je.run_je_testing(_rows(entries), COLUMNS, config=config)
    return result.to_dict()["methodology"]


def _params(record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["key"]: p for p in record["parameters"]}


def _status(record: dict[str, Any], key: str) -> tuple[str, str]:
    t = next(t for t in record["tests"] if t["key"] == key)
    return t["status"], t["reason"]


# ─────────────────────────── The record is complete ───────────────────────────


def test_every_config_field_is_declared_or_excluded_with_a_reason():
    fields = {f.name for f in dataclasses.fields(je.JETestingConfig)}
    declared = [s.field for s in JE_METHODOLOGY.settings]
    assert len(declared) == len(set(declared))
    assert set(declared) | set(JE_METHODOLOGY.excluded_fields) == fields
    assert not set(declared) & set(JE_METHODOLOGY.excluded_fields)
    assert all(JE_METHODOLOGY.excluded_fields.values())


def test_each_setting_is_listed_under_a_test_that_reads_it():
    helpers = {
        "month_end_clustering": je._month_end_outlier_months,
        "holiday_postings": je._holiday_description,
    }
    sources = {}
    for name, fn in inspect.getmembers(je, inspect.isfunction):
        if name.startswith("test_"):
            source = inspect.getsource(fn)
            sources[re.search(r'test_key="(\w+)"', source).group(1)] = source  # type: ignore[union-attr]
    for key, fn in helpers.items():
        sources[key] += inspect.getsource(fn)
    for s in JE_METHODOLOGY.settings:
        assert f"config.{s.field}" in sources[s.test_key], s
    for test_key, switch in JE_METHODOLOGY.enabled_by.items():
        assert f"if not config.{switch}:" in sources[test_key]


def test_an_excluded_field_is_read_by_no_test():
    source = inspect.getsource(je)
    for name in JE_METHODOLOGY.excluded_fields:
        assert f"config.{name}" not in source


def test_the_named_cut_offs_kept_their_values():
    """They were literals in the tests until Sprint 1088; naming them changed no value."""
    p = _params(_record())
    expected = {
        "unbalanced_high": 1000,
        "unbalanced_medium": 10,
        "unusual_high": 5,
        "unusual_medium": 4,
        "weekend_medium": 5,
        "holiday_medium": 5,
        "month_end_min_entries": 10,
        "month_end_severe": 4,
        "single_user_high": 0.5,
        "after_hours_medium": 1000,
        "numbering_gap_high": 100,
        "numbering_gap_medium": 10,
        "backdate_high": 90,
        "backdate_medium": 30,
        "keyword_high_weight": 0.85,
        "keyword_high_amount": 10000,
        "keyword_medium_weight": 0.7,
        "keyword_medium_amount": 5000,
        "threshold_high": 50000,
        "split_max_pieces": 5,
        "split_min_share": 0.1,
        "frequency_high": 4,
        "desc_length_min_mean": 5,
        "desc_length_short": 0.3,
        "unusual_combo_high_amount": 10000,
        "unusual_combo_high_population": 100,
        "multi_flag_min": 3,
        "multi_flag_uplift": 0.25,
        "floor_moderate": 11,
        "floor_elevated": 26,
        "floor_high": 51,
    }
    assert {k: p[k]["value"] for k in expected} == expected


def test_a_default_run_lists_every_default():
    record = _record()
    default = je.JETestingConfig()
    settings = [p for p in record["parameters"] if p["adjustable"]]
    assert len(settings) == len(JE_METHODOLOGY.settings)
    for p in settings:
        assert p["source"] == "default"
        value = getattr(default, p["key"])
        assert p["value"] == p["default"] == (list(value) if isinstance(value, (list, tuple)) else value)
    assert len({p["key"] for p in record["parameters"]}) == len(record["parameters"])


def test_a_changed_setting_is_user_set_and_every_other_value_is_default():
    p = _params(_record(config=je.JETestingConfig(round_amount_threshold=25000.0)))
    changed = p.pop("round_amount_threshold")
    assert (changed["value"], changed["default"], changed["source"]) == (25000.0, 10000.0, "user_set")
    assert {x["source"] for x in p.values()} == {"default"}


def test_standards_come_from_the_registry():
    standards = _record()["standards"]
    assert len(standards) == len(JE_METHODOLOGY.standards)
    for code, got in zip(JE_METHODOLOGY.standards, standards):
        s = standards_registry.get(code)
        assert (got["title"], got["edition"], got["applicability"]) == (s.title, s.edition, s.revision_note)
    tool = next(t for t in mr.TOOLS if t.slug == "journal_entry_testing")
    assert set(tool.standards) <= set(JE_METHODOLOGY.standards)


def test_the_memo_names_standards_only_through_the_registry():
    import je_testing_memo_generator as memo

    source = inspect.getsource(memo)
    assert "Consideration of Fraud" not in source and "Auditor's Responsibilities" not in source
    isa = standards_registry.get("ISA 240")
    assert f"{isa.edition}: {isa.title}" in memo._JE_CONFIG.methodology_intro
    assert standards_registry.get("AS 2401").title in memo._JE_CONFIG.methodology_intro
    assert isa.revision_note in memo._JE_CONFIG.standards_note


# ─────────────────────────── Test status ───────────────────────────


def test_every_battery_test_has_a_status_in_order():
    assert [t["key"] for t in _record()["tests"]] == [t.key for t in JE_BATTERY]


def test_a_small_population_is_skipped_with_its_reason():
    status, reason = _status(_record(40), "unusual_account_combinations")
    assert status == "skipped"
    assert "at least 300 journal entries" in reason and "found 40" in reason
    status, reason = _status(_record(40), "benford_law")
    assert status == "skipped" and "300" in reason


def test_a_missing_column_is_unavailable_and_a_switched_off_test_is_skipped():
    record = _record()
    status, reason = _status(record, "single_user_high_volume")
    assert status == "unavailable" and "posted_by" in reason
    # numbering_gaps needs a column too, but here it was switched off.
    off = _record(config=je.JETestingConfig(numbering_gap_enabled=False))
    assert _status(off, "numbering_gaps") == ("skipped", "Test disabled.")
    assert _status(record, "unbalanced_entries") == ("ran", "")


def test_a_test_the_engine_left_out_is_unavailable():
    results = [r for r in je.run_je_testing(_rows(40), COLUMNS).test_results if r.test_key != "backdated_entries"]
    record = mr.build_methodology_record(JE_METHODOLOGY, je.JETestingConfig(), results).to_dict()
    assert _status(record, "backdated_entries") == ("unavailable", "Requires posting date and entry date columns.")


# ─────────────────────────── Immutable, from the values applied ───────────────────────────


def test_the_record_cannot_be_changed():
    config = je.JETestingConfig()
    result = je.run_je_testing(_rows(40), COLUMNS, config=config)
    record = result.methodology
    assert record is not None
    before = record.to_dict()
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.app_version = "9"  # type: ignore[misc]
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.parameters[0].value = 1  # type: ignore[misc]
    config.approval_thresholds.append(1.0)
    config.round_amount_threshold = 1.0
    record.to_dict()["parameters"].clear()
    assert record.to_dict() == before


def test_run_time_is_utc():
    at = datetime(2026, 12, 25, 1, 2, 3, tzinfo=UTC)
    record = mr.build_methodology_record(JE_METHODOLOGY, je.JETestingConfig(), [], run_at=at)
    assert record.run_at_utc == "2026-12-25T01:02:03Z"
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", _record()["run_at_utc"])


# ─────────────────────────── The version identifier ───────────────────────────


def test_version_is_stable_and_ignores_user_settings_and_app_version(monkeypatch):
    version = _record()["methodology_version"]
    assert re.fullmatch(r"JE-r\d+-[0-9a-f]{8}", version)
    monkeypatch.setattr(mr, "__version__", "99.0")
    changed = _record(config=je.JETestingConfig(backdate_days_threshold=14))
    assert changed["app_version"] == "99.0"
    assert changed["methodology_version"] == version


@pytest.mark.parametrize("field_name", [s.field for s in JE_METHODOLOGY.settings])
def test_version_changes_when_any_default_changes(field_name):
    value = getattr(je.JETestingConfig(), field_name)
    if isinstance(value, bool):
        other: Any = not value
    elif isinstance(value, (int, float)):
        other = value + 1
    else:
        other = [*value, 1.0] if isinstance(value, list) else ("changed",)
    spec = dataclasses.replace(
        JE_METHODOLOGY, config_cls=lambda: dataclasses.replace(je.JETestingConfig(), **{field_name: other})
    )
    assert mr.methodology_version(spec) != mr.methodology_version(JE_METHODOLOGY)


def test_version_changes_with_a_fixed_rule_the_battery_and_the_revision(monkeypatch):
    version = mr.methodology_version(JE_METHODOLOGY)
    with monkeypatch.context() as m:
        m.setattr(je, "UNBALANCED_HIGH_DIFFERENCE", 2000)
        assert mr.methodology_version(JE_METHODOLOGY) != version
    with monkeypatch.context() as m:
        m.setattr(mr, "_battery", lambda tool: JE_BATTERY[:-1])
        assert mr.methodology_version(JE_METHODOLOGY) != version
    with monkeypatch.context() as m:
        m.setattr(mr, "_revisions", lambda: {"journal_entry_testing": {"revision": 99}})
        assert mr.methodology_version(JE_METHODOLOGY).startswith("JE-r99-")
    assert mr.methodology_version(JE_METHODOLOGY) == version


def test_the_keyword_list_is_summarised_everywhere_but_still_drives_the_version(monkeypatch):
    """Owner 2026-12-26: the workpaper must not tell a tested party which words to avoid."""
    record = _record()
    shown = _params(record)["keywords"]
    assert shown["value"] == shown["default"]
    assert shown["value"] == (
        f"24 keywords with weights; the list is fixed by methodology version {record['methodology_version']}"
    )
    text = json.dumps(record).lower()
    assert not [w for w, _weight, phrase in je.SUSPICIOUS_KEYWORDS if phrase and w in text]

    before = mr.methodology_version(JE_METHODOLOGY)
    word, weight, phrase = je.SUSPICIOUS_KEYWORDS[0]
    monkeypatch.setattr(je, "SUSPICIOUS_KEYWORDS", [(word + "x", weight, phrase), *je.SUSPICIOUS_KEYWORDS[1:]])
    after = _record()
    assert after["methodology_version"] != before
    assert _params(after)["keywords"]["value"].endswith(after["methodology_version"])


def test_the_pdf_separates_thousands_and_the_csv_does_not():
    def both(value: Any, unit: str = "", adjustable: bool = False) -> tuple[str, str]:
        return mr.value_text(value), mr.grouped_value_text({"value": value, "unit": unit, "adjustable": adjustable})

    assert both(10000.0, "amount") == ("10000", "10,000")
    assert both(1234567.5, "amount") == ("1234567.5", "1,234,567.5")
    assert both([5000.0, 25000.0], "amount") == ("5000; 25000", "5,000; 25,000")
    assert both("high at multiples of 100000") == ("high at multiples of 100000", "high at multiples of 100,000")
    assert both(2026, "year") == ("2026", "2026")
    assert both(["2025-12-24"], "dates") == ("2025-12-24", "2025-12-24")
    assert both("tax year 2026, version JE-r1-28925123") == ("tax year 2026, version JE-r1-28925123",) * 2
    assert both(0.006, "MAD") == ("0.006", "0.006") and both(True, "on/off") == ("On", "On")


def test_version_ignores_labels():
    renamed = tuple(dataclasses.replace(s, name="x", unit="y") for s in JE_METHODOLOGY.settings)
    assert mr.defaults_digest(dataclasses.replace(JE_METHODOLOGY, settings=renamed)) == mr.defaults_digest(
        JE_METHODOLOGY
    )


def test_source_digest_follows_code_not_comments():
    base = 'def f(x):\n    """Doc."""\n    return x > 5\n'
    same = "# note\ndef f(x):\n\n    return (x > 5)  # why\n"
    assert mr.source_digest(base) == mr.source_digest(same)
    assert mr.source_digest(base) != mr.source_digest(base.replace("> 5", ">= 5"))


def test_source_digest_ignores_the_lazy_marker_of_an_ordinary_import():
    """Python 3.15 gives every import node ``is_lazy``; the digest must match older versions."""
    node = ast.parse("import json").body[0]
    before = [["names", [["alias", ["name", "'json'"]]]]]
    node._fields = ("names", "is_lazy")
    node.is_lazy = 0  # type: ignore[attr-defined]
    assert mr._canonical(node) == ["Import", *before]
    node.is_lazy = 1  # type: ignore[attr-defined]
    assert mr._canonical(node) != ["Import", *before]


@pytest.mark.parametrize("tool", sorted(SPECS))
def test_a_change_to_test_logic_is_recorded(tool):
    """The guard behind the ``r`` number. If this fails, the source of a test's logic changed."""
    assert mr._revisions()[tool]["logic_digest"] == mr.logic_digest(SPECS[tool]), (
        f"The logic source of {tool} changed. Would any file now get different flags, severities or a different "
        f"score? Yes: python scripts/methodology_version.py --record {tool} --logic-changed. "
        f"No: python scripts/methodology_version.py --record {tool} --no-logic-change. Commit methodology_revisions.json."
    )


# ─────────────────────────── API, memo and CSV ───────────────────────────


async def _post(path: str, **kwargs: Any) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(path, **kwargs)
    assert response.status_code == 200, response.text[:400]
    return response


async def _analyse() -> dict[str, Any]:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=COLUMNS)
    w.writeheader()
    w.writerows(_rows(40))
    return (
        await _post("/audit/journal-entries", files={"file": ("gl.csv", out.getvalue().encode(), "text/csv")})
    ).json()


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    return re.sub(r"\s+", "", "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages))


def _csv_sections(content: bytes) -> dict[str, list[list[str]]]:
    sections: dict[str, list[list[str]]] = {}
    title = ""
    for row in csv.reader(io.StringIO(content.decode("utf-8-sig"))):
        if len(row) == 1 and row[0].isupper():
            title = row[0]
        elif row:
            sections.setdefault(title, []).append(row)
    return sections


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_the_memo_and_the_csv_print_the_record_the_api_returned(override_auth_verified, db_session):
    from shared.export_compact import build_export_specs, compact_request

    override_auth_verified.settings = json.dumps(
        {"je_testing_config": {"backdate_days_threshold": 14, "reciprocal_enabled": False}}
    )
    db_session.flush()
    result = await _analyse()
    record = result["methodology"]
    p = _params(record)
    assert {k for k, v in p.items() if v["source"] == "user_set"} == {"backdate_days_threshold", "reciprocal_enabled"}
    assert p["backdate_days_threshold"]["value"] == 14 and p["backdate_days_threshold"]["default"] == 30

    body = {**result, "filename": "gl.csv"}
    specs = build_export_specs()
    memo = _pdf_text((await _post(MEMO, json=body)).content)
    content = (await _post(CSV_ROUTE, json=body)).content
    assert (await _post(CSV_ROUTE, json=compact_request(body, specs[CSV_ROUTE]))).content == content
    compact_memo = _pdf_text((await _post(MEMO, json=compact_request(body, specs[MEMO]))).content)
    appendix = memo[memo.rindex("Appendix:MethodologyRecord") :]
    assert appendix == compact_memo[compact_memo.rindex("Appendix:MethodologyRecord") :]

    sections = _csv_sections(content)
    identity = dict(sections["METHODOLOGY"])
    for label, key in (
        ("Methodology Version", "methodology_version"),
        ("Application Version", "app_version"),
        ("Run Time (UTC)", "run_at_utc"),
    ):
        assert identity[label] == record[key]
        assert record[key] in appendix

    # Every parameter: the same value text in the CSV row and, in order, in the PDF table.
    # Page furniture between rows is removed so a table that breaks across pages still matches.
    furniture = (
        r"—\d+—|PreparedusingPaciolus\.Doesnotconstituteanaudit,review,orattestationengagement\."
        r"|SettingorruleValueUnitSetby"
    )
    # The PDF separates thousands and the CSV does not; the values are what must agree.
    pdf_rows = re.sub(r"(?<=\d),(?=\d{3})", "", re.sub(furniture, "", appendix))
    assert "10,000" in appendix and "10000" not in appendix
    header, *rows = sections["METHODOLOGY SETTINGS AND FIXED RULES"]
    assert len(rows) == len(record["parameters"])
    at = pdf_rows.index("Settingsandfixedrules")
    for row, param in zip(rows, record["parameters"]):
        cells = dict(zip(header, row))
        value = mr.value_text(param["value"])
        assert (cells["Key"], cells["Value"], cells["Unit"]) == (param["key"], value, param["unit"])
        assert cells["Default"] == mr.value_text(param["default"])
        assert cells["Set By"] == mr.set_by_text(param)
        printed = re.sub(r"\s+", "", param["name"] + value + param["unit"] + mr.set_by_text(param))
        found = pdf_rows.find(printed, at)
        assert found >= 0, (param["key"], printed)
        at = found + len(printed)

    tests = [r[1:] for r in sections["METHODOLOGY TESTS"][1:]]
    assert tests == [[t["key"], mr.STATUS_TEXT[t["status"]], t["reason"]] for t in record["tests"]]
    for t in record["tests"]:
        assert re.sub(r"\s+", "", t["name"] + mr.STATUS_TEXT[t["status"]] + t["reason"]) in pdf_rows
    assert [r[0] for r in sections["METHODOLOGY STANDARDS"][1:]] == [s["code"] for s in record["standards"]]


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_an_export_states_what_the_run_applied_not_todays_defaults(monkeypatch):
    result = await _analyse()
    monkeypatch.setattr(je, "UNBALANCED_HIGH_DIFFERENCE", 7777)
    monkeypatch.setattr(mr, "__version__", "99.0")
    body = {**result, "filename": "gl.csv"}
    text = (await _post(CSV_ROUTE, json=body)).content.decode("utf-8-sig")
    assert "7777" not in text and "99.0" not in text
    assert result["methodology"]["methodology_version"] in text


def test_the_memos_default_column_is_the_runs_not_todays(monkeypatch):
    from je_testing_memo_generator import generate_je_testing_memo

    config = je.JETestingConfig(backdate_days_threshold=14)
    result = je.run_je_testing(_rows(40), COLUMNS, config=config).to_dict()
    result["settings_applied"] = {"backdate_days_threshold": 14}
    monkeypatch.setattr("shared.memo_template.engine_defaults_for_domain", lambda d: {"backdate_days_threshold": 77})
    text = _pdf_text(generate_je_testing_memo(result))
    assert "Backdatedaysthreshold1430" in text


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_a_request_without_a_record_prints_none():
    result = await _analyse()
    body = {**{k: v for k, v in result.items() if k != "methodology"}, "filename": "gl.csv"}
    assert "METHODOLOGY" not in (await _post(CSV_ROUTE, json=body)).content.decode("utf-8-sig")
    assert "MethodologyRecord" not in _pdf_text((await _post(MEMO, json=body)).content)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_text_in_a_posted_record_is_printed_as_text():
    result = await _analyse()
    result["methodology"]["tests"][0]["reason"] = "=1+1 <b>x</b>"
    body = {**result, "filename": "gl.csv"}
    assert "'=1+1 <b>x</b>" in (await _post(CSV_ROUTE, json=body)).content.decode("utf-8-sig")
    assert "=1+1<b>x</b>" in _pdf_text((await _post(MEMO, json=body)).content)


def test_the_page_sends_the_record_back():
    page = Path(__file__).resolve().parents[2] / "frontend/src/app/tools/journal-entry-testing/page.tsx"
    assert "methodology: result.methodology ?? null," in page.read_text(encoding="utf-8")
