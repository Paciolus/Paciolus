"""Erasure reaches every place a user's data lives.

``test_account_erasure.py`` checks a fixed list of tables, so a new table that
holds a user ID or an email would never be noticed. This file walks
``Base.metadata`` after ``import_all_models()``: every column with a foreign key
to ``users.id`` or ``organizations.id``, and every column named ``user_id``,
``*_user_id`` or ``*email*``, must have an explicit treatment below. A new
table fails ``test_every_user_linked_column_is_classified`` until someone
decides what erasure does with it.

It then populates one account of each shape (personal, firm owner alone, firm
member), erases it, and checks that no "deleted" or "nulled" column still
points at it, and that the rows behind each "nulled" column survive.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import func, select

from database import Base
from model_registry import import_all_models

DELETED = "deleted"  # the row goes with the account (or with a firm it owns)
NULLED = "nulled"  # the row stays; the column is cleared
REASSIGNED = "reassigned"  # the row stays; the column passes to someone else
KEPT = "kept"  # the row stays as it is; the reason says why

# One line per column: treatment and the reason for it.
CLASSIFICATION: dict[str, tuple[str, str]] = {
    # --- deleted with the account -------------------------------------------------
    "users.email": (DELETED, "the account row"),
    "users.pending_email": (DELETED, "the account row"),
    "users.email_verification_sent_at": (DELETED, "the account row"),
    "users.email_verified_at": (DELETED, "the account row"),
    "users.organization_id": (DELETED, "the account row; members of a firm the user owns are unlinked first"),
    "activity_logs.user_id": (DELETED, "the user's own audit records (Sprint 844 approval)"),
    "diagnostic_summaries.user_id": (DELETED, "the user's own records (Sprint 844 approval)"),
    "tool_activities.user_id": (DELETED, "the user's tool history"),
    "tool_sessions.user_id": (DELETED, "saved tool sessions"),
    "refresh_tokens.user_id": (DELETED, "sessions"),
    "email_verification_tokens.user_id": (DELETED, "tokens"),
    "password_reset_tokens.user_id": (DELETED, "tokens"),
    "export_shares.user_id": (DELETED, "the share row and its R2 object"),
    "export_shares.organization_id": (DELETED, "shares of a firm the user owns, row and R2 object"),
    "upload_usage_events.user_id": (DELETED, "usage counters"),
    "subscriptions.user_id": (DELETED, "local subscription row (Stripe keeps its records)"),
    "checkout_attempts.user_id": (DELETED, "by the database's ON DELETE CASCADE"),
    "promo_redemptions.user_id": (DELETED, "by the database's ON DELETE CASCADE"),
    "follow_up_item_comments.user_id": (DELETED, "the user's comments"),
    "team_activity_logs.user_id": (DELETED, "the user's firm activity"),
    "team_activity_logs.organization_id": (DELETED, "activity of a firm the user owns"),
    "organization_members.user_id": (DELETED, "the user's membership"),
    "organization_members.organization_id": (DELETED, "memberships of a firm the user owns"),
    "organizations.owner_user_id": (DELETED, "a firm the user owns (refused while it has other members)"),
    "organization_invites.organization_id": (DELETED, "invites of a firm the user owns"),
    "firm_branding.organization_id": (DELETED, "branding of a firm the user owns, row and S3 logo"),
    "clients.organization_id": (DELETED, "every client of a firm the user owns"),
    "engagements.created_by": (
        DELETED,
        "engagements under the user's clients; elsewhere refused (ERASURE_FOREIGN_ENGAGEMENTS)",
    ),
    "analytical_expectations.created_by": (
        DELETED,
        "in the user's engagements; elsewhere refused (ERASURE_FOREIGN_ENTRIES)",
    ),
    "uncorrected_misstatements.created_by": (
        DELETED,
        "in the user's engagements; elsewhere refused (ERASURE_FOREIGN_ENTRIES)",
    ),
    # --- reassigned -------------------------------------------------------------------
    "clients.user_id": (
        REASSIGNED,
        "personal clients are deleted; a client in a firm the user doesn't own passes to the firm owner",
    ),
    # --- nulled, row kept ---------------------------------------------------------------
    "activity_logs.archived_by": (NULLED, "someone else's record"),
    "diagnostic_summaries.archived_by": (NULLED, "someone else's record"),
    "engagements.completed_by": (NULLED, "someone else's engagement"),
    "analytical_expectations.actual_captured_by": (NULLED, "someone else's workpaper"),
    "analytical_expectations.updated_by": (NULLED, "someone else's workpaper"),
    "analytical_expectations.archived_by": (NULLED, "someone else's workpaper"),
    "uncorrected_misstatements.updated_by": (NULLED, "someone else's workpaper"),
    "uncorrected_misstatements.archived_by": (NULLED, "someone else's workpaper"),
    "tool_runs.archived_by": (NULLED, "someone else's tool run"),
    "follow_up_items.assigned_to": (NULLED, "someone else's follow-up"),
    "follow_up_items.archived_by": (NULLED, "someone else's follow-up"),
    "follow_up_item_comments.archived_by": (NULLED, "someone else's comment"),
    "organization_invites.accepted_by_user_id": (NULLED, "an invite in a firm the user doesn't own"),
    "organization_invites.invited_by_user_id": (NULLED, "an invite in a firm the user doesn't own"),
    "organization_members.invited_by_user_id": (NULLED, "a colleague's membership"),
    "billing_events.user_id": (NULLED, "revenue history, no personal data once unlinked"),
    "security_events.user_id": (NULLED, "by ON DELETE SET NULL; the security log is kept 365 days"),
    # --- kept -----------------------------------------------------------------------------
    "admin_audit_logs.admin_user_id": (KEPT, "only superadmins act; erasure refuses superadmins (ERASURE_SUPERADMIN)"),
    "admin_audit_logs.target_user_id": (
        KEPT,
        "append-only admin log; integer with no foreign key; protected by no_hard_delete",
    ),
    "impersonation_revocations.revoked_by_user_id": (
        KEPT,
        "only superadmins act, and erasure refuses them; the row is deleted once the token has expired",
    ),
    "preview_purge_requests.user_id": (KEPT, "written by the erasure itself to purge previews; expires on its own"),
    "organization_invites.invitee_email": (
        KEPT,
        "an invite in a firm the user doesn't own stays; owned firms' invites are deleted",
    ),
    "waitlist_signups.email": (KEPT, "not linked to an account"),
}


def _is_user_linked(column: Any) -> bool:
    targets = {fk.target_fullname for fk in column.foreign_keys}
    name = column.name
    return (
        bool(targets & {"users.id", "organizations.id"})
        or name == "user_id"
        or name.endswith("_user_id")
        or "email" in name
    )


def _user_linked_columns() -> dict[str, Any]:
    import_all_models()
    return {
        f"{table_name}.{column.name}": column
        for table_name, table in Base.metadata.tables.items()
        for column in table.columns
        if _is_user_linked(column)
    }


def test_every_user_linked_column_is_classified():
    found = set(_user_linked_columns())
    missing = sorted(found - set(CLASSIFICATION))
    stale = sorted(set(CLASSIFICATION) - found)
    assert not missing, f"decide what erasure does with: {missing}"
    assert not stale, f"classified columns that no longer exist: {stale}"


def test_every_classification_has_a_reason():
    for key, (treatment, reason) in CLASSIFICATION.items():
        assert treatment in {DELETED, NULLED, REASSIGNED, KEPT}, key
        assert reason.strip(), key


def test_every_nullable_user_ref_in_the_service_is_classified_nulled():
    from services.account_erasure import _NULLABLE_USER_REFS

    for table, column in _NULLABLE_USER_REFS:
        assert CLASSIFICATION[f"{table}.{column}"][0] == NULLED, (table, column)


# ---------------------------------------------------------------------------
# Populated erasure: one account of each shape
# ---------------------------------------------------------------------------

NOW = datetime.now(UTC)


def _count(db, table: str, column: str, value: Any) -> int:
    t = Base.metadata.tables[table]
    return int(db.execute(select(func.count()).select_from(t).where(t.c[column] == value)).scalar() or 0)


def _expectation(db, engagement_id: int, author_id: int, **extra):
    from analytical_expectations_model import AnalyticalExpectation, ExpectationTargetType

    row = AnalyticalExpectation(
        engagement_id=engagement_id,
        procedure_target_type=ExpectationTargetType.ACCOUNT,
        procedure_target_label="Revenue",
        expected_value=Decimal("1000.00"),
        precision_threshold_amount=Decimal("50.00"),
        corroboration_basis_text="Prior period",
        corroboration_tags_json='["prior_period"]',
        created_by=author_id,
        **extra,
    )
    db.add(row)
    return row


def _misstatement(db, engagement_id: int, author_id: int, **extra):
    from uncorrected_misstatements_model import (
        MisstatementClassification,
        MisstatementSourceType,
        UncorrectedMisstatement,
    )

    row = UncorrectedMisstatement(
        engagement_id=engagement_id,
        source_type=MisstatementSourceType.ADJUSTING_ENTRY_PASSED,
        source_reference="AJE-1",
        description="Cut-off",
        classification=MisstatementClassification.FACTUAL,
        created_by=author_id,
        **extra,
    )
    db.add(row)
    return row


def _activity_log(user_id: int, **extra):
    from models import ActivityLog

    return ActivityLog(
        user_id=user_id,
        filename_hash="abc",
        record_count=1,
        total_debits=1,
        total_credits=1,
        materiality_threshold=1,
        was_balanced=True,
        **extra,
    )


@pytest.fixture
def world(
    db_session,
    make_user,
    make_client,
    make_engagement,
    make_tool_run,
    make_follow_up_item,
    make_comment,
    make_refresh_token,
):
    """A personal account, a firm owner alone, a firm member, and a bystander firm whose rows they touched."""
    from dunning_model import DunningEpisode
    from export_share_model import ExportShare
    from firm_branding_model import FirmBranding
    from models import (
        DiagnosticSummary,
        EmailVerificationToken,
        PasswordResetToken,
        ToolActivity,
    )
    from organization_model import Organization, OrganizationInvite, OrganizationMember, OrgRole
    from security_event_model import SecurityEvent
    from subscription_model import (
        BillingEvent,
        BillingEventType,
        BillingInterval,
        CheckoutAttempt,
        PromoRedemption,
        Subscription,
        SubscriptionStatus,
    )
    from team_activity_model import TeamActionType, TeamActivityLog
    from tool_session_model import ToolSession
    from upload_usage_model import UploadUsageEvent

    db = db_session
    personal = make_user(email="shape_personal_1063@example.com")
    firm_owner = make_user(email="shape_owner_1063@example.com")
    member = make_user(email="shape_member_1063@example.com")
    bystander = make_user(email="shape_bystander_1063@example.com")
    personal.pending_email = "shape_personal_new_1063@example.com"

    # Bystander's firm, which the member belongs to.
    other_firm = Organization(name="Other firm 1063", slug="other-firm-1063", owner_user_id=bystander.id)
    owned_firm = Organization(name="Owned firm 1063", slug="owned-firm-1063", owner_user_id=firm_owner.id)
    db.add_all([other_firm, owned_firm])
    db.flush()
    db.add(OrganizationMember(organization_id=other_firm.id, user_id=bystander.id, role=OrgRole.OWNER))
    db.add(OrganizationMember(organization_id=other_firm.id, user_id=member.id, role=OrgRole.MEMBER))
    db.add(OrganizationMember(organization_id=owned_firm.id, user_id=firm_owner.id, role=OrgRole.OWNER))
    bystander.organization_id = other_firm.id
    member.organization_id = other_firm.id
    firm_owner.organization_id = owned_firm.id
    db.flush()

    # Everything a user can own, for each shape.
    for i, user in enumerate((personal, firm_owner, member)):
        client = make_client(user=user, name=f"Own client {i}")
        if user is member:
            client.organization_id = other_firm.id  # a firm client the member created
        if user is firm_owner:
            client.organization_id = owned_firm.id
        db.flush()
        own_client = client if user is not member else make_client(user=member, name="Member personal client")
        engagement = make_engagement(client=own_client, user=user)
        run = make_tool_run(engagement=engagement)
        item = make_follow_up_item(engagement=engagement, tool_run=run)
        make_comment(follow_up_item=item, user=user)
        make_refresh_token(user=user)
        _expectation(db, engagement.id, user.id)
        _misstatement(db, engagement.id, user.id)
        db.add(DiagnosticSummary(client_id=own_client.id, user_id=user.id))
        db.add(_activity_log(user.id))
        db.add(ToolActivity(user_id=user.id, tool_name="trial_balance", engagement_id=engagement.id))
        db.add(ToolSession(user_id=user.id, tool_name="currency_rates", session_data="{}"))
        db.add(EmailVerificationToken(user_id=user.id, token_hash=f"{i:064d}", expires_at=NOW + timedelta(days=1)))
        db.add(PasswordResetToken(user_id=user.id, token_hash=f"{i + 10:064d}", expires_at=NOW + timedelta(hours=1)))
        db.add(UploadUsageEvent(user_id=user.id, tool_name="trial_balance"))
        db.add(BillingEvent(user_id=user.id, event_type=BillingEventType.SUBSCRIPTION_CREATED))
        db.add(SecurityEvent(event_type="login_failed", user_id=user.id))
        db.add(CheckoutAttempt(user_id=user.id, tier="solo", billing_interval="monthly"))
        db.add(PromoRedemption(user_id=user.id, promo_code=f"PROMO{i}"))
        sub = Subscription(
            user_id=user.id, tier="solo", status=SubscriptionStatus.CANCELED, billing_interval=BillingInterval.MONTHLY
        )
        db.add(sub)
        db.flush()
        db.add(DunningEpisode(subscription_id=sub.id))
        db.add(
            ExportShare(
                user_id=user.id,
                share_token_hash=f"{i + 20:064d}",
                tool_name="trial_balance",
                export_format="pdf",
                export_data=b"x",
                expires_at=NOW + timedelta(hours=1),
            )
        )

    # The firm owner's firm-wide rows.
    db.add(FirmBranding(organization_id=owned_firm.id))
    db.add(
        OrganizationInvite(
            organization_id=owned_firm.id,
            invite_token_hash="a" * 64,
            invitee_email="inv1063@example.com",
            invited_by_user_id=firm_owner.id,
        )
    )
    db.add(TeamActivityLog(organization_id=owned_firm.id, user_id=firm_owner.id, action_type=TeamActionType.UPLOAD))
    db.add(
        ExportShare(
            user_id=firm_owner.id,
            organization_id=owned_firm.id,
            share_token_hash="b" * 64,
            tool_name="trial_balance",
            export_format="pdf",
            export_data=b"x",
            expires_at=NOW + timedelta(hours=1),
        )
    )
    # The member's rows in the bystander's firm.
    db.add(TeamActivityLog(organization_id=other_firm.id, user_id=member.id, action_type=TeamActionType.UPLOAD))
    db.add(
        OrganizationInvite(
            organization_id=other_firm.id,
            invite_token_hash="c" * 64,
            invitee_email="colleague1063@example.com",
            invited_by_user_id=member.id,
            accepted_by_user_id=member.id,
        )
    )

    # Bystander records each erasable user touched (the "nulled" columns).
    by_client = make_client(user=bystander, name="Bystander client")
    by_client.organization_id = other_firm.id
    db.flush()
    by_engagement = make_engagement(client=by_client, user=bystander)
    by_run = make_tool_run(engagement=by_engagement)
    by_item = make_follow_up_item(engagement=by_engagement, tool_run=by_run)
    by_comment = make_comment(follow_up_item=by_item, user=bystander)
    touched = {}
    for user in (personal, firm_owner, member):
        uid = user.id
        log = _activity_log(bystander.id, archived_by=uid)
        summary = DiagnosticSummary(client_id=by_client.id, user_id=bystander.id, archived_by=uid)
        db.add_all([log, summary])
        exp = _expectation(db, by_engagement.id, bystander.id, actual_captured_by=uid, updated_by=uid, archived_by=uid)
        mis = _misstatement(db, by_engagement.id, bystander.id, updated_by=uid, archived_by=uid)
        db.flush()
        touched[uid] = {
            "activity_logs": log.id,
            "diagnostic_summaries": summary.id,
            "analytical_expectations": exp.id,
            "uncorrected_misstatements": mis.id,
        }
    # One user per single-valued column on the shared bystander rows.
    by_engagement.completed_by = personal.id
    by_run.archived_by = personal.id
    by_item.assigned_to = firm_owner.id
    by_item.archived_by = member.id
    by_comment.archived_by = personal.id
    membership = db.query(OrganizationMember).filter(OrganizationMember.user_id == bystander.id).one()
    membership.invited_by_user_id = member.id
    db.commit()
    return {
        "db": db,
        "shapes": {"personal": personal, "firm_owner": firm_owner, "member": member},
        "owned_firm_id": owned_firm.id,
        "other_firm_id": other_firm.id,
        "bystander_id": bystander.id,
        "touched": touched,
        "shared": {
            "engagements": by_engagement.id,
            "tool_runs": by_run.id,
            "follow_up_items": by_item.id,
            "follow_up_item_comments": by_comment.id,
        },
    }


def _row_exists(db, table: str, row_id: int) -> bool:
    return _count(db, table, "id", row_id) == 1


@pytest.mark.parametrize("shape", ["personal", "firm_owner", "member"])
def test_erasure_leaves_nothing_pointing_at_the_account(world, shape):
    from services.account_erasure import erase_account

    db = world["db"]
    user = world["shapes"][shape]
    uid = user.id
    org_values = {world["owned_firm_id"]} if shape == "firm_owner" else set()
    security_before = _count(db, "security_events", "event_type", "login_failed")
    billing_before = int(db.execute(select(func.count()).select_from(Base.metadata.tables["billing_events"])).scalar())

    erase_account(db, user)

    columns = _user_linked_columns()
    for key, (treatment, _reason) in CLASSIFICATION.items():
        table, column = key.split(".")
        if treatment == KEPT or table == "users":
            continue
        targets = {fk.target_fullname for fk in columns[key].foreign_keys}
        if "organizations.id" in targets:
            for org_id in org_values:
                assert _count(db, table, column, org_id) == 0, f"{key} still points at the erased firm"
        elif "email" not in column:
            assert _count(db, table, column, uid) == 0, f"{key} still points at the erased {shape}"

    assert _count(db, "users", "id", uid) == 0
    assert _count(db, "users", "email", f"shape_{'owner' if shape == 'firm_owner' else shape}_1063@example.com") == 0

    # The rows behind every "nulled" column survive.
    for table, row_id in world["touched"][uid].items():
        assert _row_exists(db, table, row_id), (table, shape)
    for table, row_id in world["shared"].items():
        assert _row_exists(db, table, row_id), (table, shape)
    assert _count(db, "security_events", "event_type", "login_failed") == security_before
    assert (
        int(db.execute(select(func.count()).select_from(Base.metadata.tables["billing_events"])).scalar())
        == billing_before
    )

    # Rows owned by others are untouched.
    assert _count(db, "users", "id", world["bystander_id"]) == 1
    assert _count(db, "organizations", "id", world["other_firm_id"]) == 1


def test_the_members_firm_client_passes_to_the_firm_owner(world):
    from services.account_erasure import erase_account

    db = world["db"]
    member = world["shapes"]["member"]
    clients = Base.metadata.tables["clients"]
    firm_client = db.execute(
        select(clients.c.id).where(clients.c.user_id == member.id, clients.c.organization_id == world["other_firm_id"])
    ).scalar_one()
    erase_account(db, member)
    owner = db.execute(select(clients.c.user_id).where(clients.c.id == firm_client)).scalar_one()
    assert owner == world["bystander_id"]


def test_cascade_only_tables_are_emptied_in_the_test_database(world, db_engine):
    """checkout_attempts and promo_redemptions are deleted only by ON DELETE CASCADE.

    The test database enforces foreign keys (SQLite PRAGMA foreign_keys=ON, or
    PostgreSQL), so this proves the cascade runs; erase_account names neither.
    """
    from services.account_erasure import erase_account

    db = world["db"]
    if db_engine.dialect.name == "sqlite":
        assert db.execute(select(func.count()).select_from(Base.metadata.tables["users"])).scalar() is not None
        assert db.connection().exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
    user = world["shapes"]["personal"]
    uid = user.id
    assert _count(db, "checkout_attempts", "user_id", uid) == 1
    assert _count(db, "promo_redemptions", "user_id", uid) == 1
    erase_account(db, user)
    assert _count(db, "checkout_attempts", "user_id", uid) == 0
    assert _count(db, "promo_redemptions", "user_id", uid) == 0
