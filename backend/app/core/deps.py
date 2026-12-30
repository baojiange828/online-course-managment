from typing import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ErrorCode
from app.core.security import decode_token
from app.core.session_manager import session_manager
from app.models.user import Course, CourseEnrollment, CourseTeacher, User
from app.storage.database import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AppException(ErrorCode.UNAUTHORIZED, "请先登录后再访问")

    payload = decode_token(credentials.credentials, expected_scope="access")
    sub = payload.get("sub")
    if not sub:
        raise AppException(ErrorCode.UNAUTHORIZED, "无效的用户身份凭证")

    try:
        user_id = int(sub)
    except ValueError as exc:
        raise AppException(ErrorCode.UNAUTHORIZED, "无效的用户身份凭证") from exc

    jti = payload.get("jti")
    if not session_manager.validate_and_touch(user_id, jti):
        raise AppException(ErrorCode.UNAUTHORIZED, "当前登录会话已退出或失效，请重新登录")

    user = db.get(User, user_id)
    if user is None:
        raise AppException(ErrorCode.UNAUTHORIZED, "用户不存在或已被移除")
    if not user.is_active:
        raise AppException(ErrorCode.FORBIDDEN, "当前账号已被停用，请联系管理员")
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise AppException(ErrorCode.FORBIDDEN, "当前角色无权执行此操作")
        return current_user

    return _dependency


def verify_course_access(
    db: Session,
    user: User,
    course_id: int,
    *,
    require_manage: bool = False,
) -> Course:
    course = db.get(Course, course_id)
    if course is None:
        raise AppException(ErrorCode.NOT_FOUND, "目标课程不存在")

    if user.role == "admin":
        return course

    if user.role == "teacher":
        assigned = db.scalar(
            select(CourseTeacher.id).where(
                CourseTeacher.course_id == course_id,
                CourseTeacher.teacher_id == user.id,
            )
        )
        if not assigned:
            raise AppException(ErrorCode.FORBIDDEN, "您未被授权管理该课程")
        return course

    if user.role == "student":
        if require_manage:
            raise AppException(ErrorCode.FORBIDDEN, "学生无权执行课程管理操作")
        enrolled = db.scalar(
            select(CourseEnrollment.id).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == user.id,
                CourseEnrollment.status == "enrolled",
            )
        )
        if not enrolled:
            raise AppException(ErrorCode.FORBIDDEN, "您尚未获得该课程的注册学习权限")
        return course

    raise AppException(ErrorCode.FORBIDDEN, "无权访问该课程")
