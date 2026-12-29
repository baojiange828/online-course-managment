from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntType, MediumTextType, utc_or_local_now


class Chapter(Base):
    __tablename__ = "chapters"
    __table_args__ = (
        Index("idx_chapters_course_sort", "course_id", "sort_order"),
        Index("idx_chapters_parent", "parent_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    parent_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    week_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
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


class KnowledgePoint(Base):
    __tablename__ = "knowledge_points"
    __table_args__ = (
        UniqueConstraint("chapter_id", "name", name="uk_knowledge_points_ch_name"),
        Index("idx_knowledge_points_course", "course_id", "chapter_id", "sort_order"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(
        Enum("easy", "medium", "hard", name="kp_difficulty_enum", native_enum=False, length=20),
        nullable=False,
        default="medium",
    )
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )


class CourseResource(Base):
    __tablename__ = "course_resources"
    __table_args__ = (
        Index("idx_course_resources_course_ch", "course_id", "chapter_id", "resource_type"),
        Index("idx_course_resources_kp", "knowledge_point_id"),
        Index("idx_course_resources_vector", "course_id", "vector_status"),
        Index("idx_course_resources_uploader", "uploaded_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=True
    )
    knowledge_point_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("knowledge_points.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    resource_type: Mapped[str] = mapped_column(
        Enum(
            "syllabus",
            "handout",
            "slide",
            "audio",
            "video",
            "other",
            name="resource_type_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="handout",
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    mime_type: Mapped[str] = mapped_column(
        String(100), nullable=False, default="application/octet-stream"
    )
    transcript_text: Mapped[str | None] = mapped_column(MediumTextType, nullable=True)
    vector_status: Mapped[str] = mapped_column(
        Enum(
            "pending",
            "indexed",
            "failed",
            "not_applicable",
            name="vector_status_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="pending",
    )
    uploaded_by: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("teachers.user_id"), nullable=False
    )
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


class StudentResourceProgress(Base):
    __tablename__ = "student_resource_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "resource_id", name="uk_srp_stu_res"),
        Index("idx_srp_stu_course", "student_id", "course_id", "is_completed"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("students.user_id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    resource_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("course_resources.id", ondelete="CASCADE"), nullable=False
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_position_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )
