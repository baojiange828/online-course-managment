from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.common import ok
from app.services.overview_service import OverviewService
from app.storage.database import get_db

router = APIRouter(tags=["工作台概览"])


@router.get("/admin/overview")
def admin_overview(
    _: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    return ok(OverviewService.get_admin_overview(db).model_dump())


@router.get("/teacher/overview")
def teacher_overview(
    current_user: User = Depends(require_roles("teacher")),
    db: Session = Depends(get_db),
):
    return ok(OverviewService.get_teacher_overview(db, current_user).model_dump())


@router.get("/student/overview")
def student_overview(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(OverviewService.get_student_overview(db, current_user).model_dump())
