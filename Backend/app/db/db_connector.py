from contextlib import contextmanager
from threading import Lock

from mysql.connector.pooling import MySQLConnectionPool

from app.config import Config
from app.logger import Logger


class Transaction:
    """DAO-compatible executor; the outer transaction owns commit/rollback."""

    def __init__(self, connection):
        self.connection = connection

    def fetch_one(self, query, params=()):
        with self.connection.cursor(dictionary=True, buffered=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()

    def fetch_all(self, query, params=()):
        with self.connection.cursor(dictionary=True, buffered=True) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()

    def execute(self, query, params=()):
        with self.connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.lastrowid


class DBConnector:
    """Thread-safe pool with one borrowed connection per operation/transaction."""

    def __init__(self, config: Config):
        self.config = config
        self._pool = None
        self._lock = Lock()
        self.log = Logger("Database", "database.log", config)

    def open(self):
        with self._lock:
            if self._pool is None:
                self.log.Debug("Opening connection pool")
                self._pool = MySQLConnectionPool(
                    pool_name="app_pool",
                    pool_size=self.config.get_int("DB_POOL_SIZE"),
                    pool_reset_session=True,
                    host=self.config.get("DB_HOST"),
                    port=self.config.get_int("DB_PORT"),
                    database=self.config.get("DB_NAME"),
                    user=self.config.get("DB_USER"),
                    password=self.config.get("DB_PASSWORD"),
                    autocommit=False,
                    connection_timeout=5,
                    time_zone="+00:00",
                    charset="utf8mb4",
                )
                self.log.Info("Connection pool ready; size=%s", self.config.get_int("DB_POOL_SIZE"))

    @contextmanager
    def transaction(self):
        self.open()
        connection = self._pool.get_connection()
        try:
            yield Transaction(connection)
            connection.commit()
        except Exception as exc:
            connection.rollback()
            self.log.Error("Transaction rolled back (%s)", type(exc).__name__)
            raise
        finally:
            connection.close()  # Returns the connection to the pool.

    def fetch_one(self, query, params=()):
        with self.transaction() as tx:
            return tx.fetch_one(query, params)

    def fetch_all(self, query, params=()):
        with self.transaction() as tx:
            return tx.fetch_all(query, params)

    def execute(self, query, params=()):
        with self.transaction() as tx:
            return tx.execute(query, params)
