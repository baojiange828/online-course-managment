from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, BigIntType, MediumTextType, utc_or_local_now


class Homework(Base):
    __tablename__ = "homeworks"
    __table_args__ = (
        Index("idx_homeworks_course_deadline", "course_id", "deadline_at"),
        Index("idx_homeworks_chapter", "chapter_id"),
        Index("idx_homeworks_kp", "knowledge_point_id"),
        Index("idx_homeworks_creator", "created_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    knowledge_point_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("knowledge_points.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(MediumTextType, nullable=False)
    reference_answer: Mapped[str | None] = mapped_column(MediumTextType, nullable=True)
    grading_rubric: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("100.00")
    )
    allow_attachment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deadline_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_by: Mapped[int] = mapped_column(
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


class HomeworkSubmission(Base):
    __tablename__ = "homework_submissions"
    __table_args__ = (
        UniqueConstraint("homework_id", "student_id", name="uk_homework_submissions_hw_stu"),
        Index("idx_homework_submissions_hw_status", "homework_id", "status"),
        Index("idx_homework_submissions_stu", "student_id", "status"),
        Index("idx_homework_submissions_grader", "graded_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    homework_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("homeworks.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("students.user_id", ondelete="RESTRICT"), nullable=False
    )
    content_text: Mapped[str | None] = mapped_column(MediumTextType, nullable=True)
    attachment_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    attachment_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(MediumTextType, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(
            "submitted",
            "ai_grading",
            "ai_draft",
            "published",
            name="submission_status_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="submitted",
    )
    final_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    teacher_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    graded_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("teachers.user_id", ondelete="SET NULL"), nullable=True
    )
    submit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )


class AiGradingRecord(Base):
    __tablename__ = "ai_grading_records"
    __table_args__ = (
        Index("idx_ai_grading_sub_status", "submission_id", "review_status"),
        Index("idx_ai_grading_reviewer", "reviewed_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("homework_submissions.id", ondelete="CASCADE"), nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(80), nullable=False)
    suggested_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    deduction_details: Mapped[Any] = mapped_column(JSON, nullable=False)
    suggested_comment: Mapped[str] = mapped_column(Text, nullable=False)
    review_status: Mapped[str] = mapped_column(
        Enum(
            "pending_review",
            "approved",
            "modified",
            "rejected",
            name="review_status_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="pending_review",
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("teachers.user_id", ondelete="SET NULL"), nullable=True
    )
    reviewed_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
