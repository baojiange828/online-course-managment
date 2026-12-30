from fastapi import APIRouter, Depends, File, Form, Header, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai_engine.ai_teaching_service import AiTeachingService
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ok
from app.schemas.resource import ProgressUpdateRequest, ResourceUpdate
from app.services.resource_service import ResourceService
from app.storage.database import get_db

router = APIRouter(tags=["教学资源与学习进度"])


@router.get("/courses/{course_id}/resources")
def list_course_resources(
    course_id: int,
    chapter_id: int | None = Query(default=None),
    knowledge_point_id: int | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(
        ResourceService.list_course_resources(
            db,
            current_user,
            course_id,
            chapter_id=chapter_id,
            knowledge_point_id=knowledge_point_id,
            resource_type=resource_type,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/courses/{course_id}/resources")
async def upload_course_resource(
    course_id: int,
    title: str = Form(...),
    resource_type: str = Form(default="handout"),
    chapter_id: int | None = Form(default=None),
    knowledge_point_id: int | None = Form(default=None),
    transcript_text: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = await ResourceService.upload_resource(
        db,
        current_user,
        course_id,
        title=title,
        resource_type=resource_type,
        chapter_id=chapter_id,
        knowledge_point_id=knowledge_point_id,
        transcript_text=transcript_text,
        upload_file=file,
    )
    return ok(data)


@router.put("/resources/{resource_id}")
def update_resource(
    resource_id: int,
    req: ResourceUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(ResourceService.update_resource(db, current_user, resource_id, req))


@router.delete("/resources/{resource_id}")
def delete_resource(
    resource_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    return ok(ResourceService.delete_resource(db, current_user, resource_id))


@router.get("/resources/{resource_id}/media-token")
def get_media_token(
    resource_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(ResourceService.issue_media_token(db, current_user, resource_id).model_dump())


@router.get("/resources/{resource_id}/preview")
def preview_resource(
    resource_id: int,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    range_header: str | None = Header(default=None, alias="Range"),
    db: Session = Depends(get_db),
):
    res = ResourceService.authorize_media_request(
        db,
        resource_id,
        token_query=token,
        authorization_header=authorization,
    )
    return ResourceService.build_media_response(
        res, range_header=range_header, as_attachment=False
    )


@router.get("/resources/{resource_id}/download")
def download_resource(
    resource_id: int,
    token: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    res = ResourceService.authorize_media_request(
        db,
        resource_id,
        token_query=token,
        authorization_header=authorization,
    )
    return ResourceService.build_media_response(res, range_header=None, as_attachment=True)


@router.post("/resources/{resource_id}/index")
def index_course_resource(
    resource_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    res = AiTeachingService.index_resource(db, current_user, resource_id)
    return ok(res.model_dump(), message=res.message)


@router.put("/resources/{resource_id}/progress")
def update_resource_progress(
    resource_id: int,
    req: ProgressUpdateRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(ResourceService.update_progress(db, current_user, resource_id, req).model_dump())
