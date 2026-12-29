from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.common import ok
from app.schemas.course import (
    BatchEnrollRequest,
    CourseCreate,
    CourseTeachersUpdateRequest,
    CourseUpdate,
    EnrollmentReviewRequest,
)
from app.schemas.user import UserCreate, UserUpdate
from app.services.course_service import CourseService
from app.services.user_service import UserService
from app.storage.database import get_db

router = APIRouter(prefix="/admin", tags=["管理员教务管理"])


@router.get("/users")
def list_users(
    role: str | None = Query(default=None),
    major: str | None = Query(default=None),
    class_name: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(
        UserService.list_users(
            db,
            role=role,
            major=major,
            class_name=class_name,
            keyword=keyword,
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/users")
def create_user(
    req: UserCreate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(UserService.create_user(db, req).model_dump())


@router.put("/users/{user_id}")
def update_user(
    user_id: int,
    req: UserUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(UserService.update_user(db, user_id, req).model_dump())


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(UserService.delete_user(db, current_user, user_id))


@router.get("/courses")
def list_courses(
    status: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(
        CourseService.list_admin_courses(
            db, status=status, keyword=keyword, page=page, page_size=page_size
        )
    )


@router.post("/courses")
def create_course(
    req: CourseCreate,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.create_course(db, current_user, req))


@router.put("/courses/{course_id}")
def update_course(
    course_id: int,
    req: CourseUpdate,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.update_course(db, course_id, req))


@router.delete("/courses/{course_id}")
def delete_course(
    course_id: int,
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.delete_course(db, course_id))


@router.put("/courses/{course_id}/teachers")
def update_course_teachers(
    course_id: int,
    req: CourseTeachersUpdateRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.update_course_teachers(db, current_user, course_id, req))


@router.get("/courses/{course_id}/enrollments")
def list_course_enrollments(
    course_id: int,
    status: str | None = Query(default=None),
    class_name: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(
        CourseService.list_course_enrollments(
            db,
            course_id,
            status=status,
            class_name=class_name,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/courses/{course_id}/enrollments")
def batch_enroll_students(
    course_id: int,
    req: BatchEnrollRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.batch_enroll_students(db, current_user, course_id, req))


@router.put("/enrollments/{enrollment_id}")
def review_enrollment(
    enrollment_id: int,
    req: EnrollmentReviewRequest,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(CourseService.review_enrollment(db, current_user, enrollment_id, req))
