"""Create only a project's database/account; never save administrator credentials."""

import getpass
import re

import mysql.connector


def connect_app(config):
    return mysql.connector.connect(
        host=config.get("DB_HOST"),
        port=config.get_int("DB_PORT"),
        user=config.get("DB_USER"),
        password=config.get("DB_PASSWORD"),
        database=config.get("DB_NAME"),
        connection_timeout=5,
    )


def provision(config, admin_user=None, admin_password=None):
    if not re.fullmatch(r"[a-zA-Z0-9_]{1,32}", config.get("DB_USER")):
        raise ValueError("DB_USER must contain 1–32 letters, digits, or underscores")
    admin_user = admin_user or input("MySQL administrator username [root]: ").strip() or "root"
    if admin_password is None:
        admin_password = getpass.getpass("MySQL administrator password: ")
    connection = mysql.connector.connect(
        host=config.get("DB_HOST"),
        port=config.get_int("DB_PORT"),
        user=admin_user,
        password=admin_password,
        connection_timeout=5,
    )
    try:
        with connection.cursor() as cursor:
            # Match the application account to the connecting host, rather than granting '%'.
            cursor.execute("SELECT SUBSTRING_INDEX(USER(), '@', -1)")
            detected_host = cursor.fetchone()[0]
            account_host = config.get("DB_ACCOUNT_HOST") or detected_host
            cursor.execute(
                "SELECT SCHEMA_NAME FROM INFORMATION_SCHEMA.SCHEMATA WHERE SCHEMA_NAME=%s",
                (config.get("DB_NAME"),),
            )
            if cursor.fetchone():
                raise ValueError(
                    "Database already exists. Existing data was not changed. "
                    "Use its valid application credentials or choose a new DB_NAME."
                )
            cursor.execute(
                "SELECT User FROM mysql.user WHERE User=%s AND Host=%s",
                (config.get("DB_USER"), account_host),
            )
            if cursor.fetchone():
                raise ValueError(
                    "Application MySQL account already exists. "
                    "Choose a different DB_USER; its password was not changed."
                )
            cursor.execute(f"CREATE DATABASE `{config.get('DB_NAME')}` CHARACTER SET utf8mb4")
            cursor.execute(
                "CREATE USER %s@%s IDENTIFIED BY %s",
                (config.get("DB_USER"), account_host, config.get("DB_PASSWORD")),
            )
            cursor.execute("SELECT @@GLOBAL.partial_revokes")
            literal_grants = cursor.fetchone()[0]
            # MySQL treats underscores in schema grants as wildcards unless partial_revokes is on.
            grant_database = config.get("DB_NAME")
            if not literal_grants:
                grant_database = grant_database.replace("_", "\\_")
            cursor.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES "
                f"ON `{grant_database}`.* TO %s@%s",
                (config.get("DB_USER"), account_host),
            )
        connection.commit()
        return account_host
    finally:
        connection.close()
