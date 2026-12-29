from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.common import ok
from app.services.recommend_service import RecommendService
from app.storage.database import get_db

router = APIRouter(prefix="/recommendations", tags=["个性化课程推荐"])


@router.get("/courses")
def recommend_courses(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(RecommendService.recommend_courses(db, current_user).model_dump())
