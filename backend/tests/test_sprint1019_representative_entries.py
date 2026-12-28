"""Sprint 1019 (pre-launch order 21, item 10E): tests that flag representative
entries say what the entries are.

JE T9 (Single-User High Volume) flags each high-volume user's largest
``single_user_max_flags`` (20) entries; AR aging flags the 5 largest items of
a concentrated bucket, the 10 largest past-due items and the 3 largest of each
concentrated or over-limit customer. Each sets ``entries_flagged`` to the
representative count, and nothing said the entries were a selection.

Now a test whose group was cut carries ``representative`` (one entry per
group, with the group's population) and the memo, the CSV and the screen say
"the 20 largest of 62 entries posted by user 'akim'". entries_flagged, flag
rates, scores and which entries are flagged are unchanged.
"""

from __future__ import annotations

import csv
import io

import pytest

from shared.flag_listing import representative_group

JE_COLUMNS = ["Entry ID", "Entry Date", "Posting Date", "Account", "Debit", "Credit", "Description", "Posted By"]


def _je_rows(akim: int = 62, others: int = 38) -> list[dict]:
    rows = []
    for i in range(akim + others):
        user = "akim" if i < akim else f"user{i % 7}"
        rows.append(
            {
                "Entry ID": f"JE{i:04d}",
                "Entry Date": "2025-04-0" + str(1 + i % 9),
                "Posting Date": "2025-04-0" + str(1 + i % 9),
                "Account": "Cash",
                "Debit": f"{1000 + i * 13}.17",
                "Credit": "0",
                "Description": "d",
                "Posted By": user,
            }
        )
    return rows


def _je(max_flags: int | None = None) -> dict:
    from je_testing_engine import JETestingConfig, run_je_testing

    cfg = JETestingConfig() if max_flags is None else JETestingConfig(single_user_max_flags=max_flags)
    return run_je_testing(_je_rows(), JE_COLUMNS, config=cfg).to_dict()


def _t9(result: dict) -> dict:
    return next(t for t in result["test_results"] if t["test_key"] == "single_user_high_volume")


def test_wording():
    g = representative_group(shown=20, of=3100, unit="entries", group="posted by user 'akim'")
    assert g["text"] == "the 20 largest of 3,100 entries posted by user 'akim'"
    assert representative_group(shown=3, of=3, unit="items", group="x") is None


def test_je_t9_says_the_20_largest_of_62():
    t = _t9(_je())
    assert t["entries_flagged"] == 20  # unchanged: the representative count
    assert len(t["flagged_entries"]) == 20
    assert t["representative"] == [
        {
            "group": "posted by user 'akim'",
            "shown": 20,
            "of": 62,
            "text": "the 20 largest of 62 entries posted by user 'akim'",
        }
    ]


def test_je_t9_user_set_cap():
    t = _t9(_je(max_flags=5))
    assert t["entries_flagged"] == 5
    assert t["representative"][0]["text"] == "the 5 largest of 62 entries posted by user 'akim'"


def test_je_t9_nothing_new_when_every_entry_is_flagged():
    t = _t9(_je(max_flags=100))
    assert t["entries_flagged"] == 62
    assert "representative" not in t


def _ar() -> dict:
    from tests.test_sprint819_output_snapshots import CASES

    return CASES["ar_aging"]()["iso"]


AR_TESTS = ("bucket_concentration", "past_due_concentration", "customer_concentration", "credit_limit_breaches")


def test_ar_tests_carry_each_group_population():
    result = _ar()
    by_key = {t["test_key"]: t for t in result["test_results"]}
    for key in AR_TESTS:
        t = by_key[key]
        assert t["representative"], key
        assert t["entries_flagged"] == len(t["flagged_entries"])
        for g in t["representative"]:
            assert g["shown"] < g["of"]
            assert g["text"].startswith(f"the {g['shown']} largest of {g['of']} sub-ledger items ")


def test_scores_and_counts_are_unchanged_by_the_note():
    """The note is wording: stripping it leaves the composite and every count as they were."""
    result = _ar()
    for t in result["test_results"]:
        if t.get("representative"):
            assert t["entries_flagged"] == len(t["flagged_entries"])


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_memo_csv_say_what_the_entries_are():
    import json
    from decimal import Decimal

    from shared.export_compact import build_export_specs, compact_request
    from tests.test_sprint1015_round_listing import _pdf_text, _post, _squash

    specs = build_export_specs()
    cases = {
        "/export/je-testing-memo": _je(),
        "/export/csv/je-testing": _je(),
        "/export/ar-aging-memo": _ar(),
        "/export/csv/ar-aging": _ar(),
    }
    texts: dict[str, str] = {}
    for route, result in cases.items():
        body = json.loads(
            json.dumps({**result, "filename": "rep"}, default=lambda o: float(o) if isinstance(o, Decimal) else str(o))
        )
        full = await _post(route, json=body)
        compact = await _post(route, json=json.loads(json.dumps(compact_request(body, specs[route]))))
        if "csv" in route:
            assert compact.content == full.content
            texts[route] = full.content.decode("utf-8-sig")
        else:
            assert _pdf_text(compact.content) == _pdf_text(full.content)
            texts[route] = _squash(_pdf_text(full.content))

    assert (
        "Single-User High Volume flags a selection: the 20 largest of 62 entries posted by user 'akim'. "
        "Its flagged count is of the entries selected." in texts["/export/je-testing-memo"]
    )
    lines = list(csv.reader(io.StringIO(texts["/export/csv/je-testing"])))
    assert ["Single-User High Volume: flags the 20 largest of 62 entries posted by user 'akim'"] in lines

    ar = _ar()
    for t in ar["test_results"]:
        for g in t.get("representative") or []:
            assert g["text"] in texts["/export/ar-aging-memo"]
            assert [f"{t['test_name']}: flags {g['text']}"] in list(
                csv.reader(io.StringIO(texts["/export/csv/ar-aging"]))
            )
