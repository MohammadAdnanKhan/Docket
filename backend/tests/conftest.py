import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import _normalise_db_url
from app.db import Base, init_db, make_engine
from app.deps import get_db
from app.main import app
from app.models import User
from app.security import hash_password

PASSWORD = "test-pass"
PASSWORD_HASH = hash_password(PASSWORD)  # bcrypt is slow on purpose; hash once per run


@pytest.fixture()
def db_session(tmp_path):
    # SQLite by default. Set TEST_DATABASE_URL to run the same suite against Postgres.
    url = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    engine = make_engine(_normalise_db_url(url))
    Base.metadata.drop_all(engine)
    init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    yield Session
    engine.dispose()


@pytest.fixture()
def client(db_session):
    def _get_db():
        db = db_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def people(db_session):
    """manager, two members and an outsider who is on no project."""
    with db_session() as db:
        rows = {
            name: User(name=name.title(), email=f"{name}@t.test", role=role, password_hash=PASSWORD_HASH)
            for name, role in [("boss", "manager"), ("ann", "member"), ("ben", "member"), ("out", "member")]
        }
        db.add_all(rows.values())
        db.commit()
        return {k: v.id for k, v in rows.items()}


@pytest.fixture()
def auth(client, people):
    """auth['ann'] -> headers for that user."""
    headers = {}
    for name in people:
        r = client.post("/api/auth/login", json={"email": f"{name}@t.test", "password": PASSWORD})
        assert r.status_code == 200, r.text
        headers[name] = {"Authorization": f"Bearer {r.json()['token']}"}
    return headers


@pytest.fixture()
def project(client, auth, people):
    r = client.post(
        "/api/projects",
        json={"key": "ACME", "name": "Acme", "owner_id": people["boss"], "member_ids": [people["ann"], people["ben"]]},
        headers=auth["boss"],
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture()
def make_task(client, auth, project):
    def _make(as_user="ann", **fields):
        body = {"project_id": project["id"], "title": "A task", **fields}
        r = client.post("/api/tasks", json=body, headers=auth[as_user])
        assert r.status_code == 201, r.text
        return r.json()

    return _make


def move(client, headers, task_id, to):
    return client.post(f"/api/tasks/{task_id}/move", json={"to": to}, headers=headers)


def walk(client, headers, task_id, *statuses):
    for s in statuses:
        r = move(client, headers, task_id, s)
        assert r.status_code == 200, r.text
    return r.json()
