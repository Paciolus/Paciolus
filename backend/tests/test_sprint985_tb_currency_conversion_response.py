"""Sprint 985: the TB response carries the currency conversion the page summarises.

Sprint 884 listed "currency conversion never reaches the user" (the response model dropped
``currency_conversion``). Sprint 890 declared the field; these tests pin what the Sprint 985
summary reads from it, through the real ``/audit/trial-balance`` route:

- when a conversion runs: the typed field is present, with the engine's converted/unconverted
  counts matching the rows;
- when no conversion runs (no rate table, or a rate table but no currency column): the field
  is null, so the page shows no section.

Dates are relative to today (fixture dates are never hardcoded).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

TB_WITH_CURRENCY = (
    "Account Name,Debit,Credit,Currency\n"
    "Cash - Euro Account,1000.00,0,EUR\n"
    "Accounts Payable - UK,0,500.00,GBP\n"
    "Retained Earnings,0,500.00,USD\n"
).encode()

TB_WITHOUT_CURRENCY = b"Account Name,Debit,Credit\nCash,1000.00,0\nRetained Earnings,0,1000.00\n"


def _store_eur_only_table(db_session, user_id: int) -> date:
    from currency_engine import CurrencyRateTable, ExchangeRate
    from shared.currency_rate_store import set_user_rate_table

    rate_date = date.today() - timedelta(days=10)
    set_user_rate_table(
        db_session,
        user_id,
        CurrencyRateTable(
            rates=[
                ExchangeRate(effective_date=rate_date, from_currency="EUR", to_currency="USD", rate=Decimal("1.10"))
            ],
            uploaded_at=datetime.now(UTC) - timedelta(days=1),
            presentation_currency="USD",
        ),
    )
    db_session.flush()
    return rate_date


async def _analyse(csv: bytes) -> dict:
    from main import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post(
            "/audit/trial-balance", files={"file": ("tb.csv", csv, "text/csv")}, data={"force_resubmit": "true"}
        )
    assert r.status_code == 200, r.text[:600]
    return r.json()


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_response_carries_the_conversion_with_counts_that_match_the_rows(override_auth_verified, db_session):
    rate_date = _store_eur_only_table(db_session, override_auth_verified.id)
    conv = (await _analyse(TB_WITH_CURRENCY))["currency_conversion"]

    assert conv is not None
    assert conv["presentation_currency"] == "USD"
    rows = {r["account"]: r for r in conv["rows"]}
    assert set(rows) == {"Cash - Euro Account", "Accounts Payable - UK", "Retained Earnings"}
    # EUR at the table's rate; USD is the presentation currency (rate 1); GBP has no rate.
    assert rows["Cash - Euro Account"]["rate"] == "1.10"
    assert rows["Cash - Euro Account"]["rate_date"] == rate_date.isoformat()
    assert rows["Cash - Euro Account"]["converted_amount"] == 1100.0
    assert rows["Retained Earnings"]["rate_source"] == "Same currency"
    assert rows["Accounts Payable - UK"]["issue"] == "missing_rate"
    assert (conv["converted_count"], conv["unconverted_count"]) == (2, 1)
    assert conv["converted_count"] == sum(1 for r in conv["rows"] if r["converted_amount"] is not None)


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_no_currency_column_means_no_conversion_even_with_a_rate_table(override_auth_verified, db_session):
    _store_eur_only_table(db_session, override_auth_verified.id)
    body = await _analyse(TB_WITHOUT_CURRENCY)
    assert body.get("currency_conversion") is None


@pytest.mark.asyncio
@pytest.mark.usefixtures("bypass_csrf")
async def test_no_rate_table_means_no_conversion_even_with_a_currency_column(override_auth_verified):
    body = await _analyse(TB_WITH_CURRENCY)
    assert body.get("currency_conversion") is None


def test_response_model_declares_the_field_typed():
    """Not swallowed by ``extra="ignore"``: the field is declared, with the engine's shape."""
    from shared.diagnostic_response_schemas import TBCurrencyConversionResponse, TrialBalanceResponse

    field = TrialBalanceResponse.model_fields["currency_conversion"]
    assert TBCurrencyConversionResponse in getattr(field.annotation, "__args__", (field.annotation,))
    assert set(TBCurrencyConversionResponse.model_fields) == {
        "method",
        "label",
        "presentation_currency",
        "converted_count",
        "unconverted_count",
        "rows",
    }
