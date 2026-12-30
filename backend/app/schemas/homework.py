from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.ai import AiGradingRecordBrief


class HomeworkCreate(BaseModel):
    chapter_id: int | None = None
    knowledge_point_id: int | None = None
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(..., min_length=1)
    reference_answer: str | None = None
    grading_rubric: str | None = None
    max_score: float = Field(default=100.0, gt=0, le=1000)
    allow_attachment: bool = True
    deadline_at: datetime

    @field_validator("title", "description")
    @classmethod
    def strip_required_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("必填文本不能为空")
        return s


class HomeworkUpdate(BaseModel):
    chapter_id: int | None = None
    knowledge_point_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1)
    reference_answer: str | None = None
    grading_rubric: str | None = None
    max_score: float | None = Field(default=None, gt=0, le=1000)
    allow_attachment: bool | None = None
    deadline_at: datetime | None = None

    @field_validator("title", "description")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("文本内容不能为空")
        return s


class SubmissionBrief(BaseModel):
    id: int
    homework_id: int
    student_id: int
    content_text: str | None = None
    attachment_name: str | None = None
    has_attachment: bool = False
    status: str
    final_score: float | None = None
    teacher_comment: str | None = None
    submit_count: int
    submitted_at: datetime
    published_at: datetime | None = None
    updated_at: datetime | None = None


class HomeworkItemResponse(BaseModel):
    id: int
    course_id: int
    chapter_id: int | None = None
    chapter_title: str | None = None
    knowledge_point_id: int | None = None
    knowledge_point_name: str | None = None
    title: str
    description: str
    reference_answer: str | None = None
    grading_rubric: str | None = None
    max_score: float
    allow_attachment: bool
    deadline_at: datetime
    remaining_seconds: int
    is_overdue: bool
    is_urgent: bool
    created_by: int
    created_at: datetime
    updated_at: datetime
    # Teacher view stats
    total_students: int | None = None
    submitted_count: int | None = None
    graded_count: int | None = None
    # Student view own submission
    my_submission: SubmissionBrief | None = None


class TeacherSubmissionItem(BaseModel):
    id: int
    homework_id: int
    student_id: int
    student_no: str
    student_name: str
    username: str
    major_name: str | None = None
    class_id: int | None = None
    class_name: str | None = None
    content_text: str | None = None
    attachment_name: str | None = None
    has_attachment: bool = False
    extracted_text_preview: str | None = None
    status: str
    final_score: float | None = None
    teacher_comment: str | None = None
    graded_by: int | None = None
    submit_count: int
    submitted_at: datetime
    published_at: datetime | None = None
    ai_grading_record: AiGradingRecordBrief | None = None


class HomeworkGradeRequest(BaseModel):
    final_score: float = Field(..., ge=0)
    teacher_comment: str | None = None
    action: Literal["publish", "save_draft"] = "publish"
