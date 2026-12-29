"""
Shared pytest fixtures for Paciolus backend tests.
Sprint 96.5: Database test infrastructure for Phase X engagement layer.
Sprint 302: Dialect-aware engine — reads TEST_DATABASE_URL env var.

Provides:
- Dialect-aware database engine (SQLite in-memory or PostgreSQL)
- Transaction rollback pattern (each test gets a clean DB)
- Factory fixtures for User and Client models

CI runs both:
- backend-tests: SQLite in-memory (Python 3.15; 3.12 weekly in backend-oldest-python-weekly.yml)
- backend-tests-postgres: PostgreSQL 15 (TEST_DATABASE_URL set)
"""

import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

# Ensure backend is on the path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ---------------------------------------------------------------------------
# Sprint 971 (council O-11): pytest-xdist isolation.
#
# Under ``pytest -n auto`` each worker (gw0, gw1, ...) is its own process. Two
# databases would otherwise be shared between them:
# - the app's own database (``database.py``, from DATABASE_URL — a SQLite file
#   such as ./test.db in CI), which ASGITransport tests write through;
# - the PostgreSQL test database (TEST_DATABASE_URL), which every worker would
#   create_all/drop_all at once.
# Each worker gets its own of both. This runs before ``database`` (and so
# ``config``) is imported below; ``load_dotenv`` does not override a set
# variable, so the worker's DATABASE_URL wins over backend/.env. Without xdist
# nothing changes.
# ---------------------------------------------------------------------------
_XDIST_WORKER = os.environ.get("PYTEST_XDIST_WORKER", "")


def _isolate_xdist_worker(worker: str) -> None:
    import atexit
    import tempfile

    app_db_dir = tempfile.mkdtemp(prefix=f"paciolus-app-db-{worker}-")
    os.environ["DATABASE_URL"] = f"sqlite:///{Path(app_db_dir, 'app.db').as_posix()}"

    def _remove_app_db() -> None:
        import shutil

        shutil.rmtree(app_db_dir, ignore_errors=True)

    atexit.register(_remove_app_db)

    from db_url import normalize_database_url as _normalize

    test_url = _normalize(os.environ.get("TEST_DATABASE_URL", ""))
    if test_url.startswith("postgresql"):
        from sqlalchemy.engine import make_url

        url = make_url(test_url)
        name = f"{url.database}_{worker}"
        admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
            conn.execute(text(f'CREATE DATABASE "{name}"'))
        admin.dispose()
        # Exported, so subprocess tests that read TEST_DATABASE_URL use this worker's database too.
        os.environ["TEST_DATABASE_URL"] = url.set(database=name).render_as_string(hide_password=False)


if _XDIST_WORKER:
    _isolate_xdist_worker(_XDIST_WORKER)

# Hypothesis' default 200 ms per-example deadline is a speed check, and under
# ``-n auto`` workers share the CPU, so it fails at random (seen locally:
# test_suspense_account_across_seeds at 299 ms). The property tests check
# correctness; speed has its own tests. Registered before any test module
# builds its ``settings(...)``, which inherit this profile.
from hypothesis import settings as _hypothesis_settings  # noqa: E402

_hypothesis_settings.register_profile("paciolus", deadline=None)
_hypothesis_settings.load_profile("paciolus")

from admin_audit_model import AdminAuditLog  # noqa: F401 — Sprint 590: admin audit trail
from analytical_expectations_model import AnalyticalExpectation  # noqa: F401 — Sprint 728a (ISA 520)
from database import Base
from db_url import normalize_database_url
from dunning_model import DunningEpisode  # noqa: F401 — Sprint 591: dunning state machine
from engagement_model import Engagement, EngagementStatus, MaterialityBasis, ToolName, ToolRun, ToolRunStatus
from export_share_model import ExportShare  # noqa: F401 — needed for FK resolution in create_all
from follow_up_items_model import FollowUpDisposition, FollowUpItem, FollowUpItemComment, FollowUpSeverity
from models import ActivityLog, Client, DiagnosticSummary, Industry, RefreshToken, User, UserTier
from organization_model import Organization  # noqa: F401 — needed for FK resolution in create_all
from scheduler_lock_model import SchedulerLock  # noqa: F401 — AUDIT-06 FIX 3
from shared.soft_delete import register_deletion_guard
from subscription_model import (  # noqa: F401 — needed for FK resolution in create_all
    ProcessedWebhookEvent,
    Subscription,
)
from tool_session_model import ToolSession  # noqa: F401 — needed for FK resolution in create_all
from uncorrected_misstatements_model import UncorrectedMisstatement  # noqa: F401 — Sprint 729a (ISA 450)
from upload_dedup_model import UploadDedup  # noqa: F401 — AUDIT-06 FIX 4

# ---------------------------------------------------------------------------
# Dialect detection — used by fixtures and test skip conditions
# ---------------------------------------------------------------------------

# Sprint 786b: CI's PostgreSQL job sets a driverless postgresql:// URL, which
# SQLAlchemy 2.1 would resolve to psycopg 3 (not installed). Same normalizer
# as config.DATABASE_URL.
_TEST_DATABASE_URL = normalize_database_url(os.environ.get("TEST_DATABASE_URL", "sqlite:///:memory:"))
_is_test_sqlite = _TEST_DATABASE_URL.startswith("sqlite")

# ---------------------------------------------------------------------------
# Engine & session fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def db_engine():
    """Create a test database engine.

    Dialect-aware: reads TEST_DATABASE_URL env var.
    - Default (sqlite:///:memory:): in-memory with PRAGMA foreign_keys=ON
    - PostgreSQL: pool_pre_ping=True, no SQLite-specific connect_args

    CI runs both:
    - backend-tests: SQLite in-memory (Python 3.15; 3.12 weekly in backend-oldest-python-weekly.yml)
    - backend-tests-postgres: PostgreSQL 15 (TEST_DATABASE_URL set)
    """
    if _is_test_sqlite:
        engine = create_engine(
            _TEST_DATABASE_URL,
            connect_args={"check_same_thread": False},
            echo=False,
        )

        def _set_sqlite_pragma(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        event.listen(engine, "connect", _set_sqlite_pragma)
    else:
        engine = create_engine(
            _TEST_DATABASE_URL,
            pool_pre_ping=True,
            echo=False,
        )

    Base.metadata.create_all(bind=engine)

    # Sprint 345: Register ORM deletion guard for audit-trail tables (matches main.py)
    from admin_audit_model import AdminAuditLog

    register_deletion_guard([ActivityLog, DiagnosticSummary, ToolRun, FollowUpItem, FollowUpItemComment, AdminAuditLog])

    yield engine

    # Disable FK constraints before drop_all to avoid circular dependency
    # errors in SQLite (organizations ↔ users ↔ subscriptions cycle).
    # SQLite doesn't support ALTER TABLE for FK constraints, so drop_all
    # can't resolve the cycle with foreign_keys=ON.
    if _is_test_sqlite:
        event.remove(engine, "connect", _set_sqlite_pragma)
        with engine.connect() as conn:
            conn.execute(text("PRAGMA foreign_keys=OFF"))
            conn.commit()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="session")
def test_dialect(db_engine):
    """Return the dialect name of the test database ('sqlite' or 'postgresql')."""
    return db_engine.dialect.name


@pytest.fixture()
def db_session(db_engine):
    """
    Provide a transactional database session that rolls back after each test.

    Pattern: open a connection, begin a transaction, bind a session to it.
    After the test, roll back the transaction so every test starts clean.
    """
    connection = db_engine.connect()
    transaction = connection.begin()
    session = sessionmaker(bind=connection)()

    # If the test code itself calls session.commit(), we need to restart
    # the nested savepoint so that our outer rollback still works.
    nested = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(sess, trans):
        nonlocal nested
        if trans.nested and not trans._parent.nested:
            nested = connection.begin_nested()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


# ---------------------------------------------------------------------------
# Rate limiter fixture — centralized (post-release stabilization)
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _disable_rate_limiter():
    """Disable SlowAPI rate limiter for all tests by default.

    SlowAPI's in-memory backend accumulates hits across tests in the same
    process, causing spurious 429s when a test file has more requests than the
    endpoint's per-minute limit.  Disabling globally keeps API integration
    tests deterministic.

    Tests that explicitly need to validate 429 behaviour can re-enable via:
        limiter.enabled = True   (in their own fixture or setup)
    """
    from shared.rate_limits import limiter

    limiter.enabled = False
    yield
    limiter.enabled = True


@pytest.fixture
def limiter_enabled(_disable_rate_limiter):
    """Run a test with the rate limiter ON, starting from zero recorded hits.

    Sprint 812: the global disable above hid 19 routes that 500'd on every
    call — slowapi only inspects the ``request`` argument when enabled, so a
    handler declaring ``request: Any = None`` passed every test while failing
    every production request. Route modules opt in with
    ``pytestmark = pytest.mark.usefixtures("limiter_enabled")``.
    """
    from shared.rate_limits import limiter

    limiter.reset()
    limiter.enabled = True
    yield
    limiter.enabled = False
    limiter.reset()


@pytest.fixture(autouse=True)
def _no_stripe_cancel_on_dunning_expiry(monkeypatch):
    """Grace expiry cancels at Stripe (QP-1); tests opt in, so no test calls Stripe by accident."""
    import billing.dunning_engine as dunning_engine

    monkeypatch.setattr(dunning_engine, "STRIPE_CANCEL_ON_EXPIRY", False)


@pytest.fixture(autouse=True)
def _no_network_billing_mode_check():
    """Keep `/health/ready` off the network (Sprint 903).

    With a Stripe key in a developer's ``.env`` the readiness probe's billing
    key-mode check would call Stripe. Seed its per-process cache with a passing
    answer; tests of the check itself reset the cache first.
    """
    import billing.price_config as price_config

    price_config._billing_mode_cache = {"ok": True, "reason": "test default", "key_mode": "test"}
    yield
    price_config._billing_mode_cache = None


@pytest.fixture(autouse=True)
def _disable_cleanup_scheduler():
    """Disable the APScheduler cleanup scheduler during tests.

    Sprint 307: Prevents background threads from firing cleanup jobs
    (which create their own DB sessions) while tests are running.
    """
    import cleanup_scheduler as cs

    saved = cs.CLEANUP_SCHEDULER_ENABLED
    cs.CLEANUP_SCHEDULER_ENABLED = False
    yield
    cs.CLEANUP_SCHEDULER_ENABLED = saved


@pytest.fixture(autouse=True)
def _clear_analytics_caches():
    """Clear engagement analytics caches between tests to prevent cross-test pollution."""
    from engagement_manager import _convergence_cache, _trend_cache

    _convergence_cache.clear()
    _trend_cache.clear()
    yield
    _convergence_cache.clear()
    _trend_cache.clear()


@pytest.fixture(autouse=True)
def _tax_tables_in_grace(monkeypatch):
    """Sprint 860: pin the tax gate's clock to the last day unsigned tables run.

    Otherwise every W-2 / 1099 route test would start failing on 2026-12-16 while
    a table awaits sign-off. The real-date check is the season test in
    ``test_sprint860_tax_tables.py``. A test that needs another date patches
    ``tax_figures_status._today`` itself (its patch wins).
    """
    import tax_figures_status as tfs

    monkeypatch.setattr(tfs, "_today", lambda: tfs.UNSIGNED_GRACE_UNTIL)


# ---------------------------------------------------------------------------
# CSRF token fixture (Sprint 200, refactored Sprint 245)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session", autouse=True)
def _allow_openpyxl_tempfiles_for_fixtures():
    """Sprint 879e: production forbids openpyxl temp files (shared/xlsx_in_memory).

    Test fixtures build XLSX *uploads* with ``wb.save()`` / pandas ``to_excel``,
    which go through openpyxl's temp files. That is harmless here, so the guard
    is lifted for the session. ``tests/test_sprint_879_xlsx_no_disk.py``
    re-enables it to prove it raises, proves the generators write nothing with
    it lifted, and scans production code for any save that bypasses the helper.
    """
    import openpyxl.worksheet._writer as ws_writer

    import shared.xlsx_in_memory as xim

    ws_writer.create_temporary_file = xim.ORIGINAL_CREATE_TEMPORARY_FILE
    yield
    ws_writer.create_temporary_file = xim._forbid_openpyxl_tempfiles


@pytest.fixture(scope="session", autouse=True)
def _init_app_db():
    """Ensure the app's own database schema is up-to-date.

    Integration tests that hit the real FastAPI app via httpx.AsyncClient
    use the app's database (database.py engine), NOT the test in-memory DB.
    The app lifespan (which calls init_db) does NOT run under ASGITransport,
    so we call init_db() here to patch any missing columns in an existing
    file-based SQLite database (e.g., paciolus.db).
    """
    from database import init_db

    init_db()


@pytest.fixture(scope="session")
def bypass_csrf():
    """Bypass CSRF middleware validation in API integration tests.

    Sprint 200: CSRF middleware blocks mutation requests without a valid token.
    Sprint 245: Made opt-in (removed autouse=True). Apply via:
        @pytest.mark.usefixtures("bypass_csrf")

    API tests that make POST/PUT/DELETE via httpx.AsyncClient need this.
    CSRF is tested explicitly in test_csrf_middleware.py (which imports
    validate_csrf_token directly, so this patch does NOT affect it).
    """
    import security_middleware

    original = security_middleware.validate_csrf_token
    security_middleware.validate_csrf_token = lambda token, expected_user_id=None: True
    yield
    security_middleware.validate_csrf_token = original


@pytest.fixture
def self_serve_team_tiers(monkeypatch):
    """Turn on self-serve Professional/Enterprise purchase (Sprint 858).

    Launch ships with ``SELF_SERVE_TEAM_TIERS_ENABLED`` off, so checkout and
    seat add-ons refuse those tiers. Tests of the Pro/Enterprise checkout and
    seat mechanics themselves opt in with
    ``@pytest.mark.usefixtures("self_serve_team_tiers")``.
    """
    import billing.price_config as price_config

    monkeypatch.setattr(price_config, "SELF_SERVE_TEAM_TIERS_ENABLED", True)


# ---------------------------------------------------------------------------
# Auth override fixture (Sprint 245)
# ---------------------------------------------------------------------------


@pytest.fixture()
def override_auth_verified(db_session):
    """Override require_verified_user + get_db for route integration tests.

    Creates a verified user and overrides FastAPI dependencies.
    Clears overrides after test. New API tests should use this fixture
    instead of duplicating the override pattern.
    """
    from auth import require_current_user, require_verified_user
    from database import get_db
    from main import app

    user = User(
        email="fixture_verified@example.com",
        name="Fixture Verified User",
        hashed_password="$2b$12$fakehashvalue",
        tier=UserTier.PROFESSIONAL,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.flush()

    app.dependency_overrides[require_verified_user] = lambda: user
    # Sprint 678: export/tool gates depend on require_current_user; override
    # both so existing test suites don't 401 on the new entitlement checks.
    app.dependency_overrides[require_current_user] = lambda: user
    app.dependency_overrides[get_db] = lambda: db_session
    yield user
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Factory fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def make_user(db_session: Session) -> Callable[..., User]:
    """Factory fixture that creates User records in the test DB."""

    def _make_user(
        email: str = "test@example.com",
        name: str = "Test User",
        hashed_password: str = "$2b$12$fakehashvalue",
        tier: UserTier = UserTier.PROFESSIONAL,
        is_active: bool = True,
        is_verified: bool = True,
    ) -> User:
        user = User(
            email=email,
            name=name,
            hashed_password=hashed_password,
            tier=tier,
            is_active=is_active,
            is_verified=is_verified,
        )
        db_session.add(user)
        db_session.flush()  # Assigns ID without committing
        return user

    return _make_user


@pytest.fixture()
def make_client(db_session: Session, make_user: Any) -> Callable[..., Client]:
    """Factory fixture that creates Client records in the test DB."""

    def _make_client(
        name: str = "Acme Corp",
        industry: Industry = Industry.TECHNOLOGY,
        fiscal_year_end: str = "12-31",
        user: User | None = None,
    ) -> Client:
        if user is None:
            user = make_user()
        client = Client(
            user_id=user.id,
            name=name,
            industry=industry,
            fiscal_year_end=fiscal_year_end,
        )
        db_session.add(client)
        db_session.flush()
        return client

    return _make_client


@pytest.fixture()
def make_engagement(db_session: Session, make_client: Any) -> Callable[..., Engagement]:
    """Factory fixture that creates Engagement records in the test DB."""
    from datetime import UTC, datetime

    def _make_engagement(
        client: Client | None = None,
        user: User | None = None,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        status: EngagementStatus = EngagementStatus.ACTIVE,
        materiality_basis: MaterialityBasis | None = None,
        materiality_percentage: float | None = None,
        materiality_amount: float | None = None,
        performance_materiality_factor: float = 0.75,
        trivial_threshold_factor: float = 0.05,
    ) -> Engagement:
        if client is None:
            if user is not None:
                client = make_client(user=user)
            else:
                client = make_client()
        created_by = client.user_id
        if period_start is None:
            period_start = datetime(2025, 1, 1, tzinfo=UTC)
        if period_end is None:
            period_end = datetime(2025, 12, 31, tzinfo=UTC)

        engagement = Engagement(
            client_id=client.id,
            period_start=period_start,
            period_end=period_end,
            status=status,
            materiality_basis=materiality_basis,
            materiality_percentage=materiality_percentage,
            materiality_amount=materiality_amount,
            performance_materiality_factor=performance_materiality_factor,
            trivial_threshold_factor=trivial_threshold_factor,
            created_by=created_by,
        )
        db_session.add(engagement)
        db_session.flush()
        return engagement

    return _make_engagement


@pytest.fixture()
def make_tool_run(db_session: Session, make_engagement: Any) -> Callable[..., ToolRun]:
    """Factory fixture that creates ToolRun records in the test DB."""

    def _make_tool_run(
        engagement: Engagement | None = None,
        tool_name: ToolName = ToolName.TRIAL_BALANCE,
        run_number: int = 1,
        status: ToolRunStatus = ToolRunStatus.COMPLETED,
        composite_score: float | None = None,
        flag_count: int | None = None,
    ) -> ToolRun:
        if engagement is None:
            engagement = make_engagement()
        tool_run = ToolRun(
            engagement_id=engagement.id,
            tool_name=tool_name,
            run_number=run_number,
            status=status,
            composite_score=composite_score,
            flag_count=flag_count,
        )
        db_session.add(tool_run)
        db_session.flush()
        return tool_run

    return _make_tool_run


@pytest.fixture()
def make_follow_up_item(db_session: Session, make_engagement: Any) -> Callable[..., FollowUpItem]:
    """Factory fixture that creates FollowUpItem records in the test DB."""

    def _make_follow_up_item(
        engagement: Engagement | None = None,
        tool_run: ToolRun | None = None,
        description: str = "Test follow-up item",
        tool_source: str = "trial_balance",
        severity: FollowUpSeverity = FollowUpSeverity.MEDIUM,
        disposition: FollowUpDisposition = FollowUpDisposition.NOT_REVIEWED,
        auditor_notes: str | None = None,
    ) -> FollowUpItem:
        if engagement is None:
            engagement = make_engagement()
        item = FollowUpItem(
            engagement_id=engagement.id,
            tool_run_id=tool_run.id if tool_run else None,
            description=description,
            tool_source=tool_source,
            severity=severity,
            disposition=disposition,
            auditor_notes=auditor_notes,
        )
        db_session.add(item)
        db_session.flush()
        return item

    return _make_follow_up_item


@pytest.fixture()
def make_comment(db_session: Session, make_follow_up_item: Any, make_user: Any) -> Callable[..., FollowUpItemComment]:
    """Factory fixture that creates FollowUpItemComment records in the test DB."""

    def _make_comment(
        follow_up_item: FollowUpItem | None = None,
        user: User | None = None,
        comment_text: str = "Test comment",
        parent_comment_id: int | None = None,
    ) -> FollowUpItemComment:
        if follow_up_item is None:
            follow_up_item = make_follow_up_item()
        if user is None:
            user = make_user(email=f"commenter_{id(follow_up_item)}@example.com")
        comment = FollowUpItemComment(
            follow_up_item_id=follow_up_item.id,
            user_id=user.id,
            comment_text=comment_text,
            parent_comment_id=parent_comment_id,
        )
        db_session.add(comment)
        db_session.flush()
        return comment

    return _make_comment


@pytest.fixture()
def make_refresh_token(db_session: Session, make_user: Any) -> Callable[..., tuple[str, RefreshToken]]:
    """Factory fixture that creates RefreshToken records in the test DB."""
    import hashlib
    import secrets
    from datetime import UTC, datetime, timedelta

    def _make_refresh_token(
        user: User | None = None,
        token_hash: str | None = None,
        expires_at: datetime | None = None,
        revoked_at: datetime | None = None,
        replaced_by_hash: str | None = None,
    ) -> tuple[str, RefreshToken]:
        if user is None:
            user = make_user(email=f"refresh_{secrets.token_hex(4)}@example.com")
        raw_token = secrets.token_urlsafe(48)
        if token_hash is None:
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        if expires_at is None:
            expires_at = datetime.now(UTC) + timedelta(days=7)
        rt = RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
            revoked_at=revoked_at,
            replaced_by_hash=replaced_by_hash,
        )
        db_session.add(rt)
        db_session.flush()
        return raw_token, rt

    return _make_refresh_token


@pytest.fixture()
def sample_user(make_user: Any) -> User:
    """Convenience fixture: a single pre-made user."""
    return make_user()  # type: ignore[no-any-return]


@pytest.fixture()
def sample_client(make_client: Any) -> Client:
    """Convenience fixture: a single pre-made client."""
    return make_client()  # type: ignore[no-any-return]
