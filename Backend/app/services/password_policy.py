def validate_password(password, config):
    if not 1 <= len(password) <= 128:
        raise ValueError("Password must be 1–128 characters.")
    if config.get_bool("COMPLEX_PASSWORD") and not (
        len(password) >= 12
        and any(c.islower() for c in password)
        and any(c.isupper() for c in password)
        and any(c.isdigit() for c in password)
        and any(not c.isalnum() and not c.isspace() for c in password)
    ):
        raise ValueError(
            "Password must contain at least 12 characters, including uppercase and lowercase "
            "letters, a number, and a symbol."
        )
