"""Budget vs Actual favorable / unfavorable classification."""

from multi_period_comparison import (
    BudgetVariance,
    SignificanceTier,
    _classify_variance_direction,
    _commentary_prompt,
    compare_three_periods,
)


class TestRevenueVariance:
    def test_actual_exceeds_budget_favorable(self):
        # Revenue is credit-normal. Actual -1200 vs budget -1000 →
        # variance_amount (current - budget) = -200.
        assert _classify_variance_direction(-200.0, "Revenue") == "favorable"

    def test_actual_below_budget_unfavorable(self):
        # Revenue fell short. variance_amount = +200.
        assert _classify_variance_direction(200.0, "Revenue") == "unfavorable"

    def test_on_budget_under_tolerance(self):
        assert _classify_variance_direction(0.005, "Revenue") == "on_budget"


class TestExpenseVariance:
    def test_over_spent_unfavorable(self):
        # Expense is debit-normal. Actual 600 vs budget 500 → variance +100.
        assert _classify_variance_direction(100.0, "Operating Expenses") == "unfavorable"

    def test_under_spent_favorable(self):
        # Spent less than budget.
        assert _classify_variance_direction(-100.0, "Operating Expenses") == "favorable"

    def test_cogs_classified_like_expense(self):
        assert _classify_variance_direction(50.0, "Cost of Sales") == "unfavorable"


def _line(account, account_type, debit=0, credit=0):
    return {"account": account, "type": account_type, "debit": debit, "credit": credit}


class TestThreeWayDirections:
    """Budget directions as the comparison reports them, for the lead sheets the accounts really go to."""

    def _result(self, current, budget):
        result = compare_three_periods([], current, budget, materiality_threshold=1_000).to_dict()
        return result, {m["account_name"]: m["budget_variance"] for m in result["all_movements"]}

    def test_cost_of_sales_and_other_items_have_a_direction(self):
        # COGS 800 against 650: 150 over, unfavorable. Interest income 90 against 50: 40 over, favorable.
        result, variances = self._result(
            [_line("Cost of Goods Sold", "expense", debit=800), _line("Interest Income", "revenue", credit=90)],
            [_line("Cost of Goods Sold", "expense", debit=650), _line("Interest Income", "revenue", credit=50)],
        )
        cogs, interest = variances["Cost of Goods Sold"], variances["Interest Income"]
        assert (float(cogs["variance_amount"]), cogs["variance_direction"]) == (150.0, "unfavorable")
        assert (float(interest["variance_amount"]), interest["variance_direction"]) == (-40.0, "favorable")
        assert result["accounts_over_budget"] == 2
        assert result["accounts_favorable"] == 1
        assert result["accounts_unfavorable"] == 1

    def test_budget_lines_with_the_same_name_are_added_together(self):
        # 60 + 35 = 95 against an actual of 95: on budget.
        result, variances = self._result(
            [_line("Rent Expense", "expense", debit=95)],
            [_line("Rent Expense", "expense", debit=60), _line("RENT EXPENSE", "expense", debit=35)],
        )
        assert float(variances["Rent Expense"]["budget_balance"]) == 95.0
        assert variances["Rent Expense"]["variance_direction"] == "on_budget"
        (sheet,) = result["lead_sheet_summaries"]
        assert float(sheet["budget_total"]) == 95.0
        (warning,) = result["duplicate_account_warnings"]
        assert warning["period"] == "budget"
        assert warning["original_accounts"] == ["RENT EXPENSE", "Rent Expense"]


class TestBalanceSheetVariance:
    def test_assets_return_neutral(self):
        assert _classify_variance_direction(500.0, "Current Assets") == "neutral"
        assert _classify_variance_direction(-500.0, "Non-Current Assets") == "neutral"

    def test_liabilities_return_neutral(self):
        assert _classify_variance_direction(300.0, "Current Liabilities") == "neutral"

    def test_equity_returns_neutral(self):
        assert _classify_variance_direction(200.0, "Equity") == "neutral"

    def test_unknown_category_returns_neutral(self):
        assert _classify_variance_direction(100.0, "Something Else") == "neutral"


class TestCommentaryPrompt:
    def test_prompt_includes_account_and_category(self):
        prompt = _commentary_prompt("5000 Rent Expense", 15000.0, "unfavorable", "Operating Expenses")
        assert "5000 Rent Expense" in prompt
        assert "Operating Expenses" in prompt
        assert "unfavorable" in prompt

    def test_prompt_mentions_material_driver_categories(self):
        prompt = _commentary_prompt("Revenue", -50000.0, "favorable", "Revenue")
        low = prompt.lower()
        # The prompt should guide the auditor to categorise the driver.
        assert any(tok in low for tok in ("timing", "estimate", "one-time", "run-rate"))


class TestSerialisation:
    def test_to_dict_includes_direction(self):
        bv = BudgetVariance(
            budget_balance=1000.0,
            variance_amount=100.0,
            variance_percent=10.0,
            variance_significance=SignificanceTier.SIGNIFICANT,
            variance_direction="unfavorable",
        )
        d = bv.to_dict()
        assert d["variance_direction"] == "unfavorable"
        # Commentary prompt absent when not supplied.
        assert "commentary_prompt" not in d

    def test_to_dict_includes_commentary_when_set(self):
        bv = BudgetVariance(
            budget_balance=1000.0,
            variance_amount=100.0,
            variance_percent=10.0,
            variance_significance=SignificanceTier.MATERIAL,
            variance_direction="unfavorable",
            commentary_prompt="document driver",
        )
        d = bv.to_dict()
        assert d["commentary_prompt"] == "document driver"
