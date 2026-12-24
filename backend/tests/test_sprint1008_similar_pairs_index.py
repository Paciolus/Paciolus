"""Sprint 1008 (pre-launch order 15, item 15D): AP vendor-name variations
(AP-T11) and payroll address matching (PR-T10 part B) find their similar pairs
through ``shared.fuzzy_match.pairs_that_flag`` and flag exactly what the
all-pairs walk flagged.

``tests/reference_impls/fuzzy_pairs_before_order15.py`` holds both old
functions verbatim. Each test requires the serialized results to be
identical: every flagged row, its issue text, severity, confidence, details,
and the order of the flags.

Sprint 1037 (order 35B): PR-T10 lists each shared bank account once
(``shared_account_groups``) instead of putting ``shared_employees`` on every flag,
while the reference still writes the old format. The payroll comparisons rebuild
the old per-flag lists from the groups (``to_old_format``, which also checks the
groups) and compare the whole serialization as before.

``pairs_that_flag`` is also checked against a direct reading of its contract:
the all-pairs walk's hits, keeping each hit with a member not in an earlier
hit.
"""

from __future__ import annotations

import json
import random
from decimal import Decimal

import pytest

from services.audit.ap_testing.analysis import APPayment, APTestingConfig
from services.audit.ap_testing.analysis import test_vendor_name_variations as run_vendor_variations
from services.audit.payroll_testing.analysis import (
    PayrollColumnDetectionResult,
    PayrollEntry,
    PayrollTestingConfig,
    _test_duplicate_bank_accounts,
)
from shared.fuzzy_match import pairs_that_flag, similarity_at_least
from tests.reference_impls.fuzzy_pairs_before_order15 import (
    duplicate_bank_accounts_reference,
    vendor_name_variations_reference,
)
from tests.test_sprint1037_payroll_shared_account_groups import to_old_format

BASE_NAMES = [
    "Acme Supply Co",
    "Acme Suply Co",
    "Supply Co Acme",
    "ACME SUPPLY CO",
    "Global Parts Inc",
    "Global Part Inc",
    "Globel Parts Inc",
    "Northwind Traders",
    "Northwind Trader",
    "Contoso Ltd",
    "Contoso Limited",
    "Fabrikam",
    "Fabrikan",
    "Ünïcode GmbH",
    "Unicode GmbH",
]
BASE_ADDRESSES = [
    "100 Main St, Springfield IL 62701",
    "100 Main Street, Springfield IL 62701",
    "100 Main St Springfield IL 62701",
    "101 Main St, Springfield IL 62701",
    "22 Oak Ave, Portland OR 97201",
    "22 Oak Avenue, Portland OR 97201",
    "Oak Ave 22, Portland OR 97201",
    "9 Elm Rd, Austin TX 73301",
    "PO Box 7",
    "12345",
    "",
]


def _variant(rng: random.Random, text: str) -> str:
    roll = rng.random()
    if roll < 0.2 and text:
        i = rng.randrange(len(text))
        return text[:i] + rng.choice("aeiou xz") + text[i + 1 :]
    if roll < 0.3:
        words = text.split()
        rng.shuffle(words)
        return " ".join(words)
    if roll < 0.4:
        return f"  {text.upper()} "
    return text


def random_payments(rng: random.Random, n: int) -> list[APPayment]:
    return [
        APPayment(
            vendor_name=_variant(rng, rng.choice(BASE_NAMES + ["", "   "])),
            amount=Decimal(rng.randint(-100000, 9000000)) / 100,
            # Mostly unique row numbers, sometimes a repeat (flags are keyed by row number).
            row_number=rng.randint(2, k + 2) if rng.random() < 0.05 else k + 2,
        )
        for k in range(n)
    ]


def random_entries(rng: random.Random, n: int) -> list[PayrollEntry]:
    names = [
        f"{rng.choice(['Ann', 'Bob', 'Cy', 'Di'])} {rng.choice(['Lee', 'Kim', 'Diaz'])} {k}" for k in range(n // 2 + 1)
    ]
    return [
        PayrollEntry(
            employee_name=rng.choice([name, name.upper(), f" {name} ", ""]),
            address=_variant(rng, rng.choice(BASE_ADDRESSES)),
            bank_account=rng.choice(["", "11112222", "33334444", f"{rng.randint(10**7, 10**8)}"]),
            gross_pay=Decimal("1000"),
            _row_index=rng.randint(2, k + 2) if rng.random() < 0.05 else k + 2,
        )
        for k, name in enumerate(rng.choice(names) for _ in range(n))
    ]


def serialized(result) -> str:
    return json.dumps(result.to_dict(), default=str)


def serialized_pr_t10(result) -> str:
    """PR-T10 in the reference's (pre-Sprint 1037) format, rebuilt from the groups."""
    return json.dumps(to_old_format(json.loads(json.dumps(result.to_dict(), default=str))), default=str)


@pytest.mark.parametrize("seed", range(120))
def test_ap_vendor_variations_match_reference(seed: int) -> None:
    rng = random.Random(seed)
    payments = random_payments(rng, rng.randint(0, 80))
    config = APTestingConfig(vendor_variation_threshold=rng.choice([0.0, 0.5, 0.7, 0.85, 0.9, 0.95, 1.0, 1.01]))
    expected = vendor_name_variations_reference(payments, config)
    assert serialized(run_vendor_variations(payments, config)) == serialized(expected)


@pytest.mark.parametrize("seed", range(120))
def test_payroll_address_matching_matches_reference(seed: int) -> None:
    rng = random.Random(seed)
    entries = random_entries(rng, rng.randint(0, 80))
    config = PayrollTestingConfig(address_similarity_threshold=rng.choice([0.0, 0.5, 0.75, 0.9, 0.95, 1.0, 1.01]))
    detection = PayrollColumnDetectionResult(
        employee_name_column="name",
        gross_pay_column="pay",
        address_column="addr",
        has_addresses=True,
        has_bank_accounts=rng.random() < 0.5,
    )
    expected = duplicate_bank_accounts_reference(entries, config, detection)
    assert serialized_pr_t10(_test_duplicate_bank_accounts(entries, config, detection)) == serialized(expected)


def test_larger_populations_match_reference() -> None:
    rng = random.Random(77)
    payments = random_payments(rng, 600)
    for p in payments[::3]:
        p.vendor_name = f"{p.vendor_name} {rng.randint(1, 200)}"
    config = APTestingConfig()
    assert serialized(run_vendor_variations(payments, config)) == serialized(
        vendor_name_variations_reference(payments, config)
    )
    entries = random_entries(rng, 600)
    detection = PayrollColumnDetectionResult(
        employee_name_column="name", gross_pay_column="pay", address_column="addr", has_addresses=True
    )
    pconfig = PayrollTestingConfig()
    assert serialized_pr_t10(_test_duplicate_bank_accounts(entries, pconfig, detection)) == serialized(
        duplicate_bank_accounts_reference(entries, pconfig, detection)
    )


def test_many_employees_at_one_address_match_reference() -> None:
    """Exact duplicates: every pair at one address is a hit; the first pair of each employee flags it."""
    entries = [
        PayrollEntry(employee_name=f"Employee {k:04d}", address="100 Main St, Springfield IL", _row_index=k + 2)
        for k in range(400)
    ]
    detection = PayrollColumnDetectionResult(
        employee_name_column="name", gross_pay_column="pay", address_column="addr", has_addresses=True
    )
    config = PayrollTestingConfig()
    actual = _test_duplicate_bank_accounts(entries, config, detection)
    assert serialized_pr_t10(actual) == serialized(duplicate_bank_accounts_reference(entries, config, detection))
    assert actual.entries_flagged == 400


# ---------------------------------------------------------------------------
# pairs_that_flag against its contract
# ---------------------------------------------------------------------------


def _contract(values: list[str], threshold: float) -> list[tuple[int, int, float]]:
    seen: set[int] = set()
    out = []
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            r = similarity_at_least(values[i], values[j], threshold)
            if r is None:
                continue
            if i not in seen or j not in seen:
                out.append((i, j, r))
            seen.update((i, j))
    return out


@pytest.mark.parametrize("seed", range(150))
def test_pairs_that_flag_follows_its_contract(seed: int) -> None:
    rng = random.Random(seed)
    alphabet = rng.choice(["ab", "abc ", "abcdefgh", "acme supply co"])
    pool = ["".join(rng.choice(alphabet) for _ in range(rng.randint(0, 12))) for _ in range(rng.randint(1, 12))]
    values = [rng.choice(pool) for _ in range(rng.randint(0, 40))]  # repeats: equal values grouped
    threshold = rng.choice([0.0, 0.4, 0.6, 0.75, 0.85, 1.0, 1.1])
    assert list(pairs_that_flag(values, threshold)) == _contract(values, threshold)
