"""
W-2 reconciliation input handling and limits.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from w2_reconciliation_engine import (
    EmployeePayroll,
    EmployeeW2Draft,
    HsaCoverage,
    W2ReconciliationConfig,
    reconcile_w2,
)

D = Decimal


def _employee(employee_id="A1", **overrides) -> EmployeePayroll:
    values = dict(
        employee_id=employee_id,
        employee_name="Alex",
        age=40,
        federal_wages=D("100000"),
        federal_withholding=D("15000"),
        ss_wages=D("100000"),
        ss_tax_withheld=D("6200"),
        medicare_wages=D("100000"),
        medicare_tax_withheld=D("1450"),
    )
    values.update(overrides)
    return EmployeePayroll(**values)


def _draft(employee: EmployeePayroll, **overrides) -> EmployeeW2Draft:
    values = dict(
        employee_id=employee.employee_id,
        box_1_federal_wages=employee.federal_wages,
        box_2_federal_withholding=employee.federal_withholding,
        box_3_ss_wages=employee.ss_wages,
        box_4_ss_tax_withheld=D("6200.00"),
        box_5_medicare_wages=employee.medicare_wages,
        box_6_medicare_tax_withheld=D("1450.00"),
        box_12_code_d_401k=employee.retirement_401k,
        box_12_code_w_hsa=employee.hsa_contributions,
        box_12_code_s_simple=employee.retirement_simple_ira,
    )
    values.update(overrides)
    return EmployeeW2Draft(**values)


def _kinds(employees, drafts) -> list[str]:
    result = reconcile_w2(W2ReconciliationConfig(tax_year=2025, employees=employees, w2_drafts=drafts)).to_dict()
    return [d["kind"] for d in result["employee_discrepancies"]]


def test_clean_employee_has_no_discrepancies():
    employee = _employee()
    assert _kinds([employee], [_draft(employee)]) == []


def test_box_4_is_compared_with_what_payroll_actually_withheld():
    """Payroll withheld $15,500 while box 4 says $6,200: a discrepancy."""
    employee = _employee(ss_tax_withheld=D("15500"))
    assert "ss_tax_withheld_vs_payroll" in _kinds([employee], [_draft(employee)])


def test_box_12_codes_are_compared_with_payroll():
    """Draft code D $1,000 against payroll $10,000 is a discrepancy."""
    employee = _employee(retirement_401k=D("10000"), retirement_plan_type="401k")
    kinds = _kinds([employee], [_draft(employee, box_12_code_d_401k=D("1000"))])
    assert "box_12_vs_payroll" in kinds


def test_deferral_over_the_limit_is_flagged_without_a_plan_type():
    """$30,000 of 401(k) deferrals at age 40 is over the limit even with no plan type."""
    employee = _employee(retirement_401k=D("30000"))
    assert "retirement_over_limit" in _kinds([employee], [_draft(employee)])


def test_duplicate_orphan_and_padded_ids_are_reported():
    """A duplicate does not replace the first draft, an orphan is not summed
    silently, and "B1 " matches B1."""
    a1, b1 = _employee("A1"), _employee("B1")
    drafts = [_draft(a1), _draft(a1), _draft(b1, employee_id="B1 "), _draft(_employee("ZZ"))]
    summary = reconcile_w2(W2ReconciliationConfig(tax_year=2025, employees=[a1, b1], w2_drafts=drafts)).summary
    assert summary["duplicate_w2_drafts"] == ["A1"]
    assert summary["orphan_w2_drafts"] == ["ZZ"]
    assert summary["employees_missing_w2_draft"] == []


def test_additional_medicare_notice_is_not_counted_as_a_discrepancy():
    """A clean high earner has no discrepancy, only the informational notice."""
    employee = _employee(
        federal_wages=D("250000"),
        ss_wages=D("250000"),
        ss_tax_withheld=D("0"),
        medicare_wages=D("250000"),
        medicare_tax_withheld=D("0"),
    )
    draft = _draft(
        employee,
        box_3_ss_wages=D("176100"),
        box_4_ss_tax_withheld=D("10918.20"),
        box_6_medicare_tax_withheld=D("4075.00"),
    )
    summary = reconcile_w2(W2ReconciliationConfig(tax_year=2025, employees=[employee], w2_drafts=[draft])).summary
    assert summary["total_employee_discrepancies"] == 0
    assert summary["informational_notices"] == 1


def test_negative_tolerance_is_rejected():
    """A tolerance of -1 would flag every line HIGH with a zero difference."""
    import pytest

    from w2_reconciliation_engine import W2ReconciliationInputError

    employee = _employee()
    with pytest.raises(W2ReconciliationInputError, match="Tolerance"):
        reconcile_w2(
            W2ReconciliationConfig(tax_year=2025, employees=[employee], w2_drafts=[_draft(employee)], tolerance=D("-1"))
        )


def test_hsa_contributions_without_a_coverage_tier_are_reported_as_not_checked():
    """There is no limit to compare them with, so a clean list must not imply that 20,000 was within one."""
    employees = [_employee("A1", hsa_contributions=D("20000")), _employee("A2")]
    result = reconcile_w2(W2ReconciliationConfig(tax_year=2025, employees=employees))

    (notice,) = [n for n in result.checks_not_run if n["check"] == "hsa_contribution_limit"]
    assert notice["reason"] == "hsa_coverage_not_supplied"
    assert notice["employee_ids"] == ["A1"]
    assert "$20,000.00" in notice["message"]


def test_no_hsa_notice_when_coverage_is_given_or_there_are_no_contributions():
    employees = [_employee("A1", hsa_contributions=D("4000"), hsa_coverage=HsaCoverage.SELF_ONLY), _employee("A2")]
    result = reconcile_w2(W2ReconciliationConfig(tax_year=2025, employees=employees))
    assert not [n for n in result.checks_not_run if n["check"] == "hsa_contribution_limit"]
