from fastapi import Request

from app.services.auth_service import AuthService


def get_auth_service(request: Request):
    return AuthService(request.app.state.db, request.app.state.config)


def get_current_user(request: Request):
    return get_auth_service(request).current_user(
        request.cookies.get(request.app.state.config.get("USER_COOKIE_NAME"))
    )
