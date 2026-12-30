from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.models.course import Chapter
from app.models.discussion import DiscussionReply, DiscussionTopic
from app.models.user import User
from app.schemas.discussion import ReplyCreate, TopicCreate, TopicUpdate


def _is_mysql_dialect(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and bind.dialect.name == "mysql"


def _sync_reply_count_if_needed(db: Session, topic: DiscussionTopic) -> None:
    """Mirror trg_discussion_replies_after_insert/delete on non-MySQL (SQLite tests)."""
    if _is_mysql_dialect(db):
        db.refresh(topic)
        return
    cnt = int(
        db.scalar(
            select(func.count(DiscussionReply.id)).where(DiscussionReply.topic_id == topic.id)
        )
        or 0
    )
    topic.reply_count = cnt
    topic.updated_at = datetime.now()
    db.flush()


class DiscussionService:
    @staticmethod
    def list_topics(
        db: Session,
        course_id: int,
        user: User,
        chapter_id: int | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=False)
        stmt = select(DiscussionTopic).where(DiscussionTopic.course_id == course_id)
        if chapter_id is not None:
            stmt = stmt.where(DiscussionTopic.chapter_id == chapter_id)
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            stmt = stmt.where(
                (DiscussionTopic.title.ilike(kw)) | (DiscussionTopic.content.ilike(kw))
            )

        total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        topics = list(
            db.scalars(
                stmt.order_by(
                    DiscussionTopic.is_pinned.desc(),
                    DiscussionTopic.updated_at.desc(),
                    DiscussionTopic.id.desc(),
                )
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        author_ids = list({t.author_id for t in topics})
        user_map = (
            {u.id: u for u in db.scalars(select(User).where(User.id.in_(author_ids))).all()}
            if author_ids
            else {}
        )
        ch_map = {
            c.id: c.title
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }

        items = []
        for t in topics:
            author = user_map.get(t.author_id)
            items.append(
                {
                    "id": t.id,
                    "course_id": t.course_id,
                    "chapter_id": t.chapter_id,
                    "chapter_title": ch_map.get(t.chapter_id) if t.chapter_id else None,
                    "author_id": t.author_id,
                    "author_name": author.real_name if author else "未知用户",
                    "author_username": author.username if author else "",
                    "author_role": author.role if author else "student",
                    "title": t.title,
                    "content": t.content,
                    "is_pinned": t.is_pinned,
                    "reply_count": t.reply_count,
                    "created_at": t.created_at,
                    "updated_at": t.updated_at,
                }
            )
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    @staticmethod
    def create_topic(
        db: Session,
        course_id: int,
        payload: TopicCreate,
        user: User,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=False)
        if payload.chapter_id is not None:
            ch = db.get(Chapter, payload.chapter_id)
            if ch is None or ch.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")

        topic = DiscussionTopic(
            course_id=course_id,
            chapter_id=payload.chapter_id,
            author_id=user.id,
            title=payload.title,
            content=payload.content,
            is_pinned=False,
            reply_count=0,
        )
        db.add(topic)
        db.commit()
        db.refresh(topic)
        return DiscussionService.get_topic_detail(db, topic.id, user)

    @staticmethod
    def get_topic_detail(db: Session, topic_id: int, user: User) -> dict[str, Any]:
        topic = db.get(DiscussionTopic, topic_id)
        if topic is None:
            raise AppException(ErrorCode.NOT_FOUND, "讨论主题不存在")
        verify_course_access(db, user, topic.course_id, require_manage=False)

        ch = db.get(Chapter, topic.chapter_id) if topic.chapter_id else None
        replies = list(
            db.scalars(
                select(DiscussionReply)
                .where(DiscussionReply.topic_id == topic.id)
                .order_by(DiscussionReply.created_at.asc(), DiscussionReply.id.asc())
            ).all()
        )
        user_ids = list({topic.author_id, *(r.author_id for r in replies)})
        user_map = {
            u.id: u for u in db.scalars(select(User).where(User.id.in_(user_ids))).all()
        }
        reply_map = {r.id: r for r in replies}

        reply_nodes: dict[int, dict[str, Any]] = {}
        flat_replies: list[dict[str, Any]] = []
        for r in replies:
            author = user_map.get(r.author_id)
            parent_r = reply_map.get(r.parent_reply_id) if r.parent_reply_id else None
            parent_author = user_map.get(parent_r.author_id) if parent_r else None
            node = {
                "id": r.id,
                "topic_id": r.topic_id,
                "parent_reply_id": r.parent_reply_id,
                "parent_author_name": parent_author.real_name if parent_author else None,
                "author_id": r.author_id,
                "author_name": author.real_name if author else "未知用户",
                "author_username": author.username if author else "",
                "author_role": author.role if author else "student",
                "content": r.content,
                "created_at": r.created_at,
                "children": [],
            }
            reply_nodes[r.id] = node
            flat_replies.append(node)

        tree_replies: list[dict[str, Any]] = []
        for r in replies:
            node = reply_nodes[r.id]
            if r.parent_reply_id and r.parent_reply_id in reply_nodes:
                reply_nodes[r.parent_reply_id]["children"].append(node)
            else:
                tree_replies.append(node)

        def _compute_descendant_count(node: dict[str, Any]) -> int:
            total = 0
            for child in node["children"]:
                total += 1 + _compute_descendant_count(child)
            node["descendant_count"] = total
            return total

        for root_node in tree_replies:
            _compute_descendant_count(root_node)

        t_author = user_map.get(topic.author_id)
        return {
            "id": topic.id,
            "course_id": topic.course_id,
            "chapter_id": topic.chapter_id,
            "chapter_title": ch.title if ch else None,
            "author_id": topic.author_id,
            "author_name": t_author.real_name if t_author else "未知用户",
            "author_username": t_author.username if t_author else "",
            "author_role": t_author.role if t_author else "student",
            "title": topic.title,
            "content": topic.content,
            "is_pinned": topic.is_pinned,
            "reply_count": topic.reply_count,
            "created_at": topic.created_at,
            "updated_at": topic.updated_at,
            "replies": tree_replies,
        }

    @staticmethod
    def update_topic(
        db: Session,
        topic_id: int,
        payload: TopicUpdate,
        user: User,
    ) -> dict[str, Any]:
        topic = db.get(DiscussionTopic, topic_id)
        if topic is None:
            raise AppException(ErrorCode.NOT_FOUND, "讨论主题不存在")
        verify_course_access(db, user, topic.course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")
        if not is_manager:
            raise AppException(ErrorCode.FORBIDDEN, "仅任课教师有权修改或置顶讨论主题")

        data = payload.model_dump(exclude_unset=True)
        if "chapter_id" in data and data["chapter_id"] is not None:
            ch = db.get(Chapter, data["chapter_id"])
            if ch is None or ch.course_id != topic.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
            topic.chapter_id = data["chapter_id"]
        elif "chapter_id" in data and data["chapter_id"] is None:
            topic.chapter_id = None

        if "title" in data and data["title"] is not None:
            topic.title = data["title"].strip()
        if "content" in data and data["content"] is not None:
            topic.content = data["content"].strip()
        if "is_pinned" in data and data["is_pinned"] is not None:
            topic.is_pinned = bool(data["is_pinned"])
        topic.updated_at = datetime.now()

        db.commit()
        return DiscussionService.get_topic_detail(db, topic.id, user)

    @staticmethod
    def delete_topic(db: Session, topic_id: int, user: User) -> None:
        topic = db.get(DiscussionTopic, topic_id)
        if topic is None:
            raise AppException(ErrorCode.NOT_FOUND, "讨论主题不存在")
        verify_course_access(db, user, topic.course_id, require_manage=True)
        db.delete(topic)
        db.commit()

    @staticmethod
    def create_reply(
        db: Session,
        topic_id: int,
        payload: ReplyCreate,
        user: User,
    ) -> dict[str, Any]:
        topic = db.get(DiscussionTopic, topic_id)
        if topic is None:
            raise AppException(ErrorCode.NOT_FOUND, "讨论主题不存在")
        verify_course_access(db, user, topic.course_id, require_manage=False)

        if payload.parent_reply_id is not None:
            parent = db.get(DiscussionReply, payload.parent_reply_id)
            if parent is None or parent.topic_id != topic.id:
                raise AppException(ErrorCode.PARAM_INVALID, "引用的父回复不存在或不属于当前主题")

        reply = DiscussionReply(
            topic_id=topic.id,
            parent_reply_id=payload.parent_reply_id,
            author_id=user.id,
            content=payload.content,
        )
        db.add(reply)
        db.flush()
        _sync_reply_count_if_needed(db, topic)
        db.commit()
        return DiscussionService.get_topic_detail(db, topic.id, user)

    @staticmethod
    def delete_reply(db: Session, reply_id: int, user: User) -> None:
        reply = db.get(DiscussionReply, reply_id)
        if reply is None:
            raise AppException(ErrorCode.NOT_FOUND, "回复记录不存在")
        topic = db.get(DiscussionTopic, reply.topic_id)
        if topic is None:
            raise AppException(ErrorCode.NOT_FOUND, "所属主题不存在")
        verify_course_access(db, user, topic.course_id, require_manage=False)
        is_manager = user.role in ("teacher", "admin")
        if not is_manager and reply.author_id != user.id:
            raise AppException(ErrorCode.FORBIDDEN, "仅任课教师或回复作者本人有权删除该回复")

        db.delete(reply)
        db.flush()
        _sync_reply_count_if_needed(db, topic)
        db.commit()
