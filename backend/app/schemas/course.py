from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TeacherBrief(BaseModel):
    teacher_id: int
    username: str
    real_name: str
    user_code: str
    is_lead: bool = False


class CourseCreate(BaseModel):
    course_code: str = Field(..., min_length=1, max_length=32)
    title: str = Field(..., min_length=1, max_length=150)
    description: str | None = None
    syllabus_content: str | None = None
    target_majors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    prerequisite_ids: list[int] = Field(default_factory=list)
    credit: float = Field(default=2.0, ge=0.5, le=20.0)
    total_hours: int = Field(default=32, ge=1, le=500)
    status: Literal["draft", "published", "archived"] = "published"


class CourseUpdate(BaseModel):
    course_code: str | None = Field(default=None, min_length=1, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    syllabus_content: str | None = None
    target_majors: list[str] | None = None
    tags: list[str] | None = None
    prerequisite_ids: list[int] | None = None
    credit: float | None = Field(default=None, ge=0.5, le=20.0)
    total_hours: int | None = Field(default=None, ge=1, le=500)
    status: Literal["draft", "published", "archived"] | None = None


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_code: str
    title: str
    description: str | None = None
    syllabus_content: str | None = None
    target_majors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    prerequisite_ids: list[int] = Field(default_factory=list)
    credit: float
    total_hours: int
    status: str
    created_by: int
    created_at: datetime
    updated_at: datetime
    teachers: list[TeacherBrief] = Field(default_factory=list)
    student_count: int = 0
    pending_enrollment_count: int = 0
    resource_count: int = 0
    chapter_count: int = 0
    pending_grading_count: int = 0
    pending_homework_count: int | None = None
    is_lead: bool | None = None
    completed_resources: int | None = None
    total_resources: int | None = None
    progress_percent: float | None = None


class TeacherAssignmentItem(BaseModel):
    teacher_id: int
    is_lead: bool = False


class CourseTeachersUpdateRequest(BaseModel):
    teachers: list[TeacherAssignmentItem] = Field(default_factory=list)


class BatchEnrollRequest(BaseModel):
    mode: Literal["by_class", "by_students"]
    class_id: int | None = None
    class_name: str | None = Field(default=None, max_length=50)
    student_ids: list[int] | None = None


class EnrollmentReviewRequest(BaseModel):
    status: Literal["enrolled", "rejected"]


class EnrollmentResponse(BaseModel):
    id: int
    course_id: int
    student_id: int
    username: str
    real_name: str
    user_code: str
    major_id: int | None = None
    major: str | None = None
    class_id: int | None = None
    class_name: str | None = None
    status: str
    final_score: float | None = None
    enrolled_at: datetime
    approved_by: int | None = None
    approved_at: datetime | None = None


class ChapterCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    parent_id: int | None = None
    week_no: int | None = Field(default=None, ge=1, le=30)
    summary: str | None = None
    sort_order: int = Field(default=0, ge=0)


class ChapterUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=150)
    parent_id: int | None = None
    week_no: int | None = Field(default=None, ge=1, le=30)
    summary: str | None = None
    sort_order: int | None = Field(default=None, ge=0)


class KnowledgePointCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: str | None = None
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    sort_order: int = Field(default=0, ge=0)


class KnowledgePointUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    difficulty: Literal["easy", "medium", "hard"] | None = None
    sort_order: int | None = Field(default=None, ge=0)


class KnowledgePointResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    chapter_id: int
    name: str
    description: str | None = None
    difficulty: str
    sort_order: int
    created_at: datetime
