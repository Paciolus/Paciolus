"""AP vendor-name variations and payroll address matching: the reference implementations the optimised
engines must agree with.

Copied verbatim from commit 92c21f23:
``services/audit/ap_testing/analysis.py::test_vendor_name_variations``
(renamed ``vendor_name_variations_reference`` so pytest does not collect it)
and ``services/audit/payroll_testing/analysis.py::_test_duplicate_bank_accounts``
(renamed ``duplicate_bank_accounts_reference``).
"""

from decimal import Decimal

from services.audit.ap_testing.analysis import APPayment, APTestingConfig, APTestResult, FlaggedPayment
from services.audit.payroll_testing.analysis import (
    FlaggedEmployee,
    PayrollColumnDetectionResult,
    PayrollEntry,
    PayrollTestingConfig,
    PayrollTestResult,
)
from shared.fuzzy_match import similarity_at_least
from shared.testing_enums import Severity, TestTier


def vendor_name_variations_reference(
    payments: list[APPayment],
    config: APTestingConfig,
) -> APTestResult:
    """AP-T11: Vendor Name Variations.

    Uses SequenceMatcher to find vendor names that are similar but not identical.
    This catches deliberate misspellings used to create ghost vendors.
    """
    if not config.vendor_variation_enabled:
        return APTestResult(
            test_name="Vendor Name Variations",
            test_key="vendor_name_variations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Test disabled.",
            flagged_entries=[],
        )

    # Collect unique vendor names and their total amounts
    vendor_totals: dict[str, Decimal] = {}
    vendor_payments: dict[str, list[APPayment]] = {}
    for p in payments:
        name = p.vendor_name.strip()
        if name:
            lower = name.lower()
            vendor_totals[lower] = vendor_totals.get(lower, Decimal("0")) + abs(p.amount)
            vendor_payments.setdefault(lower, []).append(p)

    unique_vendors = sorted(vendor_totals.keys())
    if len(unique_vendors) < 2:
        return APTestResult(
            test_name="Vendor Name Variations",
            test_key="vendor_name_variations",
            test_tier=TestTier.ADVANCED,
            entries_flagged=0,
            total_entries=len(payments),
            flag_rate=0.0,
            severity=Severity.LOW,
            skipped=True,
            description="Not enough unique vendors for variation analysis.",
            flagged_entries=[],
        )

    flagged_rows: set[int] = set()
    flagged: list[FlaggedPayment] = []

    for i in range(len(unique_vendors)):
        for j in range(i + 1, len(unique_vendors)):
            name_a = unique_vendors[i]
            name_b = unique_vendors[j]
            if name_a == name_b:
                continue
            ratio = similarity_at_least(name_a, name_b, config.vendor_variation_threshold)
            if ratio is None:
                continue

            combined_amount = vendor_totals[name_a] + vendor_totals[name_b]
            severity = Severity.HIGH if combined_amount > 50000 else Severity.MEDIUM

            for p in vendor_payments[name_a] + vendor_payments[name_b]:
                if p.row_number not in flagged_rows:
                    flagged_rows.add(p.row_number)
                    flagged.append(
                        FlaggedPayment(
                            entry=p,
                            test_name="Vendor Name Variations",
                            test_key="vendor_name_variations",
                            test_tier=TestTier.ADVANCED,
                            severity=severity,
                            issue=f"Similar vendor names: '{name_a}' vs '{name_b}' (similarity: {ratio:.0%})",
                            confidence=round(ratio, 2),
                            details={
                                "name_a": name_a,
                                "name_b": name_b,
                                "similarity": round(ratio, 2),
                                "combined_amount": round(combined_amount, 2),
                                # The two totals are part of the output, not of the matching.
                                "total_paid_a": round(vendor_totals[name_a], 2),
                                "total_paid_b": round(vendor_totals[name_b], 2),
                            },
                        )
                    )

    flag_rate = len(flagged) / max(len(payments), 1)
    return APTestResult(
        test_name="Vendor Name Variations",
        test_key="vendor_name_variations",
        test_tier=TestTier.ADVANCED,
        entries_flagged=len(flagged),
        total_entries=len(payments),
        flag_rate=flag_rate,
        severity=Severity.MEDIUM,
        description="Flags similar vendor names that may indicate ghost vendors or deliberate misspellings.",
        flagged_entries=flagged,
    )


def duplicate_bank_accounts_reference(
    entries: list[PayrollEntry],
    config: PayrollTestingConfig,
    detection: PayrollColumnDetectionResult,
) -> PayrollTestResult:
    """PR-T10: Duplicate Bank Accounts / Addresses — flag employees sharing bank/address."""
    flagged: list[FlaggedEmployee] = []

    if not config.enable_duplicates:
        return PayrollTestResult(
            test_name="Duplicate Bank Accounts / Addresses",
            test_key="PR-T10",
            test_tier=TestTier.ADVANCED.value,
            total_entries=len(entries),
            skipped=True,
            description="Disabled by configuration",
        )

    flagged_rows: set[int] = set()

    # Part A: Duplicate bank accounts (exact match)
    if detection.has_bank_accounts:
        bank_groups: dict[str, list[PayrollEntry]] = {}
        for entry in entries:
            acct = entry.bank_account.strip().lower()
            if acct:
                bank_groups.setdefault(acct, []).append(entry)

        for acct, group in bank_groups.items():
            # Get unique employee names for this account
            emp_names = set()
            for e in group:
                name = e.employee_name.strip().lower()
                if name:
                    emp_names.add(name)

            if len(emp_names) > 1:
                for entry in group:
                    if entry._row_index not in flagged_rows:
                        flagged_rows.add(entry._row_index)
                        flagged.append(
                            FlaggedEmployee(
                                entry=entry,
                                test_name="Duplicate Bank Accounts / Addresses",
                                test_key="PR-T10",
                                test_tier=TestTier.ADVANCED.value,
                                severity=Severity.HIGH.value,
                                issue=f"Bank account shared by {len(emp_names)} employees",
                                confidence=0.90,
                                details={
                                    "match_type": "bank_account",
                                    "shared_employees": sorted(emp_names),
                                    "account_masked": "****" + (acct[-4:] if len(acct) > 4 else ""),
                                },
                            )
                        )

    # Part B: Duplicate addresses (fuzzy match)
    if detection.has_addresses:
        # Get unique employee-address pairs
        emp_addresses: dict[str, str] = {}
        emp_entries: dict[str, list[PayrollEntry]] = {}
        for entry in entries:
            name = entry.employee_name.strip().lower()
            addr = entry.address.strip().lower()
            if name and addr and len(addr) > 5:
                # Use first occurrence
                if name not in emp_addresses:
                    emp_addresses[name] = addr
                emp_entries.setdefault(name, []).append(entry)

        unique_emps = sorted(emp_addresses.keys())
        for i in range(len(unique_emps)):
            for j in range(i + 1, len(unique_emps)):
                name_a = unique_emps[i]
                name_b = unique_emps[j]
                addr_a = emp_addresses[name_a]
                addr_b = emp_addresses[name_b]

                ratio = similarity_at_least(addr_a, addr_b, config.address_similarity_threshold)
                if ratio is not None:
                    for entry in emp_entries[name_a] + emp_entries[name_b]:
                        if entry._row_index not in flagged_rows:
                            flagged_rows.add(entry._row_index)
                            flagged.append(
                                FlaggedEmployee(
                                    entry=entry,
                                    test_name="Duplicate Bank Accounts / Addresses",
                                    test_key="PR-T10",
                                    test_tier=TestTier.ADVANCED.value,
                                    severity=Severity.MEDIUM.value,
                                    issue=f"Address similarity {ratio:.0%} between '{name_a}' and '{name_b}'",
                                    confidence=round(ratio, 2),
                                    details={
                                        "match_type": "address",
                                        "name_a": name_a,
                                        "name_b": name_b,
                                        "similarity": round(ratio, 2),
                                    },
                                )
                            )

    total = len(entries)
    return PayrollTestResult(
        test_name="Duplicate Bank Accounts / Addresses",
        test_key="PR-T10",
        test_tier=TestTier.ADVANCED.value,
        entries_flagged=len(flagged),
        total_entries=total,
        flag_rate=len(flagged) / total if total > 0 else 0.0,
        severity=Severity.HIGH.value,
        description="Flag employees sharing bank accounts or addresses",
        flagged_entries=flagged,
    )
