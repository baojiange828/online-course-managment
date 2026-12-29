from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ResourceProgressBrief(BaseModel):
    is_completed: bool = False
    last_position_sec: int = 0
    completed_at: datetime | None = None
    updated_at: datetime | None = None


class ResourceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    resource_type: Literal["syllabus", "handout", "slide", "audio", "video", "other"] | None = None
    chapter_id: int | None = None
    knowledge_point_id: int | None = None
    transcript_text: str | None = None


class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    chapter_id: int | None = None
    knowledge_point_id: int | None = None
    title: str
    resource_type: str
    file_name: str
    file_path: str
    file_size: int
    mime_type: str
    transcript_text: str | None = None
    vector_status: str
    uploaded_by: int
    created_at: datetime
    updated_at: datetime
    progress: ResourceProgressBrief | None = None


class MediaTokenResponse(BaseModel):
    token: str
    expires_in: int
    preview_url: str
    download_url: str


class ProgressUpdateRequest(BaseModel):
    is_completed: bool | None = None
    last_position_sec: int | None = Field(default=None, ge=0)


class CourseProgressSummary(BaseModel):
    completed_resources: int
    total_resources: int
    progress_percent: float


class ProgressUpdateResponse(BaseModel):
    resource_id: int
    course_id: int
    is_completed: bool
    last_position_sec: int
    completed_at: datetime | None = None
    updated_at: datetime
    course_progress: CourseProgressSummary
