from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.schemas.common import ok
from app.services.dict_service import DictService
from app.storage.database import get_db

router = APIRouter(prefix="/dict", tags=["教务基础字典"])


@router.get("/majors-tree")
def get_majors_tree(db: Session = Depends(get_db)):
    return ok(DictService.get_majors_tree(db).model_dump())


@router.get("/classes")
def list_classes(
    major_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    items = [c.model_dump() for c in DictService.list_classes(db, major_id=major_id)]
    return ok({"items": items})
