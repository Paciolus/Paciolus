"""
Segregation of Duties (SoD) Engine (Sprint 630).

Analyzes a user-role and role-permission matrix against a hardcoded library of
known SoD conflict rules. Per-user risk ranking with mitigating control
suggestions. SoD analysis can support SOC 1, SOX 404 and internal-audit
work; it is not itself required by those frameworks (Sprint 837).

Form/upload-input only — zero-storage compliant. The engine consumes the two
matrices, runs all rules against the effective per-user permission set, and
returns a ranked conflict matrix without persisting anything.

Scope:
- Single matrix per call. Multi-system role bridging is out-of-scope.
- Hardcoded rule library covers common incompatible-duty patterns (a Paciolus
  library informed by general SoD guidance; not a list published by AICPA or
  required by SOX 404).
  Custom rules can be passed in via the `extra_rules` argument.
- Mitigating controls are suggested per rule (compensating-control framework
  per COSO 2013) but are not assessed for operating effectiveness — that
  requires auditor judgment.

Tier gating (Enterprise) is enforced at the route layer, not in the engine.
"""

from __future__ import annotations

import io
from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from shared.filenames import number_cell, safe_csv_writer
from shared.methodology_record import MethodologyRecord, build_methodology_record, ran
from shared.methodology_render import write_methodology_csv


class SodSeverity(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# =============================================================================
# Rule library
# =============================================================================


@dataclass(frozen=True)
class SodRule:
    """A single SoD conflict rule. A user holding ALL `permissions_required`
    triggers the rule. `permissions_alternate` represents an OR-group of
    permissions any one of which counts as the second leg of the conflict.
    """

    code: str  # e.g. "AP-01"
    title: str
    severity: SodSeverity
    permissions_required: frozenset[str]
    permissions_alternate: frozenset[str] = frozenset()
    mitigation: str = ""
    rationale: str = ""

    def matches(self, user_permissions: frozenset[str]) -> bool:
        if not self.permissions_required.issubset(user_permissions):
            return False
        if self.permissions_alternate:
            if not self.permissions_alternate.intersection(user_permissions):
                return False
        return True


# Hardcoded SoD rule library. Permission strings are normalized to
# lowercase / underscore form on ingestion.
DEFAULT_SOD_RULES: tuple[SodRule, ...] = (
    SodRule(
        code="AP-01",
        title="AP: vendor master + invoice creation",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"vendor_create"}),
        permissions_alternate=frozenset({"ap_invoice_create", "ap_invoice_post"}),
        mitigation="Require independent vendor master review report; quarterly attestation.",
        rationale="Allows insertion of fictitious vendor + corresponding invoice.",
    ),
    SodRule(
        code="AP-02",
        title="AP: invoice creation + payment release",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"ap_invoice_create"}),
        permissions_alternate=frozenset({"ap_payment_release", "ap_payment_post"}),
        mitigation="Require dual-signature payment authorization above materiality threshold.",
        rationale="Standard fictitious-invoice fraud pattern.",
    ),
    SodRule(
        code="AP-03",
        title="AP: payment + bank reconciliation",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"ap_payment_release"}),
        permissions_alternate=frozenset({"bank_reconciliation_perform"}),
        mitigation="Independent bank reconciliation by treasury or finance director.",
        rationale="Allows concealment of fraudulent payments via reconciling-item adjustments.",
    ),
    SodRule(
        code="JE-01",
        title="JE: create + post",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"je_create"}),
        permissions_alternate=frozenset({"je_post", "je_approve"}),
        mitigation="Require independent JE approval workflow with auditor sampling.",
        rationale="Self-approved manual JEs bypass review; AS 2401 discusses management override through journal entries.",
    ),
    SodRule(
        code="JE-02",
        title="JE: posting + period close",
        severity=SodSeverity.MEDIUM,
        permissions_required=frozenset({"je_post"}),
        permissions_alternate=frozenset({"period_close_run"}),
        mitigation="Period close performed by controller; reviewed by CFO/finance director.",
        rationale="Allows backdated entries to be posted into a closed period without review.",
    ),
    SodRule(
        code="PR-01",
        title="Payroll: master + payment",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"payroll_employee_create"}),
        permissions_alternate=frozenset({"payroll_payment_release"}),
        mitigation="HR adds employees; payroll only processes for active employees on HR roster.",
        rationale="Enables the ghost-employee fraud pattern (fictitious employees paid through payroll).",
    ),
    SodRule(
        code="PR-02",
        title="Payroll: rate change + payment",
        severity=SodSeverity.MEDIUM,
        permissions_required=frozenset({"payroll_rate_change"}),
        permissions_alternate=frozenset({"payroll_payment_release"}),
        mitigation="Rate changes require HR approval routed through workflow before payroll processes.",
        rationale="Allows unauthorized self-promotion or bonus.",
    ),
    SodRule(
        code="REV-01",
        title="Revenue: customer create + credit memo",
        severity=SodSeverity.MEDIUM,
        permissions_required=frozenset({"customer_create"}),
        permissions_alternate=frozenset({"credit_memo_issue", "credit_memo_approve"}),
        mitigation="Credit memo approval requires manager sign-off above threshold.",
        rationale="Allows write-off of fraudulent receivables to fictitious customers.",
    ),
    SodRule(
        code="REV-02",
        title="Revenue: invoice + cash receipt application",
        severity=SodSeverity.MEDIUM,
        permissions_required=frozenset({"ar_invoice_create"}),
        permissions_alternate=frozenset({"cash_receipt_apply"}),
        mitigation="Lockbox processing or independent cash application by AR clerk.",
        rationale="Allows lapping fraud — applying customer A's payment to customer B.",
    ),
    SodRule(
        code="INV-01",
        title="Inventory: physical custody + accounting record",
        severity=SodSeverity.MEDIUM,
        permissions_required=frozenset({"inventory_physical_custody"}),
        permissions_alternate=frozenset({"inventory_count_adjust", "inventory_write_off"}),
        mitigation="Cycle counts performed by independent counter; significant adjustments require approval.",
        rationale="Allows concealment of theft through ledger adjustments.",
    ),
    SodRule(
        code="ADM-01",
        title="System: user admin + transactional access",
        severity=SodSeverity.HIGH,
        permissions_required=frozenset({"user_admin"}),
        permissions_alternate=frozenset(
            {
                "ap_invoice_create",
                "je_create",
                "payroll_payment_release",
                "credit_memo_issue",
            }
        ),
        mitigation="System administrators should not hold any transactional permissions in the same instance.",
        rationale="Admin can modify their own access, defeating any other SoD control.",
    ),
)


# Sprint 1101 (pre-launch order 22): the score, named so the engine and the methodology record read
# the same value. All are Paciolus conventions. Changing one changes the methodology version.
SEVERITY_POINTS = {SodSeverity.HIGH: 3.0, SodSeverity.MEDIUM: 2.0, SodSeverity.LOW: 1.0}
HIGH_TIER_SCORE = 6
MODERATE_TIER_SCORE = 3


@dataclass(frozen=True)
class SodSettings:
    """What a caller can add to one run: its own rules, by code, title and severity."""

    extra_rules: tuple[str, ...] = ()


# =============================================================================
# Inputs / outputs
# =============================================================================


@dataclass
class UserRoleAssignment:
    user_id: str
    user_name: str
    role_codes: list[str]


@dataclass
class RolePermission:
    role_code: str
    permissions: list[str]


@dataclass
class SodConflict:
    user_id: str
    user_name: str
    rule_code: str
    rule_title: str
    severity: SodSeverity
    triggering_permissions: list[str]
    triggering_roles: list[str]
    mitigation: str
    rationale: str

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "rule_code": self.rule_code,
            "rule_title": self.rule_title,
            "severity": self.severity.value,
            "triggering_permissions": sorted(self.triggering_permissions),
            "triggering_roles": sorted(self.triggering_roles),
            "mitigation": self.mitigation,
            "rationale": self.rationale,
        }


@dataclass
class UserSodSummary:
    user_id: str
    user_name: str
    conflict_count: int
    high_severity_count: int
    medium_severity_count: int
    low_severity_count: int
    risk_score: float  # high*3 + med*2 + low*1
    risk_tier: str  # "high" | "moderate" | "low"
    # Sprint 833: why the tier differs from what the score alone would give.
    # None when the tier is simply the score band.
    risk_tier_reason: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "conflict_count": self.conflict_count,
            "high_severity_count": self.high_severity_count,
            "medium_severity_count": self.medium_severity_count,
            "low_severity_count": self.low_severity_count,
            "risk_score": round(self.risk_score, 2),
            "risk_tier": self.risk_tier,
            "risk_tier_reason": self.risk_tier_reason,
        }


@dataclass
class SodResult:
    conflicts: list[SodConflict]
    user_summaries: list[UserSodSummary]
    rules_evaluated: int
    users_evaluated: int
    users_with_conflicts: int
    high_risk_users: int
    # Sprint 827 (D2): permissions in the matrix that no rule mentions. A
    # matrix written "AP-INVOICE-CREATE" or "ap.invoice.create" matched nothing
    # and produced a clean result indistinguishable from a genuinely clean one.
    unmatched_permissions: list[str] = field(default_factory=list)
    methodology: Optional[MethodologyRecord] = None  # Sprint 1101: what this run applied

    def to_dict(self) -> dict:
        return {
            **({"methodology": self.methodology.to_dict()} if self.methodology is not None else {}),
            "unmatched_permissions": list(self.unmatched_permissions),
            "conflicts": [c.to_dict() for c in self.conflicts],
            "user_summaries": [u.to_dict() for u in self.user_summaries],
            "rules_evaluated": self.rules_evaluated,
            "users_evaluated": self.users_evaluated,
            "users_with_conflicts": self.users_with_conflicts,
            "high_risk_users": self.high_risk_users,
        }


# =============================================================================
# Engine
# =============================================================================


def _normalize(value: str) -> str:
    return value.strip().lower().replace(" ", "_")


def _build_role_map(role_permissions: Iterable[RolePermission]) -> dict[str, frozenset[str]]:
    # Sprint 827 (D1): union, not overwrite. A long-format matrix lists one
    # role per row per permission; overwriting kept only the last row, so a
    # role holding both halves of a conflict across two rows showed none.
    result: dict[str, set[str]] = {}
    for rp in role_permissions:
        result.setdefault(_normalize(rp.role_code), set()).update(_normalize(p) for p in rp.permissions if p.strip())
    return {role: frozenset(perms) for role, perms in result.items()}


def _merge_users(user_assignments: Iterable[UserRoleAssignment]) -> list[UserRoleAssignment]:
    """One assignment per user (Sprint 827, D1).

    A user listed on several rows — one role each — is one person holding all
    of those roles. Evaluated row by row, AP_CLERK on one row and AP_MANAGER on
    the next were two conflict-free "users" instead of one with a conflict.
    """
    merged: dict[str, UserRoleAssignment] = {}
    for user in user_assignments:
        key = user.user_id.strip().lower()
        if key in merged:
            existing = merged[key]
            existing.role_codes = [*existing.role_codes, *(r for r in user.role_codes if r not in existing.role_codes)]
        else:
            merged[key] = UserRoleAssignment(user.user_id, user.user_name, list(user.role_codes))
    return list(merged.values())


def _effective_permissions(
    user: UserRoleAssignment,
    role_map: dict[str, frozenset[str]],
) -> tuple[frozenset[str], dict[str, list[str]]]:
    """Resolve the effective permission set for a user across all assigned
    roles. Returns (permissions, permission → roles map).
    """
    permissions: set[str] = set()
    perm_to_roles: dict[str, list[str]] = {}
    for role_code in user.role_codes:
        normalized_role = _normalize(role_code)
        role_perms = role_map.get(normalized_role, frozenset())
        for perm in role_perms:
            permissions.add(perm)
            perm_to_roles.setdefault(perm, []).append(normalized_role)
    return frozenset(permissions), perm_to_roles


def _risk_tier(score: float) -> str:
    """Score band only. See `_tier_user` for the HIGH-conflict floor."""
    if score >= HIGH_TIER_SCORE:
        return "high"
    if score >= MODERATE_TIER_SCORE:
        return "moderate"
    return "low"


HIGH_CONFLICT_TIER_REASON = "Tiered high: at least one HIGH-severity conflict"

_TIER_RANK = {"high": 2, "moderate": 1, "low": 0}


def _tier_user(score: float, high_count: int) -> tuple[str, Optional[str]]:
    """Resolve a user's risk tier and, when it is not the plain score band, why.

    Sprint 833 (CEO decision, Sprint 827 item D2): any HIGH-severity conflict
    tiers the user "high" regardless of total score. Under the score bands
    alone a user with a single HIGH conflict scored 3 and read "moderate",
    understating a combination such as create-and-post journal entries.

    Basis: COSO 2013 Internal Control -- Integrated Framework, Control
    Activities component (Principle 10), treats segregation of incompatible
    duties as a control activity that reduces the risk of error or fraud --
    which is why a single incompatible combination matters on its own. The
    tier floor itself (one HIGH conflict => "high") is a Paciolus convention;
    COSO does not prescribe risk tiers or scoring. The numeric score is
    unchanged so rankings within a tier still reflect conflict volume.
    """
    band = _risk_tier(score)
    if high_count > 0 and band != "high":
        return "high", HIGH_CONFLICT_TIER_REASON
    return band, None


def analyze_segregation_of_duties(
    user_assignments: Iterable[UserRoleAssignment],
    role_permissions: Iterable[RolePermission],
    *,
    extra_rules: Optional[Iterable[SodRule]] = None,
) -> SodResult:
    """Run the SoD checker against the supplied matrices.

    Returns a SodResult with a per-conflict listing and a per-user risk
    ranking. Users with no conflicts are still included in the per-user
    summary with a 'low' risk tier.
    """
    from shared.methodology_specs import SPECS  # the specs read the engines' constants

    extra = list(extra_rules or [])
    rules: list[SodRule] = [*DEFAULT_SOD_RULES, *extra]

    role_map = _build_role_map(role_permissions)

    conflicts: list[SodConflict] = []
    summaries: list[UserSodSummary] = []
    users_evaluated = 0
    users_with_conflicts = 0
    high_risk_users = 0

    for user in _merge_users(user_assignments):
        users_evaluated += 1
        permissions, perm_to_roles = _effective_permissions(user, role_map)
        user_conflicts: list[SodConflict] = []
        for rule in rules:
            if not rule.matches(permissions):
                continue
            triggering_perms = sorted(
                rule.permissions_required.union(rule.permissions_alternate.intersection(permissions))
            )
            triggering_roles_set: set[str] = set()
            for perm in triggering_perms:
                for r in perm_to_roles.get(perm, []):
                    triggering_roles_set.add(r)
            user_conflicts.append(
                SodConflict(
                    user_id=user.user_id,
                    user_name=user.user_name,
                    rule_code=rule.code,
                    rule_title=rule.title,
                    severity=rule.severity,
                    triggering_permissions=triggering_perms,
                    triggering_roles=sorted(triggering_roles_set),
                    mitigation=rule.mitigation,
                    rationale=rule.rationale,
                )
            )
        conflicts.extend(user_conflicts)

        high_count = sum(1 for c in user_conflicts if c.severity == SodSeverity.HIGH)
        med_count = sum(1 for c in user_conflicts if c.severity == SodSeverity.MEDIUM)
        low_count = sum(1 for c in user_conflicts if c.severity == SodSeverity.LOW)
        score = (
            high_count * SEVERITY_POINTS[SodSeverity.HIGH]
            + med_count * SEVERITY_POINTS[SodSeverity.MEDIUM]
            + low_count * SEVERITY_POINTS[SodSeverity.LOW]
        )
        tier, tier_reason = _tier_user(score, high_count)

        if user_conflicts:
            users_with_conflicts += 1
        if tier == "high":
            high_risk_users += 1

        summaries.append(
            UserSodSummary(
                user_id=user.user_id,
                user_name=user.user_name,
                conflict_count=len(user_conflicts),
                high_severity_count=high_count,
                medium_severity_count=med_count,
                low_severity_count=low_count,
                risk_score=score,
                risk_tier=tier,
                risk_tier_reason=tier_reason,
            )
        )

    # Tier first so a floored "high" user never ranks below a "moderate" one
    # with a larger score (e.g. one HIGH = 3 vs two MEDIUM = 4).
    summaries.sort(key=lambda s: (_TIER_RANK[s.risk_tier], s.risk_score, s.conflict_count), reverse=True)

    rule_permissions = {p for rule in rules for p in (*rule.permissions_required, *rule.permissions_alternate)}
    matrix_permissions = {p for perms in role_map.values() for p in perms}

    return SodResult(
        conflicts=conflicts,
        user_summaries=summaries,
        rules_evaluated=len(rules),
        users_evaluated=users_evaluated,
        users_with_conflicts=users_with_conflicts,
        high_risk_users=high_risk_users,
        unmatched_permissions=sorted(matrix_permissions - rule_permissions),
        methodology=build_methodology_record(
            SPECS["sod_checker"],
            SodSettings(tuple(f"{r.code} {r.title}"[:180] + f" ({r.severity.value})" for r in extra)),
            ran(*(r.code for r in DEFAULT_SOD_RULES)),
        ),
    )


# =============================================================================
# CSV export
# =============================================================================


def sod_result_to_csv(result: SodResult, methodology: Optional[dict[str, Any]] = None) -> str:
    buffer = io.StringIO()
    writer = safe_csv_writer(buffer)

    writer.writerow(["USER RISK SUMMARY"])
    writer.writerow(
        ["User ID", "User Name", "Conflicts", "High", "Medium", "Low", "Risk Score", "Risk Tier", "Tier Basis"]
    )
    for summary in result.user_summaries:
        writer.writerow(
            [
                summary.user_id,
                summary.user_name,
                summary.conflict_count,
                summary.high_severity_count,
                summary.medium_severity_count,
                summary.low_severity_count,
                number_cell(summary.risk_score, ".2f"),
                summary.risk_tier,
                summary.risk_tier_reason or "",
            ]
        )

    writer.writerow([])
    writer.writerow(["CONFLICTS"])
    writer.writerow(
        [
            "User ID",
            "User Name",
            "Rule",
            "Title",
            "Severity",
            "Triggering Permissions",
            "Triggering Roles",
            "Mitigation",
        ]
    )
    for conflict in result.conflicts:
        writer.writerow(
            [
                conflict.user_id,
                conflict.user_name,
                conflict.rule_code,
                conflict.rule_title,
                conflict.severity.value,
                ", ".join(conflict.triggering_permissions),
                ", ".join(conflict.triggering_roles),
                conflict.mitigation,
            ]
        )
    write_methodology_csv(writer, methodology)
    return buffer.getvalue()
