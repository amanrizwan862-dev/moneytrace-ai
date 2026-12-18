import time
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import SESSION_COOKIE, digest_token, password_hash
from app.database.models import AuditLog, LoginSession, User
from app.main import create_app
from app.seed import DEMO_EMAIL, DEMO_PASSWORD


@pytest.fixture
def client(tmp_path):
    url = f"sqlite:///{(tmp_path / 'test.sqlite3').as_posix()}"
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    app = create_app(Settings(database_url=url, cookie_secure=False, gemini_allow_external=False))
    with TestClient(app) as test_client:
        with Session(app.state.engine) as session:
            session.add(User(
                name="Demo Investigator",
                email=DEMO_EMAIL,
                password_hash=password_hash.hash(DEMO_PASSWORD),
                role="demo",
                created_at=int(time.time()),
            ))
            session.commit()
        yield test_client


def credentials(**overrides):
    return {"email": DEMO_EMAIL, "password": DEMO_PASSWORD, **overrides}


def test_login_remember_me_and_revocation(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/auth/me").status_code == 401
    response = client.post("/api/auth/login", json=credentials(remember=True))
    assert response.status_code == 200
    assert response.json() == {
        "id": 1, "name": "Demo Investigator", "email": DEMO_EMAIL, "role": "demo",
    }
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "Max-Age=604800" in response.headers["set-cookie"]
    assert "SameSite=lax" in response.headers["set-cookie"]
    assert client.get("/api/auth/me").json() == response.json()
    token = client.cookies[SESSION_COOKIE]
    with Session(client.app.state.engine) as session:
        assert session.get(LoginSession, digest_token(token)) is not None
        assert session.get(LoginSession, token) is None

    assert client.post("/api/auth/logout").status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/auth/me").status_code == 401
    with Session(client.app.state.engine) as session:
        actions = session.scalars(select(AuditLog.action).order_by(AuditLog.id)).all()
    assert actions == ["login", "logout"]


def test_invalid_credentials_and_origins(client):
    assert client.post("/api/auth/login", json=credentials(password="wrong")).status_code == 401
    assert client.post("/api/auth/login", json=credentials(email="invalid")).status_code == 422
    assert client.post(
        "/api/auth/login", json=credentials(), headers={"Origin": "https://other.example"}
    ).status_code == 403
    assert client.get("/api/auth/me").status_code == 401


def test_browser_session_expires(client):
    response = client.post("/api/auth/login", json=credentials(), headers={"Origin": "http://testserver"})
    assert response.status_code == 200
    assert "Max-Age" not in response.headers["set-cookie"]
    with Session(client.app.state.engine) as session:
        login = session.get(LoginSession, digest_token(client.cookies[SESSION_COOKIE]))
        login.expires_at = int(time.time()) - 1
        session.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_second_login_rotates_session(client):
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    previous_token = client.cookies[SESSION_COOKIE]
    assert client.post("/api/auth/login", json=credentials()).status_code == 200
    assert client.cookies[SESSION_COOKIE] != previous_token
    with Session(client.app.state.engine) as session:
        assert session.get(LoginSession, digest_token(previous_token)) is None
