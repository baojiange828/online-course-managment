from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ok
from app.schemas.homework import HomeworkCreate, HomeworkGradeRequest, HomeworkUpdate
from app.services.homework_service import HomeworkService
from app.storage.database import get_db

router = APIRouter(tags=["作业与批改"])


@router.get("/homeworks/pending")
def list_pending_homeworks(
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    items = HomeworkService.list_pending_homeworks(db, current_user)
    return ok({"items": [i.model_dump() for i in items], "total": len(items)})


@router.get("/courses/{course_id}/homeworks")
def list_course_homeworks(
    course_id: int,
    chapter_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = HomeworkService.list_course_homeworks(db, course_id, current_user, chapter_id=chapter_id)
    return ok({"items": [i.model_dump() for i in items], "total": len(items)})


@router.post("/courses/{course_id}/homeworks")
def create_homework(
    course_id: int,
    payload: HomeworkCreate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = HomeworkService.create_homework(db, course_id, payload, current_user)
    return ok(item.model_dump(), message="作业布置成功")


@router.get("/homeworks/{homework_id}")
def get_homework_detail(
    homework_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = HomeworkService.get_homework_detail(db, homework_id, current_user)
    return ok(item.model_dump())


@router.put("/homeworks/{homework_id}")
def update_homework(
    homework_id: int,
    payload: HomeworkUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = HomeworkService.update_homework(db, homework_id, payload, current_user)
    return ok(item.model_dump(), message="作业更新成功")


@router.delete("/homeworks/{homework_id}")
def delete_homework(
    homework_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    HomeworkService.delete_homework(db, homework_id, current_user)
    return ok(message="作业已删除")


@router.post("/homeworks/{homework_id}/submissions")
async def submit_homework(
    homework_id: int,
    content_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    sub = await HomeworkService.submit_homework(db, homework_id, current_user, content_text, file)
    return ok(sub.model_dump(), message="作业提交成功")


@router.get("/homeworks/{homework_id}/submissions/my")
def get_my_submission(
    homework_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    sub = HomeworkService.get_my_submission(db, homework_id, current_user)
    return ok(sub.model_dump() if sub else None)


@router.get("/homeworks/{homework_id}/submissions")
def list_homework_submissions(
    homework_id: int,
    class_id: int | None = Query(default=None),
    class_name: str | None = Query(default=None),
    status: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = HomeworkService.list_homework_submissions(
        db,
        homework_id,
        current_user,
        class_id=class_id,
        class_name=class_name,
        status=status,
        keyword=keyword,
    )
    return ok(
        {
            "homework": data["homework"].model_dump(),
            "classes": data["classes"],
            "items": [i.model_dump() for i in data["items"]],
            "total": data["total"],
        }
    )


@router.get("/homeworks/{homework_id}/submissions/export")
def export_homework_submissions_zip(
    homework_id: int,
    class_id: int | None = Query(default=None),
    class_name: str | None = Query(default=None),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    zip_bytes, filename = HomeworkService.build_submissions_zip(
        db, homework_id, current_user, class_id=class_id, class_name=class_name
    )
    encoded = quote(filename)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )


@router.get("/submissions/{submission_id}/attachment")
def download_submission_attachment(
    submission_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    disk_path, display_name = HomeworkService.get_submission_attachment_path(
        db, submission_id, current_user
    )
    encoded = quote(display_name)
    return FileResponse(
        path=str(disk_path),
        filename=display_name,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded}"},
    )


@router.put("/submissions/{submission_id}/grade")
def grade_submission(
    submission_id: int,
    payload: HomeworkGradeRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    item = HomeworkService.grade_submission(db, submission_id, payload, current_user)
    msg = "成绩已发布" if payload.action == "publish" else "评分草稿已保存"
    return ok(item.model_dump(), message=msg)
