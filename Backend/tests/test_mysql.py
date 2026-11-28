"""User and admin authentication through the shared API and real MySQL."""

import os
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import Config
from app.data_access.admin_dao import AdminDAO
from app.data_access.user_dao import UserDAO
from app.db.db_connector import DBConnector
from app.main import create_app
from app.services.auth_service import password_hasher
from scripts.setup_db import migrate

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_MYSQL_TESTS") != "1",
        reason="Requires RUN_MYSQL_TESTS=1 and a *_test database",
    ),
]
ORIGIN = {"Origin": "http://localhost:5173"}
ADMIN_ORIGIN = {"Origin": "http://localhost:5174"}


def test_signup_persists_user_and_session_without_admin_access():
    config = Config(values={"COMPLEX_PASSWORD": False, "APP_ORIGIN": "http://localhost:5173"})
    assert config.get("DB_NAME").endswith("_test")
    migrate(config)
    db = DBConnector(config)
    email = f"signup-{uuid.uuid4().hex}@example.com"
    body = {"email": email, "display_name": "New User", "password": "simple"}
    try:
        with TestClient(create_app(config, db)) as client:
            response = client.post("/api/auth/signup", headers=ORIGIN, json=body)
            assert response.status_code == 201
            account = UserDAO(db).get_by_email(email)
            assert password_hasher.verify("simple", account["password_hash"])
            assert client.get("/api/content").status_code == 200
            assert client.get("/api/admin/users").status_code == 401
            assert AdminDAO(db).get_by_email(email) is None
            assert client.post("/api/auth/signup", headers=ORIGIN, json=body).status_code == 409
            assert client.get("/api/content").status_code == 200
            assert client.post("/api/auth/logout", headers=ORIGIN).status_code == 204
            assert client.post("/api/auth/login", headers=ORIGIN, json=body).status_code == 200
    finally:
        db.execute("DELETE FROM users WHERE email = %s", (email,))


def test_shared_api_keeps_user_and_admin_authentication_separate():
    config = Config(
        values={"APP_ORIGIN": "http://localhost:5173", "ADMIN_ORIGIN": "http://localhost:5174"}
    )
    assert config.get("DB_NAME").endswith("_test")
    migrate(config)
    migrate(config)
    db = DBConnector(config)
    app = create_app(config, db)
    suffix = uuid.uuid4().hex
    email, admin_email, new_email = [
        f"{prefix}-{suffix}@example.com"
        for prefix in (
            "user",
            "admin",
            "new",
        )
    ]
    password = "integration-password"
    hashed = password_hasher.hash(password)
    user_id = UserDAO(db).create(email, "Test User", hashed)
    admin_id = AdminDAO(db).create(admin_email, "Test Admin", hashed)
    try:
        with (
            TestClient(app) as main,
            TestClient(app) as admin,
        ):
            assert main.get("/api/health/ready").status_code == 200
            assert main.get("/api/admin/users").status_code == 401
            assert admin.get("/api/content").status_code == 401
            assert (
                main.post(
                    "/api/auth/login",
                    headers=ORIGIN,
                    json={
                        "email": admin_email,
                        "password": password,
                    },
                ).status_code
                == 401
            )
            assert (
                admin.post(
                    "/api/admin/auth/login",
                    headers=ADMIN_ORIGIN,
                    json={
                        "email": email,
                        "password": password,
                    },
                ).status_code
                == 401
            )
            assert (
                main.post(
                    "/api/auth/login",
                    headers=ORIGIN,
                    json={
                        "email": email,
                        "password": password,
                    },
                ).status_code
                == 200
            )
            assert main.get("/api/content").status_code == 200
            # A real user session grants no admin access, regardless of the client sending it.
            admin.cookies.update(main.cookies)
            assert admin.get("/api/admin/users").status_code == 401
            assert (
                admin.post(
                    "/api/admin/auth/login",
                    headers=ADMIN_ORIGIN,
                    json={
                        "email": admin_email,
                        "password": password,
                    },
                ).status_code
                == 200
            )
            assert admin.get("/api/admin/users").status_code == 200
            body = {"email": new_email, "display_name": "New", "password": password}
            assert (
                admin.post("/api/admin/users", headers=ADMIN_ORIGIN, json=body).status_code == 201
            )
            assert (
                admin.post("/api/admin/users", headers=ADMIN_ORIGIN, json=body).status_code == 409
            )
            assert (
                admin.patch(
                    f"/api/admin/users/{user_id}",
                    headers=ADMIN_ORIGIN,
                    json={"is_active": False},
                ).status_code
                == 200
            )
            assert main.get("/api/content").status_code == 401
            assert (
                admin.patch(
                    f"/api/admin/users/{user_id}",
                    headers=ADMIN_ORIGIN,
                    json={"is_active": True},
                ).status_code
                == 200
            )
            assert main.get("/api/content").status_code == 401
            assert admin.post("/api/admin/auth/logout", headers=ADMIN_ORIGIN).status_code == 204
            assert admin.get("/api/admin/users").status_code == 401
        with pytest.raises(RuntimeError), db.transaction() as tx:
            UserDAO(tx).create(f"rollback-{suffix}@example.com", "Rollback", hashed)
            raise RuntimeError("Force rollback")
        assert UserDAO(db).get_by_email(f"rollback-{suffix}@example.com") is None
    finally:
        db.execute("DELETE FROM users WHERE email IN (%s, %s)", (email, new_email))
        db.execute("DELETE FROM admins WHERE id = %s", (admin_id,))
