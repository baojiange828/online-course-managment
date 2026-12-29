from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import AppException, ErrorCode
from app.core.security import hash_password
from app.models.user import Classroom, Major, Student, Teacher, User
from app.schemas.auth import UserInfo, validate_user_code_for_role
from app.schemas.user import UserCreate, UserUpdate


def build_user_info_map(db: Session, users: list[User]) -> dict[int, UserInfo]:
    if not users:
        return {}
    user_ids = [u.id for u in users]

    student_rows = db.execute(
        select(Student, Classroom, Major)
        .join(Classroom, Classroom.id == Student.class_id)
        .join(Major, Major.id == Classroom.major_id)
        .where(Student.user_id.in_(user_ids))
    ).all()
    student_map = {stu.user_id: (stu, cls, maj) for stu, cls, maj in student_rows}

    teacher_rows = db.execute(
        select(Teacher, Major)
        .outerjoin(Major, Major.id == Teacher.major_id)
        .where(Teacher.user_id.in_(user_ids))
    ).all()
    teacher_map = {t.user_id: (t, maj) for t, maj in teacher_rows}

    result: dict[int, UserInfo] = {}
    for u in users:
        major_id = None
        major_name = None
        discipline = None
        major_category = None
        class_id = None
        class_name = None
        enrollment_year = None
        title = None
        department = None

        if u.id in student_map:
            stu, cls, maj = student_map[u.id]
            major_id = maj.id
            major_name = maj.name
            discipline = maj.discipline
            major_category = maj.major_category
            class_id = cls.id
            class_name = cls.name
            enrollment_year = stu.enrollment_year
        elif u.id in teacher_map:
            t, maj = teacher_map[u.id]
            if maj is not None:
                major_id = maj.id
                major_name = maj.name
                discipline = maj.discipline
                major_category = maj.major_category
            title = t.title
            department = t.department

        result[u.id] = UserInfo(
            id=u.id,
            user_code=u.user_code,
            username=u.username,
            real_name=u.real_name,
            role=u.role,
            major_id=major_id,
            major=major_name,
            discipline=discipline,
            major_category=major_category,
            class_id=class_id,
            class_name=class_name,
            enrollment_year=enrollment_year,
            title=title,
            department=department,
            email=u.email,
            phone=u.phone,
            is_active=u.is_active,
            created_at=u.created_at,
            updated_at=u.updated_at,
        )
    return result


def build_user_info(db: Session, user: User) -> UserInfo:
    return build_user_info_map(db, [user])[user.id]


def validate_class_and_major(
    db: Session,
    *,
    class_id: int | None,
    major_id: int | None = None,
) -> tuple[Classroom, Major]:
    if not class_id:
        raise AppException(ErrorCode.PARAM_INVALID, "学生必须选择所属专业和班级")
    row = db.execute(
        select(Classroom, Major)
        .join(Major, Major.id == Classroom.major_id)
        .where(
            Classroom.id == class_id,
            Classroom.is_active == True,  # noqa: E712
            Major.is_active == True,  # noqa: E712
        )
    ).first()
    if row is None:
        raise AppException(ErrorCode.PARAM_INVALID, "所选班级不存在或已停用，请重新选择")
    cls, maj = row
    if major_id is not None and cls.major_id != major_id:
        raise AppException(ErrorCode.PARAM_INVALID, "所选班级不属于当前选定的专业，请重新选择")
    return cls, maj


def validate_optional_major(db: Session, major_id: int | None) -> Major | None:
    if major_id is None:
        return None
    maj = db.scalar(
        select(Major).where(Major.id == major_id, Major.is_active == True)  # noqa: E712
    )
    if maj is None:
        raise AppException(ErrorCode.PARAM_INVALID, "所选专业不存在或已停用，请重新选择")
    return maj


class UserService:
    @staticmethod
    def list_users(
        db: Session,
        *,
        role: str | None = None,
        major_id: int | None = None,
        major: str | None = None,
        class_id: int | None = None,
        class_name: str | None = None,
        keyword: str | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        stu_major = Major.__table__.alias("stu_major")
        tea_major = Major.__table__.alias("tea_major")

        base_from = (
            User.__table__
            .outerjoin(Student.__table__, Student.user_id == User.id)
            .outerjoin(Classroom.__table__, Classroom.id == Student.class_id)
            .outerjoin(stu_major, stu_major.c.id == Classroom.major_id)
            .outerjoin(Teacher.__table__, Teacher.user_id == User.id)
            .outerjoin(tea_major, tea_major.c.id == Teacher.major_id)
        )

        stmt = select(User).select_from(base_from)
        count_stmt = select(func.count(User.id)).select_from(base_from)

        filters = []
        if role:
            filters.append(User.role == role)
        if major_id is not None:
            filters.append(or_(stu_major.c.id == major_id, tea_major.c.id == major_id))
        if major and major.strip():
            mkw = f"%{major.strip()}%"
            filters.append(or_(stu_major.c.name.ilike(mkw), tea_major.c.name.ilike(mkw)))
        if class_id is not None:
            filters.append(Student.class_id == class_id)
        if class_name and class_name.strip():
            filters.append(Classroom.name.ilike(f"%{class_name.strip()}%"))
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
        rows = list(
            db.scalars(
                stmt.order_by(User.id.desc()).offset((page - 1) * page_size).limit(page_size)
            ).all()
        )
        info_map = build_user_info_map(db, rows)
        items = [info_map[u.id].model_dump() for u in rows]
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    @staticmethod
    def create_user(db: Session, req: UserCreate) -> UserInfo:
        if db.scalar(select(User.id).where(User.user_code == req.user_code)):
            label = "学号" if req.role == "student" else "工号"
            raise AppException(ErrorCode.PARAM_INVALID, f"该{label}已被占用，请检查后重新输入")

        cls = None
        if req.role == "student":
            cls, _ = validate_class_and_major(db, class_id=req.class_id, major_id=req.major_id)
        elif req.role == "teacher":
            validate_optional_major(db, req.major_id)

        user = User(
            user_code=req.user_code,
            username=req.username,
            password_hash=hash_password(req.password),
            real_name=req.real_name,
            role=req.role,
            email=str(req.email) if req.email else None,
            phone=req.phone,
            is_active=req.is_active,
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
        elif req.role == "teacher":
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
    def update_user(db: Session, user_id: int, req: UserUpdate) -> UserInfo:
        user = db.get(User, user_id)
        if user is None:
            raise AppException(ErrorCode.NOT_FOUND, "用户不存在")

        data = req.model_dump(exclude_unset=True)
        target_role = data.get("role", user.role)
        target_code = data.get("user_code", user.user_code)

        # 按目标角色校验学号/工号格式
        try:
            target_code = validate_user_code_for_role(target_code, target_role)
        except ValueError as exc:
            raise AppException(ErrorCode.PARAM_INVALID, str(exc)) from exc

        if target_code != user.user_code:
            exists = db.scalar(
                select(User.id).where(User.user_code == target_code, User.id != user_id)
            )
            if exists:
                label = "学号" if target_role == "student" else "工号"
                raise AppException(ErrorCode.PARAM_INVALID, f"该{label}已被其他用户使用")

        if target_role != user.role:
            raise AppException(
                ErrorCode.PARAM_INVALID,
                "已创建账号不支持直接变更角色类型，如需变更请新建对应角色账号",
            )

        password = data.pop("password", None)
        if password:
            user.password_hash = hash_password(password)

        if "email" in data and data["email"] is not None:
            data["email"] = str(data["email"])

        for key in ("username", "real_name", "email", "phone", "is_active"):
            if key in data:
                setattr(user, key, data[key])
        user.user_code = target_code

        if user.role == "student":
            stu = db.get(Student, user.id)
            new_class_id = data.get("class_id", stu.class_id if stu else None)
            new_major_id = data.get("major_id")
            cls, _ = validate_class_and_major(db, class_id=new_class_id, major_id=new_major_id)
            if stu is None:
                stu = Student(
                    user_id=user.id,
                    student_no=target_code,
                    class_id=cls.id,
                    enrollment_year=cls.grade_year,
                )
            else:
                stu.student_no = target_code
                stu.class_id = cls.id
                stu.enrollment_year = cls.grade_year
            db.add(stu)
        elif user.role == "teacher":
            tea = db.get(Teacher, user.id)
            if "major_id" in data:
                validate_optional_major(db, data["major_id"])
            if tea is None:
                tea = Teacher(
                    user_id=user.id,
                    teacher_no=target_code,
                    major_id=data.get("major_id"),
                    title=data.get("title"),
                    department=data.get("department"),
                )
            else:
                tea.teacher_no = target_code
                if "major_id" in data:
                    tea.major_id = data["major_id"]
                if "title" in data:
                    tea.title = data["title"]
                if "department" in data:
                    tea.department = data["department"]
            db.add(tea)

        db.add(user)
        db.commit()
        db.refresh(user)
        return build_user_info(db, user)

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
