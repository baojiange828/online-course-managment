from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


QuestionType = Literal["single_choice", "multi_choice", "true_false", "short_answer"]
DifficultyType = Literal["easy", "medium", "hard"]
QuizStatusType = Literal["draft", "published", "closed"]


class QuestionOption(BaseModel):
    key: str = Field(..., min_length=1, max_length=10)
    text: str = Field(..., min_length=1, max_length=500)


class QuestionCreate(BaseModel):
    chapter_id: int
    knowledge_point_id: int
    question_type: QuestionType
    stem: str = Field(..., min_length=1)
    options_json: list[dict[str, Any]] | None = None
    answer_json: Any
    analysis: str | None = None
    difficulty: DifficultyType = "medium"

    @field_validator("stem")
    @classmethod
    def strip_stem(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("题干内容不能为空")
        return s


class QuestionUpdate(BaseModel):
    chapter_id: int | None = None
    knowledge_point_id: int | None = None
    question_type: QuestionType | None = None
    stem: str | None = Field(default=None, min_length=1)
    options_json: list[dict[str, Any]] | None = None
    answer_json: Any | None = None
    analysis: str | None = None
    difficulty: DifficultyType | None = None


class QuizQuestionInput(BaseModel):
    question_id: int
    score: float = Field(default=10.0, gt=0, le=500)
    sort_order: int | None = None


class QuizAutoRuleItem(BaseModel):
    question_type: QuestionType | None = None
    count: int = Field(..., ge=1, le=100)
    score_per_question: float = Field(default=10.0, gt=0, le=500)
    difficulty: DifficultyType | None = None
    knowledge_point_ids: list[int] | None = None


class QuizCreate(BaseModel):
    chapter_id: int | None = None
    title: str = Field(..., min_length=1, max_length=200)
    description: str | None = None
    start_at: datetime
    end_at: datetime
    duration_minutes: int = Field(default=60, ge=1, le=600)
    max_attempts: int = Field(default=1, ge=1, le=20)
    status: QuizStatusType = "published"
    questions: list[QuizQuestionInput] | None = None
    auto_rules: list[QuizAutoRuleItem] | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("测验标题不能为空")
        return s


class QuizUpdate(BaseModel):
    chapter_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    max_attempts: int | None = Field(default=None, ge=1, le=20)
    status: QuizStatusType | None = None
    questions: list[QuizQuestionInput] | None = None


class QuizAutoPreviewRequest(BaseModel):
    auto_rules: list[QuizAutoRuleItem] = Field(..., min_length=1)


class AttemptAnswerInput(BaseModel):
    question_id: int
    answer: Any = None


class QuizSubmitRequest(BaseModel):
    answers: list[AttemptAnswerInput] = Field(default_factory=list)


class SubjectiveGradeItem(BaseModel):
    question_id: int
    score: float = Field(..., ge=0)
    is_correct: bool | None = None
    teacher_feedback: str | None = None


class QuizAttemptGradeRequest(BaseModel):
    items: list[SubjectiveGradeItem] = Field(..., min_length=1)
