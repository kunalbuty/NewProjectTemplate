from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import get_auth_service, get_current_user
from app.schemas import LoginRequest, SignupRequest, UserResponse

router = APIRouter(prefix="/api")


@router.get("/health/live", tags=["health"])
def live():
    return {"status": "ok"}


@router.get("/health/ready", tags=["health"])
def ready(request: Request):
    request.app.state.db.fetch_one("SELECT 1 AS connected")
    return {"status": "ok", "database": "connected"}


@router.post("/auth/login", response_model=UserResponse, tags=["auth"])
def login(body: LoginRequest, request: Request, response: Response):
    config = request.app.state.config
    user, token = get_auth_service(request).login(
        str(body.email), body.password, request.cookies.get(config.get("USER_COOKIE_NAME"))
    )
    set_session_cookie(response, config, token)
    return user


def set_session_cookie(response, config, token):
    response.set_cookie(
        config.get("USER_COOKIE_NAME"),
        token,
        httponly=True,
        secure=config.get_bool("COOKIE_SECURE"),
        samesite="lax",
        max_age=config.get_int("SESSION_HOURS") * 3600,
        path="/api",
    )


@router.post("/auth/signup", response_model=UserResponse, status_code=201, tags=["auth"])
def signup(body: SignupRequest, request: Request, response: Response):
    config = request.app.state.config
    user, token = get_auth_service(request).register(
        body, request.cookies.get(config.get("USER_COOKIE_NAME"))
    )
    set_session_cookie(response, config, token)
    return user


@router.get("/auth/me", response_model=UserResponse, tags=["auth"])
def me(user=Depends(get_current_user)):
    return user


@router.post("/auth/logout", status_code=204, tags=["auth"])
def logout(request: Request):
    config = request.app.state.config
    get_auth_service(request).logout(request.cookies.get(config.get("USER_COOKIE_NAME")))
    response = Response(status_code=204)
    response.delete_cookie(
        config.get("USER_COOKIE_NAME"),
        path="/api",
        secure=config.get_bool("COOKIE_SECURE"),
        httponly=True,
        samesite="lax",
    )
    return response


@router.get("/content", tags=["content"])
def content(request: Request, user=Depends(get_current_user)):
    return {
        "project_name": request.app.state.config.get("APP_NAME"),
        "message": "Your workspace is ready. Make it your own.",
        "user": UserResponse.model_validate(user).model_dump(),
    }
