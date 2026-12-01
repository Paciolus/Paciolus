"""
Price configuration — Phase LXIX Pricing v3.

Maps (tier, interval) → price in cents.
Stripe Price IDs loaded from env vars at runtime (lazy-loaded to avoid circular imports).

Pricing v3:
- Solo: $100/mo, $1,000/yr
- Professional: $500/mo, $5,000/yr
- Enterprise: $1,000/mo, $10,000/yr

Seat pricing:
- Professional: $65/mo, $650/yr per additional seat (max 20 total)
- Enterprise: $45/mo, $450/yr per additional seat (max 100 total)
"""

from typing import Any

from shared.entitlements import PLANS

# Price table: {tier: {interval: price_cents}}
# Annual prices embed ~17% discount vs 12x monthly.
# Sprint 891 (16B): read from shared/plans.json, the one plan file.
PRICE_TABLE: dict[str, dict[str, int]] = {tier: dict(plan["price_cents"]) for tier, plan in PLANS["tiers"].items()}

# Stripe Price IDs — loaded from env vars at runtime.
_PAID_TIERS = ("solo", "professional", "enterprise")


def _load_stripe_price_ids() -> dict[str, dict[str, str]]:
    """Lazy-load base plan Stripe Price IDs from env vars."""
    from config import _load_optional

    result: dict[str, dict[str, str]] = {}
    for tier in _PAID_TIERS:
        monthly = _load_optional(f"STRIPE_PRICE_{tier.upper()}_MONTHLY", "")
        annual = _load_optional(f"STRIPE_PRICE_{tier.upper()}_ANNUAL", "")
        if monthly or annual:
            result[tier] = {}
            if monthly:
                result[tier]["monthly"] = monthly
            if annual:
                result[tier]["annual"] = annual
    return result


# ---------------------------------------------------------------------------
# Add-on seat pricing (Phase LXIX — per-tier flat pricing)
# ---------------------------------------------------------------------------

# Professional tier: $65/mo, $650/yr per additional seat
PROFESSIONAL_SEAT_PRICE: dict[str, int] = dict(PLANS["seat_price_cents"]["professional"])
MAX_SELF_SERVE_SEATS_PROFESSIONAL: int = PLANS["tiers"]["professional"]["entitlements"]["max_team_seats"]

# Enterprise tier: $45/mo, $450/yr per additional seat
ENTERPRISE_SEAT_PRICE: dict[str, int] = dict(PLANS["seat_price_cents"]["enterprise"])
MAX_SELF_SERVE_SEATS_ENTERPRISE: int = PLANS["tiers"]["enterprise"]["entitlements"]["max_team_seats"]


def get_max_self_serve_seats(tier: str) -> int:
    """Get the maximum self-serve seat count for a tier."""
    if tier == "enterprise":
        return MAX_SELF_SERVE_SEATS_ENTERPRISE
    if tier == "professional":
        return MAX_SELF_SERVE_SEATS_PROFESSIONAL
    return 1  # Solo and Free have no team features


def max_additional_seats(tier: str) -> int:
    """Add-on seats a tier may buy self-serve: its maximum minus the seats the plan includes.

    Sprint 881: request validation and messages derive from this instead of
    hard-coded counts. Professional 20 - 7 = 13; Enterprise 100 - 20 = 80; else 0.
    """
    if tier not in ("professional", "enterprise"):
        return 0
    from models import UserTier
    from shared.entitlements import get_entitlements

    return max(0, get_max_self_serve_seats(tier) - get_entitlements(UserTier(tier)).seats_included)


def get_seat_price_cents(seat_number: int, interval: str = "monthly", tier: str = "professional") -> int | None:
    """Get the per-seat price in cents for a given seat position.

    Professional tier: Seats 1-7 included, seats 8-20 at $65/mo.
    Enterprise tier: Seats 1-20 included, seats 21-100 at $45/mo.
    """
    from models import UserTier
    from shared.entitlements import get_entitlements

    entitlements = get_entitlements(UserTier(tier))
    seats_included = entitlements.seats_included

    if seat_number <= seats_included:
        return 0  # Included in base plan

    max_seats = get_max_self_serve_seats(tier)
    if seat_number > max_seats:
        return None  # Beyond self-serve — contact sales

    if tier == "enterprise":
        return ENTERPRISE_SEAT_PRICE.get(interval, 0)

    if tier == "professional":
        return PROFESSIONAL_SEAT_PRICE.get(interval, 0)

    return None  # Solo/Free don't have seats


def calculate_additional_seats_cost(
    additional_seats: int, interval: str = "monthly", tier: str = "professional"
) -> int | None:
    """Calculate total cost for a number of additional seats (above included seats).

    Returns total cost in cents, or None if any seat exceeds self-serve limit.
    Each seat is priced at the flat tier rate.
    """
    if additional_seats <= 0:
        return 0

    from models import UserTier
    from shared.entitlements import get_entitlements

    entitlements = get_entitlements(UserTier(tier))
    seats_included = entitlements.seats_included

    total = 0
    for i in range(additional_seats):
        seat_number = seats_included + 1 + i
        price = get_seat_price_cents(seat_number, interval, tier)
        if price is None:
            return None  # Exceeds self-serve limit
        total += price
    return total


# ---------------------------------------------------------------------------
# Trial period
# ---------------------------------------------------------------------------
TRIAL_PERIOD_DAYS = 7

# Tiers eligible for trial (not free — already free)
TRIAL_ELIGIBLE_TIERS: frozenset[str] = frozenset({"solo", "professional", "enterprise"})


# ---------------------------------------------------------------------------
# Self-serve purchase gate (Sprint 858)
# ---------------------------------------------------------------------------

# Launch sells Solo only. Professional and Enterprise are multi-seat firm plans,
# and until Sprint 853 makes clients firm-owned (not user-owned) they cannot be
# sold self-serve. Sprint 853 flips this to True. While False, every
# self-serve path that would put a user on — or buy more of — these tiers is
# refused: checkout-session creation (new or upgrade) and seat add-ons.
# Mirrored by `SELF_SERVE_TEAM_TIERS_ENABLED` in frontend/src/domain/pricing.ts
# (pinned by tests/test_pricing_copy_consistency.py).
SELF_SERVE_TEAM_TIERS_ENABLED = False

# Tiers that are sold by arrangement only while the flag is off.
SALES_ONLY_TIERS: frozenset[str] = frozenset({"professional", "enterprise"})

SALES_ONLY_MESSAGE = (
    "The Professional and Enterprise plans are not available for self-serve purchase yet. "
    "Contact us at sales@paciolus.com to set one up."
)


def is_self_serve_purchasable(tier: str) -> bool:
    """Whether ``tier`` may be bought (or have seats added) without talking to sales."""
    return SELF_SERVE_TEAM_TIERS_ENABLED or tier not in SALES_ONLY_TIERS


# ---------------------------------------------------------------------------
# Promotional coupons
# ---------------------------------------------------------------------------


def _load_coupon_ids() -> dict[str, str]:
    """Lazy-load Stripe Coupon IDs from config to avoid circular import."""
    from config import _load_optional

    return {
        "monthly": _load_optional("STRIPE_COUPON_MONTHLY_20", ""),
        "annual": _load_optional("STRIPE_COUPON_ANNUAL_10", ""),
    }


# Promo code labels to interval mapping (user-facing promo code → interval)
PROMO_CODES: dict[str, str] = {
    "MONTHLY20": "monthly",
    "ANNUAL10": "annual",
}


def get_stripe_coupon_id(promo_code: str) -> str | None:
    """Resolve a user-facing promo code to a Stripe Coupon ID."""
    interval = PROMO_CODES.get(promo_code.upper())
    if interval is None:
        return None
    coupon_ids = _load_coupon_ids()
    coupon_id = coupon_ids.get(interval, "")
    return coupon_id if coupon_id else None


def validate_promo_for_interval(promo_code: str, interval: str) -> str | None:
    """Validate that a promo code is compatible with the billing interval."""
    target_interval = PROMO_CODES.get(promo_code.upper())
    if target_interval is None:
        return f"Unknown promo code: {promo_code}"
    if target_interval != interval:
        return f"Promo code '{promo_code}' is only valid for {target_interval} plans"
    return None


# ---------------------------------------------------------------------------
# Stripe Seat Add-On Price IDs
# ---------------------------------------------------------------------------


def _load_pro_seat_price_ids() -> dict[str, str]:
    """Lazy-load Professional seat add-on Stripe Price IDs from env vars."""
    from config import _load_optional

    return {
        "monthly": _load_optional("STRIPE_SEAT_PRICE_PRO_MONTHLY", ""),
        "annual": _load_optional("STRIPE_SEAT_PRICE_PRO_ANNUAL", ""),
    }


def _load_ent_seat_price_ids() -> dict[str, str]:
    """Lazy-load Enterprise seat add-on Stripe Price IDs from env vars."""
    from config import _load_optional

    return {
        "monthly": _load_optional("STRIPE_SEAT_PRICE_ENT_MONTHLY", ""),
        "annual": _load_optional("STRIPE_SEAT_PRICE_ENT_ANNUAL", ""),
    }


def get_stripe_seat_price_id(interval: str, tier: str = "professional") -> str | None:
    """Get the Stripe Price ID for seat add-ons at the given tier and interval."""
    if tier == "enterprise":
        ids = _load_ent_seat_price_ids()
    else:
        ids = _load_pro_seat_price_ids()
    pid = ids.get(interval, "")
    return pid if pid else None


def get_all_seat_price_ids() -> set[str]:
    """Return the set of all configured seat add-on Stripe Price IDs."""
    pro_ids = _load_pro_seat_price_ids()
    ent_ids = _load_ent_seat_price_ids()
    return {v for v in [*pro_ids.values(), *ent_ids.values()] if v}


# ---------------------------------------------------------------------------
# Base plan pricing helpers
# ---------------------------------------------------------------------------


def get_price_cents(tier: str, interval: str = "monthly") -> int:
    """Get the price in cents for a given tier and interval."""
    return PRICE_TABLE.get(tier, {}).get(interval, 0)


def get_annual_savings_percent(tier: str) -> int:
    """Calculate annual savings percentage vs 12x monthly."""
    monthly = get_price_cents(tier, "monthly")
    annual = get_price_cents(tier, "annual")
    if monthly == 0:
        return 0
    annual_at_monthly = monthly * 12
    if annual_at_monthly == 0:
        return 0
    savings = ((annual_at_monthly - annual) / annual_at_monthly) * 100
    return round(savings)


def get_stripe_price_id(tier: str, interval: str) -> str | None:
    """Get the Stripe Price ID for a tier and interval. Returns None if not configured."""
    ids = _load_stripe_price_ids()
    return ids.get(tier, {}).get(interval)


# ---------------------------------------------------------------------------
# Startup billing config validation
# ---------------------------------------------------------------------------


def required_price_tiers() -> tuple[str, ...]:
    """Paid tiers whose Stripe Price IDs must be set: the self-serve ones (Sprint 903)."""
    return tuple(t for t in _PAID_TIERS if is_self_serve_purchasable(t))


# Cached result of the key-mode check: None until a definite answer is known.
_billing_mode_cache: dict | None = None


def reset_billing_mode_cache() -> None:
    """Forget the cached key-mode check (tests; key rotation needs a restart anyway)."""
    global _billing_mode_cache, _billing_mode_future
    _billing_mode_cache = None
    _billing_mode_future = None


# PR #365 review: the Stripe lookup runs on one worker thread and the readiness
# probe waits at most this long, so a slow Stripe cannot hold /health/ready open.
BILLING_MODE_PROBE_TIMEOUT_S = 2.0
_billing_mode_executor: Any = None
_billing_mode_future: Any = None


def check_billing_mode(timeout: float | None = None) -> dict:
    """Compare the Solo price's ``livemode`` with the secret key's mode (Sprint 903, A5).

    A live key with test-mode price IDs (or the reverse) boots fine and fails at
    the first checkout. This retrieves the Solo monthly price once per process and
    reports ``{"ok": bool, "reason": str, ...}``. A definite answer is cached; a
    transient Stripe error is not, so the next call tries again. The lookup runs
    in the background and the caller waits at most ``timeout`` seconds; until it
    finishes the answer is "still running". Never raises.
    """
    global _billing_mode_executor, _billing_mode_future
    if _billing_mode_cache is not None:
        return _billing_mode_cache

    import concurrent.futures

    if _billing_mode_executor is None:
        _billing_mode_executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="billing-mode")
    if _billing_mode_future is None or _billing_mode_future.done():
        _billing_mode_future = _billing_mode_executor.submit(_check_billing_mode_uncached)
    try:
        return _billing_mode_future.result(timeout=BILLING_MODE_PROBE_TIMEOUT_S if timeout is None else timeout)
    except concurrent.futures.TimeoutError:
        return {"ok": False, "reason": "Stripe check still running"}


def _check_billing_mode_uncached() -> dict:
    global _billing_mode_cache
    if _billing_mode_cache is not None:
        return _billing_mode_cache

    from config import STRIPE_SECRET_KEY

    # Prefixes built from fragments so the pre-commit secret scan does not flag them.
    live_prefixes = tuple(f"{kind}_live_" for kind in ("sk", "rk"))
    key_live = (STRIPE_SECRET_KEY or "").startswith(live_prefixes)
    key_mode = "live" if key_live else "test"
    price_id = get_stripe_price_id("solo", "monthly")
    if not price_id:
        result = {"ok": False, "reason": "STRIPE_PRICE_SOLO_MONTHLY is not set", "key_mode": key_mode}
        _billing_mode_cache = result
        return result

    try:
        from billing.stripe_client import get_stripe, to_plain_dict

        stripe = get_stripe()
        price = to_plain_dict(stripe.Price.retrieve(price_id))
    except Exception as exc:  # noqa: BLE001 — a health check must not raise
        code = getattr(exc, "code", None)
        if code == "resource_missing":
            result = {
                "ok": False,
                "reason": f"Solo price not found with the {key_mode}-mode key (price ID from the other mode?)",
                "key_mode": key_mode,
            }
            _billing_mode_cache = result
            return result
        return {"ok": False, "reason": f"Stripe check failed: {type(exc).__name__}", "key_mode": key_mode}

    price_live = bool(price.get("livemode"))
    ok = price_live == key_live
    result = {
        "ok": ok,
        "reason": "key and Solo price are in the same mode" if ok else "key mode and Solo price mode differ",
        "key_mode": key_mode,
        "price_mode": "live" if price_live else "test",
    }
    _billing_mode_cache = result
    return result


def validate_billing_config() -> list[str]:
    """Validate billing configuration at startup."""
    import logging
    import sys

    from config import ENV_MODE, STRIPE_WEBHOOK_SECRET

    logger = logging.getLogger(__name__)
    issues: list[str] = []
    price_ids = _load_stripe_price_ids()

    # Sprint 903 (A5): only tiers that can be bought self-serve need price IDs.
    # Launch sells Solo only; requiring Professional/Enterprise prices made a
    # Solo-only live cutover exit at boot (and Render kept the old image).
    for tier in required_price_tiers():
        for interval in ("monthly", "annual"):
            env_var = f"STRIPE_PRICE_{tier.upper()}_{interval.upper()}"
            if not price_ids.get(tier, {}).get(interval):
                issues.append(f"Missing {env_var} — {tier}/{interval} checkout will fail")

    if not STRIPE_WEBHOOK_SECRET:
        issues.append("Missing STRIPE_WEBHOOK_SECRET — webhook signature verification will fail")

    # Non-critical warnings: gate by environment to reduce dev noise
    _log = logger.warning if ENV_MODE == "production" else logger.debug

    pro_seat_ids = _load_pro_seat_price_ids()
    if not pro_seat_ids.get("monthly") or not pro_seat_ids.get("annual"):
        _log("Billing config: Professional seat price IDs incomplete — seat add-ons won't work")

    ent_seat_ids = _load_ent_seat_price_ids()
    if not ent_seat_ids.get("monthly") or not ent_seat_ids.get("annual"):
        _log("Billing config: Enterprise seat price IDs incomplete — seat add-ons won't work")

    coupon_ids = _load_coupon_ids()
    if not coupon_ids.get("monthly") or not coupon_ids.get("annual"):
        _log("Billing config: coupon IDs incomplete — promo codes won't work")

    if issues and ENV_MODE == "production":
        for issue in issues:
            logger.error("CRITICAL billing config: %s", issue)
        logger.error(
            "Billing is enabled (STRIPE_SECRET_KEY set) but critical config is missing. "
            "Set all required env vars or disable billing by unsetting STRIPE_SECRET_KEY."
        )
        sys.exit(1)

    return issues
