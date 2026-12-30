from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


# -------------------- Resource Indexing --------------------
class ResourceIndexResponse(BaseModel):
    resource_id: int
    course_id: int
    vector_status: str
    chunk_count: int = 0
    is_scanned_pdf: bool = False
    message: str


# -------------------- Lesson Prep --------------------
class LessonPrepKnowledgePoint(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    description: str = Field(default="", max_length=1000)
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    @field_validator("name", mode="before")
    @classmethod
    def clean_name(cls, v: Any) -> str:
        s = str(v or "").strip()
        if not s:
            raise ValueError("知识点名称不能为空")
        return s[:150]

    @field_validator("description", mode="before")
    @classmethod
    def clean_desc(cls, v: Any) -> str:
        return str(v or "").strip()[:1000]

    @field_validator("difficulty", mode="before")
    @classmethod
    def normalize_difficulty(cls, v: Any) -> str:
        s = str(v or "medium").strip().lower()
        mapping = {
            "easy": "easy",
            "简单": "easy",
            "基础": "easy",
            "medium": "medium",
            "中等": "medium",
            "hard": "hard",
            "困难": "hard",
            "进阶": "hard",
        }
        return mapping.get(s, "medium")


class LessonPrepChapter(BaseModel):
    title: str = Field(..., min_length=1, max_length=150)
    week_no: int | None = Field(default=None, ge=1, le=30)
    summary: str = Field(default="", max_length=2000)
    knowledge_points: list[LessonPrepKnowledgePoint] = Field(default_factory=list)

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v: Any) -> str:
        s = str(v or "").strip()
        if not s:
            raise ValueError("章节标题不能为空")
        return s[:150]

    @field_validator("week_no", mode="before")
    @classmethod
    def normalize_week_no(cls, v: Any) -> int | None:
        if v is None or v == "":
            return None
        try:
            n = int(v)
            return max(1, min(30, n))
        except (TypeError, ValueError):
            return None

    @field_validator("summary", mode="before")
    @classmethod
    def clean_summary(cls, v: Any) -> str:
        return str(v or "").strip()[:2000]


class LessonPrepStructuredData(BaseModel):
    syllabus_md: str = Field(default="")
    chapters: list[LessonPrepChapter] = Field(default_factory=list)


class LessonPrepGenerateRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    topic: str = Field(..., min_length=1, max_length=200)
    objectives: str = Field(..., min_length=1, max_length=2000)
    total_hours: int = Field(default=32, ge=1, le=500)
    total_weeks: int = Field(default=16, ge=1, le=30)
    extra_requirements: str | None = Field(default=None, max_length=1000)

    @field_validator("topic", "objectives")
    @classmethod
    def strip_required(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("必填文本不能为空")
        return s


class LessonPrepImportRequest(BaseModel):
    mode: Literal["replace", "append"] = "append"
    syllabus_md: str = Field(default="")
    chapters: list[LessonPrepChapter] = Field(..., min_length=1)


# -------------------- AI Grading --------------------
class DeductionDetailItem(BaseModel):
    item: str = Field(..., min_length=1, max_length=200)
    deduct: float = Field(..., ge=0)
    reason: str = Field(default="", max_length=500)

    @field_validator("item", mode="before")
    @classmethod
    def clean_item(cls, v: Any) -> str:
        return str(v or "综合扣分项").strip()[:200] or "综合扣分项"

    @field_validator("deduct", mode="before")
    @classmethod
    def clean_deduct(cls, v: Any) -> float:
        try:
            val = float(v)
            return round(max(0.0, val), 2)
        except (TypeError, ValueError):
            return 0.0

    @field_validator("reason", mode="before")
    @classmethod
    def clean_reason(cls, v: Any) -> str:
        return str(v or "").strip()[:500]


class AiGradingLlmOutput(BaseModel):
    suggested_score: float = Field(..., ge=0)
    deduction_details: list[DeductionDetailItem] = Field(default_factory=list)
    suggested_comment: str = Field(..., min_length=1)

    @field_validator("suggested_score", mode="before")
    @classmethod
    def clean_score(cls, v: Any) -> float:
        return round(max(0.0, float(v)), 2)

    @field_validator("suggested_comment", mode="before")
    @classmethod
    def clean_comment(cls, v: Any) -> str:
        s = str(v or "").strip()
        return s or "AI 已完成预评，请教师结合评分标准复核。"


class AiGradingRecordBrief(BaseModel):
    id: int
    submission_id: int
    model_name: str
    suggested_score: float
    deduction_details: list[dict[str, Any]] = Field(default_factory=list)
    suggested_comment: str
    review_status: str
    reviewed_by: int | None = None
    reviewed_score: float | None = None
    review_note: str | None = None
    is_truncated: bool = False
    pii_masked_summary: str = "未检出敏感个人信息"
    created_at: datetime
    reviewed_at: datetime | None = None


class AiGradingBatchRequest(BaseModel):
    homework_id: int = Field(..., ge=1)
    submission_ids: list[int] = Field(..., min_length=1, max_length=100)


class AiGradingBatchItemResult(BaseModel):
    submission_id: int
    status: str
    degraded_to_manual: bool = False
    error_message: str | None = None
    ai_grading_record: AiGradingRecordBrief | None = None


class AiGradingBatchResponse(BaseModel):
    homework_id: int
    total: int
    succeeded: int
    failed: int
    skipped: int
    results: list[AiGradingBatchItemResult]


# -------------------- AI Chat Sessions & Tutor --------------------
class AiSessionCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    session_type: Literal["qa", "summary", "lesson_prep", "wrong_diagnosis"] = "qa"


class AiSessionResponse(BaseModel):
    id: int
    user_id: int
    course_id: int
    session_type: str
    title: str
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class AiCitationItem(BaseModel):
    resource_id: int
    file_name: str
    page_or_section: str
    similarity: float | None = None


class AiMessageResponse(BaseModel):
    id: int
    session_id: int
    role: str
    content: str
    citations: list[AiCitationItem] = Field(default_factory=list)
    token_usage: int = 0
    created_at: datetime


class AiTutorQaRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    question: str = Field(..., min_length=1, max_length=3000)
    session_id: int | None = Field(default=None, ge=1)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def clean_question(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("提问内容不能为空")
        return s


class AiTutorSummarizeRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    resource_id: int | None = Field(default=None, ge=1)
    chapter_id: int | None = Field(default=None, ge=1)
    session_id: int | None = Field(default=None, ge=1)
    focus_prompt: str | None = Field(default=None, max_length=500)


class AiWrongAnalysisRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    wrong_question_id: int | None = Field(default=None, ge=1)
    question_id: int | None = Field(default=None, ge=1)
    homework_id: int | None = Field(default=None, ge=1)
    session_id: int | None = Field(default=None, ge=1)


# -------------------- Study Notes --------------------
class NoteCreateRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    chapter_id: int | None = Field(default=None, ge=1)
    knowledge_point_id: int | None = Field(default=None, ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    content_md: str = Field(..., min_length=1)

    @field_validator("title", "content_md")
    @classmethod
    def strip_note_fields(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("标题和笔记内容不能为空")
        return s


class NoteFromAiRequest(BaseModel):
    course_id: int = Field(..., ge=1)
    source_type: Literal["ai_summary", "ai_qa"] = "ai_qa"
    title: str | None = Field(default=None, max_length=200)
    content_md: str | None = None
    message_id: int | None = Field(default=None, ge=1)
    session_id: int | None = Field(default=None, ge=1)
    chapter_id: int | None = Field(default=None, ge=1)
    knowledge_point_id: int | None = Field(default=None, ge=1)


class NoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content_md: str | None = Field(default=None, min_length=1)
    chapter_id: int | None = Field(default=None, ge=1)
    knowledge_point_id: int | None = Field(default=None, ge=1)

    @field_validator("title", "content_md")
    @classmethod
    def strip_opt_note_fields(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("内容不能为空")
        return s


class NoteResponse(BaseModel):
    id: int
    student_id: int
    course_id: int
    course_title: str | None = None
    chapter_id: int | None = None
    chapter_title: str | None = None
    knowledge_point_id: int | None = None
    knowledge_point_name: str | None = None
    source_type: str
    title: str
    content_md: str
    created_at: datetime
    updated_at: datetime


# -------------------- AI Question Bank Parse & Batch Import --------------------
class AiParsedQuestionDraft(BaseModel):
    chapter_id: int | None = None
    chapter_title: str | None = None
    knowledge_point_id: int | None = None
    knowledge_point_name: str | None = None
    question_type: Literal["single_choice", "multi_choice", "true_false", "short_answer"] = "single_choice"
    stem: str = Field(..., min_length=1)
    options_json: list[dict[str, Any]] | None = None
    answer_json: Any = None
    analysis: str = ""
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    warnings: list[str] = Field(default_factory=list)


class AiQuestionParseResponse(BaseModel):
    course_id: int
    source_name: str
    extracted_char_count: int
    is_truncated: bool = False
    pii_masked_summary: str = "未检出敏感个人信息"
    total_parsed: int
    warnings: list[str] = Field(default_factory=list)
    items: list[AiParsedQuestionDraft] = Field(default_factory=list)


class QuestionBatchImportItem(BaseModel):
    chapter_id: int = Field(..., ge=1)
    knowledge_point_id: int = Field(..., ge=1)
    question_type: Literal["single_choice", "multi_choice", "true_false", "short_answer"]
    stem: str = Field(..., min_length=1)
    options_json: list[dict[str, Any]] | None = None
    answer_json: Any
    analysis: str | None = None
    difficulty: Literal["easy", "medium", "hard"] = "medium"

    @field_validator("stem")
    @classmethod
    def strip_import_stem(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("题干内容不能为空")
        return s


class QuestionBatchImportRequest(BaseModel):
    items: list[QuestionBatchImportItem] = Field(..., min_length=1, max_length=100)


class QuestionBatchImportResponse(BaseModel):
    course_id: int
    imported_count: int
    question_ids: list[int] = Field(default_factory=list)


# -------------------- Wrong Question Practice --------------------
class PracticeCheckRequest(BaseModel):
    question_id: int = Field(..., ge=1)
    student_answer_json: Any
    mark_mastered_if_correct: bool = True
    self_assessed_correct: bool | None = None
