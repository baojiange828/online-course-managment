import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

USERNAME_PATTERN = re.compile(r"^[\u4e00-\u9fa5A-Za-z0-9_]{2,20}$")
STUDENT_NO_PATTERN = re.compile(r"^\d{6}$")
STAFF_NO_PATTERN = re.compile(r"^\d{8}$")
LOGIN_CODE_PATTERN = re.compile(r"^\d{6}$|^\d{8}$")


def validate_username_value(value: str) -> str:
    cleaned = value.strip()
    if not USERNAME_PATTERN.fullmatch(cleaned):
        raise ValueError("用户名仅支持中英文、数字和下划线，长度需为 2 至 20 个字符")
    return cleaned


def validate_user_code_for_role(user_code: str, role: str) -> str:
    cleaned = user_code.strip()
    if role == "student":
        if not STUDENT_NO_PATTERN.fullmatch(cleaned):
            raise ValueError("学生学号必须为 6 位纯数字（例如 220101）")
    else:
        if not STAFF_NO_PATTERN.fullmatch(cleaned):
            raise ValueError("教师/管理员工号必须为 8 位纯数字（例如 20260001）")
    return cleaned


class UserInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_code: str
    username: str
    real_name: str
    role: Literal["admin", "teacher", "student"]
    major_id: int | None = None
    major: str | None = None
    discipline: str | None = None
    major_category: str | None = None
    class_id: int | None = None
    class_name: str | None = None
    enrollment_year: int | None = None
    title: str | None = None
    department: str | None = None
    email: str | None = None
    phone: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime | None = None


class LoginRequest(BaseModel):
    user_code: str = Field(..., min_length=1, max_length=16)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("user_code")
    @classmethod
    def check_login_code(cls, v: str) -> str:
        cleaned = v.strip()
        if not LOGIN_CODE_PATTERN.fullmatch(cleaned):
            raise ValueError("请输入 6 位纯数字学号或 8 位纯数字工号")
        return cleaned


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo


class RegisterRequest(BaseModel):
    role: Literal["student", "teacher"] = "student"
    user_code: str = Field(..., min_length=1, max_length=16)
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=6, max_length=128)
    real_name: str = Field(..., min_length=1, max_length=50)
    major_id: int | None = None
    class_id: int | None = None
    title: str | None = Field(default=None, max_length=50)
    department: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        return validate_username_value(v)

    @field_validator("real_name")
    @classmethod
    def check_real_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("请输入真实姓名")
        return cleaned

    @model_validator(mode="after")
    def check_role_fields(self) -> "RegisterRequest":
        self.user_code = validate_user_code_for_role(self.user_code, self.role)
        if self.role == "student" and not self.class_id:
            raise ValueError("学生注册必须选择所属专业和班级")
        return self


class PasswordChangeRequest(BaseModel):
    old_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=6, max_length=128)
