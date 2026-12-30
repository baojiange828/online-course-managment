import csv
import io
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.course import Chapter, KnowledgePoint
from app.models.homework import Homework, HomeworkSubmission
from app.models.quiz import Question, Quiz, QuizAnswer, QuizAttempt, QuizQuestion, WrongQuestion
from app.models.user import Classroom, Course, CourseEnrollment, Major, Student, User


def recalc_course_final_scores(
    db: Session,
    course_id: int,
    homework_weight: float = 0.40,
    quiz_weight: float = 0.60,
) -> tuple[float, float]:
    """Recalculate course_enrollments.final_score for all enrolled students in a course.

    Rules match sp_calc_course_final_score:
    - Default weights: homework 0.40 + quiz 0.60
    - If course currently only has published homeworks -> effective homework weight 1.00
    - If course currently only has graded quizzes -> effective quiz weight 1.00
    - If neither exists -> leave final_score as None
    Returns (effective_hw_weight, effective_quiz_weight).
    """
    hw_rows = db.execute(
        select(
            HomeworkSubmission.student_id,
            func.avg(HomeworkSubmission.final_score).label("avg_hw"),
        )
        .join(Homework, Homework.id == HomeworkSubmission.homework_id)
        .where(
            Homework.course_id == course_id,
            HomeworkSubmission.status == "published",
            HomeworkSubmission.final_score.is_not(None),
        )
        .group_by(HomeworkSubmission.student_id)
    ).all()
    hw_avg_map: dict[int, float] = {
        int(sid): round(float(avg_val), 2) for sid, avg_val in hw_rows if avg_val is not None
    }

    # Best graded score per (student, quiz), then average across quizzes
    best_q_subq = (
        select(
            QuizAttempt.student_id.label("student_id"),
            QuizAttempt.quiz_id.label("quiz_id"),
            func.max(QuizAttempt.total_score).label("best_score"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .where(
            Quiz.course_id == course_id,
            QuizAttempt.status == "graded",
        )
        .group_by(QuizAttempt.student_id, QuizAttempt.quiz_id)
        .subquery()
    )
    qz_rows = db.execute(
        select(
            best_q_subq.c.student_id,
            func.avg(best_q_subq.c.best_score).label("avg_qz"),
        ).group_by(best_q_subq.c.student_id)
    ).all()
    qz_avg_map: dict[int, float] = {
        int(sid): round(float(avg_val), 2) for sid, avg_val in qz_rows if avg_val is not None
    }

    has_hw = len(hw_avg_map) > 0
    has_qz = len(qz_avg_map) > 0

    eff_hw = homework_weight
    eff_qz = quiz_weight
    if has_hw and not has_qz:
        eff_hw, eff_qz = 1.0, 0.0
    elif not has_hw and has_qz:
        eff_hw, eff_qz = 0.0, 1.0

    enrollments = list(
        db.scalars(
            select(CourseEnrollment).where(
                CourseEnrollment.course_id == course_id,
                CourseEnrollment.status == "enrolled",
            )
        ).all()
    )
    now = datetime.now()
    for ce in enrollments:
        if not has_hw and not has_qz:
            continue
        s_hw = hw_avg_map.get(ce.student_id)
        s_qz = qz_avg_map.get(ce.student_id)
        if s_hw is None and s_qz is None:
            ce.final_score = None
        else:
            val = round((s_hw or 0.0) * eff_hw + (s_qz or 0.0) * eff_qz, 2)
            ce.final_score = Decimal(f"{val:.2f}")
            ce.updated_at = now

    db.flush()
    return eff_hw, eff_qz


def get_student_course_grades(db: Session, course: Course, student: User) -> dict[str, Any]:
    eff_hw, eff_qz = recalc_course_final_scores(db, course.id)
    db.commit()

    enrollment = db.scalar(
        select(CourseEnrollment).where(
            CourseEnrollment.course_id == course.id,
            CourseEnrollment.student_id == student.id,
            CourseEnrollment.status == "enrolled",
        )
    )

    # Homework details
    hws = list(
        db.scalars(
            select(Homework)
            .where(Homework.course_id == course.id)
            .order_by(Homework.deadline_at.asc(), Homework.id.asc())
        ).all()
    )
    subs = {
        s.homework_id: s
        for s in db.scalars(
            select(HomeworkSubmission)
            .join(Homework, Homework.id == HomeworkSubmission.homework_id)
            .where(
                Homework.course_id == course.id,
                HomeworkSubmission.student_id == student.id,
            )
        ).all()
    }
    kp_map = {
        kp.id: kp.name
        for kp in db.scalars(
            select(KnowledgePoint).where(KnowledgePoint.course_id == course.id)
        ).all()
    }

    hw_items: list[dict[str, Any]] = []
    published_hw_scores: list[float] = []
    for hw in hws:
        sub = subs.get(hw.id)
        is_pub = sub is not None and sub.status == "published"
        score_val = float(sub.final_score) if (is_pub and sub.final_score is not None) else None
        if score_val is not None:
            published_hw_scores.append(score_val)
        hw_items.append(
            {
                "homework_id": hw.id,
                "title": hw.title,
                "knowledge_point_name": kp_map.get(hw.knowledge_point_id) if hw.knowledge_point_id else None,
                "max_score": float(hw.max_score),
                "deadline_at": hw.deadline_at,
                "status": sub.status if sub else "unsubmitted",
                "final_score": score_val,
                "teacher_comment": sub.teacher_comment if is_pub else None,
                "submitted_at": sub.submitted_at if sub else None,
                "published_at": sub.published_at if is_pub else None,
            }
        )

    # Quiz details
    quizzes = list(
        db.scalars(
            select(Quiz)
            .where(Quiz.course_id == course.id, Quiz.status != "draft")
            .order_by(Quiz.start_at.asc(), Quiz.id.asc())
        ).all()
    )
    quiz_ids = [q.id for q in quizzes]
    attempts_by_quiz: dict[int, list[QuizAttempt]] = {qid: [] for qid in quiz_ids}
    if quiz_ids:
        for att in db.scalars(
            select(QuizAttempt)
            .where(
                QuizAttempt.quiz_id.in_(quiz_ids),
                QuizAttempt.student_id == student.id,
            )
            .order_by(QuizAttempt.attempt_no.desc())
        ).all():
            attempts_by_quiz[att.quiz_id].append(att)

    quiz_items: list[dict[str, Any]] = []
    graded_quiz_best_scores: list[float] = []
    for q in quizzes:
        atts = attempts_by_quiz.get(q.id, [])
        graded_atts = [a for a in atts if a.status == "graded"]
        best_att = max(graded_atts, key=lambda x: float(x.total_score)) if graded_atts else (atts[0] if atts else None)
        best_score = float(best_att.total_score) if (best_att and best_att.status == "graded") else None
        if best_score is not None:
            graded_quiz_best_scores.append(best_score)
        quiz_items.append(
            {
                "quiz_id": q.id,
                "title": q.title,
                "total_score": float(q.total_score),
                "attempt_count": len(atts),
                "max_attempts": q.max_attempts,
                "status": best_att.status if best_att else "not_started",
                "objective_score": float(best_att.objective_score) if best_att else None,
                "subjective_score": float(best_att.subjective_score) if best_att else None,
                "best_score": best_score,
                "latest_attempt_id": atts[0].id if atts else None,
                "submitted_at": best_att.submitted_at if best_att else None,
            }
        )

    # Wrong questions for this course
    wq_rows = db.execute(
        select(WrongQuestion, Question, KnowledgePoint, Chapter)
        .join(Question, Question.id == WrongQuestion.question_id)
        .join(KnowledgePoint, KnowledgePoint.id == WrongQuestion.knowledge_point_id)
        .join(Chapter, Chapter.id == KnowledgePoint.chapter_id)
        .where(
            WrongQuestion.student_id == student.id,
            WrongQuestion.course_id == course.id,
        )
        .order_by(WrongQuestion.is_mastered.asc(), WrongQuestion.wrong_count.desc(), WrongQuestion.last_wrong_at.desc())
    ).all()
    wrong_questions = [
        {
            "id": wq.id,
            "question_id": q.id,
            "question_type": q.question_type,
            "difficulty": q.difficulty,
            "stem": q.stem,
            "options_json": q.options_json,
            "answer_json": q.answer_json,
            "analysis": q.analysis,
            "last_wrong_answer_json": wq.last_wrong_answer_json,
            "knowledge_point_id": kp.id,
            "knowledge_point_name": kp.name,
            "chapter_id": ch.id,
            "chapter_title": ch.title,
            "wrong_count": wq.wrong_count,
            "is_mastered": wq.is_mastered,
            "last_wrong_at": wq.last_wrong_at,
        }
        for wq, q, kp, ch in wq_rows
    ]

    avg_hw = round(sum(published_hw_scores) / len(published_hw_scores), 2) if published_hw_scores else None
    avg_qz = round(sum(graded_quiz_best_scores) / len(graded_quiz_best_scores), 2) if graded_quiz_best_scores else None

    return {
        "course_id": course.id,
        "course_title": course.title,
        "published_homework_count": len(published_hw_scores),
        "avg_homework_score": avg_hw,
        "graded_quiz_count": len(graded_quiz_best_scores),
        "avg_quiz_score": avg_qz,
        "final_score": float(enrollment.final_score) if (enrollment and enrollment.final_score is not None) else None,
        "effective_hw_weight": eff_hw,
        "effective_quiz_weight": eff_qz,
        "homework_items": hw_items,
        "quiz_items": quiz_items,
        "wrong_questions": wrong_questions,
    }


def get_teacher_course_grade_stats(
    db: Session,
    course: Course,
    class_id: int | None = None,
) -> dict[str, Any]:
    eff_hw, eff_qz = recalc_course_final_scores(db, course.id)
    db.commit()

    # Enrolled students with class & major info
    stu_stmt = (
        select(CourseEnrollment, Student, User, Classroom, Major)
        .join(Student, Student.user_id == CourseEnrollment.student_id)
        .join(User, User.id == Student.user_id)
        .join(Classroom, Classroom.id == Student.class_id)
        .join(Major, Major.id == Classroom.major_id)
        .where(
            CourseEnrollment.course_id == course.id,
            CourseEnrollment.status == "enrolled",
        )
        .order_by(Classroom.id.asc(), Student.student_no.asc())
    )
    all_rows = db.execute(stu_stmt).all()

    # Pre-compute hw & quiz avg per student
    hw_avg_map: dict[int, tuple[int, float]] = {}
    for sid, cnt, avg_val in db.execute(
        select(
            HomeworkSubmission.student_id,
            func.count(HomeworkSubmission.id),
            func.avg(HomeworkSubmission.final_score),
        )
        .join(Homework, Homework.id == HomeworkSubmission.homework_id)
        .where(
            Homework.course_id == course.id,
            HomeworkSubmission.status == "published",
            HomeworkSubmission.final_score.is_not(None),
        )
        .group_by(HomeworkSubmission.student_id)
    ).all():
        hw_avg_map[int(sid)] = (int(cnt), round(float(avg_val), 2))

    best_q_subq = (
        select(
            QuizAttempt.student_id.label("student_id"),
            QuizAttempt.quiz_id.label("quiz_id"),
            func.max(QuizAttempt.total_score).label("best_score"),
        )
        .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
        .where(Quiz.course_id == course.id, QuizAttempt.status == "graded")
        .group_by(QuizAttempt.student_id, QuizAttempt.quiz_id)
        .subquery()
    )
    qz_avg_map: dict[int, tuple[int, float]] = {}
    for sid, cnt, avg_val in db.execute(
        select(
            best_q_subq.c.student_id,
            func.count(best_q_subq.c.quiz_id),
            func.avg(best_q_subq.c.best_score),
        ).group_by(best_q_subq.c.student_id)
    ).all():
        qz_avg_map[int(sid)] = (int(cnt), round(float(avg_val), 2))

    # Build class summaries across ALL enrolled classes
    class_buckets: dict[int, dict[str, Any]] = {}
    all_student_records: list[dict[str, Any]] = []
    for ce, stu, usr, cls, maj in all_rows:
        hw_cnt, hw_avg = hw_avg_map.get(stu.user_id, (0, None))  # type: ignore[assignment]
        qz_cnt, qz_avg = qz_avg_map.get(stu.user_id, (0, None))  # type: ignore[assignment]
        final_val = float(ce.final_score) if ce.final_score is not None else None
        rec = {
            "student_id": stu.user_id,
            "student_no": stu.student_no,
            "real_name": usr.real_name,
            "major_id": maj.id,
            "major_name": maj.name,
            "class_id": cls.id,
            "class_name": cls.name,
            "published_homework_count": hw_cnt,
            "avg_homework_score": hw_avg,
            "graded_quiz_count": qz_cnt,
            "avg_quiz_score": qz_avg,
            "final_score": final_val,
        }
        all_student_records.append(rec)

        bucket = class_buckets.setdefault(
            cls.id,
            {
                "class_id": cls.id,
                "class_name": cls.name,
                "major_id": maj.id,
                "major_name": maj.name,
                "student_count": 0,
                "scores": [],
            },
        )
        bucket["student_count"] += 1
        if final_val is not None:
            bucket["scores"].append(final_val)

    class_stats: list[dict[str, Any]] = []
    for b in class_buckets.values():
        scores: list[float] = b["scores"]
        graded_cnt = len(scores)
        class_stats.append(
            {
                "class_id": b["class_id"],
                "class_name": b["class_name"],
                "major_id": b["major_id"],
                "major_name": b["major_name"],
                "student_count": b["student_count"],
                "graded_count": graded_cnt,
                "avg_score": round(sum(scores) / graded_cnt, 2) if graded_cnt else None,
                "max_score": round(max(scores), 2) if graded_cnt else None,
                "min_score": round(min(scores), 2) if graded_cnt else None,
                "pass_rate": round(sum(1 for x in scores if x >= 60) * 100.0 / graded_cnt, 1) if graded_cnt else 0.0,
                "excellent_rate": round(sum(1 for x in scores if x >= 85) * 100.0 / graded_cnt, 1) if graded_cnt else 0.0,
            }
        )

    filtered_students = (
        [r for r in all_student_records if r["class_id"] == class_id]
        if class_id is not None
        else all_student_records
    )
    filtered_scores = [r["final_score"] for r in filtered_students if r["final_score"] is not None]
    graded_total = len(filtered_scores)

    # Score distribution buckets
    dist_counts = [0, 0, 0, 0, 0]
    for s in filtered_scores:
        if s < 60:
            dist_counts[0] += 1
        elif s < 70:
            dist_counts[1] += 1
        elif s < 80:
            dist_counts[2] += 1
        elif s < 90:
            dist_counts[3] += 1
        else:
            dist_counts[4] += 1

    score_distribution = [
        {"label": "60分以下", "count": dist_counts[0]},
        {"label": "60-69分", "count": dist_counts[1]},
        {"label": "70-79分", "count": dist_counts[2]},
        {"label": "80-89分", "count": dist_counts[3]},
        {"label": "90-100分", "count": dist_counts[4]},
    ]

    # Knowledge point mastery rate based on graded quiz answers (+ filtered students)
    filtered_student_ids = {r["student_id"] for r in filtered_students}
    kp_stats: list[dict[str, Any]] = []
    if filtered_student_ids:
        ans_rows = db.execute(
            select(
                KnowledgePoint.id,
                KnowledgePoint.name,
                QuizAnswer.score,
                QuizQuestion.score.label("full_score"),
            )
            .join(QuizAttempt, QuizAttempt.id == QuizAnswer.attempt_id)
            .join(Quiz, Quiz.id == QuizAttempt.quiz_id)
            .join(Question, Question.id == QuizAnswer.question_id)
            .join(KnowledgePoint, KnowledgePoint.id == Question.knowledge_point_id)
            .join(
                QuizQuestion,
                (QuizQuestion.quiz_id == Quiz.id) & (QuizQuestion.question_id == Question.id),
            )
            .where(
                Quiz.course_id == course.id,
                QuizAttempt.status == "graded",
                QuizAttempt.student_id.in_(filtered_student_ids),
            )
        ).all()
        kp_acc: dict[int, dict[str, Any]] = {}
        for kp_id, kp_name, got_s, full_s in ans_rows:
            if not full_s or float(full_s) <= 0:
                continue
            item = kp_acc.setdefault(
                int(kp_id),
                {"knowledge_point_id": int(kp_id), "knowledge_point_name": kp_name, "earned": 0.0, "possible": 0.0, "samples": 0},
            )
            item["earned"] += float(got_s or 0)
            item["possible"] += float(full_s)
            item["samples"] += 1
        for v in kp_acc.values():
            rate = round(v["earned"] * 100.0 / v["possible"], 1) if v["possible"] > 0 else 0.0
            kp_stats.append(
                {
                    "knowledge_point_id": v["knowledge_point_id"],
                    "knowledge_point_name": v["knowledge_point_name"],
                    "score_rate": rate,
                    "sample_count": v["samples"],
                }
            )
        kp_stats.sort(key=lambda x: x["score_rate"])

    summary = {
        "student_count": len(filtered_students),
        "graded_count": graded_total,
        "avg_score": round(sum(filtered_scores) / graded_total, 2) if graded_total else None,
        "max_score": round(max(filtered_scores), 2) if graded_total else None,
        "min_score": round(min(filtered_scores), 2) if graded_total else None,
        "pass_rate": round(sum(1 for x in filtered_scores if x >= 60) * 100.0 / graded_total, 1) if graded_total else 0.0,
        "excellent_rate": round(sum(1 for x in filtered_scores if x >= 85) * 100.0 / graded_total, 1) if graded_total else 0.0,
        "effective_hw_weight": eff_hw,
        "effective_quiz_weight": eff_qz,
    }

    return {
        "course_id": course.id,
        "course_title": course.title,
        "summary": summary,
        "class_stats": class_stats,
        "score_distribution": score_distribution,
        "knowledge_point_stats": kp_stats,
        "students": filtered_students,
    }


def export_course_grades_bytes(
    stats_data: dict[str, Any],
    fmt: str = "csv",
) -> tuple[bytes, str, str]:
    """Return (bytes, content_type, filename) for CSV or XLSX grade export."""
    headers = [
        "学号",
        "姓名",
        "专业",
        "班级",
        "已发布作业数",
        "作业均分",
        "已判分测验数",
        "测验均分",
        "综合成绩",
    ]
    rows = [
        [
            s["student_no"],
            s["real_name"],
            s["major_name"],
            s["class_name"],
            s["published_homework_count"],
            "" if s["avg_homework_score"] is None else s["avg_homework_score"],
            s["graded_quiz_count"],
            "" if s["avg_quiz_score"] is None else s["avg_quiz_score"],
            "" if s["final_score"] is None else s["final_score"],
        ]
        for s in stats_data["students"]
    ]
    course_title = stats_data.get("course_title", "course")
    safe_title = "".join(ch if ch.isalnum() or "\u4e00" <= ch <= "\u9fff" else "_" for ch in course_title)

    if fmt.lower() == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill

        wb = Workbook()
        ws = wb.active
        ws.title = "课程成绩明细"
        ws.append(headers)
        header_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
        for r in rows:
            ws.append(r)
        widths = [12, 12, 22, 14, 14, 12, 14, 12, 12]
        for idx, w in enumerate(widths, start=1):
            col_letter = ws.cell(row=1, column=idx).column_letter
            ws.column_dimensions[col_letter].width = w
        buf = io.BytesIO()
        wb.save(buf)
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{safe_title}_成绩统计.xlsx",
        )

    # Default CSV with UTF-8 BOM for Excel compatibility
    s_buf = io.StringIO()
    writer = csv.writer(s_buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return (
        ("\ufeff" + s_buf.getvalue()).encode("utf-8"),
        "text/csv; charset=utf-8",
        f"{safe_title}_成绩统计.csv",
    )
