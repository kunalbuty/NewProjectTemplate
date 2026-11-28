from pydantic import BaseModel, EmailStr, Field

from app.schemas import UserResponse


class CreateUserRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    password: str = Field(min_length=12, max_length=128)


class UserStatusRequest(BaseModel):
    is_active: bool


class ManagedUserResponse(UserResponse):
    is_active: bool


class UserListResponse(BaseModel):
    users: list[ManagedUserResponse]
    total: int
