"""A completed engagement is read-only until it is reopened.

Completion passes a gate (every follow-up item reviewed, every expectation
evaluated, every misstatement dispositioned), so what the gate looked at may
not change afterwards. Reopening is its own action and is written to the
activity trail.
"""

from __future__ import annotations

import inspect
import io
import threading
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from analytical_expectations_manager import AnalyticalExpectationsManager
from analytical_expectations_model import ExpectationTargetType
from database import Base
from engagement_manager import EngagementManager
from engagement_model import Engagement, EngagementStatus, ToolName, ToolRun, ToolRunStatus
from follow_up_items_manager import FollowUpItemsManager
from follow_up_items_model import FollowUpDisposition, FollowUpItem, FollowUpItemComment
from main import app
from models import Client, Industry, ToolActivity, User, UserTier
from routes.activity import TOOL_LABELS
from shared.engagement_lock import (
    ARCHIVED_MESSAGE,
    COMPLETED_MESSAGE,
    EngagementClosed,
    lock_open_engagement,
    require_linkable_engagement,
)
from shared.tool_run_recorder import maybe_record_tool_run
from tests.conftest import _is_test_sqlite
from tests.helpers.route_inventory import api_routes
from tests.test_firm_owned_records import _auth, api  # noqa: F401 — `api` is a fixture
from tests.test_uncorrected_misstatements_routes import _PAYLOAD as MISSTATEMENT
from uncorrected_misstatements_manager import UncorrectedMisstatementsManager
from uncorrected_misstatements_model import MisstatementClassification, MisstatementSourceType

pytestmark = [pytest.mark.usefixtures("bypass_csrf"), pytest.mark.anyio]

FOLLOW_UP = {"description": "Confirm the bank balance", "tool_source": "trial_balance"}
EXPECTATION = {
    "procedure_target_type": "account",
    "procedure_target_label": "Revenue",
    "expected_value": 1000.0,
    "precision_threshold_amount": 50.0,
    "corroboration_basis_text": "Prior-period growth",
    "corroboration_tags": ["prior_period"],
}
TB = b"Account,Debit,Credit\nCash,500,\nCapital,,500\n"


class _Workspace:
    """One engagement with a reviewed item and comment, an evaluated expectation and a dispositioned misstatement."""

    def __init__(self, api, user, engagement):
        self.api, self.headers, self.user, self.engagement = api, _auth(user), user, engagement
        self.base = f"/engagements/{engagement.id}"

    async def call(self, method: str, path: str, **kw):
        return await self.api.request(method, path, headers=self.headers, **kw)

    async def fill(self):
        item = (await self.call("POST", f"{self.base}/follow-up-items", json=FOLLOW_UP)).json()
        self.item = item["id"]
        r = await self.call("PUT", f"/follow-up-items/{self.item}", json={"disposition": "investigated_no_issue"})
        assert r.status_code == 200, r.text
        r = await self.call(
            "POST", f"/follow-up-items/{self.item}/comments", json={"comment_text": "Agreed to statement"}
        )
        self.comment = r.json()["id"]
        r = await self.call("POST", f"{self.base}/analytical-expectations", json=EXPECTATION)
        self.expectation = r.json()["id"]
        r = await self.call(
            "PATCH", f"/analytical-expectations/{self.expectation}", json={"result_actual_value": 1010.0}
        )
        assert r.status_code == 200, r.text
        r = await self.call("POST", f"{self.base}/uncorrected-misstatements", json=MISSTATEMENT)
        self.misstatement = r.json()["id"]
        r = await self.call(
            "PATCH",
            f"/uncorrected-misstatements/{self.misstatement}",
            json={"cpa_disposition": "auditor_accepts_as_immaterial", "cpa_notes": "Below materiality"},
        )
        assert r.status_code == 200, r.text
        return self

    def writes(self) -> list[tuple[str, str, dict]]:
        return [
            ("PUT", self.base, {"materiality_amount": 5}),
            ("PUT", self.base, {"period_end": "2026-01-31T00:00:00"}),
            ("PUT", self.base, {"status": "archived", "materiality_amount": 5}),
            ("POST", f"{self.base}/follow-up-items", FOLLOW_UP),
            ("PUT", f"/follow-up-items/{self.item}", {"disposition": "not_reviewed"}),
            ("DELETE", f"/follow-up-items/{self.item}", {}),
            ("POST", f"/follow-up-items/{self.item}/comments", {"comment_text": "Late note"}),
            ("PATCH", f"/comments/{self.comment}", {"comment_text": "Changed"}),
            ("DELETE", f"/comments/{self.comment}", {}),
            ("POST", f"{self.base}/analytical-expectations", EXPECTATION),
            ("PATCH", f"/analytical-expectations/{self.expectation}", {"clear_result": True}),
            ("DELETE", f"/analytical-expectations/{self.expectation}", {}),
            ("POST", f"{self.base}/uncorrected-misstatements", MISSTATEMENT),
            ("PATCH", f"/uncorrected-misstatements/{self.misstatement}", {"cpa_disposition": "not_yet_reviewed"}),
            ("DELETE", f"/uncorrected-misstatements/{self.misstatement}", {}),
        ]


@pytest.fixture
async def workspace(api, db_session, make_user, make_engagement):  # noqa: F811
    user = make_user(tier=UserTier.PROFESSIONAL)
    engagement = make_engagement(user=user, materiality_amount=100_000)
    db_session.commit()
    return await _Workspace(api, user, engagement).fill()


def _json(body: dict) -> dict:
    return {"json": body} if body else {}


async def _refuses_every_write(ws: _Workspace, code: str, message: str) -> None:
    before = (await ws.call("GET", ws.base)).json()
    for method, path, body in ws.writes():
        r = await ws.call(method, path, **_json(body))
        assert r.status_code == 409, f"{method} {path} {body}: {r.status_code} {r.text}"
        assert r.json()["detail"] == {"code": code, "message": message}
        assert r.json()["message"] == message
    assert (await ws.call("GET", ws.base)).json() == before
    summary = (await ws.call("GET", f"{ws.base}/follow-up-items/summary")).json()
    assert summary["by_disposition"] == {"investigated_no_issue": 1}


async def test_a_completed_engagement_refuses_every_change(workspace):
    r = await workspace.call("PUT", workspace.base, json={"status": "completed"})
    assert r.status_code == 200, r.text
    await _refuses_every_write(workspace, "ENGAGEMENT_COMPLETED", COMPLETED_MESSAGE)
    # Archiving it is still allowed.
    assert (await workspace.call("DELETE", workspace.base)).status_code == 204


async def test_an_archived_engagement_refuses_every_change_and_cannot_be_reopened(workspace):
    assert (await workspace.call("DELETE", workspace.base)).status_code == 204
    await _refuses_every_write(workspace, "ENGAGEMENT_ARCHIVED", ARCHIVED_MESSAGE)
    assert (await workspace.call("POST", f"{workspace.base}/reopen")).status_code == 409


async def test_reopening_allows_changes_and_the_gate_runs_again(workspace, db_session):
    ws = workspace
    # An active engagement has nothing to reopen.
    assert (await ws.call("POST", f"{ws.base}/reopen")).status_code == 409
    await ws.call("PUT", ws.base, json={"status": "completed"})
    # A plain status update does not reopen it: the action is always explicit.
    assert (await ws.call("PUT", ws.base, json={"status": "active"})).status_code == 409

    r = await ws.call("POST", f"{ws.base}/reopen")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active"
    # The last completion stays on record.
    assert r.json()["completed_by"] == ws.user.id

    assert (await ws.call("POST", f"{ws.base}/follow-up-items", json=FOLLOW_UP)).status_code == 201
    blocked = await ws.call("PUT", ws.base, json={"status": "completed"})
    assert blocked.status_code == 400
    assert "1 follow-up item has not been reviewed" in blocked.json()["message"]
    assert (blocked.json()["detail"]["code"], blocked.json()["detail"]["follow_ups"]) == ("ENGAGEMENT_NOT_READY", 1)
    events = [
        (e.tool_name, e.user_id, e.engagement_id) for e in db_session.query(ToolActivity).order_by(ToolActivity.id)
    ]
    assert events == [
        ("engagement_completed", ws.user.id, ws.engagement.id),
        ("engagement_reopened", ws.user.id, ws.engagement.id),
    ]


async def test_another_users_engagement_cannot_be_reopened(workspace, make_user):
    ws = workspace
    await ws.call("PUT", ws.base, json={"status": "completed"})
    other = make_user(email="other-firm@example.com", tier=UserTier.PROFESSIONAL)
    r = await ws.api.post(f"{ws.base}/reopen", headers=_auth(other))
    assert r.status_code == 404
    assert (await ws.call("GET", ws.base)).json()["status"] == "completed"


async def test_the_activity_feed_names_the_event_and_no_count_includes_it(workspace, db_session):
    ws = workspace
    await ws.call("PUT", ws.base, json={"status": "completed"})
    await ws.call("POST", f"{ws.base}/reopen")
    maybe_record_tool_run(db_session, None, ws.user.id, "ap_testing", True, filename="ap.csv")

    feed = (await ws.call("GET", "/activity/tool-feed")).json()
    client_name = ws.engagement.client.name
    assert [(row["tool_label"], row["filename"]) for row in feed] == [
        (TOOL_LABELS["ap_testing"], "ap.csv"),
        ("Engagement reopened", client_name),
        ("Engagement completed", client_name),
    ]
    # Three rows in the trail, one of them a run.
    stats = (await ws.call("GET", "/dashboard/stats")).json()
    assert (stats["total_tool_runs"], stats["tools_used"]) == (1, 1)
    # A client cannot write an engagement event itself.
    forged = await ws.call("POST", "/activity/tool-log", json={"tool_name": "engagement_reopened"})
    assert forged.status_code == 422


@pytest.mark.parametrize("path", ["/audit/trial-balance", "/audit/ap-payments", "/audit/preflight"])
async def test_a_run_for_a_completed_engagement_is_refused_before_it_starts(workspace, db_session, path):
    ws = workspace
    await ws.call("PUT", ws.base, json={"status": "completed"})
    upload = {"file": ("tb.csv", io.BytesIO(TB), "text/csv")}
    r = await ws.call("POST", path, files=upload, data={"engagement_id": str(ws.engagement.id)})
    assert r.status_code == 409, r.text
    assert r.json()["detail"]["code"] == "ENGAGEMENT_COMPLETED"
    assert db_session.query(ToolRun).count() == 0
    # Nothing but the completion itself reached the trail.
    assert [e.tool_name for e in db_session.query(ToolActivity)] == ["engagement_completed"]


async def test_a_json_tool_run_for_a_completed_engagement_is_refused(workspace):
    ws = workspace
    await ws.call("PUT", ws.base, json={"status": "completed"})
    book_to_tax = {
        "tax_year": 2025,
        "book_pretax_income": "1000",
        "total_assets": "5000",
        "federal_tax_rate": "0.21",
        "engagement_id": ws.engagement.id,
    }
    accounts = [{"account": "Cash", "debit": 1, "credit": 0, "type": "asset"}]
    periods = {"prior_accounts": accounts, "current_accounts": accounts, "engagement_id": ws.engagement.id}
    for path, body in (
        ("/audit/book-to-tax", book_to_tax),
        ("/audit/compare-periods", periods),
        ("/audit/compare-three-way", {**periods, "budget_accounts": accounts}),
    ):
        r = await ws.call("POST", path, json=body)
        assert r.status_code == 409, f"{path}: {r.text}"


async def test_a_run_that_outlasts_the_engagement_is_kept_unlinked(workspace, db_session):
    ws = workspace
    engagement = db_session.get(Engagement, ws.engagement.id)
    engagement.status = EngagementStatus.COMPLETED
    db_session.commit()
    assert maybe_record_tool_run(db_session, engagement.id, ws.user.id, "ap_testing", True) is None
    assert db_session.query(ToolRun).count() == 0
    row = db_session.query(ToolActivity).filter(ToolActivity.tool_name == "ap_testing").one()
    assert row.engagement_id is None


def test_every_upload_route_that_links_a_run_checks_the_engagement():
    """A new tool route with an ``engagement_id`` form field must declare the guard."""
    linking = [r for r in api_routes(app) if "engagement_id" in {p.name for p in r.dependant.body_params}]
    assert len(linking) >= 16
    unguarded = [
        r.path for r in linking if require_linkable_engagement not in {d.call for d in r.dependant.dependencies}
    ]
    assert not unguarded


def test_every_json_route_that_links_a_run_checks_the_engagement():
    """A JSON tool route goes through ``run_json_tool`` or checks the engagement itself."""
    linking = []
    for r in api_routes(app):
        if not r.path.startswith("/audit/") or r.path.endswith(".csv"):
            continue
        for param in r.dependant.body_params:
            fields = getattr(param.field_info.annotation, "model_fields", {})
            if "engagement_id" in fields:
                linking.append(r)
    assert len(linking) >= 8
    unguarded = [
        r.path
        for r in linking
        if not any(guard in inspect.getsource(r.endpoint) for guard in ("run_json_tool(", "ensure_run_can_link("))
    ]
    assert not unguarded


async def test_completion_still_needs_every_item_reviewed(workspace, db_session):
    ws = workspace
    item = db_session.get(FollowUpItem, ws.item)
    item.disposition = FollowUpDisposition.NOT_REVIEWED
    db_session.commit()
    assert (await ws.call("PUT", ws.base, json={"status": "completed"})).status_code == 400
    assert db_session.query(ToolActivity).count() == 0


# ---------------------------------------------------------------------------
# Two people at once: one completes the engagement while the other changes it.
# Each has a session of their own that commits for real, on either database.
# ---------------------------------------------------------------------------


@pytest.fixture
def two_people(tmp_path, request):
    """Session factory, user id and ids of one active engagement whose gate would pass."""
    if _is_test_sqlite:
        engine = create_engine(f"sqlite:///{tmp_path / 'race.db'}", connect_args={"check_same_thread": False})
        Base.metadata.create_all(engine)
        request.addfinalizer(engine.dispose)
    else:
        engine = request.getfixturevalue("db_engine")
    # As in production (``database.SessionLocal``).
    factory = sessionmaker(bind=engine, autoflush=False)
    with factory() as s:
        user = User(email=f"race_{uuid.uuid4().hex}@example.com", hashed_password="x", is_verified=True)
        s.add(user)
        s.flush()
        client = Client(user_id=user.id, name="Race", industry=Industry.TECHNOLOGY, fiscal_year_end="12-31")
        s.add(client)
        s.flush()
        engagement = EngagementManager(s).create_engagement(
            user.id, client.id, datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 12, 31, tzinfo=UTC)
        )
        ids = SimpleNamespace(user=user.id, client=client.id, engagement=engagement.id)
        items = FollowUpItemsManager(s)
        ids.item = items.create_item(ids.user, ids.engagement, "Confirm the bank balance", "trial_balance").id
        items.update_item(ids.user, ids.item, disposition=FollowUpDisposition.INVESTIGATED_NO_ISSUE)
        ids.comment = items.create_comment(ids.user, ids.item, "Agreed to statement").id

    yield factory, ids

    with factory() as s:
        for query in (
            s.query(ToolActivity).filter(ToolActivity.user_id == ids.user),
            s.query(ToolRun).filter(ToolRun.engagement_id == ids.engagement),
            s.query(FollowUpItemComment).filter(FollowUpItemComment.user_id == ids.user),
            s.query(FollowUpItem).filter(FollowUpItem.engagement_id == ids.engagement),
            s.query(Engagement).filter(Engagement.id == ids.engagement),
            s.query(Client).filter(Client.id == ids.client),
            s.query(User).filter(User.id == ids.user),
        ):
            query.delete(synchronize_session=False)
        s.commit()


RACING_WRITES = {
    "engagement details": lambda s, i: EngagementManager(s).update_engagement(
        i.user, i.engagement, materiality_amount=5
    ),
    "new item": lambda s, i: FollowUpItemsManager(s).create_item(i.user, i.engagement, "Late", "trial_balance"),
    "item change": lambda s, i: FollowUpItemsManager(s).update_item(
        i.user, i.item, disposition=FollowUpDisposition.NOT_REVIEWED
    ),
    "item removal": lambda s, i: FollowUpItemsManager(s).delete_item(i.user, i.item),
    "items from a run": lambda s, i: FollowUpItemsManager(s).auto_populate_from_tool_run(
        i.engagement, None, "ap_testing", [{"description": "Late"}]
    ),
    "new comment": lambda s, i: FollowUpItemsManager(s).create_comment(i.user, i.item, "Late"),
    "comment change": lambda s, i: FollowUpItemsManager(s).update_comment(i.user, i.comment, "Late"),
    "comment removal": lambda s, i: FollowUpItemsManager(s).delete_comment(i.user, i.comment),
    "tool run": lambda s, i: EngagementManager(s).record_tool_run(
        i.engagement, ToolName.AP_TESTING, ToolRunStatus.COMPLETED
    ),
    "new expectation": lambda s, i: AnalyticalExpectationsManager(s).create_expectation(
        i.user, i.engagement, ExpectationTargetType.ACCOUNT, "Revenue", "Prior year", ["prior_period"]
    ),
    "new misstatement": lambda s, i: UncorrectedMisstatementsManager(s).create_misstatement(
        i.user,
        i.engagement,
        MisstatementSourceType.KNOWN_ERROR,
        "WP-1",
        "Late",
        [],
        MisstatementClassification.FACTUAL,
        0,
        0,
    ),
}


@pytest.mark.parametrize("write", RACING_WRITES.values(), ids=RACING_WRITES.keys())
def test_a_change_started_before_another_person_completed_is_refused(two_people, write):
    factory, ids = two_people
    with factory() as mine, factory() as theirs:
        seen = mine.get(Engagement, ids.engagement)
        assert seen.status == EngagementStatus.ACTIVE
        EngagementManager(theirs).complete_engagement(ids.user, ids.engagement)
        with pytest.raises(EngagementClosed):
            write(mine, ids)


def test_completing_waits_for_a_change_in_progress_and_the_gate_sees_it(two_people):
    """One reviewed item, plus one being added not yet reviewed: completion must count 1 unreviewed, not 0."""
    factory, ids = two_people
    outcome: list = []

    def complete():
        with factory() as theirs:
            try:
                outcome.append(EngagementManager(theirs).complete_engagement(ids.user, ids.engagement).status)
            except ValueError as refused:
                outcome.append(str(refused))

    with factory() as mine:
        lock_open_engagement(mine, mine.get(Engagement, ids.engagement))
        mine.add(FollowUpItem(engagement_id=ids.engagement, description="Late", tool_source="trial_balance"))
        mine.flush()
        other = threading.Thread(target=complete)
        other.start()
        other.join(timeout=0.5)
        assert other.is_alive(), "completion did not wait for the change"
        mine.commit()
    other.join(timeout=20)
    assert outcome == ["This engagement cannot be completed yet. 1 follow-up item has not been reviewed."]


def test_taking_the_lock_changes_nothing(two_people):
    factory, ids = two_people
    with factory() as s:
        before = s.get(Engagement, ids.engagement).to_dict()
        lock_open_engagement(s, s.get(Engagement, ids.engagement))
        s.commit()
        assert s.get(Engagement, ids.engagement).to_dict() == before


@pytest.mark.parametrize("removal", ["item", "comment"])
def test_a_removal_and_what_hangs_from_it_are_one_commit(two_people, removal):
    """A commit in between would release the lock, and completion could fall between the two halves."""
    factory, ids = two_people
    with factory() as s:
        manager = FollowUpItemsManager(s)
        manager.create_comment(ids.user, ids.item, "A reply", parent_comment_id=ids.comment)
        commits: list = []
        event.listen(s, "after_commit", commits.append)
        if removal == "item":
            manager.delete_item(ids.user, ids.item)
        else:
            manager.delete_comment(ids.user, ids.comment)
        assert len(commits) == 1
        archived = s.query(FollowUpItemComment).filter(FollowUpItemComment.follow_up_item_id == ids.item)
        assert [c.archived_at is not None for c in archived] == [True, True]


def test_a_run_saved_as_the_engagement_closes_is_not_an_error(two_people, monkeypatch):
    """Completed between the recorder's check and the save: the analysis is still returned, without a run."""
    factory, ids = two_people
    real = EngagementManager.record_tool_run

    def after_completion(self, *args, **kwargs):
        with factory() as theirs:
            EngagementManager(theirs).complete_engagement(ids.user, ids.engagement)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(EngagementManager, "record_tool_run", after_completion)
    with factory() as mine:
        assert maybe_record_tool_run(mine, ids.engagement, ids.user, "ap_testing", True) is None
        assert mine.query(ToolRun).filter(ToolRun.engagement_id == ids.engagement).count() == 0
