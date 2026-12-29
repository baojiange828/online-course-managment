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

from app.models.base import Base, BigIntType, utc_or_local_now


class Question(Base):
    __tablename__ = "question_bank"
    __table_args__ = (
        Index(
            "idx_question_bank_course_kp",
            "course_id",
            "knowledge_point_id",
            "question_type",
            "difficulty",
        ),
        Index("idx_question_bank_chapter", "chapter_id"),
        Index("idx_question_bank_creator", "created_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False
    )
    knowledge_point_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False
    )
    question_type: Mapped[str] = mapped_column(
        Enum(
            "single_choice",
            "multi_choice",
            "true_false",
            "short_answer",
            name="question_type_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="single_choice",
    )
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    answer_json: Mapped[Any] = mapped_column(JSON, nullable=False)
    analysis: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[str] = mapped_column(
        Enum("easy", "medium", "hard", name="question_difficulty_enum", native_enum=False, length=20),
        nullable=False,
        default="medium",
    )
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


class Quiz(Base):
    __tablename__ = "quizzes"
    __table_args__ = (
        Index("idx_quizzes_course_status_time", "course_id", "status", "start_at", "end_at"),
        Index("idx_quizzes_chapter", "chapter_id"),
        Index("idx_quizzes_creator", "created_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    chapter_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    total_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("100.00")
    )
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        Enum("draft", "published", "closed", name="quiz_status_enum", native_enum=False, length=20),
        nullable=False,
        default="draft",
    )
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


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"
    __table_args__ = (
        UniqueConstraint("quiz_id", "question_id", name="uk_quiz_questions_quiz_q"),
        Index("idx_quiz_questions_quiz_sort", "quiz_id", "sort_order"),
        Index("idx_quiz_questions_q", "question_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False
    )
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("5.00"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"
    __table_args__ = (
        UniqueConstraint("quiz_id", "student_id", "attempt_no", name="uk_quiz_attempts_quiz_stu_no"),
        Index("idx_quiz_attempts_quiz_status", "quiz_id", "status"),
        Index("idx_quiz_attempts_stu_status", "student_id", "status"),
        Index("idx_quiz_attempts_grader", "graded_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    quiz_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("quizzes.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("students.user_id", ondelete="RESTRICT"), nullable=False
    )
    attempt_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        Enum(
            "in_progress",
            "submitted",
            "graded",
            name="quiz_attempt_status_enum",
            native_enum=False,
            length=20,
        ),
        nullable=False,
        default="in_progress",
    )
    objective_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    subjective_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    total_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("0.00")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    graded_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("teachers.user_id", ondelete="SET NULL"), nullable=True
    )
    graded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class QuizAnswer(Base):
    __tablename__ = "quiz_answers"
    __table_args__ = (
        UniqueConstraint("attempt_id", "question_id", name="uk_quiz_answers_attempt_q"),
        Index("idx_quiz_answers_q_correct", "question_id", "is_correct"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("quiz_attempts.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False
    )
    student_answer_json: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    teacher_feedback: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )


class WrongQuestion(Base):
    __tablename__ = "wrong_questions"
    __table_args__ = (
        UniqueConstraint("student_id", "question_id", name="uk_wrong_questions_stu_q"),
        Index(
            "idx_wrong_questions_stu_course_kp",
            "student_id",
            "course_id",
            "is_mastered",
            "knowledge_point_id",
        ),
        Index("idx_wrong_questions_q", "question_id"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("students.user_id", ondelete="RESTRICT"), nullable=False
    )
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    knowledge_point_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("knowledge_points.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("question_bank.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(
        Enum("quiz", "practice", name="wrong_source_type_enum", native_enum=False, length=20),
        nullable=False,
        default="quiz",
    )
    last_wrong_answer_json: Mapped[Any | None] = mapped_column(JSON, nullable=True)
    wrong_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_mastered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_diagnosis: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_wrong_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )
