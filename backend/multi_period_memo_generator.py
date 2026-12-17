"""
Multi-Period Comparison Memo PDF Generator (Sprint 128 / Sprint 505)

Auto-generated analytical procedures memo per ISA 520 (Analytical Procedures) /
PCAOB AS 2305 (Substantive Analytical Procedures).
Renaissance Ledger aesthetic consistent with existing PDF exports.

Sections:
1. Header (client, periods, preparer)
2. Scope (periods compared, total accounts, materiality, significance breakdown)
3. Movement Summary (counts by movement type)
4. Results Summary (composite diagnostic score, diagnostic tier, severity counts)
5. Significant Account Movements (material/significant items table, sign changes,
   dormant accounts, new/closed accounts, ratio trends, suggested procedures)
6. Lead Sheet Summary (net changes by lead sheet category with % change)
7. Authoritative References
8. Summary of Results (score, movement counts and thresholds applied; no conclusion)
"""

from typing import Any, Optional

from reportlab.lib.units import inch
from reportlab.platypus import Spacer, Table, TableStyle

from classification_rules import AccountCategory, is_contra_account
from pdf import (
    ClassicalColors,
    LedgerRule,
    create_leader_dots,
)
from security_utils import log_secure_operation
from shared.follow_up_procedures import get_follow_up_procedure
from shared.framework_resolution import ResolvedFramework
from shared.memo_base import (
    RISK_SCALE_LEGEND,
    RISK_TIER_DISPLAY,
    TESTING_MEMO_MARGINS,
    MemoContext,
    build_disclaimer,
    build_intelligence_stamp,
    build_workpaper_signoff,
    render_memo,
    source_line,
)
from shared.report_styles import ledger_table_style
from shared.safe_paragraph import Paragraph, user_text
from shared.scope_methodology import (
    build_authoritative_reference_block,
    build_methodology_statement,
    build_scope_statement,
)
from shared.testing_enums import score_to_risk_tier


def _format_currency(value: float) -> str:
    """Format a currency value for display."""
    if value >= 0:
        return f"${value:,.2f}"
    return f"-${abs(value):,.2f}"


def _format_balance(value: float) -> str:
    """Sprint 917 (MP-4): a debit-positive balance as "$x Dr" / "$x Cr"."""
    if abs(value) < 0.005:
        return "$0.00"
    return f"${abs(value):,.2f} {'Dr' if value > 0 else 'Cr'}"


def _display_change(movement: dict[str, Any]) -> tuple[float, Optional[float]]:
    """Sprint 917 (MP-4): change amount and % on the economic basis (raw when absent)."""
    amount = movement.get("display_change_amount")
    if amount is None:
        return float(movement.get("change_amount", 0) or 0), movement.get("change_percent")
    return float(amount), movement.get("display_change_percent")


# =============================================================================
# DIAGNOSTIC SCORING
# =============================================================================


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
    score += min(material_movement_count * 3, 20)
    score += sign_change_count * 8
    if cash_increase_pct > 0.50:
        score += 6
    if cogs_growth_vs_revenue:
        score += 5
    if single_account_revenue_pct > 0.50:
        score += 8
    score += min(high_growth_accounts * 2, 10)
    score += dormant_count * 3
    score += min(new_closed_count * 2, 8)
    return min(score, 100)


# Backward-compatible alias
compute_apc_risk_score = compute_apc_diagnostic_score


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
        1 for m in movements if m.get("change_percent") is not None and abs(float(m["change_percent"])) > 25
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


def _build_results_summary_text(
    risk_tier: str,
    score: float,
    counts: dict[str, int],
    thresholds: Optional[dict[str, Any]],
) -> str:
    """State the score, the movement counts and the thresholds applied (Sprint 887 / OUT-07).

    The software reports what its tests flagged; the auditor evaluates it. The
    summary therefore says nothing about whether further procedures are needed,
    for any tier (the old Low text said "No additional substantive procedures
    are indicated"; the others recommended procedures).
    """
    tier_upper = (risk_tier or "").upper() or "NOT AVAILABLE"
    parts = [
        f"Composite diagnostic score: {score:.1f} of 100 ({tier_upper} on the score scale shown in Section III).",
        f"Movements classified: {counts['material']} material, {counts['significant']} significant, "
        f"{counts['minor']} minor; {counts['sign_change']} sign changes, {counts['new']} new accounts, "
        f"{counts['closed']} closed accounts and {counts['dormant']} dormant accounts.",
    ]
    if thresholds:
        pct = float(thresholds["significant_variance_percent"])
        amt = float(thresholds["significant_variance_amount"])
        parts.append(
            f"Thresholds applied: a movement is significant at a change of {pct:.1f}% or "
            f"{_format_currency(amt)} or more; new, closed and sign-changing accounts are always at least significant."
        )
        materiality = thresholds.get("materiality_threshold")
        if materiality:
            parts.append(
                f"Materiality threshold: {_format_currency(float(materiality))} (a movement at or above it is material)."
            )
        else:
            parts.append("Materiality threshold: none supplied, so no movement is classified as material.")
    else:
        parts.append("Significance thresholds: Not available. Materiality threshold: Not available.")
    parts.append("The auditor evaluates these results.")
    return " ".join(parts)


# =============================================================================
# CONTENT: Significant Movements Table
# =============================================================================


def _build_significant_movements_table(
    story: list,
    styles: dict,
    movements: list[dict],
) -> None:
    """Build a table of significant account movements."""
    if not movements:
        story.append(Paragraph("No significant movements identified.", styles["MemoBodySmall"]))
        return

    headers = ["Account", "Prior", "Current", "Change", "% Change", "Type"]
    col_widths = [2.2 * inch, 1.0 * inch, 1.0 * inch, 1.0 * inch, 0.7 * inch, 0.8 * inch]

    data = [headers]
    # Show top 25 significant movements sorted by absolute change
    sorted_movements = sorted(movements, key=lambda m: abs(m.get("change_amount", 0)), reverse=True)[:25]

    for m in sorted_movements:
        name = m.get("account_name", "")
        prior = _format_balance(m.get("prior_balance", 0))
        current = _format_balance(m.get("current_balance", 0))
        # Sprint 917 (MP-4): the change on the economic basis the Type column uses.
        change_amount, pct = _display_change(m)
        change = _format_currency(change_amount)
        pct_str = f"{pct:+.1f}%" if pct is not None else "N/A"
        movement = m.get("movement_type", "").replace("_", " ").title()
        data.append([Paragraph(user_text(name), styles["MemoTableCell"]), prior, current, change, pct_str, movement])

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            ledger_table_style(
                font_size=8, extra=[("ALIGN", (1, 0), (4, -1), "RIGHT"), ("ALIGN", (5, 0), (5, -1), "CENTER")]
            )
        )
    )
    story.append(table)
    story.append(
        Paragraph(
            "Balances show Dr or Cr. Change and % Change are on the economic basis: for a liability, "
            "equity or revenue account, growth in the credit balance is a positive change.",
            styles["MemoBodySmall"],
        )
    )

    total_sig = len(movements)
    if total_sig > 25:
        story.append(
            Paragraph(
                f"+ {user_text(total_sig - 25)} additional significant movements (see CSV export for full list)",
                styles["MemoBodySmall"],
            )
        )


# =============================================================================
# CONTENT: Suggested Procedures for Material Movements
# =============================================================================

_MOVEMENT_PROCEDURES: dict[tuple[str, str], str] = {
    # Revenue
    ("revenue", "increase"): "apc_revenue_increase",
    ("revenue", "decrease"): "apc_revenue_decrease",
    ("revenue", "new"): "apc_revenue_increase",
    ("revenue", "closed"): "apc_revenue_decrease",
    # COGS
    ("cogs", "increase"): "apc_cogs_increase",
    ("cogs", "decrease"): "apc_cogs_decrease",
    ("cogs", "new"): "apc_cogs_increase",
    ("cogs", "closed"): "apc_cogs_decrease",
    # Assets
    ("asset", "increase"): "apc_asset_increase",
    ("asset", "decrease"): "apc_asset_decrease",
    ("asset", "new"): "apc_asset_increase",
    ("asset", "closed"): "apc_asset_decrease",
    # Cash
    ("cash", "increase"): "apc_cash_increase",
    ("cash", "decrease"): "apc_cash_decrease",
    ("cash", "new"): "apc_cash_increase",
    ("cash", "closed"): "apc_cash_decrease",
    # Liabilities
    ("liability", "increase"): "apc_liability_increase",
    ("liability", "decrease"): "apc_liability_decrease",
    ("liability", "new"): "apc_liability_increase",
    ("liability", "closed"): "apc_liability_decrease",
    # Expenses
    ("expense", "increase"): "apc_expense_increase",
    ("expense", "decrease"): "apc_expense_decrease",
    ("expense", "new"): "apc_expense_increase",
    ("expense", "closed"): "apc_expense_decrease",
}

# Sprint 945: the classifier's type (as the comparison placed the account) picks the
# procedure; the account name no longer does ("Accrued Rent" read as an expense,
# "Deferred Revenue" as revenue, anything unmatched as an asset).
_PROCEDURE_CATEGORY_BY_TYPE: dict[str, str] = {
    "asset": "asset",
    "liability": "liability",
    "equity": "equity",
    "revenue": "revenue",
    "expense": "expense",
}
_PROCEDURE_CATEGORY_BY_LEAD_SHEET_CATEGORY: dict[str, str] = {
    "Current Assets": "asset",
    "Non-Current Assets": "asset",
    "Current Liabilities": "liability",
    "Non-Current Liabilities": "liability",
    "Equity": "equity",
    "Revenue": "revenue",
    "Cost of Sales": "expense",
    "Operating Expenses": "expense",
}


def _classify_account_for_procedure(movement: dict[str, Any]) -> str:
    """The procedure category for a movement, from its account type and lead sheet.

    Lead sheet A (cash and cash equivalents) takes the cash procedures and M (cost of
    sales) the COGS procedures; otherwise the account's type decides. An account the
    classifier left unknown (lead sheet Z) — or equity, which has no movement-specific
    procedure — gets the general significant-movement procedure.
    """
    lead_sheet = str(movement.get("lead_sheet") or "").upper()
    if lead_sheet == "A":
        return "cash"
    if lead_sheet == "M":
        return "cogs"
    account_type = str(movement.get("account_type") or "").strip().lower()
    if account_type in _PROCEDURE_CATEGORY_BY_TYPE:
        return _PROCEDURE_CATEGORY_BY_TYPE[account_type]
    return _PROCEDURE_CATEGORY_BY_LEAD_SHEET_CATEGORY.get(str(movement.get("lead_sheet_category") or ""), "unknown")


def _build_suggested_procedures(
    story: list,
    styles: dict,
    movements: list[dict],
) -> None:
    """Build suggested procedures subsection for material movements."""
    material = [m for m in movements if m.get("significance") == "material"]
    if not material:
        return

    story.append(Paragraph("<b>Suggested Procedures for Material Movements</b>", styles["MemoBody"]))
    story.append(Spacer(1, 4))

    seen_procedures: set[str] = set()
    for m in sorted(material, key=lambda x: abs(x.get("change_amount", 0)), reverse=True):
        name = m.get("account_name", "")
        category = _classify_account_for_procedure(m)
        movement_type = m.get("movement_type", "")

        # Determine economic direction based on movement type and account category
        if movement_type == "new_account":
            direction = "new"
        elif movement_type == "closed_account":
            direction = "closed"
        elif movement_type == "sign_change":
            direction = "increase"  # sign changes use increase-side procedure
        else:
            change = m.get("change_amount", 0)
            # Credit-nature accounts (revenue, liability): negative change = economic increase
            if category in ("revenue", "liability"):
                direction = "increase" if change < 0 else "decrease"
            else:
                direction = "increase" if change > 0 else "decrease"

        procedure_key = _MOVEMENT_PROCEDURES.get((category, direction))
        if not procedure_key:
            procedure_key = "significant_movement"

        if procedure_key in seen_procedures:
            continue
        seen_procedures.add(procedure_key)

        procedure_text = get_follow_up_procedure("multi_period", procedure_key)
        if not procedure_text:
            procedure_text = get_follow_up_procedure("multi_period", "significant_movement")
        _, pct = _display_change(m)  # Sprint 917 (MP-4): the economic basis
        pct_str = f" ({pct:+.1f}%)" if pct is not None else ""

        story.append(
            Paragraph(
                f"<b>{user_text(name)}</b>{user_text(pct_str)}: <i>{user_text(procedure_text)}</i>",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 2))

    story.append(Spacer(1, 6))


# =============================================================================
# CONTENT: Ratio Trends (Sprint 917, MP-1)
# =============================================================================


def _growth(prior: Optional[float], current: Optional[float]) -> Optional[float]:
    """Percentage growth from a positive prior value, else None."""
    if prior is None or current is None or prior <= 0:
        return None
    return (current - prior) / prior * 100


def _build_ratio_trends_table(
    story: list,
    styles: dict,
    ratio_trends: Optional[dict[str, Any]],
    prior_label: str,
    current_label: str,
) -> None:
    """Ratio trends from every account in each period (Sprint 917, MP-1).

    The inputs are the comparison engine's ``ratio_trends``: each period run
    through the trial balance tool's ``extract_category_totals`` and
    ``RatioEngine`` over every account, by account type and signed balance — so
    returns and discounts net against sales, and gross margin is the trial balance
    tool's own figure. Before Sprint 917 this section summed absolute balances of
    the *significant* movements matched by name keyword ("Salaries - Sales" as
    revenue, "Bank Service Charges" as cash) and printed a 50.8% gross margin for
    a 33.6% business. With no ``ratio_trends`` (an older payload) the section is
    omitted rather than estimated.
    """
    if not ratio_trends:
        return
    prior = ratio_trends.get("prior") or {}
    current = ratio_trends.get("current") or {}
    prior_sales = prior.get("net_sales")
    current_sales = current.get("net_sales")
    if not prior_sales or not current_sales or prior_sales <= 0 or current_sales <= 0:
        return

    rows: list[tuple[str, str, str, str, str]] = []

    # 1. Gross Profit Margin (the trial balance tool's figure, net sales basis)
    prior_gm = prior.get("gross_margin_percent")
    current_gm = current.get("gross_margin_percent")
    if prior_gm is not None and current_gm is not None:
        rows.append(
            (
                "Gross Profit Margin",
                f"{prior_gm:.1f}%",
                f"{current_gm:.1f}%",
                f"{current_gm - prior_gm:+.1f}pp",
                "",
            )
        )

    # 2. Revenue Growth Rate (net sales)
    rev_growth = _growth(prior_sales, current_sales)
    if rev_growth is not None:
        rows.append(
            (
                "Revenue Growth Rate (net sales)",
                "—",
                f"{rev_growth:.1f}%",
                "—",
                "Unusual — obtain explanation" if rev_growth > 25 else "",
            )
        )

    # 3. Marketing-to-Net Sales
    prior_mkt = prior.get("marketing_expense") or 0.0
    current_mkt = current.get("marketing_expense") or 0.0
    if prior_mkt > 0 or current_mkt > 0:
        prior_ratio = prior_mkt / prior_sales * 100
        current_ratio = current_mkt / current_sales * 100
        change_pp = current_ratio - prior_ratio
        rows.append(
            (
                "Marketing-to-Net Sales",
                f"{prior_ratio:.1f}%",
                f"{current_ratio:.1f}%",
                f"{change_pp:+.1f}pp",
                "Increase above 0.5pp" if change_pp > 0.5 else "",
            )
        )

    if not rows:
        return

    story.append(Paragraph("<b>Ratio Trends</b>", styles["MemoBody"]))
    story.append(Spacer(1, 4))

    headers = ["Ratio", prior_label, current_label, "Change", "Flag"]
    col_widths = [2.0 * inch, 1.0 * inch, 1.0 * inch, 0.8 * inch, 1.9 * inch]
    data: list[list] = [headers]
    for ratio_name, prior_val, current_val, change_val, flag in rows:
        data.append([ratio_name, prior_val, current_val, change_val, flag])

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle(ledger_table_style(font_size=8, extra=[("ALIGN", (1, 0), (3, -1), "RIGHT")])))
    story.append(table)

    # Narrative
    narrative: list[str] = []
    prior_cogs = prior.get("cost_of_goods_sold") or 0.0
    current_cogs = current.get("cost_of_goods_sold") or 0.0
    cogs_growth = _growth(prior_cogs, current_cogs)
    if cogs_growth is not None and rev_growth is not None and prior_gm is not None and current_gm is not None:
        if cogs_growth > rev_growth:
            narrative.append(
                f"Cost of goods sold grew {cogs_growth:.1f}%, faster than net sales ({rev_growth:.1f}%); "
                f"gross margin moved from {prior_gm:.1f}% to {current_gm:.1f}% "
                f"({current_gm - prior_gm:+.1f} percentage points)."
            )
    mkt_growth = _growth(prior_mkt, current_mkt)
    if mkt_growth is not None and rev_growth is not None and mkt_growth > rev_growth * 2:
        narrative.append(
            f"Marketing expenditure increased {mkt_growth:.1f}%, more than twice the net sales growth "
            f"rate, from {prior_mkt / prior_sales * 100:.1f}% to {current_mkt / current_sales * 100:.1f}% "
            "of net sales."
        )
    if narrative:
        story.append(Spacer(1, 4))
        story.append(Paragraph(user_text(" ".join(narrative)), styles["MemoBodySmall"]))

    # Basis and exclusions
    basis = str(ratio_trends.get("basis") or "")
    unclassified = [
        (label, int(p.get("unclassified_account_count") or 0))
        for label, p in ((prior_label, prior), (current_label, current))
    ]
    excluded = "; ".join(f"{label}: {count}" for label, count in unclassified if count)
    note = basis
    if excluded:
        note += (
            f" Accounts the trial balance left unclassified are not in these ratios ({excluded}); "
            "classify them in the trial balance tool to include them."
        )
    if note:
        story.append(Spacer(1, 2))
        story.append(Paragraph(f"<i>{user_text(note.strip())}</i>", styles["MemoBodySmall"]))

    story.append(Spacer(1, 8))


# =============================================================================
# CONTENT: Sign Change & Dormant Account Detail Tables
# =============================================================================


def _build_sign_change_detail(
    story: list,
    styles: dict,
    movements: list[dict],
) -> None:
    """Build a detail table for accounts with sign changes, with suggested procedure."""
    sign_changes = [m for m in movements if m.get("movement_type") == "sign_change"]
    if not sign_changes:
        return

    story.append(Paragraph("<b>Sign Change Detail</b>", styles["MemoBody"]))
    story.append(Spacer(1, 2))
    story.append(
        Paragraph(
            "The following account(s) changed sign during the comparison period. A sign change "
            "indicates a shift from debit to credit balance (or vice versa), which may indicate "
            "a misclassification, an unusual transaction, or a legitimate business change "
            "requiring disclosure:",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 4))

    headers = ["Account", "Prior Balance", "Current Balance", "Nature of Change"]
    col_widths = [2.4 * inch, 1.3 * inch, 1.3 * inch, 1.7 * inch]
    data: list[list] = [headers]

    for m in sign_changes[:20]:
        name = m.get("account_name", "")
        prior = m.get("prior_balance", 0)
        current = m.get("current_balance", 0)
        if prior >= 0 and current < 0:
            nature = "Debit to Credit"
        elif prior < 0 and current >= 0:
            nature = "Credit to Debit"
        else:
            nature = "Sign Reversal"
        data.append(
            [
                Paragraph(user_text(name), styles["MemoTableCell"]),
                _format_currency(prior),
                _format_currency(current),
                nature,
            ]
        )

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            ledger_table_style(
                font_size=8, extra=[("ALIGN", (1, 0), (2, -1), "RIGHT"), ("ALIGN", (3, 0), (3, -1), "CENTER")]
            )
        )
    )
    story.append(table)

    if len(sign_changes) > 20:
        story.append(
            Paragraph(
                f"+ {user_text(len(sign_changes) - 20)} additional sign changes (see CSV export for full list)",
                styles["MemoBodySmall"],
            )
        )

    # Suggested procedure
    procedure = get_follow_up_procedure("multi_period", "apc_sign_change")
    if procedure:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))

    story.append(Spacer(1, 8))


def _build_dormant_accounts_detail(
    story: list,
    styles: dict,
    dormant_accounts: list,
) -> None:
    """Build a detail table listing dormant account names with prior balances."""
    if not dormant_accounts:
        return

    story.append(Paragraph("<b>Dormant Account Detail</b>", styles["MemoBody"]))
    story.append(Spacer(1, 2))
    story.append(
        Paragraph(
            "The following accounts had balances in the prior period but show no "
            "activity or balance in the current period:",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 4))

    # Support both simple strings and dicts with balance info
    has_balance = isinstance(dormant_accounts[0], dict) if dormant_accounts else False

    if has_balance:
        headers = ["#", "Account Name", "Prior Balance", "Current Balance", "Status"]
        col_widths = [0.3 * inch, 2.8 * inch, 1.2 * inch, 1.1 * inch, 1.3 * inch]
        data: list[list] = [headers]
        for idx, acct in enumerate(dormant_accounts[:20], 1):
            name = acct.get("account_name", "") if isinstance(acct, dict) else str(acct)
            prior_bal = acct.get("prior_balance", 0) if isinstance(acct, dict) else 0
            data.append(
                [
                    str(idx),
                    Paragraph(user_text(name), styles["MemoTableCell"]),
                    _format_currency(prior_bal),
                    "$0.00",
                    "Confirm: closed?",
                ]
            )
    else:
        headers = ["#", "Account Name"]
        col_widths = [0.5 * inch, 6.2 * inch]
        data = [headers]
        for idx, name in enumerate(dormant_accounts[:20], 1):
            data.append([str(idx), Paragraph(user_text(str(name)), styles["MemoTableCell"])])

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle(ledger_table_style(font_size=8, extra=[("ALIGN", (0, 0), (0, -1), "CENTER")])))
    story.append(table)

    if len(dormant_accounts) > 20:
        story.append(
            Paragraph(
                f"+ {user_text(len(dormant_accounts) - 20)} additional dormant accounts (see CSV export for full list)",
                styles["MemoBodySmall"],
            )
        )

    # Suggested procedure
    procedure = get_follow_up_procedure("multi_period", "apc_dormant_account")
    if procedure:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<i>{user_text(procedure)}</i>", styles["MemoBodySmall"]))

    story.append(Spacer(1, 8))


# =============================================================================
# CONTENT: New and Closed Account Detail
# =============================================================================


def _build_new_closed_account_detail(
    story: list,
    styles: dict,
    new_accounts: list,
    closed_accounts: list,
) -> None:
    """Build detail tables for new and closed accounts."""
    if not new_accounts and not closed_accounts:
        return

    story.append(Paragraph("<b>New and Closed Account Detail</b>", styles["MemoBody"]))
    story.append(Spacer(1, 4))

    # New accounts
    if new_accounts:
        has_detail = isinstance(new_accounts[0], dict) if new_accounts else False
        story.append(
            Paragraph(
                f"<b>New Accounts ({len(new_accounts)} items)</b> — accounts present "
                "in the current period but not in the prior period:",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 3))

        if has_detail:
            headers = ["Account Name", "Current Balance", "Account Type"]
            col_widths = [3.2 * inch, 1.5 * inch, 2.0 * inch]
            data: list[list] = [headers]
            for acct in new_accounts[:20]:
                name = acct.get("account_name", "") if isinstance(acct, dict) else str(acct)
                balance = acct.get("current_balance", 0) if isinstance(acct, dict) else 0
                acct_type = acct.get("account_type", "") if isinstance(acct, dict) else ""
                data.append(
                    [
                        Paragraph(user_text(name), styles["MemoTableCell"]),
                        _format_currency(balance),
                        acct_type.replace("_", " ").title(),
                    ]
                )
        else:
            headers = ["#", "Account Name"]
            col_widths = [0.5 * inch, 6.2 * inch]
            data = [headers]
            for idx, name in enumerate(new_accounts[:20], 1):
                data.append([str(idx), Paragraph(user_text(str(name)), styles["MemoTableCell"])])

        table = Table(data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle(ledger_table_style(font_size=8)))
        story.append(table)
        story.append(Spacer(1, 4))

    # Closed accounts
    if closed_accounts:
        has_detail = isinstance(closed_accounts[0], dict) if closed_accounts else False
        story.append(
            Paragraph(
                f"<b>Closed Accounts ({len(closed_accounts)} items)</b> — accounts present "
                "in the prior period but not in the current period:",
                styles["MemoBodySmall"],
            )
        )
        story.append(Spacer(1, 3))

        if has_detail:
            headers = ["Account Name", "Prior Balance", "Account Type"]
            col_widths = [3.2 * inch, 1.5 * inch, 2.0 * inch]
            data = [headers]
            for acct in closed_accounts[:20]:
                name = acct.get("account_name", "") if isinstance(acct, dict) else str(acct)
                balance = acct.get("prior_balance", 0) if isinstance(acct, dict) else 0
                acct_type = acct.get("account_type", "") if isinstance(acct, dict) else ""
                data.append(
                    [
                        Paragraph(user_text(name), styles["MemoTableCell"]),
                        _format_currency(balance),
                        acct_type.replace("_", " ").title(),
                    ]
                )
        else:
            headers = ["#", "Account Name"]
            col_widths = [0.5 * inch, 6.2 * inch]
            data = [headers]
            for idx, name in enumerate(closed_accounts[:20], 1):
                data.append([str(idx), Paragraph(user_text(str(name)), styles["MemoTableCell"])])

        table = Table(data, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle(ledger_table_style(font_size=8)))
        story.append(table)
        story.append(Spacer(1, 4))

    # Suggested procedure
    procedure = get_follow_up_procedure("multi_period", "new_account")
    closed_procedure = get_follow_up_procedure("multi_period", "apc_closed_account")
    combined = []
    if new_accounts and procedure:
        combined.append(procedure)
    if closed_accounts and closed_procedure:
        combined.append(closed_procedure)
    if combined:
        story.append(Paragraph(f"<i>{user_text(' '.join(combined))}</i>", styles["MemoBodySmall"]))

    story.append(Spacer(1, 8))


# =============================================================================
# CONTENT: Reclassified Accounts (Sprint 945)
# =============================================================================

_RECLASSIFIED_NAMES_SHOWN = 20


def _build_reclassified_accounts(story: list, styles: dict, names: list, count: int) -> None:
    """One short paragraph naming the accounts the classifier typed differently in the two periods."""
    total = max(count, len(names))
    if total <= 0:
        return
    shown = [user_text(str(n)) for n in names[:_RECLASSIFIED_NAMES_SHOWN]]
    more = total - len(shown)
    listing = ", ".join(shown) + (f", and {more} more" if more > 0 else "")
    story.append(
        Paragraph(
            f"<b>Reclassified Between Periods ({total})</b> — accounts typed differently in the two "
            "periods are presented on the current period's classification, with the prior balance in "
            f"the same lead sheet (comparatives on the current basis): {listing}.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 8))


# =============================================================================
# CONTENT: Lead Sheet Summary Table (with % Change)
# =============================================================================


def _build_lead_sheet_table(
    story: list,
    styles: dict,
    summaries: list[dict],
) -> None:
    """Build a table of lead sheet net changes with % Change column."""
    if not summaries:
        story.append(Paragraph("No lead sheet data available.", styles["MemoBodySmall"]))
        return

    # Cross-reference legend
    story.append(
        Paragraph(
            "The following lead sheet summary reflects aggregate movements by financial "
            "statement section. Letters correspond to the cross-reference index in the "
            "Financial Statements memo.",
            styles["MemoBodySmall"],
        )
    )
    story.append(Spacer(1, 4))

    headers = ["Lead", "Sheet Name", "Accounts", "Prior Total", "Current Total", "Net Change", "% Change"]
    col_widths = [0.4 * inch, 1.6 * inch, 0.6 * inch, 1.1 * inch, 1.1 * inch, 1.1 * inch, 0.8 * inch]

    data = [headers]
    for ls in summaries:
        code = ls.get("lead_sheet", "")
        name = ls.get("lead_sheet_name", "")
        count = str(ls.get("account_count", 0))
        prior_total = ls.get("prior_total", 0)
        current_total = ls.get("current_total", 0)
        # Sprint 917 (MP-4): the economic basis when the payload carries it.
        net_change = ls.get("display_net_change")
        if net_change is None:
            net_change = ls.get("net_change", 0)

        # Compute % change
        if abs(prior_total) > 0.005:
            pct_change = (net_change / abs(prior_total)) * 100
            pct_str = f"{pct_change:+.1f}%"
        else:
            pct_str = "N/A"

        data.append(
            [
                code,
                Paragraph(user_text(name), styles["MemoTableCell"]),
                count,
                _format_balance(prior_total),
                _format_balance(current_total),
                _format_currency(net_change),
                pct_str,
            ]
        )

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(TableStyle(ledger_table_style(font_size=8, extra=[("ALIGN", (2, 0), (-1, -1), "RIGHT")])))
    story.append(table)


# =============================================================================
# CONTENT: Cash Contextualization
# =============================================================================


def _build_cash_context(
    story: list,
    styles: dict,
    movements: list[dict],
) -> None:
    """Add cross-reference note for large cash increases.

    Sprint 945: an account is cash when the comparison placed it on lead sheet A (cash
    and cash equivalents) — not when its name contains "cash" or "bank".
    """
    cash_movements = [
        m
        for m in movements
        if str(m.get("lead_sheet") or "").upper() == "A"
        and m.get("change_percent") is not None
        and abs(m.get("change_percent", 0)) > 50
    ]
    if not cash_movements:
        return

    for m in cash_movements:
        change = _format_currency(abs(m.get("change_amount", 0)))
        pct = m.get("change_percent", 0)
        direction = "increase" if pct > 0 else "decrease"
        story.append(
            Paragraph(
                f"<i>Cash {user_text(direction)} of {user_text(change)} ({pct:+.1f}%). "
                "Cross-reference to Cash Flow Statement to confirm source of cash "
                "movement and assess whether operating, investing, or financing "
                "activities explain the change.</i>",
                styles["MemoBodySmall"],
            )
        )
    story.append(Spacer(1, 6))


# =============================================================================
# MAIN GENERATOR
# =============================================================================


def generate_multi_period_memo(
    comparison_result: dict[str, Any],
    filename: str = "multi_period_comparison",
    client_name: Optional[str] = None,
    period_tested: Optional[str] = None,
    prepared_by: Optional[str] = None,
    reviewed_by: Optional[str] = None,
    workpaper_date: Optional[str] = None,
    source_document_title: Optional[str] = None,
    source_context_note: Optional[str] = None,
    fiscal_year_end: Optional[str] = None,
    resolved_framework: ResolvedFramework = ResolvedFramework.FASB,
    include_signoff: bool = False,
) -> bytes:
    """Generate a PDF analytical procedures memo for multi-period comparison.

    Args:
        comparison_result: MovementSummaryResponse-shaped dict
        filename: Base filename for the report
        client_name: Client/entity name
        period_tested: Period description override
        prepared_by: Preparer name
        reviewed_by: Reviewer name
        workpaper_date: Date string (ISO format)

    Returns:
        PDF bytes
    """
    log_secure_operation("multi_period_memo_generate", f"Generating multi-period memo: {filename}")

    def _body(memo: MemoContext) -> None:
        story, styles, doc_width = memo.story, memo.styles, memo.doc_width
        prior_label = comparison_result.get("prior_label", "Prior")
        current_label = comparison_result.get("current_label", "Current")
        budget_label = comparison_result.get("budget_label")
        total_accounts = comparison_result.get("total_accounts", 0)
        movements_by_type = comparison_result.get("movements_by_type", {})
        movements_by_significance = comparison_result.get("movements_by_significance", {})
        significant_movements = comparison_result.get("significant_movements", [])
        all_movements = comparison_result.get("all_movements", significant_movements)
        lead_sheet_summaries = comparison_result.get("lead_sheet_summaries", [])
        dormant_count = comparison_result.get("dormant_account_count", 0)
        dormant_accounts = comparison_result.get("dormant_accounts", [])
        new_accounts = comparison_result.get("new_accounts", [])
        closed_accounts = comparison_result.get("closed_accounts", [])
        reclassified_accounts = comparison_result.get("reclassified_accounts") or []
        reclassified_count = max(
            int(comparison_result.get("reclassified_account_count") or 0), len(reclassified_accounts)
        )
        composite_data = comparison_result.get("composite", {})

        material_count = movements_by_significance.get("material", 0)
        significant_count = movements_by_significance.get("significant", 0)
        minor_count = movements_by_significance.get("minor", 0)
        sign_change_count = movements_by_type.get("sign_change", 0)
        new_count = movements_by_type.get("new_account", 0)
        closed_count = movements_by_type.get("closed_account", 0)

        # ================================================================
        # I. SCOPE
        # ================================================================
        story.append(Paragraph("I. Scope", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        period_desc = period_tested or f"{prior_label} vs. {current_label}"
        if budget_label:
            period_desc += f" vs. {budget_label}"

        # Source document transparency
        source_scope_lines = []
        source = source_line(source_document_title, filename)
        if source:
            source_scope_lines.append(source)

        scope_lines = source_scope_lines + [
            create_leader_dots("Periods Compared", period_desc),
            create_leader_dots("Total Accounts Analyzed", f"{total_accounts:,}"),
            create_leader_dots("Material Movements", str(material_count)),
            create_leader_dots("Significant Movements", str(significant_count)),
            create_leader_dots("Minor Movements", str(minor_count)),
        ]
        if sign_change_count > 0:
            scope_lines.append(create_leader_dots("Sign Changes", str(sign_change_count)))
        if new_count > 0 or closed_count > 0:
            scope_lines.append(
                create_leader_dots(
                    "New/Closed Accounts", f"{new_count + closed_count} ({new_count} new, {closed_count} closed)"
                )
            )
        if dormant_count > 0:
            scope_lines.append(create_leader_dots("Dormant Accounts", str(dormant_count)))
        if reclassified_count > 0:
            scope_lines.append(create_leader_dots("Reclassified Between Periods", str(reclassified_count)))
        # Sprint 917 (MP-8): say whether each period's trial balance balanced.
        period_balances = comparison_result.get("period_balances") or []
        out_of_balance = [pb for pb in period_balances if not pb.get("balanced", True)]
        for pb in out_of_balance:
            scope_lines.append(
                create_leader_dots(
                    f"{user_text(pb.get('label') or pb.get('period') or 'Period')} out of balance by",
                    _format_currency(abs(float(pb.get("difference") or 0.0))),
                )
            )
        if period_balances and not out_of_balance:
            scope_lines.append(create_leader_dots("Trial Balances", "Every period balances"))

        for line in scope_lines:
            story.append(Paragraph(line, styles["MemoLeader"]))
        story.append(Spacer(1, 8))

        build_scope_statement(
            story,
            styles,
            doc_width,
            tool_domain="multi_period_comparison",
            framework=resolved_framework,
            domain_label="analytical procedures and trend analysis",
        )

        # ================================================================
        # II. MOVEMENT SUMMARY
        # ================================================================
        story.append(Paragraph("II. Movement Summary", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        type_labels = {
            "new_account": "New Accounts",
            "closed_account": "Closed Accounts",
            "sign_change": "Sign Changes",
            "increase": "Increases",
            "decrease": "Decreases",
            "unchanged": "Unchanged",
            # Sprint 917 (MP-3): budget lines with no actuals in either period.
            "budget_only": "Budget Lines Without Actuals",
        }
        for type_key, type_label in type_labels.items():
            count = movements_by_type.get(type_key, 0)
            if count > 0:
                story.append(
                    Paragraph(
                        create_leader_dots(type_label, str(count)),
                        styles["MemoLeader"],
                    )
                )
        story.append(Spacer(1, 8))

        # ================================================================
        # III. RESULTS SUMMARY
        # ================================================================
        story.append(Paragraph("III. Results Summary", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        # Compute diagnostic score if not pre-computed
        if composite_data:
            risk_score = composite_data.get("score", 0)
            risk_tier = composite_data.get("risk_tier", "low")
        else:
            inputs = derive_score_inputs(
                significant_movements,
                lead_sheet_summaries,
                comparison_result.get("ratio_trends"),
                comparison_result.get("active_thresholds"),
                material_count=material_count,
                dormant_count=dormant_count,
            )
            risk_score = compute_apc_diagnostic_score(**inputs)
            risk_tier = score_to_risk_tier(risk_score).value

        base_tier_label, _ = RISK_TIER_DISPLAY.get(str(risk_tier).lower(), ("UNKNOWN", ClassicalColors.OBSIDIAN_DEEP))
        tier_label = f"{base_tier_label} ({risk_score:.1f}/100)"

        story.append(
            Paragraph(create_leader_dots("Composite Diagnostic Score", f"{risk_score:.1f} / 100"), styles["MemoLeader"])
        )
        story.append(Paragraph(create_leader_dots("Diagnostic Tier", tier_label), styles["MemoLeader"]))
        story.append(Paragraph(RISK_SCALE_LEGEND, styles["MemoBodySmall"]))
        story.append(Spacer(1, 4))
        story.append(Paragraph(create_leader_dots("Material Movements", str(material_count)), styles["MemoLeader"]))
        story.append(
            Paragraph(create_leader_dots("Significant Movements", str(significant_count)), styles["MemoLeader"])
        )
        story.append(Paragraph(create_leader_dots("Sign Changes", str(sign_change_count)), styles["MemoLeader"]))
        story.append(
            Paragraph(
                create_leader_dots(
                    "New/Closed Accounts",
                    f"{user_text(new_count + closed_count)} ({user_text(new_count)} new, {user_text(closed_count)} closed)",
                ),
                styles["MemoLeader"],
            )
        )
        story.append(Paragraph(create_leader_dots("Dormant Accounts", str(dormant_count)), styles["MemoLeader"]))
        story.append(Spacer(1, 8))

        # ================================================================
        # IV. SIGNIFICANT ACCOUNT MOVEMENTS
        # ================================================================
        story.append(Paragraph("IV. Significant Account Movements", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))
        _build_significant_movements_table(story, styles, significant_movements)
        story.append(Spacer(1, 6))

        # Suggested procedures for material movements
        _build_suggested_procedures(story, styles, significant_movements)

        # Cash contextualization
        _build_cash_context(story, styles, significant_movements)

        # Sign Change Detail
        _build_sign_change_detail(story, styles, all_movements)

        # Dormant Account Detail
        _build_dormant_accounts_detail(story, styles, dormant_accounts)
        if dormant_count > 0 and not dormant_accounts:
            # Sprint 886: a count without the names — say so, never an empty list.
            story.append(Paragraph(create_leader_dots("Dormant account names", "Not available"), styles["MemoLeader"]))

        # New and Closed Account Detail
        _build_new_closed_account_detail(story, styles, new_accounts, closed_accounts)

        # Sprint 945: accounts typed differently in the two periods
        _build_reclassified_accounts(story, styles, reclassified_accounts, reclassified_count)

        # Ratio Trends (computed from full TB population)
        _build_ratio_trends_table(story, styles, comparison_result.get("ratio_trends"), prior_label, current_label)

        # ================================================================
        # V. LEAD SHEET SUMMARY
        # ================================================================
        section_num = "V"
        if lead_sheet_summaries:
            stripped_summaries = []
            for ls in lead_sheet_summaries:
                stripped_summaries.append(
                    {
                        "lead_sheet": ls.get("lead_sheet", ""),
                        "lead_sheet_name": ls.get("lead_sheet_name", ""),
                        "account_count": ls.get("account_count", 0),
                        "prior_total": ls.get("prior_total", 0),
                        "current_total": ls.get("current_total", 0),
                        "net_change": ls.get("net_change", 0),
                        "display_net_change": ls.get("display_net_change"),
                    }
                )

            story.append(Paragraph(f"{user_text(section_num)}. Lead Sheet Summary", styles["MemoSection"]))
            story.append(LedgerRule(doc_width))
            _build_lead_sheet_table(story, styles, stripped_summaries)
            # Sprint 886: the screen lists each lead sheet's accounts; the memo does not.
            story.append(
                Paragraph(
                    "Account-level detail for each lead sheet is not reproduced in this memo. It is shown on "
                    "screen and in the movements CSV export (Lead Sheet column).",
                    styles["MemoBodySmall"],
                )
            )
            story.append(Spacer(1, 8))
            section_num = "VI"

        # ================================================================
        # METHODOLOGY & AUTHORITATIVE REFERENCES
        # ================================================================
        build_methodology_statement(
            story,
            styles,
            doc_width,
            tool_domain="multi_period_comparison",
            framework=resolved_framework,
            domain_label="analytical procedures and trend analysis",
        )
        build_authoritative_reference_block(
            story,
            styles,
            doc_width,
            tool_domain="multi_period_comparison",
            framework=resolved_framework,
            domain_label="analytical procedures and trend analysis",
            section_label=f"{section_num}.",
        )
        # Increment past the references section
        section_num = {"V": "VI", "VI": "VII"}.get(section_num, section_num)

        # ================================================================
        # CONCLUSION
        # ================================================================
        story.append(Paragraph(f"{user_text(section_num)}. Summary of Results", styles["MemoSection"]))
        story.append(LedgerRule(doc_width))

        assessment = _build_results_summary_text(
            str(risk_tier),
            risk_score,
            {
                "material": material_count,
                "significant": significant_count,
                "minor": minor_count,
                "sign_change": sign_change_count,
                "new": new_count,
                "closed": closed_count,
                "dormant": dormant_count,
            },
            comparison_result.get("active_thresholds"),
        )
        story.append(Paragraph(user_text(assessment), styles["MemoBody"]))
        story.append(Spacer(1, 12))

        # WORKPAPER SIGN-OFF
        build_workpaper_signoff(
            story, styles, doc_width, prepared_by, reviewed_by, workpaper_date, include_signoff=include_signoff
        )

        # INTELLIGENCE STAMP
        build_intelligence_stamp(story, styles, client_name=client_name, period_tested=period_tested)

        # DISCLAIMER
        build_disclaimer(
            story,
            styles,
            sources_tool="multi_period",
            domain="analytical procedures and trend analysis",
            isa_reference="ISA 520 (Analytical Procedures) and PCAOB AS 2305 (Substantive Analytical Procedures)",
        )

    pdf_bytes = render_memo(
        "Analytical Procedures Memo",
        "APC",
        _body,
        cover={
            "client_name": client_name or "",
            "engagement_period": period_tested or "",
            "source_document": filename,
            "source_document_title": source_document_title or "",
            "source_context_note": source_context_note or "",
            "fiscal_year_end": fiscal_year_end or "",
        },
        margins=TESTING_MEMO_MARGINS,
    )

    log_secure_operation("multi_period_memo_complete", f"Multi-period memo generated: {len(pdf_bytes)} bytes")
    return pdf_bytes
