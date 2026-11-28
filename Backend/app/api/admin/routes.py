from fastapi import APIRouter, Depends, Query, Request, Response

from app.api.admin.dependencies import get_admin_auth_service, get_current_admin
from app.api.admin.schemas import (
    AdminLoginRequest,
    CreateUserRequest,
    ManagedUserResponse,
    UserListResponse,
    UserStatusRequest,
)
from app.schemas import UserResponse
from app.services.admin_service import AdminService

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.post("/auth/login", response_model=UserResponse)
def login(body: AdminLoginRequest, request: Request, response: Response):
    config = request.app.state.config
    admin, token = get_admin_auth_service(request).login(
        str(body.email), body.password, request.cookies.get(config.get("ADMIN_COOKIE_NAME"))
    )
    response.set_cookie(
        config.get("ADMIN_COOKIE_NAME"),
        token,
        httponly=True,
        secure=config.get_bool("COOKIE_SECURE"),
        samesite="lax",
        max_age=config.get_int("SESSION_HOURS") * 3600,
        path="/api/admin",
    )
    return admin


@router.get("/auth/me", response_model=UserResponse)
def me(admin=Depends(get_current_admin)):
    return admin


@router.post("/auth/logout", status_code=204)
def logout(request: Request):
    config = request.app.state.config
    get_admin_auth_service(request).logout(request.cookies.get(config.get("ADMIN_COOKIE_NAME")))
    response = Response(status_code=204)
    response.delete_cookie(
        config.get("ADMIN_COOKIE_NAME"),
        path="/api/admin",
        secure=config.get_bool("COOKIE_SECURE"),
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/users", response_model=UserListResponse, dependencies=[Depends(get_current_admin)])
def list_users(
    request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)
):
    return AdminService(request.app.state.db).list_users(limit, offset)


@router.post(
    "/users",
    response_model=ManagedUserResponse,
    status_code=201,
    dependencies=[Depends(get_current_admin)],
)
def create_user(body: CreateUserRequest, request: Request):
    return AdminService(request.app.state.db, request.app.state.config).create_user(body)


@router.patch(
    "/users/{user_id}",
    response_model=ManagedUserResponse,
    dependencies=[Depends(get_current_admin)],
)
def set_active(user_id: int, body: UserStatusRequest, request: Request):
    return AdminService(request.app.state.db).set_active(user_id, body.is_active)
