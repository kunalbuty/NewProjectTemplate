from fastapi import HTTPException
from mysql.connector import IntegrityError

from app.data_access.session_dao import SessionDAO
from app.data_access.user_dao import UserDAO
from app.services.auth_service import password_hasher


class AdminService:
    def __init__(self, db):
        self.db = db

    def list_users(self, limit, offset):
        users = UserDAO(self.db)
        return {"users": users.list_users(limit, offset), "total": users.count()}

    def create_user(self, body):
        users = UserDAO(self.db)
        try:
            user_id = users.create(
                str(body.email).lower(),
                body.display_name.strip(),
                password_hasher.hash(body.password),
            )
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise HTTPException(409, "A user with that email already exists.") from exc
            raise
        return users.get_by_id(user_id)

    def set_active(self, user_id, is_active):
        with self.db.transaction() as tx:
            users = UserDAO(tx)
            if not users.get_by_id(user_id):
                raise HTTPException(404, "User not found.")
            users.set_active(user_id, is_active)
            if not is_active:
                SessionDAO(tx).delete_for_user(user_id)
            return users.get_by_id(user_id)
