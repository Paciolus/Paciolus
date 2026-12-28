"""Thin orchestrator: calls audit stages in sequence and assembles the result.

This module contains no detection logic of its own. It wires together the
ingestion, classification, anomaly-detection, and risk-summary stages,
delegating all analytic work to the dedicated stage modules.  The two public
entry points -- ``audit_trial_balance_streaming`` and
``audit_trial_balance_multi_sheet`` -- accept raw file bytes and return the
complete audit result dict consumed by the API layer.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from account_classifier import create_classifier
from audit.classification import (
    build_display_name,
    resolve_category,
    resolve_csv_type,
    validate_balance_sheet_equation,
)
from audit.risk_summary import build_risk_summary, material_exception_coverage, structural_findings
from audit.rules.merger import _merge_anomalies
from audit.streaming_auditor import AccountKeyState, StreamingAuditor
from classification_validator import run_classification_validation
from column_detector import ColumnMapping
from ratio_engine import (
    CategoryTotals,
    calculate_analytics,
    debt_basis_disclosure,
    effective_equity,
    summarize_unclassified,
)
from security_utils import (
    DEFAULT_CHUNK_SIZE,
    clear_memory,
    log_secure_operation,
    process_tb_chunked,
    read_excel_multi_sheet_chunked,
)
from shared.intake_utils import SUBTOTAL_ROWS_REPORTED
from shared.monetary import BALANCE_TOLERANCE, quantize_monetary
from shared.parse_concurrency import limit_parse_concurrency
from shared.row_limits import TRIAL_BALANCE, max_rows_for
from shared.upload_pipeline import enforce_tb_row_cap


@dataclasses.dataclass(frozen=True)
class TBSettings:
    """What one trial balance analysis was run with, as its methodology record states it (Sprint 1107)."""

    materiality_threshold: float = 0.0
    materiality_origin: str = "None set"
    selected_sheets: int = 1
    column_mapping: str = "Detected from the file"
    account_type_overrides: int = 0


def _methodology_record(
    result: dict[str, Any],
    materiality_threshold: float,
    materiality_origin: Optional[str],
    column_mapping: Optional[dict[str, str]],
    account_type_overrides: Optional[dict[str, str]],
) -> dict[str, Any]:
    """The record of the finished analysis. ``materiality_origin``: an ``ORIGIN_LABELS`` key or None."""
    from shared.materiality_resolver import ORIGIN_LABELS
    from shared.methodology_record import build_methodology_record
    from shared.methodology_specs import SPECS  # the specs read the engine's constants
    from shared.methodology_trial_balance import step_results

    defaults = TBSettings()
    origin = materiality_origin or ("entered" if materiality_threshold > 0 else "none")
    settings = TBSettings(
        materiality_threshold=float(materiality_threshold),
        materiality_origin=ORIGIN_LABELS.get(origin, defaults.materiality_origin),
        selected_sheets=result.get("sheet_count") or 1,
        column_mapping="Set by the user" if column_mapping else defaults.column_mapping,
        account_type_overrides=len(account_type_overrides or {}),
    )
    return build_methodology_record(SPECS["trial_balance"], settings, step_results(result)).to_dict()


def _classification_not_run(reason: str) -> dict[str, Any]:
    """The classification quality of an analysis that did not check it: no score and no issue count."""
    return {
        "issues": [],
        "quality_score": None,
        "issue_counts": {},
        "total_issues": None,
        "skipped": True,
        "skip_reason": reason,
    }


def _out_of_balance_entry(balanced: Any, difference: Any) -> tuple[Optional[dict[str, Any]], Decimal]:
    """The exception row for a trial balance that does not reconcile, and the absolute difference.

    One definition for the single-sheet and the combined-sheet analysis. ``(None, 0)`` when it balances.
    """
    if balanced is not False:
        return None, Decimal(0)
    try:
        amount = abs(Decimal(str(difference)))
    except (ValueError, InvalidOperation):
        return None, Decimal(0)
    if amount == 0:
        return None, Decimal(0)
    return {
        "account": "Trial Balance — Overall",
        "type": "structural",
        "issue": (
            f"Trial balance is out of balance by ${amount:,.2f}. "
            f"Total debits do not equal total credits; all downstream "
            f"diagnostic results are unreliable until this is corrected."
        ),
        "amount": float(amount),
        # Every field AbnormalBalanceResponse requires. Without them every
        # out-of-balance trial balance failed response validation and
        # /audit/trial-balance answered 500 (Sprint 667 → 2026-11-25).
        "debit": 0.0,
        "credit": 0.0,
        "category": "unknown",
        "matched_keywords": [],
        "requires_review": True,
        "suggestions": [],
        "materiality": "material",
        "anomaly_type": "tb_out_of_balance",
        "severity": "high",
        "confidence": 1.0,
    }, amount


@limit_parse_concurrency  # Sprint 897 (O-2): bounded concurrent parses per process
def audit_trial_balance_streaming(
    file_bytes: bytes,
    filename: str,
    materiality_threshold: float = 0.0,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    account_type_overrides: Optional[dict[str, str]] = None,
    column_mapping: Optional[dict[str, str]] = None,
    materiality_origin: Optional[str] = None,
) -> dict[str, Any]:
    """Perform a complete streaming audit of a trial balance file."""
    log_secure_operation("streaming_audit_start", f"Starting streaming audit: {filename}")

    # Create classifier with any user overrides (Zero-Storage: session-only)
    classifier = create_classifier(account_type_overrides)
    if account_type_overrides:
        log_secure_operation(
            "classifier_overrides", f"Using {len(account_type_overrides)} user-provided account type overrides"
        )

    # Parse column mapping if provided (Day 9.2 - Zero-Storage: session-only)
    parsed_column_mapping: Optional[ColumnMapping] = None
    if column_mapping:
        parsed_column_mapping = ColumnMapping.from_dict(column_mapping)
        log_secure_operation("column_mapping_override", f"Using user-provided column mapping: {column_mapping}")

    auditor = StreamingAuditor(
        materiality_threshold=materiality_threshold,
        chunk_size=chunk_size,
        progress_callback=progress_callback,
        classifier=classifier,
        column_mapping=parsed_column_mapping,
    )

    try:
        # ── Stage 1: Ingestion ───────────────────────────────────────
        rows_read = 0
        for chunk, rows_processed in process_tb_chunked(file_bytes, filename, chunk_size):
            rows_read += len(chunk)
            enforce_tb_row_cap(rows_read)  # Sprint 974
            auditor.process_chunk(chunk, rows_processed)
            del chunk
        # Sprint 883: decide the totals row now the whole file is known.
        auditor.finish_ingestion()

        # ── Sprint 666 Issue 5 (BLOCKING): Block silent success ──
        # Fail the pipeline explicitly when ingestion produced no rows OR
        # when the required debit/credit columns were never identified.
        # Without this guard, process_chunk's early-return on missing
        # columns silently produced a "balanced / low risk / no exceptions"
        # report on files like tb_no_headers.csv where row 1 was inferred
        # as the header and column detection then failed. That is the
        # exact failure mode the CEO remediation brief classified as
        # BLOCKING. A downstream consumer can key off `analysis_failed`
        # or `failure_reason` to display the failure notice.
        # Sprint 917 (MP-14): every amount read as zero — almost always a number
        # format the reader does not understand (e.g. 1.234,50) — is refused, not
        # reported as a "balanced" trial balance of zeros.
        all_amounts_zero = (
            auditor.total_rows > 0
            and auditor.debit_col is not None
            and auditor.credit_col is not None
            and all(b["debit"] == 0 and b["credit"] == 0 for b in auditor.account_balances.values())
        )
        if all_amounts_zero:
            failure_reason = "all_amounts_zero"
            message = (
                "ANALYSIS COULD NOT BE COMPLETED — Every debit and credit amount in the file read as "
                "zero. Check the number format: amounts must use a period for decimals and an optional "
                "comma for thousands (1,234.50). Amounts written as 1.234,50 are not read. Correct the "
                "file, then resubmit."
            )
        if all_amounts_zero or auditor.total_rows == 0 or auditor.debit_col is None or auditor.credit_col is None:
            # Sprint 829: process_chunk returns before counting rows when the
            # columns are not found, so total_rows is 0 then too — a file of
            # rows with a single Net column was told it contained no data.
            # Rows were read but the columns were missing: say that.
            if all_amounts_zero:
                pass  # reason and message set above
            elif auditor.total_rows == 0 and not (
                rows_read and (auditor.debit_col is None or auditor.credit_col is None)
            ):
                failure_reason = "zero_rows_ingested"
                message = (
                    "ANALYSIS COULD NOT BE COMPLETED — No data was successfully "
                    "ingested from the submitted file. Please verify that the file "
                    "contains valid data and correctly formatted headers, then "
                    "resubmit."
                )
            else:
                failure_reason = "columns_not_detected"
                message = (
                    "ANALYSIS COULD NOT BE COMPLETED — The required Debit and "
                    "Credit columns could not be identified in the submitted file. "
                    "Please verify the file has a header row containing 'Account', "
                    "'Debit', and 'Credit' columns, then resubmit."
                )
            log_secure_operation("streaming_audit_failed", f"{failure_reason}: {filename}")
            # Return shape must satisfy TrialBalanceResponse schema so the
            # FastAPI route can serialize it. The `analysis_failed` flag is
            # how downstream consumers (frontend, exports, memo generators)
            # detect that the rest of the payload contains safe-default
            # fabrications rather than real analysis data — they MUST check
            # this flag before using any other field.
            return {
                "status": "failed",
                "analysis_failed": True,
                "failure_reason": failure_reason,
                "error_message": message,
                "filename": filename,
                "balanced": False,
                "total_debits": "0.00",
                "total_credits": "0.00",
                "difference": "0.00",
                "row_count": auditor.total_rows,
                "totals_rows_excluded": auditor.totals_rows_excluded,
                "timestamp": datetime.now(UTC).isoformat(),
                "message": message,
                # Empty analysis collections
                "abnormal_balances": [],
                "material_count": 0,
                "immaterial_count": 0,
                "informational_count": 0,
                "has_risk_alerts": False,
                "materiality_threshold": materiality_threshold,
                "classification_summary": {},
                "risk_summary": {
                    "total_anomalies": 0,
                    "high_severity": 0,
                    "medium_severity": 0,
                    "low_severity": 0,
                    "anomaly_types": {},
                    "risk_score": None,
                    "risk_tier": "not_applicable",
                    "risk_factors": [],
                    "coverage_pct": 0.0,
                },
                "classification_quality": _classification_not_run("Not run: the analysis could not be completed."),
                "column_detection": (
                    auditor.get_column_detection().to_dict() if auditor.get_column_detection() else None
                ),
                "analytics": {},
                "category_totals": {},
                "balance_sheet_validation": {
                    "is_balanced": False,
                    "status": "balanced",
                    "total_assets": "0.00",
                    "total_liabilities": "0.00",
                    "total_equity": "0.00",
                    "liabilities_plus_equity": "0.00",
                    "difference": "0.00",
                    "abs_difference": "0.00",
                    "severity": None,
                    "recommendation": ("Balance sheet validation not applicable — analysis could not be completed."),
                    "equation": "A = L + E",
                },
                "lead_sheet_grouping": {
                    "summaries": [],
                    "total_debits": 0.0,
                    "total_credits": 0.0,
                    "unclassified_count": 0,
                },
                "materiality_source": "none",
            }

        # ── Stage 2: Classification + Balance Check ──────────────────
        result = auditor.get_balance_result()
        account_classifications = auditor.get_classified_accounts()

        # ── Stage 3: Anomaly Detection ───────────────────────────────
        abnormal_balances = auditor.get_abnormal_balances()
        suspense_accounts = auditor.detect_suspense_accounts()
        concentration_risks = auditor.detect_concentration_risk()
        rounding_anomalies = auditor.detect_rounding_anomalies()
        related_party = auditor.detect_related_party_accounts()
        intercompany = auditor.detect_intercompany_imbalances()
        equity_signals = auditor.detect_equity_signals()
        revenue_concentration = auditor.detect_revenue_concentration()
        expense_concentration = auditor.detect_expense_concentration()

        abnormal_balances = _merge_anomalies(
            abnormal_balances,
            suspense_accounts,
            concentration_risks,
            rounding_anomalies,
            related_party=related_party,
            intercompany=intercompany,
            equity_signals=equity_signals,
            revenue_concentration=revenue_concentration,
            expense_concentration=expense_concentration,
        )

        # ── Sprint 667 Issue 3: TB Out-of-Balance as P1 Exception ────
        # The entry goes first so it renders as the first material exception; the companion
        # flag passed to compute_tb_diagnostic_score below produces a dominant +60 risk
        # factor, so the composite score always lands in the High tier.
        _oob_entry, _tb_imbalance_amount = _out_of_balance_entry(result.get("balanced"), result.get("difference", 0))
        _tb_out_of_balance = _oob_entry is not None
        if _oob_entry is not None:
            abnormal_balances = [_oob_entry, *abnormal_balances]

        # ── Stage 4: Risk Summary ────────────────────────────────────
        result["abnormal_balances"] = abnormal_balances
        result["materiality_threshold"] = materiality_threshold
        # Sprint 668 Issue 1: coverage_analysis findings (concentration risk)
        # are informational context, not structural anomalies. They are kept
        # in abnormal_balances so the report can render them in a dedicated
        # "Materiality Coverage Analysis" section, but they are excluded
        # from material_count, has_risk_alerts, and every scoring input
        # below. Without this split a perfectly clean TB scored elevated(42)
        # purely because four large-but-normal accounts (Sales, COGS, PP&E,
        # Long-Term Debt) tripped the concentration-risk thresholds.
        result["material_count"] = sum(
            1 for ab in abnormal_balances if ab.get("materiality") == "material" and not ab.get("coverage_analysis")
        )
        _informational_count = sum(1 for ab in abnormal_balances if ab.get("severity") == "informational")
        result["immaterial_count"] = sum(
            1
            for ab in abnormal_balances
            if ab.get("materiality") == "immaterial"
            and ab.get("severity") != "informational"
            and not ab.get("coverage_analysis")
        )
        result["informational_count"] = _informational_count
        result["coverage_finding_count"] = sum(1 for ab in abnormal_balances if ab.get("coverage_analysis"))
        result["has_risk_alerts"] = result["material_count"] > 0

        result["classification_summary"] = auditor.get_classification_summary()
        result["risk_summary"] = build_risk_summary(abnormal_balances)

        # Sprint 526 Fix 5: Compute diagnostic score at analysis time
        from shared.tb_diagnostic_constants import compute_tb_diagnostic_score, get_diagnostic_tier

        anomaly_types = result["risk_summary"].get("anomaly_types", {})
        _has_suspense = anomaly_types.get("suspense_account", 0) > 0
        _has_credit_balance = any(
            ab.get("anomaly_type") in ("abnormal_balance", "natural_balance_violation")
            and (ab.get("type", "").lower() == "asset")
            for ab in abnormal_balances
        )
        _total_debits = Decimal(str(result.get("total_debits", 0)))
        # Coverage uses real structural material items only. The injected
        # tb_out_of_balance entry (Sprint 667) would saturate coverage and
        # skew the denominator. Coverage-analysis (concentration) entries
        # are excluded too — Sprint 668 Issue 1 — because flagging the
        # single largest revenue/expense/asset account on a balanced TB
        # is not a coverage signal, it's an arithmetic certainty.
        # Sprint 927: shared with the PDF so the two cannot disagree.
        _flagged_value, _coverage_pct = material_exception_coverage(abnormal_balances, _total_debits)

        # Same exclusion criteria for the scoring count and the abnormal_balances
        # list passed to compute_tb_diagnostic_score — keeps the +60 OOB factor
        # from being double-weighted and stops concentration findings from
        # being counted as structural exceptions (8pt each in the score model).
        _scoring_abnormals = [
            ab
            for ab in abnormal_balances
            if ab.get("anomaly_type") != "tb_out_of_balance" and not ab.get("coverage_analysis")
        ]
        _scoring_material_count = sum(1 for ab in _scoring_abnormals if ab.get("materiality") == "material")
        risk_score, risk_factors = compute_tb_diagnostic_score(
            _scoring_material_count,
            result["immaterial_count"],
            _coverage_pct,
            _has_suspense,
            _has_credit_balance,
            abnormal_balances=_scoring_abnormals,
            informational_count=result["informational_count"],
            tb_out_of_balance=_tb_out_of_balance,
            tb_imbalance_amount=_tb_imbalance_amount,
        )
        result["risk_summary"]["risk_score"] = risk_score
        result["risk_summary"]["risk_tier"] = get_diagnostic_tier(risk_score)
        result["risk_summary"]["risk_factors"] = [(name, pts) for name, pts in risk_factors]
        result["risk_summary"]["coverage_pct"] = float(Decimal(str(_coverage_pct)).quantize(Decimal("0.1")))

        # ── Supplementary analytics ──────────────────────────────────
        # Build canonical display-name-keyed structures (single pass over accounts).
        # Reused by population profile, all_accounts, result exports, and lead sheets.
        display_balances: dict[str, dict[str, Any]] = {}
        display_classifications: dict[str, str] = {}
        display_subtypes: dict[str, str] = {}
        subtype_source = auditor.provided_account_subtypes or auditor.provided_account_types
        type_supplied: set[str] = set()
        for acct_key in auditor.account_balances:
            display = auditor._display_name(acct_key)
            display_balances[display] = auditor.account_balances[acct_key]
            display_classifications[display] = account_classifications.get(acct_key, "unknown")
            display_subtypes[display] = subtype_source.get(acct_key, "")
            # Only a type the file supplied *and* we could read counts.
            if resolve_csv_type(auditor.provided_account_types.get(acct_key, ""))[0] is not None:
                type_supplied.add(display)

        # Classification Validator — Sprint 921: on the '{code} — {name}' labels, as
        # every other name-reading engine since Sprint 916. On an Account Number +
        # Account Name file the bare codes left CV-5 (inconsistent naming) with no
        # names to compare; one-column files are unchanged (label == key).
        cv_result = run_classification_validation(display_balances, display_classifications)
        result["classification_quality"] = cv_result.to_dict()

        # Population Profile
        from population_profile_engine import compute_population_profile

        pop_profile = compute_population_profile(
            display_balances,
            display_classifications,
            missing_names=auditor.missing_names_count,
            missing_balances=auditor.missing_balances_count,
        )
        result["population_profile"] = pop_profile.to_dict()

        # Surface population profile data quality to top-level (BUG-006)
        if "data_quality" in result["population_profile"]:
            result["data_quality"] = result["population_profile"]["data_quality"]

        # Sprint 670 Issue 10: Populate the Unrecognized Account Types
        # counter in data_quality from the classification validator output.
        # The PDF Data Intake Summary used to read `unrecognized_types`
        # from data_quality with a default of 0 — and nothing populated
        # it, so the counter always read 0 and contradicted the actual
        # detection results. Now we derive it from cv_result, which has
        # already classified every account.
        cv_dict = result.get("classification_quality") or {}
        unrecognized_count = sum(1 for issue in cv_dict.get("issues", []) if issue.get("issue_type") == "unclassified")
        if isinstance(result.get("data_quality"), dict):
            result["data_quality"]["unrecognized_types"] = unrecognized_count
            # Sprint 917 (MP-11): a summary totals row left out of the analysis is reported
            # (the top-level counter is not part of the response model).
            result["data_quality"]["totals_rows_excluded"] = auditor.totals_rows_excluded
            result["data_quality"]["totals_row_labels"] = list(auditor.totals_row_labels)
            # Sprint 943 (evaluation c21): subtotal rows equal to the detail rows above them,
            # left out of every total; named with their amounts.
            result["data_quality"]["subtotal_rows_excluded"] = auditor.subtotal_rows_excluded
            result["data_quality"]["subtotal_rows"] = list(auditor.subtotal_rows)
            # Sprint 927: rows whose account cell is blank (BUG-006 count), for the
            # PDF Data Intake Summary, which printed a default 0 for every file.
            result["data_quality"]["null_account_codes"] = auditor.missing_names_count
            # Sprint 937 (evaluation P2-12): one number used for accounts of different names.
            # They are analysed as separate accounts ("1000 (2)"); counted only when names exist.
            if auditor.account_name_col:
                duplicates = auditor.duplicate_account_codes
                result["data_quality"]["duplicate_accounts"] = len(duplicates)
                result["data_quality"]["duplicate_account_codes"] = duplicates

        # Sprint 916: the four name-keyword engines below (expense sub-category,
        # liability type, lease, cut-off) read the account label. With a code
        # column the auditor keys on the bare code, so they get the
        # "{code} — {name}" display-keyed structures built above (identical to
        # the auditor's keys when the file has one account column).

        # Expense Category Analytical Procedures
        from expense_category_engine import compute_expense_categories

        category_totals_pre = auditor.get_category_totals(account_classifications)
        expense_analytics = compute_expense_categories(
            display_balances,
            display_classifications,
            category_totals_pre.total_revenue,
            materiality_threshold,
        )
        result["expense_category_analytics"] = expense_analytics.to_dict()

        # Accrual Completeness Estimator
        from accrual_completeness_engine import compute_accrual_completeness

        accrual_report = compute_accrual_completeness(
            display_balances,
            display_classifications,
        )
        result["accrual_completeness"] = accrual_report.to_dict()

        # Lease Account Diagnostic
        from lease_diagnostic_engine import compute_lease_diagnostic

        lease_report = compute_lease_diagnostic(
            display_balances,
            display_classifications,
            materiality_threshold=materiality_threshold,
        )
        result["lease_diagnostic"] = lease_report.to_dict()

        # Cutoff Risk Indicator
        from cutoff_risk_engine import compute_cutoff_risk

        cutoff_report = compute_cutoff_risk(
            display_balances,
            display_classifications,
            materiality_threshold=materiality_threshold,
        )
        result["cutoff_risk"] = cutoff_report.to_dict()

        # Going Concern Indicator Profile
        from going_concern_engine import compute_going_concern_profile

        gc_totals = category_totals_pre
        # Sprint 931 (P1-1): the totals leave out unclassified accounts; the
        # engine withholds the indicators when those exceed materiality.
        excluded_accounts = summarize_unclassified(auditor.account_balances, account_classifications)
        # Sprint 933 (CEO decision 2026-12-11): debt with no term in its name is non-current; say so —
        # in the ratios (below) and in the going-concern working-capital indicator (Sprint 936).
        unlabeled_debt = auditor.get_unlabeled_debt(account_classifications)
        debt_basis_note = debt_basis_disclosure(unlabeled_debt)
        gc_report = compute_going_concern_profile(
            total_assets=gc_totals.total_assets,
            total_liabilities=gc_totals.total_liabilities,
            # Sprint 832: the leverage and net-liability indicators use the same
            # effective equity (equity accounts + unclosed current-period
            # earnings) as the ratio engine's debt-to-equity.
            total_equity=effective_equity(gc_totals),
            current_assets=gc_totals.current_assets,
            current_liabilities=gc_totals.current_liabilities,
            total_revenue=gc_totals.total_revenue,
            total_expenses=gc_totals.total_expenses,
            materiality_threshold=materiality_threshold,
            unclassified_count=excluded_accounts["count"],
            unclassified_abs_balance=excluded_accounts["total_abs_balance"],
            current_basis_note=debt_basis_note or "",
        )
        result["going_concern"] = gc_report.to_dict()

        # Column detection info
        col_detection = auditor.get_column_detection()
        if col_detection:
            result["column_detection"] = col_detection.to_dict()
        else:
            result["column_detection"] = None

        # Category totals and analytics (reuse cached totals from earlier)
        category_totals = category_totals_pre
        analytics = calculate_analytics(category_totals, previous_totals=None)
        analytics["excluded_accounts"] = excluded_accounts
        analytics["unlabeled_debt"] = unlabeled_debt
        analytics["debt_basis_note"] = debt_basis_note
        result["analytics"] = analytics
        result["category_totals"] = category_totals.to_dict()

        # Balance sheet validation
        balance_sheet_validation = auditor.validate_balance_sheet(category_totals)
        result["balance_sheet_validation"] = balance_sheet_validation

        if not balance_sheet_validation["is_balanced"]:
            result["risk_summary"]["anomaly_types"]["balance_sheet_imbalance"] = 1
            bs_severity = balance_sheet_validation["severity"]
            if bs_severity == "high":
                result["risk_summary"]["high_severity"] += 1
            elif bs_severity == "medium":
                result["risk_summary"]["medium_severity"] += 1
            elif bs_severity == "low":
                result["risk_summary"]["low_severity"] += 1
            result["risk_summary"]["total_anomalies"] += 1

        # Full parsed account list (derived from canonical display structures)
        all_accounts_list = [
            {
                "account": acct,
                "debit": bals["debit"],
                "credit": bals["credit"],
                "type": display_classifications.get(acct, "unknown"),
                "type_supplied": acct in type_supplied,
            }
            for acct, bals in display_balances.items()
        ]
        result["all_accounts"] = all_accounts_list
        result["account_balances"] = display_balances
        # Sprint 890 (15D): currency codes per account, when the file has a currency column.
        if auditor.provided_account_currencies:
            result["account_currencies"] = {
                auditor._display_name(k): sorted(v) for k, v in auditor.provided_account_currencies.items()
            }
        result["classified_accounts"] = display_classifications
        result["account_subtypes"] = display_subtypes

        # Lead sheet grouping
        from lead_sheet_mapping import group_by_lead_sheet, lead_sheet_grouping_to_dict

        lead_sheet_result = group_by_lead_sheet(
            # Sprint 938 (evaluation P2-9): the statements follow this analysis's classification.
            all_accounts_list,
            follow_classifier=True,
            subtypes=display_subtypes,
        )
        result["lead_sheet_grouping"] = lead_sheet_grouping_to_dict(lead_sheet_result)
        result["methodology"] = _methodology_record(
            result, materiality_threshold, materiality_origin, column_mapping, account_type_overrides
        )

        log_secure_operation(
            "streaming_audit_complete",
            f"Audit complete. Rows: {result['row_count']}, Balanced: {result['balanced']}, "
            f"Material risks: {result['material_count']}, "
            f"BS Equation: {'✓' if balance_sheet_validation['is_balanced'] else '✗'}, "
            f"Column confidence: {col_detection.overall_confidence:.0%}"
            if col_detection
            else "N/A",
        )

        return result

    finally:
        auditor.clear()
        clear_memory()
        log_secure_operation("streaming_audit_cleanup", "Memory cleared")


def _multi_sheet_duplicate_codes(
    keys: AccountKeyState, key_sheets: dict[str, list[str]], names: dict[str, str]
) -> dict[str, Any]:
    """Sprint 944: Sprint 937's duplicate-number report for a multi-sheet audit, with sheet names.

    One number with one name on several sheets is the same account consolidated — not reported.
    One number with different names, on one sheet or across sheets, is reported; each name is
    analysed as its own account ("1000 (2)"), as on a single sheet, and lists the sheets it is on.
    """
    codes = {code: len(code_names) for code, code_names in keys.code_names.items() if len(code_names) > 1}
    sheets: dict[str, list[dict[str, Any]]] = {}
    for code in codes:
        entries = []
        for norm in keys.code_names[code]:
            key = keys.pair_keys[(code, norm)]
            entries.append({"account": key, "name": names.get(key, norm), "sheets": key_sheets.get(key, [])})
        sheets[code] = entries
    return {
        "duplicate_accounts": len(codes),
        "duplicate_account_codes": codes,
        "duplicate_account_sheets": sheets,
    }


@limit_parse_concurrency  # Sprint 897 (O-2)
def audit_trial_balance_multi_sheet(
    file_bytes: bytes,
    filename: str,
    selected_sheets: list[str],
    materiality_threshold: float = 0.0,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    account_type_overrides: Optional[dict[str, str]] = None,
    column_mapping: Optional[dict[str, str]] = None,
    materiality_origin: Optional[str] = None,
) -> dict[str, Any]:
    """Perform a multi-sheet consolidated audit, aggregating totals across selected sheets."""
    # Sprint 941: a Paciolus input template's Instructions and Example tabs are never
    # analysed, even if a client sends them as selected sheets.
    from shared.template_marker import drop_guide_sheets

    requested_sheets = list(selected_sheets)
    selected_sheets = drop_guide_sheets(file_bytes, requested_sheets)
    if requested_sheets and not selected_sheets:
        raise ValueError(
            "The selected sheets are the template's Instructions and Example tabs, which are not "
            "analysed. Select the sheet that holds your data."
        )
    log_secure_operation(
        "multi_sheet_audit_start", f"Starting multi-sheet audit: {filename} ({len(selected_sheets)} sheets)"
    )

    classifier = create_classifier(account_type_overrides)

    parsed_column_mapping: Optional[ColumnMapping] = None
    if column_mapping:
        parsed_column_mapping = ColumnMapping.from_dict(column_mapping)

    sheet_results: dict[str, dict[str, Any]] = {}
    consolidated_classification_summary: dict[str, int] = {}
    consolidated_debits = Decimal("0")
    consolidated_credits = Decimal("0")
    consolidated_rows = 0
    all_abnormal_balances: list[dict[str, Any]] = []
    sheet_column_detections: dict[str, dict[str, Any]] = {}
    column_order_warnings: list[str] = []
    first_sheet_columns: Optional[tuple[str, str, str]] = None
    consolidated_category_totals = CategoryTotals()
    consolidated_excluded: dict[str, Any] = {"count": 0, "total_abs_balance": 0.0}
    consolidated_unlabeled_debt: dict[str, Any] = {"count": 0, "total_balance": 0.0}
    consolidated_account_balances: dict[str, dict[str, Any]] = {}
    # Sprint 921: account names from each sheet's name column (code-keyed), so the
    # consolidated list, lead sheets and population profile read '{code} — {name}'.
    consolidated_account_names: dict[str, str] = {}
    consolidated_account_types: dict[str, str] = {}
    # Codex #430: supplied subtypes (else types), as each sheet's totals used them.
    consolidated_account_subtypes: dict[str, str] = {}
    consolidated_missing_names = 0
    consolidated_missing_balances = 0
    # Sprint 944: one key state for every sheet (same number + same name consolidates; another
    # name under a number gets its own suffixed account), the sheets each key is on, and whether
    # any sheet had an Account Name column (without one, duplicates cannot be told apart).
    account_keys = AccountKeyState()
    key_sheets: dict[str, list[str]] = {}
    names_checked = False
    # Sprint 943: totals and subtotal rows left out of each sheet, for the Data Intake Summary.
    consolidated_totals_rows_excluded = 0
    consolidated_subtotal_rows_excluded = 0
    consolidated_subtotal_rows: list[dict[str, str]] = []

    rows_read = 0  # Sprint 974: the cap counts every selected sheet
    # Pre-launch order 24 (11B): a legacy .xls is refused from its selected sheets' dimensions,
    # summed, before any of their rows is read; each sheet is then read bounded.
    tb_max_rows = max_rows_for(TRIAL_BALANCE)
    if filename.lower().endswith(".xls"):
        from shared.xls_reader import data_row_counts

        enforce_tb_row_cap(sum(data_row_counts(file_bytes, list(selected_sheets)).values()))
    try:
        for sheet_name in selected_sheets:
            log_secure_operation("multi_sheet_processing", f"Processing sheet: {sheet_name}")

            auditor = StreamingAuditor(
                materiality_threshold=materiality_threshold,
                chunk_size=chunk_size,
                progress_callback=progress_callback,
                classifier=classifier,
                column_mapping=parsed_column_mapping,
                account_keys=account_keys,
            )

            # Pre-launch order 20 (13C): each sheet is read with at most the rows the limit has
            # left + 1, and refused on that count (with the earlier sheets' rows) before any of
            # its rows is processed.
            rows_before_sheet = rows_read

            def _refuse_sheet(sheet_rows: int, before: int = rows_before_sheet) -> None:
                enforce_tb_row_cap(before + sheet_rows)

            for chunk, rows_processed, current_sheet in read_excel_multi_sheet_chunked(
                file_bytes,
                [sheet_name],
                chunk_size,
                max_rows=tb_max_rows - rows_before_sheet,
                refuse_rows=_refuse_sheet,
            ):
                rows_read += len(chunk)
                enforce_tb_row_cap(rows_read)
                auditor.process_chunk(chunk, rows_processed)
                del chunk
            auditor.finish_ingestion()  # Sprint 883: decide the sheet's totals row

            sheet_balance = auditor.get_balance_result()
            sheet_abnormals = auditor.get_abnormal_balances()
            # Sprint 890: TrialBalanceResponse requires classification_summary; the consolidated
            # result never had one, so every multi-sheet analysis failed response validation (500).
            for level, count in auditor.get_classification_summary().items():
                consolidated_classification_summary[level] = consolidated_classification_summary.get(level, 0) + count
            sheet_suspense = auditor.detect_suspense_accounts()
            sheet_concentration = auditor.detect_concentration_risk()
            sheet_rounding = auditor.detect_rounding_anomalies()
            sheet_related_party = auditor.detect_related_party_accounts()
            sheet_intercompany = auditor.detect_intercompany_imbalances()
            sheet_equity_signals = auditor.detect_equity_signals()
            sheet_revenue_conc = auditor.detect_revenue_concentration()
            sheet_expense_conc = auditor.detect_expense_concentration()

            sheet_abnormals = _merge_anomalies(
                sheet_abnormals,
                sheet_suspense,
                sheet_concentration,
                sheet_rounding,
                related_party=sheet_related_party,
                intercompany=sheet_intercompany,
                equity_signals=sheet_equity_signals,
                revenue_concentration=sheet_revenue_conc,
                expense_concentration=sheet_expense_conc,
            )

            for entry in sheet_abnormals:
                entry["sheet_name"] = sheet_name

            sheet_col_detection = auditor.get_column_detection()
            if sheet_col_detection:
                sheet_column_detections[sheet_name] = sheet_col_detection.to_dict()
                current_columns: tuple[str | None, str | None, str | None] = (
                    sheet_col_detection.account_column,
                    sheet_col_detection.debit_column,
                    sheet_col_detection.credit_column,
                )
                if first_sheet_columns is None:
                    first_sheet_columns = current_columns  # type: ignore[assignment]
                elif current_columns != first_sheet_columns:
                    warning = (
                        f"Sheet '{sheet_name}' has different column order: "
                        f"Account='{current_columns[0]}', Debit='{current_columns[1]}', Credit='{current_columns[2]}' "
                        f"(first sheet: Account='{first_sheet_columns[0]}', Debit='{first_sheet_columns[1]}', Credit='{first_sheet_columns[2]}')"
                    )
                    column_order_warnings.append(warning)
                    log_secure_operation("multi_sheet_column_mismatch", warning)

            sheet_results[sheet_name] = {
                "balanced": sheet_balance["balanced"],
                "total_debits": sheet_balance["total_debits"],
                "total_credits": sheet_balance["total_credits"],
                "difference": sheet_balance["difference"],
                "row_count": sheet_balance["row_count"],
                "abnormal_count": len(sheet_abnormals),
                "column_detection": sheet_column_detections.get(sheet_name),
            }

            consolidated_debits += Decimal(str(sheet_balance["total_debits"]))
            consolidated_credits += Decimal(str(sheet_balance["total_credits"]))
            consolidated_rows += sheet_balance["row_count"]
            all_abnormal_balances.extend(sheet_abnormals)

            sheet_classifications = auditor.get_classified_accounts()
            sheet_category_totals = auditor.get_category_totals(sheet_classifications)
            sheet_excluded = summarize_unclassified(auditor.account_balances, sheet_classifications)
            consolidated_excluded["count"] += sheet_excluded["count"]
            consolidated_excluded["total_abs_balance"] += sheet_excluded["total_abs_balance"]
            sheet_debt = auditor.get_unlabeled_debt(sheet_classifications)
            consolidated_unlabeled_debt["count"] += sheet_debt["count"]
            consolidated_unlabeled_debt["total_balance"] += sheet_debt["total_balance"]
            # Sprint 930: every total, by field — the hand-written list omitted
            # accounts_receivable and accounts_payable, so a multi-sheet workbook
            # reported AR and AP as $0 and DSO / DPO as "no receivables".
            for total_field in dataclasses.fields(consolidated_category_totals):
                setattr(
                    consolidated_category_totals,
                    total_field.name,
                    getattr(consolidated_category_totals, total_field.name)
                    + getattr(sheet_category_totals, total_field.name),
                )

            names_checked = names_checked or bool(auditor.account_name_col)
            for acct, bals in auditor.account_balances.items():
                key_sheets.setdefault(acct, []).append(sheet_name)
                if acct not in consolidated_account_balances:
                    consolidated_account_balances[acct] = {"debit": Decimal("0"), "credit": Decimal("0")}
                consolidated_account_balances[acct]["debit"] += bals["debit"]
                consolidated_account_balances[acct]["credit"] += bals["credit"]
            consolidated_account_names.update(auditor.provided_account_names)
            consolidated_account_types.update(auditor.provided_account_types)
            consolidated_account_subtypes.update(auditor.provided_account_subtypes or auditor.provided_account_types)

            consolidated_missing_names += auditor.missing_names_count
            consolidated_missing_balances += auditor.missing_balances_count
            consolidated_totals_rows_excluded += auditor.totals_rows_excluded
            consolidated_subtotal_rows_excluded += auditor.subtotal_rows_excluded
            consolidated_subtotal_rows.extend({**entry, "sheet": sheet_name} for entry in auditor.subtotal_rows)
            auditor.clear()

        # Consolidated balance check
        consolidated_difference = consolidated_debits - consolidated_credits
        is_consolidated_balanced = abs(consolidated_difference) < BALANCE_TOLERANCE

        # An out-of-balance total is the first exception, as on a single sheet.
        ms_oob_entry, ms_imbalance_amount = _out_of_balance_entry(
            is_consolidated_balanced, quantize_monetary(consolidated_difference)
        )
        if ms_oob_entry is not None:
            all_abnormal_balances = [ms_oob_entry, *all_abnormal_balances]

        # Sprint 927: the single-sheet split (Sprint 668) — coverage rows are not
        # anomalies and are left out of every count and the score.
        ms_findings = structural_findings(all_abnormal_balances)
        material_count = sum(1 for ab in ms_findings if ab.get("materiality") == "material")
        ms_informational_count = sum(1 for ab in ms_findings if ab.get("severity") == "informational")
        immaterial_count = len(ms_findings) - material_count - ms_informational_count

        risk_summary = build_risk_summary(all_abnormal_balances)

        # Diagnostic score
        from shared.tb_diagnostic_constants import compute_tb_diagnostic_score, get_diagnostic_tier

        ms_anomaly_types = risk_summary.get("anomaly_types", {})
        ms_has_suspense = ms_anomaly_types.get("suspense_account", 0) > 0
        ms_has_credit_balance = any(
            ab.get("anomaly_type") in ("abnormal_balance", "natural_balance_violation")
            and (ab.get("type", "").lower() == "asset")
            for ab in all_abnormal_balances
        )
        _ms_flagged_value, ms_coverage_pct = material_exception_coverage(all_abnormal_balances, consolidated_debits)

        # The +60 factor scores the out-of-balance entry, so it is not counted as an exception too.
        ms_scoring_findings = [ab for ab in ms_findings if ab is not ms_oob_entry]
        ms_risk_score, ms_risk_factors = compute_tb_diagnostic_score(
            sum(1 for ab in ms_scoring_findings if ab.get("materiality") == "material"),
            immaterial_count,
            ms_coverage_pct,
            ms_has_suspense,
            ms_has_credit_balance,
            abnormal_balances=ms_scoring_findings,
            informational_count=ms_informational_count,
            tb_out_of_balance=ms_oob_entry is not None,
            tb_imbalance_amount=ms_imbalance_amount,
        )
        risk_summary["risk_score"] = ms_risk_score
        risk_summary["risk_tier"] = get_diagnostic_tier(ms_risk_score)
        risk_summary["risk_factors"] = [(name, pts) for name, pts in ms_risk_factors]
        risk_summary["coverage_pct"] = float(Decimal(str(ms_coverage_pct)).quantize(Decimal("0.1")))

        first_sheet_name = selected_sheets[0] if selected_sheets else None
        primary_col_detection = sheet_column_detections.get(first_sheet_name) if first_sheet_name else None

        result = {
            "status": "success",
            "balanced": is_consolidated_balanced,
            "total_debits": str(quantize_monetary(consolidated_debits)),
            "total_credits": str(quantize_monetary(consolidated_credits)),
            "difference": str(quantize_monetary(consolidated_difference)),
            "row_count": consolidated_rows,
            "timestamp": datetime.now(UTC).isoformat(),
            "message": "Consolidated trial balance is balanced"
            if is_consolidated_balanced
            else "Consolidated trial balance is OUT OF BALANCE",
            "is_consolidated": True,
            "sheet_count": len(selected_sheets),
            "selected_sheets": selected_sheets,
            "sheet_results": sheet_results,
            "abnormal_balances": all_abnormal_balances,
            "materiality_threshold": materiality_threshold,
            "material_count": material_count,
            "immaterial_count": immaterial_count,
            "informational_count": ms_informational_count,
            "has_risk_alerts": material_count > 0,
            "risk_summary": risk_summary,
            "column_detection": primary_col_detection,
            "sheet_column_detections": sheet_column_detections,
            "column_order_warnings": column_order_warnings,
            "has_column_order_mismatch": len(column_order_warnings) > 0,
            "classification_summary": consolidated_classification_summary,
        }

        # Analytics
        analytics = calculate_analytics(consolidated_category_totals, previous_totals=None)
        consolidated_excluded["total_abs_balance"] = round(consolidated_excluded["total_abs_balance"], 2)
        analytics["excluded_accounts"] = consolidated_excluded
        consolidated_unlabeled_debt["total_balance"] = round(consolidated_unlabeled_debt["total_balance"], 2)
        analytics["unlabeled_debt"] = consolidated_unlabeled_debt
        analytics["debt_basis_note"] = debt_basis_disclosure(consolidated_unlabeled_debt)
        result["analytics"] = analytics
        result["category_totals"] = consolidated_category_totals.to_dict()

        # Balance sheet validation
        balance_sheet_validation = validate_balance_sheet_equation(consolidated_category_totals)
        result["balance_sheet_validation"] = balance_sheet_validation

        if not balance_sheet_validation["is_balanced"]:
            bs_risk: dict = result["risk_summary"]  # type: ignore[assignment]
            bs_risk["anomaly_types"]["balance_sheet_imbalance"] = 1
            bs_severity = balance_sheet_validation["severity"]
            if bs_severity == "high":
                bs_risk["high_severity"] += 1
            elif bs_severity == "medium":
                bs_risk["medium_severity"] += 1
            elif bs_severity == "low":
                bs_risk["low_severity"] += 1
            bs_risk["total_anomalies"] += 1

        # Sprint 921: consolidate on the account code (as before), label and classify
        # on '{code} — {name}' — the single-sheet path's display keys. Bare codes
        # classified "1000" instead of "1000 — Cash" and showed no names.
        # A supplied Account Type column wins over the name heuristic, as on each sheet
        # (resolve_category) — otherwise the profile could disagree with the category totals.
        classifier_instance = create_classifier(account_type_overrides)
        consolidated_display_balances: dict[str, dict[str, Decimal]] = {}
        consolidated_classifications: dict[str, str] = {}
        for acct, bals in consolidated_account_balances.items():
            display = build_display_name(acct, consolidated_account_names)
            consolidated_display_balances[display] = bals
            consolidated_classifications[display] = resolve_category(
                acct,
                bals["debit"] - bals["credit"],
                consolidated_account_types,
                consolidated_account_names,
                classifier_instance,
            ).value

        # Population Profile
        from population_profile_engine import compute_population_profile

        pop_profile = compute_population_profile(
            consolidated_display_balances,
            consolidated_classifications,
            missing_names=consolidated_missing_names,
            missing_balances=consolidated_missing_balances,
        )
        result["population_profile"] = pop_profile.to_dict()

        # Surface population profile data quality to top-level (BUG-006)
        if "data_quality" in result["population_profile"]:
            result["data_quality"] = result["population_profile"]["data_quality"]
        # Sprint 944: duplicate account numbers, as single-sheet (Sprint 937), with sheet names.
        ms_data_quality = result.get("data_quality")
        if names_checked and isinstance(ms_data_quality, dict):
            ms_data_quality.update(_multi_sheet_duplicate_codes(account_keys, key_sheets, consolidated_account_names))
        if isinstance(result.get("data_quality"), dict):
            result["data_quality"]["totals_rows_excluded"] = consolidated_totals_rows_excluded
            result["data_quality"]["subtotal_rows_excluded"] = consolidated_subtotal_rows_excluded
            result["data_quality"]["subtotal_rows"] = consolidated_subtotal_rows[:SUBTOTAL_ROWS_REPORTED]

        # The validator reads one sheet's chart of accounts. The record gives the same reason.
        from shared.methodology_trial_balance import COMBINED_SHEETS

        result["classification_quality"] = _classification_not_run(COMBINED_SHEETS)

        # Full parsed account list (Sprint 921: display labels + classifications above)
        all_accounts_list = []
        for acct_name, bals in consolidated_display_balances.items():
            all_accounts_list.append(
                {
                    "account": acct_name,
                    "debit": bals["debit"],
                    "credit": bals["credit"],
                    "type": consolidated_classifications[acct_name],
                }
            )
        result["all_accounts"] = all_accounts_list

        # Sprint 890 (15D): lead sheets are grouped here, as in the single-sheet engine; the
        # route's post-processor no longer groups them a second time.
        from lead_sheet_mapping import group_by_lead_sheet, lead_sheet_grouping_to_dict

        result["lead_sheet_grouping"] = lead_sheet_grouping_to_dict(
            group_by_lead_sheet(  # Sprint 938; Codex #430: the supplied subtypes too
                all_accounts_list,
                follow_classifier=True,
                subtypes={
                    build_display_name(acct, consolidated_account_names): sub
                    for acct, sub in consolidated_account_subtypes.items()
                },
            )
        )
        result["methodology"] = _methodology_record(
            result, materiality_threshold, materiality_origin, column_mapping, account_type_overrides
        )

        log_secure_operation(
            "multi_sheet_audit_complete",
            f"Consolidated audit complete. {len(selected_sheets)} sheets, "
            f"{consolidated_rows} total rows, Balanced: {is_consolidated_balanced}, "
            f"BS Equation: {'✓' if balance_sheet_validation['is_balanced'] else '✗'}, "
            f"Column mismatches: {len(column_order_warnings)}",
        )

        return result

    finally:
        clear_memory()
        log_secure_operation("multi_sheet_audit_cleanup", "Memory cleared")
