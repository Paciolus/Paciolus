"""Sprint 823 multi-period discovery — drive the generated TBs through the real API.

Runs the same path the Multi-Period page uses: each file goes through
``POST /audit/trial-balance``; the page's ``extractAccounts`` (all_accounts →
{account, debit, credit, type}) builds the comparison payload; then
``/audit/compare-periods``, ``/audit/compare-three-way``,
``/export/csv/movements`` and ``/export/multi-period-memo``. A Solo user is
created in a scratch SQLite DB; auth and CSRF are overridden in-process (no
network, never production).

    cd backend
    python tests/qa/multi_period/generate.py
    python tests/qa/multi_period/drive.py [--db sqlite:///C:/path/scratch.db] [--out DIR]

Every response is written to ``--out`` (default ``tests/qa/multi_period/out``,
git-ignored) and the observations used in the discovery register are printed.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parents[2]
DATA = HERE / "data"

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=f"sqlite:///{(BACKEND.parent / 'scratch.db').as_posix()}")
ap.add_argument("--out", default=str(HERE / "out"))
ap.add_argument("--materiality", type=float, default=50000.0)
ARGS = ap.parse_args()

# Must be set before anything imports config/database.
os.environ["DATABASE_URL"] = ARGS.db
os.environ.setdefault("ENV_MODE", "development")
sys.path.insert(0, str(BACKEND))
os.chdir(BACKEND)

import importlib  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

import security_middleware  # noqa: E402
from auth import require_current_user, require_verified_user  # noqa: E402
from database import Base, SessionLocal, engine  # noqa: E402
from main import app  # noqa: E402
from models import User, UserTier  # noqa: E402
from shared.rate_limits import limiter  # noqa: E402

# Import every *_model module (as tests/conftest.py does, plus lazily imported ones such as
# upload_usage_model) so create_all resolves every foreign key.
for _m in sorted(p.stem for p in BACKEND.glob("*_model.py")):
    importlib.import_module(_m)

OUT = Path(ARGS.out)
OUT.mkdir(parents=True, exist_ok=True)

Base.metadata.create_all(bind=engine)
limiter.enabled = False
security_middleware.validate_csrf_token = lambda token, expected_user_id=None: True

_db = SessionLocal()
_user = _db.query(User).filter(User.email == "mp-discovery@example.com").first()
if _user is None:
    _user = User(
        email="mp-discovery@example.com",
        name="MP Discovery",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.SOLO,
        is_active=True,
        is_verified=True,
    )
    _db.add(_user)
    _db.commit()
    _db.refresh(_user)
app.dependency_overrides[require_verified_user] = lambda: _user
app.dependency_overrides[require_current_user] = lambda: _user

client = TestClient(app, raise_server_exceptions=os.environ.get("MP_RAISE") == "1")
MAT = ARGS.materiality
_seq = 0


def save(name: str, obj) -> None:
    p = OUT / name
    if isinstance(obj, (bytes, bytearray)):
        p.write_bytes(obj)
    elif isinstance(obj, str):
        p.write_text(obj, encoding="utf-8")
    else:
        p.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def upload(fname: str) -> dict:
    """POST one file to /audit/trial-balance, as uploadTrialBalance() does."""
    path = DATA / fname
    mime = "text/csv" if fname.endswith(".csv") else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    r = client.post(
        "/audit/trial-balance",
        files={"file": (fname, path.read_bytes(), mime)},
        data={"materiality_threshold": str(MAT), "force_resubmit": "true"},
    )
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"raw": r.text[:500]}
    save(f"tb_{fname}.json", body)
    if r.status_code != 200:
        print(f"  UPLOAD {fname}: HTTP {r.status_code} {str(body)[:300]}")
    return body | {"_status": r.status_code}


def extract_accounts(result: dict) -> list[dict]:
    """Mirror of useMultiPeriodComparison.extractAccounts."""
    return [
        {
            "account": a["account"],
            "debit": a.get("debit") or 0,
            "credit": a.get("credit") or 0,
            "type": a.get("type") or "unknown",
        }
        for a in result.get("all_accounts") or []
    ]


def compare(prior, current, budget=None, tag="", **extra) -> tuple[int, dict]:
    payload = {
        "prior_accounts": prior,
        "current_accounts": current,
        "prior_label": "FY2024",
        "current_label": "FY2025",
        "materiality_threshold": MAT,
        **extra,
    }
    url = "/audit/compare-periods"
    if budget is not None:
        payload["budget_accounts"] = budget
        payload["budget_label"] = "Budget FY2025"
        url = "/audit/compare-three-way"
    r = client.post(url, json=payload)
    try:
        body = r.json()
    except Exception:  # noqa: BLE001
        body = {"raw": r.text[:1000]}
    save(f"cmp_{tag}.json", body)
    return r.status_code, body


def export_csv(prior, current, budget=None, tag="") -> tuple[int, str]:
    payload = {
        "prior_accounts": prior,
        "current_accounts": current,
        "prior_label": "FY2024",
        "current_label": "FY2025",
        "materiality_threshold": MAT,
    }
    if budget is not None:
        payload["budget_accounts"] = budget
        payload["budget_label"] = "Budget FY2025"
    r = client.post("/export/csv/movements", json=payload)
    text = r.content.decode("utf-8-sig", errors="replace")
    save(f"csv_{tag}.csv", text)
    return r.status_code, text


def export_memo(cmp: dict, tag="") -> tuple[int, bytes]:
    """Payload built exactly as useMultiPeriodMemoExport does."""
    payload = {
        "prior_label": cmp["prior_label"],
        "current_label": cmp["current_label"],
        "budget_label": cmp.get("budget_label") or None,
        "total_accounts": cmp["total_accounts"],
        "movements_by_type": cmp["movements_by_type"],
        "movements_by_significance": cmp["movements_by_significance"],
        "significant_movements": cmp["significant_movements"],
        "lead_sheet_summaries": [
            {
                k: ls[k]
                for k in (
                    "lead_sheet",
                    "lead_sheet_name",
                    "account_count",
                    "prior_total",
                    "current_total",
                    "net_change",
                )
            }
            for ls in cmp["lead_sheet_summaries"]
        ],
        "dormant_account_count": len(cmp["dormant_accounts"]),
        "dormant_accounts": cmp["dormant_accounts"],
        "active_thresholds": cmp.get("active_thresholds"),
        "client_name": "Discovery Manufacturing (fictional)",
        "period_tested": "FY2025",
        "prepared_by": "QA",
        "reviewed_by": "QA",
    }
    r = client.post("/export/multi-period-memo", json=payload)
    save(f"memo_{tag}.pdf" if r.status_code == 200 else f"memo_{tag}.err.txt", r.content)
    return r.status_code, r.content


def pdf_text(b: bytes) -> str:
    from pypdf import PdfReader

    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(b)).pages)


def mv(cmp: dict, needle: str) -> list[dict]:
    return [m for m in cmp["all_movements"] if needle.lower() in m["account_name"].lower()]


def show(cmp: dict, needle: str, budget=False) -> None:
    for m in mv(cmp, needle):
        line = (
            f"    {m['account_name']!r}: prior={m['prior_balance']} current={m['current_balance']} "
            f"chg={m['change_amount']} pct={m['change_percent']} disp_pct={m.get('display_change_percent')} "
            f"type={m['movement_type']} sig={m['significance']} ls={m['lead_sheet']}/{m['lead_sheet_category']}"
        )
        if budget:
            line += f" bv={m.get('budget_variance')}"
        print(line)
    if not mv(cmp, needle):
        print(f"    {needle!r}: NOT IN all_movements")


def main() -> None:
    print("== 1. Uploads through /audit/trial-balance")
    tb = {}
    for f in sorted(p.name for p in DATA.iterdir()):
        res = upload(f)
        tb[f] = res
        if res["_status"] == 200:
            print(
                f"  {f}: status=200 accounts={len(res.get('all_accounts') or [])} balanced={res.get('balanced')} "
                f"dr={res.get('total_debits')} cr={res.get('total_credits')} diff={res.get('difference')}"
            )

    P = extract_accounts(tb["prior_fy2024.xlsx"])
    C = extract_accounts(tb["current_fy2025.csv"])
    B = extract_accounts(tb["budget_fy2025.csv"])
    print("  current all_accounts with code 6200/7100/1100/2000/4100:")
    for a in C:
        if a["account"][:4] in ("6200", "7100", "1100", "2000", "4100", "1450", "2450"):
            print(f"    {a}")

    print("\n== 2. Two-way: prior.xlsx vs current.csv")
    st, two = compare(P, C, tag="two_way")
    print(f"  HTTP {st}; total_accounts={two.get('total_accounts')} by_type={two.get('movements_by_type')}")
    print(f"  by_sig={two.get('movements_by_significance')}")
    print(f"  new={two.get('new_accounts')}")
    print(f"  closed={two.get('closed_accounts')}")
    print(f"  dormant={two.get('dormant_accounts')}")
    print(f"  dup_warnings={two.get('duplicate_account_warnings')}")
    print(
        f"  totals prior dr/cr={two.get('prior_total_debits')}/{two.get('prior_total_credits')} "
        f"current dr/cr={two.get('current_total_debits')}/{two.get('current_total_credits')}"
    )
    for n in (
        "Cash - Operating",
        "Petty Cash",
        "Bank Service",
        "Prepaid Insurance",
        "Receivable",
        "Office Supplies",
        "Utilities",
        "Repairs",
        "Deposits",
        "Payable - Trade",
        "Line of Credit",
        "Product Revenue",
        "Sales Returns",
        "Purchase Price",
        "Standard Cost",
        "Capital Lease",
        "Right-of-Use",
        "Deferred Financing",
        "Charitable",
        "Gain on Sale",
        "Retained Earnings",
    ):
        show(two, n)
    print("  lead sheets:")
    for ls in two["lead_sheet_summaries"]:
        print(
            f"    {ls['lead_sheet']} {ls['lead_sheet_name']}: prior={ls['prior_total']} current={ls['current_total']} "
            f"net={ls['net_change']} pct={ls['change_percent']} disp={ls.get('display_change_percent')} n={ls['account_count']}"
        )

    print("\n== 3. CSV export vs screen (two-way)")
    st, text = export_csv(P, C, tag="two_way")
    rows = list(csv.reader(io.StringIO(text)))
    print(f"  HTTP {st}; {len(rows)} rows; header={rows[0] if rows else None}")
    for r in rows[1:]:
        if r and any(k in r[0] for k in ("Product Revenue", "Accrued Payroll", "Cash - Operating")):
            print(f"    {r}")

    print("\n== 4. Memo PDF (two-way)")
    st, pdf = export_memo(two, tag="two_way")
    print(f"  HTTP {st}; {len(pdf)} bytes")
    if st == 200:
        txt = pdf_text(pdf)
        save("memo_two_way.txt", txt)
        for kw in (
            "Retained",
            "duplicate",
            "Duplicate",
            "balance",
            "Product Revenue",
            "new account",
            "closed",
            "Deposits",
        ):
            print(f"    '{kw}' in memo: {kw in txt}")

    print("\n== 5. Three-way with budget (budget out of balance by 12,500; split COGS line; budget-only account)")
    st, three = compare(P, C, B, tag="three_way")
    print(
        f"  HTTP {st}; total={three.get('total_accounts')} over/under/on={three.get('accounts_over_budget')}/"
        f"{three.get('accounts_under_budget')}/{three.get('accounts_on_budget')}"
    )
    print(f"  budget dr/cr={three.get('budget_total_debits')}/{three.get('budget_total_credits')}")
    print(f"  budget_sig={three.get('budget_variances_by_significance')}")
    print(f"  dup_warnings periods={[w['period'] for w in three.get('duplicate_account_warnings', [])]}")
    for n in (
        "Materials",
        "Sponsorships",
        "Product Revenue",
        "Legal Fees",
        "Commissions",
        "Office Supplies",
        "Utilities",
    ):
        show(three, n, budget=True)
    bud_total = sum(a["debit"] - a["credit"] for a in B)
    print(f"  budget net (dr-cr) from upload = {bud_total}")
    ls_budget_sum = sum(ls["budget_total"] or 0 for ls in three["lead_sheet_summaries"])
    print(f"  sum of lead-sheet budget_total = {ls_budget_sum}")
    st, text3 = export_csv(P, C, B, tag="three_way")
    print(f"  three-way CSV HTTP {st}; lines={len(text3.splitlines())}")
    st, pdf3 = export_memo(three, tag="three_way")
    print(f"  three-way memo HTTP {st}")
    if st == 200:
        txt3 = pdf_text(pdf3)
        save("memo_three_way.txt", txt3)
        print(f"    'Budget' in memo: {'Budget' in txt3}; 'variance' count: {txt3.lower().count('budget variance')}")

    print("\n== 6. Variants")
    for f in (
        "current_fy2025_unbalanced.csv",
        "current_fy2025_eu.csv",
        "current_fy2025_no_codes.csv",
        "current_fy2025_total_row.csv",
        "current_fy2025.xlsx",
    ):
        if tb[f]["_status"] != 200:
            print(f"  {f}: upload failed {tb[f]['_status']}")
            continue
        Cv = extract_accounts(tb[f])
        st, r = compare(P, Cv, tag=f.replace(".", "_"))
        if st != 200:
            print(f"  {f}: HTTP {st} {str(r)[:300]}")
            continue
        print(
            f"  {f}: HTTP {st} total={r['total_accounts']} new={len(r['new_accounts'])} closed={len(r['closed_accounts'])} "
            f"cur dr/cr={r['current_total_debits']}/{r['current_total_credits']} by_sig={r['movements_by_significance']} "
            f"keys_with_balance_word={[k for k in r if 'balanc' in k]}"
        )
        if "eu" in f:
            show(r, "Product Revenue")
            show(r, "Petty Cash")
        if "total_row" in f:
            show(r, "TOTAL")
        if "no_codes" in f:
            show(r, "Product Revenue")

    print("\n== 7. Prior CSV vs prior XLSX parse parity")
    Pc = extract_accounts(tb["prior_fy2024.csv"])
    st, same = compare(P, Pc, tag="prior_xlsx_vs_csv")
    print(f"  HTTP {st}; by_type={same.get('movements_by_type')}")

    print("\n== 8. Direct JSON edge cases (AccountEntry enforced: negative_debit and empty_lists 200; the rest 422)")
    cases = {
        "negative_debit": (
            [{"account": "Cash", "debit": -500, "credit": 0, "type": "asset"}],
            [{"account": "Cash", "debit": 100, "credit": 0, "type": "asset"}],
        ),
        "string_amounts": (
            [{"account": "Cash", "debit": "1,234.50", "credit": 0, "type": "asset"}],
            [{"account": "Cash", "debit": "(2,000.00)", "credit": 0, "type": "asset"}],
        ),
        "nan_string": (
            [{"account": "Cash", "debit": "NaN", "credit": 0}],
            [{"account": "Cash", "debit": 1, "credit": 0}],
        ),
        "inf_string": (
            [{"account": "Cash", "debit": "Infinity", "credit": 0}],
            [{"account": "Cash", "debit": 1, "credit": 0}],
        ),
        "huge_exp": (
            [{"account": "Cash", "debit": "1e400", "credit": 0}],
            [{"account": "Cash", "debit": 1, "credit": 0}],
        ),
        "missing_account": ([{"debit": 5, "credit": 0}, {"debit": 7, "credit": 0}], [{"debit": 1, "credit": 0}]),
        "empty_lists": ([], []),
        "non_dict_items": ([1, 2], [3]),
        "null_account": ([{"account": None, "debit": 1}], [{"account": "x", "debit": 1}]),
    }
    for name, (p, c) in cases.items():
        st, r = compare(p, c, tag=f"edge_{name}")
        brief = {k: r.get(k) for k in ("total_accounts", "movements_by_type")} if st == 200 else str(r)[:200]
        if st == 200:
            brief["movements"] = [
                (m["account_name"], m["prior_balance"], m["current_balance"], m["change_percent"])
                for m in r["all_movements"]
            ]
        print(f"  {name}: HTTP {st} {brief}")
        st3, _ = compare(p, c, [{"account": "Cash", "debit": 1, "credit": 0}], tag=f"edge3_{name}")
        stc, _ = export_csv(p, c, tag=f"edge_{name}")
        print(f"    three-way HTTP {st3}; csv export HTTP {stc}")

    print("\n== 9. Code-keyed layout (GL Code + Account Description): renumbered / renamed / duplicate codes")
    Pg = extract_accounts(tb["prior_fy2024_glcode.csv"])
    Cg = extract_accounts(tb["current_fy2025_glcode.csv"])
    print(f"  current accounts={len(Cg)} sample={[a['account'] for a in Cg[:3]]}")
    print(f"  6200 rows in current: {[a for a in Cg if a['account'].startswith('6200')]}")
    st, g = compare(Pg, Cg, tag="glcode")
    print(f"  HTTP {st}; new={g['new_accounts']}")
    print(f"  closed={g['closed_accounts']}")
    for n in ("Office Supplies", "Receivable", "Utilities", "Deposits", "Payable - Trade"):
        show(g, n)

    print("\n== 10. Budget duplicates through the JSON API (upload path aggregates; the engine does not)")
    p1 = [{"account": "Rent Expense", "debit": 100, "credit": 0, "type": "expense"}]
    c1 = [{"account": "Rent Expense", "debit": 120, "credit": 0, "type": "expense"}]
    b1 = [
        {"account": "Rent Expense", "debit": 60, "credit": 0, "type": "expense"},
        {"account": "Rent Expense", "debit": 50, "credit": 0, "type": "expense"},
    ]
    st, r = compare(p1, c1, b1, tag="budget_dupes")
    print(
        f"  HTTP {st}; budget_variance={r['all_movements'][0]['budget_variance']} "
        f"budget_dr={r['budget_total_debits']} dup_warnings={r['duplicate_account_warnings']}"
    )

    print(f"\nOutputs in {OUT}")


if __name__ == "__main__":
    main()
