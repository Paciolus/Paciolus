"""Multi-Period comparison follows the TB classifier, as the statements do.

The multi-period rules:

1. An account typed differently in two periods is placed by the current period's type (the
   budget's when it is only in the budget), its prior balance in the same lead sheet, flagged
   "reclassified between periods" — comparatives on the current basis (IAS 1.41 / ASC 205).
   Never split across two sheets.
2. Accounts the classifier leaves unknown go to lead sheet Z (Unclassified).
3. The TB tool's Account Type mappings apply to every period upload (frontend; the backend
   receives the overridden types in ``type``).
"""

from __future__ import annotations

import csv
import io

from classification_rules import AccountCategory
from lead_sheet_mapping import (
    LeadSheet,
    assign_lead_sheet_following_classifier,
    group_by_lead_sheet,
)
from multi_period_comparison import (
    RECLASSIFIED_ACCOUNTS_LIST_CAP,
    compare_three_periods,
    compare_trial_balances,
    export_movements_csv,
)
from multi_period_memo_generator import (
    _build_cash_context,
    _build_suggested_procedures,
    _classify_account_for_procedure,
    generate_multi_period_memo,
)
from shared.diagnostic_response_schemas import MovementSummaryResponse, ThreeWayMovementSummaryResponse
from shared.export_schemas import MultiPeriodMemoInput
from shared.follow_up_procedures import get_follow_up_procedure


def _acct(name: str, debit: float = 0.0, credit: float = 0.0, type_: str = "asset", subtype: str | None = None):
    row = {"account": name, "debit": debit, "credit": credit, "type": type_}
    if subtype is not None:
        row["subtype"] = subtype
    return row


def _movement(summary, name: str):
    return next(m for m in summary.all_movements if m.account_name == name)


# =============================================================================
# Placement follows the classifier
# =============================================================================


class TestPlacement:
    def test_unknown_account_goes_to_z(self):
        # Keywords alone sent "Taxes and Licenses" to an asset sheet and "Office Supplies" to N.
        prior = [_acct("Taxes and Licenses", 100, type_="unknown"), _acct("Office Supplies", 50, type_="unknown")]
        current = [_acct("Taxes and Licenses", 300, type_="unknown"), _acct("Office Supplies", 70, type_="unknown")]
        summary = compare_trial_balances(prior, current)
        for name in ("Taxes and Licenses", "Office Supplies"):
            m = _movement(summary, name)
            assert m.lead_sheet == "Z"
            assert m.lead_sheet_category == "Unclassified"
        z = next(ls for ls in summary.lead_sheet_summaries if ls.lead_sheet == "Z")
        assert z.account_count == 2

    def test_typed_deferred_revenue_liability_is_never_revenue(self):
        prior = [
            _acct("Deferred Revenue", credit=1000, type_="liability"),
            _acct("Deferred Revenue - Long Term", credit=500, type_="liability", subtype="Non-current Liability"),
        ]
        current = [
            _acct("Deferred Revenue", credit=1500, type_="liability"),
            _acct("Deferred Revenue - Long Term", credit=800, type_="liability", subtype="Non-current Liability"),
        ]
        summary = compare_trial_balances(prior, current)
        current_dr = _movement(summary, "Deferred Revenue")
        non_current_dr = _movement(summary, "Deferred Revenue - Long Term")
        assert current_dr.lead_sheet == "H"
        # The supplied non-current subtype decides the side: J, not L (revenue) or H.
        assert non_current_dr.lead_sheet == "J"
        assert non_current_dr.lead_sheet_category == "Non-Current Liabilities"
        # Credit-normal display follows the liability placement.
        assert non_current_dr.to_dict()["is_credit_normal"] is True

    def test_non_current_subtype_receivable_goes_to_f(self):
        prior = [_acct("Notes Receivable", 1000, subtype="Non-current Asset")]
        current = [_acct("Notes Receivable", 1200, subtype="Non-current Asset")]
        m = _movement(compare_trial_balances(prior, current), "Notes Receivable")
        assert m.lead_sheet == "F"
        # Without the subtype the receivable is current (B), as on the statements.
        m2 = _movement(
            compare_trial_balances([_acct("Notes Receivable", 1000)], [_acct("Notes Receivable", 1200)]),
            "Notes Receivable",
        )
        assert m2.lead_sheet == "B"

    def test_type_is_case_insensitive(self):
        m = _movement(
            compare_trial_balances(
                [_acct("Bank Fees", 10, type_="Expense")], [_acct("Bank Fees", 20, type_="EXPENSE")]
            ),
            "Bank Fees",
        )
        assert m.account_type == "expense"
        assert m.classification_changed is False
        assert m.lead_sheet == "N"


# =============================================================================
# Reclassified between periods
# =============================================================================


class TestReclassified:
    PRIOR = [
        _acct("Customer Deposits", 2000, type_="asset"),
        _acct("Cash - Operating", 5000, type_="asset"),
    ]
    CURRENT = [
        _acct("Customer Deposits", credit=3000, type_="liability"),
        _acct("Cash - Operating", 6000, type_="asset"),
    ]

    def test_placed_by_current_type_and_flagged(self):
        summary = compare_trial_balances(self.PRIOR, self.CURRENT)
        m = _movement(summary, "Customer Deposits")
        assert m.prior_type == "asset"
        assert m.current_type == "liability"
        assert m.account_type == "liability"
        assert m.classification_changed is True
        assert m.lead_sheet_category in ("Current Liabilities", "Non-Current Liabilities")
        # Prior balance kept, in the same sheet — never split across two.
        assert m.prior_balance == 2000.0
        sheets = [
            ls for ls in summary.lead_sheet_summaries if any(x.account_name == m.account_name for x in ls.movements)
        ]
        assert len(sheets) == 1 and sheets[0].lead_sheet == m.lead_sheet
        assert sheets[0].prior_total == 2000.0
        assert summary.reclassified_accounts == ["Customer Deposits"]
        cash = _movement(summary, "Cash - Operating")
        assert cash.classification_changed is False
        assert (cash.prior_type, cash.current_type) == ("asset", "asset")

    def test_response_and_schema_carry_the_flag(self):
        d = compare_trial_balances(self.PRIOR, self.CURRENT).to_dict()
        assert d["reclassified_accounts"] == ["Customer Deposits"]
        assert d["reclassified_account_count"] == 1
        moved = next(m for m in d["all_movements"] if m["account_name"] == "Customer Deposits")
        assert moved["classification_changed"] is True
        assert (moved["prior_type"], moved["current_type"]) == ("asset", "liability")
        validated = MovementSummaryResponse.model_validate(d)
        assert validated.reclassified_accounts == ["Customer Deposits"]
        assert validated.all_movements[0].model_dump().keys() >= {
            "prior_type",
            "current_type",
            "classification_changed",
        }

    def test_list_is_capped_with_full_count(self):
        n = RECLASSIFIED_ACCOUNTS_LIST_CAP + 5
        prior = [_acct(f"Account {i}", 10, type_="asset") for i in range(n)]
        current = [_acct(f"Account {i}", 10, type_="expense") for i in range(n)]
        d = compare_trial_balances(prior, current).to_dict()
        assert len(d["reclassified_accounts"]) == RECLASSIFIED_ACCOUNTS_LIST_CAP
        assert d["reclassified_account_count"] == n

    def test_closed_account_uses_prior_type(self):
        prior = [_acct("Accrued Rent", credit=900, type_="liability"), _acct("Cash", 900)]
        current = [_acct("Cash", 900)]
        m = _movement(compare_trial_balances(prior, current), "Accrued Rent")
        assert m.movement_type.value == "closed_account"
        assert (m.prior_type, m.current_type) == ("liability", None)
        assert m.account_type == "liability"
        assert m.classification_changed is False
        assert m.lead_sheet_category == "Current Liabilities"

    def test_new_account_uses_current_type(self):
        m = _movement(
            compare_trial_balances(
                [_acct("Cash", 10)], [_acct("Cash", 10), _acct("Grant Income", credit=50, type_="revenue")]
            ),
            "Grant Income",
        )
        assert (m.prior_type, m.current_type) == (None, "revenue")
        assert m.lead_sheet == "L"

    def test_csv_columns_and_count(self):
        summary = compare_trial_balances(self.PRIOR, self.CURRENT)
        rows = list(csv.reader(io.StringIO(export_movements_csv(summary))))
        header = rows[0]
        assert header[-3:] == ["Prior Type", "Current Type", "Reclassified Between Periods"]
        deposits = next(r for r in rows if r and r[0] == "Customer Deposits")
        assert deposits[-3:] == ["asset", "liability", "Yes"]
        cash = next(r for r in rows if r and r[0] == "Cash - Operating")
        assert cash[-3:] == ["asset", "asset", ""]
        assert ["Reclassified Between Periods", "1"] in rows


# =============================================================================
# Three-way (budget) path
# =============================================================================


class TestThreeWay:
    def test_budget_only_uses_budget_type(self):
        prior = [_acct("Cash", 100)]
        current = [_acct("Cash", 120)]
        budget = [
            _acct("Cash", 110),
            _acct("Sponsorships", 500, type_="expense"),
            _acct("Mystery Line", 50, type_="unknown"),
            _acct("Long-term Note Receivable", 900, type_="asset", subtype="Non-current Asset"),
        ]
        result = compare_three_periods(prior, current, budget).to_dict()
        by_name = {m["account_name"]: m for m in result["all_movements"]}
        assert by_name["Sponsorships"]["lead_sheet"] == "N"
        assert by_name["Sponsorships"]["account_type"] == "expense"
        assert by_name["Mystery Line"]["lead_sheet"] == "Z"
        assert by_name["Long-term Note Receivable"]["lead_sheet"] == "F"

    def test_reclassified_carried_to_three_way(self):
        prior = [_acct("Customer Deposits", 2000, type_="asset")]
        current = [_acct("Customer Deposits", credit=3000, type_="liability")]
        budget = [_acct("Customer Deposits", credit=2500, type_="liability")]
        result = compare_three_periods(prior, current, budget).to_dict()
        assert result["reclassified_accounts"] == ["Customer Deposits"]
        assert result["reclassified_account_count"] == 1
        assert result["all_movements"][0]["classification_changed"] is True
        ThreeWayMovementSummaryResponse.model_validate(result)
        rows = list(
            csv.reader(io.StringIO(export_movements_csv(compare_three_periods(prior, current, budget), True, True)))  # type: ignore[arg-type]
        )
        assert rows[0][-3:] == ["Prior Type", "Current Type", "Reclassified Between Periods"]
        deposits = next(r for r in rows if r and r[0] == "Customer Deposits")
        assert deposits[-3:] == ["asset", "liability", "Yes"]


# =============================================================================
# Parity with the statements (one code path)
# =============================================================================


_PARITY_TB = [
    ("Checking", 25000, 0, "asset", ""),
    ("Accounts Receivable", 18000, 0, "asset", ""),
    ("Notes Receivable - Officer", 4000, 0, "asset", "Non-current Asset"),
    ("Inventory Asset", 15000, 0, "asset", ""),
    ("Deposits", 1200, 0, "asset", ""),
    ("Furniture and Equipment", 30000, 0, "asset", ""),
    ("Accumulated Depreciation", 0, 9000, "asset", ""),
    ("Accounts Payable", 0, 12000, "liability", ""),
    ("Credit Card", 0, 3500, "liability", ""),
    ("Payroll Liabilities", 0, 2200, "liability", ""),
    ("Loan Payable", 0, 20000, "liability", ""),
    ("Deferred Revenue", 0, 4000, "liability", "Long-term Liability"),
    ("Owner's Investment", 0, 25000, "equity", ""),
    ("Retained Earnings", 0, 17500, "equity", ""),
    ("Sales", 0, 150000, "revenue", ""),
    ("Cost of Goods Sold", 80000, 0, "expense", ""),
    ("Accrued Rent", 0, 1100, "liability", ""),
    ("Bank Service Charges", 300, 0, "expense", ""),
    ("Taxes and Licenses", 900, 0, "unknown", ""),
    ("Sundry", 100, 0, "unknown", ""),
]


def test_parity_with_statements_lead_sheets():
    accounts = [{"account": n, "debit": d, "credit": c, "type": t} for n, d, c, t, _ in _PARITY_TB]
    subtypes = {n: s for n, _, _, _, s in _PARITY_TB if s}
    statements = group_by_lead_sheet(accounts, follow_classifier=True, subtypes=subtypes)
    statement_sheet = {a["account"]: a["lead_sheet"] for s in statements.summaries for a in s.accounts}

    period = [{**a, **({"subtype": subtypes[a["account"]]} if a["account"] in subtypes else {})} for a in accounts]
    summary = compare_trial_balances(period, period)
    multi_period_sheet = {m.account_name: m.lead_sheet for m in summary.all_movements}
    assert multi_period_sheet == statement_sheet
    # Sanity: the TB really exercises the classifier rules.
    assert statement_sheet["Taxes and Licenses"] == "Z"
    assert statement_sheet["Notes Receivable - Officer"] == "F"
    assert statement_sheet["Deferred Revenue"] == "J"


def test_public_helper_matches_group_by_lead_sheet_for_each_account():
    for name, d, c, t, sub in _PARITY_TB:
        grouped = group_by_lead_sheet(
            [{"account": name, "debit": d, "credit": c, "type": t}],
            follow_classifier=True,
            subtypes={name: sub} if sub else None,
        )
        expected = grouped.summaries[0].accounts[0]["lead_sheet"]
        assigned = assign_lead_sheet_following_classifier(name, AccountCategory(t), sub or None)
        assert assigned.lead_sheet.value == expected, name


def test_public_helper_respects_an_override():
    a = assign_lead_sheet_following_classifier("Taxes and Licenses", AccountCategory.UNKNOWN, None, LeadSheet.N)
    assert a.lead_sheet == LeadSheet.N and a.is_override


# =============================================================================
# Memo: procedures and cash note from the type / lead sheet, not the name
# =============================================================================


def _mv(name, account_type, lead_sheet, lead_sheet_category, change_amount, change_percent, significance="material"):
    return {
        "account_name": name,
        "account_type": account_type,
        "lead_sheet": lead_sheet,
        "lead_sheet_category": lead_sheet_category,
        "prior_balance": 1000.0,
        "current_balance": 1000.0 + change_amount,
        "change_amount": change_amount,
        "change_percent": change_percent,
        "display_change_amount": change_amount,
        "display_change_percent": change_percent,
        "movement_type": "increase",
        "significance": significance,
    }


class TestMemo:
    def test_procedure_category_from_type_and_lead_sheet(self):
        assert (
            _classify_account_for_procedure(_mv("Accrued Rent", "liability", "G", "Current Liabilities", -500, 50))
            == "liability"
        )
        assert (
            _classify_account_for_procedure(_mv("Deferred Revenue", "liability", "H", "Current Liabilities", -1, 1))
            == "liability"
        )
        assert _classify_account_for_procedure(_mv("Purchases", "expense", "M", "Cost of Sales", 1, 1)) == "cogs"
        assert _classify_account_for_procedure(_mv("Checking", "asset", "A", "Current Assets", 1, 1)) == "cash"
        assert _classify_account_for_procedure(_mv("Sundry", "unknown", "Z", "Unclassified", 1, 1)) == "unknown"
        assert _classify_account_for_procedure(_mv("Fees", "revenue", "L", "Revenue", 1, 1)) == "revenue"

    def test_accrued_rent_gets_the_liability_procedure(self):
        story: list = []
        styles = _styles()
        _build_suggested_procedures(
            story, styles, [_mv("Accrued Rent", "liability", "G", "Current Liabilities", -500, 50)]
        )
        text = " ".join(getattr(p, "text", "") for p in story)
        expected = get_follow_up_procedure("multi_period", "apc_liability_increase")
        expense = get_follow_up_procedure("multi_period", "apc_expense_increase")
        assert expected and expected != expense
        assert expected[:40] in text.replace("&amp;", "&")
        assert expense[:40] not in text.replace("&amp;", "&")

    def test_bank_service_charges_get_no_cash_note(self):
        story: list = []
        _build_cash_context(
            story, _styles(), [_mv("Bank Service Charges", "expense", "N", "Operating Expenses", 900, 90)]
        )
        assert story == []

    def test_lead_sheet_a_account_gets_the_cash_note(self):
        story: list = []
        _build_cash_context(story, _styles(), [_mv("Checking", "asset", "A", "Current Assets", 900, 90)])
        assert any("Cash increase" in getattr(p, "text", "") for p in story)

    def test_memo_lists_reclassified_accounts(self):
        from pypdf import PdfReader

        prior = [_acct("Customer Deposits", 2000, type_="asset"), _acct("Cash", 100)]
        current = [_acct("Customer Deposits", credit=3000, type_="liability"), _acct("Cash", 100)]
        result = compare_trial_balances(prior, current).to_dict()
        payload = MultiPeriodMemoInput.model_validate(result).model_dump(exclude_none=True)
        assert payload["reclassified_accounts"] == ["Customer Deposits"]
        pdf = generate_multi_period_memo(result)
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)
        assert "Reclassified Between Periods (1)" in text
        assert "Customer Deposits" in text

    def test_lines_added_together_are_named_in_the_memo_and_the_csv(self):
        from pypdf import PdfReader

        # Rent 60 + 35 = 95 under two spellings; postage 4 + 6 = 10 on two lines of one name.
        prior = [_acct("Rent Expense", 90), _acct("Postage", 9)]
        current = [_acct("Rent Expense", 60), _acct("RENT EXPENSE", 35), _acct("Postage", 4), _acct("Postage", 6)]
        summary = compare_trial_balances(prior, current, prior_label="FY1", current_label="FY2")
        result = summary.to_dict()
        combined = {tuple(w["original_accounts"]): w["line_count"] for w in result["duplicate_account_warnings"]}
        assert combined == {("RENT EXPENSE", "Rent Expense"): 2, ("Postage",): 2}

        payload = MultiPeriodMemoInput.model_validate(result).model_dump(exclude_none=True)
        pdf = generate_multi_period_memo(payload)
        text = " ".join("\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages).split())
        assert "Combined Accounts (2)" in text
        assert "FY2: RENT EXPENSE, Rent Expense (2 lines); FY2: Postage (2 lines)" in text

        csv_text = export_movements_csv(summary)
        assert "Combined Accounts,2" in csv_text
        assert "FY2,2,RENT EXPENSE; Rent Expense" in csv_text
        assert "FY2,2,Postage" in csv_text

    def test_budget_lines_added_together_carry_the_budget_label_in_the_csv(self):
        budget = [_acct("Rent Expense", 60), _acct("Rent Expense", 35)]
        actual = [_acct("Rent Expense", 95)]
        summary = compare_three_periods(actual, actual, budget, budget_label="Plan")
        assert "Plan,2,Rent Expense" in export_movements_csv(summary, include_budget=True, budget_data=True)

    def test_nothing_is_reported_when_no_lines_were_added_together(self):
        summary = compare_trial_balances([_acct("Rent Expense", 90)], [_acct("Rent Expense", 95)])
        assert summary.duplicate_account_warnings == []
        assert "COMBINED ACCOUNTS" not in export_movements_csv(summary)


def _styles() -> dict:
    from shared.memo_base import create_memo_styles

    return create_memo_styles()
