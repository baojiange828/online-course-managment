from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntType, MediumTextType, utc_or_local_now


class DiscussionTopic(Base):
    __tablename__ = "discussion_topics"
    __table_args__ = (
        Index("idx_discussion_topics_course_pin_time", "course_id", "is_pinned", "created_at"),
        Index("idx_discussion_topics_chapter", "chapter_id"),
        Index("idx_discussion_topics_author", "author_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    author_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(MediumTextType, nullable=False)
    is_pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reply_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )


class DiscussionReply(Base):
    __tablename__ = "discussion_replies"
    __table_args__ = (
        Index("idx_discussion_replies_topic_time", "topic_id", "created_at"),
        Index("idx_discussion_replies_parent", "parent_reply_id"),
        Index("idx_discussion_replies_author", "author_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    topic_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("discussion_topics.id", ondelete="CASCADE"), nullable=False
    )
    parent_reply_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("discussion_replies.id", ondelete="CASCADE"), nullable=True
    )
    author_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )
