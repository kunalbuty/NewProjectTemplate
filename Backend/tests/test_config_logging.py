import logging

import pytest
from fastapi.testclient import TestClient

from app.config import Config
from app.logger import Logger
from app.main import create_app


def test_config_quotes_types_and_environment_precedence(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("APP_NAME='My project'\nDB_PORT=3308\nCOOKIE_SECURE=yes\n")
    monkeypatch.setenv("DB_PORT", "3310")
    config = Config(env)
    assert config.get("APP_NAME") == "My project"
    assert config.get_int("DB_PORT") == 3310
    assert config.get_bool("COOKIE_SECURE") is True
    assert config.get("MISSING", "fallback") == "fallback"
    assert Config(env, {"DB_PORT": "3311"}).get_int("DB_PORT") == 3311


@pytest.mark.parametrize(
    "values",
    [
        {"DB_PORT": "wrong"},
        {"COOKIE_SECURE": "maybe"},
        {"DB_NAME": "bad`name"},
        {"DB_POOL_SIZE": 40},
    ],
)
def test_invalid_config_is_rejected(values):
    with pytest.raises(ValueError):
        Config(path=None, values=values)


def test_logger_deduplicates_redacts_and_preserves_exception(tmp_path):
    config = Config(path=None, values={"LOG_DIR": str(tmp_path), "DB_PASSWORD": "super-secret"})
    first = Logger("Test", "test.log", config)
    second = Logger("Test", "test.log", config)
    assert len(first.get_logger().handlers) == 2
    first.Info("database password super-secret")
    try:
        raise RuntimeError("failure")
    except RuntimeError:
        second.Exception("Operation failed")
    text = (tmp_path / "test.log").read_text()
    assert "super-secret" not in text
    assert text.count("database password [REDACTED]") == 1
    assert "RuntimeError: failure" in text
    assert "test_logger_deduplicates" in text


def test_logging_rotates(tmp_path):
    config = Config(
        path=None, values={"LOG_DIR": str(tmp_path), "LOG_MAX_BYTES": 200, "LOG_BACKUP_COUNT": 2}
    )
    logger = Logger("Rotate", "rotate.log", config)
    for _ in range(20):
        logger.Info("x" * 100)
    assert (tmp_path / "rotate.log.1").exists()
    assert (tmp_path / "rotate.log.2").exists()
    assert not (tmp_path / "rotate.log.3").exists()


def test_request_logs_do_not_include_query_secrets(tmp_path):
    config = Config(path=None, values={"LOG_DIR": str(tmp_path)})
    with TestClient(create_app(config)) as client:
        response = client.get("/api/health/live?password=private-value")
    assert response.status_code == 200
    assert response.headers["x-request-id"] in (tmp_path / "requests.log").read_text()
    assert "private-value" not in (tmp_path / "requests.log").read_text()
    assert "API started" in (tmp_path / "application.log").read_text()
    for handler in logging.getLogger().handlers:
        handler.flush()
