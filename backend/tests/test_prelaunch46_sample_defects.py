"""Pre-launch order 46: the defects the public samples showed, read from the memo the product prints.

Each sample is built through the product's own routes (``generate_sample_reports``), so a figure the
page leaves out, a field an export model drops and a sentence a memo writes are all in reach.
"""

from __future__ import annotations

import io
import re
from collections.abc import Callable
from decimal import Decimal

import pytest
from pypdf import PdfReader

import generate_sample_reports as generator


def pdf_text(pdf: bytes) -> str:
    return " ".join(" ".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages).split())


@pytest.fixture(scope="module")
def memo():
    """``memo(generator.ar_aging)`` is the text of that sample, built once."""
    with generator._product() as (client, clock):
        run = generator.Run(client, clock)
        texts: dict[str, str] = {}

        def read(build: Callable[[generator.Run], bytes]) -> str:
            if build.__name__ not in texts:
                texts[build.__name__] = pdf_text(build(run))
            return texts[build.__name__]

        yield read


class TestSampling:
    """Items 2 and 15."""

    def test_the_evaluation_prints_the_design_it_was_sent(self, memo):
        text = memo(generator.sampling_evaluation)
        assert "Population Size" in text
        for line in (
            r"Confidence Level [. ]+95%",
            r"Confidence Factor [. ]+3\.0000",
            r"Calculated Sample Size [. ]+58",
        ):
            assert re.search(line, text), line
        assert "Not provided" not in text

    def test_a_design_field_the_request_leaves_out_is_not_a_zero(self):
        from sampling_memo_generator import generate_sampling_design_memo

        text = pdf_text(generate_sampling_design_memo({"method": "mus"}))
        assert text.count("Not provided") >= 5
        assert "$0.00" not in text

    def test_the_line_break_is_a_line_break(self, memo):
        assert "<br" not in memo(generator.sampling_evaluation)

    def test_the_design_memo_previews_the_selection(self, memo):
        assert "Sample Selection Preview" in memo(generator.sampling_design)


class TestThreeWayMatch:
    """Item 3."""

    def test_completeness_is_a_percentage(self, memo):
        text = memo(generator.three_way_match)
        assert "Data Completeness 1%" not in text
        assert "Column Confidence Not available" not in text

    def test_receipts_without_amounts_are_not_a_zero_total(self, memo):
        assert "Receipts Quantities only" in memo(generator.three_way_match)

    def test_the_match_rate_does_not_clear_the_run(self, memo):
        text = memo(generator.three_way_match).lower()
        assert "no concern" not in text
        assert "best practice" not in text

    def test_a_variance_names_its_vendor_and_documents(self):
        from three_way_match_engine import Invoice, PurchaseOrder, ThreeWayMatchConfig, _compute_variances

        po = PurchaseOrder(po_number="PO-9", vendor="Example Vendor", total_amount=Decimal("100"))
        invoice = Invoice(invoice_number="INV-9", vendor="Example Vendor", total_amount=Decimal("150"))
        variances = _compute_variances(po, invoice, None, ThreeWayMatchConfig())
        assert variances
        for v in (item.to_dict() for item in variances):
            assert (v["vendor"], v["po_number"], v["invoice_number"]) == ("Example Vendor", "PO-9", "INV-9")


class TestRevenue:
    """Items 4 and 5."""

    @pytest.mark.parametrize("name", ["Maintenance contracts", "Contract revenue", "Contractor services"])
    def test_a_contract_is_not_contra_revenue(self, name):
        from services.audit.revenue_testing.analysis import RevenueTestingConfig, _is_contra_revenue

        assert not _is_contra_revenue(name, None, RevenueTestingConfig().contra_keywords)

    @pytest.mark.parametrize("name", ["Contra-Revenue", "Sales Returns", "SalesReturns", "Customer refunds"])
    def test_contra_revenue_is_still_found(self, name):
        from services.audit.revenue_testing.analysis import RevenueTestingConfig, _is_contra_revenue

        assert _is_contra_revenue(name, None, RevenueTestingConfig().contra_keywords)

    def test_no_result_is_stated_for_a_test_that_did_not_run(self, memo):
        assert "SSP Allocation testing flagged no" not in memo(generator.revenue_testing)


class TestTestsThatDidNotRun:
    """Item 5, in the other memos."""

    def test_bank_reconciliation(self):
        from bank_reconciliation_memo_generator import generate_bank_rec_memo

        text = pdf_text(generate_bank_rec_memo({"summary": {"matched_count": 3}}))
        assert "No exceptions flagged" not in text
        assert "The reconciliation tests were not run" in text

    def test_engagement_dashboard(self):
        from engagement_dashboard_memo import generate_engagement_dashboard_memo

        text = pdf_text(generate_engagement_dashboard_memo({}))
        assert "low risk profiles" not in text
        assert "Not assessed: no report results were provided." in text


class TestAccountsPayable:
    """Item 6."""

    def test_same_day_payments_have_their_own_table(self, memo):
        text = memo(generator.ap_payment_testing)
        assert "that together exceed a limit" in text
        assert "Payments That Day" in text

    def test_no_payment_is_far_below_a_limit(self, memo):
        # $435.26 was printed as $9,564.74 "below" a limit of $10,000.
        assert "$9,564.74" not in memo(generator.ap_payment_testing)

    def test_the_duplicate_table_has_no_empty_column(self, memo):
        text = memo(generator.ap_payment_testing)
        assert "Payment 2" not in text
        assert "Vendor Invoice # Payment Date Times Paid Amount Check #" in text

    def test_the_vendor_pair_is_printed_with_its_totals(self, memo):
        text = memo(generator.ap_payment_testing)
        assert "98% $0.00 $0.00" not in text
        assert "(1 pair)" in text


def test_ar_aging_does_not_print_a_zero_flag_rate(memo):
    """Item 7: the tests read two populations, so there is no single rate."""
    text = memo(generator.ar_aging)
    assert "Not computed; see the rate of each test" in text
    assert "Overall Flag Rate" in text


def test_the_population_profile_states_what_was_measured(memo):
    """Item 8: 15.25 was said to exceed a limit of 15.507."""
    text = memo(generator.population_profile)
    assert "exceeds the conformance threshold" not in text
    assert "mean absolute deviation of 0.0" in text
    assert "(s)" not in text


class TestPayroll:
    """Item 11."""

    def test_the_last_four_digits_are_printed(self):
        import re

        from services.audit.payroll_testing.analysis import run_payroll_testing

        rows = [
            {"Employee ID": f"E{i}", "Employee Name": name, "Pay Date": "2025-01-15", "Gross Pay": 1000 + i,
             "Bank Account": "000123456789"}
            for i, name in enumerate(("Ann Example", "Bob Sample"))
        ]  # fmt: skip
        result = run_payroll_testing(list(rows[0]), rows).to_dict()
        masked = re.findall(r"'account_masked': '([^']*)'", repr(result))
        assert masked and set(masked) == {"****6789"}

    def test_the_total_covers_every_flagged_payment(self, memo):
        assert "Total post-termination payments (all 3 flagged payments, of every severity)" in memo(
            generator.payroll_testing
        )


class TestAccruals:
    """Item 9."""

    @staticmethod
    def _checklist(*names):
        from accrual_completeness_engine import compute_accrual_completeness

        balances = {name: {"debit": 0.0, "credit": 1000.0} for name in names}
        report = compute_accrual_completeness(balances, dict.fromkeys(names, "liability"))
        return report, {c.expected_name: c.detected for c in report.expected_accrual_checklist}

    def test_income_taxes_payable_is_the_tax_accrual(self, memo):
        report, found = self._checklist("2300 — Income Taxes Payable")
        assert found["Tax Accrual"]
        assert report.accrual_account_count == 0, "the accrual ratio must not change"
        assert "Tax Accrual Current period tax provision Not Found" not in memo(generator.accrual_completeness)

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("Sales Tax Payable", "Tax Accrual"),  # collected for others
            ("Notes Payable - Legal Settlement Loan", "Legal Accrual"),  # borrowing
            ("Accrued Option Premiumization Gasket", "Utilities Accrual"),  # "gas" inside a word
            ("Accrued Cryptography Fees", "Vacation / PTO"),  # "pto" inside a word
        ],
    )
    def test_a_name_that_only_looks_like_the_accrual_does_not_clear_it(self, name, expected):
        assert not self._checklist(name)[1][expected]

    def test_current_is_not_rent(self):
        from accrual_completeness_engine import _build_reasonableness_results

        report, _ = self._checklist("Accrued current liabilities")
        (result,) = _build_reasonableness_results(report.accrual_accounts, 120_000.0)
        assert "5% allocation" not in result.driver_source


class TestExpenses:
    """Item 10."""

    def test_no_prior_period_is_said_and_no_change_is_printed(self, memo):
        text = memo(generator.expense_category)
        assert "No prior period was provided" in text
        assert "$0 (N/A)" not in text

    def test_no_industry_is_compared(self, memo):
        text = memo(generator.expense_category)
        assert "No industry comparison was made." in text
        assert "professional services and capital management" not in text


class TestWordingAndLayout:
    """Items 13, 14 and 16."""

    def test_the_methodology_labels(self, memo):
        assert "missing-field findings" not in memo(generator.revenue_testing)
        assert "each finding" not in memo(generator.ar_aging)

    def test_journal_entry_dates_and_issues_are_whole(self, memo):
        import re

        text = memo(generator.journal_entry_testing)
        assert not re.search(r"20\d\d-\d\d-\d \d\b", text)
        assert "standard deviations from account mean" in text or "standard deviations from the" in text

    @pytest.mark.parametrize("sample", [s.build for s in generator.SAMPLES], ids=lambda b: b.__name__)
    def test_counts_are_singular_or_plural(self, memo, sample):
        import re

        text = memo(sample)
        units = "entries|items|payments|accounts|rows|assets|employees|invoices|customers|pairs|findings|variances"
        assert not re.findall(rf"(?<![\d.,/$%-])\b1 (?:{units})\b", text)
        assert "1 flagged carry" not in text
        assert "(s)" not in text


def test_keywords_match_words():
    from shared.keyword_match import contains_keyword

    assert contains_keyword("Clearing account", ["clearing"])
    assert not contains_keyword("Basket and Task", ["ask"])
    assert not contains_keyword(None, ["ask"])
    assert not contains_keyword("anything", [])


def test_counts_agree_with_their_units():
    from shared.plurals import counted, pick

    assert [counted(n, "entry") for n in (0, 1, 1200)] == ["0 entries", "1 entry", "1,200 entries"]
    assert counted(2, "batch") == "2 batches"
    assert pick(1, "carries", "carry") == "carries"


class TestFlux:
    """Item 17."""

    def test_an_account_has_its_number_and_its_name(self, memo):
        text = memo(generator.flux_expectations)
        assert "4000 — " in text
        assert "Highest Risk Variance" in text

    def test_growth_in_a_credit_balance_is_positive_and_the_rule_is_stated_once(self, memo):
        text = memo(generator.flux_expectations)
        assert text.count("on the economic basis") == 1
        assert " Cr " in text and " Dr " in text

    @pytest.mark.parametrize(
        ("kind", "name", "prior", "current", "change", "percent"),
        [
            ("revenue", "Product Revenue", -100.0, -150.0, 50.0, 50.0),
            ("liability", "Accounts Payable", -200.0, -100.0, -100.0, -50.0),
            ("equity", "Common Stock", -100.0, -110.0, 10.0, 10.0),
            ("equity", "Treasury Stock", 100.0, 150.0, 50.0, 50.0),
            ("asset", "Cash", 100.0, 80.0, -20.0, -20.0),
            ("Unknown", "Other", -100.0, -150.0, -50.0, -50.0),
        ],
    )
    def test_the_sign_is_the_multi_period_sign(self, kind, name, prior, current, change, percent):
        from services.audit.flux.analysis import FluxEngine

        def side(net):
            return {"9000": {"net": net, "type": kind, "name": name}}

        item = FluxEngine(10.0).compare(side(current), side(prior)).to_dict()["items"][0]
        assert item["account"] == "9000"  # the key expectations are matched on
        assert item["account_label"] == f"9000 — {name}"
        assert item["display_change_amount"] == pytest.approx(change)
        assert item["display_change_percent"] == pytest.approx(percent)
        assert item["delta_amount"] == pytest.approx(current - prior)

    def test_the_lead_sheets_print_the_name(self):
        from openpyxl import load_workbook

        from export.serializers.excel import serialize_leadsheets_excel
        from flux_engine import FluxEngine
        from recon_engine import ReconEngine
        from shared.export_schemas import LeadSheetInput

        flux = FluxEngine(1.0).compare({"4000": {"net": -5.0, "type": "revenue", "name": "Product Revenue"}}, {})
        recon = ReconEngine(1.0).calculate_scores(flux)
        payload = LeadSheetInput.model_validate({"flux": flux.to_dict(), "recon": recon.to_dict(), "filename": "x"})
        book = load_workbook(io.BytesIO(serialize_leadsheets_excel(payload)))
        cells = [cell.value for sheet in book for row in sheet.iter_rows() for cell in row]
        assert "4000 — Product Revenue" in cells


class TestStatementsWithoutAPriorPeriod:
    """Item 18."""

    @staticmethod
    def statements(prior: bool):
        from financial_statement_builder import FinancialStatementBuilder

        def grouping(cash, revenue, equity):
            rows = [("A", "Cash", cash), ("K", "Equity", equity), ("L", "Revenue", revenue)]
            return {"summaries": [{"lead_sheet": k, "lead_sheet_name": n, "net_balance": v} for k, n, v in rows]}

        before = grouping(100.0, 0.0, -100.0) if prior else None
        return FinancialStatementBuilder(
            grouping(600.0, -500.0, -100.0), entity_name="Example", prior_lead_sheet_grouping=before
        ).build()

    def test_the_pdf_says_what_cannot_be_computed(self, memo):
        text = memo(generator.financial_statements)
        assert "strong earnings quality" not in text
        assert text.count("Not computed") >= 5
        assert "No prior-period trial balance was provided" in text

    def test_with_a_prior_period_the_totals_are_printed(self):
        from pdf_generator import generate_financial_statements_pdf

        text = pdf_text(generate_financial_statements_pdf(self.statements(True)))
        assert "Not computed" not in text
        assert "$500.00" in text

    def test_the_workbook_says_the_same(self):
        from openpyxl import load_workbook

        from excel_generator import generate_financial_statements_excel

        def totals(prior: bool):
            sheet = load_workbook(io.BytesIO(generate_financial_statements_excel(self.statements(prior))))[
                "Cash Flow Statement"
            ]
            return {str(row[0].value).strip(): row[1].value for row in sheet.iter_rows()}

        assert totals(False)["NET CHANGE IN CASH"] == "Not computed"
        assert float(totals(True)["NET CHANGE IN CASH"]) == 500.0


class TestKeywordsAreWords:
    """Item 46D.4: a keyword inside another word flagged, sorted or excused the wrong account."""

    @staticmethod
    def suspense(name):
        from account_classifier import AccountClassifier
        from audit.rules.suspense import detect_suspense_accounts

        found = detect_suspense_accounts({name: {"debit": 500.0, "credit": 0.0}}, 100.0, AccountClassifier(), {}, {})
        return found[0]["matched_keywords"] if found else []

    @pytest.mark.parametrize("name", ["Household Account Supplies", "Undisputed Claims", "Assets in Transition"])
    def test_not_suspense(self, name):
        assert self.suspense(name) == []

    @pytest.mark.parametrize(
        ("name", "keyword"),
        [
            ("Bank Clearing", "clearing"),
            ("SUSPENSEACCT", "suspense"),
            ("Owner Drawings", "owner draw"),
            ("Susp-Payroll", "susp-"),
            ("ClearingAccount", "clearing"),
        ],
    )
    def test_still_suspense(self, name, keyword):
        assert keyword in self.suspense(name)

    def test_one_spelling_counts_once(self):
        assert self.suspense("Inventory Write-Off") == ["write-off"]

    @pytest.mark.parametrize(
        ("name", "found"),
        [
            ("Domestic Receivables", False),
            ("Unaffiliated Investments", False),
            ("Unrelated Party Deposits", False),
            ("Loan to Affiliates", True),
            ("Related Party Receivable", True),
            ("IC Receivable - East", True),
        ],
    )
    def test_related_party(self, name, found):
        from account_classifier import AccountClassifier
        from audit.rules.relationships import detect_related_party_accounts

        rows = detect_related_party_accounts({name: {"debit": 500.0, "credit": 0.0}}, 1.0, AccountClassifier(), {}, {})
        assert bool(rows) is found

    @pytest.mark.parametrize(
        ("name", "action"),
        [
            ("Consulting - Cleveland", "material"),  # "land" excused it
            ("Apparent Differences", "material"),  # "rent"
            ("Equipment", None),
            ("Office Rent", "informational"),
            ("Office Rental", "informational"),
        ],
    )
    def test_round_balances(self, name, action):
        from classification_rules import AccountCategory, classify_round_number_tier

        assert classify_round_number_tier(name, AccountCategory.EXPENSE, None, 5000.0, 100000.0, 1000.0) == action

    @pytest.mark.parametrize(
        ("name", "key"),
        [("Taxi and Travel", None), ("Income Taxes", "interest_tax"), ("Taxation", "interest_tax")],
    )
    def test_a_taxi_is_not_a_tax(self, name, key):
        from expense_category_engine import _classify_expense_subcategory

        assert _classify_expense_subcategory(name) == key

    @pytest.mark.parametrize(
        ("role", "executive"),
        [("Contractor", False), ("Project Coordinator", False), ("CTO", True), ("Chief Engineer", True), ("VP", True)],
    )
    def test_executive_titles(self, role, executive):
        from services.audit.payroll_testing.analysis import parse_hr_master_rows

        rows = [{"employee_id": "7", "employee_name": "Example Person", "title": role, "job title": role}]
        assert [r.is_executive for r in parse_hr_master_rows(rows).values()] == [executive]

    @pytest.mark.parametrize(
        ("name", "factor"),
        [
            ("Basket Supplies", None),
            ("Task Order Costs", None),
            ("Diffuser Stock", None),
            ("Ask My Accountant", "High Risk Keyword (Suspense/Clearing)"),
            ("Payroll Clearing", "High Risk Keyword (Suspense/Clearing)"),
            ("Exchange Differences", "Reconciliation Discrepancy Account"),
        ],
    )
    def test_the_lead_sheet_note(self, name, factor):
        from services.audit.flux.analysis import FluxEngine
        from services.audit.flux.recon import ReconEngine

        # The number is the key, as in a trial balance with a code column: the name is read too.
        flux = FluxEngine(1e9).compare(
            {"1999": {"net": 17.0, "type": "asset", "name": name}}, {"1999": {"net": 17.0, "type": "asset"}}
        )
        by_name = FluxEngine(1e9).compare(
            {name: {"net": 17.0, "type": "asset"}}, {name: {"net": 17.0, "type": "asset"}}
        )
        for result in (flux, by_name):
            factors = ReconEngine(1e9).calculate_scores(result).scores[0].factors
            assert [f for f in factors if "Keyword" in f or "Discrepancy" in f] == ([factor] if factor else [])


def test_the_readiness_score_and_its_breakdown_agree(memo):
    text = memo(generator.preflight_report)
    score = re.search(r"Readiness Score [. ]+([\d.]+) / 100", text)
    total = re.search(r"Total 100% ([\d.]+) / 100", text)
    assert score and total and score[1] == total[1]
