class AdminDAO:
    def __init__(self, db_connector):
        self.db = db_connector

    def get_by_email(self, email: str):
        return self.db.fetch_one(
            "SELECT id, email, display_name, password_hash, is_active FROM admins WHERE email = %s",
            (email,),
        )

    def create(self, email: str, display_name: str, password_hash: str):
        return self.db.execute(
            "INSERT INTO admins (email, display_name, password_hash) VALUES (%s, %s, %s)",
            (email, display_name, password_hash),
        )
