"""The composite score of the analytical procedures memo (Sprint 640, 917; moved here in Sprint 1099).

Every number below is a Paciolus convention. The methodology record lists them; changing one
changes the methodology version.
"""

from __future__ import annotations

from typing import Any, Optional

from classification_rules import AccountCategory, is_contra_account

POINTS_MATERIAL_MOVEMENT = 3
MAX_MATERIAL_MOVEMENT = 20
POINTS_SIGN_CHANGE = 8
CASH_INCREASE_SHARE = 0.50  # of the prior balance
POINTS_CASH_INCREASE = 6
POINTS_COST_GROWTH = 5
REVENUE_CONCENTRATION_SHARE = 0.50  # one account's share of net sales
POINTS_REVENUE_CONCENTRATION = 8
HIGH_GROWTH_PERCENT = 25
POINTS_HIGH_GROWTH = 2
MAX_HIGH_GROWTH = 10
POINTS_DORMANT = 3
POINTS_NEW_CLOSED = 2
MAX_NEW_CLOSED = 8
SCORE_MAX = 100


def compute_apc_diagnostic_score(
    material_movement_count: int,
    sign_change_count: int,
    cash_increase_pct: float,
    cogs_growth_vs_revenue: bool,
    single_account_revenue_pct: float,
    high_growth_accounts: int,
    dormant_count: int,
    new_closed_count: int,
) -> float:
    """Compute a composite diagnostic score (0-100) for analytical procedures.

    Args:
        material_movement_count: Number of material-tier movements.
        sign_change_count: Number of accounts that changed sign.
        cash_increase_pct: Cash increase as decimal (e.g., 0.603 for 60.3%).
        cogs_growth_vs_revenue: True if COGS grew faster than revenue.
        single_account_revenue_pct: Highest single account as % of total revenue (decimal).
        high_growth_accounts: Accounts with >25% YOY change.
        dormant_count: Number of dormant accounts.
        new_closed_count: Number of new + closed accounts.

    Returns:
        Score from 0 to 100.
    """
    score = 0.0
    score += min(material_movement_count * POINTS_MATERIAL_MOVEMENT, MAX_MATERIAL_MOVEMENT)
    score += sign_change_count * POINTS_SIGN_CHANGE
    if cash_increase_pct > CASH_INCREASE_SHARE:
        score += POINTS_CASH_INCREASE
    if cogs_growth_vs_revenue:
        score += POINTS_COST_GROWTH
    if single_account_revenue_pct > REVENUE_CONCENTRATION_SHARE:
        score += POINTS_REVENUE_CONCENTRATION
    score += min(high_growth_accounts * POINTS_HIGH_GROWTH, MAX_HIGH_GROWTH)
    score += dormant_count * POINTS_DORMANT
    score += min(new_closed_count * POINTS_NEW_CLOSED, MAX_NEW_CLOSED)
    return min(score, SCORE_MAX)


def _is_variance_or_contra(movement: dict[str, Any]) -> bool:
    """A cost-variance account, or a contra account — a sign change is normal for either."""
    name = str(movement.get("account_name", ""))
    if "variance" in name.lower():
        return True
    try:
        category = AccountCategory(str(movement.get("account_type", "unknown")).lower())
    except ValueError:
        category = AccountCategory.UNKNOWN
    return is_contra_account(name, category)


def derive_score_inputs(
    significant_movements: list[dict[str, Any]],
    lead_sheet_summaries: list[dict[str, Any]],
    ratio_trends: Optional[dict[str, Any]],
    active_thresholds: Optional[dict[str, Any]],
    *,
    material_count: int,
    dormant_count: int,
) -> dict[str, Any]:
    """The composite score's inputs (Sprint 917, MP-13 — CEO 2026-12-05).

    * A movement whose absolute change is under the de minimis floor (the
      clearly-trivial amount the comparison applied, ``active_thresholds``)
      contributes no points. Dormant accounts are zero in both periods, so with a
      floor they contribute none either.
    * The cash signal is the change in lead sheet A (cash and cash equivalents) as
      a whole — not the largest % on any account whose name contains "cash".
    * Cost-variance and contra accounts changing sign is normal; no points.
    * COGS-vs-revenue growth and revenue concentration come from the engine's
      ``ratio_trends`` (every account, by type), not from name keywords.
    """
    floor = float((active_thresholds or {}).get("de_minimis_amount") or 0.0)

    def above_floor(amount: float) -> bool:
        return abs(amount) >= floor

    movements = [m for m in significant_movements if above_floor(float(m.get("change_amount") or 0.0))]
    sign_change_count = sum(
        1 for m in movements if m.get("movement_type") == "sign_change" and not _is_variance_or_contra(m)
    )
    high_growth_count = sum(
        1
        for m in movements
        if m.get("change_percent") is not None and abs(float(m["change_percent"])) > HIGH_GROWTH_PERCENT
    )
    new_closed_count = sum(1 for m in movements if m.get("movement_type") in ("new_account", "closed_account"))

    cash_increase_pct = 0.0
    for ls in lead_sheet_summaries:
        if ls.get("lead_sheet") != "A":
            continue
        prior = float(ls.get("prior_total") or 0.0)
        current = float(ls.get("current_total") or 0.0)
        if prior > 0 and above_floor(current - prior):
            cash_increase_pct = (current - prior) / prior

    cogs_growth_vs_revenue = False
    single_account_revenue_pct = 0.0
    if ratio_trends:
        prior_p = ratio_trends.get("prior") or {}
        current_p = ratio_trends.get("current") or {}
        prior_sales = float(prior_p.get("net_sales") or 0.0)
        current_sales = float(current_p.get("net_sales") or 0.0)
        prior_cogs = float(prior_p.get("cost_of_goods_sold") or 0.0)
        current_cogs = float(current_p.get("cost_of_goods_sold") or 0.0)
        if prior_sales > 0 and prior_cogs > 0:
            cogs_growth_vs_revenue = (current_cogs - prior_cogs) / prior_cogs > (
                current_sales - prior_sales
            ) / prior_sales
        single_account_revenue_pct = float(current_p.get("largest_sales_account_share") or 0.0)

    return {
        "material_movement_count": material_count,
        "sign_change_count": sign_change_count,
        "cash_increase_pct": cash_increase_pct,
        "cogs_growth_vs_revenue": cogs_growth_vs_revenue,
        "single_account_revenue_pct": single_account_revenue_pct,
        "high_growth_accounts": high_growth_count,
        "dormant_count": 0 if floor > 0 else dormant_count,
        "new_closed_count": new_closed_count,
    }
