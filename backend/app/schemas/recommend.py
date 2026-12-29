from pydantic import BaseModel, Field

from app.schemas.course import TeacherBrief


class RecommendedCourseItem(BaseModel):
    course_id: int
    course_code: str
    title: str
    description: str | None = None
    target_majors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    credit: float
    total_hours: int
    teachers: list[TeacherBrief] = Field(default_factory=list)
    match_score: float
    reasons: str
    enrollment_status: str | None = None


class RecommendCoursesResponse(BaseModel):
    items: list[RecommendedCourseItem] = Field(default_factory=list)
