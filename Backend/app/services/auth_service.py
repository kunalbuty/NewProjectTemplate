import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from mysql.connector import IntegrityError
from pwdlib import PasswordHash

from app.data_access.session_dao import SessionDAO
from app.data_access.user_dao import UserDAO
from app.logger import Logger
from app.services.password_policy import validate_password

password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash(secrets.token_urlsafe(32))


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class AuthService:
    def __init__(self, db, config, account_dao=UserDAO, session_dao=SessionDAO):
        self.db = db
        self.config = config
        self.account_dao = account_dao
        self.session_dao = session_dao
        self.log = Logger("Authentication", "auth.log", config)

    def login(self, email: str, password: str, old_token: str | None = None):
        user = self.account_dao(self.db).get_by_email(email.strip().lower())
        valid = password_hasher.verify(password, user["password_hash"] if user else DUMMY_HASH)
        if not user or not valid or not user["is_active"]:
            self.log.Warning("Login rejected; account_type=%s", self.account_dao.__name__)
            raise HTTPException(401, "Email or password is incorrect.")
        token = secrets.token_urlsafe(32)
        expires = datetime.now(UTC).replace(tzinfo=None) + timedelta(
            hours=self.config.get_int("SESSION_HOURS")
        )
        with self.db.transaction() as tx:
            sessions = self.session_dao(tx)
            if old_token:
                sessions.delete(hash_token(old_token))
            sessions.create(hash_token(token), user["id"], expires)
        self.log.Info(
            "Login successful; account_type=%s account_id=%s", self.account_dao.__name__, user["id"]
        )
        return user, token

    def current_user(self, token: str | None):
        user = self.session_dao(self.db).get_user(hash_token(token)) if token else None
        if not user:
            raise HTTPException(401, "Please sign in to continue.")
        return user

    def register(self, body, old_token=None):
        try:
            validate_password(body.password, self.config)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        email = str(body.email).lower()
        name = body.display_name.strip()
        hashed = password_hasher.hash(body.password)
        token = secrets.token_urlsafe(32)
        expires = datetime.now(UTC).replace(tzinfo=None) + timedelta(
            hours=self.config.get_int("SESSION_HOURS")
        )
        try:
            with self.db.transaction() as tx:
                user_id = UserDAO(tx).create(email, name, hashed)
                sessions = SessionDAO(tx)
                if old_token:
                    sessions.delete(hash_token(old_token))
                sessions.create(hash_token(token), user_id, expires)
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise HTTPException(409, "A user with that email already exists.") from exc
            raise
        self.log.Info("User registered; account_id=%s", user_id)
        return {"id": user_id, "email": email, "display_name": name}, token

    def logout(self, token: str | None):
        if token:
            self.session_dao(self.db).delete(hash_token(token))
            self.log.Info("Session revoked; account_type=%s", self.account_dao.__name__)
