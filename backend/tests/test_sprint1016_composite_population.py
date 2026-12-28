"""Sprint 1016 (pre-launch order 21, item 10B; review CHG-36): the composite's counts
read the whole flagged population, not the list kept at the round-amount cap.

``calculate_composite_score`` built the distinct flagged total, the flag rate and
the severity counts from ``tr.flagged_entries``, so a file with 812 round amounts
reported at most 50 of them in the memo's Results Summary, the Summary of Results
sentence, the proof figure "items for review", the screen and the CSV summary.

A cut result now keeps one record per flag (``uncapped_flags``, never serialized)
and the counts read it. The score is unchanged: the HIGH-severity floors, the
multi-flag multiplier and payroll's per-flag weights still read the kept list
(the CEO decides whether they should read the full population, from the figures
in the order 21 report).
"""

from __future__ import annotations

import dataclasses

import pytest

from tests.sprint1015_round_data import round_test, run_tool, run_tool_result

TOOLS = ("je", "ap", "payroll", "revenue")


def _brute_force(result_obj) -> tuple[int, dict[str, int]]:
    """Distinct rows and flags by severity over every flag of every test, the full lists."""
    rows: set = set()
    sev = {"high": 0, "medium": 0, "low": 0}
    for tr in result_obj.test_results:
        flags = tr.uncapped_flags if getattr(tr, "uncapped_flags", None) is not None else None
        if flags is not None:
            for rec in flags:
                rows.add(rec.row)
                sev[rec.severity] += 1
            continue
        for fe in tr.flagged_entries:
            details = fe.details if isinstance(getattr(fe, "details", None), dict) else {}
            pair = details.get("pair_flags_by_severity") if details else None
            row = fe.entry._row_index if hasattr(fe.entry, "_row_index") else fe.entry.row_number
            rows.add(row)
            if isinstance(pair, dict):
                for k, n in pair.items():
                    sev[k] += n
            else:
                s = fe.severity if isinstance(fe.severity, str) else fe.severity.value
                sev[s] += 1
    return len(rows), sev


def _old_composite(tool: str, result_obj):
    """The composite as it was before Sprint 1016: the same results with the records dropped."""
    stripped = [
        dataclasses.replace(tr, uncapped_flags=None) if getattr(tr, "uncapped_flags", None) is not None else tr
        for tr in result_obj.test_results
    ]
    total = result_obj.composite_score.total_entries
    if tool == "je":
        from services.audit.je_testing.analysis import calculate_composite_score

        return calculate_composite_score(stripped, total)
    if tool == "ap":
        from services.audit.ap_testing.analysis import calculate_ap_composite_score

        return calculate_ap_composite_score(stripped, total)
    if tool == "payroll":
        from services.audit.payroll_testing.analysis import calculate_payroll_composite_score

        return calculate_payroll_composite_score(stripped, total)
    from services.audit.revenue_testing.analysis import calculate_revenue_composite_score

    return calculate_revenue_composite_score(stripped, total)


@pytest.mark.parametrize("tool", TOOLS)
def test_counts_cover_every_flag_and_the_score_is_unchanged(tool):
    result = run_tool_result(tool, 812)
    composite = result.composite_score.to_dict()
    distinct, sev = _brute_force(result)

    assert composite["total_flagged"] == distinct
    assert composite["flags_by_severity"] == sev
    assert composite["flag_rate"] == round(distinct / composite["total_entries"], 4)
    # Every round amount is a distinct row and every one is counted.
    assert distinct >= 812

    old = _old_composite(tool, result).to_dict()
    assert composite["score"] == old["score"]
    assert composite["risk_tier"] == old["risk_tier"]
    assert composite["score_basis"] == old["score_basis"]
    # The old counts stopped at the kept list.
    assert sum(old["flags_by_severity"].values()) < sum(composite["flags_by_severity"].values())


@pytest.mark.parametrize("tool", TOOLS)
def test_full_count_equals_an_uncapped_run(tool):
    """The counts equal those of a run whose cap lists every round amount."""
    capped = run_tool(tool, 812)["composite_score"]
    uncapped = run_tool(tool, 812, cap=10**9)["composite_score"]
    for key in ("total_flagged", "flags_by_severity", "flag_rate", "total_entries", "tests_run"):
        assert capped[key] == uncapped[key], key


@pytest.mark.parametrize("tool", TOOLS)
@pytest.mark.parametrize("n", [49, 50])
def test_an_uncut_file_has_the_same_composite_as_before(tool, n):
    result = run_tool_result(tool, n)
    assert "listing" not in round_test(result.to_dict(), tool)
    assert result.composite_score.to_dict() == _old_composite(tool, result).to_dict()


@pytest.mark.parametrize("tool", TOOLS)
def test_uncapped_records_are_not_serialized(tool):
    result = run_tool_result(tool, 812)
    t = round_test(result.to_dict(), tool)
    assert "uncapped_flags" not in t
    assert len(t["flagged_entries"]) == 50


def test_memo_note_and_csv_label_stay_true_when_a_list_is_cut():
    import asyncio
    import csv
    import io

    from shared.csv_export import csv_export_handler
    from shared.export_helpers import CUT_FLAGS_LABEL

    result = run_tool("ap", 812)
    from routes.export_testing import AP_COLUMNS

    response = csv_export_handler(
        test_results=result["test_results"],
        schema=AP_COLUMNS,
        composite_score=result["composite_score"],
        filename_raw="x",
        filename_suffix="AP",
        entry_label="Payments",
        error_log_prefix="t",
        error_code="t",
    )

    async def _read() -> bytes:
        return b"".join([chunk async for chunk in response.body_iterator])

    body = asyncio.run(_read())
    lines = list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
    flags = sum(result["composite_score"]["flags_by_severity"].values())
    assert [CUT_FLAGS_LABEL, str(flags)] in lines
    assert not any(r and r[0] == "Flags Raised (one row above per flag)" for r in lines)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_memo_counts_and_note_cover_every_flag():
    from tests.test_sprint1015_round_listing import _analyse, _body, _pdf_text, _post, _squash

    result = await _analyse("payroll", 812)
    composite = result["composite_score"]
    assert composite["total_flagged"] == 812
    text = _squash(_pdf_text((await _post("/export/payroll-testing-memo", json=_body(result))).content))
    assert "The CSV export has one row per listed flag; where a list is cut at its cap" in text
    assert "and in the CSV export (one row per flag)" not in text
    assert "812 distinct" in text  # Summary of Results sentence
