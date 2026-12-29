from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.auth import UserInfo, validate_user_code_for_role, validate_username_value


class UserCreate(BaseModel):
    user_code: str = Field(..., min_length=1, max_length=16)
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    real_name: str = Field(..., min_length=1, max_length=50)
    role: Literal["admin", "teacher", "student"] = "student"
    major_id: int | None = None
    class_id: int | None = None
    title: str | None = Field(default=None, max_length=50)
    department: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool = True

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        return validate_username_value(v)

    @model_validator(mode="after")
    def check_role_constraints(self) -> "UserCreate":
        self.user_code = validate_user_code_for_role(self.user_code, self.role)
        if self.role == "student" and not self.class_id:
            raise ValueError("学生账号必须选择所属专业和班级")
        return self


class UserUpdate(BaseModel):
    username: str | None = Field(default=None, min_length=1, max_length=50)
    real_name: str | None = Field(default=None, min_length=1, max_length=50)
    role: Literal["admin", "teacher", "student"] | None = None
    user_code: str | None = Field(default=None, min_length=1, max_length=16)
    major_id: int | None = None
    class_id: int | None = None
    title: str | None = Field(default=None, max_length=50)
    department: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return validate_username_value(v)


UserResponse = UserInfo
