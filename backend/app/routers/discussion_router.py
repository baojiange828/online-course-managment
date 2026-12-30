from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.schemas.common import ok
from app.schemas.discussion import ReplyCreate, TopicCreate, TopicUpdate
from app.services.discussion_service import DiscussionService
from app.storage.database import get_db

router = APIRouter(tags=["课程主题讨论"])


@router.get("/courses/{course_id}/topics")
def list_topics(
    course_id: int,
    chapter_id: int | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = DiscussionService.list_topics(
        db,
        course_id,
        current_user,
        chapter_id=chapter_id,
        keyword=keyword,
        page=page,
        page_size=page_size,
    )
    return ok(data)


@router.post("/courses/{course_id}/topics")
def create_topic(
    course_id: int,
    payload: TopicCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = DiscussionService.create_topic(db, course_id, payload, current_user)
    return ok(data, message="讨论主题发布成功")


@router.get("/topics/{topic_id}")
def get_topic_detail(
    topic_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = DiscussionService.get_topic_detail(db, topic_id, current_user)
    return ok(data)


@router.put("/topics/{topic_id}")
def update_topic(
    topic_id: int,
    payload: TopicUpdate,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = DiscussionService.update_topic(db, topic_id, payload, current_user)
    return ok(data, message="讨论主题更新成功")


@router.delete("/topics/{topic_id}")
def delete_topic(
    topic_id: int,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    DiscussionService.delete_topic(db, topic_id, current_user)
    return ok(message="讨论主题已删除")


@router.post("/topics/{topic_id}/replies")
def create_reply(
    topic_id: int,
    payload: ReplyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = DiscussionService.create_reply(db, topic_id, payload, current_user)
    return ok(data, message="回复发布成功")


@router.delete("/replies/{reply_id}")
def delete_reply(
    reply_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    DiscussionService.delete_reply(db, reply_id, current_user)
    return ok(message="回复已删除")
