from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.models.course import Chapter, CourseResource, KnowledgePoint, StudentResourceProgress
from app.models.homework import Homework, HomeworkSubmission
from app.models.user import (
    Classroom,
    Course,
    CourseEnrollment,
    CourseTeacher,
    Major,
    Student,
    Teacher,
    User,
)
from app.schemas.course import (
    BatchEnrollRequest,
    ChapterCreate,
    ChapterUpdate,
    CourseCreate,
    CourseResponse,
    CourseTeachersUpdateRequest,
    CourseUpdate,
    EnrollmentResponse,
    EnrollmentReviewRequest,
    KnowledgePointCreate,
    KnowledgePointResponse,
    KnowledgePointUpdate,
    TeacherBrief,
)
from app.storage.file_storage import delete_stored_file


def _get_course_teachers_map(db: Session, course_ids: list[int]) -> dict[int, list[TeacherBrief]]:
    result: dict[int, list[TeacherBrief]] = {cid: [] for cid in course_ids}
    if not course_ids:
        return result
    rows = db.execute(
        select(
            CourseTeacher.course_id,
            CourseTeacher.is_lead,
            User.id,
            User.username,
            User.real_name,
            User.user_code,
        )
        .join(User, User.id == CourseTeacher.teacher_id)
        .where(CourseTeacher.course_id.in_(course_ids))
        .order_by(CourseTeacher.is_lead.desc(), CourseTeacher.id.asc())
    ).all()
    for cid, is_lead, tid, username, real_name, user_code in rows:
        result[cid].append(
            TeacherBrief(
                teacher_id=tid,
                username=username,
                real_name=real_name,
                user_code=user_code,
                is_lead=bool(is_lead),
            )
        )
    return result


def _serialize_courses(
    db: Session,
    courses: list[Course],
    *,
    student_id: int | None = None,
    teacher_lead_map: dict[int, bool] | None = None,
) -> list[dict[str, Any]]:
    if not courses:
        return []
    course_ids = [c.id for c in courses]
    teachers_map = _get_course_teachers_map(db, course_ids)

    enrolled_counts = dict(
        db.execute(
            select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
            .where(
                CourseEnrollment.course_id.in_(course_ids),
                CourseEnrollment.status == "enrolled",
            )
            .group_by(CourseEnrollment.course_id)
        ).all()
    )
    pending_counts = dict(
        db.execute(
            select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
            .where(
                CourseEnrollment.course_id.in_(course_ids),
                CourseEnrollment.status == "pending",
            )
            .group_by(CourseEnrollment.course_id)
        ).all()
    )
    resource_counts = dict(
        db.execute(
            select(CourseResource.course_id, func.count(CourseResource.id))
            .where(CourseResource.course_id.in_(course_ids))
            .group_by(CourseResource.course_id)
        ).all()
    )
    chapter_counts = dict(
        db.execute(
            select(Chapter.course_id, func.count(Chapter.id))
            .where(Chapter.course_id.in_(course_ids))
            .group_by(Chapter.course_id)
        ).all()
    )
    pending_grading_counts = dict(
        db.execute(
            select(Homework.course_id, func.count(HomeworkSubmission.id))
            .join(HomeworkSubmission, HomeworkSubmission.homework_id == Homework.id)
            .where(
                Homework.course_id.in_(course_ids),
                HomeworkSubmission.status.in_(["submitted", "ai_grading", "ai_draft"]),
            )
            .group_by(Homework.course_id)
        ).all()
    )

    completed_counts: dict[int, int] = {}
    pending_hw_counts: dict[int, int] = {}
    if student_id is not None:
        completed_counts = dict(
            db.execute(
                select(StudentResourceProgress.course_id, func.count(StudentResourceProgress.id))
                .join(CourseResource, CourseResource.id == StudentResourceProgress.resource_id)
                .where(
                    StudentResourceProgress.student_id == student_id,
                    StudentResourceProgress.course_id.in_(course_ids),
                    StudentResourceProgress.is_completed == True,  # noqa: E712
                )
                .group_by(StudentResourceProgress.course_id)
            ).all()
        )
        total_hw_counts = dict(
            db.execute(
                select(Homework.course_id, func.count(Homework.id))
                .where(Homework.course_id.in_(course_ids))
                .group_by(Homework.course_id)
            ).all()
        )
        submitted_hw_counts = dict(
            db.execute(
                select(Homework.course_id, func.count(HomeworkSubmission.id))
                .join(HomeworkSubmission, HomeworkSubmission.homework_id == Homework.id)
                .where(
                    Homework.course_id.in_(course_ids),
                    HomeworkSubmission.student_id == student_id,
                )
                .group_by(Homework.course_id)
            ).all()
        )
        for cid in course_ids:
            pending_hw_counts[cid] = max(
                0, int(total_hw_counts.get(cid, 0)) - int(submitted_hw_counts.get(cid, 0))
            )

    items: list[dict[str, Any]] = []
    for c in courses:
        res_cnt = int(resource_counts.get(c.id, 0))
        comp_cnt = int(completed_counts.get(c.id, 0)) if student_id is not None else None
        pct = (
            round(comp_cnt * 100.0 / res_cnt, 1)
            if (student_id is not None and res_cnt > 0 and comp_cnt is not None)
            else (0.0 if student_id is not None else None)
        )
        dto = CourseResponse(
            id=c.id,
            course_code=c.course_code,
            title=c.title,
            description=c.description,
            syllabus_content=c.syllabus_content,
            target_majors=c.target_majors or [],
            tags=c.tags or [],
            prerequisite_ids=c.prerequisite_ids or [],
            credit=float(c.credit),
            total_hours=c.total_hours,
            status=c.status,
            created_by=c.created_by,
            created_at=c.created_at,
            updated_at=c.updated_at,
            teachers=teachers_map.get(c.id, []),
            student_count=int(enrolled_counts.get(c.id, 0)),
            pending_enrollment_count=int(pending_counts.get(c.id, 0)),
            resource_count=res_cnt,
            chapter_count=int(chapter_counts.get(c.id, 0)),
            pending_grading_count=int(pending_grading_counts.get(c.id, 0)),
            pending_homework_count=pending_hw_counts.get(c.id) if student_id is not None else None,
            is_lead=teacher_lead_map.get(c.id) if teacher_lead_map is not None else None,
            completed_resources=comp_cnt,
            total_resources=res_cnt if student_id is not None else None,
            progress_percent=pct,
        )
        items.append(dto.model_dump())
    return items


class CourseService:
    @staticmethod
    def list_admin_courses(
        db: Session,
        *,
        status: str | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        stmt = select(Course)
        count_stmt = select(func.count(Course.id))
        filters = []
        if status:
            filters.append(Course.status == status)
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            filters.append(or_(Course.course_code.ilike(kw), Course.title.ilike(kw)))
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = db.scalar(count_stmt) or 0
        courses = list(
            db.scalars(
                stmt.order_by(Course.id.desc()).offset((page - 1) * page_size).limit(page_size)
            ).all()
        )
        return {
            "items": _serialize_courses(db, courses),
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def create_course(db: Session, operator: User, req: CourseCreate) -> dict[str, Any]:
        if db.scalar(select(Course.id).where(Course.course_code == req.course_code)):
            raise AppException(ErrorCode.PARAM_INVALID, "课程代码已存在")
        course = Course(
            course_code=req.course_code,
            title=req.title,
            description=req.description,
            syllabus_content=req.syllabus_content,
            target_majors=req.target_majors,
            tags=req.tags,
            prerequisite_ids=req.prerequisite_ids,
            credit=Decimal(str(req.credit)),
            total_hours=req.total_hours,
            status=req.status,
            created_by=operator.id,
        )
        db.add(course)
        db.commit()
        db.refresh(course)
        return _serialize_courses(db, [course])[0]

    @staticmethod
    def update_course(db: Session, course_id: int, req: CourseUpdate) -> dict[str, Any]:
        course = db.get(Course, course_id)
        if course is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")

        data = req.model_dump(exclude_unset=True)
        if "course_code" in data and data["course_code"] != course.course_code:
            exists = db.scalar(
                select(Course.id).where(
                    Course.course_code == data["course_code"], Course.id != course_id
                )
            )
            if exists:
                raise AppException(ErrorCode.PARAM_INVALID, "课程代码已被其他课程使用")
        if "credit" in data and data["credit"] is not None:
            data["credit"] = Decimal(str(data["credit"]))

        for key, value in data.items():
            setattr(course, key, value)
        db.add(course)
        db.commit()
        db.refresh(course)
        return _serialize_courses(db, [course])[0]

    @staticmethod
    def delete_course(db: Session, course_id: int) -> dict[str, Any]:
        course = db.get(Course, course_id)
        if course is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")

        file_paths = list(
            db.scalars(
                select(CourseResource.file_path).where(CourseResource.course_id == course_id)
            ).all()
        )
        db.delete(course)
        db.commit()
        for fp in file_paths:
            delete_stored_file(fp)
        from app.ai_engine.vector_retriever import vector_retriever

        vector_retriever.delete_course_chunks(course_id)
        return {"deleted_id": course_id}

    @staticmethod
    def update_course_teachers(
        db: Session,
        operator: User,
        course_id: int,
        req: CourseTeachersUpdateRequest,
    ) -> list[dict[str, Any]]:
        course = db.get(Course, course_id)
        if course is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")

        dedup: dict[int, bool] = {}
        for item in req.teachers:
            dedup[item.teacher_id] = item.is_lead

        if dedup:
            teachers = list(
                db.scalars(
                    select(Teacher.user_id).where(Teacher.user_id.in_(list(dedup.keys())))
                ).all()
            )
            found_ids = set(teachers)
            missing = set(dedup.keys()) - found_ids
            if missing:
                raise AppException(
                    ErrorCode.PARAM_INVALID,
                    f"以下用户不存在或非教师角色: {sorted(missing)}",
                )

        db.execute(delete(CourseTeacher).where(CourseTeacher.course_id == course_id))
        for tid, is_lead in dedup.items():
            db.add(
                CourseTeacher(
                    course_id=course_id,
                    teacher_id=tid,
                    is_lead=is_lead,
                    assigned_by=operator.id,
                )
            )
        db.commit()
        return [t.model_dump() for t in _get_course_teachers_map(db, [course_id])[course_id]]

    @staticmethod
    def list_course_enrollments(
        db: Session,
        course_id: int,
        *,
        status: str | None = None,
        class_id: int | None = None,
        class_name: str | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        if db.get(Course, course_id) is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")

        stmt = (
            select(CourseEnrollment, User, Classroom, Major)
            .join(Student, Student.user_id == CourseEnrollment.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .join(Major, Major.id == Classroom.major_id)
            .where(CourseEnrollment.course_id == course_id)
        )
        count_stmt = (
            select(func.count(CourseEnrollment.id))
            .join(Student, Student.user_id == CourseEnrollment.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .where(CourseEnrollment.course_id == course_id)
        )
        filters = []
        if status:
            filters.append(CourseEnrollment.status == status)
        if class_id is not None:
            filters.append(Classroom.id == class_id)
        if class_name and class_name.strip():
            filters.append(Classroom.name.ilike(f"%{class_name.strip()}%"))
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
        rows = db.execute(
            stmt.order_by(CourseEnrollment.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        items = [
            EnrollmentResponse(
                id=enr.id,
                course_id=enr.course_id,
                student_id=enr.student_id,
                username=stu_user.username,
                real_name=stu_user.real_name,
                user_code=stu_user.user_code,
                major_id=maj.id,
                major=maj.name,
                class_id=cls.id,
                class_name=cls.name,
                status=enr.status,
                final_score=float(enr.final_score) if enr.final_score is not None else None,
                enrolled_at=enr.enrolled_at,
                approved_by=enr.approved_by,
                approved_at=enr.approved_at,
            ).model_dump()
            for enr, stu_user, cls, maj in rows
        ]
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    @staticmethod
    def batch_enroll_students(
        db: Session,
        operator: User,
        course_id: int,
        req: BatchEnrollRequest,
    ) -> dict[str, Any]:
        if db.get(Course, course_id) is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")

        now = datetime.now()
        if req.mode == "by_class":
            target_cls: Classroom | None = None
            if req.class_id is not None:
                target_cls = db.get(Classroom, req.class_id)
            elif req.class_name and req.class_name.strip():
                target_cls = db.scalar(
                    select(Classroom).where(Classroom.name == req.class_name.strip())
                )
            else:
                raise AppException(ErrorCode.PARAM_INVALID, "按班级批量授权时必须选择目标班级")

            if target_cls is None:
                raise AppException(ErrorCode.NOT_FOUND, "所选班级不存在")

            dialect_name = db.bind.dialect.name if db.bind is not None else ""
            if dialect_name == "mysql":
                try:
                    db.execute(
                        text("CALL sp_batch_enroll_students(:cid, :cls_id, :op_id, @out_cnt)"),
                        {"cid": course_id, "cls_id": target_cls.id, "op_id": operator.id},
                    )
                    out_cnt = db.scalar(text("SELECT @out_cnt"))
                    db.commit()
                    return {
                        "mode": "by_class",
                        "class_id": target_cls.id,
                        "class_name": target_cls.name,
                        "enrolled_count": int(out_cnt or 0),
                    }
                except OperationalError:
                    db.rollback()

            student_ids_in_class = list(
                db.scalars(
                    select(Student.user_id)
                    .join(User, User.id == Student.user_id)
                    .where(
                        User.is_active == True,  # noqa: E712
                        Student.class_id == target_cls.id,
                    )
                ).all()
            )
            existing_map = {
                enr.student_id: enr
                for enr in db.scalars(
                    select(CourseEnrollment).where(
                        CourseEnrollment.course_id == course_id,
                        CourseEnrollment.student_id.in_(student_ids_in_class)
                        if student_ids_in_class
                        else False,
                    )
                ).all()
            }
            for sid in student_ids_in_class:
                if sid in existing_map:
                    enr = existing_map[sid]
                    enr.status = "enrolled"
                    enr.approved_by = operator.id
                    enr.approved_at = now
                    enr.updated_at = now
                else:
                    db.add(
                        CourseEnrollment(
                            course_id=course_id,
                            student_id=sid,
                            status="enrolled",
                            enrolled_at=now,
                            approved_by=operator.id,
                            approved_at=now,
                        )
                    )
            db.commit()
            return {
                "mode": "by_class",
                "class_id": target_cls.id,
                "class_name": target_cls.name,
                "enrolled_count": len(student_ids_in_class),
            }

        # mode == "by_students"
        student_ids = list(dict.fromkeys(req.student_ids or []))
        if not student_ids:
            raise AppException(ErrorCode.PARAM_INVALID, "按学生批量授权时必须选择学生")

        found_ids = set(
            db.scalars(select(Student.user_id).where(Student.user_id.in_(student_ids))).all()
        )
        missing = set(student_ids) - found_ids
        if missing:
            raise AppException(
                ErrorCode.PARAM_INVALID, f"以下用户不存在或非学生角色: {sorted(missing)}"
            )

        existing_map = {
            enr.student_id: enr
            for enr in db.scalars(
                select(CourseEnrollment).where(
                    CourseEnrollment.course_id == course_id,
                    CourseEnrollment.student_id.in_(student_ids),
                )
            ).all()
        }
        for sid in student_ids:
            if sid in existing_map:
                enr = existing_map[sid]
                enr.status = "enrolled"
                enr.approved_by = operator.id
                enr.approved_at = now
                enr.updated_at = now
            else:
                db.add(
                    CourseEnrollment(
                        course_id=course_id,
                        student_id=sid,
                        status="enrolled",
                        enrolled_at=now,
                        approved_by=operator.id,
                        approved_at=now,
                    )
                )
        db.commit()
        return {"mode": "by_students", "enrolled_count": len(student_ids)}

    @staticmethod
    def list_teacher_course_enrollments(
        db: Session,
        teacher: User,
        course_id: int,
        *,
        status: str | None = None,
        class_id: int | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        verify_course_access(db, teacher, course_id, require_manage=True)
        return CourseService.list_course_enrollments(
            db,
            course_id,
            status=status,
            class_id=class_id,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )

    @staticmethod
    def review_enrollment_by_teacher(
        db: Session,
        teacher: User,
        course_id: int,
        enrollment_id: int,
        req: EnrollmentReviewRequest,
    ) -> dict[str, Any]:
        verify_course_access(db, teacher, course_id, require_manage=True)
        enr = db.get(CourseEnrollment, enrollment_id)
        if enr is None or enr.course_id != course_id:
            raise AppException(ErrorCode.NOT_FOUND, "该课程下不存在对应的选课申请记录")

        now = datetime.now()
        enr.status = req.status
        enr.approved_by = teacher.id
        enr.approved_at = now
        enr.updated_at = now
        db.add(enr)
        db.commit()
        db.refresh(enr)

        stu_row = db.execute(
            select(User, Classroom, Major)
            .join(Student, Student.user_id == User.id)
            .join(Classroom, Classroom.id == Student.class_id)
            .join(Major, Major.id == Classroom.major_id)
            .where(User.id == enr.student_id)
        ).first()
        stu_user, cls, maj = stu_row if stu_row else (None, None, None)
        return EnrollmentResponse(
            id=enr.id,
            course_id=enr.course_id,
            student_id=enr.student_id,
            username=stu_user.username if stu_user else "",
            real_name=stu_user.real_name if stu_user else "",
            user_code=stu_user.user_code if stu_user else "",
            major_id=maj.id if maj else None,
            major=maj.name if maj else None,
            class_id=cls.id if cls else None,
            class_name=cls.name if cls else None,
            status=enr.status,
            final_score=float(enr.final_score) if enr.final_score is not None else None,
            enrolled_at=enr.enrolled_at,
            approved_by=enr.approved_by,
            approved_at=enr.approved_at,
        ).model_dump()

    @staticmethod
    def list_my_courses(
        db: Session,
        user: User,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        if user.role == "student":
            base_stmt = (
                select(Course)
                .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
                .where(
                    CourseEnrollment.student_id == user.id,
                    CourseEnrollment.status == "enrolled",
                )
            )
            count_stmt = (
                select(func.count(Course.id))
                .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
                .where(
                    CourseEnrollment.student_id == user.id,
                    CourseEnrollment.status == "enrolled",
                )
            )
            total = db.scalar(count_stmt) or 0
            courses = list(
                db.scalars(
                    base_stmt.order_by(Course.id.desc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                ).all()
            )
            return {
                "items": _serialize_courses(db, courses, student_id=user.id),
                "total": total,
                "page": page,
                "page_size": page_size,
            }

        if user.role == "teacher":
            base_stmt = (
                select(Course, CourseTeacher.is_lead)
                .join(CourseTeacher, CourseTeacher.course_id == Course.id)
                .where(CourseTeacher.teacher_id == user.id)
            )
            count_stmt = (
                select(func.count(Course.id))
                .join(CourseTeacher, CourseTeacher.course_id == Course.id)
                .where(CourseTeacher.teacher_id == user.id)
            )
            total = db.scalar(count_stmt) or 0
            rows = db.execute(
                base_stmt.order_by(Course.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
            courses = [r[0] for r in rows]
            lead_map = {r[0].id: bool(r[1]) for r in rows}
            return {
                "items": _serialize_courses(db, courses, teacher_lead_map=lead_map),
                "total": total,
                "page": page,
                "page_size": page_size,
            }

        return CourseService.list_admin_courses(db, page=page, page_size=page_size)

    @staticmethod
    def get_course_detail(db: Session, user: User, course_id: int) -> dict[str, Any]:
        course = verify_course_access(db, user, course_id, require_manage=False)
        lead_map = None
        if user.role == "teacher":
            is_lead = db.scalar(
                select(CourseTeacher.is_lead).where(
                    CourseTeacher.course_id == course_id,
                    CourseTeacher.teacher_id == user.id,
                )
            )
            lead_map = {course_id: bool(is_lead)}
        return _serialize_courses(
            db,
            [course],
            student_id=user.id if user.role == "student" else None,
            teacher_lead_map=lead_map,
        )[0]

    @staticmethod
    def request_enrollment(db: Session, student: User, course_id: int) -> dict[str, Any]:
        course = db.get(Course, course_id)
        if course is None:
            raise AppException(ErrorCode.NOT_FOUND, "课程不存在")
        if course.status != "published":
            raise AppException(ErrorCode.PARAM_INVALID, "该课程当前未开放选课")

        existing = db.scalar(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.student_id == student.id,
            )
        )
        now = datetime.now()
        if existing is not None:
            if existing.status in ("pending", "enrolled"):
                raise AppException(
                    ErrorCode.ENROLLMENT_DUPLICATE,
                    "您已申请或已注册该课程，请勿重复提交",
                )
            existing.status = "pending"
            existing.enrolled_at = now
            existing.approved_by = None
            existing.approved_at = None
            existing.updated_at = now
            enr = existing
        else:
            enr = CourseEnrollment(
                course_id=course_id,
                student_id=student.id,
                status="pending",
                enrolled_at=now,
            )
            db.add(enr)

        db.commit()
        db.refresh(enr)
        stu_row = db.execute(
            select(Classroom, Major)
            .join(Student, Student.class_id == Classroom.id)
            .join(Major, Major.id == Classroom.major_id)
            .where(Student.user_id == student.id)
        ).first()
        cls, maj = stu_row if stu_row else (None, None)
        return EnrollmentResponse(
            id=enr.id,
            course_id=enr.course_id,
            student_id=enr.student_id,
            username=student.username,
            real_name=student.real_name,
            user_code=student.user_code,
            major_id=maj.id if maj else None,
            major=maj.name if maj else None,
            class_id=cls.id if cls else None,
            class_name=cls.name if cls else None,
            status=enr.status,
            final_score=float(enr.final_score) if enr.final_score is not None else None,
            enrolled_at=enr.enrolled_at,
            approved_by=enr.approved_by,
            approved_at=enr.approved_at,
        ).model_dump()

    @staticmethod
    def get_chapter_tree(db: Session, user: User, course_id: int) -> list[dict[str, Any]]:
        verify_course_access(db, user, course_id, require_manage=False)

        chapters = list(
            db.scalars(
                select(Chapter)
                .where(Chapter.course_id == course_id)
                .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
            ).all()
        )
        kps = list(
            db.scalars(
                select(KnowledgePoint)
                .where(KnowledgePoint.course_id == course_id)
                .order_by(KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
            ).all()
        )
        resources = list(
            db.scalars(
                select(CourseResource)
                .where(CourseResource.course_id == course_id)
                .order_by(CourseResource.id.asc())
            ).all()
        )

        progress_map: dict[int, dict[str, Any]] = {}
        if user.role == "student":
            progs = db.scalars(
                select(StudentResourceProgress).where(
                    StudentResourceProgress.student_id == user.id,
                    StudentResourceProgress.course_id == course_id,
                )
            ).all()
            for p in progs:
                progress_map[p.resource_id] = {
                    "is_completed": bool(p.is_completed),
                    "last_position_sec": int(p.last_position_sec),
                    "completed_at": p.completed_at,
                    "updated_at": p.updated_at,
                }

        kps_by_ch: dict[int, list[dict[str, Any]]] = {}
        for kp in kps:
            kps_by_ch.setdefault(kp.chapter_id, []).append(
                KnowledgePointResponse.model_validate(kp).model_dump()
            )

        res_by_ch: dict[int | None, list[dict[str, Any]]] = {}
        for r in resources:
            res_dict = {
                "id": r.id,
                "course_id": r.course_id,
                "chapter_id": r.chapter_id,
                "knowledge_point_id": r.knowledge_point_id,
                "title": r.title,
                "resource_type": r.resource_type,
                "file_name": r.file_name,
                "file_path": r.file_path,
                "file_size": r.file_size,
                "mime_type": r.mime_type,
                "transcript_text": r.transcript_text,
                "vector_status": r.vector_status,
                "uploaded_by": r.uploaded_by,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
                "progress": (
                    progress_map.get(
                        r.id,
                        {
                            "is_completed": False,
                            "last_position_sec": 0,
                            "completed_at": None,
                            "updated_at": None,
                        },
                    )
                    if user.role == "student"
                    else None
                ),
            }
            res_by_ch.setdefault(r.chapter_id, []).append(res_dict)

        nodes: dict[int, dict[str, Any]] = {}
        for ch in chapters:
            nodes[ch.id] = {
                "id": ch.id,
                "course_id": ch.course_id,
                "parent_id": ch.parent_id,
                "title": ch.title,
                "week_no": ch.week_no,
                "summary": ch.summary,
                "sort_order": ch.sort_order,
                "created_at": ch.created_at,
                "updated_at": ch.updated_at,
                "knowledge_points": kps_by_ch.get(ch.id, []),
                "resources": res_by_ch.get(ch.id, []),
                "children": [],
            }

        roots: list[dict[str, Any]] = []
        for ch in chapters:
            node = nodes[ch.id]
            if ch.parent_id and ch.parent_id in nodes:
                nodes[ch.parent_id]["children"].append(node)
            else:
                roots.append(node)
        return roots

    @staticmethod
    def create_chapter(
        db: Session, user: User, course_id: int, req: ChapterCreate
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=True)
        if req.parent_id is not None:
            parent = db.get(Chapter, req.parent_id)
            if parent is None or parent.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "父章节不存在或不属于当前课程")

        ch = Chapter(
            course_id=course_id,
            parent_id=req.parent_id,
            title=req.title,
            week_no=req.week_no,
            summary=req.summary,
            sort_order=req.sort_order,
        )
        db.add(ch)
        db.commit()
        db.refresh(ch)
        return {
            "id": ch.id,
            "course_id": ch.course_id,
            "parent_id": ch.parent_id,
            "title": ch.title,
            "week_no": ch.week_no,
            "summary": ch.summary,
            "sort_order": ch.sort_order,
            "created_at": ch.created_at,
            "updated_at": ch.updated_at,
            "knowledge_points": [],
            "resources": [],
            "children": [],
        }

    @staticmethod
    def update_chapter(
        db: Session, user: User, chapter_id: int, req: ChapterUpdate
    ) -> dict[str, Any]:
        ch = db.get(Chapter, chapter_id)
        if ch is None:
            raise AppException(ErrorCode.NOT_FOUND, "章节不存在")
        verify_course_access(db, user, ch.course_id, require_manage=True)

        data = req.model_dump(exclude_unset=True)
        if "parent_id" in data and data["parent_id"] is not None:
            if data["parent_id"] == chapter_id:
                raise AppException(ErrorCode.PARAM_INVALID, "章节不能将自身设为父章节")
            parent = db.get(Chapter, data["parent_id"])
            if parent is None or parent.course_id != ch.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "父章节不存在或不属于当前课程")

        for k, v in data.items():
            setattr(ch, k, v)
        db.add(ch)
        db.commit()
        db.refresh(ch)
        return {
            "id": ch.id,
            "course_id": ch.course_id,
            "parent_id": ch.parent_id,
            "title": ch.title,
            "week_no": ch.week_no,
            "summary": ch.summary,
            "sort_order": ch.sort_order,
            "created_at": ch.created_at,
            "updated_at": ch.updated_at,
        }

    @staticmethod
    def delete_chapter(db: Session, user: User, chapter_id: int) -> dict[str, Any]:
        ch = db.get(Chapter, chapter_id)
        if ch is None:
            raise AppException(ErrorCode.NOT_FOUND, "章节不存在")
        verify_course_access(db, user, ch.course_id, require_manage=True)

        # Collect descendant chapter IDs so files are also cleaned up
        all_chapters = list(
            db.scalars(select(Chapter).where(Chapter.course_id == ch.course_id)).all()
        )
        children_map: dict[int | None, list[int]] = {}
        for item in all_chapters:
            children_map.setdefault(item.parent_id, []).append(item.id)
        to_delete: list[int] = []
        stack = [chapter_id]
        while stack:
            cur = stack.pop()
            to_delete.append(cur)
            stack.extend(children_map.get(cur, []))

        file_paths = list(
            db.scalars(
                select(CourseResource.file_path).where(CourseResource.chapter_id.in_(to_delete))
            ).all()
        )
        db.execute(delete(CourseResource).where(CourseResource.chapter_id.in_(to_delete)))
        db.execute(delete(KnowledgePoint).where(KnowledgePoint.chapter_id.in_(to_delete)))
        # Delete children before parents
        for cid in reversed(to_delete):
            obj = db.get(Chapter, cid)
            if obj is not None:
                db.delete(obj)
        db.commit()
        for fp in file_paths:
            delete_stored_file(fp)
        return {"deleted_id": chapter_id}

    @staticmethod
    def create_knowledge_point(
        db: Session, user: User, chapter_id: int, req: KnowledgePointCreate
    ) -> dict[str, Any]:
        ch = db.get(Chapter, chapter_id)
        if ch is None:
            raise AppException(ErrorCode.NOT_FOUND, "章节不存在")
        verify_course_access(db, user, ch.course_id, require_manage=True)

        dup = db.scalar(
            select(KnowledgePoint.id).where(
                KnowledgePoint.chapter_id == chapter_id,
                KnowledgePoint.name == req.name,
            )
        )
        if dup:
            raise AppException(ErrorCode.PARAM_INVALID, "同一章节下知识点名称不能重复")

        kp = KnowledgePoint(
            course_id=ch.course_id,
            chapter_id=chapter_id,
            name=req.name,
            description=req.description,
            difficulty=req.difficulty,
            sort_order=req.sort_order,
        )
        db.add(kp)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise AppException(ErrorCode.PARAM_INVALID, "同一章节下知识点名称不能重复") from exc
        db.refresh(kp)
        return KnowledgePointResponse.model_validate(kp).model_dump()

    @staticmethod
    def update_knowledge_point(
        db: Session, user: User, kp_id: int, req: KnowledgePointUpdate
    ) -> dict[str, Any]:
        kp = db.get(KnowledgePoint, kp_id)
        if kp is None:
            raise AppException(ErrorCode.NOT_FOUND, "知识点不存在")
        verify_course_access(db, user, kp.course_id, require_manage=True)

        data = req.model_dump(exclude_unset=True)
        if "name" in data and data["name"] != kp.name:
            dup = db.scalar(
                select(KnowledgePoint.id).where(
                    KnowledgePoint.chapter_id == kp.chapter_id,
                    KnowledgePoint.name == data["name"],
                    KnowledgePoint.id != kp_id,
                )
            )
            if dup:
                raise AppException(ErrorCode.PARAM_INVALID, "同一章节下知识点名称不能重复")

        for k, v in data.items():
            setattr(kp, k, v)
        db.add(kp)
        db.commit()
        db.refresh(kp)
        return KnowledgePointResponse.model_validate(kp).model_dump()

    @staticmethod
    def delete_knowledge_point(db: Session, user: User, kp_id: int) -> dict[str, Any]:
        kp = db.get(KnowledgePoint, kp_id)
        if kp is None:
            raise AppException(ErrorCode.NOT_FOUND, "知识点不存在")
        verify_course_access(db, user, kp.course_id, require_manage=True)
        db.delete(kp)
        db.commit()
        return {"deleted_id": kp_id}
