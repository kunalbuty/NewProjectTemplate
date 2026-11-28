import os
import re
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
DEFAULTS = {
    "PROJECT_NAME": "project-starter",
    "APP_NAME": "Project Starter",
    "APP_ORIGIN": "http://localhost:5173",
    "ADMIN_ORIGIN": "http://localhost:5174",
    "BACKEND_PORT": "8000",
    "FRONTEND_PORT": "5173",
    "ADMIN_PORT": "5174",
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "3306",
    "DB_NAME": "project_starter",
    "DB_USER": "project_app",
    "DB_PASSWORD": "",
    "DB_POOL_SIZE": "5",
    "COOKIE_SECURE": "false",
    "COMPLEX_PASSWORD": "false",
    "SESSION_HOURS": "24",
    "LOG_DIR": "logs",
    "LOG_LEVEL": "INFO",
    "LOG_CONSOLE_LEVEL": "ERROR",
    "LOG_MAX_BYTES": "5242880",
    "LOG_BACKUP_COUNT": "5",
}


class Config:
    """TraderSim-style access: defaults < .env < process environment < explicit values."""

    def __init__(self, path=ROOT / ".env", values=None):
        self.values = dict(DEFAULTS)
        if path is not None and Path(path).exists():
            self.values.update({k: v for k, v in dotenv_values(path).items() if v is not None})
        self.values.update(os.environ)
        self.values.update(values or {})
        self.values.setdefault("USER_COOKIE_NAME", f"{self.get('DB_NAME')}_session")
        self.values.setdefault("ADMIN_COOKIE_NAME", f"{self.get('DB_NAME')}_admin_session")
        self.validate()

    def get(self, key, default=None):
        return self.values.get(key, default)

    def get_int(self, key, default=None):
        value = self.get(key, default)
        if value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"{key} must be an integer") from exc

    def get_bool(self, key, default=False):
        value = self.get(key, default)
        if isinstance(value, bool):
            return value
        normalized = str(value).lower().strip()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off"}:
            return False
        raise ValueError(f"{key} must be true or false")

    def validate(self):
        if not re.fullmatch(r"[a-zA-Z0-9_]{1,64}", self.get("DB_NAME")):
            raise ValueError("DB_NAME must contain 1–64 letters, digits, or underscores")
        for key in ("DB_PORT", "BACKEND_PORT", "FRONTEND_PORT", "ADMIN_PORT"):
            if not 1 <= self.get_int(key) <= 65535:
                raise ValueError(f"{key} must be between 1 and 65535")
        for key, maximum in (
            ("DB_POOL_SIZE", 32),
            ("SESSION_HOURS", 168),
            ("LOG_MAX_BYTES", 100_000_000),
            ("LOG_BACKUP_COUNT", 100),
        ):
            if not 1 <= self.get_int(key) <= maximum:
                raise ValueError(f"{key} must be between 1 and {maximum}")
        self.get_bool("COOKIE_SECURE")
        self.get_bool("COMPLEX_PASSWORD")
        for key in ("LOG_LEVEL", "LOG_CONSOLE_LEVEL"):
            if self.get(key).upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
                raise ValueError(f"Invalid {key}")


@lru_cache
def get_config():
    return Config()
