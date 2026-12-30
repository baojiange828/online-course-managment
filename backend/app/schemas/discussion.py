from pydantic import BaseModel, Field, field_validator


class TopicCreate(BaseModel):
    chapter_id: int | None = None
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)

    @field_validator("title", "content")
    @classmethod
    def strip_text(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("标题和正文内容不能为空")
        return s


class TopicUpdate(BaseModel):
    chapter_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    is_pinned: bool | None = None

    @field_validator("title", "content")
    @classmethod
    def strip_optional_text(cls, v: str | None) -> str | None:
        if v is None:
            return None
        s = v.strip()
        if not s:
            raise ValueError("标题和正文内容不能为空")
        return s


class ReplyCreate(BaseModel):
    parent_reply_id: int | None = None
    content: str = Field(..., min_length=1)

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("回复内容不能为空")
        return s
