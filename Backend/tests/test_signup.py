from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from mysql.connector import IntegrityError

from app.config import Config
from app.main import create_app
from app.services.auth_service import hash_token, password_hasher
from app.services.password_policy import validate_password
from scripts.setup_db import seed_default_admin


@pytest.mark.parametrize("complexity", [False, True])
def test_signup_policy_and_session(tmp_path, complexity):
    config = Config(
        path=None,
        values={
            "COMPLEX_PASSWORD": complexity,
            "LOG_DIR": str(tmp_path),
            "APP_ORIGIN": "http://localhost:5173",
            "DB_NAME": "signup_test",
        },
    )
    db = MagicMock()
    db.execute.return_value = 7

    @contextmanager
    def transaction():
        yield db

    db.transaction = transaction
    body = {"email": "new@example.com", "display_name": " New User ", "password": "simple"}
    headers = {"Origin": "http://localhost:5173"}
    with TestClient(create_app(config, db)) as client:
        assert client.post("/api/auth/signup", json=body).status_code == 403
        db.execute.assert_not_called()
        response = client.post("/api/auth/signup", json=body, headers=headers)
        if complexity:
            assert response.status_code == 422
            db.execute.assert_not_called()
            body["password"] = "Complex-Password1"
            response = client.post("/api/auth/signup", json=body, headers=headers)
        assert response.status_code == 201
        assert response.json() == {"id": 7, "email": body["email"], "display_name": "New User"}
        token = next(iter(response.cookies.values()))
        calls = db.execute.call_args_list
        assert "INSERT INTO users" in calls[0].args[0]
        assert password_hasher.verify(body["password"], calls[0].args[1][2])
        assert calls[1].args[1][0] == hash_token(token)
        assert "HttpOnly" in response.headers["set-cookie"]
        assert client.get("/api/admin/users").status_code == 401
        db.execute.side_effect = IntegrityError(errno=1062, msg="duplicate")
        assert client.post("/api/auth/signup", json=body, headers=headers).status_code == 409


@pytest.mark.parametrize(
    "password",
    [
        "",
        "x" * 129,
        "alllowercase12!",
        "ALLUPPERCASE12!",
        "NoNumbersHere!",
        "NoSymbolsHere123",
        "Short1!",
    ],
)
def test_complex_policy_rejects_invalid_passwords(password):
    with pytest.raises(ValueError):
        validate_password(password, Config(path=None, values={"COMPLEX_PASSWORD": True}))


def test_default_admin_is_hashed_and_never_reset():
    config = Config(path=None, values={"COMPLEX_PASSWORD": True})
    with patch("scripts.setup_db.DBConnector"), patch("scripts.setup_db.AdminDAO") as dao_type:
        dao = dao_type.return_value
        dao.get_by_email.return_value = None
        seed_default_admin(config)
        assert dao.create.call_args.args[:2] == ("admin", "Administrator")
        assert password_hasher.verify("admin", dao.create.call_args.args[2])
        dao.create.reset_mock()
        dao.get_by_email.return_value = {"id": 1, "is_active": False}
        seed_default_admin(config)
        dao.create.assert_not_called()


def test_default_admin_login(tmp_path):
    db = MagicMock()

    @contextmanager
    def transaction():
        yield db

    db.transaction = transaction
    db.fetch_one.return_value = {
        "id": 1,
        "email": "admin",
        "display_name": "Administrator",
        "is_active": True,
        "password_hash": password_hasher.hash("admin"),
    }
    config = Config(
        path=None,
        values={
            "COMPLEX_PASSWORD": True,
            "LOG_DIR": str(tmp_path),
            "ADMIN_ORIGIN": "http://localhost:5174",
        },
    )
    with TestClient(create_app(config, db)) as client:
        response = client.post(
            "/api/admin/auth/login",
            json={"email": "admin", "password": "admin"},
            headers={"Origin": "http://localhost:5174"},
        )
        assert response.status_code == 200
        assert "password_hash" not in response.json()
