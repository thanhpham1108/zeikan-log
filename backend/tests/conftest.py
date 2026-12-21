"""Run integration tests only with the disposable PostgreSQL and R2 runner."""

import os
import secrets
import stat
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy.engine import make_url


@pytest.fixture(scope="session")
def sandbox():
    if os.getenv("ZEIKAN_TEST_MODE") != "local":
        pytest.skip("Run scripts/check.py for isolated integration tests.")
    from zeikan.config import STATE, database_url, settings
    from zeikan.storage import LocalR2, store

    src = make_url(os.environ["DATABASE_URL"])
    host = src.query.get("host")
    if (
        src.host is not None
        or not host
        or not isinstance(host, str)
        or src.database != "zeikan_test"
        or set(src.query) != {"host"}
        or Path(host).resolve() != STATE.parent
        or not stat.S_ISSOCK((STATE.parent / ".s.PGSQL.5432").stat().st_mode)
        or not (STATE.parent / "pg/PG_VERSION").exists()
        or not isinstance(store(), LocalR2)
        or settings().get("ZEIKAN_STORAGE") != "local-r2"
        or database_url().set(drivername=src.drivername) != src
        or database_url(direct=True).set(drivername=src.drivername) != src
    ):
        raise RuntimeError(
            "Integration tests require an isolated Unix socket and local object store."
        )
    store().ready()
    yield


@pytest.fixture
def client(sandbox):
    from fastapi.testclient import TestClient
    from zeikan.db import session
    from zeikan.main import app
    from zeikan.models import Organization, User
    from zeikan.routes.auth import attempts, hasher

    attempts.clear()
    with session() as db:
        org = Organization(slug="test-" + uuid4().hex, name="Synthetic")
        db.add(org)
        db.flush()
        password = secrets.token_urlsafe(24)
        db.add(User(org_id=org.id, username="editor", password_hash=hasher.hash(password)))
        db.commit()
    with TestClient(app, base_url="http://testserver/api/v1/") as http:
        response = http.post(
            "auth/login", json={"workspace": org.slug, "username": "editor", "password": password}
        )
        assert response.status_code == 200
        http.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        yield http
