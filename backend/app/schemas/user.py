from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.auth import UserInfo


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=128)
    real_name: str = Field(..., min_length=1, max_length=50)
    role: Literal["admin", "teacher", "student"] = "student"
    user_code: str = Field(..., min_length=1, max_length=32)
    major: str | None = Field(default=None, max_length=100)
    class_name: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool = True


class UserUpdate(BaseModel):
    real_name: str | None = Field(default=None, min_length=1, max_length=50)
    role: Literal["admin", "teacher", "student"] | None = None
    user_code: str | None = Field(default=None, min_length=1, max_length=32)
    major: str | None = Field(default=None, max_length=100)
    class_name: str | None = Field(default=None, max_length=50)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)


UserResponse = UserInfo
