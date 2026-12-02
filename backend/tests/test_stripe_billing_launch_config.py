"""Sprint 903 (A5) — the live Stripe cutover must not be able to exit at boot.

Launch sells Solo only, yet production `validate_billing_config()` used to
require price IDs for all three paid tiers and `sys.exit(1)` without them; on a
failed boot Render keeps serving the old (test-key) image, so the cutover would
have failed silently. These tests pin:

- production with only Solo prices + webhook secret validates clean (no exit)
- a missing Solo price still exits in production
- Professional/Enterprise prices become required when team tiers go self-serve
- the key-mode check: live key + test price → unhealthy, matching modes → healthy,
  missing price → unhealthy, transient error → not cached
- `/health/ready` reports a `billing` dependency and degrades (200) on a mismatch
"""

from __future__ import annotations

import sys
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import pytest

sys.path.insert(0, "..")

import config
from billing import price_config

SOLO_PRICES = {"solo": {"monthly": "price_solo_m", "annual": "price_solo_a"}}


class _Prices:
    """Stand-in for the env-backed price loader (secrets_manager caches env reads)."""

    def __init__(self, monkeypatch):
        self.ids: dict[str, dict[str, str]] = {}
        monkeypatch.setattr(price_config, "_load_stripe_price_ids", lambda: self.ids)

    def set(self, ids):
        self.ids.clear()
        self.ids.update({k: dict(v) for k, v in ids.items()})


@pytest.fixture
def clean_price_env(monkeypatch):
    monkeypatch.prices = _Prices(monkeypatch)
    monkeypatch.setattr(config, "ENV_MODE", "production")
    monkeypatch.setattr(config, "STRIPE_WEBHOOK_SECRET", "whsec_live_like")
    price_config.reset_billing_mode_cache()
    yield monkeypatch
    price_config.reset_billing_mode_cache()


class TestValidateBillingConfigSoloOnly:
    def test_production_with_only_solo_prices_does_not_exit(self, clean_price_env):
        clean_price_env.prices.set(SOLO_PRICES)
        assert price_config.validate_billing_config() == []

    def test_production_missing_solo_price_still_exits(self, clean_price_env):
        clean_price_env.prices.set({"solo": {"monthly": "price_solo_m"}})
        with pytest.raises(SystemExit):
            price_config.validate_billing_config()

    def test_required_tiers_are_solo_while_team_tiers_are_sales_only(self, clean_price_env):
        assert price_config.required_price_tiers() == ("solo",)

    def test_team_prices_required_once_team_tiers_go_self_serve(self, clean_price_env):
        clean_price_env.setattr(price_config, "SELF_SERVE_TEAM_TIERS_ENABLED", True)
        clean_price_env.prices.set(SOLO_PRICES)
        assert price_config.required_price_tiers() == ("solo", "professional", "enterprise")
        with pytest.raises(SystemExit):
            price_config.validate_billing_config()


def _fake_stripe(price=None, exc=None):
    def retrieve(_price_id):
        if exc is not None:
            raise exc
        return price

    return SimpleNamespace(Price=SimpleNamespace(retrieve=retrieve))


class _StripeError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class TestCheckBillingMode:
    def _run(self, env, key, stripe):
        env.prices.set(SOLO_PRICES)
        env.setattr(config, "STRIPE_SECRET_KEY", key)
        with patch("billing.stripe_client.get_stripe", return_value=stripe):
            return price_config.check_billing_mode()

    def test_live_key_with_test_price_is_unhealthy(self, clean_price_env):
        result = self._run(clean_price_env, "sk_live_x", _fake_stripe({"livemode": False}))
        assert result["ok"] is False
        assert result["key_mode"] == "live" and result["price_mode"] == "test"

    def test_live_key_with_live_price_is_healthy(self, clean_price_env):
        assert self._run(clean_price_env, "sk_live_x", _fake_stripe({"livemode": True}))["ok"] is True

    def test_test_key_with_test_price_is_healthy(self, clean_price_env):
        assert self._run(clean_price_env, "sk_test_x", _fake_stripe({"livemode": False}))["ok"] is True

    def test_price_missing_in_key_mode_is_unhealthy_and_cached(self, clean_price_env):
        result = self._run(clean_price_env, "sk_live_x", _fake_stripe(exc=_StripeError("resource_missing")))
        assert result["ok"] is False and "not found" in result["reason"]
        assert price_config._billing_mode_cache == result

    def test_transient_error_is_not_cached(self, clean_price_env):
        result = self._run(clean_price_env, "sk_live_x", _fake_stripe(exc=TimeoutError()))
        assert result["ok"] is False
        assert price_config._billing_mode_cache is None

    def test_unset_solo_price_is_unhealthy(self, clean_price_env):
        clean_price_env.setattr(config, "STRIPE_SECRET_KEY", "sk_live_x")
        assert price_config.check_billing_mode()["ok"] is False


class TestReadinessBillingDependency:
    @pytest.mark.asyncio
    async def test_no_billing_dependency_when_stripe_disabled(self, monkeypatch):
        from main import app

        monkeypatch.setattr(config, "STRIPE_ENABLED", False)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health/ready")
        assert response.status_code == 200
        assert "billing" not in response.json()["dependencies"]

    @pytest.mark.asyncio
    async def test_mode_mismatch_degrades_but_returns_200(self, monkeypatch):
        from main import app

        monkeypatch.setattr(config, "STRIPE_ENABLED", True)
        mismatch = {"ok": False, "reason": "key mode and Solo price mode differ", "key_mode": "live"}
        with patch("billing.price_config.check_billing_mode", return_value=mismatch):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
        assert response.status_code == 200
        body = response.json()
        assert body["dependencies"]["billing"]["status"] == "unhealthy"
        assert body["status"] == "degraded"

    @pytest.mark.asyncio
    async def test_mode_match_keeps_healthy(self, monkeypatch):
        from main import app

        monkeypatch.setattr(config, "STRIPE_ENABLED", True)
        ok = {"ok": True, "reason": "same mode", "key_mode": "live", "price_mode": "live"}
        with patch("billing.price_config.check_billing_mode", return_value=ok):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                response = await client.get("/health/ready")
        assert response.json()["dependencies"]["billing"]["status"] == "healthy"


class TestBillingModeProbeIsBounded:
    """PR #365 review: a slow Stripe must not hold /health/ready open."""

    def test_slow_stripe_returns_still_running_quickly(self, clean_price_env):
        import threading
        import time

        release = threading.Event()

        def slow_retrieve(_price_id):
            release.wait(5)
            return {"livemode": False}

        clean_price_env.prices.set(SOLO_PRICES)
        clean_price_env.setattr(config, "STRIPE_SECRET_KEY", "sk_test_x")
        stripe = SimpleNamespace(Price=SimpleNamespace(retrieve=slow_retrieve))
        with patch("billing.stripe_client.get_stripe", return_value=stripe):
            started = time.perf_counter()
            result = price_config.check_billing_mode(timeout=0.05)
            elapsed = time.perf_counter() - started
            release.set()
            # The background lookup finishes and its definite answer is cached.
            final = price_config._billing_mode_future.result(timeout=5)
        assert result == {"ok": False, "reason": "Stripe check still running"}
        assert elapsed < 1.0
        assert final["ok"] is True
        assert price_config._billing_mode_cache == final
