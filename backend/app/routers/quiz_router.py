from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles, verify_course_access
from app.models.user import User
from app.schemas.common import ok
from app.schemas.quiz import (
    QuestionCreate,
    QuestionUpdate,
    QuizAttemptGradeRequest,
    QuizAutoPreviewRequest,
    QuizCreate,
    QuizSubmitRequest,
    QuizUpdate,
)
from app.services.grade_service import (
    export_course_grades_bytes,
    get_student_course_grades,
    get_teacher_course_grade_stats,
)
from app.services.quiz_service import QuizService
from app.storage.database import get_db

router = APIRouter(tags=["题库、测验与成绩统计"])


# ------------------------- Question Bank -------------------------
@router.get("/courses/{course_id}/questions")
def list_questions(
    course_id: int,
    chapter_id: int | None = Query(default=None),
    knowledge_point_id: int | None = Query(default=None),
    question_type: str | None = Query(default=None),
    difficulty: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = QuizService.list_questions(
        db,
        course_id,
        current_user,
        chapter_id=chapter_id,
        knowledge_point_id=knowledge_point_id,
        question_type=question_type,
        difficulty=difficulty,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return ok(data)


@router.post("/courses/{course_id}/questions")
def create_question(
    course_id: int,
    payload: QuestionCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = QuizService.create_question(db, course_id, payload, current_user)
    return ok(item, message="题目创建成功")


@router.put("/questions/{question_id}")
def update_question(
    question_id: int,
    payload: QuestionUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = QuizService.update_question(db, question_id, payload, current_user)
    return ok(item, message="题目更新成功")


@router.delete("/questions/{question_id}")
def delete_question(
    question_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    QuizService.delete_question(db, question_id, current_user)
    return ok(message="题目已删除")


# ------------------------- Quizzes -------------------------
@router.post("/courses/{course_id}/quizzes/auto-preview")
def preview_auto_quiz(
    course_id: int,
    payload: QuizAutoPreviewRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    picked = QuizService.auto_select_questions(db, course_id, payload.auto_rules, current_user)
    total_score = sum(item["score"] for item in picked)
    return ok({"items": picked, "total_score": total_score})


@router.get("/courses/{course_id}/quizzes")
def list_quizzes(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = QuizService.list_quizzes(db, course_id, current_user)
    return ok({"items": items, "total": len(items)})


@router.post("/courses/{course_id}/quizzes")
def create_quiz(
    course_id: int,
    payload: QuizCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = QuizService.create_quiz(db, course_id, payload, current_user)
    return ok(item, message="测验创建成功")


@router.get("/quizzes/{quiz_id}")
def get_quiz_detail(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = QuizService.get_quiz_detail(db, quiz_id, current_user)
    return ok(item)


@router.put("/quizzes/{quiz_id}")
def update_quiz(
    quiz_id: int,
    payload: QuizUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = QuizService.update_quiz(db, quiz_id, payload, current_user)
    return ok(item, message="测验更新成功")


@router.delete("/quizzes/{quiz_id}")
def delete_quiz(
    quiz_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    QuizService.delete_quiz(db, quiz_id, current_user)
    return ok(message="测验已删除")


# ------------------------- Attempts -------------------------
@router.post("/quizzes/{quiz_id}/attempts")
def start_quiz_attempt(
    quiz_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    data = QuizService.start_quiz_attempt(db, quiz_id, current_user)
    return ok(data)


@router.get("/quizzes/{quiz_id}/attempts")
def list_quiz_attempts(
    quiz_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = QuizService.list_quiz_attempts(db, quiz_id, current_user)
    return ok({"items": items, "total": len(items)})


@router.get("/quiz-attempts/{attempt_id}")
def get_attempt_detail(
    attempt_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = QuizService.get_attempt_detail(db, attempt_id, current_user)
    return ok(data)


@router.put("/quiz-attempts/{attempt_id}/draft")
def save_quiz_attempt_draft(
    attempt_id: int,
    payload: QuizSubmitRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    data = QuizService.save_quiz_attempt_draft(db, attempt_id, payload, current_user)
    return ok(data, message="作答草稿已暂存")


@router.post("/quiz-attempts/{attempt_id}/submit")
def submit_quiz_attempt(
    attempt_id: int,
    payload: QuizSubmitRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    data = QuizService.submit_quiz_attempt(db, attempt_id, payload, current_user)
    return ok(data, message="交卷成功")


@router.put("/quiz-attempts/{attempt_id}/grade")
def grade_quiz_attempt(
    attempt_id: int,
    payload: QuizAttemptGradeRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = QuizService.grade_quiz_attempt(db, attempt_id, payload, current_user)
    return ok(data, message="主观题评阅已保存")


# ------------------------- Course Grades & Statistics -------------------------
@router.get("/courses/{course_id}/grades/my")
def get_my_course_grades(
    course_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    course = verify_course_access(db, current_user, course_id, require_manage=False)
    data = get_student_course_grades(db, course, current_user)
    return ok(data)


@router.get("/courses/{course_id}/grades/stats")
def get_course_grade_stats(
    course_id: int,
    class_id: int | None = Query(default=None),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    course = verify_course_access(db, current_user, course_id, require_manage=True)
    data = get_teacher_course_grade_stats(db, course, class_id=class_id)
    return ok(data)


@router.get("/courses/{course_id}/grades/export")
def export_course_grades(
    course_id: int,
    class_id: int | None = Query(default=None),
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    course = verify_course_access(db, current_user, course_id, require_manage=True)
    stats = get_teacher_course_grade_stats(db, course, class_id=class_id)
    raw_bytes, media_type, filename = export_course_grades_bytes(stats, fmt=format)
    encoded = quote(filename)
    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )
