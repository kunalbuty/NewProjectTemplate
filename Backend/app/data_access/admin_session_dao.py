class AdminSessionDAO:
    def __init__(self, db_connector):
        self.db = db_connector

    def create(self, token_hash: str, user_id: int, expires_at):
        self.db.execute(
            "INSERT INTO admin_sessions (token_hash, admin_id, expires_at) VALUES (%s, %s, %s)",
            (token_hash, user_id, expires_at),
        )

    def get_user(self, token_hash: str):
        return self.db.fetch_one(
            """SELECT a.id, a.email, a.display_name
               FROM admin_sessions s JOIN admins a ON a.id = s.admin_id
               WHERE s.token_hash = %s AND s.expires_at > UTC_TIMESTAMP()
                 AND a.is_active = TRUE""",
            (token_hash,),
        )

    def delete(self, token_hash: str):
        self.db.execute("DELETE FROM admin_sessions WHERE token_hash = %s", (token_hash,))

    def delete_expired(self):
        self.db.execute("DELETE FROM admin_sessions WHERE expires_at <= UTC_TIMESTAMP()")
