from datetime import datetime

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.models.course import Chapter, CourseResource, KnowledgePoint, StudentResourceProgress
from app.models.homework import Homework, HomeworkSubmission
from app.models.quiz import WrongQuestion
from app.models.user import Course, CourseEnrollment, CourseTeacher, Student, User
from app.schemas.overview import (
    AdminOverviewResponse,
    CourseProgressItem,
    PendingHomeworkItem,
    RecentCourseBrief,
    StudentOverviewResponse,
    TeacherCourseStats,
    TeacherOverviewResponse,
    WeakKnowledgePointItem,
)


class OverviewService:
    @staticmethod
    def get_admin_overview(db: Session) -> AdminOverviewResponse:
        total_users = int(db.scalar(select(func.count(User.id))) or 0)
        student_count = int(
            db.scalar(select(func.count(User.id)).where(User.role == "student")) or 0
        )
        teacher_count = int(
            db.scalar(select(func.count(User.id)).where(User.role == "teacher")) or 0
        )
        course_count = int(db.scalar(select(func.count(Course.id))) or 0)
        active_class_count = int(
            db.scalar(
                select(func.count(distinct(Student.class_id)))
                .join(User, User.id == Student.user_id)
                .where(User.is_active == True)  # noqa: E712
            )
            or 0
        )
        pending_enrollment_count = int(
            db.scalar(
                select(func.count(CourseEnrollment.id)).where(
                    CourseEnrollment.status == "pending"
                )
            )
            or 0
        )

        recent_rows = list(
            db.scalars(select(Course).order_by(Course.created_at.desc(), Course.id.desc()).limit(6)).all()
        )
        recent_ids = [c.id for c in recent_rows]

        teacher_names_map: dict[int, list[str]] = {cid: [] for cid in recent_ids}
        enrolled_map: dict[int, int] = {}
        pending_map: dict[int, int] = {}
        if recent_ids:
            t_rows = db.execute(
                select(CourseTeacher.course_id, User.real_name)
                .join(User, User.id == CourseTeacher.teacher_id)
                .where(CourseTeacher.course_id.in_(recent_ids))
                .order_by(CourseTeacher.is_lead.desc(), CourseTeacher.id.asc())
            ).all()
            for cid, rname in t_rows:
                teacher_names_map[cid].append(rname)

            enrolled_map = dict(
                db.execute(
                    select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                    .where(
                        CourseEnrollment.course_id.in_(recent_ids),
                        CourseEnrollment.status == "enrolled",
                    )
                    .group_by(CourseEnrollment.course_id)
                ).all()
            )
            pending_map = dict(
                db.execute(
                    select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                    .where(
                        CourseEnrollment.course_id.in_(recent_ids),
                        CourseEnrollment.status == "pending",
                    )
                    .group_by(CourseEnrollment.course_id)
                ).all()
            )

        recent_courses = [
            RecentCourseBrief(
                id=c.id,
                course_code=c.course_code,
                title=c.title,
                status=c.status,
                credit=float(c.credit),
                total_hours=c.total_hours,
                teacher_names=teacher_names_map.get(c.id, []),
                enrolled_count=int(enrolled_map.get(c.id, 0)),
                pending_count=int(pending_map.get(c.id, 0)),
                created_at=c.created_at,
            )
            for c in recent_rows
        ]

        return AdminOverviewResponse(
            total_users=total_users,
            student_count=student_count,
            teacher_count=teacher_count,
            course_count=course_count,
            active_class_count=active_class_count,
            pending_enrollment_count=pending_enrollment_count,
            recent_courses=recent_courses,
        )

    @staticmethod
    def get_teacher_overview(db: Session, teacher: User) -> TeacherOverviewResponse:
        courses = list(
            db.scalars(
                select(Course)
                .join(CourseTeacher, CourseTeacher.course_id == Course.id)
                .where(CourseTeacher.teacher_id == teacher.id)
                .order_by(Course.id.desc())
            ).all()
        )
        course_ids = [c.id for c in courses]
        if not course_ids:
            return TeacherOverviewResponse(
                course_count=0,
                total_students=0,
                pending_grading_count=0,
                pending_enrollment_count=0,
                resource_count=0,
                courses=[],
            )

        stu_counts = dict(
            db.execute(
                select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                .where(
                    CourseEnrollment.course_id.in_(course_ids),
                    CourseEnrollment.status == "enrolled",
                )
                .group_by(CourseEnrollment.course_id)
            ).all()
        )
        pending_enroll_counts = dict(
            db.execute(
                select(CourseEnrollment.course_id, func.count(CourseEnrollment.id))
                .where(
                    CourseEnrollment.course_id.in_(course_ids),
                    CourseEnrollment.status == "pending",
                )
                .group_by(CourseEnrollment.course_id)
            ).all()
        )
        distinct_students = int(
            db.scalar(
                select(func.count(distinct(CourseEnrollment.student_id))).where(
                    CourseEnrollment.course_id.in_(course_ids),
                    CourseEnrollment.status == "enrolled",
                )
            )
            or 0
        )
        res_counts = dict(
            db.execute(
                select(CourseResource.course_id, func.count(CourseResource.id))
                .where(CourseResource.course_id.in_(course_ids))
                .group_by(CourseResource.course_id)
            ).all()
        )
        grading_counts = dict(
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

        course_stats = [
            TeacherCourseStats(
                id=c.id,
                course_code=c.course_code,
                title=c.title,
                student_count=int(stu_counts.get(c.id, 0)),
                resource_count=int(res_counts.get(c.id, 0)),
                pending_grading_count=int(grading_counts.get(c.id, 0)),
                pending_enrollment_count=int(pending_enroll_counts.get(c.id, 0)),
            )
            for c in courses
        ]

        return TeacherOverviewResponse(
            course_count=len(courses),
            total_students=distinct_students,
            pending_grading_count=sum(cs.pending_grading_count for cs in course_stats),
            pending_enrollment_count=sum(cs.pending_enrollment_count for cs in course_stats),
            resource_count=sum(cs.resource_count for cs in course_stats),
            courses=course_stats,
        )

    @staticmethod
    def get_student_overview(db: Session, student: User) -> StudentOverviewResponse:
        now = datetime.now()
        enrolled_courses = list(
            db.scalars(
                select(Course)
                .join(CourseEnrollment, CourseEnrollment.course_id == Course.id)
                .where(
                    CourseEnrollment.student_id == student.id,
                    CourseEnrollment.status == "enrolled",
                )
                .order_by(Course.id.asc())
            ).all()
        )
        course_ids = [c.id for c in enrolled_courses]
        course_map = {c.id: c for c in enrolled_courses}

        # 1. Pending homeworks across enrolled published courses
        pending_homeworks: list[PendingHomeworkItem] = []
        published_course_ids = [c.id for c in enrolled_courses if c.status == "published"]
        if published_course_ids:
            submitted_hw_ids = set(
                db.scalars(
                    select(HomeworkSubmission.homework_id).where(
                        HomeworkSubmission.student_id == student.id
                    )
                ).all()
            )
            hws = db.scalars(
                select(Homework)
                .where(Homework.course_id.in_(published_course_ids))
                .order_by(Homework.deadline_at.asc(), Homework.id.asc())
            ).all()
            for hw in hws:
                if hw.id in submitted_hw_ids:
                    continue
                remaining_sec = int((hw.deadline_at - now).total_seconds())
                is_overdue = remaining_sec < 0
                is_urgent = (not is_overdue) and (remaining_sec <= 86400)
                pending_homeworks.append(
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

        # 2. Course progress from student_resource_progress
        total_res_map: dict[int, int] = {}
        comp_res_map: dict[int, int] = {}
        if course_ids:
            total_res_map = dict(
                db.execute(
                    select(CourseResource.course_id, func.count(CourseResource.id))
                    .where(CourseResource.course_id.in_(course_ids))
                    .group_by(CourseResource.course_id)
                ).all()
            )
            comp_res_map = dict(
                db.execute(
                    select(
                        StudentResourceProgress.course_id,
                        func.count(StudentResourceProgress.id),
                    )
                    .join(CourseResource, CourseResource.id == StudentResourceProgress.resource_id)
                    .where(
                        StudentResourceProgress.student_id == student.id,
                        StudentResourceProgress.course_id.in_(course_ids),
                        StudentResourceProgress.is_completed == True,  # noqa: E712
                    )
                    .group_by(StudentResourceProgress.course_id)
                ).all()
            )

        course_progress: list[CourseProgressItem] = []
        for c in enrolled_courses:
            tot = int(total_res_map.get(c.id, 0))
            comp = int(comp_res_map.get(c.id, 0))
            pct = round(comp * 100.0 / tot, 1) if tot > 0 else 0.0
            course_progress.append(
                CourseProgressItem(
                    course_id=c.id,
                    course_code=c.course_code,
                    title=c.title,
                    completed_resources=comp,
                    total_resources=tot,
                    progress_percent=pct,
                )
            )

        avg_progress_percent = (
            round(sum(cp.progress_percent for cp in course_progress) / len(course_progress), 1)
            if course_progress
            else 0.0
        )

        # 3. Dual-source weak knowledge points (unmastered wrong_questions + published low-score homeworks < 70%)
        weak_counts_by_kp: dict[int, int] = {}
        wq_rows = db.execute(
            select(WrongQuestion.knowledge_point_id, func.sum(WrongQuestion.wrong_count))
            .where(
                WrongQuestion.student_id == student.id,
                WrongQuestion.is_mastered == False,  # noqa: E712
            )
            .group_by(WrongQuestion.knowledge_point_id)
        ).all()
        for kp_id, cnt in wq_rows:
            if kp_id is not None:
                weak_counts_by_kp[kp_id] = weak_counts_by_kp.get(kp_id, 0) + int(cnt or 0)

        low_hw_rows = db.execute(
            select(Homework.knowledge_point_id, HomeworkSubmission.final_score, Homework.max_score)
            .join(HomeworkSubmission, HomeworkSubmission.homework_id == Homework.id)
            .where(
                HomeworkSubmission.student_id == student.id,
                HomeworkSubmission.status == "published",
                HomeworkSubmission.final_score.is_not(None),
                Homework.knowledge_point_id.is_not(None),
            )
        ).all()
        for kp_id, final_score, max_score in low_hw_rows:
            if kp_id is None or max_score is None or float(max_score) <= 0:
                continue
            if float(final_score) / float(max_score) < 0.70:
                weak_counts_by_kp[kp_id] = weak_counts_by_kp.get(kp_id, 0) + 1

        weak_knowledge_points: list[WeakKnowledgePointItem] = []
        if weak_counts_by_kp:
            kp_meta_rows = db.execute(
                select(
                    KnowledgePoint.id,
                    KnowledgePoint.name,
                    KnowledgePoint.chapter_id,
                    Chapter.title,
                    KnowledgePoint.course_id,
                    Course.title,
                )
                .join(Chapter, Chapter.id == KnowledgePoint.chapter_id)
                .join(Course, Course.id == KnowledgePoint.course_id)
                .where(KnowledgePoint.id.in_(list(weak_counts_by_kp.keys())))
            ).all()
            for kp_id, kp_name, ch_id, ch_title, cid, c_title in kp_meta_rows:
                weak_knowledge_points.append(
                    WeakKnowledgePointItem(
                        course_id=cid,
                        course_title=c_title,
                        chapter_id=ch_id,
                        chapter_title=ch_title,
                        knowledge_point_id=kp_id,
                        knowledge_point_name=kp_name,
                        weak_count=weak_counts_by_kp[kp_id],
                    )
                )
            weak_knowledge_points.sort(key=lambda x: (-x.weak_count, x.knowledge_point_id))

        return StudentOverviewResponse(
            enrolled_course_count=len(enrolled_courses),
            pending_homework_count=len(pending_homeworks),
            avg_progress_percent=avg_progress_percent,
            weak_kp_count=len(weak_knowledge_points),
            pending_homeworks=pending_homeworks,
            course_progress=course_progress,
            weak_knowledge_points=weak_knowledge_points,
        )
