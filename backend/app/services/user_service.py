from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ErrorCode
from app.core.security import hash_password
from app.models.user import User
from app.schemas.auth import UserInfo
from app.schemas.user import UserCreate, UserUpdate


class UserService:
    @staticmethod
    def list_users(
        db: Session,
        *,
        role: str | None = None,
        major: str | None = None,
        class_name: str | None = None,
        keyword: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        stmt = select(User)
        count_stmt = select(func.count(User.id))

        filters = []
        if role:
            filters.append(User.role == role)
        if major:
            filters.append(User.major.ilike(f"%{major.strip()}%"))
        if class_name:
            filters.append(User.class_name.ilike(f"%{class_name.strip()}%"))
        if is_active is not None:
            filters.append(User.is_active == is_active)
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            filters.append(
                or_(
                    User.username.ilike(kw),
                    User.real_name.ilike(kw),
                    User.user_code.ilike(kw),
                )
            )

        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = db.scalar(count_stmt) or 0
        rows = db.scalars(
            stmt.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size)
        ).all()
        items = [UserInfo.model_validate(u).model_dump() for u in rows]
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    @staticmethod
    def create_user(db: Session, req: UserCreate) -> UserInfo:
        if db.scalar(select(User.id).where(User.username == req.username)):
            raise AppException(ErrorCode.PARAM_INVALID, "登录账号已存在")
        if db.scalar(select(User.id).where(User.user_code == req.user_code)):
            raise AppException(ErrorCode.PARAM_INVALID, "学号/工号已存在")

        user = User(
            username=req.username,
            password_hash=hash_password(req.password),
            real_name=req.real_name,
            role=req.role,
            user_code=req.user_code,
            major=req.major,
            class_name=req.class_name,
            email=str(req.email) if req.email else None,
            phone=req.phone,
            is_active=req.is_active,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return UserInfo.model_validate(user)

    @staticmethod
    def update_user(db: Session, user_id: int, req: UserUpdate) -> UserInfo:
        user = db.get(User, user_id)
        if user is None:
            raise AppException(ErrorCode.NOT_FOUND, "用户不存在")

        data = req.model_dump(exclude_unset=True)
        if "user_code" in data and data["user_code"] != user.user_code:
            exists = db.scalar(
                select(User.id).where(User.user_code == data["user_code"], User.id != user_id)
            )
            if exists:
                raise AppException(ErrorCode.PARAM_INVALID, "学号/工号已被其他用户使用")

        password = data.pop("password", None)
        if password:
            user.password_hash = hash_password(password)

        if "email" in data and data["email"] is not None:
            data["email"] = str(data["email"])

        for key, value in data.items():
            setattr(user, key, value)

        db.add(user)
        db.commit()
        db.refresh(user)
        return UserInfo.model_validate(user)

    @staticmethod
    def delete_user(db: Session, operator: User, user_id: int) -> dict[str, Any]:
        if operator.id == user_id:
            raise AppException(ErrorCode.PARAM_INVALID, "不能删除当前登录账号")
        user = db.get(User, user_id)
        if user is None:
            raise AppException(ErrorCode.NOT_FOUND, "用户不存在")

        try:
            db.delete(user)
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(
                ErrorCode.PARAM_INVALID,
                "该用户存在关联业务数据，无法直接删除，请改为禁用账号",
            ) from exc
        return {"deleted_id": user_id}
