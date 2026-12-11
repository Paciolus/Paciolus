"""Diagnostic tier assignment, scoring, and summary assembly.

This module takes the merged list of anomaly findings and produces an
aggregate diagnostic summary: severity counts, anomaly-type breakdown, a numeric
diagnostic score (0-100), a human-readable diagnostic tier label, and the
contributing risk factors.  It is the final analytic stage before results are
returned to the API layer.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any


def structural_findings(abnormal_balances: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Findings that are anomalies, without the materiality-coverage rows.

    Sprint 927: coverage rows (``coverage_analysis``, Sprint 668) document the
    largest balance in each category. They are kept in ``abnormal_balances`` for
    the "Materiality Coverage Analysis" section, but they are not anomalies and
    are excluded from every count, score and coverage figure.
    """
    return [ab for ab in abnormal_balances if not ab.get("coverage_analysis")]


def material_exception_coverage(abnormal_balances: list[dict[str, Any]], total_debits: Any) -> tuple[Decimal, Decimal]:
    """(flagged value, percent of total debits) of the material structural exceptions.

    Sprint 927: one definition for the pipeline's score input and the PDF's
    "Risk-Weighted Coverage" line, which had drifted apart: the PDF summed the
    coverage rows too and reported a flagged value larger than the whole TB.
    The injected ``tb_out_of_balance`` entry (Sprint 667) is excluded as well.
    """
    flagged = sum(
        (
            abs(Decimal(str(ab.get("amount", 0) or 0)))
            for ab in structural_findings(abnormal_balances)
            if ab.get("materiality") == "material" and ab.get("anomaly_type") != "tb_out_of_balance"
        ),
        Decimal("0"),
    )
    debits = Decimal(str(total_debits or 0))
    pct = min(flagged / debits * 100, Decimal("100")) if debits > 0 else Decimal("0")
    return flagged, pct


def build_risk_summary(abnormal_balances: list[dict[str, Any]]) -> dict[str, Any]:
    """Build risk summary dict from merged abnormal balances.

    Counts by severity (high/medium/low) and by anomaly type. Sprint 927: the
    totals and severity counts exclude materiality-coverage rows, which are not
    anomalies (the screen and the PDF said "8 items flagged, 3 high" for a TB
    with one exception). The per-type counts still include them.
    """
    findings = structural_findings(abnormal_balances)
    high_severity = sum(1 for ab in findings if ab.get("severity") == "high")
    medium_severity = sum(1 for ab in findings if ab.get("severity") == "medium")
    informational_count = sum(1 for ab in findings if ab.get("severity") == "informational")
    low_severity = len(findings) - high_severity - medium_severity - informational_count
    suspense_count = sum(
        1 for ab in abnormal_balances if ab.get("anomaly_type") == "suspense_account" or ab.get("is_suspense_account")
    )
    concentration_count = sum(
        1
        for ab in abnormal_balances
        if (ab.get("anomaly_type", "").endswith("_concentration")) or ab.get("has_concentration_risk")
    )
    rounding_count = sum(
        1 for ab in abnormal_balances if ab.get("anomaly_type") == "rounding_anomaly" or ab.get("has_rounding_anomaly")
    )
    # Sub-type counts for concentration categories
    revenue_concentration = sum(1 for ab in abnormal_balances if ab.get("anomaly_type") == "revenue_concentration")
    asset_concentration = sum(1 for ab in abnormal_balances if ab.get("anomaly_type") == "asset_concentration")
    liability_concentration = sum(1 for ab in abnormal_balances if ab.get("anomaly_type") == "liability_concentration")
    expense_concentration = sum(1 for ab in abnormal_balances if ab.get("anomaly_type") == "expense_concentration")
    # Sprint 526: Count new anomaly types
    related_party_count = sum(
        1 for ab in abnormal_balances if ab.get("anomaly_type") == "related_party" or ab.get("is_related_party")
    )
    intercompany_count = sum(
        1
        for ab in abnormal_balances
        if ab.get("anomaly_type") == "intercompany_imbalance" or ab.get("is_intercompany_imbalance")
    )
    equity_signal_count = sum(
        1 for ab in abnormal_balances if ab.get("anomaly_type") == "equity_signal" or ab.get("is_equity_signal")
    )

    return {
        "total_anomalies": len(findings),
        "high_severity": high_severity,
        "medium_severity": medium_severity,
        "low_severity": low_severity,
        "informational_count": informational_count,
        "anomaly_types": {
            "natural_balance_violation": sum(
                1 for ab in abnormal_balances if ab.get("anomaly_type") == "natural_balance_violation"
            ),
            "suspense_account": suspense_count,
            "concentration_risk": concentration_count,
            "revenue_concentration": revenue_concentration,
            "asset_concentration": asset_concentration,
            "liability_concentration": liability_concentration,
            "expense_concentration": expense_concentration,
            "rounding_anomaly": rounding_count,
            "related_party": related_party_count,
            "intercompany_imbalance": intercompany_count,
            "equity_signal": equity_signal_count,
        },
    }
