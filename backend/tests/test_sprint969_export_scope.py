"""Sprint 969 (council 2026-12-15, G-05): the account data export respects firm membership.

A removed firm member kept ``clients.user_id`` on firm clients they had
created (Sprint 853), and the export dumped every engagement, misstatement,
follow-up and tool run under those clients, colleagues' later work included.
Now a whole client tree is exported only while the member can still reach the
client; otherwise only what the member authored.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

import pytest

from analytical_expectations_model import AnalyticalExpectation, ExpectationTargetType
from organization_model import Organization, OrganizationMember, OrgRole
from services.account_erasure import export_account


@pytest.fixture
def firm(db_session, make_user):
    owner = make_user(email="owner969@example.com")
    member = make_user(email="member969@example.com")
    org = Organization(name="Firm 969", slug="firm-969", owner_user_id=owner.id)
    db_session.add(org)
    db_session.flush()
    db_session.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role=OrgRole.OWNER))
    db_session.add(OrganizationMember(organization_id=org.id, user_id=member.id, role=OrgRole.MEMBER))
    owner.organization_id = org.id
    member.organization_id = org.id
    db_session.flush()
    return {"org": org, "owner": owner, "member": member}


def _expectation(db_session, engagement, author, label: str) -> AnalyticalExpectation:
    exp = AnalyticalExpectation(
        engagement_id=engagement.id,
        procedure_target_type=ExpectationTargetType.ACCOUNT,
        procedure_target_label=label,
        expected_value=Decimal("1000.00"),
        precision_threshold_amount=Decimal("50.00"),
        corroboration_basis_text="Prior-period comparison",
        corroboration_tags_json='["prior_period"]',
        created_by=author.id,
    )
    db_session.add(exp)
    db_session.flush()
    return exp


@pytest.fixture
def firm_work(db_session, firm, make_client, make_engagement, make_tool_run, make_follow_up_item):
    """A firm client the member created, with the member's work and the owner's later work."""
    client = make_client(user=firm["member"], name="Firm Client 969")
    client.organization_id = firm["org"].id
    db_session.flush()

    members_engagement = make_engagement(client=client)  # created_by = the member (the client's creator)
    members_expectation = _expectation(db_session, members_engagement, firm["member"], "Member revenue")

    owners_engagement = make_engagement(client=client)
    owners_engagement.created_by = firm["owner"].id
    owners_expectation = _expectation(db_session, owners_engagement, firm["owner"], "Owner payroll")
    owners_run = make_tool_run(engagement=owners_engagement)
    owners_item = make_follow_up_item(engagement=owners_engagement, description="Owner follow-up 969")
    db_session.commit()
    return {
        "client": client,
        "members_engagement": members_engagement,
        "members_expectation": members_expectation,
        "owners_engagement": owners_engagement,
        "owners_expectation": owners_expectation,
        "owners_run": owners_run,
        "owners_item": owners_item,
    }


def _ids(data: dict, key: str) -> set[int]:
    return {row["id"] for row in data[key]}


def _remove_member(db_session, firm) -> None:
    db_session.query(OrganizationMember).filter(OrganizationMember.user_id == firm["member"].id).delete()
    firm["member"].organization_id = None
    db_session.commit()


def test_current_member_gets_the_whole_client_they_created(db_session, firm, firm_work):
    data = export_account(db_session, firm["member"])

    assert _ids(data, "engagements") == {firm_work["members_engagement"].id, firm_work["owners_engagement"].id}
    assert firm_work["owners_expectation"].id in _ids(data, "analytical_expectations")
    assert firm_work["owners_run"].id in _ids(data, "tool_runs")
    assert firm_work["owners_item"].id in _ids(data, "follow_up_items")


def test_removed_member_gets_only_what_they_authored(db_session, firm, firm_work):
    _remove_member(db_session, firm)

    data = export_account(db_session, firm["member"])

    # Their own records stay in their download.
    assert firm_work["client"].id in _ids(data, "clients")
    assert _ids(data, "engagements") == {firm_work["members_engagement"].id}
    assert _ids(data, "analytical_expectations") == {firm_work["members_expectation"].id}
    # The firm's work on that client does not.
    assert firm_work["owners_run"].id not in _ids(data, "tool_runs")
    assert firm_work["owners_item"].id not in _ids(data, "follow_up_items")
    text = repr(data)
    assert "Owner payroll" not in text
    assert "Owner follow-up 969" not in text


def test_member_of_another_firm_now_gets_only_what_they_authored(db_session, firm, firm_work, make_user):
    """Moving to a different firm does not bring the old firm's work along."""
    _remove_member(db_session, firm)
    other_owner = make_user(email="other969@example.com")
    other = Organization(name="Other 969", slug="other-969", owner_user_id=other_owner.id)
    db_session.add(other)
    db_session.flush()
    db_session.add(OrganizationMember(organization_id=other.id, user_id=firm["member"].id, role=OrgRole.MEMBER))
    firm["member"].organization_id = other.id
    db_session.commit()

    data = export_account(db_session, firm["member"])

    assert _ids(data, "engagements") == {firm_work["members_engagement"].id}
    assert firm_work["owners_run"].id not in _ids(data, "tool_runs")


def test_archived_firm_client_exports_only_authored_records(db_session, firm, firm_work):
    firm_work["client"].archived_at = datetime.now(UTC)
    db_session.commit()

    data = export_account(db_session, firm["member"])

    assert _ids(data, "engagements") == {firm_work["members_engagement"].id}
    assert firm_work["owners_item"].id not in _ids(data, "follow_up_items")


def test_personal_client_is_exported_whole_even_when_archived(
    db_session, firm, make_client, make_engagement, make_tool_run
):
    personal = make_client(user=firm["member"], name="Personal 969")  # organization_id NULL
    engagement = make_engagement(client=personal)
    run = make_tool_run(engagement=engagement)
    personal.archived_at = datetime.now(UTC)
    db_session.commit()

    data = export_account(db_session, firm["member"])

    assert personal.id in _ids(data, "clients")
    assert engagement.id in _ids(data, "engagements")
    assert run.id in _ids(data, "tool_runs")
