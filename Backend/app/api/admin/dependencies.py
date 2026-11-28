from fastapi import Request

from app.data_access.admin_dao import AdminDAO
from app.data_access.admin_session_dao import AdminSessionDAO
from app.services.auth_service import AuthService


def get_admin_auth_service(request: Request):
    return AuthService(request.app.state.db, request.app.state.config, AdminDAO, AdminSessionDAO)


def get_current_admin(request: Request):
    return get_admin_auth_service(request).current_user(
        request.cookies.get(request.app.state.config.get("ADMIN_COOKIE_NAME"))
    )
