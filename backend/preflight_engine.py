"""
Paciolus — Data Quality Pre-Flight Engine
Sprint 283: Phase XXXVIII
Sprint 510: Balance check, score breakdown, affected items, tests_affected

Lightweight data quality assessment that runs on a Trial Balance file
BEFORE the full TB diagnostic. Gives users immediate feedback on column
detection, null values, duplicates, encoding issues, and sign conventions.

Pure-Python engine (no Pandas). Takes parsed data from parse_uploaded_file().
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from account_classifier import AccountClassifier
from classification_rules import AccountCategory
from column_detector import (
    ColumnDetectionResult,
    account_display_name,
    detect_columns,
)
from shared.intake_utils import (
    IntakeSummary,
    detect_subtotal_rows,
    detect_totals_row,
    subtotal_id_columns,
    subtotal_row_label,
)
from shared.parsing_helpers import InvalidAmountError, parse_amount, safe_decimal
from shared.plurals import counted, pick

# ═══════════════════════════════════════════════════════════════
# Dataclasses
# ═══════════════════════════════════════════════════════════════


@dataclass
class ColumnQuality:
    """Detection confidence for a single column role.

    Sprint 668 Issue 6: ``status`` now distinguishes ``inferred`` (the
    role was filled by content-based fallback, not a header match) from
    ``found`` (matched a recognised header) and ``missing`` (no candidate
    at all). The legacy "low_confidence" value remains for moderate
    matches between the two extremes. Sprint 668 Issue 8: ``downstream_use``
    is the user-facing description of how the column is consumed.
    """

    role: str  # "account", "debit", "credit", or auxiliary role hint
    detected_name: str | None
    confidence: float
    status: str  # "found" | "inferred" | "low_confidence" | "missing"
    downstream_use: str = ""  # Sprint 668 Issue 8: stated downstream use


@dataclass
class DuplicateEntry:
    """A group of duplicate account codes."""

    account_code: str
    count: int


@dataclass
class EncodingAnomaly:
    """An account name with non-ASCII characters."""

    row_index: int
    value: str
    column: str


@dataclass
class MixedSignAccount:
    """An account with both positive and negative values in debit column."""

    account: str
    positive_count: int
    negative_count: int


@dataclass
class BalanceCheck:
    """Result of the TB debit/credit balance verification."""

    total_debits: float
    total_credits: float
    difference: float
    balanced: bool
    tolerance: float = 0.01
    skipped: bool = False  # Sprint 667: True when balance check was skipped (e.g. multi-column TB)


@dataclass
class ScoreComponent:
    """A single component of the readiness score breakdown."""

    component: str
    weight: float  # 0-1 (e.g. 0.25 for 25%)
    score: float  # 0-100
    contribution: float  # weight * score


@dataclass
class CategoryCompleteness:
    """Sprint 631: Balance-sheet-assertion completeness for the 5 GAAP categories.

    A TB that is missing any of the five categories will produce incomplete
    financial statement output downstream (a Balance Sheet with no equity
    row, an Income Statement with no revenue line, etc.). The secondary
    ``cogs_gap`` flag catches the common classification miss where Revenue
    has activity but COGS is zero — a signal that cost accounts exist but
    are mis-mapped, not absent.
    """

    asset_count: int
    liability_count: int
    equity_count: int
    revenue_count: int
    expense_count: int
    unknown_count: int
    missing_categories: list[str] = field(default_factory=list)
    revenue_total: float = 0.0
    cogs_total: float = 0.0
    cogs_gap: bool = False


@dataclass
class PreFlightIssue:
    """A single pre-flight quality issue."""

    category: str  # a key of DOWNSTREAM_IMPACT
    severity: str  # "high", "medium", "low"
    message: str
    affected_count: int
    remediation: str
    downstream_impact: str = ""
    affected_items: list[str] = field(default_factory=list)
    tests_affected: int = 0


@dataclass
class PreFlightReport:
    """Complete pre-flight quality assessment."""

    filename: str
    row_count: int
    column_count: int
    readiness_score: float  # 0-100
    readiness_label: str  # "Ready", "Review Recommended", "Issues Found"
    columns: list[ColumnQuality] = field(default_factory=list)
    issues: list[PreFlightIssue] = field(default_factory=list)
    duplicates: list[DuplicateEntry] = field(default_factory=list)
    encoding_anomalies: list[EncodingAnomaly] = field(default_factory=list)
    mixed_sign_accounts: list[MixedSignAccount] = field(default_factory=list)
    zero_balance_count: int = 0
    null_counts: dict[str, int] = field(default_factory=dict)
    balance_check: BalanceCheck | None = None
    score_breakdown: list[ScoreComponent] = field(default_factory=list)
    intake: IntakeSummary | None = None  # Sprint 666: row reconciliation + totals-row disposition
    category_completeness: CategoryCompleteness | None = None  # Sprint 631

    def to_dict(self) -> dict:
        """Convert to dictionary for API response."""
        result = {
            "filename": self.filename,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "readiness_score": round(self.readiness_score, 1),
            "readiness_label": self.readiness_label,
            "columns": [
                {
                    "role": c.role,
                    "detected_name": c.detected_name,
                    "confidence": round(c.confidence, 2),
                    "status": c.status,
                    "downstream_use": c.downstream_use,
                }
                for c in self.columns
            ],
            "issues": [
                {
                    "category": i.category,
                    "severity": i.severity,
                    "message": i.message,
                    "affected_count": i.affected_count,
                    "remediation": i.remediation,
                    "downstream_impact": i.downstream_impact,
                    "affected_items": i.affected_items[:10],
                    "affected_items_truncated": len(i.affected_items) > 10,
                    "affected_items_total": len(i.affected_items),
                    "tests_affected": i.tests_affected,
                }
                for i in self.issues
            ],
            "duplicates": [{"account_code": d.account_code, "count": d.count} for d in self.duplicates],
            "encoding_anomalies": [
                {"row_index": e.row_index, "value": e.value, "column": e.column}
                for e in self.encoding_anomalies[:20]  # Cap for response size
            ],
            "mixed_sign_accounts": [
                {"account": m.account, "positive_count": m.positive_count, "negative_count": m.negative_count}
                for m in self.mixed_sign_accounts
            ],
            "zero_balance_count": self.zero_balance_count,
            "null_counts": self.null_counts,
        }
        if self.balance_check is not None:
            result["balance_check"] = {
                "total_debits": self.balance_check.total_debits,
                "total_credits": self.balance_check.total_credits,
                "difference": self.balance_check.difference,
                "balanced": self.balance_check.balanced,
                "tolerance": self.balance_check.tolerance,
                "skipped": self.balance_check.skipped,
            }
        if self.score_breakdown:
            result["score_breakdown"] = [
                {
                    "component": sc.component,
                    "weight": sc.weight,
                    "score": round(sc.score, 1),
                    "contribution": round(sc.contribution, 1),
                }
                for sc in self.score_breakdown
            ]
        if self.intake is not None:
            result["intake"] = self.intake.to_dict()
        if self.category_completeness is not None:
            cc = self.category_completeness
            result["category_completeness"] = {
                "asset_count": cc.asset_count,
                "liability_count": cc.liability_count,
                "equity_count": cc.equity_count,
                "revenue_count": cc.revenue_count,
                "expense_count": cc.expense_count,
                "unknown_count": cc.unknown_count,
                "missing_categories": list(cc.missing_categories),
                "revenue_total": round(cc.revenue_total, 2),
                "cogs_total": round(cc.cogs_total, 2),
                "cogs_gap": cc.cogs_gap,
            }
        return result


# ═══════════════════════════════════════════════════════════════
# Downstream impact descriptions per issue category
# ═══════════════════════════════════════════════════════════════

DOWNSTREAM_IMPACT: dict[str, str] = {
    "column_detection": "All diagnostic tools depend on correct column mapping. Incorrect detection causes miscalculated balances, failed ratio analysis, and unreliable anomaly detection across every downstream report.",
    "null_values": "Missing values in critical columns produce incomplete trial balance totals, skewed ratio calculations, and may cause accounts to be silently excluded from testing tools.",
    "unreadable_amounts": "An amount that cannot be read counts as zero, so the totals, the balance check and every figure built on the account are wrong until it is corrected.",
    "duplicates": "Duplicate account codes inflate balance totals, distort ratio analysis, and may trigger false anomaly flags in JE Testing, AP Testing, and classification validators.",
    "encoding": "Non-ASCII characters can cause account matching failures in lead sheet mapping, classification rules, and cross-period comparisons (Multi-Period TB analysis).",
    "mixed_signs": "Inconsistent sign conventions produce incorrect debit/credit separation, unreliable balance sheet classification, and distorted abnormal balance detection.",
    "zero_balance": "Zero-balance rows add noise to statistical tests (Benford's Law, sampling), inflate account counts, and reduce the signal-to-noise ratio in anomaly detection.",
    "tb_balance": "An out-of-balance trial balance invalidates all downstream diagnostic results. Debit/credit totals must reconcile before any testing can proceed.",
    "category_completeness": "Missing GAAP categories produce incomplete financial statement output — a Balance Sheet without equity or an Income Statement without revenue. Downstream ratio analysis and lead sheets degrade silently when an entire category is absent.",
}

# Number of downstream tests affected per issue category
TESTS_AFFECTED_BY_CATEGORY: dict[str, int] = {
    "column_detection": 12,  # All tools depend on column mapping
    "null_values": 11,  # All amount-based tests
    "unreadable_amounts": 11,  # All amount-based tests
    "duplicates": 8,  # Ratio, Benford, JE, AP, classification, lead sheet, anomaly, sampling
    "encoding": 3,  # Lead sheet matching, classification, multi-period comparison
    "mixed_signs": 7,  # Balance sheet classification, abnormal balance, ratios, JE, AP, sampling, cash flow
    "zero_balance": 4,  # Benford, sampling, anomaly, population profile
    "tb_balance": 12,  # ALL tests — blocker
    "category_completeness": 6,  # Financial statements, ratios, lead sheets, cash flow, expense category, accrual
}


# ═══════════════════════════════════════════════════════════════
# Check weights for readiness score
# ═══════════════════════════════════════════════════════════════

_CHECK_WEIGHTS = {
    "tb_balance": 25,
    "column_detection": 20,
    "null_values": 13,
    "duplicates": 8,
    "encoding": 4,
    "mixed_signs": 13,
    "zero_balance": 7,
    "category_completeness": 10,  # Sprint 631
}

# Issues scored under another check's weight.
_SCORED_UNDER = {"unreadable_amounts": "null_values"}

# Severity deduction multipliers (fraction of weight)
_SEVERITY_MULTIPLIER = {
    "high": 1.0,
    "medium": 0.5,
    "low": 0.25,
}


# ═══════════════════════════════════════════════════════════════
# Non-ASCII detection pattern (compiled once)
# ═══════════════════════════════════════════════════════════════

_NON_ASCII_RE = re.compile(r"[^\x00-\x7F]")


# ═══════════════════════════════════════════════════════════════
# Main engine function
# ═══════════════════════════════════════════════════════════════


def run_preflight(
    column_names: list[str],
    rows: list[dict],
    filename: str,
    rows_submitted: int | None = None,
) -> PreFlightReport:
    """Run pre-flight data quality assessment.

    Args:
        column_names: Column headers from the parsed file.
        rows: List of row dicts from parse_uploaded_file().
        filename: Original filename for the report.
        rows_submitted: Raw file row count for reconciliation (Sprint 666).
            When the caller can determine the raw line count (e.g. for CSV,
            TSV, TXT), it should pass it so the Data Intake Summary can
            reconcile submitted vs accepted and surface any rows silently
            lost to pandas header inference. For parsers where raw row
            count is indeterminate (XLSX, PDF, DOCX, ODS), leave as None
            and reconciliation will treat the parsed row count as both
            submitted and accepted.

    Returns:
        PreFlightReport with all quality checks completed and an
        ``intake`` summary reconciling every raw row against its disposition.

    Sprint 666 behavior change:
        The totals row (summary row at the end of the TB with a blank
        account name and non-zero debit AND credit values) is now detected
        and excluded from every downstream check. Before this sprint the
        totals row contributed to the balance calculation, doubling the
        reported variance on out-of-balance TBs and producing a false
        null-value warning on clean TBs.
    """
    parsed_row_count = len(rows)
    col_count = len(column_names)
    issues: list[PreFlightIssue] = []
    columns_quality: list[ColumnQuality] = []

    # ── Check 1: Column detection confidence (weight 20%) ──
    detection = detect_columns(column_names)
    _check_column_detection(detection, columns_quality, issues)

    # Resolve column names for subsequent checks
    account_col = detection.account_column
    debit_col = detection.debit_column
    credit_col = detection.credit_column

    # ── Sprint 666 Issue 2: Totals row detection + exclusion ──
    # Applied before any data-dependent check so every downstream count
    # works against the real account rows only.
    intake_notes: list[str] = []
    excluded_count = 0
    original_positions: list[int] | None = None
    # Sprint 943 (evaluation c21): subtotal rows equal to the detail rows above them are
    # left out first (the streaming analysis applies the same rule), then the totals row.
    number_col = (
        account_col
        if account_col and detection.account_name_column and detection.account_name_column != account_col
        else None
    )
    detected_id_cols = (account_col, detection.account_name_column)
    subtotal_idxs = detect_subtotal_rows(
        rows, column_names, debit_col, credit_col, number_col, account_cols=detected_id_cols
    )
    if subtotal_idxs:
        id_cols = subtotal_id_columns(column_names, *detected_id_cols)
        for idx in subtotal_idxs:
            label = subtotal_row_label(rows[idx], id_cols) or "Subtotal"
            intake_notes.append(
                f'Row {idx + 2} ("{label}") restates the sum of the detail rows above it (a subtotal) '
                f"and has been excluded from analysis."
            )
        dropped = set(subtotal_idxs)
        original_positions = [i for i in range(len(rows)) if i not in dropped]
        rows = [rows[i] for i in original_positions]
        excluded_count += len(subtotal_idxs)
    totals_idx = detect_totals_row(rows, column_names, debit_col, credit_col)
    if totals_idx is not None:
        # 1-based position for user-facing notes; parsed_row_count does not
        # count the CSV header line, so idx 40 → "row 41" in the file.
        file_idx = original_positions[totals_idx] if original_positions else totals_idx
        intake_notes.append(
            f"Row {file_idx + 2} appears to be a summary totals row "
            f"(blank account name with non-zero debit and credit) and has been "
            f"excluded from analysis."
        )
        rows = rows[:totals_idx] + rows[totals_idx + 1 :]
        excluded_count += 1

    row_count = len(rows)  # post-exclusion; drives all downstream denominators

    # ── Check 0: TB Balance Check (weight 25%) ──
    # Sprint 667 Issue 12: pass the full column list so the balance check
    # can detect unmapped balance-like columns (multi-column adjusted TBs)
    # and skip rather than report a spurious variance.
    # Sprint 669: pass the detected layout so the multi-column path can
    # treat Beginning/Adjustments columns as INTENTIONAL supplementary
    # data instead of "unmapped balance columns" — they are part of the
    # layout, not a mapping error. Net-balance layouts also short-circuit
    # the balance check because their credit column is an indicator,
    # not a numeric value.
    balance_check = _check_tb_balance(
        rows,
        debit_col,
        credit_col,
        issues,
        all_columns=column_names,
        layout=detection.layout,
        supplementary_balance_pairs=detection.supplementary_balance_pairs,
    )

    # ── Check 2: Null/empty values (weight 15%) ──
    null_counts = _check_null_values(rows, column_names, account_col, debit_col, credit_col, issues)
    _check_blank_account_names(rows, account_col, detection.account_name_column, issues)
    # In a net-balance layout the credit column holds "Dr"/"Cr", not amounts.
    amount_cols = [debit_col] if detection.layout == "net_balance_with_indicator" else [debit_col, credit_col]
    _check_unreadable_amounts(rows, account_col, [c for c in amount_cols if c], issues)

    # ── Check 3: Duplicate account codes (weight 10%) ──
    duplicates = _check_duplicates(rows, account_col, row_count, issues)

    # ── Check 4: Encoding anomalies (weight 5%) ──
    # Sprint 916: with a code column and a name column, account_col is the
    # code; the encoding check and the GAAP-category classifier need the name.
    account_name_col = detection.account_name_column
    encoding_anomalies = _check_encoding(rows, account_col, row_count, issues, account_name_col)

    # ── Check 5: Mixed debit/credit signs (weight 15%) ──
    mixed_signs = _check_mixed_signs(rows, account_col, debit_col, issues)

    # ── Check 6: Zero-balance rows (weight 10%) ──
    zero_count = _check_zero_balances(rows, debit_col, credit_col, row_count, issues)

    # ── Check 7: GAAP category completeness (Sprint 631) ──
    category_completeness = _check_category_completeness(
        rows, account_col, debit_col, credit_col, issues, account_name_col
    )

    # ── Populate downstream impact descriptions and tests_affected ──
    _populate_downstream_impact(issues)

    # ── Calculate readiness score with breakdown ──
    readiness_score, score_breakdown = _calculate_readiness(issues)
    # A file with a high-severity issue is never "Ready", whatever its score.
    if readiness_score >= 80 and not any(i.severity == "high" for i in issues):
        readiness_label = "Ready"
    elif readiness_score >= 50:
        readiness_label = "Review Recommended"
    else:
        readiness_label = "Issues Found"

    # ── Sprint 666 Issue 7: Row reconciliation ──
    # The raw count supplied by the caller (count_raw_data_rows) is the
    # *total* non-empty line count — header-inclusive. That accounting
    # choice matters for header-less files like tb_no_headers.csv where
    # pandas consumes row 1 as column names even though it is real data;
    # treating the raw count as "header-subtracted" would silently drop
    # the lost row from the reconciliation.
    #
    # We decide whether to subtract 1 for a header line here, using the
    # column-detection result. If both the Debit and Credit columns were
    # resolved to real column names, row 1 is a legitimate header; one
    # line must be deducted from the raw count. Otherwise the "header" is
    # inferred from data, no line was consumed, and rows_submitted is the
    # full raw count.
    #
    # submitted = raw line count - (1 if real header else 0)
    # accepted  = rows that reached analysis (post-totals-row exclusion)
    # excluded  = totals rows removed
    # rejected  = submitted - accepted - excluded  (>= 0)
    #   Non-zero rejected usually means pandas consumed a data row as the
    #   header on a header-less file.
    real_header_found = debit_col is not None and credit_col is not None
    if rows_submitted is None:
        # Caller did not supply a raw count. Reconcile trivially against
        # the parsed row count + excluded totals rows.
        effective_submitted = parsed_row_count + excluded_count
        rejected = 0
    else:
        effective_submitted = rows_submitted - (1 if real_header_found else 0)
        effective_submitted = max(0, effective_submitted)
        rejected = max(0, effective_submitted - row_count - excluded_count)
        if rejected > 0:
            intake_notes.append(
                f"{counted(rejected, 'row')} from the source file {pick(rejected, 'is', 'are')} not present in the "
                f"parsed dataset. This usually means the first data row was "
                f"consumed as the header row because no recognizable header was "
                f"detected. Re-upload with explicit column headers to recover "
                f"every row."
            )

    intake = IntakeSummary(
        rows_submitted=effective_submitted,
        rows_accepted=row_count,
        rows_rejected=rejected,
        rows_excluded=excluded_count,
        notes=intake_notes,
    )

    return PreFlightReport(
        filename=filename,
        row_count=row_count,
        column_count=col_count,
        readiness_score=readiness_score,
        readiness_label=readiness_label,
        columns=columns_quality,
        issues=issues,
        duplicates=duplicates,
        encoding_anomalies=encoding_anomalies,
        mixed_sign_accounts=mixed_signs,
        zero_balance_count=zero_count,
        null_counts=null_counts,
        balance_check=balance_check,
        score_breakdown=score_breakdown,
        intake=intake,
        category_completeness=category_completeness,
    )


# ═══════════════════════════════════════════════════════════════
# Individual check functions
# ═══════════════════════════════════════════════════════════════


_UNMAPPED_BALANCE_HINTS: tuple[str, ...] = (
    "debit",
    "credit",
    "balance",
    " dr",
    "\tdr",
    " cr",
    "\tcr",
    "dr ",
    "cr ",
)


def _has_unmapped_balance_columns(
    all_columns: list[str],
    mapped_debit: str | None,
    mapped_credit: str | None,
) -> list[str]:
    """Return any unmapped columns that look like balance columns.

    Multi-column trial balances (e.g. Beginning/Adjustments/Ending
    balance triples on an adjusted TB PDF) expose more than one debit
    and credit column pair. The default column detector resolves to
    one pair — typically the first alphabetically — and leaves the
    other balance columns unmapped. Running the balance check on that
    mapped subset produces a variance that is a pure mapping artifact:
    the numbers sum correctly against the wrong columns.

    This helper identifies unmapped columns whose names contain
    `debit`, `credit`, `balance`, or standalone `dr`/`cr` tokens, so
    the caller can caveat or skip the balance check when a multi-
    column layout is detected. The full multi-column layout fix is
    Sprint 669; Sprint 667 only stops reporting the false variance.
    """
    mapped_lower = {c.lower().strip() for c in (mapped_debit, mapped_credit) if c is not None}
    suspicious: list[str] = []
    for col in all_columns:
        if col is None:
            continue
        lower = str(col).lower().strip()
        if not lower or lower in mapped_lower:
            continue
        if any(hint in lower for hint in _UNMAPPED_BALANCE_HINTS):
            suspicious.append(col)
    return suspicious


def _check_tb_balance(
    rows: list[dict],
    debit_col: str | None,
    credit_col: str | None,
    issues: list[PreFlightIssue],
    tolerance: float = 0.01,
    *,
    all_columns: list[str] | None = None,
    layout: str = "single_dr_cr",
    supplementary_balance_pairs: list[tuple[str, str]] | None = None,
) -> BalanceCheck | None:
    """Check 0: Verify total debits equal total credits.

    Coerces null/empty values to 0.0 before summing — standard for
    one-sided trial balances where each row has a value in either
    the debit or credit column, not both.

    Sprint 667 Issue 12: When the layout contains unmapped columns
    whose names look like balance columns (multi-column adjusted TBs
    with Beginning/Adjustments/Ending triples), the single mapped
    pair is only a partial view of the data. We skip the balance
    calculation entirely in that case and emit a caveat issue instead
    of a spurious variance.

    Sprint 669: When the layout detector identifies a recognised
    multi-column or net-balance layout, the "extra" balance columns
    are intentional, not a mapping error. The balance check then runs
    against the layout-selected primary pair (Ending Balance for
    multi-column TBs) without emitting the Sprint 667 caveat. For
    net-balance layouts the credit column is a Dr/Cr text indicator —
    coercing it to a numeric will always produce zero, so the check
    is skipped with a layout-specific note instead of reporting "out
    of balance by $X."
    """
    if not debit_col or not credit_col or not rows:
        return None

    # Sprint 669: net_balance_with_indicator — credit column is a
    # text indicator, not a numeric. Skip the balance check rather
    # than coerce-to-zero and report a phantom variance.
    if layout == "net_balance_with_indicator":
        issues.append(
            PreFlightIssue(
                category="tb_balance",
                severity="medium",
                message=(
                    "Balance check skipped — net-balance layout detected. The "
                    "credit role is filled by a Dr/Cr indicator column, not a "
                    "numeric balance. Confirm the sign convention before "
                    "downstream balance verification."
                ),
                affected_count=1,
                remediation=(
                    "Re-export the file as a one-sided Debit/Credit trial "
                    "balance, or confirm the Dr/Cr indicator semantics so "
                    "Paciolus can derive a signed view of the balances."
                ),
            )
        )
        return BalanceCheck(
            total_debits=0.0,
            total_credits=0.0,
            difference=0.0,
            balanced=False,
            tolerance=tolerance,
            skipped=True,
        )

    if all_columns:
        extra_balance_cols = _has_unmapped_balance_columns(all_columns, debit_col, credit_col)
        # Sprint 669: in a recognised multi-column adjusted layout the
        # supplementary Beginning / Adjustments columns ARE expected and
        # should not trip the Sprint 667 skip. Filter them out before
        # deciding whether to caveat.
        if layout == "multi_column_adjusted" and supplementary_balance_pairs:
            supplementary_set = {col for pair in supplementary_balance_pairs for col in pair if col is not None}
            extra_balance_cols = [c for c in extra_balance_cols if c not in supplementary_set]

        if extra_balance_cols:
            extras_text = ", ".join(f"'{c}'" for c in extra_balance_cols[:6])
            if len(extra_balance_cols) > 6:
                extras_text += f" (+{len(extra_balance_cols) - 6} more)"
            issues.append(
                PreFlightIssue(
                    category="tb_balance",
                    severity="medium",
                    message=(
                        "Balance check skipped — one or more balance columns are "
                        "unmapped. This file appears to use a multi-column layout "
                        f"(unmapped balance-like columns: {extras_text}). Map all "
                        "balance columns before running balance verification."
                    ),
                    affected_count=len(extra_balance_cols),
                    remediation=(
                        "Use column mapping to explicitly assign the intended Debit "
                        "and Credit columns, or re-export the trial balance as a "
                        "single Debit/Credit pair before re-uploading."
                    ),
                )
            )
            return BalanceCheck(
                total_debits=0.0,
                total_credits=0.0,
                difference=0.0,
                balanced=False,  # unknown — treated as unresolved
                tolerance=tolerance,
                skipped=True,
            )

    total_debits = Decimal("0")
    total_credits = Decimal("0")
    for row in rows:
        # Sprint 883: the shared amount policy — the same reading the
        # trial balance analysis and the testing tools use.
        total_debits += parse_amount(row.get(debit_col))
        total_credits += parse_amount(row.get(credit_col))

    difference = total_debits - total_credits
    balanced = abs(difference) <= tolerance

    if not balanced:
        issues.append(
            PreFlightIssue(
                category="tb_balance",
                severity="high",
                message=f"Trial balance is out of balance by ${abs(difference):,.2f}",
                affected_count=len(rows),
                remediation="Obtain a corrected trial balance where total debits equal total credits "
                "before proceeding with any diagnostic testing.",
            )
        )

    return BalanceCheck(
        total_debits=float(total_debits),
        total_credits=float(total_credits),
        difference=float(difference),
        balanced=balanced,
        tolerance=tolerance,
    )


_DOWNSTREAM_USE_BY_ROLE: dict[str, str] = {
    # Core roles consumed by the diagnostic engine
    "account": "Account identification — lead sheets, classification, exception attribution",
    "debit": "Balance verification, exception detection, anomaly aggregation",
    "credit": "Balance verification, exception detection, anomaly aggregation",
    # Auxiliary roles surfaced for transparency
    "Account Name": "Human-readable label paired with account identifier",
    "Account Type": "Classification override (revenue/expense/asset/liability/equity)",
    "Account Code": "Reference / account code — paired with Account Name where present",
    "Classification": "Optional classification override",
    "Department": "Not used in current analysis",
    "Cost Center": "Not used in current analysis",
    "Currency": "Not used in current analysis",
    "Balance": "Net balance column — compared with the debit/credit pair",
    "Description": "Not used in current analysis",
    "Memo": "Not used in current analysis",
    "Reference": "Not used in current analysis",
    "Date": "Not used in current analysis",
    "Period": "Not used in current analysis",
    "Entity": "Not used in current analysis",
    "Segment": "Not used in current analysis",
}


def _downstream_use_for_role(role: str) -> str:
    """Return the user-facing description for a column role.

    Sprint 668 Issue 8: every column in the detection table now carries an
    explicit downstream-use description. Unknown auxiliary roles fall back
    to the explicit "Not used in current analysis" message rather than a
    blank cell.
    """
    return _DOWNSTREAM_USE_BY_ROLE.get(role, "Not used in current analysis")


def _check_column_detection(
    detection: ColumnDetectionResult,
    columns_quality: list[ColumnQuality],
    issues: list[PreFlightIssue],
) -> None:
    """Check 1: Column detection confidence.

    Reports all columns from the file — not just the 3 core roles.
    Unmapped columns are shown with role "unmapped" so users can verify
    the engine saw them.

    Sprint 668 Issue 6: The status field now distinguishes between a
    real header match (``found``) and a content-based fallback
    (``inferred``). The legacy ``account_column`` fallback path in
    ``column_detector.py`` reaches for the first unassigned column when
    no header pattern matches — that case used to surface as ``found``
    at 30% confidence, which is misleading. It now surfaces as
    ``inferred``. Sprint 668 Issue 8: every column carries a
    ``downstream_use`` description.
    """
    # Core role mappings
    core_mappings: dict[str, tuple[str | None, float]] = {
        "account": (detection.account_column, detection.account_confidence),
        "debit": (detection.debit_column, detection.debit_confidence),
        "credit": (detection.credit_column, detection.credit_confidence),
    }

    # Sprint 668 Issue 6: detect the fallback path. column_detector emits a
    # detection note containing "fallback" when it reached for the first
    # unassigned column to fill the account role. Treat that as inferred.
    _account_inferred = any("fallback" in note.lower() for note in detection.detection_notes)

    # Sprint 668 Issue 6: When NO core role matched at exact-pattern
    # confidence (≥ 0.85), the file probably has no header row — every
    # match was via a loose partial regex against data content. Demote
    # any matched role to ``inferred`` so the caller knows downstream
    # results are derived from content inference, not column semantics.
    # 0.85 cleanly separates exact patterns (0.90–1.0) from partials
    # (0.30–0.80) in column_detector.py.
    _max_core_conf = max(
        detection.account_confidence,
        detection.debit_confidence,
        detection.credit_confidence,
    )
    _row_inferred = _max_core_conf < 0.85

    mapped_cols: set[str] = set()
    for role, (col_name, conf) in core_mappings.items():
        downstream_use = _downstream_use_for_role(role)
        if col_name is None:
            columns_quality.append(ColumnQuality(role, None, 0.0, "missing", downstream_use))
        elif role == "account" and _account_inferred:
            columns_quality.append(ColumnQuality(role, col_name, conf, "inferred", downstream_use))
            mapped_cols.add(col_name.lower().strip())
        elif _row_inferred:
            columns_quality.append(ColumnQuality(role, col_name, conf, "inferred", downstream_use))
            mapped_cols.add(col_name.lower().strip())
        elif conf < 0.80:
            columns_quality.append(ColumnQuality(role, col_name, conf, "low_confidence", downstream_use))
            mapped_cols.add(col_name.lower().strip())
        else:
            columns_quality.append(ColumnQuality(role, col_name, conf, "found", downstream_use))
            mapped_cols.add(col_name.lower().strip())

    # Add unmapped columns so the user can see the full file structure.
    # Sprint 668 Issue 8: account-code-style columns get the explicit
    # "Account Code" role rather than being lumped under "unmapped" — they
    # carry a stated downstream use even though they are not used as the
    # primary balance-verification key.
    _AUXILIARY_ROLE_HINTS = {
        "account_name": "Account Name",
        "account_type": "Account Type",
        "account_no": "Account Code",
        "account_number": "Account Code",
        "account_code": "Account Code",
        "acct_no": "Account Code",
        "acct_number": "Account Code",
        "acct_code": "Account Code",
        "gl_code": "Account Code",
        "gl_account": "Account Code",
        "gl_account_number": "Account Code",
        "code": "Account Code",
        "classification": "Classification",
        "department": "Department",
        "cost_center": "Cost Center",
        "currency": "Currency",
        "balance": "Balance",
        "description": "Description",
        "memo": "Memo",
        "reference": "Reference",
        "date": "Date",
        "period": "Period",
        "entity": "Entity",
        "segment": "Segment",
    }
    for col in detection.all_columns:
        if col.lower().strip() in mapped_cols:
            continue
        col_lower = col.lower().strip().replace(" ", "_").replace("-", "_")
        inferred_role = _AUXILIARY_ROLE_HINTS.get(col_lower, "unmapped")
        columns_quality.append(
            ColumnQuality(
                role=inferred_role,
                detected_name=col,
                confidence=1.0,
                status="found",
                downstream_use=_downstream_use_for_role(inferred_role),
            )
        )

    # Issue generation
    missing = [c for c in columns_quality if c.status == "missing"]
    low_conf = [c for c in columns_quality if c.status == "low_confidence"]
    inferred = [c for c in columns_quality if c.status == "inferred"]

    # Sprint 668 Issue 6: When NO core role found a real header match (every
    # core role is missing or inferred), the file probably has no header
    # row. Surface a dedicated warning so the user knows downstream
    # results are derived from content inference, not column semantics.
    core_roles = [c for c in columns_quality if c.role in ("account", "debit", "credit")]
    no_real_headers = all(c.status in ("missing", "inferred") for c in core_roles) and any(
        c.status == "inferred" for c in core_roles
    )
    if no_real_headers:
        issues.append(
            PreFlightIssue(
                category="column_detection",
                severity="high",
                message=(
                    "No headers detected — the first row of the file does not match "
                    "any recognised trial-balance column vocabulary. Roles below were "
                    "inferred from content."
                ),
                affected_count=len(core_roles),
                remediation=(
                    "Re-export the file with a header row containing standard column "
                    "names (Account, Debit, Credit), or use column mapping to confirm "
                    "the inferred roles before proceeding."
                ),
            )
        )

    if missing:
        names = ", ".join(c.role for c in missing)
        issues.append(
            PreFlightIssue(
                category="column_detection",
                severity="high",
                message=f"Required column(s) not detected: {names}",
                affected_count=len(missing),
                remediation="Use column mapping to manually assign the missing column(s), "
                "or rename columns to standard names (Account, Debit, Credit).",
            )
        )
    elif inferred:
        # Inferred columns are not "low confidence" — they are explicit
        # content-based guesses. Surface them as a medium-severity warning
        # so the conclusion text routes to "Ready with caveats" rather
        # than blocking, but the user is told to confirm before relying on
        # downstream results.
        names = ", ".join(c.role for c in inferred)
        issues.append(
            PreFlightIssue(
                category="column_detection",
                severity="medium",
                message=f"Column role(s) inferred from content (not header match): {names}",
                affected_count=len(inferred),
                remediation=(
                    "Confirm the inferred role assignments are correct, or use "
                    "column mapping to override before downstream testing."
                ),
            )
        )
    elif detection.overall_confidence < 0.80:
        issues.append(
            PreFlightIssue(
                category="column_detection",
                severity="high",
                message=f"Overall column detection confidence is low ({detection.overall_confidence:.0%})",
                affected_count=len(low_conf),
                remediation="Review detected columns and use column mapping if assignments are incorrect.",
            )
        )
    elif detection.overall_confidence < 0.95:
        issues.append(
            PreFlightIssue(
                category="column_detection",
                severity="medium",
                message=f"Column detection confidence is moderate ({detection.overall_confidence:.0%})",
                affected_count=len(low_conf),
                remediation="Verify detected columns are correct before proceeding.",
            )
        )


def _is_cell_empty(val: object) -> bool:
    """Check if a cell value is null, empty, or NaN."""
    if val is None:
        return True
    if isinstance(val, str) and val.strip() == "":
        return True
    if isinstance(val, float) and val != val:  # NaN check
        return True
    return False


def _check_null_values(
    rows: list[dict],
    column_names: list[str],
    account_col: str | None,
    debit_col: str | None,
    credit_col: str | None,
    issues: list[PreFlightIssue],
) -> dict[str, int]:
    """Check 2: Null/empty values per column.

    For debit/credit columns, distinguishes between:
    - Structural nulls: one column empty because the other has a value
      (expected in one-sided TB format — not a data quality issue)
    - True nulls: both debit and credit are empty for the same row
      (genuine missing data worth flagging)

    Only true nulls generate issues for debit/credit columns.
    """
    null_counts: dict[str, int] = {}
    row_count = len(rows)
    if row_count == 0:
        return null_counts

    critical_cols: set[str] = {c for c in (account_col, debit_col, credit_col) if c is not None}
    monetary_cols: set[str] = {c for c in (debit_col, credit_col) if c is not None}

    # Track which rows have nulls per column for affected_items
    null_rows_by_col: dict[str, list[str]] = {}

    # First pass: count raw nulls for all columns
    for col in column_names:
        count = 0
        null_rows: list[str] = []
        for i, row in enumerate(rows):
            if _is_cell_empty(row.get(col)):
                count += 1
                if col in critical_cols:
                    acct = row.get(account_col, "") if account_col and col != account_col else ""
                    identifier = str(acct).strip() if acct else f"Row {i + 1}"
                    null_rows.append(identifier)
        if count > 0:
            null_counts[col] = count
            if col in critical_cols:
                null_rows_by_col[col] = null_rows

    # Second pass: for debit/credit columns, count only "true nulls"
    # (rows where BOTH debit and credit are empty — not one-sided structural nulls)
    true_null_counts: dict[str, int] = {}
    true_null_rows: dict[str, list[str]] = {}
    if debit_col and credit_col and debit_col in monetary_cols and credit_col in monetary_cols:
        true_null_counts[debit_col] = 0
        true_null_counts[credit_col] = 0
        true_null_rows[debit_col] = []
        true_null_rows[credit_col] = []
        for i, row in enumerate(rows):
            d_empty = _is_cell_empty(row.get(debit_col))
            c_empty = _is_cell_empty(row.get(credit_col))
            if d_empty and c_empty:
                # Both empty — true null (genuine missing data)
                acct = row.get(account_col, "") if account_col else ""
                identifier = str(acct).strip() if acct else f"Row {i + 1}"
                true_null_counts[debit_col] += 1
                true_null_counts[credit_col] += 1
                true_null_rows[debit_col].append(identifier)
                true_null_rows[credit_col].append(identifier)

    # Issue generation for critical columns
    for col in critical_cols:
        if col in monetary_cols:
            # Use true null count for debit/credit (excludes structural one-sided nulls)
            count = true_null_counts.get(col, 0)
            affected = true_null_rows.get(col, [])
        else:
            # Account column: all nulls are real issues
            count = null_counts.get(col, 0)
            affected = null_rows_by_col.get(col, [])

        if count == 0:
            continue
        pct = count / row_count
        issues.append(
            PreFlightIssue(
                category="null_values",
                severity=_missing_severity(pct),
                message=f"Column '{col}' has {counted(count, 'row')} with missing data ({pct:.1%} of rows)",
                affected_count=count,
                remediation=f"Review rows with missing '{col}' values. "
                "Fill in missing data or remove incomplete rows before analysis.",
                affected_items=affected,
            )
        )

    return null_counts


def _missing_severity(share: float) -> str:
    """Severity of missing cells by their share of the rows."""
    return "high" if share > 0.05 else "medium" if share > 0.01 else "low"


def _check_blank_account_names(
    rows: list[dict],
    account_col: str | None,
    name_col: str | None,
    issues: list[PreFlightIssue],
) -> None:
    """Blank names in a file whose accounts are identified by number.

    ``_check_null_values`` covers the account column itself.
    """
    if not name_col or name_col == account_col or not rows:
        return
    affected = [_row_identifier(row, account_col, i) for i, row in enumerate(rows) if _is_cell_empty(row.get(name_col))]
    if not affected:
        return
    share = len(affected) / len(rows)
    issues.append(
        PreFlightIssue(
            category="null_values",
            severity=_missing_severity(share),
            message=f"Column '{name_col}' is blank in {len(affected)} {'row' if len(affected) == 1 else 'rows'} "
            f"({share:.1%} of rows)",
            affected_count=len(affected),
            remediation="Fill in the account names. Classification and lead sheet mapping read the name.",
            affected_items=affected,
        )
    )


def _row_identifier(row: dict, account_col: str | None, index: int) -> str:
    """The account a row is about, or its position among the analysed rows."""
    account = row.get(account_col) if account_col else None
    return f"Row {index + 1}" if _is_cell_empty(account) else str(account).strip()


def _check_unreadable_amounts(
    rows: list[dict],
    account_col: str | None,
    amount_cols: list[str],
    issues: list[PreFlightIssue],
) -> None:
    """Amount cells that hold text the amount policy cannot read; every analysis counts them as zero."""
    affected: list[str] = []
    for i, row in enumerate(rows):
        for col in amount_cols:
            try:
                parse_amount(row.get(col), on_invalid="error")
            except InvalidAmountError:
                affected.append(f"{_row_identifier(row, account_col, i)} ({col}: {str(row.get(col)).strip()[:40]})")
    if not affected:
        return
    one = len(affected) == 1
    issues.append(
        PreFlightIssue(
            category="unreadable_amounts",
            severity="high",
            message=f"{len(affected)} {'amount' if one else 'amounts'} could not be read as a number and "
            f"{'counts' if one else 'count'} as zero",
            affected_count=len(affected),
            remediation="Re-enter each amount as a plain number, without letters such as CR or DR, "
            "and put it in the debit or credit column it belongs to.",
            affected_items=affected,
        )
    )


def _check_duplicates(
    rows: list[dict],
    account_col: str | None,
    row_count: int,
    issues: list[PreFlightIssue],
) -> list[DuplicateEntry]:
    """Check 3: Duplicate account codes."""
    if not account_col or row_count == 0:
        return []

    code_counts: dict[str, int] = {}
    for row in rows:
        val = row.get(account_col)
        if val is not None:
            key = str(val).strip().lower()
            if key:
                code_counts[key] = code_counts.get(key, 0) + 1

    duplicates = [
        DuplicateEntry(account_code=code, count=cnt)
        for code, cnt in sorted(code_counts.items(), key=lambda x: -x[1])
        if cnt > 1
    ]

    if not duplicates:
        return []

    total_dup_rows = sum(d.count for d in duplicates)
    dup_pct = total_dup_rows / row_count if row_count > 0 else 0

    affected_items = [d.account_code for d in duplicates]

    # If >80% rows are duplicates, likely a detailed TB (sub-ledger) — lower severity
    if dup_pct > 0.80:
        issues.append(
            PreFlightIssue(
                category="duplicates",
                severity="low",
                message=f"{len(duplicates)} account codes appear multiple times ({dup_pct:.0%} of rows). "
                "This may indicate a detailed/sub-ledger trial balance.",
                affected_count=len(duplicates),
                remediation="If this is a summarized TB, review for unintended duplicate entries. "
                "Detailed TBs with multiple lines per account are supported.",
                affected_items=affected_items,
            )
        )
    elif dup_pct > 0.10:
        issues.append(
            PreFlightIssue(
                category="duplicates",
                severity="high",
                message=f"{len(duplicates)} duplicate account codes found ({dup_pct:.0%} of rows)",
                affected_count=len(duplicates),
                remediation="Review and consolidate duplicate account entries before analysis. "
                "Duplicates may cause incorrect balance calculations.",
                affected_items=affected_items,
            )
        )
    elif dup_pct > 0.05:
        issues.append(
            PreFlightIssue(
                category="duplicates",
                severity="medium",
                message=f"{len(duplicates)} duplicate account codes found ({dup_pct:.0%} of rows)",
                affected_count=len(duplicates),
                remediation="Verify that duplicate account codes are intentional (e.g., sub-ledger detail).",
                affected_items=affected_items,
            )
        )

    return duplicates


def _check_encoding(
    rows: list[dict],
    account_col: str | None,
    row_count: int,
    issues: list[PreFlightIssue],
    account_name_col: str | None = None,
) -> list[EncodingAnomaly]:
    """Check 4: Encoding anomalies (non-ASCII in account names).

    Sprint 916: when the file has a separate name column (account_col is then
    the code), the name is checked first; at most one anomaly per row.
    """
    if not account_col or row_count == 0:
        return []

    check_cols = list(dict.fromkeys(c for c in (account_name_col, account_col) if c))
    anomalies: list[EncodingAnomaly] = []
    for i, row in enumerate(rows):
        for col in check_cols:
            val = row.get(col)
            if val is not None and isinstance(val, str) and _NON_ASCII_RE.search(val):
                anomalies.append(EncodingAnomaly(row_index=i, value=val, column=col))
                break

    if not anomalies:
        return []

    pct = len(anomalies) / row_count
    if pct > 0.10:
        severity = "medium"
    else:
        severity = "low"

    affected_items = [a.value for a in anomalies]

    issues.append(
        PreFlightIssue(
            category="encoding",
            severity=severity,
            message=f"{len(anomalies)} account names contain non-ASCII characters ({pct:.1%} of rows)",
            affected_count=len(anomalies),
            remediation="Non-ASCII characters (accented letters, special symbols) may cause "
            "matching issues. Consider normalizing account names to ASCII.",
            affected_items=affected_items,
        )
    )

    return anomalies


def _check_mixed_signs(
    rows: list[dict],
    account_col: str | None,
    debit_col: str | None,
    issues: list[PreFlightIssue],
) -> list[MixedSignAccount]:
    """Check 5: Mixed debit/credit signs within single accounts."""
    if not account_col or not debit_col:
        return []

    # Track positive/negative counts per account
    account_signs: dict[str, dict[str, int]] = {}
    for row in rows:
        acct = row.get(account_col)
        val = row.get(debit_col)
        if acct is None or val is None:
            continue
        try:
            num = safe_decimal(val)
        except (ValueError, TypeError):
            continue
        if num == 0:
            continue

        key = str(acct).strip()
        if key not in account_signs:
            account_signs[key] = {"positive": 0, "negative": 0}
        if num > 0:
            account_signs[key]["positive"] += 1
        else:
            account_signs[key]["negative"] += 1

    mixed = [
        MixedSignAccount(account=acct, positive_count=signs["positive"], negative_count=signs["negative"])
        for acct, signs in account_signs.items()
        if signs["positive"] > 0 and signs["negative"] > 0
    ]

    if not mixed:
        return []

    total_accounts = len(account_signs)
    pct = len(mixed) / total_accounts if total_accounts > 0 else 0

    if pct > 0.20:
        severity = "high"
    else:
        severity = "medium"

    affected_items = [m.account for m in mixed]

    issues.append(
        PreFlightIssue(
            category="mixed_signs",
            severity=severity,
            message=f"{counted(len(mixed), 'account')} {pick(len(mixed), 'has', 'have')} both positive and negative debit values ({pct:.0%} of accounts)",
            affected_count=len(mixed),
            remediation="Mixed signs in the debit column may indicate sign convention inconsistency. "
            "Verify that debits are consistently positive (or consistently negative).",
            affected_items=affected_items,
        )
    )

    return mixed


def _check_zero_balances(
    rows: list[dict],
    debit_col: str | None,
    credit_col: str | None,
    row_count: int,
    issues: list[PreFlightIssue],
) -> int:
    """Check 6: Zero-balance rows (debit=0 AND credit=0)."""
    if not debit_col or not credit_col or row_count == 0:
        return 0

    zero_count = 0
    zero_accounts: list[str] = []
    account_col_candidates = [k for k in (rows[0].keys() if rows else []) if k != debit_col and k != credit_col]
    # Use first non-debit/credit column as account identifier
    acct_col = account_col_candidates[0] if account_col_candidates else None

    for row in rows:
        debit_val = row.get(debit_col)
        credit_val = row.get(credit_col)
        try:
            d = safe_decimal(debit_val)
            c = safe_decimal(credit_val)
        except (ValueError, TypeError):
            continue
        if d == 0 and c == 0:
            zero_count += 1
            if acct_col:
                acct_val = row.get(acct_col, "")
                if acct_val:
                    zero_accounts.append(str(acct_val).strip())

    if zero_count == 0:
        return 0

    pct = zero_count / row_count
    if pct > 0.50:
        severity = "high"
    elif pct > 0.20:
        severity = "medium"
    elif pct > 0:
        severity = "low"
    else:
        return 0

    issues.append(
        PreFlightIssue(
            category="zero_balance",
            severity=severity,
            message=f"{zero_count} {'row has' if zero_count == 1 else 'rows have'} zero balance in both debit "
            f"and credit columns ({pct:.0%} of rows)",
            affected_count=zero_count,
            remediation="Zero-balance rows add noise to the analysis. Consider filtering them "
            "out if they represent closed or inactive accounts.",
            affected_items=zero_accounts,
        )
    )

    return zero_count


# ═══════════════════════════════════════════════════════════════
# Sprint 631: GAAP category completeness
# ═══════════════════════════════════════════════════════════════

_COGS_PATTERNS = (
    "cost of goods sold",
    "cost of goods",
    "cost of sales",
    "cost of revenue",
    "cogs",
)


def _looks_like_cogs(name: str) -> bool:
    lower = name.lower()
    return any(pattern in lower for pattern in _COGS_PATTERNS)


def _check_category_completeness(
    rows: list[dict],
    account_col: str | None,
    debit_col: str | None,
    credit_col: str | None,
    issues: list[PreFlightIssue],
    account_name_col: str | None = None,
) -> CategoryCompleteness | None:
    """Sprint 631: Verify all 5 GAAP categories have ≥1 classified account.

    Classifies every account in the TB with the default classifier, counts
    per category, and flags:
      - Any GAAP category with zero accounts (high severity)
      - Revenue > 0 but COGS = 0 (medium severity; likely classification gap)

    Sprint 916: when the file has a separate name column (account_col is then
    the code), each row is classified on "{code} — {name}", as the TB path
    classifies it, not on the bare code.

    Returns None when the inputs are insufficient to classify anything.
    """
    if not account_col or not rows:
        return None

    classifier = AccountClassifier()
    counts: dict[AccountCategory, int] = {cat: 0 for cat in AccountCategory}
    revenue_total = Decimal("0")
    cogs_total = Decimal("0")

    for row in rows:
        name_val = row.get(account_col)
        if name_val is None:
            continue
        name = str(name_val).strip()
        if not name:
            continue
        if account_name_col and account_name_col != account_col:
            own_name = row.get(account_name_col)
            own_name_str = str(own_name).strip() if own_name is not None else ""
            if own_name_str.lower() not in ("", "nan", "none"):
                name = account_display_name(name, own_name_str)

        debit = parse_amount(row.get(debit_col)) if debit_col else Decimal("0")
        credit = parse_amount(row.get(credit_col)) if credit_col else Decimal("0")
        net = float(debit - credit)

        result = classifier.classify(name, net)
        counts[result.category] = counts.get(result.category, 0) + 1

        # Revenue activity is naturally credit-balance — take the absolute value.
        if result.category == AccountCategory.REVENUE:
            revenue_total += abs(debit - credit)
        if result.category == AccountCategory.EXPENSE and _looks_like_cogs(name):
            cogs_total += abs(debit - credit)

    required = [
        AccountCategory.ASSET,
        AccountCategory.LIABILITY,
        AccountCategory.EQUITY,
        AccountCategory.REVENUE,
        AccountCategory.EXPENSE,
    ]
    missing = [cat.value.capitalize() for cat in required if counts.get(cat, 0) == 0]

    # Revenue>0 with COGS=0 is a common classification gap. Skip this check
    # for service-business TBs where genuinely no COGS exists: gate on the
    # expense category having material activity.
    cogs_gap = (
        revenue_total > Decimal("0") and cogs_total == Decimal("0") and counts.get(AccountCategory.EXPENSE, 0) > 0
    )

    if missing:
        names = ", ".join(missing)
        issues.append(
            PreFlightIssue(
                category="category_completeness",
                severity="high",
                message=f"No accounts mapped to GAAP category: {names}",
                affected_count=len(missing),
                remediation=(
                    "Verify the trial balance contains every statement category. "
                    "Missing categories produce incomplete financial statements, "
                    "broken ratio analysis, and empty lead sheets."
                ),
                affected_items=missing,
            )
        )

    if cogs_gap:
        issues.append(
            PreFlightIssue(
                category="category_completeness",
                severity="medium",
                message=(
                    "Revenue activity detected but Cost of Goods Sold is zero — "
                    "cost accounts may be mis-classified under a different "
                    "expense category."
                ),
                affected_count=1,
                remediation=(
                    "Review expense accounts for cost of goods sold activity "
                    "and reclassify so the Income Statement gross margin "
                    "calculation is meaningful."
                ),
            )
        )

    return CategoryCompleteness(
        asset_count=counts.get(AccountCategory.ASSET, 0),
        liability_count=counts.get(AccountCategory.LIABILITY, 0),
        equity_count=counts.get(AccountCategory.EQUITY, 0),
        revenue_count=counts.get(AccountCategory.REVENUE, 0),
        expense_count=counts.get(AccountCategory.EXPENSE, 0),
        unknown_count=counts.get(AccountCategory.UNKNOWN, 0),
        missing_categories=missing,
        revenue_total=float(revenue_total),
        cogs_total=float(cogs_total),
        cogs_gap=cogs_gap,
    )


# ═══════════════════════════════════════════════════════════════
# Readiness score calculation
# ═══════════════════════════════════════════════════════════════


def _populate_downstream_impact(issues: list[PreFlightIssue]) -> None:
    """Populate downstream_impact and tests_affected fields for all issues."""
    for issue in issues:
        if not issue.downstream_impact:
            issue.downstream_impact = DOWNSTREAM_IMPACT.get(issue.category, "")
        if issue.tests_affected == 0:
            issue.tests_affected = TESTS_AFFECTED_BY_CATEGORY.get(issue.category, 0)


def _calculate_readiness(issues: list[PreFlightIssue]) -> tuple[float, list[ScoreComponent]]:
    """Calculate readiness score (0-100) with component breakdown.

    Start at 100, deduct per issue based on:
    - Category weight (from _CHECK_WEIGHTS)
    - Severity multiplier (high=full, medium=half, low=quarter)

    Multiple issues in the same category take the worst severity.

    Returns:
        Tuple of (score, list of ScoreComponent breakdowns)
    """
    # Track worst severity per category
    worst_by_category: dict[str, str] = {}
    severity_order = {"high": 3, "medium": 2, "low": 1}

    for issue in issues:
        cat = _SCORED_UNDER.get(issue.category, issue.category)
        current_worst = worst_by_category.get(cat)
        if current_worst is None or severity_order.get(issue.severity, 0) > severity_order.get(current_worst, 0):
            worst_by_category[cat] = issue.severity

    # Build breakdown
    breakdown: list[ScoreComponent] = []
    total_score = 100.0

    for category, weight in _CHECK_WEIGHTS.items():
        severity = worst_by_category.get(category)
        if severity is None:
            # No issues in this category — full score
            component_score = 100.0
        else:
            multiplier = _SEVERITY_MULTIPLIER.get(severity, 0.25)
            component_score = 100.0 * (1.0 - multiplier)

        weight_fraction = weight / 100.0
        contribution = weight_fraction * component_score
        breakdown.append(
            ScoreComponent(
                component=category,
                weight=weight_fraction,
                score=component_score,
                contribution=contribution,
            )
        )

    total_score = sum(sc.contribution for sc in breakdown)

    return max(0.0, total_score), breakdown
