class UserDAO:
    def __init__(self, db_connector):
        self.db = db_connector

    def get_by_email(self, email: str):
        return self.db.fetch_one(
            "SELECT id, email, display_name, password_hash, is_active FROM users WHERE email = %s",
            (email,),
        )

    def create(self, email: str, display_name: str, password_hash: str):
        return self.db.execute(
            "INSERT INTO users (email, display_name, password_hash) VALUES (%s, %s, %s)",
            (email, display_name, password_hash),
        )

    def list_users(self, limit: int, offset: int):
        return self.db.fetch_all(
            "SELECT id, email, display_name, is_active FROM users "
            "ORDER BY id DESC LIMIT %s OFFSET %s",
            (limit, offset),
        )

    def count(self):
        return self.db.fetch_one("SELECT COUNT(*) AS total FROM users")["total"]

    def get_by_id(self, user_id: int):
        return self.db.fetch_one(
            "SELECT id, email, display_name, is_active FROM users WHERE id = %s",
            (user_id,),
        )

    def set_active(self, user_id: int, is_active: bool):
        self.db.execute("UPDATE users SET is_active = %s WHERE id = %s", (is_active, user_id))
