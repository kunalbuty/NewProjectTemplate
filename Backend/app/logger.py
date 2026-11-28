import hashlib
import logging
import time
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import Lock

from app.config import ROOT, get_config

request_id = ContextVar("request_id", default="-")
_lock = Lock()


class SafeFormatter(logging.Formatter):
    converter = time.gmtime

    def __init__(self, secret):
        super().__init__(
            "[%(asctime)sZ] [%(levelname)s] [%(request_id)s] "
            "%(name)s:%(lineno)d - %(funcName)s(): %(message)s"
        )
        self.secret = secret

    def format(self, record):
        record.request_id = request_id.get()
        result = super().format(record)
        return result.replace(self.secret, "[REDACTED]") if self.secret else result


class Logger:
    """TraderSim-compatible logger with rotation and duplicate-handler prevention."""

    def __init__(self, name, log_file="application.log", config=None):
        config = config or get_config()
        if Path(log_file).name != log_file:
            raise ValueError("log_file must be a filename, not a path")
        directory = Path(config.get("LOG_DIR"))
        if not directory.is_absolute():
            directory = ROOT / directory
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / log_file
        identity = hashlib.sha256(str(target).encode()).hexdigest()[:12]
        self.logger = logging.getLogger(f"{name}.{identity}")
        self.logger.propagate = False
        with _lock:
            self.logger.setLevel(config.get("LOG_LEVEL").upper())
            if not self.logger.handlers:
                formatter = SafeFormatter(config.get("DB_PASSWORD", ""))
                file_handler = RotatingFileHandler(
                    target,
                    maxBytes=config.get_int("LOG_MAX_BYTES"),
                    backupCount=config.get_int("LOG_BACKUP_COUNT"),
                    encoding="utf-8",
                    delay=True,
                )
                file_handler.setFormatter(formatter)
                console_handler = logging.StreamHandler()
                console_handler.setLevel(config.get("LOG_CONSOLE_LEVEL").upper())
                console_handler.setFormatter(formatter)
                self.logger.addHandler(file_handler)
                self.logger.addHandler(console_handler)

    def Debug(self, message, *args):
        self.logger.debug(message, *args, stacklevel=2)

    def Info(self, message, *args):
        self.logger.info(message, *args, stacklevel=2)

    def Warning(self, message, *args):
        self.logger.warning(message, *args, stacklevel=2)

    def Error(self, message, *args):
        self.logger.error(message, *args, stacklevel=2)

    def Exception(self, message, *args):
        self.logger.exception(message, *args, stacklevel=2)

    def get_logger(self):
        return self.logger
