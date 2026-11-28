from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas import SignupRequest, UserResponse


class CreateUserRequest(SignupRequest):
    pass


class AdminLoginRequest(BaseModel):
    email: EmailStr | Literal["admin"]
    password: str = Field(min_length=1, max_length=128)


class UserStatusRequest(BaseModel):
    is_active: bool


class ManagedUserResponse(UserResponse):
    is_active: bool


class UserListResponse(BaseModel):
    users: list[ManagedUserResponse]
    total: int
