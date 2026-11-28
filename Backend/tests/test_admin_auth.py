from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Config
from app.main import create_app
from app.services.auth_service import hash_token, password_hasher

ORIGIN = {"Origin": "http://localhost:5174"}
ACCOUNT = {
    "id": 1,
    "email": "admin@example.com",
    "display_name": "Admin",
    "password_hash": password_hasher.hash("correct-password"),
    "is_active": True,
}


@pytest.fixture
def client_and_db():
    db = MagicMock()

    @contextmanager
    def transaction():
        yield db

    db.transaction = transaction
    config = Config(
        path=None, values={"DB_NAME": "project_starter", "ADMIN_ORIGIN": "http://localhost:5174"}
    )
    with TestClient(create_app(config, db)) as client:
        yield client, db


def test_admin_login_uses_own_table_and_cookie(client_and_db):
    client, db = client_and_db
    db.fetch_one.return_value = ACCOUNT
    response = client.post(
        "/api/admin/auth/login",
        headers=ORIGIN,
        json={"email": ACCOUNT["email"], "password": "correct-password"},
    )
    assert response.status_code == 200
    assert "password_hash" not in response.json()
    assert "FROM admins" in db.fetch_one.call_args.args[0]
    token = response.cookies["project_starter_admin_session"]
    assert "HttpOnly" in response.headers["set-cookie"]
    assert db.execute.call_args.args[1][0] == hash_token(token)


@pytest.mark.parametrize("path", ["/api/admin/auth/me", "/api/admin/users"])
def test_regular_user_cookie_is_not_admin_auth(client_and_db, path):
    client, db = client_and_db
    client.cookies.set("project_starter_session", "user-token")
    assert client.get(path).status_code == 401
    db.fetch_one.assert_not_called()


def test_user_routes_require_user_auth(client_and_db):
    client, _ = client_and_db
    assert client.get("/api/content").status_code == 401
    assert client.get("/api/auth/me").status_code == 401


@pytest.mark.parametrize("origin", [None, "http://localhost:5173", "https://untrusted.example"])
def test_main_origin_cannot_mutate_admin_app(client_and_db, origin):
    client, db = client_and_db
    headers = {"Origin": origin} if origin else {}
    assert client.post("/api/admin/auth/logout", headers=headers).status_code == 403
    db.execute.assert_not_called()


def test_user_creation_requires_admin_auth(client_and_db):
    client, db = client_and_db
    response = client.post(
        "/api/admin/users",
        headers=ORIGIN,
        json={
            "email": "new@example.com",
            "display_name": "New",
            "password": "long-password",
        },
    )
    assert response.status_code == 401
    db.execute.assert_not_called()


def test_logout_only_revokes_admin_token(client_and_db):
    client, db = client_and_db
    client.cookies.set("project_starter_admin_session", "admin-token")
    response = client.post("/api/admin/auth/logout", headers=ORIGIN)
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert db.execute.call_args.args == (
        "DELETE FROM admin_sessions WHERE token_hash = %s",
        (hash_token("admin-token"),),
    )
