from contextlib import contextmanager
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from mysql.connector import OperationalError

from app.config import Config
from app.main import create_app
from app.services.auth_service import hash_token, password_hasher

ORIGIN = {"Origin": "http://localhost:5173"}
ACCOUNT = {
    "id": 1,
    "email": "alex@example.com",
    "display_name": "Alex",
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
        path=None, values={"DB_NAME": "project_starter", "APP_ORIGIN": "http://localhost:5173"}
    )
    with TestClient(create_app(config, db)) as client:
        yield client, db


@pytest.mark.parametrize("path", ["/api/content", "/api/auth/me"])
def test_protected_routes_reject_anonymous(client_and_db, path):
    client, db = client_and_db
    assert client.get(path).status_code == 401
    db.fetch_one.assert_not_called()


@pytest.mark.parametrize("prefix", [""])
def test_login_sets_http_only_cookie_and_never_returns_hash(client_and_db, prefix):
    client, db = client_and_db
    db.fetch_one.return_value = ACCOUNT
    response = client.post(
        f"/api{prefix}/auth/login",
        headers=ORIGIN,
        json={"email": ACCOUNT["email"], "password": "correct-password"},
    )
    assert response.status_code == 200
    assert "password_hash" not in response.json()
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    raw_token = next(iter(response.cookies.values()))
    parameters = db.execute.call_args.args[1]
    assert parameters[0] == hash_token(raw_token)
    assert raw_token not in parameters


@pytest.mark.parametrize(
    "account,password",
    [
        (None, "correct-password"),
        (ACCOUNT, "wrong-password"),
        ({**ACCOUNT, "is_active": False}, "correct-password"),
    ],
)
def test_invalid_login_has_generic_error(client_and_db, account, password):
    client, db = client_and_db
    db.fetch_one.return_value = account
    response = client.post(
        "/api/auth/login", headers=ORIGIN, json={"email": ACCOUNT["email"], "password": password}
    )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Email or password is incorrect."
    db.execute.assert_not_called()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": "https://untrusted.example"},
        {"Origin": "http://localhost:5174"},
    ],
)
def test_mutations_require_trusted_origin(client_and_db, headers):
    client, db = client_and_db
    response = client.post(
        "/api/auth/login",
        headers=headers,
        json={"email": ACCOUNT["email"], "password": "correct-password"},
    )
    assert response.status_code == 403
    db.fetch_one.assert_not_called()


def test_regular_user_cookie_cannot_authorize_admin(client_and_db):
    client, db = client_and_db
    client.cookies.set("project_starter_session", "user-token")
    assert client.get("/api/admin/users").status_code == 401
    assert (
        client.post(
            "/api/admin/users",
            headers={"Origin": "http://localhost:5174"},
            json={
                "email": "new@example.com",
                "display_name": "New",
                "password": "long-password",
            },
        ).status_code
        == 401
    )
    db.fetch_one.assert_not_called()


def test_admin_cookie_cannot_authorize_user(client_and_db):
    client, db = client_and_db
    client.cookies.set("project_starter_admin_session", "admin-token")
    assert client.get("/api/content").status_code == 401
    db.fetch_one.assert_not_called()


def test_expired_or_unknown_session_is_rejected(client_and_db):
    client, db = client_and_db
    client.cookies.set("project_starter_session", "expired-token")
    db.fetch_one.return_value = None
    assert client.get("/api/auth/me").status_code == 401


def test_logout_revokes_token(client_and_db):
    client, db = client_and_db
    client.cookies.set("project_starter_session", "live-token")
    response = client.post("/api/auth/logout", headers=ORIGIN)
    assert response.status_code == 204
    assert "Max-Age=0" in response.headers["set-cookie"]
    assert db.execute.call_args.args[1] == (hash_token("live-token"),)


def test_database_outage_is_sanitized(client_and_db):
    client, db = client_and_db
    db.fetch_one.side_effect = OperationalError("private database details")
    response = client.get("/api/health/ready")
    assert response.status_code == 503
    assert "private" not in response.text
    assert client.get("/api/health/live").status_code == 200


def test_password_validation_does_not_echo_password(client_and_db):
    client, _ = client_and_db
    response = client.post(
        "/api/auth/login", headers=ORIGIN, json={"email": "bad-email", "password": "private-value"}
    )
    assert response.status_code == 422
    assert "private-value" not in response.text
