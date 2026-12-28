"""Sprint 1037 (pre-launch order 35, 35B): PR-T10 lists each shared bank account once.

PR-T10 used to put the whole sorted employee-name list (``shared_employees``) on every
flag of a shared bank account, so the response grew with rows times employees per
account (order 17: 423 MB at 100,000 rows). The test result now lists each shared
account once in ``shared_account_groups`` (order 14's grouped-evidence format), and each
bank-account flag carries ``account_group`` and ``employee_count`` instead of the list.

These tests hold:

- the old per-flag lists rebuild exactly from the groups (``to_old_format``), against the
  pre-order-15 reference implementation;
- which rows flag, their order, issue, severity, confidence and every other detail are
  unchanged; address flags carry no list;
- a group holds only the masked account and values the response already carries;
- neither payroll export reads the groups: the memo text and CSV bytes are the same from
  the new response as from the response in the old format, and the compact request
  leaves the groups out;
- the response grows with the rows, not rows times employees: 4,000 rows on one account
  is about twice 2,000 rows on one account.
"""

from __future__ import annotations

import copy
import csv
import io
import json
import random
import re
from collections import Counter
from decimal import Decimal
from typing import Any

import httpx
import pytest

from services.audit.payroll_testing.analysis import (
    SHARED_ACCOUNT_RULE,
    PayrollColumnDetectionResult,
    PayrollEntry,
    PayrollTestingConfig,
    _test_duplicate_bank_accounts,
)
from shared.export_compact import COMPACT_MARKER, build_export_specs, compact_request
from shared.testing_response_schemas import PayrollTestResultResponse
from tests.reference_impls.fuzzy_pairs_before_order15 import duplicate_bank_accounts_reference

_GROUP_KEYS = {"group_id", "match_type", "account_masked", "employees", "employee_count", "flagged_rows", "rule"}
_FLAG_KEYS = {"match_type", "account_masked", "account_group", "employee_count"}


def to_old_format(result: dict[str, Any]) -> dict[str, Any]:
    """A PR-T10 result dict in the format before Sprint 1037, checking the new format on the way.

    Each bank-account flag gets back ``shared_employees`` (its group's names) in the old key
    order, and ``shared_account_groups`` is removed. Every group must be well formed, numbered
    B1, B2 ... in the order its flags first appear, its flags contiguous, its counts right.
    """
    out = copy.deepcopy(result)
    groups = out.pop("shared_account_groups", None)
    if groups is not None:
        assert groups, "shared_account_groups is present only when there is a group"
    groups = groups or []
    by_id: dict[str, dict] = {}
    for k, g in enumerate(groups, start=1):
        assert set(g) == _GROUP_KEYS
        assert g["group_id"] == f"B{k}"
        assert g["match_type"] == "bank_account"
        assert g["rule"] == SHARED_ACCOUNT_RULE
        assert g["employees"] == sorted(set(g["employees"])) and all(g["employees"])
        assert g["employee_count"] == len(g["employees"]) > 1
        assert re.fullmatch(r"\*\*\*\*.{0,4}", g["account_masked"])
        by_id[g["group_id"]] = g

    order: list[str] = []
    counts: Counter[str] = Counter()
    for f in out["flagged_entries"]:
        d = f["details"] or {}
        if d.get("match_type") != "bank_account":
            continue
        assert set(d) == _FLAG_KEYS
        gid = d["account_group"]
        g = by_id[gid]
        assert d["account_masked"] == g["account_masked"]
        assert d["employee_count"] == g["employee_count"]
        assert f["issue"] == f"Bank account shared by {g['employee_count']} employees"
        if not order or order[-1] != gid:
            assert gid not in order, f"the flags of {gid} are not contiguous"
            order.append(gid)
        counts[gid] += 1
        f["details"] = {
            "match_type": "bank_account",
            "shared_employees": list(g["employees"]),
            "account_masked": d["account_masked"],
        }
    assert order == list(by_id), "groups are numbered in the order their flags appear"
    assert dict(counts) == {gid: g["flagged_rows"] for gid, g in by_id.items()}
    return out


def _serialized_old(result) -> str:
    return json.dumps(to_old_format(json.loads(json.dumps(result.to_dict(), default=str))), default=str)


def _serialized(result) -> str:
    return json.dumps(result.to_dict(), default=str)


# ─────────────────────────── engine ───────────────────────────


def _detection(**kw: Any) -> PayrollColumnDetectionResult:
    return PayrollColumnDetectionResult(
        employee_name_column="name",
        gross_pay_column="pay",
        bank_account_column="bank",
        has_bank_accounts=True,
        **kw,
    )


def _hand_entries() -> list[PayrollEntry]:
    specs = [  # name, bank account
        ("Lisa Chen", "000123457743"),
        ("David Chen", "000123457743"),
        ("  LISA CHEN ", " 000123457743 "),
        ("", "000123457743"),
        ("Maria Lopez", "ABCD99887766"),
        ("Maria Lopez", "abcd99887766"),
        ("Tom Hale", "ABCD99880000"),
        ("Ann Fry", "ABCD99880000"),
        ("Joe Park", "ABCD99880000"),
        ("Solo Worker", "555500001111"),
        ("Kim Moss", ""),
    ]
    rows = []
    for rep in range(3):
        for k, (name, bank) in enumerate(specs):
            rows.append(
                PayrollEntry(
                    employee_id=f"E{k}",
                    employee_name=name,
                    bank_account=bank,
                    gross_pay=Decimal("1000"),
                    _row_index=rep * len(specs) + k + 2,
                )
            )
    return rows


def test_hand_fixture_groups_and_flags():
    entries = _hand_entries()
    result = _test_duplicate_bank_accounts(entries, PayrollTestingConfig(), _detection())
    d = json.loads(_serialized(result))
    assert d["shared_account_groups"] == [
        {
            "group_id": "B1",
            "match_type": "bank_account",
            "account_masked": "****7743",
            "employees": ["david chen", "lisa chen"],
            "employee_count": 2,
            "flagged_rows": 12,
            "rule": SHARED_ACCOUNT_RULE,
        },
        {
            "group_id": "B2",
            "match_type": "bank_account",
            "account_masked": "****0000",
            "employees": ["ann fry", "joe park", "tom hale"],
            "employee_count": 3,
            "flagged_rows": 9,
            "rule": SHARED_ACCOUNT_RULE,
        },
    ]
    first = d["flagged_entries"][0]
    assert first["details"] == {
        "match_type": "bank_account",
        "account_masked": "****7743",
        "account_group": "B1",
        "employee_count": 2,
    }
    assert first["issue"] == "Bank account shared by 2 employees"
    assert first["severity"] == "high" and first["confidence"] == 0.9
    assert not any("shared_employees" in (f["details"] or {}) for f in d["flagged_entries"])
    assert _serialized_old(result) == _serialized(
        duplicate_bank_accounts_reference(entries, PayrollTestingConfig(), _detection())
    )
    PayrollTestResultResponse.model_validate(d)


def test_a_group_never_holds_the_unmasked_account():
    entries = _hand_entries()
    d = json.loads(_serialized(_test_duplicate_bank_accounts(entries, PayrollTestingConfig(), _detection())))
    text = json.dumps(d["shared_account_groups"]).lower()
    for e in entries:
        acct = e.bank_account.strip().lower()
        if len(acct) > 4:
            assert acct not in text and acct[4:] not in text


def test_no_group_without_a_shared_account():
    entries = [
        PayrollEntry(employee_name=f"Emp {k}", bank_account=f"ACCT{k:08d}", gross_pay=Decimal("1"), _row_index=k + 2)
        for k in range(20)
    ]
    d = _test_duplicate_bank_accounts(entries, PayrollTestingConfig(), _detection()).to_dict()
    assert d["entries_flagged"] == 0 and "shared_account_groups" not in d


def _random_entries(rng: random.Random, n: int) -> list[PayrollEntry]:
    names = [f"Employee {k}" for k in range(rng.randint(1, 30))]
    accounts = ["", "11112222", " 11112222", "33334444", "3333XXXX", "ABCD0001", "abcd0001"]
    addresses = ["100 Main St, Springfield", "100 Main Street, Springfield", "9 Oak Ave, Portland", ""]
    return [
        PayrollEntry(
            employee_name=rng.choice([name, name.upper(), f" {name} ", ""]),
            bank_account=rng.choice(accounts + [f"{rng.randint(10**7, 10**8)}"]),
            address=rng.choice(addresses),
            gross_pay=Decimal("1000"),
            _row_index=rng.randint(2, k + 2) if rng.random() < 0.05 else k + 2,
        )
        for k, name in enumerate(rng.choice(names) for _ in range(n))
    ]


@pytest.mark.parametrize("seed", range(80))
def test_old_lists_rebuild_from_the_groups(seed: int):
    rng = random.Random(seed)
    entries = _random_entries(rng, rng.randint(0, 120))
    config = PayrollTestingConfig(address_similarity_threshold=rng.choice([0.5, 0.85, 1.0]))
    detection = _detection(address_column="addr", has_addresses=rng.random() < 0.5)
    actual = _test_duplicate_bank_accounts(entries, config, detection)
    expected = duplicate_bank_accounts_reference(entries, config, detection)
    assert _serialized_old(actual) == _serialized(expected)


def test_address_flags_carry_no_list():
    entries = [
        PayrollEntry(employee_name=f"Employee {k:03d}", address="100 Main St, Springfield IL", _row_index=k + 2)
        for k in range(50)
    ]
    detection = PayrollColumnDetectionResult(
        employee_name_column="name", gross_pay_column="pay", address_column="addr", has_addresses=True
    )
    d = _test_duplicate_bank_accounts(entries, PayrollTestingConfig(), detection).to_dict()
    assert d["entries_flagged"] == 50
    for f in d["flagged_entries"]:
        assert set(f["details"]) == {"match_type", "name_a", "name_b", "similarity"}
        assert all(not isinstance(v, list) for v in f["details"].values())


# ─────────────────────────── routes: exports and size ───────────────────────────

_HEADER = [
    "Employee ID",
    "Employee Name",
    "Department",
    "Pay Date",
    "Gross Pay",
    "Net Pay",
    "Deductions",
    "Check Number",
    "Pay Type",
    "Hours",
    "Pay Rate",
    "Hire Date",
    "Termination Date",
    "Bank Account",
    "Address",
    "Tax ID",
]


def _csv_bytes(rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows([_HEADER] + rows)
    return buf.getvalue().encode()


def _mixed_payroll(n: int) -> bytes:
    """Employees share 7 bank accounts, a few addresses are near-duplicates, some names are blank."""
    rng = random.Random(35)
    rows = []
    for i in range(n):
        emp = i % 60
        rows.append(
            [
                f"E-{emp}",
                "" if i % 41 == 5 else f"Employee {emp}",
                "Ops" if emp % 2 else "",
                f"2025-{1 + (i // 60) % 12:02d}-15",
                f"{rng.randrange(100000, 900000) / 100:.2f}",
                f"{rng.randrange(50000, 400000) / 100:.2f}",
                "100.00",
                f"{20000 + i}",
                "Salary",
                "80",
                "30.00",
                "2022-05-01",
                "",
                f"0001{emp % 7:08d}",
                f"{emp} Sample Street" if emp % 9 else "12 Oak Street, Springfield",
                f"000-00-{emp:04d}",
            ]
        )
    return _csv_bytes(rows)


def _one_account(n: int) -> bytes:
    rows = [
        [
            f"E-{i % (n // 2)}",
            f"Employee {i % (n // 2)}",
            "Ops",
            "2025-03-15",
            "1000.00",
            "800.00",
            "100.00",
            f"{10000 + i}",
            "Salary",
            "80",
            "30.00",
            "2022-05-01",
            "",
            "999988887777",
            "",
            "",
        ]
        for i in range(n)
    ]
    return _csv_bytes(rows)


async def _post(path: str, **kwargs: Any) -> httpx.Response:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        return await client.post(path, **kwargs)


def _pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages)
    text = re.sub(r"Reference ([A-Z]+)-\d{4}-\d{4}-\d+", r"Reference \1", text)
    return re.sub(r"Generated \d{1,2} \w{3} \d{4} \d\d:\d\d UTC", "Generated", text)


async def _analysis(content: bytes) -> dict:
    response = await _post("/audit/payroll-testing", files={"file": ("payroll.csv", content, "text/csv")})
    assert response.status_code == 200, response.text[:400]
    return response.json()


def _old_format_body(body: dict) -> dict:
    old = copy.deepcopy(body)
    old["test_results"] = [to_old_format(t) if t["test_key"] == "PR-T10" else t for t in old["test_results"]]
    return old


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_exports_are_the_same_from_the_old_and_new_format():
    body = await _analysis(_mixed_payroll(600))
    t10 = next(t for t in body["test_results"] if t["test_key"] == "PR-T10")
    assert len(t10["shared_account_groups"]) == 7
    new = {k: v for k, v in body.items() if k != "sampling_result"} | {"filename": "fixture"}
    old = _old_format_body(new)
    outputs = []
    for request in (new, old):
        memo = await _post("/export/payroll-testing-memo", json=request)
        sheet = await _post("/export/csv/payroll-testing", json=request)
        assert memo.status_code == 200 and sheet.status_code == 200
        outputs.append((_pdf_text(memo.content), sheet.content))
    assert outputs[0][0] == outputs[1][0], "memo text differs"
    assert outputs[0][1] == outputs[1][1], "CSV bytes differ"


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_compact_export_requests_leave_the_groups_out():
    body = await _analysis(_mixed_payroll(300))
    full = {k: v for k, v in body.items() if k != "sampling_result"} | {"filename": "fixture"}
    for route in ("/export/payroll-testing-memo", "/export/csv/payroll-testing"):
        compact = compact_request(full, build_export_specs()[route])
        assert compact[COMPACT_MARKER]
        assert "shared_account_groups" not in json.dumps(compact)
        response = await _post(route, json=compact)
        assert response.status_code == 200


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf", "override_auth_verified")
async def test_response_grows_with_rows_not_employees_per_account():
    sizes = {}
    for n in (2000, 4000):
        response = await _post("/audit/payroll-testing", files={"file": ("payroll.csv", _one_account(n), "text/csv")})
        assert response.status_code == 200
        t10 = next(t for t in response.json()["test_results"] if t["test_key"] == "PR-T10")
        assert t10["entries_flagged"] == n
        assert t10["shared_account_groups"][0]["employee_count"] == n // 2
        sizes[n] = len(response.content)
    # Before Sprint 1037 this was 32 MB → 129 MB (four times); the names are now listed once.
    assert 1.8 < sizes[4000] / sizes[2000] < 2.2, sizes
