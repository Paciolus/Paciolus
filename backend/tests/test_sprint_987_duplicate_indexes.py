"""Sprint 987: no index duplicates another index on the same table.

Three layers:

* the models: no single-column index on a primary-key column, and no
  non-unique single-column index whose column leads a composite index or
  unique constraint on the same table (either one is pure write cost);
* the chain against the models: a SQLite database built by ``alembic upgrade
  head`` holds exactly the indexes ``create_all()`` builds (the Sprint 737/797
  parity tests compare tables, columns and foreign keys, not indexes);
* revision ``b987c4d2e1f0`` itself (drops 38, adds the 2 ``archived_at``
  indexes the models always declared and the chain never built): up, down and
  up again, on SQLite always and
  on PostgreSQL in the backend-tests-postgres job.

Every measurement that touches ``Base.metadata`` and a database runs in a
subprocess (see ``test_alembic_models_parity.py``: a PostgreSQL
``create_all()`` elsewhere in the session would otherwise contaminate it).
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
from sqlalchemy import PrimaryKeyConstraint, UniqueConstraint, create_engine, inspect, text

from db_url import normalize_database_url

BACKEND = Path(__file__).resolve().parents[1]
VERSIONS = BACKEND / "migrations" / "alembic" / "versions"
REVISION = "b987c4d2e1f0"
PREVIOUS = "a920c7e1d5b3"


def _migration() -> ModuleType:
    path = next(VERSIONS.glob(f"{REVISION}_*.py"))
    spec = importlib.util.spec_from_file_location(f"migration_{REVISION}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _dropped() -> set[tuple[str, str]]:
    return {(table, index) for table, index, _ in _migration().DROPPED}


def _created() -> set[tuple[str, str]]:
    return {(table, index) for table, index, _ in _migration().CREATED}


# ---------------------------------------------------------------------------
# The models
# ---------------------------------------------------------------------------


def _metadata():
    from database import Base
    from model_registry import import_all_models

    import_all_models()
    return Base.metadata


def test_no_model_indexes_its_primary_key_twice():
    offenders = [
        f"{table.name}.{index.name}"
        for table in _metadata().tables.values()
        for index in table.indexes
        if [c.name for c in index.columns] == [c.name for c in table.primary_key.columns]
    ]
    assert not offenders, f"primary key already has a unique index; drop index=True from: {sorted(offenders)}"


def test_no_single_column_index_duplicates_a_composite_prefix():
    offenders = []
    for table in _metadata().tables.values():
        composites = [*table.indexes] + [
            c for c in table.constraints if isinstance(c, (UniqueConstraint, PrimaryKeyConstraint))
        ]
        leading = {[c.name for c in obj.columns][0]: obj.name for obj in composites if len(obj.columns) > 1}
        for index in table.indexes:
            cols = [c.name for c in index.columns]
            if len(cols) == 1 and not index.unique and cols[0] in leading:
                offenders.append(f"{table.name}.{index.name} (covered by {leading[cols[0]]})")
    assert not offenders, f"single-column indexes a composite already serves: {sorted(offenders)}"


def test_every_dropped_prefix_keeps_its_composite():
    """No foreign key loses its only index: each covering composite still exists."""
    metadata = _metadata()
    for table, _index, column, composite in _migration().COMPOSITE_PREFIXES:
        t = metadata.tables[table]
        found = {obj.name: [c.name for c in obj.columns] for obj in [*t.indexes, *t.constraints] if obj.name}
        assert composite in found, f"{table}: covering composite {composite} is gone"
        assert found[composite][0] == column, f"{table}.{composite} no longer leads with {column}"


def test_the_migration_drops_38_distinct_indexes_and_adds_2():
    module = _migration()
    assert len(module.PRIMARY_KEY_DUPLICATES) == 28
    assert len(module.COMPOSITE_PREFIXES) == 10
    assert len(_dropped()) == 38
    assert len(_created()) == 2 and not _created() & _dropped()


# ---------------------------------------------------------------------------
# The chain against the models (SQLite)
# ---------------------------------------------------------------------------


def test_alembic_head_matches_base_metadata_indexes(tmp_path):
    alembic_db = (tmp_path / "alembic_ix.db").as_posix()
    models_db = (tmp_path / "models_ix.db").as_posix()
    program = (
        "import json, sys\n"
        "sys.path.insert(0, %r)\n"
        "from tests.test_alembic_models_parity import _alembic_upgrade_head, _create_all_against\n"
        "from sqlalchemy import create_engine, inspect\n"
        "def ix(url):\n"
        "    insp = inspect(create_engine(url))\n"
        "    return {t: sorted([i['name'], i['column_names'], bool(i['unique'])] for i in insp.get_indexes(t))\n"
        "            for t in insp.get_table_names() if t != 'alembic_version'}\n"
        "_alembic_upgrade_head('sqlite:///%s')\n"
        "_create_all_against(create_engine('sqlite:///%s'))\n"
        "sys.stdout.write('@@' + json.dumps({'alembic': ix('sqlite:///%s'), 'models': ix('sqlite:///%s')}))\n"
    ) % (str(BACKEND), alembic_db, models_db, alembic_db, models_db)
    env = {**os.environ, "PYTHONPATH": str(BACKEND)}
    env.pop("TEST_DATABASE_URL", None)
    proc = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, cwd=str(BACKEND), env=env, timeout=180
    )
    assert proc.returncode == 0, f"probe subprocess failed:\n{proc.stdout}\n{proc.stderr}"
    payload = json.loads(proc.stdout.split("@@", 1)[1])
    alembic_ix, models_ix = payload["alembic"], payload["models"]
    assert alembic_ix and models_ix, "a probe reported no tables"
    assert sum(len(v) for v in models_ix.values()) > 50, "the models probe saw almost no indexes"

    drift = []
    for table in sorted(set(alembic_ix) | set(models_ix)):
        a = {json.dumps(i) for i in alembic_ix.get(table, [])}
        m = {json.dumps(i) for i in models_ix.get(table, [])}
        if a - m:
            drift.append(f"  {table}: in Alembic but not in model: {sorted(a - m)}")
        if m - a:
            drift.append(f"  {table}: in model but not in Alembic: {sorted(m - a)}")
    assert not drift, "Index drift between Alembic head and Base.metadata:\n" + "\n".join(drift)


# ---------------------------------------------------------------------------
# The revision: up, down, up
# ---------------------------------------------------------------------------


def _alembic(url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": url}
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr[-3000:]


def _indexes(url: str) -> set[tuple[str, str]]:
    engine = create_engine(url)
    try:
        insp = inspect(engine)
        return {(t, i["name"]) for t in insp.get_table_names() for i in insp.get_indexes(t)}
    finally:
        engine.dispose()


def _round_trip(url: str) -> None:
    dropped, created = _dropped(), _created()
    _alembic(url, "upgrade", PREVIOUS)
    assert dropped <= _indexes(url), f"the chain never created: {sorted(dropped - _indexes(url))}"
    before = _indexes(url)
    assert not created & before, f"already present before the revision: {sorted(created & before)}"

    _alembic(url, "upgrade", REVISION)
    after = _indexes(url)
    assert not dropped & after, f"still present: {sorted(dropped & after)}"
    assert before - after == dropped, f"dropped something else too: {sorted((before - after) - dropped)}"
    assert after - before == created, f"created something else: {sorted((after - before) - created)}"

    _alembic(url, "downgrade", PREVIOUS)
    assert _indexes(url) == before

    _alembic(url, "upgrade", "head")
    assert not dropped & _indexes(url)
    assert created <= _indexes(url)


def test_upgrade_downgrade_upgrade_on_sqlite(tmp_path):
    _round_trip(f"sqlite:///{(tmp_path / 'roundtrip.db').as_posix()}")


_TEST_URL = normalize_database_url(os.environ.get("TEST_DATABASE_URL", ""))


@pytest.mark.skipif(not _TEST_URL.startswith("postgresql"), reason="needs TEST_DATABASE_URL on PostgreSQL")
def test_upgrade_downgrade_upgrade_on_postgresql():
    admin = create_engine(_TEST_URL, isolation_level="AUTOCOMMIT")
    name = f"mig987_{uuid.uuid4().hex[:12]}"
    with admin.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{name}"'))
    try:
        url = admin.url.set(database=name).render_as_string(hide_password=False)
        _round_trip(url)
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
