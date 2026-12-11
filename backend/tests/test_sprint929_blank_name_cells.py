"""Sprint 929: a blank Account Name (or Type / Currency / Subtype) cell no longer crashes the TB analysis.

Found 2026-12-11 by the overnight product evaluation: with an Account Number + Account Name file, a row whose name
cell is empty — or a trailing empty row, which Excel exports often carry — raised AttributeError ('float' object has
no attribute 'lower'). Under pandas 3 ``astype(str)`` keeps a missing cell as NaN, and the route only catches
ValueError / KeyError / TypeError, so the user got a 500.
"""

from __future__ import annotations

import logging

import pytest

from audit.pipeline import audit_trial_balance_streaming

HEADER = b"Account Number,Account Name,Debit,Credit\n"


def _run(data: bytes) -> dict:
    logging.disable(logging.CRITICAL)
    try:
        return audit_trial_balance_streaming(data, "blank.csv", materiality_threshold=0.0)
    finally:
        logging.disable(logging.NOTSET)


@pytest.mark.parametrize(
    "body",
    [
        b"1000,Cash,10000,\n4000,Revenue,,19000\n6400,,9000,\n",  # a numbered account with no name
        b"1000,Cash,10000,\n4000,Revenue,,10000\n,,,\n",  # a trailing empty row
    ],
)
def test_blank_name_cells_do_not_crash(body):
    result = _run(HEADER + body)
    assert result["balanced"] is True


def test_the_unnamed_account_is_kept_under_its_number():
    result = _run(HEADER + b"1000,Cash,10000,\n4000,Revenue,,19000\n6400,,9000,\n")
    accounts = [a["account"] for a in result["all_accounts"]]
    assert "6400" in accounts
    assert float(result["total_debits"]) == 19000.0


def test_blank_type_and_currency_cells_do_not_crash():
    data = (
        b"Account Number,Account Name,Account Type,Currency,Debit,Credit\n"
        b"1000,Cash,,USD,10000,\n4000,Revenue,Revenue,,,10000\n"
    )
    assert _run(data)["balanced"] is True
