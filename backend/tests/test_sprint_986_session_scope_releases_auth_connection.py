"""Sprint 986 (Codex review on #482): a worker session never waits on the request's auth connection.

The auth dependencies query the user through the request's ``get_db`` session, which keeps its
pool connection until the request ends. A route that then opens a ``session_scope`` session held
two connections at once, so under load every request could hold one and wait for a second: a pool
deadlock. ``get_session_scope`` now closes the request session before each unit opens its own.

Proved with a pool of one connection and no overflow: on the old code the worker session times out.
"""

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

import database
from database import SessionScope, get_db, get_session_scope


@pytest.fixture
def one_connection_pool(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'pool.db'}",
        poolclass=QueuePool,
        pool_size=1,
        max_overflow=0,
        pool_timeout=1,
        connect_args={"check_same_thread": False},
    )
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE person (id INTEGER PRIMARY KEY, name TEXT)"))
        conn.execute(text("INSERT INTO person (id, name) VALUES (1, 'Ada')"))
    monkeypatch.setattr(database, "SessionLocal", sessionmaker(autocommit=False, autoflush=False, bind=engine))
    yield engine
    engine.dispose()


def _app() -> FastAPI:
    app = FastAPI()

    def fake_auth(db: Session = Depends(get_db)) -> dict:
        # Like require_current_user: a read on the request session, which keeps the connection.
        row = db.execute(text("SELECT id, name FROM person WHERE id = 1")).one()
        return {"id": row.id, "name": row.name}

    @app.get("/probe")
    def probe(user: dict = Depends(fake_auth), session_scope: SessionScope = Depends(get_session_scope)) -> dict:
        with session_scope() as db:
            count = db.execute(text("SELECT COUNT(*) FROM person")).scalar()
        with session_scope() as db:  # a second unit in the same request
            name = db.execute(text("SELECT name FROM person WHERE id = :i"), {"i": user["id"]}).scalar()
        return {"count": count, "name": name}

    return app


def test_worker_session_gets_the_connection_the_auth_query_held(one_connection_pool):
    client = TestClient(_app(), raise_server_exceptions=False)
    response = client.get("/probe")
    assert response.status_code == 200, "the worker session waited on the request's auth connection"
    assert response.json() == {"count": 1, "name": "Ada"}
    assert one_connection_pool.pool.checkedout() == 0


def test_loaded_user_stays_readable_after_the_release(one_connection_pool):
    """close() detaches without expiring: column values loaded by auth are still there."""
    from sqlalchemy import Column, Integer, String
    from sqlalchemy.orm import declarative_base

    Base = declarative_base()

    class Person(Base):
        __tablename__ = "person"
        id = Column(Integer, primary_key=True)
        name = Column(String)

    app = FastAPI()

    def fake_auth(db: Session = Depends(get_db)) -> Person:
        return db.get(Person, 1)

    @app.get("/probe")
    def probe(person: Person = Depends(fake_auth), session_scope: SessionScope = Depends(get_session_scope)) -> dict:
        with session_scope() as db:
            db.execute(text("SELECT 1"))
        return {"id": person.id, "name": person.name}

    response = TestClient(app, raise_server_exceptions=False).get("/probe")
    assert response.status_code == 200, response.text
    assert response.json() == {"id": 1, "name": "Ada"}


def test_shared_test_session_is_not_closed(db_session):
    """Under the usual test override (one transactional session for everything) nothing is closed."""
    app = FastAPI()
    app.dependency_overrides[get_db] = lambda: db_session

    db_session.execute(text("SELECT 1"))
    assert db_session.in_transaction()

    @app.get("/probe")
    def probe(session_scope: SessionScope = Depends(get_session_scope)) -> dict:
        with session_scope() as db:
            same = db is db_session
        # close() would have ended the test's transaction (and rolled back its fixtures).
        return {"same": same, "in_transaction": db_session.in_transaction()}

    response = TestClient(app).get("/probe")
    assert response.status_code == 200
    assert response.json() == {"same": True, "in_transaction": True}
