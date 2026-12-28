"""
Classification Validator — Sprint 95

Structural chart-of-accounts checks integrated into TB Diagnostics (Tool 1).
SCOPE BOUNDARY: Structural checks ONLY — no accounting judgment, no "should be classified as X".

6 checks:
  CV-1: Duplicate Account Numbers
  CV-2: Orphan Accounts (zero balance + zero activity)
  CV-3: Unclassified Accounts (unknown type or lead sheet)
  CV-4: Account Number Gaps (significant sequential gaps)
  CV-5: Inconsistent Naming (pattern violations within lead sheet group)
  CV-6: Sign Anomalies (credit assets, debit liabilities)
  CV-7: Number/Name Mismatch (Sprint 928 — the account number's standard range and the name disagree)
"""

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from enum import Enum
from typing import Any, Optional

# Classification validation thresholds
UNCLASSIFIED_MATERIAL_THRESHOLD = 1_000
DEFAULT_GAP_THRESHOLD = 100
SIMILARITY_THRESHOLD = 0.6
PREFIX_DOMINANCE_RATIO = 0.4
MIN_NAMING_GROUP_SIZE = 4
ZERO_BELOW = 0.01
# A gap counts only from this many times the chart's own median step.
GAP_MEDIAN_STEP_MULTIPLE = 3
# Points each issue takes from the quality score of 100, by severity.
PENALTY_HIGH = 5.0
PENALTY_MEDIUM = 3.0
PENALTY_LOW = 1.0


class ClassificationIssueType(str, Enum):
    DUPLICATE_NUMBER = "duplicate_number"
    ORPHAN_ACCOUNT = "orphan_account"
    UNCLASSIFIED = "unclassified"
    NUMBER_GAP = "number_gap"
    INCONSISTENT_NAMING = "inconsistent_naming"
    SIGN_ANOMALY = "sign_anomaly"
    NUMBER_NAME_MISMATCH = "number_name_mismatch"


ISSUE_TYPE_LABELS = {
    ClassificationIssueType.DUPLICATE_NUMBER: "Duplicate Account Numbers",
    ClassificationIssueType.ORPHAN_ACCOUNT: "Orphan Accounts",
    ClassificationIssueType.UNCLASSIFIED: "Unclassified Accounts",
    ClassificationIssueType.NUMBER_GAP: "Account Number Gaps",
    ClassificationIssueType.INCONSISTENT_NAMING: "Inconsistent Naming",
    ClassificationIssueType.SIGN_ANOMALY: "Sign Anomalies",
    ClassificationIssueType.NUMBER_NAME_MISMATCH: "Number/Name Mismatch",
}


@dataclass
class ClassificationIssue:
    account_number: str
    account_name: str
    issue_type: ClassificationIssueType
    description: str
    severity: str  # "high", "medium", "low"
    confidence: float
    category: str  # account category if known
    suggested_action: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["issue_type"] = self.issue_type.value
        return d


@dataclass
class ClassificationResult:
    issues: list[ClassificationIssue] = field(default_factory=list)
    quality_score: float = 100.0
    issue_counts: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "issues": [i.to_dict() for i in self.issues],
            "quality_score": round(self.quality_score, 1),
            "issue_counts": self.issue_counts,
            "total_issues": len(self.issues),
        }


# =============================================================================
# Account number extraction helpers
# =============================================================================

_ACCOUNT_NUMBER_PATTERN = re.compile(r"^(\d[\d\-\.]*\d|\d+)")


def extract_account_number(account_name: str) -> Optional[str]:
    """Extract a numeric account number prefix from an account name."""
    m = _ACCOUNT_NUMBER_PATTERN.match(account_name.strip())
    if m:
        return m.group(1).replace("-", "").replace(".", "")
    return None


def extract_numeric_prefix(account_name: str) -> Optional[int]:
    """Extract the leading numeric portion as an integer."""
    num_str = extract_account_number(account_name)
    if num_str:
        try:
            return int(num_str)
        except ValueError:
            return None
    return None


# =============================================================================
# Natural balance expectations by category
# =============================================================================

NATURAL_DEBIT_CATEGORIES = {"asset", "expense"}
NATURAL_CREDIT_CATEGORIES = {"liability", "equity", "revenue"}

# Standard contra accounts that legitimately carry opposite-sign balances.
# Matched case-insensitively via substring against account names.
CONTRA_ACCOUNT_PATTERNS: tuple[str, ...] = (
    "allowance for doubtful",
    "allowance for uncollectible",
    "allow. for doubtful",
    "accumulated depreciation",
    "accumulated amortization",
    "accum depr",
    "accum. depr",
    "accum depreciation",
    "accum amortization",
    "inventory reserve",
    "inventory allowance",
    "inventory obsolescence",
    "treasury stock",
    "treasury shares",
    "sales returns",
    "sales discounts",
    "sales allowances",
    "returns and allowances",
    "purchase returns",
    "purchase discounts",
    # Sprint 932: contra accounts the classifier now recognises (evaluation P1-2).
    "purchase allowance",
    "allowance for credit loss",
    "accumulated depletion",
    "accumulated impairment",
    "reserve for obsolescence",
    "obsolescence reserve",
    "accumulated deficit",
    "owner's draw",
    "owners draw",
    "owner draw",
    "partner draw",
    "member draw",
    "withdrawal",
    "drawing",
    # Evaluation P2-6 (no category here, so the specific forms only — not "Dividend Income")
    "dividends paid",
    "dividends declared",
    "member distribution",
    "shareholder distribution",
    "owner distribution",
    "partner distribution",
    "bond discount",
    "bond premium",
    "discount on bonds",
    "premium on bonds",
    "contra revenue",
    "contra asset",
    "contra equity",
)


def _is_contra_account(account_name: str) -> bool:
    """Check if an account name matches a known contra account pattern."""
    name_lower = account_name.lower()
    return any(pattern in name_lower for pattern in CONTRA_ACCOUNT_PATTERNS)


# =============================================================================
# Individual checks
# =============================================================================


def check_duplicate_numbers(
    accounts: dict[str, dict[str, float]],
) -> list[ClassificationIssue]:
    """CV-1: Flag accounts sharing same numeric prefix with different names."""
    number_map: dict[str, list[str]] = {}
    for name in accounts:
        num = extract_account_number(name)
        if num:
            number_map.setdefault(num, []).append(name)

    issues = []
    for num, names in number_map.items():
        if len(names) > 1:
            # Only flag if the names are genuinely different (not just whitespace)
            unique_names = set(n.strip().lower() for n in names)
            if len(unique_names) > 1:
                for name in names:
                    issues.append(
                        ClassificationIssue(
                            account_number=num,
                            account_name=name,
                            issue_type=ClassificationIssueType.DUPLICATE_NUMBER,
                            description=f"Account number {num} appears {len(names)} times with different names",
                            severity="high",
                            confidence=0.95,
                            category="",
                            suggested_action="Review for data entry error or chart-of-accounts consolidation",
                        )
                    )
    return issues


def check_orphan_accounts(
    accounts: dict[str, dict[str, float]],
) -> list[ClassificationIssue]:
    """CV-2: Flag accounts with zero balance AND zero activity."""
    issues = []
    for name, balances in accounts.items():
        debit = balances.get("debit", 0.0)
        credit = balances.get("credit", 0.0)
        # Zero balance AND zero activity
        if abs(debit) < ZERO_BELOW and abs(credit) < ZERO_BELOW:
            issues.append(
                ClassificationIssue(
                    account_number=extract_account_number(name) or "",
                    account_name=name,
                    issue_type=ClassificationIssueType.ORPHAN_ACCOUNT,
                    description="Account has zero balance and zero activity",
                    severity="medium",
                    confidence=0.90,
                    category="",
                    suggested_action="Review if account is still active; consider removing from chart of accounts",
                )
            )
    return issues


def check_unclassified_accounts(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
) -> list[ClassificationIssue]:
    """CV-3: Flag accounts classified as 'unknown' type."""
    issues = []
    for name, balances in accounts.items():
        category = classifications.get(name, "unknown")
        if category in ("unknown", "Unknown", ""):
            debit = balances.get("debit", 0.0)
            credit = balances.get("credit", 0.0)
            net_balance = abs(debit - credit)
            is_material = net_balance >= UNCLASSIFIED_MATERIAL_THRESHOLD

            issues.append(
                ClassificationIssue(
                    account_number=extract_account_number(name) or "",
                    account_name=name,
                    issue_type=ClassificationIssueType.UNCLASSIFIED,
                    description=f"Account could not be classified (balance: ${net_balance:,.2f})",
                    severity="high" if is_material else "medium",
                    confidence=0.85,
                    category="unknown",
                    suggested_action="Manually classify account in chart of accounts",
                )
            )
    return issues


def check_number_gaps(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
    gap_threshold: int = DEFAULT_GAP_THRESHOLD,
) -> list[ClassificationIssue]:
    """CV-4: Detect significant gaps in sequential numbering within same category."""
    # Group accounts by category
    category_numbers: dict[str, list[tuple[int, str]]] = {}
    for name in accounts:
        num = extract_numeric_prefix(name)
        if num is not None:
            cat = classifications.get(name, "unknown")
            category_numbers.setdefault(cat, []).append((num, name))

    # Session finding 2026-12-11: an ordinary chart numbered in 100-steps (1000, 1100, 1200 ...)
    # got a "gap" for every account. A gap now counts only when it is well beyond the chart's own
    # step: at least three times the median step between neighbouring accounts in a category.
    steps = sorted(
        b[0] - a[0]
        for cat, entries in category_numbers.items()
        if cat != "unknown" and len(entries) >= 3
        for a, b in zip(sorted(entries), sorted(entries)[1:])
        if b[0] > a[0]
    )
    effective_threshold = gap_threshold
    if len(steps) >= 3:
        effective_threshold = max(gap_threshold, GAP_MEDIAN_STEP_MULTIPLE * steps[len(steps) // 2])

    issues = []
    for cat, entries in category_numbers.items():
        if cat == "unknown" or len(entries) < 3:
            continue
        sorted_entries = sorted(entries, key=lambda x: x[0])
        for i in range(1, len(sorted_entries)):
            prev_num, prev_name = sorted_entries[i - 1]
            curr_num, curr_name = sorted_entries[i]
            gap = curr_num - prev_num
            if gap >= effective_threshold:
                issues.append(
                    ClassificationIssue(
                        account_number=str(curr_num),
                        account_name=curr_name,
                        issue_type=ClassificationIssueType.NUMBER_GAP,
                        description=f"Gap of {gap} between account {prev_num} and {curr_num} in {cat} range",
                        severity="informational",
                        confidence=0.70,
                        category=cat,
                        suggested_action="Informational — verify gap is intentional",
                    )
                )
    return issues


def check_inconsistent_naming(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
    similarity_threshold: float = SIMILARITY_THRESHOLD,
    min_group_size: int = MIN_NAMING_GROUP_SIZE,
) -> list[ClassificationIssue]:
    """CV-5: Detect naming pattern violations within same category group."""
    # Group account names by category
    category_names: dict[str, list[str]] = {}
    for name in accounts:
        cat = classifications.get(name, "unknown")
        if cat != "unknown":
            category_names.setdefault(cat, []).append(name)

    issues = []
    for cat, names in category_names.items():
        if len(names) < min_group_size:
            continue

        # Find the most common prefix pattern (first word)
        prefixes = []
        for n in names:
            # Strip account number prefix if present
            clean = re.sub(r"^\d[\d\-\.]*\s*[-–—]?\s*", "", n.strip())
            first_word = clean.split()[0] if clean.split() else ""
            if first_word:
                prefixes.append(first_word.lower())

        if not prefixes:
            continue

        # Find dominant prefix (at least 40% of accounts)
        prefix_counts = Counter(prefixes)
        most_common_prefix, most_common_count = prefix_counts.most_common(1)[0]
        if most_common_count < len(names) * PREFIX_DOMINANCE_RATIO:
            continue

        # Flag accounts that don't match the dominant pattern
        for i, name in enumerate(names):
            if i < len(prefixes) and prefixes[i] != most_common_prefix:
                # Verify it's not similar (avoid false positives)
                sim = SequenceMatcher(None, prefixes[i], most_common_prefix).ratio()
                if sim < similarity_threshold:
                    issues.append(
                        ClassificationIssue(
                            account_number=extract_account_number(name) or "",
                            account_name=name,
                            issue_type=ClassificationIssueType.INCONSISTENT_NAMING,
                            description=f"Naming pattern differs from group norm ('{most_common_prefix}' prefix expected)",
                            severity="low",
                            confidence=0.65,
                            category=cat,
                            suggested_action="Verify naming convention consistency in chart of accounts",
                        )
                    )
    return issues


def check_sign_anomalies(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
) -> list[ClassificationIssue]:
    """CV-6: Assets with credit balances, liabilities with debit balances."""
    issues = []
    for name, balances in accounts.items():
        debit = balances.get("debit", 0.0)
        credit = balances.get("credit", 0.0)
        net_balance = debit - credit

        if abs(net_balance) < ZERO_BELOW:
            continue

        category = classifications.get(name, "unknown")
        if category == "unknown":
            continue

        # Skip recognized contra accounts — they legitimately carry opposite balances
        if _is_contra_account(name):
            continue

        # Check for reversed signs
        has_anomaly = False
        expected = ""
        actual = ""

        if category in NATURAL_DEBIT_CATEGORIES and net_balance < 0:
            has_anomaly = True
            expected = "debit"
            actual = "credit"
        elif category in NATURAL_CREDIT_CATEGORIES and net_balance > 0:
            has_anomaly = True
            expected = "credit"
            actual = "debit"

        if has_anomaly:
            issues.append(
                ClassificationIssue(
                    account_number=extract_account_number(name) or "",
                    account_name=name,
                    issue_type=ClassificationIssueType.SIGN_ANOMALY,
                    description=f"{category.title()} account has {actual} balance (expected {expected})",
                    severity="medium",
                    confidence=0.80,
                    category=category,
                    suggested_action="Verify account balance direction is correct for its classification",
                )
            )
    return issues


# =============================================================================
# Main entry point
# =============================================================================


# Sprint 928: when more than this share of numbered, classified accounts disagree
# with the standard ranges, the chart follows another numbering scheme and per-account
# flags would be noise.
NUMBER_RANGE_MISMATCH_SUPPRESS_RATIO = 0.25

_RANGE_NOUNS = {
    "asset": "assets",
    "liability": "liabilities",
    "equity": "equity",
    "revenue": "revenue",
    "expense": "expenses",
}


def check_number_name_mismatch(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
) -> list[ClassificationIssue]:
    """CV-7 (Sprint 928): the account number's standard range and the name disagree.

    CEO decision 2026-12-11: the classifier follows the name, never the number,
    and a disagreement is surfaced because the account may be misused or
    mislabelled. Structural only: it reports the disagreement, not which is right.
    Ranges are the classifier's (1xxx assets ... 5xxx-8xxx expenses); a chart where
    more than a quarter of numbered accounts disagree uses another scheme and is
    not flagged account by account.
    """
    from classification_rules import ACCOUNT_NUMBER_RANGES

    checked = 0
    issues: list[ClassificationIssue] = []
    for name in accounts:
        category = (classifications.get(name) or "unknown").lower()
        number = extract_account_number(name)
        if category == "unknown" or not number:
            continue
        match = next(((s, e, c) for s, e, c, _w in ACCOUNT_NUMBER_RANGES if s <= number <= e), None)
        if match is None:
            continue
        checked += 1
        start, end, range_category = match
        if range_category.value == category or _is_contra_account(name):
            continue
        issues.append(
            ClassificationIssue(
                account_number=number,
                account_name=name,
                issue_type=ClassificationIssueType.NUMBER_NAME_MISMATCH,
                description=(
                    f"Account number {number} is in the {start}\u2013{end} range a standard chart uses for "
                    f"{_RANGE_NOUNS[range_category.value]}, but the name reads as {category}; "
                    f"it is classified by its name ({category})"
                ),
                severity="low",
                confidence=0.6,
                category=category,
                suggested_action="Check the account is used and labelled as intended",
            )
        )
    if checked and len(issues) / checked > NUMBER_RANGE_MISMATCH_SUPPRESS_RATIO:
        return []
    return issues


def check_suspicious_sequence_gaps(
    accounts: dict[str, dict[str, float]],
) -> list[ClassificationIssue]:
    """CV-4b (Sprint 632): Forensic sequence-gap detector.

    Surfaces gaps that are likely to indicate *suppressed* accounts —
    where the range has been renumbered or removed without trace — as
    distinct from ordinary sparse numbering. The detector ignores
    category-block boundaries (1xxx→2xxx) and isolated singletons, and
    only fires where the surrounding accounts cluster tightly against
    the gap edges.

    Complementary to ``check_number_gaps`` (CV-4): CV-4 flags every
    raw gap above a fixed threshold; CV-4b is tuned for the narrower
    "missing range" pattern auditors care about.
    """
    from audit.rules.gaps import detect_account_number_gaps

    gaps, _stats = detect_account_number_gaps(list(accounts.keys()))

    issues: list[ClassificationIssue] = []
    for gap in gaps:
        issues.append(
            ClassificationIssue(
                account_number=str(gap.next_number),
                account_name=gap.next_account,
                issue_type=ClassificationIssueType.NUMBER_GAP,
                description=(
                    f"Suspicious gap of {gap.gap_size} between accounts "
                    f"{gap.prev_number} and {gap.next_number} in the "
                    f"{gap.category_block_start}-series block — neighbours "
                    f"cluster tightly against both edges."
                ),
                severity=gap.severity,
                confidence=0.80,
                category="",
                suggested_action=(
                    "Review whether the range "
                    f"{gap.prev_number + 1}–{gap.next_number - 1} previously "
                    "contained active accounts that have been renumbered, "
                    "merged, or suppressed."
                ),
            )
        )
    return issues


def run_classification_validation(
    accounts: dict[str, dict[str, float]],
    classifications: dict[str, str],
    gap_threshold: int = DEFAULT_GAP_THRESHOLD,
) -> ClassificationResult:
    """Run all 7 structural classification checks.

    Args:
        accounts: {account_name: {"debit": float, "credit": float}}
        classifications: {account_name: category_string} from classifier
        gap_threshold: minimum gap to flag for CV-4

    Returns:
        ClassificationResult with issues and quality score
    """
    all_issues: list[ClassificationIssue] = []

    # CV-1: Duplicate Account Numbers
    all_issues.extend(check_duplicate_numbers(accounts))

    # CV-2: Orphan Accounts
    all_issues.extend(check_orphan_accounts(accounts))

    # CV-3: Unclassified Accounts
    all_issues.extend(check_unclassified_accounts(accounts, classifications))

    # CV-4: Account Number Gaps (raw threshold)
    all_issues.extend(check_number_gaps(accounts, classifications, gap_threshold))

    # CV-4b (Sprint 632): Forensic suppressed-account gap detector
    all_issues.extend(check_suspicious_sequence_gaps(accounts))

    # CV-5: Inconsistent Naming
    all_issues.extend(check_inconsistent_naming(accounts, classifications))

    # CV-6: Sign Anomalies
    all_issues.extend(check_sign_anomalies(accounts, classifications))

    # CV-7 (Sprint 928): Number/Name Mismatch
    all_issues.extend(check_number_name_mismatch(accounts, classifications))

    # Calculate quality score (100 = perfect, reduced by issues)
    # High = -5, Medium = -3, Low = -1
    penalty = 0.0
    for issue in all_issues:
        if issue.severity == "high":
            penalty += PENALTY_HIGH
        elif issue.severity == "medium":
            penalty += PENALTY_MEDIUM
        else:
            penalty += PENALTY_LOW

    quality_score = max(0.0, 100.0 - penalty)

    # Issue counts by type
    issue_counts: dict[str, int] = {}
    for issue in all_issues:
        key = issue.issue_type.value
        issue_counts[key] = issue_counts.get(key, 0) + 1

    return ClassificationResult(
        issues=all_issues,
        quality_score=quality_score,
        issue_counts=issue_counts,
    )
