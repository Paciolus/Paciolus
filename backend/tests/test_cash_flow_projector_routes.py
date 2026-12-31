"""
Cash Flow Projector route tier-gate tests.
"""

import sys

import httpx
import pytest

sys.path.insert(0, "..")

from auth import require_current_user, require_verified_user
from database import get_db
from main import app
from models import User, UserTier


def _valid_payload() -> dict:
    return {
        "opening_balance": "100000.00",
        "start_date": "2026-05-01",
        "ar_aging": {
            "current": "50000",
            "days_1_30": "25000",
            "days_31_60": "10000",
            "days_61_90": "0",
            "days_over_90": "0",
        },
        "ap_aging": {
            "current": "20000",
            "days_1_30": "10000",
            "days_31_60": "0",
            "days_61_90": "0",
            "days_over_90": "0",
        },
        "recurring_flows": [
            {"label": "Payroll", "amount": "-30000", "frequency": "biweekly", "first_date": "2026-05-01"}
        ],
        "min_safe_cash": "10000",
    }


@pytest.fixture
def free_user(db_session):
    user = User(
        email="free_cfp@example.com",
        name="Free",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.FREE,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def professional_user(db_session):
    user = User(
        email="pro_cfp@example.com",
        name="Pro",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.PROFESSIONAL,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def _override(user, db_session):
    app.dependency_overrides[require_current_user] = lambda: user
    app.dependency_overrides[require_verified_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session


@pytest.mark.usefixtures("bypass_csrf")
class TestCashFlowProjectorTierGate:
    @pytest.mark.asyncio
    async def test_free_tier_blocked_on_analyze(self, free_user, db_session):
        _override(free_user, db_session)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/cash-flow-projector", json=_valid_payload())
            assert response.status_code == 403
            assert response.json()["detail"]["code"] == "TIER_LIMIT_EXCEEDED"
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_free_tier_blocked_on_csv_export(self, free_user, db_session):
        _override(free_user, db_session)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/cash-flow-projector/export.csv", json=_valid_payload())
            assert response.status_code == 403
            assert response.json()["detail"]["code"] == "TIER_LIMIT_EXCEEDED"
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_professional_tier_passes_analyze(self, professional_user, db_session):
        _override(professional_user, db_session)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/cash-flow-projector", json=_valid_payload())
            assert response.status_code == 200
            body = response.json()
            assert "scenarios" in body
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_professional_tier_passes_csv_export(self, professional_user, db_session):
        _override(professional_user, db_session)
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/cash-flow-projector/export.csv", json=_valid_payload())
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/csv")
        finally:
            app.dependency_overrides.clear()


@pytest.mark.usefixtures("bypass_csrf")
class TestCashFlowProjectorSprint846Inputs:
    @pytest.mark.asyncio
    async def test_overdrawn_opening_balance_is_projected(self, professional_user, db_session):
        """An overdrawn opening balance is projected, not refused with a 400."""
        _override(professional_user, db_session)
        payload = {**_valid_payload(), "opening_balance": "-2500.00"}
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.post("/audit/cash-flow-projector", json=payload)
            assert response.status_code == 200
            body = response.json()
            assert body["inputs"]["opening_balance"] == "-2500.00"
            assert "ap_deferral_rule" in body["scenarios"]["base"]
        finally:
            app.dependency_overrides.clear()

    @pytest.mark.asyncio
    async def test_negative_aging_bucket_is_a_400_on_both_routes(self, professional_user, db_session):
        """A negative bucket would be netted into ar_total but ignored by the projection."""
        _override(professional_user, db_session)
        payload = _valid_payload()
        payload["ar_aging"]["days_31_60"] = "-500"
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                for path in ("/audit/cash-flow-projector", "/audit/cash-flow-projector/export.csv"):
                    response = await client.post(path, json=payload)
                    assert response.status_code == 400, path
                    assert "cannot be negative" in response.json()["detail"]
        finally:
            app.dependency_overrides.clear()
