import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode
from app.core.security import create_access_token, hash_password, verify_password
from app.core.session_manager import session_manager
from app.models.user import Student, Teacher, User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    PasswordChangeRequest,
    RegisterRequest,
    UserInfo,
)
from app.services.user_service import (
    build_user_info,
    validate_class_and_major,
    validate_optional_major,
)


class AuthService:
    @staticmethod
    def login(db: Session, req: LoginRequest) -> LoginResponse:
        user = db.scalar(select(User).where(User.user_code == req.user_code))
        if user is None or not verify_password(req.password, user.password_hash):
            raise AppException(ErrorCode.UNAUTHORIZED, "学号/工号或密码错误")
        if not user.is_active:
            raise AppException(ErrorCode.FORBIDDEN, "当前账号已被停用，请联系管理员")

        if session_manager.has_active_session(user.id):
            raise AppException(
                ErrorCode.ACCOUNT_ALREADY_LOGGED_IN,
                "该账号当前已处于登录状态，同一账号同时仅允许一处登录，请先退出后再试",
            )

        jti = uuid.uuid4().hex
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
        token = create_access_token(
            user_id=user.id,
            username=user.username,
            role=user.role,
            jti=jti,
        )
        session_manager.register_session(user.id, jti, expires_at)
        return LoginResponse(
            access_token=token,
            token_type="bearer",
            user=build_user_info(db, user),
        )

    @staticmethod
    def logout(user_id: int, jti: str | None = None) -> dict[str, bool]:
        session_manager.release_session(user_id, jti)
        return {"logged_out": True}

    @staticmethod
    def register_user(db: Session, req: RegisterRequest) -> UserInfo:
        # 用户名允许重复，仅学号/工号必须全局唯一
        existing_code = db.scalar(select(User.id).where(User.user_code == req.user_code))
        if existing_code:
            label = "学号" if req.role == "student" else "工号"
            raise AppException(ErrorCode.PARAM_INVALID, f"该{label}已被注册，请直接登录或检查输入")

        cls = None
        if req.role == "student":
            cls, _ = validate_class_and_major(db, class_id=req.class_id, major_id=req.major_id)
        else:
            validate_optional_major(db, req.major_id)

        user = User(
            user_code=req.user_code,
            username=req.username,
            password_hash=hash_password(req.password),
            real_name=req.real_name,
            role=req.role,
            email=str(req.email) if req.email else None,
            phone=req.phone,
            is_active=True,
        )
        db.add(user)
        db.flush()

        if req.role == "student" and cls is not None:
            db.add(
                Student(
                    user_id=user.id,
                    student_no=req.user_code,
                    class_id=cls.id,
                    enrollment_year=cls.grade_year,
                )
            )
        else:
            db.add(
                Teacher(
                    user_id=user.id,
                    teacher_no=req.user_code,
                    major_id=req.major_id,
                    title=req.title,
                    department=req.department,
                )
            )

        db.commit()
        db.refresh(user)
        return build_user_info(db, user)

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
