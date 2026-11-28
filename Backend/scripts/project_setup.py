"""Interactive, rerunnable project setup after Python dependency bootstrap."""

import argparse
import html
import json
import os
import re
import secrets
import socket
import subprocess
import sys

import mysql.connector
from dotenv import dotenv_values

from app.config import ROOT, Config
from app.db.db_connector import DBConnector
from scripts.provision import connect_app, provision
from scripts.repository import set_repository
from scripts.setup_db import migrate, seed_default_admin


def ask(label, default=None):
    value = input(f"{label}" + (f" [{default}]" if default is not None else "") + ": ").strip()
    return value or default or ""


def yes(label, default=True):
    return ask(label + (" (Y/n)" if default else " (y/N)"), "y" if default else "n").lower() in {
        "y",
        "yes",
    }


def slugify(name):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].rstrip("-")
    if not slug:
        raise ValueError("Project name must include a letter or number")
    return slug


def write_env(path, values):
    """Atomically replace a private dotenv file; never shell-source its contents."""
    lines = []
    for key, value in values.items():
        if value is None:
            continue
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            continue
        value = str(value)
        if "\n" in value or "\r" in value:
            raise ValueError(f"{key} must be a single line")
        escaped = value.replace("\\", "\\\\").replace("'", "\\'")
        lines.append(f"{key}='{escaped}'")
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    temporary.chmod(0o600)
    temporary.replace(path)


def available_port(start, reserved):
    for port in range(start, min(start + 100, 65536)):
        if port in reserved:
            continue
        try:
            with socket.socket() as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("127.0.0.1", port))
            with socket.socket(socket.AF_INET6) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("::1", port))
            return port
        except OSError:
            continue
    raise ValueError("No available development port found")


def metadata(name, slug):
    for folder, suffix, title in (
        ("Frontend", "frontend", name),
        ("Admin/Frontend", "admin-frontend", f"{name} Administration"),
    ):
        for filename in ("package.json", "package-lock.json"):
            path = ROOT / folder / filename
            document = json.loads(path.read_text())
            document["name"] = f"{slug}-{suffix}"
            if "packages" in document and "" in document["packages"]:
                document["packages"][""]["name"] = document["name"]
            path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        index = ROOT / folder / "index.html"
        index.write_text(
            re.sub(
                r"<title>.*?</title>",
                lambda _: f"<title>{html.escape(title)}</title>",
                index.read_text(),
            ),
            encoding="utf-8",
        )
    readme = ROOT / "README.md"
    text = readme.read_text()
    readme.write_text("# " + name + "\n" + text.split("\n", 1)[1], encoding="utf-8")


def configure():
    path = ROOT / ".env"
    saved = dict(dotenv_values(path)) if path.exists() else {}
    if saved.get("PROJECT_CONFIGURED") == "true":
        print(f"Reusing project configuration: {saved.get('APP_NAME')}")
        saved["PROJECT_ROOT"] = str(ROOT.resolve())
        saved.setdefault("COMPLEX_PASSWORD", "false")
        write_env(path, saved)
        # Database credentials and ports remain stable on reruns.
        return saved
    name = ask("Project display name", saved.get("APP_NAME") or ROOT.name)
    if not name or len(name) > 100 or any(ord(c) < 32 for c in name):
        raise ValueError("Project name must be 1–100 printable characters")
    slug = slugify(ask("Project slug", slugify(name)))
    database = ask("New database name", slug.replace("-", "_"))
    username = ask("New application MySQL username", slug.replace("-", "_")[:28] + "_app")
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,32}", username):
        raise ValueError("DB_USER must contain 1–32 letters, digits, or underscores")
    values = {
        k: v
        for k, v in saved.items()
        if k
        not in {
            "MYSQL_ROOT_PASSWORD",
            "DB_ADMIN_PASSWORD",
            "DB_ADMIN_USER",
        }
    }
    values.update(
        {
            "PROJECT_CONFIGURED": "true",
            "PROJECT_NAME": slug,
            "PROJECT_ROOT": str(ROOT.resolve()),
            "APP_NAME": name,
            "DB_HOST": ask("MySQL host", saved.get("DB_HOST") or "127.0.0.1"),
            "DB_PORT": ask("MySQL port", saved.get("DB_PORT") or "3306"),
            "DB_NAME": database,
            "DB_USER": username,
            "DB_PASSWORD": secrets.token_urlsafe(32),
            "DB_POOL_SIZE": "5",
            "COOKIE_SECURE": "false",
            "COMPLEX_PASSWORD": saved.get("COMPLEX_PASSWORD") or "false",
            "SESSION_HOURS": "24",
            "LOG_LEVEL": "INFO",
            "LOG_CONSOLE_LEVEL": "ERROR",
            "LOG_MAX_BYTES": "5242880",
            "LOG_BACKUP_COUNT": "5",
            "VITE_APP_NAME": name,
        }
    )
    reserved = set()
    for key, default in (("BACKEND_PORT", 8000), ("FRONTEND_PORT", 5173), ("ADMIN_PORT", 5174)):
        port = int(ask(key.replace("_", " ").title(), available_port(default, reserved)))
        if not 1 <= port <= 65535 or port in reserved:
            raise ValueError("Application ports must be distinct numbers between 1 and 65535")
        if available_port(port, set()) != port:
            raise ValueError(f"Port {port} is already in use")
        reserved.add(port)
        values[key] = str(port)
    values["APP_ORIGIN"] = f"http://localhost:{values['FRONTEND_PORT']}"
    values["ADMIN_ORIGIN"] = f"http://localhost:{values['ADMIN_PORT']}"
    Config(path=None, values=values)  # Validate before saving anything.
    write_env(path, values)  # Save generated credentials before any nontransactional MySQL DDL.
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-start", action="store_true", help="Do not offer to start services")
    args = parser.parse_args()
    values = configure()
    if values.get("REPOSITORY_CONFIGURED") != "true":
        url = ask("New repository URL (HTTPS or SSH; Enter to keep current remote)")
        if url:
            set_repository(ROOT, url)
            print("Origin now points to the new repository. No commits were pushed.")
        values["REPOSITORY_CONFIGURED"] = "true"
        write_env(ROOT / ".env", values)
    config = Config(values=values)
    try:
        connection = connect_app(config)
        connection.close()
        print("Application database connection verified; existing credentials preserved.")
    except mysql.connector.Error:
        print("Provisioning a new database and a schema-scoped MySQL account.")
        values["DB_ACCOUNT_HOST"] = provision(config)
        connection = connect_app(config)
        connection.close()
        write_env(ROOT / ".env", values)
    migrate(config)
    metadata(config.get("APP_NAME"), config.get("PROJECT_NAME"))
    admin_env = ROOT / "Admin/.env"
    admin_values = dict(dotenv_values(admin_env)) if admin_env.exists() else {}
    admin_values = {k: v for k, v in admin_values.items() if k.startswith("VITE_")}
    admin_values.update(
        {
            "VITE_APP_NAME": config.get("APP_NAME") + " Administration",
            "VITE_MAIN_APP_URL": config.get("APP_ORIGIN"),
        }
    )
    write_env(admin_env, admin_values)
    for folder in ("Frontend", "Admin/Frontend"):
        subprocess.run(["npm", "ci"], cwd=ROOT / folder, check=True)
    db = DBConnector(config)
    has_admin = db.fetch_one("SELECT id FROM admins WHERE is_active = TRUE LIMIT 1")
    if not has_admin:
        seed_default_admin(config)
    else:
        print("An active application admin already exists; its password is unchanged.")
    print(f"Setup complete. Main: {config.get('APP_ORIGIN')}  Admin: {config.get('ADMIN_ORIGIN')}")
    print(
        "Application DB credentials are in .env (mode 600). MySQL admin credentials were not saved."
    )
    if not args.no_start and yes("Start all application processes now?"):
        subprocess.run(
            [sys.executable, str(ROOT / "scripts/manage.py"), "start", "all"], check=True
        )


if __name__ == "__main__":
    try:
        main()
    except mysql.connector.Error as error:
        print(
            f"MySQL setup failed (error {error.errno}). Check server access and privileges. "
            "Saved app credentials are retained; "
            "existing databases/accounts are never overwritten.",
            file=sys.stderr,
        )
        sys.exit(1)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"Setup stopped: {error}", file=sys.stderr)
        sys.exit(1)
