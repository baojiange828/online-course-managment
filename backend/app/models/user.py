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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, BigIntType, MediumTextType, utc_or_local_now


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_users_role_major_class", "role", "major", "class_name"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    real_name: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("admin", "teacher", "student", name="user_role_enum", native_enum=False, length=20),
        nullable=False,
        default="student",
    )
    user_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    major: Mapped[str | None] = mapped_column(String(100), nullable=True)
    class_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    email: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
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


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        Index("idx_courses_status_title", "status", "title"),
        Index("idx_courses_created_by", "created_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    syllabus_content: Mapped[str | None] = mapped_column(MediumTextType, nullable=True)
    target_majors: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
    prerequisite_ids: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    credit: Mapped[Decimal] = mapped_column(Numeric(3, 1), nullable=False, default=Decimal("2.0"))
    total_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=32)
    status: Mapped[str] = mapped_column(
        Enum("draft", "published", "archived", name="course_status_enum", native_enum=False, length=20),
        nullable=False,
        default="published",
    )
    created_by: Mapped[int] = mapped_column(BigIntType, ForeignKey("users.id"), nullable=False)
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

    teacher_links: Mapped[list["CourseTeacher"]] = relationship(
        "CourseTeacher", back_populates="course", cascade="all, delete-orphan"
    )
    enrollments: Mapped[list["CourseEnrollment"]] = relationship(
        "CourseEnrollment", back_populates="course", cascade="all, delete-orphan"
    )


class CourseTeacher(Base):
    __tablename__ = "course_teachers"
    __table_args__ = (
        UniqueConstraint("course_id", "teacher_id", name="uk_course_teachers_course_teacher"),
        Index("idx_course_teachers_teacher", "teacher_id"),
        Index("idx_course_teachers_assigned_by", "assigned_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    teacher_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    is_lead: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    assigned_by: Mapped[int] = mapped_column(BigIntType, ForeignKey("users.id"), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )

    course: Mapped["Course"] = relationship("Course", back_populates="teacher_links")
    teacher: Mapped["User"] = relationship("User", foreign_keys=[teacher_id])


class CourseEnrollment(Base):
    __tablename__ = "course_enrollments"
    __table_args__ = (
        UniqueConstraint("course_id", "student_id", name="uk_course_enrollments_course_stu"),
        Index("idx_course_enrollments_stu_status", "student_id", "status"),
        Index("idx_course_enrollments_course_status", "course_id", "status"),
        Index("idx_course_enrollments_approved_by", "approved_by"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        Enum("pending", "enrolled", "rejected", name="enrollment_status_enum", native_enum=False, length=20),
        nullable=False,
        default="pending",
    )
    final_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )
    approved_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=utc_or_local_now,
        onupdate=utc_or_local_now,
        server_default=func.now(),
    )

    course: Mapped["Course"] = relationship("Course", back_populates="enrollments")
    student: Mapped["User"] = relationship("User", foreign_keys=[student_id])
