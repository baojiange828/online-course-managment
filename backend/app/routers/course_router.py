from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ok
from app.schemas.course import (
    ChapterCreate,
    ChapterUpdate,
    EnrollmentReviewRequest,
    KnowledgePointCreate,
    KnowledgePointUpdate,
)
from app.services.course_service import CourseService
from app.storage.database import get_db

router = APIRouter(tags=["课程章节与知识点"])


@router.get("/courses/my")
def list_my_courses(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(CourseService.list_my_courses(db, current_user, page=page, page_size=page_size))


@router.get("/courses/{course_id}")
def get_course_detail(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(CourseService.get_course_detail(db, current_user, course_id))


@router.post("/courses/{course_id}/enroll-request")
def create_enroll_request(
    course_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.request_enrollment(db, current_user, course_id))


@router.get("/courses/{course_id}/enrollments")
def list_teacher_course_enrollments(
    course_id: int,
    status: str | None = Query(default=None),
    class_id: int | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    return ok(
        CourseService.list_teacher_course_enrollments(
            db,
            current_user,
            course_id,
            status=status,
            class_id=class_id,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    )


@router.put("/courses/{course_id}/enrollments/{enrollment_id}")
def review_course_enrollment(
    course_id: int,
    enrollment_id: int,
    req: EnrollmentReviewRequest,
    current_user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    return ok(
        CourseService.review_enrollment_by_teacher(
            db, current_user, course_id, enrollment_id, req
        )
    )


@router.get("/courses/{course_id}/chapters")
def get_course_chapters(
    course_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(CourseService.get_chapter_tree(db, current_user, course_id))


@router.post("/courses/{course_id}/chapters")
def create_chapter(
    course_id: int,
    req: ChapterCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.create_chapter(db, current_user, course_id, req))


@router.put("/chapters/{chapter_id}")
def update_chapter(
    chapter_id: int,
    req: ChapterUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.update_chapter(db, current_user, chapter_id, req))


@router.delete("/chapters/{chapter_id}")
def delete_chapter(
    chapter_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.delete_chapter(db, current_user, chapter_id))


@router.post("/chapters/{chapter_id}/knowledge-points")
def create_knowledge_point(
    chapter_id: int,
    req: KnowledgePointCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.create_knowledge_point(db, current_user, chapter_id, req))


@router.put("/knowledge-points/{kp_id}")
def update_knowledge_point(
    kp_id: int,
    req: KnowledgePointUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.update_knowledge_point(db, current_user, kp_id, req))


@router.delete("/knowledge-points/{kp_id}")
def delete_knowledge_point(
    kp_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.delete_knowledge_point(db, current_user, kp_id))
