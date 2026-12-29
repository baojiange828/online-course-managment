from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CHAR,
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


class Major(Base):
    __tablename__ = "majors"
    __table_args__ = (
        Index("idx_majors_tree", "discipline", "major_category", "sort_order"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    discipline: Mapped[str] = mapped_column(String(50), nullable=False)
    major_category: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )

    classes: Mapped[list["Classroom"]] = relationship("Classroom", back_populates="major")


class Classroom(Base):
    __tablename__ = "classes"
    __table_args__ = (
        Index("idx_classes_major_grade", "major_id", "grade_year"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    major_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("majors.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    grade_year: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )

    major: Mapped["Major"] = relationship("Major", back_populates="classes")
    students: Mapped[list["Student"]] = relationship("Student", back_populates="classroom")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_users_username", "username"),
        Index("idx_users_role_active", "role", "is_active"),
    )

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    user_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    username: Mapped[str] = mapped_column(String(50), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    real_name: Mapped[str] = mapped_column(String(50), nullable=False)
    role: Mapped[str] = mapped_column(
        Enum("admin", "teacher", "student", name="user_role_enum", native_enum=False, length=20),
        nullable=False,
        default="student",
    )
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

    student_profile: Mapped["Student | None"] = relationship(
        "Student", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    teacher_profile: Mapped["Teacher | None"] = relationship(
        "Teacher", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        Index("idx_students_class", "class_id"),
    )

    user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    student_no: Mapped[str] = mapped_column(CHAR(6), unique=True, nullable=False)
    class_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("classes.id", ondelete="RESTRICT"), nullable=False
    )
    enrollment_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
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

    user: Mapped["User"] = relationship("User", back_populates="student_profile")
    classroom: Mapped["Classroom"] = relationship("Classroom", back_populates="students")


class Teacher(Base):
    __tablename__ = "teachers"
    __table_args__ = (
        Index("idx_teachers_major", "major_id"),
    )

    user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    teacher_no: Mapped[str] = mapped_column(CHAR(8), unique=True, nullable=False)
    major_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("majors.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str | None] = mapped_column(String(50), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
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

    user: Mapped["User"] = relationship("User", back_populates="teacher_profile")
    major: Mapped["Major | None"] = relationship("Major")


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
        BigIntType, ForeignKey("teachers.user_id", ondelete="RESTRICT"), nullable=False
    )
    is_lead: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    assigned_by: Mapped[int] = mapped_column(BigIntType, ForeignKey("users.id"), nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=utc_or_local_now, server_default=func.now()
    )

    course: Mapped["Course"] = relationship("Course", back_populates="teacher_links")
    teacher: Mapped["Teacher"] = relationship("Teacher", foreign_keys=[teacher_id])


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
        BigIntType, ForeignKey("students.user_id", ondelete="RESTRICT"), nullable=False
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
    student: Mapped["Student"] = relationship("Student", foreign_keys=[student_id])
