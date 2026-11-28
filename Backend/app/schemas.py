from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: int
    email: str
    display_name: str


class SignupRequest(LoginRequest):
    display_name: str = Field(min_length=1, max_length=100, pattern=r"\S")
