from datetime import datetime

from pydantic import BaseModel, Field


class RecentCourseBrief(BaseModel):
    id: int
    course_code: str
    title: str
    status: str
    credit: float
    total_hours: int
    teacher_names: list[str] = Field(default_factory=list)
    enrolled_count: int = 0
    pending_count: int = 0
    created_at: datetime


class AdminOverviewResponse(BaseModel):
    total_users: int
    student_count: int
    teacher_count: int
    course_count: int
    active_class_count: int
    pending_enrollment_count: int
    recent_courses: list[RecentCourseBrief] = Field(default_factory=list)


class TeacherCourseStats(BaseModel):
    id: int
    course_code: str
    title: str
    student_count: int
    resource_count: int
    pending_grading_count: int
    pending_enrollment_count: int = 0


class TeacherOverviewResponse(BaseModel):
    course_count: int
    total_students: int
    pending_grading_count: int
    pending_enrollment_count: int = 0
    resource_count: int
    courses: list[TeacherCourseStats] = Field(default_factory=list)


class PendingHomeworkItem(BaseModel):
    homework_id: int
    course_id: int
    course_title: str
    homework_title: str
    deadline_at: datetime
    remaining_seconds: int
    is_overdue: bool
    is_urgent: bool


class CourseProgressItem(BaseModel):
    course_id: int
    course_code: str
    title: str
    completed_resources: int
    total_resources: int
    progress_percent: float


class WeakKnowledgePointItem(BaseModel):
    course_id: int
    course_title: str
    chapter_id: int
    chapter_title: str | None = None
    knowledge_point_id: int
    knowledge_point_name: str
    weak_count: int


class StudentOverviewResponse(BaseModel):
    enrolled_course_count: int
    pending_homework_count: int
    avg_progress_percent: float
    weak_kp_count: int
    pending_homeworks: list[PendingHomeworkItem] = Field(default_factory=list)
    course_progress: list[CourseProgressItem] = Field(default_factory=list)
    weak_knowledge_points: list[WeakKnowledgePointItem] = Field(default_factory=list)
