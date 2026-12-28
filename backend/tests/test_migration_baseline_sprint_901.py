"""Sprint 901: a database built from the migrations is the database the ORM expects.

Replaces ``guards/enum_label_drift.py``, which read the old chain's source to
predict the enum labels PostgreSQL would end up with — because, until this
sprint, no empty PostgreSQL could be built from the chain to check for real.
The chain is now one baseline (production's schema at ``d881b3c5e7f9``) plus
what follows it, so the prediction is replaced by the result:

* static, every job: the labels the migrations give each enum type equal the
  labels the ORM binds (``Enum(PyEnum)`` binds member NAMES). This is what
  failed on production for the five lowercase types.
* PostgreSQL job only (``TEST_DATABASE_URL`` is PostgreSQL): an empty database
  takes ``alembic upgrade head``; its enum labels, tables and columns match the
  models; production's path (already at the baseline) reaches the same labels;
  downgrade and upgrade both work.

Alembic runs in a subprocess: a PostgreSQL ``create_all`` or a migration run in
this process would leave state in the process-global ``Base.metadata``.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import Enum as SAEnum
from sqlalchemy import create_engine, inspect, text

from db_url import normalize_database_url

BACKEND = Path(__file__).resolve().parents[1]
VERSIONS = BACKEND / "migrations" / "alembic" / "versions"
BASELINE = "d881b3c5e7f9"
LABEL_FIX = "e901a4c7b2d8"


def _load(name: str) -> ModuleType:
    path = next(VERSIONS.glob(f"{name}_*.py"))
    spec = importlib.util.spec_from_file_location(f"migration_{name}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _orm_enum_labels() -> dict[str, tuple[str, ...]]:
    """Every named enum type in the models, with the labels SQLAlchemy binds."""
    from database import Base
    from model_registry import import_all_models

    import_all_models()
    found: dict[str, tuple[str, ...]] = {}
    for table in Base.metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, SAEnum) and column.type.name:
                labels = tuple(column.type.enums)
                assert found.setdefault(column.type.name, labels) == labels, column.type.name
    return found


def _labels_added_after_the_fix() -> dict[str, tuple[str, ...]]:
    """Labels later revisions append (Sprint 1061+), declared as ``ADDED_ENUM_LABELS``, in chain order."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations" / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    added: dict[str, tuple[str, ...]] = {}
    for rev in reversed(list(script.walk_revisions())):  # base first
        if rev.revision in (BASELINE, LABEL_FIX):
            continue
        for name, labels in getattr(rev.module, "ADDED_ENUM_LABELS", {}).items():
            added[name] = added.get(name, ()) + tuple(labels)
    return added


def _labels_after_migrations() -> dict[str, tuple[str, ...]]:
    baseline, fix = _load(BASELINE), _load(LABEL_FIX)
    labels = dict(baseline.ENUMS)
    for name, lowered in fix.LOWERCASE_TYPES.items():
        labels[name] = tuple(label.upper() if label in lowered else label for label in labels[name])
    for name, extra in _labels_added_after_the_fix().items():
        labels[name] = labels[name] + tuple(label for label in extra if label not in labels[name])
    return labels


# ---------------------------------------------------------------------------
# Static — runs everywhere
# ---------------------------------------------------------------------------


def test_the_chain_is_the_baseline_and_what_follows_it():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations" / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    assert script.get_bases() == [BASELINE]
    assert len(script.get_heads()) == 1
    assert script.get_revision(LABEL_FIX).down_revision == BASELINE


def test_migration_labels_equal_the_labels_the_orm_binds():
    """The production defect: five types the ORM could not write."""
    orm = _orm_enum_labels()
    migrated = _labels_after_migrations()
    assert set(migrated) == set(orm), (
        f"types only in the migrations: {sorted(set(migrated) - set(orm))}; "
        f"types only in the models: {sorted(set(orm) - set(migrated))}"
    )
    mismatched = {name: (migrated[name], orm[name]) for name in orm if migrated[name] != orm[name]}
    assert not mismatched, mismatched


def test_the_label_fix_is_needed_against_the_baseline():
    """Without the rename, the baseline's labels disagree — this test has teeth."""
    added = _labels_added_after_the_fix()
    orm = {
        name: tuple(label for label in labels if label not in added.get(name, ()))
        for name, labels in _orm_enum_labels().items()
    }
    baseline = _load(BASELINE).ENUMS
    lowered = set(_load(LABEL_FIX).LOWERCASE_TYPES)
    assert {name for name in orm if baseline[name] != orm[name]} == lowered


# ---------------------------------------------------------------------------
# PostgreSQL — the backend-tests-postgres job
# ---------------------------------------------------------------------------

_TEST_URL = normalize_database_url(os.environ.get("TEST_DATABASE_URL", ""))
postgres_only = pytest.mark.skipif(
    not _TEST_URL.startswith("postgresql"), reason="needs TEST_DATABASE_URL on PostgreSQL"
)


@pytest.fixture
def empty_database():
    """A new, empty database on the test server; dropped afterwards."""
    admin = create_engine(_TEST_URL, isolation_level="AUTOCOMMIT")
    name = f"mig_{uuid.uuid4().hex[:12]}"
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    url = admin.url.set(database=name).render_as_string(hide_password=False)
    try:
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr[-3000:]


def _pg_labels(url: str) -> dict[str, tuple[str, ...]]:
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT t.typname, e.enumlabel FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid "
                    "ORDER BY t.typname, e.enumsortorder"
                )
            ).all()
    finally:
        engine.dispose()
    out: dict[str, list[str]] = {}
    for name, label in rows:
        out.setdefault(name, []).append(label)
    return {k: tuple(v) for k, v in out.items()}


def _columns(url: str) -> dict[str, set[str]]:
    engine = create_engine(url)
    try:
        insp = inspect(engine)
        return {t: {c["name"] for c in insp.get_columns(t)} for t in insp.get_table_names() if t != "alembic_version"}
    finally:
        engine.dispose()


def _orm_columns() -> dict[str, set[str]]:
    code = (
        "import json; from database import Base; from model_registry import import_all_models; "
        "import_all_models(); "
        "print(json.dumps({t.name: sorted(c.name for c in t.columns) for t in Base.metadata.tables.values()}))"
    )
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, check=True)
    return {k: set(v) for k, v in json.loads(out.stdout.strip().splitlines()[-1]).items()}


@postgres_only
def test_an_empty_postgresql_builds_to_what_the_models_expect(empty_database):
    _alembic(empty_database, "upgrade", "head")
    assert _pg_labels(empty_database) == _orm_enum_labels()
    assert _columns(empty_database) == _orm_columns()


@postgres_only
def test_productions_path_reaches_the_same_labels(empty_database):
    """Production sits at the baseline with lowercase labels; head renames them."""
    _alembic(empty_database, "upgrade", BASELINE)
    at_baseline = _pg_labels(empty_database)
    assert at_baseline["expectationtargettype"] == ("account", "balance", "ratio", "flux_line")
    _alembic(empty_database, "upgrade", "head")
    assert _pg_labels(empty_database) == _orm_enum_labels()
    _alembic(empty_database, "downgrade", BASELINE)
    assert _pg_labels(empty_database) == at_baseline
    _alembic(empty_database, "upgrade", "head")


@postgres_only
def test_the_orm_can_write_every_label(empty_database):
    """Cast every label the ORM binds to its type — the write that failed on production."""
    _alembic(empty_database, "upgrade", "head")
    engine = create_engine(empty_database)
    try:
        with engine.connect() as conn:
            for name, labels in _orm_enum_labels().items():
                for label in labels:
                    conn.execute(text(f"SELECT CAST(:label AS {name})"), {"label": label})
    finally:
        engine.dispose()


@postgres_only
def test_downgrade_to_nothing_and_back(empty_database):
    _alembic(empty_database, "upgrade", "head")
    _alembic(empty_database, "downgrade", "base")
    assert _columns(empty_database) == {}
    assert _pg_labels(empty_database) == {}
    _alembic(empty_database, "upgrade", "head")


def _schema(url: str) -> dict[str, dict[str, str]]:
    engine = create_engine(url)
    try:
        insp = inspect(engine)
        return {
            t: {c["name"]: str(c["type"]) for c in insp.get_columns(t)}
            for t in insp.get_table_names()
            if t != "alembic_version"
        }
    finally:
        engine.dispose()


@postgres_only
def test_a_backup_from_before_the_baseline_recovers(empty_database, tmp_path):
    """PR #356 review: a backup taken before 2026-11-25 carries a revision the
    baseline replaced. The runbook's two steps (legacy chain to the baseline, then
    the chain) must bring it to the same schema as a fresh build."""
    _alembic(empty_database, "upgrade", BASELINE)
    _alembic(empty_database, "-c", "alembic_legacy.ini", "downgrade", "b9d3f6a2c418")  # production on 2026-11-20

    env = {**os.environ, "DATABASE_URL": empty_database}
    stuck = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert stuck.returncode != 0, "the chain alone should not know a pre-baseline revision"

    _alembic(empty_database, "-c", "alembic_legacy.ini", "upgrade", BASELINE)
    _alembic(empty_database, "upgrade", "head")
    assert _pg_labels(empty_database) == _orm_enum_labels()

    admin = create_engine(_TEST_URL, isolation_level="AUTOCOMMIT")
    fresh = f"mig_{uuid.uuid4().hex[:12]}"
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{fresh}"'))
    fresh_url = admin.url.set(database=fresh).render_as_string(hide_password=False)
    try:
        _alembic(fresh_url, "upgrade", "head")
        assert _schema(empty_database) == _schema(fresh_url)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{fresh}" WITH (FORCE)'))
        admin.dispose()
