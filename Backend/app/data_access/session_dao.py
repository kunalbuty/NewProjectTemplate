class SessionDAO:
    def __init__(self, db_connector):
        self.db = db_connector

    def create(self, token_hash: str, user_id: int, expires_at):
        self.db.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
            (token_hash, user_id, expires_at),
        )

    def get_user(self, token_hash: str):
        return self.db.fetch_one(
            """SELECT u.id, u.email, u.display_name
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash = %s AND s.expires_at > UTC_TIMESTAMP()
                 AND u.is_active = TRUE""",
            (token_hash,),
        )

    def delete(self, token_hash: str):
        self.db.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))

    def delete_expired(self):
        self.db.execute("DELETE FROM sessions WHERE expires_at <= UTC_TIMESTAMP()")

    def delete_for_user(self, user_id: int):
        self.db.execute("DELETE FROM sessions WHERE user_id = %s", (user_id,))
