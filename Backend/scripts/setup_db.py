"""Provision an optional local database, apply SQL migrations, and seed a user."""

import argparse
import getpass
import hashlib
from pathlib import Path

import mysql.connector
import sqlparse
from pydantic import EmailStr, TypeAdapter

from app.config import Config
from app.data_access.admin_dao import AdminDAO
from app.data_access.admin_session_dao import AdminSessionDAO
from app.data_access.session_dao import SessionDAO
from app.data_access.user_dao import UserDAO
from app.db.db_connector import DBConnector
from app.services.auth_service import password_hasher
from app.services.password_policy import validate_password
from scripts.provision import provision

MIGRATIONS = Path(__file__).resolve().parents[1] / "sql" / "migrations"


def migrate(config):
    connection = mysql.connector.connect(
        host=config.get("DB_HOST"),
        port=config.get_int("DB_PORT"),
        user=config.get("DB_USER"),
        password=config.get("DB_PASSWORD"),
        database=config.get("DB_NAME"),
        autocommit=True,
    )
    lock_name = "migrate:" + hashlib.sha256(config.get("DB_NAME").encode()).hexdigest()[:48]
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(%s, 30)", (lock_name,))
            if cursor.fetchone()[0] != 1:
                raise RuntimeError("Could not obtain the database migration lock.")
            cursor.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(255) PRIMARY KEY,
                checksum CHAR(64) NOT NULL,
                applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB""")
            cursor.execute("SELECT version, checksum FROM schema_migrations")
            applied = dict(cursor.fetchall())
            for path in sorted(MIGRATIONS.glob("*.sql")):
                sql = path.read_text(encoding="utf-8")
                checksum = hashlib.sha256(sql.encode()).hexdigest()
                if path.name in applied:
                    if applied[path.name] != checksum:
                        raise RuntimeError(f"Applied migration was modified: {path.name}")
                    continue
                for statement in sqlparse.split(sql):
                    cursor.execute(statement)
                cursor.execute(
                    "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                    (path.name, checksum),
                )
                print(f"Applied {path.name}")
            cursor.execute("SELECT RELEASE_LOCK(%s)", (lock_name,))
            cursor.fetchone()
    finally:
        connection.close()


def seed_default_admin(config):
    dao = AdminDAO(DBConnector(config))
    if dao.get_by_email("admin"):
        print("Default admin already exists; credentials and status unchanged.")
        return
    # Explicit bootstrap account; independent of the policy for newly chosen passwords.
    dao.create("admin", "Administrator", password_hasher.hash("admin"))
    print("Default application admin created. Username: admin  Password: admin")


def seed_user(config, email=None, name=None, admin=False):
    label = "admin" if admin else "user"
    email = str(
        TypeAdapter(EmailStr).validate_python(email or input(f"Initial {label} email: "))
    ).lower()
    dao = (AdminDAO if admin else UserDAO)(DBConnector(config))
    if dao.get_by_email(email):
        print("User already exists; password unchanged.")
        return
    name = name or input("Display name: ").strip()
    if not name or len(name) > 100:
        raise ValueError("Display name must be 1–100 characters.")
    password_env = "SEED_ADMIN_PASSWORD" if admin else "SEED_PASSWORD"
    supplied_password = config.get(password_env)
    password = supplied_password or getpass.getpass(f"Initial {label} password: ")
    validate_password(password, config)
    if not supplied_password and password != getpass.getpass("Confirm password: "):
        raise ValueError("Passwords do not match.")
    dao.create(email, name, password_hasher.hash(password))
    print(f"Initial {label} created.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provision", action="store_true", help="Create DB and local app user")
    parser.add_argument("--seed", action="store_true", help="Create an initial login user")
    parser.add_argument("--seed-admin", action="store_true", help="Create an administrator")
    parser.add_argument("--email")
    parser.add_argument("--name")
    args = parser.parse_args()
    config = Config()
    if not config.get("DB_PASSWORD"):
        raise ValueError("Set DB_PASSWORD in .env before setup.")
    if args.provision:
        provision(config)
    migrate(config)
    SessionDAO(DBConnector(config)).delete_expired()
    AdminSessionDAO(DBConnector(config)).delete_expired()
    if args.seed:
        seed_user(config, args.email, args.name)
    if args.seed_admin:
        seed_user(config, args.email, args.name, admin=True)
    print("Database is ready.")


if __name__ == "__main__":
    main()
