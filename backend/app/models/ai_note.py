from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntType, MediumTextType, utc_or_local_now


class StudyNote(Base):
    __tablename__ = "study_notes"
    __table_args__ = (
        Index("idx_study_notes_stu_course_ch", "student_id", "course_id", "chapter_id", "updated_at"),
        Index("idx_study_notes_kp", "knowledge_point_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    knowledge_point_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("knowledge_points.id", ondelete="SET NULL"), nullable=True
    )
    source_type: Mapped[str] = mapped_column(
        Enum("manual", "ai_summary", "ai_qa", name="note_source_type_enum", native_enum=False, length=20),
        nullable=False,
        default="manual",
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content_md: Mapped[str] = mapped_column(MediumTextType, nullable=False)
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


class AiChatSession(Base):
    __tablename__ = "ai_chat_sessions"
    __table_args__ = (
        Index(
            "idx_ai_sessions_user_course_time",
            "user_id",
            "course_id",
            "session_type",
            "updated_at",
        ),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    session_type: Mapped[str] = mapped_column(
        Enum(
            "qa",
            "summary",
            "lesson_prep",
            "wrong_diagnosis",
            name="ai_session_type_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="qa",
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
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


class AiChatMessage(Base):
    __tablename__ = "ai_chat_messages"
    __table_args__ = (
        Index("idx_ai_messages_session_time", "session_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("ai_chat_sessions.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(
        Enum("user", "assistant", "system", name="ai_msg_role_enum", native_enum=False, length=20),
        nullable=False,
        default="user",
    )
    content: Mapped[str] = mapped_column(MediumTextType, nullable=False)
    citations_json: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    token_usage: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
