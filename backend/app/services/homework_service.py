import io
import zipfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai_engine.ai_teaching_service import build_grading_record_brief
from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.models.course import Chapter, KnowledgePoint
from app.models.homework import AiGradingRecord, Homework, HomeworkSubmission
from app.models.user import Classroom, Course, CourseEnrollment, Major, Student, Teacher, User
from app.schemas.homework import (
    HomeworkCreate,
    HomeworkGradeRequest,
    HomeworkItemResponse,
    HomeworkUpdate,
    SubmissionBrief,
    TeacherSubmissionItem,
)
from app.schemas.overview import PendingHomeworkItem
from app.services.grade_service import recalc_course_final_scores
from app.storage.file_storage import (
    delete_stored_file,
    extract_text_from_homework_file,
    resolve_safe_path,
    save_homework_attachment_file,
)


def _to_student_submission_brief(sub: HomeworkSubmission) -> SubmissionBrief:
    is_pub = sub.status == "published"
    return SubmissionBrief(
        id=sub.id,
        homework_id=sub.homework_id,
        student_id=sub.student_id,
        content_text=sub.content_text,
        attachment_name=sub.attachment_name,
        has_attachment=bool(sub.attachment_path),
        status=sub.status,
        final_score=float(sub.final_score) if (is_pub and sub.final_score is not None) else None,
        teacher_comment=sub.teacher_comment if is_pub else None,
        submit_count=sub.submit_count,
        submitted_at=sub.submitted_at,
        published_at=sub.published_at if is_pub else None,
        updated_at=sub.updated_at,
    )


def _validate_chapter_and_kp(
    db: Session,
    course_id: int,
    chapter_id: int | None,
    knowledge_point_id: int | None,
) -> tuple[int | None, int | None]:
    resolved_ch = chapter_id
    if knowledge_point_id is not None:
        kp = db.get(KnowledgePoint, knowledge_point_id)
        if kp is None or kp.course_id != course_id:
            raise AppException(ErrorCode.PARAM_INVALID, "所选知识点不存在或不属于当前课程")
        if resolved_ch is None:
            resolved_ch = kp.chapter_id
    if resolved_ch is not None:
        ch = db.get(Chapter, resolved_ch)
        if ch is None or ch.course_id != course_id:
            raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
    return resolved_ch, knowledge_point_id


class HomeworkService:
    @staticmethod
    def list_course_homeworks(
        db: Session,
        course_id: int,
        user: User,
        chapter_id: int | None = None,
    ) -> list[HomeworkItemResponse]:
        verify_course_access(db, user, course_id, require_manage=False)
        stmt = select(Homework).where(Homework.course_id == course_id)
        if chapter_id is not None:
            stmt = stmt.where(Homework.chapter_id == chapter_id)
        hws = list(db.scalars(stmt.order_by(Homework.deadline_at.asc(), Homework.id.desc())).all())
        if not hws:
            return []

        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }
        kp_map = {
            k.id: k.name
            for k in db.scalars(
                select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)
            ).all()
        }

        hw_ids = [h.id for h in hws]
        now = datetime.now()
        is_manager = user.role in ("teacher", "admin")

        total_students = 0
        sub_count_map: dict[int, int] = {}
        graded_count_map: dict[int, int] = {}
        my_sub_map: dict[int, HomeworkSubmission] = {}

        if is_manager:
            total_students = int(
                db.scalar(
                    select(func.count(CourseEnrollment.id)).where(
                        CourseEnrollment.course_id == course_id,
                        CourseEnrollment.status == "enrolled",
                    )
                )
                or 0
            )
            sub_count_map = dict(
                db.execute(
                    select(HomeworkSubmission.homework_id, func.count(HomeworkSubmission.id))
                    .where(HomeworkSubmission.homework_id.in_(hw_ids))
                    .group_by(HomeworkSubmission.homework_id)
                ).all()
            )
            graded_count_map = dict(
                db.execute(
                    select(HomeworkSubmission.homework_id, func.count(HomeworkSubmission.id))
                    .where(
                        HomeworkSubmission.homework_id.in_(hw_ids),
                        HomeworkSubmission.status == "published",
                    )
                    .group_by(HomeworkSubmission.homework_id)
                ).all()
            )
        else:
            for s in db.scalars(
                select(HomeworkSubmission).where(
                    HomeworkSubmission.homework_id.in_(hw_ids),
                    HomeworkSubmission.student_id == user.id,
                )
            ).all():
                my_sub_map[s.homework_id] = s

        result: list[HomeworkItemResponse] = []
        for hw in hws:
            remaining_sec = int((hw.deadline_at - now).total_seconds())
            is_overdue = remaining_sec < 0
            is_urgent = (not is_overdue) and (remaining_sec <= 86400)
            my_sub = my_sub_map.get(hw.id)
            result.append(
                HomeworkItemResponse(
                    id=hw.id,
                    course_id=hw.course_id,
                    chapter_id=hw.chapter_id,
                    chapter_title=ch_map.get(hw.chapter_id) if hw.chapter_id else None,
                    knowledge_point_id=hw.knowledge_point_id,
                    knowledge_point_name=kp_map.get(hw.knowledge_point_id) if hw.knowledge_point_id else None,
                    title=hw.title,
                    description=hw.description,
                    reference_answer=hw.reference_answer if is_manager else None,
                    grading_rubric=hw.grading_rubric,
                    max_score=float(hw.max_score),
                    allow_attachment=hw.allow_attachment,
                    deadline_at=hw.deadline_at,
                    remaining_seconds=remaining_sec,
                    is_overdue=is_overdue,
                    is_urgent=is_urgent,
                    created_by=hw.created_by,
                    created_at=hw.created_at,
                    updated_at=hw.updated_at,
                    total_students=total_students if is_manager else None,
                    submitted_count=int(sub_count_map.get(hw.id, 0)) if is_manager else None,
                    graded_count=int(graded_count_map.get(hw.id, 0)) if is_manager else None,
                    my_submission=_to_student_submission_brief(my_sub) if my_sub else None,
                )
            )
        return result

    @staticmethod
    def get_homework_detail(db: Session, homework_id: int, user: User) -> HomeworkItemResponse:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, user, hw.course_id, require_manage=False)

        ch = db.get(Chapter, hw.chapter_id) if hw.chapter_id else None
        kp = db.get(KnowledgePoint, hw.knowledge_point_id) if hw.knowledge_point_id else None
        now = datetime.now()
        remaining_sec = int((hw.deadline_at - now).total_seconds())
        is_overdue = remaining_sec < 0
        is_urgent = (not is_overdue) and (remaining_sec <= 86400)
        is_manager = user.role in ("teacher", "admin")

        total_students = None
        submitted_count = None
        graded_count = None
        my_sub_brief = None
        if is_manager:
            total_students = int(
                db.scalar(
                    select(func.count(CourseEnrollment.id)).where(
                        CourseEnrollment.course_id == hw.course_id,
                        CourseEnrollment.status == "enrolled",
                    )
                )
                or 0
            )
            submitted_count = int(
                db.scalar(
                    select(func.count(HomeworkSubmission.id)).where(
                        HomeworkSubmission.homework_id == hw.id
                    )
                )
                or 0
            )
            graded_count = int(
                db.scalar(
                    select(func.count(HomeworkSubmission.id)).where(
                        HomeworkSubmission.homework_id == hw.id,
                        HomeworkSubmission.status == "published",
                    )
                )
                or 0
            )
        else:
            my_sub = db.scalar(
                select(HomeworkSubmission).where(
                    HomeworkSubmission.homework_id == hw.id,
                    HomeworkSubmission.student_id == user.id,
                )
            )
            if my_sub is not None:
                my_sub_brief = _to_student_submission_brief(my_sub)

        return HomeworkItemResponse(
            id=hw.id,
            course_id=hw.course_id,
            chapter_id=hw.chapter_id,
            chapter_title=ch.title if ch else None,
            knowledge_point_id=hw.knowledge_point_id,
            knowledge_point_name=kp.name if kp else None,
            title=hw.title,
            description=hw.description,
            reference_answer=hw.reference_answer if is_manager else None,
            grading_rubric=hw.grading_rubric,
            max_score=float(hw.max_score),
            allow_attachment=hw.allow_attachment,
            deadline_at=hw.deadline_at,
            remaining_seconds=remaining_sec,
            is_overdue=is_overdue,
            is_urgent=is_urgent,
            created_by=hw.created_by,
            created_at=hw.created_at,
            updated_at=hw.updated_at,
            total_students=total_students,
            submitted_count=submitted_count,
            graded_count=graded_count,
            my_submission=my_sub_brief,
        )

    @staticmethod
    def create_homework(
        db: Session,
        course_id: int,
        payload: HomeworkCreate,
        teacher: User,
    ) -> HomeworkItemResponse:
        verify_course_access(db, teacher, course_id, require_manage=True)
        ch_id, kp_id = _validate_chapter_and_kp(
            db, course_id, payload.chapter_id, payload.knowledge_point_id
        )
        hw = Homework(
            course_id=course_id,
            chapter_id=ch_id,
            knowledge_point_id=kp_id,
            title=payload.title,
            description=payload.description,
            reference_answer=payload.reference_answer,
            grading_rubric=payload.grading_rubric,
            max_score=Decimal(f"{payload.max_score:.2f}"),
            allow_attachment=payload.allow_attachment,
            deadline_at=payload.deadline_at.replace(tzinfo=None),
            created_by=teacher.id,
        )
        db.add(hw)
        db.commit()
        db.refresh(hw)
        return HomeworkService.get_homework_detail(db, hw.id, teacher)

    @staticmethod
    def update_homework(
        db: Session,
        homework_id: int,
        payload: HomeworkUpdate,
        teacher: User,
    ) -> HomeworkItemResponse:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        data = payload.model_dump(exclude_unset=True)
        if "chapter_id" in data or "knowledge_point_id" in data:
            new_ch = data.get("chapter_id", hw.chapter_id)
            new_kp = data.get("knowledge_point_id", hw.knowledge_point_id)
            new_ch, new_kp = _validate_chapter_and_kp(db, hw.course_id, new_ch, new_kp)
            hw.chapter_id = new_ch
            hw.knowledge_point_id = new_kp

        for field in ("title", "description", "reference_answer", "grading_rubric", "allow_attachment"):
            if field in data:
                setattr(hw, field, data[field])
        if "max_score" in data and data["max_score"] is not None:
            hw.max_score = Decimal(f"{data['max_score']:.2f}")
        if "deadline_at" in data and data["deadline_at"] is not None:
            hw.deadline_at = data["deadline_at"].replace(tzinfo=None)

        hw.updated_at = datetime.now()
        db.commit()
        return HomeworkService.get_homework_detail(db, hw.id, teacher)

    @staticmethod
    def delete_homework(db: Session, homework_id: int, teacher: User) -> None:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        subs = list(
            db.scalars(
                select(HomeworkSubmission).where(HomeworkSubmission.homework_id == hw.id)
            ).all()
        )
        file_paths = [s.attachment_path for s in subs if s.attachment_path]
        course_id = hw.course_id

        db.delete(hw)
        db.flush()
        recalc_course_final_scores(db, course_id)
        db.commit()

        for fp in file_paths:
            delete_stored_file(fp)

    @staticmethod
    def list_pending_homeworks(db: Session, student: User) -> list[PendingHomeworkItem]:
        now = datetime.now()
        enrolled_courses = list(
            db.scalars(
                select(Course)
                .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
                .where(
                    CourseEnrollment.student_id == student.id,
                    CourseEnrollment.status == "enrolled",
                    Course.status == "published",
                )
            ).all()
        )
        if not enrolled_courses:
            return []
        course_map = {c.id: c for c in enrolled_courses}
        submitted_hw_ids = set(
            db.scalars(
                select(HomeworkSubmission.homework_id).where(
                    HomeworkSubmission.student_id == student.id
                )
            ).all()
        )
        hws = db.scalars(
            select(Homework)
            .where(Homework.course_id.in_(list(course_map.keys())))
            .order_by(Homework.deadline_at.asc(), Homework.id.asc())
        ).all()

        items: list[PendingHomeworkItem] = []
        for hw in hws:
            if hw.id in submitted_hw_ids:
                continue
            remaining_sec = int((hw.deadline_at - now).total_seconds())
            is_overdue = remaining_sec < 0
            is_urgent = (not is_overdue) and (remaining_sec <= 86400)
            items.append(
                PendingHomeworkItem(
                    homework_id=hw.id,
                    course_id=hw.course_id,
                    course_title=course_map[hw.course_id].title,
                    homework_title=hw.title,
                    deadline_at=hw.deadline_at,
                    remaining_seconds=remaining_sec,
                    is_overdue=is_overdue,
                    is_urgent=is_urgent,
                )
            )
        return items

    @staticmethod
    async def submit_homework(
        db: Session,
        homework_id: int,
        student: User,
        content_text: str | None,
        upload_file: UploadFile | None,
    ) -> SubmissionBrief:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, student, hw.course_id, require_manage=False)

        now = datetime.now()
        if now > hw.deadline_at:
            raise AppException(ErrorCode.HOMEWORK_DEADLINE_PASSED, "该作业已过截止时间，禁止提交或重交")

        existing = db.scalar(
            select(HomeworkSubmission).where(
                HomeworkSubmission.homework_id == hw.id,
                HomeworkSubmission.student_id == student.id,
            )
        )
        if existing is not None and existing.status == "published":
            raise AppException(ErrorCode.SUBMISSION_STATE_INVALID, "该作业成绩已发布，禁止再次修改提交")

        clean_text = (content_text or "").strip() or None
        has_new_file = upload_file is not None and bool(upload_file.filename)
        if has_new_file and not hw.allow_attachment:
            raise AppException(ErrorCode.PARAM_INVALID, "该作业不允许上传附件，请使用在线文本作答")

        keep_existing_attachment = existing is not None and bool(existing.attachment_path) and not has_new_file
        if not clean_text and not has_new_file and not keep_existing_attachment:
            raise AppException(ErrorCode.PARAM_INVALID, "请填写在线作答内容或上传作业附件")

        stored = None
        old_path_to_delete: str | None = None
        if has_new_file and upload_file is not None:
            stored = await save_homework_attachment_file(hw.id, upload_file)
            if existing is not None and existing.attachment_path:
                old_path_to_delete = existing.attachment_path

        att_path = stored.file_path if stored else (existing.attachment_path if existing else None)
        att_name = stored.file_name if stored else (existing.attachment_name if existing else None)

        extracted_parts: list[str] = []
        if clean_text:
            extracted_parts.append(clean_text)
        if att_path:
            file_text = extract_text_from_homework_file(att_path)
            if file_text:
                extracted_parts.append(file_text)
        extracted_text = "\n\n".join(extracted_parts) if extracted_parts else None

        if existing is None:
            sub = HomeworkSubmission(
                homework_id=hw.id,
                student_id=student.id,
                content_text=clean_text,
                attachment_name=att_name,
                attachment_path=att_path,
                extracted_text=extracted_text,
                status="submitted",
                submit_count=1,
                submitted_at=now,
            )
            db.add(sub)
        else:
            existing.content_text = clean_text
            existing.attachment_name = att_name
            existing.attachment_path = att_path
            existing.extracted_text = extracted_text
            existing.status = "submitted"
            existing.submit_count = int(existing.submit_count or 0) + 1
            existing.submitted_at = now
            existing.updated_at = now
            sub = existing

        db.commit()
        db.refresh(sub)

        if old_path_to_delete:
            delete_stored_file(old_path_to_delete)

        return _to_student_submission_brief(sub)

    @staticmethod
    def get_my_submission(db: Session, homework_id: int, student: User) -> SubmissionBrief | None:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, student, hw.course_id, require_manage=False)
        sub = db.scalar(
            select(HomeworkSubmission).where(
                HomeworkSubmission.homework_id == hw.id,
                HomeworkSubmission.student_id == student.id,
            )
        )
        return _to_student_submission_brief(sub) if sub else None

    @staticmethod
    def list_homework_submissions(
        db: Session,
        homework_id: int,
        teacher: User,
        class_id: int | None = None,
        class_name: str | None = None,
        status: str | None = None,
        keyword: str | None = None,
    ) -> dict[str, Any]:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        # Available enrolled classes for filter dropdown
        cls_rows = db.execute(
            select(Classroom.id, Classroom.name)
            .join(Student, Student.class_id == Classroom.id)
            .join(CourseEnrollment, CourseEnrollment.student_id == Student.user_id)
            .where(
                CourseEnrollment.course_id == hw.course_id,
                CourseEnrollment.status == "enrolled",
            )
            .distinct()
            .order_by(Classroom.id.asc())
        ).all()
        classes = [{"id": cid, "name": cname} for cid, cname in cls_rows]

        stmt = (
            select(HomeworkSubmission, Student, User, Classroom, Major)
            .join(Student, Student.user_id == HomeworkSubmission.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .join(Major, Major.id == Classroom.major_id)
            .where(HomeworkSubmission.homework_id == hw.id)
            .order_by(Classroom.id.asc(), Student.student_no.asc())
        )
        if class_id is not None:
            stmt = stmt.where(Classroom.id == class_id)
        if class_name:
            stmt = stmt.where(Classroom.name == class_name.strip())
        if status:
            stmt = stmt.where(HomeworkSubmission.status == status)
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            stmt = stmt.where((User.real_name.ilike(kw)) | (Student.student_no.ilike(kw)))

        rows = db.execute(stmt).all()
        sub_ids = [sub.id for sub, _, _, _, _ in rows]
        latest_ai_map: dict[int, AiGradingRecord] = {}
        if sub_ids:
            all_ai_recs = db.scalars(
                select(AiGradingRecord)
                .where(AiGradingRecord.submission_id.in_(sub_ids))
                .order_by(AiGradingRecord.id.desc())
            ).all()
            for rec in all_ai_recs:
                if rec.submission_id not in latest_ai_map:
                    latest_ai_map[rec.submission_id] = rec

        items: list[TeacherSubmissionItem] = []
        for sub, stu, usr, cls, maj in rows:
            preview = None
            if sub.extracted_text:
                preview = sub.extracted_text[:600]
            ai_rec = latest_ai_map.get(sub.id)
            ai_brief = build_grading_record_brief(ai_rec, sub, usr) if ai_rec is not None else None
            items.append(
                TeacherSubmissionItem(
                    id=sub.id,
                    homework_id=sub.homework_id,
                    student_id=sub.student_id,
                    student_no=stu.student_no,
                    student_name=usr.real_name,
                    username=usr.username,
                    major_name=maj.name,
                    class_id=cls.id,
                    class_name=cls.name,
                    content_text=sub.content_text,
                    attachment_name=sub.attachment_name,
                    has_attachment=bool(sub.attachment_path),
                    extracted_text_preview=preview,
                    status=sub.status,
                    final_score=float(sub.final_score) if sub.final_score is not None else None,
                    teacher_comment=sub.teacher_comment,
                    graded_by=sub.graded_by,
                    submit_count=sub.submit_count,
                    submitted_at=sub.submitted_at,
                    published_at=sub.published_at,
                    ai_grading_record=ai_brief,
                )
            )

        return {
            "homework": HomeworkService.get_homework_detail(db, hw.id, teacher),
            "classes": classes,
            "items": items,
            "total": len(items),
        }

    @staticmethod
    def grade_submission(
        db: Session,
        submission_id: int,
        payload: HomeworkGradeRequest,
        teacher: User,
    ) -> TeacherSubmissionItem:
        sub = db.get(HomeworkSubmission, submission_id)
        if sub is None:
            raise AppException(ErrorCode.NOT_FOUND, "提交记录不存在")
        hw = db.get(Homework, sub.homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        if sub.status == "ai_grading":
            raise AppException(
                ErrorCode.SUBMISSION_STATE_INVALID,
                "该提交正在 AI 智能预评中，请稍候完成后再复核发布",
            )

        if payload.final_score > float(hw.max_score):
            raise AppException(
                ErrorCode.PARAM_INVALID,
                f"评分不能超过作业满分 {float(hw.max_score):g} 分",
            )

        now = datetime.now()
        score_dec = Decimal(f"{payload.final_score:.2f}")
        clean_comment = (payload.teacher_comment or "").strip() or None
        grader_teacher_id = teacher.id if db.get(Teacher, teacher.id) is not None else None
        is_mysql = db.bind is not None and db.bind.dialect.name == "mysql"

        pending_rec = db.scalar(
            select(AiGradingRecord)
            .where(
                AiGradingRecord.submission_id == sub.id,
                AiGradingRecord.review_status == "pending_review",
            )
            .order_by(AiGradingRecord.id.desc())
            .limit(1)
        )

        if payload.action == "publish":
            if pending_rec is not None:
                score_same = abs(float(pending_rec.suggested_score) - float(score_dec)) < 1e-6
                comment_same = (clean_comment is None) or (
                    clean_comment == (pending_rec.suggested_comment or "").strip()
                )
                pending_rec.review_status = "approved" if (score_same and comment_same) else "modified"
                pending_rec.reviewed_by = grader_teacher_id
                pending_rec.reviewed_score = score_dec
                pending_rec.review_note = clean_comment
                pending_rec.reviewed_at = now
                db.add(pending_rec)
                db.flush()

                if is_mysql:
                    # trg_ai_grading_after_update has already updated homework_submissions
                    db.refresh(sub)
                else:
                    # SQLite mirror of trg_ai_grading_after_update
                    sub.final_score = score_dec
                    sub.teacher_comment = clean_comment if clean_comment else pending_rec.suggested_comment
                    sub.graded_by = grader_teacher_id
                    sub.status = "published"
                    sub.published_at = now
                    sub.updated_at = now
                    db.add(sub)
            else:
                sub.final_score = score_dec
                sub.teacher_comment = clean_comment
                sub.graded_by = grader_teacher_id
                sub.status = "published"
                sub.published_at = now
                sub.updated_at = now
                db.add(sub)
        else:
            sub.final_score = score_dec
            sub.teacher_comment = clean_comment
            sub.graded_by = grader_teacher_id
            sub.updated_at = now
            if sub.status != "published":
                sub.status = "ai_draft"
            db.add(sub)
            if pending_rec is not None:
                pending_rec.reviewed_score = score_dec
                pending_rec.review_note = clean_comment
                db.add(pending_rec)

        db.flush()
        if payload.action == "publish":
            recalc_course_final_scores(db, hw.course_id)
        db.commit()

        row = db.execute(
            select(HomeworkSubmission, Student, User, Classroom, Major)
            .join(Student, Student.user_id == HomeworkSubmission.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .join(Major, Major.id == Classroom.major_id)
            .where(HomeworkSubmission.id == sub.id)
        ).one()
        sub_o, stu, usr, cls, maj = row
        latest_ai = db.scalar(
            select(AiGradingRecord)
            .where(AiGradingRecord.submission_id == sub_o.id)
            .order_by(AiGradingRecord.id.desc())
            .limit(1)
        )
        return TeacherSubmissionItem(
            id=sub_o.id,
            homework_id=sub_o.homework_id,
            student_id=sub_o.student_id,
            student_no=stu.student_no,
            student_name=usr.real_name,
            username=usr.username,
            major_name=maj.name,
            class_id=cls.id,
            class_name=cls.name,
            content_text=sub_o.content_text,
            attachment_name=sub_o.attachment_name,
            has_attachment=bool(sub_o.attachment_path),
            extracted_text_preview=sub_o.extracted_text[:600] if sub_o.extracted_text else None,
            status=sub_o.status,
            final_score=float(sub_o.final_score) if sub_o.final_score is not None else None,
            teacher_comment=sub_o.teacher_comment,
            graded_by=sub_o.graded_by,
            submit_count=sub_o.submit_count,
            submitted_at=sub_o.submitted_at,
            published_at=sub_o.published_at,
            ai_grading_record=build_grading_record_brief(latest_ai, sub_o, usr) if latest_ai else None,
        )

    @staticmethod
    def build_submissions_zip(
        db: Session,
        homework_id: int,
        teacher: User,
        class_id: int | None = None,
        class_name: str | None = None,
    ) -> tuple[bytes, str]:
        hw = db.get(Homework, homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        stmt = (
            select(HomeworkSubmission, Student, User, Classroom)
            .join(Student, Student.user_id == HomeworkSubmission.student_id)
            .join(User, User.id == Student.user_id)
            .join(Classroom, Classroom.id == Student.class_id)
            .where(HomeworkSubmission.homework_id == hw.id)
            .order_by(Classroom.id.asc(), Student.student_no.asc())
        )
        if class_id is not None:
            stmt = stmt.where(Classroom.id == class_id)
        if class_name:
            stmt = stmt.where(Classroom.name == class_name.strip())

        rows = db.execute(stmt).all()
        if not rows:
            raise AppException(ErrorCode.NOT_FOUND, "当前筛选条件下暂无可导出的学生作业提交记录")

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            summary_lines = [f"作业名称：{hw.title}", f"导出时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ""]
            for sub, stu, usr, cls in rows:
                folder = f"{cls.name}"
                prefix = f"{stu.student_no}_{usr.real_name}"
                summary_lines.append(
                    f"- {cls.name} | {stu.student_no} {usr.real_name} | 状态: {sub.status} | 成绩: {sub.final_score if sub.final_score is not None else '未发布'}"
                )
                if sub.content_text:
                    zf.writestr(f"{folder}/{prefix}_在线作答.txt", sub.content_text.encode("utf-8"))
                if sub.attachment_path:
                    try:
                        disk_path = resolve_safe_path(sub.attachment_path)
                        if disk_path.exists() and disk_path.is_file():
                            att_name = sub.attachment_name or disk_path.name
                            zf.write(disk_path, arcname=f"{folder}/{prefix}_{att_name}")
                    except AppException:
                        pass
            zf.writestr("提交清单汇总.txt", "\n".join(summary_lines).encode("utf-8"))

        safe_hw = "".join(ch if ch.isalnum() or "\u4e00" <= ch <= "\u9fff" else "_" for ch in hw.title)[:40]
        suffix = class_name.strip() if class_name else (rows[0][3].name if class_id is not None else "全部班级")
        return buf.getvalue(), f"{safe_hw}_{suffix}_作业打包.zip"

    @staticmethod
    def get_submission_attachment_path(
        db: Session,
        submission_id: int,
        user: User,
    ) -> tuple[Path, str]:
        sub = db.get(HomeworkSubmission, submission_id)
        if sub is None:
            raise AppException(ErrorCode.NOT_FOUND, "提交记录不存在")
        hw = db.get(Homework, sub.homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属作业不存在")
        if user.role == "student":
            if sub.student_id != user.id:
                raise AppException(ErrorCode.FORBIDDEN, "无权下载其他同学的作业附件")
        else:
            verify_course_access(db, user, hw.course_id, require_manage=True)

        if not sub.attachment_path:
            raise AppException(ErrorCode.NOT_FOUND, "该提交记录未上传附件")
        path = resolve_safe_path(sub.attachment_path)
        if not path.exists() or not path.is_file():
            raise AppException(ErrorCode.NOT_FOUND, "附件文件不存在或已被移除")
        return path, sub.attachment_name or path.name
