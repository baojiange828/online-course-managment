from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.ai_engine.ai_teaching_service import AiTeachingService
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.schemas.ai import (
    AiGradingBatchRequest,
    AiSessionCreateRequest,
    AiTutorQaRequest,
    AiTutorSummarizeRequest,
    AiWrongAnalysisRequest,
    LessonPrepGenerateRequest,
    LessonPrepImportRequest,
    NoteCreateRequest,
    NoteFromAiRequest,
    NoteUpdateRequest,
    PracticeCheckRequest,
    QuestionBatchImportRequest,
)
from app.schemas.common import ok
from app.storage.database import get_db

router = APIRouter(tags=["AI 教学引擎与智能导学"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


# ------------------------- Teacher Smart Lesson Prep -------------------------
@router.post("/ai/lesson-prep/generate")
def generate_lesson_prep(
    req: LessonPrepGenerateRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    stream = AiTeachingService.prepare_lesson_prep_stream(db, current_user, req)
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/courses/{course_id}/lesson-prep/import")
def import_lesson_prep(
    course_id: int,
    req: LessonPrepImportRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    data = AiTeachingService.import_lesson_prep(db, current_user, course_id, req)
    return ok(data, message="备课大纲与章节知识点导入成功")


# ------------------------- Teacher AI Question Bank Import -------------------------
@router.post("/courses/{course_id}/questions/ai-parse")
async def ai_parse_questions(
    course_id: int,
    raw_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    default_chapter_id: int | None = Form(default=None),
    default_knowledge_point_id: int | None = Form(default=None),
    max_questions: int = Form(default=30, ge=1, le=50),
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    res = await AiTeachingService.parse_questions_with_ai(
        db,
        current_user,
        course_id,
        raw_text=raw_text,
        file=file,
        default_chapter_id=default_chapter_id,
        default_knowledge_point_id=default_knowledge_point_id,
        max_questions=max_questions,
    )
    return ok(res.model_dump(), message=f"AI 成功解析出 {res.total_parsed} 道题目，请核对后批量入库")


@router.post("/courses/{course_id}/questions/batch-import")
def batch_import_questions(
    course_id: int,
    req: QuestionBatchImportRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    res = AiTeachingService.batch_import_questions(db, current_user, course_id, req)
    return ok(res.model_dump(), message=f"成功批量导入 {res.imported_count} 道题目至题库")


# ------------------------- Teacher Smart Grading -------------------------
@router.post("/ai/grading/batch")
async def batch_ai_grading(
    req: AiGradingBatchRequest,
    current_user: User = Depends(require_roles("teacher", "admin")),
    db: Session = Depends(get_db),
):
    res = await AiTeachingService.batch_grade_submissions(db, current_user, req)
    return ok(res.model_dump(), message=f"AI 预评完成：成功 {res.succeeded} 份，失败 {res.failed} 份，跳过 {res.skipped} 份")


# ------------------------- AI Sessions & Tutor (SSE) -------------------------
@router.get("/courses/{course_id}/ai/sessions")
def list_ai_sessions(
    course_id: int,
    session_type: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.list_sessions(db, current_user, course_id, session_type=session_type))


@router.post("/courses/{course_id}/ai/sessions")
def create_ai_session(
    course_id: int,
    req: AiSessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.create_session(db, current_user, course_id, req), message="AI 会话创建成功")


@router.delete("/ai/sessions/{session_id}")
def delete_ai_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.delete_session(db, current_user, session_id), message="AI 会话已删除")


@router.get("/ai/sessions/{session_id}/messages")
def list_ai_session_messages(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.list_session_messages(db, current_user, session_id))


@router.post("/ai/tutor/qa")
def ai_tutor_qa(
    req: AiTutorQaRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stream = AiTeachingService.prepare_tutor_qa_stream(db, current_user, req)
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/ai/tutor/summarize")
def ai_tutor_summarize(
    req: AiTutorSummarizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stream = AiTeachingService.prepare_tutor_summarize_stream(db, current_user, req)
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)


@router.post("/ai/tutor/wrong-analysis")
def ai_tutor_wrong_analysis(
    req: AiWrongAnalysisRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    stream = AiTeachingService.prepare_wrong_analysis_stream(db, current_user, req)
    return StreamingResponse(stream, media_type="text/event-stream", headers=SSE_HEADERS)


# ------------------------- Study Notes -------------------------
@router.post("/notes/from-ai")
def create_note_from_ai(
    req: NoteFromAiRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.create_note_from_ai(db, current_user, req), message="已成功整理并保存为学习笔记")


@router.get("/notes")
def list_study_notes(
    course_id: int | None = Query(default=None),
    chapter_id: int | None = Query(default=None),
    source_type: str | None = Query(default=None),
    keyword: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(
        AiTeachingService.list_notes(
            db,
            current_user,
            course_id=course_id,
            chapter_id=chapter_id,
            source_type=source_type,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
    )


@router.post("/notes")
def create_study_note(
    req: NoteCreateRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.create_note(db, current_user, req), message="笔记创建成功")


@router.get("/notes/{note_id}")
def get_study_note(
    note_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.get_note(db, current_user, note_id))


@router.put("/notes/{note_id}")
def update_study_note(
    note_id: int,
    req: NoteUpdateRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.update_note(db, current_user, note_id, req), message="笔记已更新")


@router.delete("/notes/{note_id}")
def delete_study_note(
    note_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.delete_note(db, current_user, note_id), message="笔记已删除")


# ------------------------- Wrong Questions Diagnosis & Practice -------------------------
@router.get("/courses/{course_id}/wrong-questions/diagnosis")
def get_wrong_questions_diagnosis(
    course_id: int,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.get_wrong_questions_diagnosis(db, current_user, course_id))


@router.get("/courses/{course_id}/wrong-questions/practice")
def get_targeted_practice(
    course_id: int,
    knowledge_point_id: int | None = Query(default=None),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(
        AiTeachingService.get_targeted_practice(
            db, current_user, course_id, knowledge_point_id=knowledge_point_id, limit=limit
        )
    )


@router.post("/wrong-questions/practice/check")
def check_practice_answer(
    req: PracticeCheckRequest,
    current_user: User = Depends(require_roles("student")),
    db: Session = Depends(get_db),
):
    return ok(AiTeachingService.check_practice_answer(db, current_user, req))
