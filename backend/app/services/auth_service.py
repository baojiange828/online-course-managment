from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ErrorCode
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    RegisterRequest,
    UserInfo,
)


class AuthService:
    @staticmethod
    def login(db: Session, req: LoginRequest) -> LoginResponse:
        user = db.scalar(select(User).where(User.username == req.username))
        if user is None or not verify_password(req.password, user.password_hash):
            raise AppException(ErrorCode.UNAUTHORIZED, "用户名或密码错误")
        if not user.is_active:
            raise AppException(ErrorCode.FORBIDDEN, "当前账号已被停用，请联系管理员")

        token = create_access_token(user_id=user.id, username=user.username, role=user.role)
        return LoginResponse(
            access_token=token,
            token_type="bearer",
            user=UserInfo.model_validate(user),
        )

    @staticmethod
    def register_student(db: Session, req: RegisterRequest) -> UserInfo:
        existing_username = db.scalar(select(User.id).where(User.username == req.username))
        if existing_username:
            raise AppException(ErrorCode.PARAM_INVALID, "登录账号已被占用")

        existing_code = db.scalar(select(User.id).where(User.user_code == req.user_code))
        if existing_code:
            raise AppException(ErrorCode.PARAM_INVALID, "学号已被注册")

        user = User(
            username=req.username,
            password_hash=hash_password(req.password),
            real_name=req.real_name,
            role="student",
            user_code=req.user_code,
            major=req.major,
            class_name=req.class_name,
            email=str(req.email) if req.email else None,
            phone=req.phone,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return UserInfo.model_validate(user)

    @staticmethod
    def change_password(db: Session, user: User, req: PasswordChangeRequest) -> dict[str, bool]:
        if not verify_password(req.old_password, user.password_hash):
            raise AppException(ErrorCode.PARAM_INVALID, "原密码不正确")
        if req.old_password == req.new_password:
            raise AppException(ErrorCode.PARAM_INVALID, "新密码不能与原密码相同")

        user.password_hash = hash_password(req.new_password)
        db.add(user)
        db.commit()
        return {"updated": True}
