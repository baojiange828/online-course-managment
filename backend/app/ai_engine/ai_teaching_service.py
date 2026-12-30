from __future__ import annotations

import json
import re
import tempfile
from collections.abc import AsyncIterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.ai_engine.document_parser import DocumentParser, truncate_head_tail
from app.ai_engine.llm_client import llm_client
from app.ai_engine.pii_masker import PiiMasker
from app.ai_engine.vector_retriever import RetrievedChunk, vector_retriever
from app.core.config import settings
from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.models.ai_note import AiChatMessage, AiChatSession, StudyNote
from app.models.course import Chapter, CourseResource, KnowledgePoint
from app.models.homework import AiGradingRecord, Homework, HomeworkSubmission
from app.models.quiz import Question, WrongQuestion
from app.models.user import Course, User
from app.schemas.ai import (
    AiCitationItem,
    AiGradingBatchItemResult,
    AiGradingBatchRequest,
    AiGradingBatchResponse,
    AiGradingLlmOutput,
    AiGradingRecordBrief,
    AiMessageResponse,
    AiParsedQuestionDraft,
    AiQuestionParseResponse,
    AiSessionCreateRequest,
    AiSessionResponse,
    AiTutorQaRequest,
    AiTutorSummarizeRequest,
    AiWrongAnalysisRequest,
    LessonPrepGenerateRequest,
    LessonPrepImportRequest,
    LessonPrepStructuredData,
    NoteCreateRequest,
    NoteFromAiRequest,
    NoteResponse,
    NoteUpdateRequest,
    PracticeCheckRequest,
    QuestionBatchImportRequest,
    QuestionBatchImportResponse,
    ResourceIndexResponse,
)
from app.services.quiz_service import (
    _evaluate_objective_answer,
    _normalize_multi_answer,
    _normalize_single_answer,
    _validate_question_payload,
)
from app.storage.file_storage import (
    HOMEWORK_ATTACHMENT_EXTENSIONS,
    MAX_DOCUMENT_SIZE,
    delete_stored_file,
    extract_text_from_homework_file,
    resolve_safe_path,
    sanitize_display_filename,
)


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


def build_grading_record_brief(
    rec: AiGradingRecord,
    sub: HomeworkSubmission | None = None,
    student_user: User | None = None,
) -> AiGradingRecordBrief:
    raw_text = ""
    if sub is not None:
        raw_text = (sub.extracted_text or sub.content_text or "").strip()
    is_truncated = len(raw_text) > settings.GRADING_MAX_CHARS

    pii_summary = "未检出敏感个人信息"
    if raw_text:
        mask_res = PiiMasker.mask(
            raw_text,
            real_names=[student_user.real_name] if student_user and student_user.real_name else (),
            usernames=[student_user.username] if student_user and student_user.username else (),
            user_codes=[student_user.user_code] if student_user and student_user.user_code else (),
            phones=[student_user.phone] if student_user and student_user.phone else (),
            emails=[student_user.email] if student_user and student_user.email else (),
        )
        pii_summary = mask_res.summary_text

    details = rec.deduction_details if isinstance(rec.deduction_details, list) else []
    return AiGradingRecordBrief(
        id=rec.id,
        submission_id=rec.submission_id,
        model_name=rec.model_name,
        suggested_score=float(rec.suggested_score),
        deduction_details=details,
        suggested_comment=rec.suggested_comment,
        review_status=rec.review_status,
        reviewed_by=rec.reviewed_by,
        reviewed_score=float(rec.reviewed_score) if rec.reviewed_score is not None else None,
        review_note=rec.review_note,
        is_truncated=is_truncated,
        pii_masked_summary=pii_summary,
        created_at=rec.created_at,
        reviewed_at=rec.reviewed_at,
    )


def _dedup_citations(chunks: list[RetrievedChunk]) -> list[dict[str, Any]]:
    seen: set[tuple[int, str]] = set()
    sources: list[dict[str, Any]] = []
    for c in chunks:
        key = (c.resource_id, c.page_or_section)
        if key in seen:
            continue
        seen.add(key)
        sources.append(
            AiCitationItem(
                resource_id=c.resource_id,
                file_name=c.file_name,
                page_or_section=c.page_or_section,
                similarity=c.similarity,
            ).model_dump()
        )
    return sources


def _fallback_structured_lesson_prep(
    markdown_text: str, req: LessonPrepGenerateRequest
) -> LessonPrepStructuredData:
    """Fallback deterministic parser if structured JSON extraction fails after markdown stream."""
    chapters: list[dict[str, Any]] = []
    week = 1
    for line in (markdown_text or "").splitlines():
        m = re.match(r"^\s*#{2,3}\s+(?:第?\d+[章周节][\s：:、.]*)?(.+)$", line.strip())
        if m and len(chapters) < req.total_weeks:
            title = m.group(1).strip()[:150]
            if title and title not in ("课程大纲", "教学目标", "考核方式"):
                chapters.append(
                    {
                        "title": title,
                        "week_no": min(week, req.total_weeks),
                        "summary": f"围绕「{title}」开展核心理论与实践教学。",
                        "knowledge_points": [
                            {
                                "name": f"{title}核心概念"[:150],
                                "description": f"掌握{title}的关键原理与应用场景",
                                "difficulty": "medium",
                            }
                        ],
                    }
                )
                week += 1
    if not chapters:
        chapters = [
            {
                "title": f"{req.topic}导论与核心框架",
                "week_no": 1,
                "summary": req.objectives[:200],
                "knowledge_points": [
                    {
                        "name": f"{req.topic}基础原理"[:150],
                        "description": req.objectives[:200],
                        "difficulty": "medium",
                    }
                ],
            }
        ]
    return LessonPrepStructuredData.model_validate(
        {"syllabus_md": markdown_text or f"# {req.topic}\n\n{req.objectives}", "chapters": chapters}
    )


class AiTeachingService:
    # =========================================================================
    # (a) Resource Indexing & Vectorization
    # =========================================================================
    @staticmethod
    def _do_index_resource(db: Session, res: CourseResource) -> ResourceIndexResponse:
        disk_path = None
        if res.file_path:
            try:
                disk_path = resolve_safe_path(res.file_path)
            except AppException:
                disk_path = None

        parsed = DocumentParser.parse_resource(
            file_path=disk_path,
            file_name=res.file_name,
            resource_type=res.resource_type,
            transcript_text=res.transcript_text,
            chunk_size=settings.RAG_CHUNK_SIZE,
            chunk_overlap=settings.RAG_CHUNK_OVERLAP,
        )

        if parsed.is_not_applicable:
            vector_retriever.delete_resource_chunks(res.id)
            res.vector_status = "not_applicable"
            res.updated_at = datetime.now()
            db.add(res)
            db.commit()
            return ResourceIndexResponse(
                resource_id=res.id,
                course_id=res.course_id,
                vector_status="not_applicable",
                chunk_count=0,
                is_scanned_pdf=False,
                message=parsed.error_message or "该资源暂不适用文本向量索引",
            )

        if not parsed.chunks:
            vector_retriever.delete_resource_chunks(res.id)
            res.vector_status = "failed"
            res.updated_at = datetime.now()
            db.add(res)
            db.commit()
            return ResourceIndexResponse(
                resource_id=res.id,
                course_id=res.course_id,
                vector_status="failed",
                chunk_count=0,
                is_scanned_pdf=parsed.is_scanned_pdf,
                message=parsed.error_message or "未能提取有效文本，索引构建失败",
            )

        try:
            count = vector_retriever.upsert_resource_chunks(
                course_id=res.course_id,
                resource_id=res.id,
                chapter_id=res.chapter_id,
                file_name=res.file_name,
                chunks=parsed.chunks,
            )
        except Exception as exc:
            res.vector_status = "failed"
            res.updated_at = datetime.now()
            db.add(res)
            db.commit()
            msg = exc.message if isinstance(exc, AppException) else f"向量化入库失败（{type(exc).__name__}）"
            return ResourceIndexResponse(
                resource_id=res.id,
                course_id=res.course_id,
                vector_status="failed",
                chunk_count=0,
                is_scanned_pdf=False,
                message=msg,
            )

        res.vector_status = "indexed"
        res.updated_at = datetime.now()
        db.add(res)
        db.commit()
        return ResourceIndexResponse(
            resource_id=res.id,
            course_id=res.course_id,
            vector_status="indexed",
            chunk_count=count,
            is_scanned_pdf=False,
            message=f"索引构建成功，已写入 {count} 个知识切片",
        )

    @staticmethod
    def index_resource(db: Session, user: User, resource_id: int) -> ResourceIndexResponse:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")
        verify_course_access(db, user, res.course_id, require_manage=True)
        return AiTeachingService._do_index_resource(db, res)

    @staticmethod
    def try_auto_index_resource(db: Session, res: CourseResource) -> None:
        """Best-effort auto indexing after resource upload/update; never blocks the upload."""
        try:
            AiTeachingService._do_index_resource(db, res)
            db.refresh(res)
        except Exception:
            try:
                db.rollback()
                fresh = db.get(CourseResource, res.id)
                if fresh is not None:
                    fresh.vector_status = "failed"
                    fresh.updated_at = datetime.now()
                    db.add(fresh)
                    db.commit()
                    db.refresh(res)
            except Exception:
                pass

    # =========================================================================
    # (b) Teacher Smart Lesson Preparation (SSE + Transactional Import)
    # =========================================================================
    @staticmethod
    def prepare_lesson_prep_stream(
        db: Session,
        teacher: User,
        req: LessonPrepGenerateRequest,
    ) -> AsyncIterator[str]:
        course = verify_course_access(db, teacher, req.course_id, require_manage=True)

        # Create a session record for traceability
        session_obj = AiChatSession(
            user_id=teacher.id,
            course_id=course.id,
            session_type="lesson_prep",
            title=f"智能备课：{req.topic}"[:200],
        )
        db.add(session_obj)
        db.flush()
        user_msg = AiChatMessage(
            session_id=session_obj.id,
            role="user",
            content=(
                f"课程：《{course.title}》\n主题：{req.topic}\n教学目标：{req.objectives}\n"
                f"总学时：{req.total_hours} 学时，授课周数：{req.total_weeks} 周"
                + (f"\n补充要求：{req.extra_requirements}" if req.extra_requirements else "")
            ),
            token_usage=0,
        )
        db.add(user_msg)
        db.commit()
        session_id = session_obj.id
        course_title = course.title

        async def _stream() -> AsyncIterator[str]:
            md_messages = [
                {
                    "role": "system",
                    "content": (
                        "你是一位资深高校课程设计专家，擅长编写结构清晰、符合工程教育认证标准的中文课程教学大纲与周次备课方案。"
                        "请输出可读性强的 Markdown 教学大纲预览，包含课程定位、教学目标、分章节周次安排、核心知识点及难度梯度。"
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"请为课程《{course_title}》生成智能备课方案：\n"
                        f"- 课程主题：{req.topic}\n"
                        f"- 教学目标：{req.objectives}\n"
                        f"- 总学时：{req.total_hours} 学时\n"
                        f"- 授课周数：{req.total_weeks} 周\n"
                        + (f"- 补充要求：{req.extra_requirements}\n" if req.extra_requirements else "")
                        + "\n请直接输出结构化的 Markdown 教学大纲与章节周进度安排。"
                    ),
                },
            ]

            accumulated_parts: list[str] = []
            total_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

            try:
                async for ev in llm_client.stream_chat(md_messages, temperature=0.4, max_tokens=2600):
                    if ev.event_type == "delta" and ev.content:
                        accumulated_parts.append(ev.content)
                        yield format_sse_event("delta", {"content": ev.content})
                    elif ev.event_type == "usage" and ev.usage:
                        for k in total_usage:
                            total_usage[k] += int(ev.usage.get(k, 0))

                markdown_preview = "".join(accumulated_parts).strip()

                # Extract strict Pydantic-validated structured JSON
                json_messages = [
                    {
                        "role": "system",
                        "content": (
                            "你是教学大纲结构化提取器。请严格返回一个合法 JSON 对象，禁止输出额外说明文字。"
                            "JSON 结构必须严格为：\n"
                            '{"syllabus_md": "完整Markdown教学大纲", "chapters": ['
                            '{"title": "章节标题", "week_no": 1, "summary": "章节简介", '
                            '"knowledge_points": [{"name": "知识点名称", "description": "知识点说明", "difficulty": "easy|medium|hard"}]}]}'
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"课程主题：{req.topic}，总学时：{req.total_hours}，总周数：{req.total_weeks}。\n"
                            f"请将以下教学大纲预览严格转换为上述 JSON 结构（chapters 至少包含 3 个章节，每章至少 2 个知识点，week_no 在 1~{req.total_weeks} 之间）：\n\n"
                            f"{markdown_preview}"
                        ),
                    },
                ]

                try:
                    raw_obj, json_usage, _ = await llm_client.generate_json(
                        json_messages, temperature=0.1, max_tokens=2600
                    )
                    for k in total_usage:
                        total_usage[k] += int(json_usage.get(k, 0))
                    structured = LessonPrepStructuredData.model_validate(raw_obj)
                    if not structured.syllabus_md.strip():
                        structured.syllabus_md = markdown_preview
                    if not structured.chapters:
                        structured = _fallback_structured_lesson_prep(markdown_preview, req)
                except Exception:
                    structured = _fallback_structured_lesson_prep(markdown_preview, req)

                # Save assistant message
                assistant_msg = AiChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=markdown_preview or structured.syllabus_md,
                    citations_json=None,
                    token_usage=total_usage["total_tokens"],
                )
                db.add(assistant_msg)
                sess = db.get(AiChatSession, session_id)
                if sess is not None:
                    sess.updated_at = datetime.now()
                db.commit()
                db.refresh(assistant_msg)

                yield format_sse_event(
                    "done",
                    {
                        "session_id": session_id,
                        "message_id": assistant_msg.id,
                        "usage": total_usage,
                        "structured_data": structured.model_dump(),
                    },
                )
            except AppException as exc:
                yield format_sse_event("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:
                yield format_sse_event(
                    "error",
                    {
                        "code": ErrorCode.AI_SERVICE_UNAVAILABLE,
                        "message": f"智能备课生成失败，请稍后重试（{type(exc).__name__}）",
                    },
                )

        return _stream()

    @staticmethod
    def import_lesson_prep(
        db: Session,
        teacher: User,
        course_id: int,
        req: LessonPrepImportRequest,
    ) -> dict[str, Any]:
        course = verify_course_access(db, teacher, course_id, require_manage=True)
        now = datetime.now()
        cascade_resources_to_clean: list[tuple[int, str]] = []

        if req.mode == "replace":
            question_count = int(
                db.scalar(select(func.count(Question.id)).where(Question.course_id == course_id))
                or 0
            )
            if question_count > 0:
                raise AppException(
                    ErrorCode.PARAM_INVALID,
                    f"当前课程题库中已有 {question_count} 道题目关联现有章节与知识点，禁止使用「覆盖导入」以免破坏测验与题库数据，请改用「追加导入」模式。",
                )
            cascade_resources_to_clean = [
                (int(rid), str(fpath or ""))
                for rid, fpath in db.execute(
                    select(CourseResource.id, CourseResource.file_path).where(
                        CourseResource.course_id == course_id,
                        CourseResource.chapter_id.is_not(None),
                    )
                ).all()
            ]

        try:
            if req.syllabus_md and req.syllabus_md.strip():
                course.syllabus_content = req.syllabus_md.strip()
                course.updated_at = now

            if req.mode == "replace":
                # Delete child chapters first to be safe with self-FK, then parent chapters
                db.execute(
                    delete(Chapter).where(
                        Chapter.course_id == course_id,
                        Chapter.parent_id.is_not(None),
                    )
                )
                db.execute(delete(Chapter).where(Chapter.course_id == course_id))
                db.flush()
                sort_base = 0
            else:
                max_sort = db.scalar(
                    select(func.max(Chapter.sort_order)).where(Chapter.course_id == course_id)
                )
                sort_base = int(max_sort or 0)

            imported_chapters = 0
            imported_kps = 0
            created_chapter_ids: list[int] = []

            for idx, ch_in in enumerate(req.chapters, start=1):
                ch = Chapter(
                    course_id=course_id,
                    parent_id=None,
                    title=ch_in.title,
                    week_no=ch_in.week_no,
                    summary=ch_in.summary or None,
                    sort_order=sort_base + idx,
                )
                db.add(ch)
                db.flush()
                imported_chapters += 1
                created_chapter_ids.append(ch.id)

                seen_kp_names: set[str] = set()
                for kp_idx, kp_in in enumerate(ch_in.knowledge_points, start=1):
                    kp_name = kp_in.name.strip()
                    if not kp_name or kp_name in seen_kp_names:
                        continue
                    seen_kp_names.add(kp_name)
                    db.add(
                        KnowledgePoint(
                            course_id=course_id,
                            chapter_id=ch.id,
                            name=kp_name,
                            description=kp_in.description or None,
                            difficulty=kp_in.difficulty,
                            sort_order=kp_idx,
                        )
                    )
                    imported_kps += 1

            db.commit()
        except Exception as exc:
            db.rollback()
            if isinstance(exc, AppException):
                raise
            raise AppException(
                ErrorCode.PARAM_INVALID,
                "备课方案导入失败，当前课程存在关联教学数据无法覆盖，请改用「追加导入」模式重试",
            ) from exc

        if cascade_resources_to_clean:
            for rid, fpath in cascade_resources_to_clean:
                if fpath:
                    delete_stored_file(fpath)
                vector_retriever.delete_resource_chunks(rid)

        return {
            "course_id": course_id,
            "mode": req.mode,
            "syllabus_updated": bool(req.syllabus_md and req.syllabus_md.strip()),
            "imported_chapters": imported_chapters,
            "imported_knowledge_points": imported_kps,
            "chapter_ids": created_chapter_ids,
        }

    # =========================================================================
    # (c) Teacher Smart Homework Grading (Batch + State Machine + Rollback)
    # =========================================================================
    @staticmethod
    async def batch_grade_submissions(
        db: Session,
        teacher: User,
        req: AiGradingBatchRequest,
    ) -> AiGradingBatchResponse:
        hw = db.get(Homework, req.homework_id)
        if hw is None:
            raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在")
        verify_course_access(db, teacher, hw.course_id, require_manage=True)

        unique_ids = list(dict.fromkeys(req.submission_ids))
        results: list[AiGradingBatchItemResult] = []
        succeeded = 0
        failed = 0
        skipped = 0

        for sub_id in unique_ids:
            sub = db.get(HomeworkSubmission, sub_id)
            if sub is None or sub.homework_id != hw.id:
                skipped += 1
                results.append(
                    AiGradingBatchItemResult(
                        submission_id=sub_id,
                        status="skipped",
                        degraded_to_manual=False,
                        error_message="提交记录不存在或不属于当前作业",
                    )
                )
                continue

            if sub.status == "published":
                skipped += 1
                results.append(
                    AiGradingBatchItemResult(
                        submission_id=sub_id,
                        status="published",
                        degraded_to_manual=False,
                        error_message="该作业成绩已发布，跳过 AI 预评",
                    )
                )
                continue

            if sub.status == "ai_grading":
                skipped += 1
                results.append(
                    AiGradingBatchItemResult(
                        submission_id=sub_id,
                        status="ai_grading",
                        degraded_to_manual=False,
                        error_message="该提交正在 AI 预评中，请勿重复触发",
                    )
                )
                continue

            # Transition 1: submitted/ai_draft -> ai_grading
            sub.status = "ai_grading"
            sub.updated_at = datetime.now()
            db.add(sub)
            db.commit()

            try:
                raw_text = (sub.extracted_text or "").strip()
                if not raw_text:
                    parts: list[str] = []
                    if sub.content_text and sub.content_text.strip():
                        parts.append(sub.content_text.strip())
                    if sub.attachment_path:
                        att_txt = extract_text_from_homework_file(sub.attachment_path)
                        if att_txt:
                            parts.append(att_txt)
                    raw_text = "\n\n".join(parts).strip()
                    if raw_text:
                        sub.extracted_text = raw_text
                        db.add(sub)
                        db.commit()

                if not raw_text:
                    raise ValueError("学生提交内容为空且附件未能提取有效文本")

                # Truncation (>8000 chars head-tail preservation)
                truncated_text, is_truncated = truncate_head_tail(
                    raw_text, max_chars=settings.GRADING_MAX_CHARS
                )

                # Mandatory PII masking before external LLM call
                stu_user = db.get(User, sub.student_id)
                mask_res = PiiMasker.mask(
                    truncated_text,
                    real_names=[stu_user.real_name] if stu_user and stu_user.real_name else (),
                    usernames=[stu_user.username] if stu_user and stu_user.username else (),
                    user_codes=[stu_user.user_code] if stu_user and stu_user.user_code else (),
                    phones=[stu_user.phone] if stu_user and stu_user.phone else (),
                    emails=[stu_user.email] if stu_user and stu_user.email else (),
                )

                max_score_val = float(hw.max_score)
                messages = [
                    {
                        "role": "system",
                        "content": (
                            "你是一位严谨公正的高校课程助教，负责根据作业要求、参考答案和评分标准进行 AI 预评。"
                            "请注意：你的结果仅作为教师复核草稿，禁止虚构学生作答中不存在的内容。\n"
                            "请严格返回一个合法 JSON 对象，字段如下：\n"
                            '{"suggested_score": 88.0, '
                            '"deduction_details": [{"item": "扣分点名称", "deduct": 6.0, "reason": "扣分原因"}], '
                            '"suggested_comment": "针对性的中文评语与改进建议"}'
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"【作业标题】{hw.title}\n"
                            f"【满分分值】{max_score_val}\n"
                            f"【作业要求】\n{hw.description}\n\n"
                            f"【参考答案】\n{hw.reference_answer or '未提供参考答案，请结合题目要求与专业知识合理评估'}\n\n"
                            f"【评分标准】\n{hw.grading_rubric or '请从准确性、完整性、逻辑清晰度与规范性四个维度打分'}\n\n"
                            f"【学生作答（已脱敏）】\n{mask_res.masked_text}"
                        ),
                    },
                ]

                raw_obj, _usage, model_name = await llm_client.generate_json(
                    messages, temperature=0.2, max_tokens=1800
                )
                parsed = AiGradingLlmOutput.model_validate(raw_obj)
                clamped_score = round(min(max_score_val, max(0.0, parsed.suggested_score)), 2)

                comment = parsed.suggested_comment.strip()
                if is_truncated and "截断" not in comment:
                    comment = f"{comment}\n\n【系统提示：该份作答超过 {settings.GRADING_MAX_CHARS} 字符，AI 预评已执行头尾保留截断，请教师复核中段细节】"

                # Mark any old pending_review records for this submission as rejected so only the new one is active
                old_pending = list(
                    db.scalars(
                        select(AiGradingRecord).where(
                            AiGradingRecord.submission_id == sub.id,
                            AiGradingRecord.review_status == "pending_review",
                        )
                    ).all()
                )
                now = datetime.now()
                for old_rec in old_pending:
                    old_rec.review_status = "rejected"
                    old_rec.reviewed_at = now
                    db.add(old_rec)

                rec = AiGradingRecord(
                    submission_id=sub.id,
                    model_name=(model_name or settings.LLM_MODEL or "deepseek-chat")[:80],
                    suggested_score=Decimal(f"{clamped_score:.2f}"),
                    deduction_details=[d.model_dump() for d in parsed.deduction_details],
                    suggested_comment=comment,
                    review_status="pending_review",
                )
                db.add(rec)

                # Transition 2: ai_grading -> ai_draft (NEVER directly to published!)
                sub.status = "ai_draft"
                sub.updated_at = now
                db.add(sub)
                db.commit()
                db.refresh(rec)

                brief = AiGradingRecordBrief(
                    id=rec.id,
                    submission_id=rec.submission_id,
                    model_name=rec.model_name,
                    suggested_score=float(rec.suggested_score),
                    deduction_details=rec.deduction_details if isinstance(rec.deduction_details, list) else [],
                    suggested_comment=rec.suggested_comment,
                    review_status=rec.review_status,
                    reviewed_by=rec.reviewed_by,
                    reviewed_score=None,
                    review_note=None,
                    is_truncated=is_truncated,
                    pii_masked_summary=mask_res.summary_text,
                    created_at=rec.created_at,
                    reviewed_at=rec.reviewed_at,
                )
                succeeded += 1
                results.append(
                    AiGradingBatchItemResult(
                        submission_id=sub.id,
                        status="ai_draft",
                        degraded_to_manual=False,
                        error_message=None,
                        ai_grading_record=brief,
                    )
                )
            except Exception as exc:
                # Exception safety: rollback status to submitted and degrade to manual grading
                db.rollback()
                fresh_sub = db.get(HomeworkSubmission, sub_id)
                if fresh_sub is not None and fresh_sub.status == "ai_grading":
                    fresh_sub.status = "submitted"
                    fresh_sub.updated_at = datetime.now()
                    db.add(fresh_sub)
                    db.commit()
                failed += 1
                err_msg = (
                    exc.message
                    if isinstance(exc, AppException)
                    else f"AI 预评失败，已自动回退为待批改状态供人工批改：{exc}"
                )
                results.append(
                    AiGradingBatchItemResult(
                        submission_id=sub_id,
                        status="submitted",
                        degraded_to_manual=True,
                        error_message=err_msg,
                        ai_grading_record=None,
                    )
                )

        return AiGradingBatchResponse(
            homework_id=hw.id,
            total=len(unique_ids),
            succeeded=succeeded,
            failed=failed,
            skipped=skipped,
            results=results,
        )

    # =========================================================================
    # (d) Student AI Tutor (Sessions, Course-Isolated RAG QA, Summarize) & Notes
    # =========================================================================
    @staticmethod
    def list_sessions(
        db: Session,
        user: User,
        course_id: int,
        session_type: str | None = None,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=False)
        stmt = select(AiChatSession).where(
            AiChatSession.user_id == user.id,
            AiChatSession.course_id == course_id,
        )
        if session_type:
            stmt = stmt.where(AiChatSession.session_type == session_type)
        sessions = list(
            db.scalars(
                stmt.order_by(AiChatSession.updated_at.desc(), AiChatSession.id.desc())
            ).all()
        )
        s_ids = [s.id for s in sessions]
        msg_counts: dict[int, int] = {}
        if s_ids:
            msg_counts = dict(
                db.execute(
                    select(AiChatMessage.session_id, func.count(AiChatMessage.id))
                    .where(AiChatMessage.session_id.in_(s_ids))
                    .group_by(AiChatMessage.session_id)
                ).all()
            )
        items = [
            AiSessionResponse(
                id=s.id,
                user_id=s.user_id,
                course_id=s.course_id,
                session_type=s.session_type,
                title=s.title,
                message_count=int(msg_counts.get(s.id, 0)),
                created_at=s.created_at,
                updated_at=s.updated_at,
            ).model_dump()
            for s in sessions
        ]
        return {"items": items, "total": len(items)}

    @staticmethod
    def create_session(
        db: Session,
        user: User,
        course_id: int,
        req: AiSessionCreateRequest,
    ) -> dict[str, Any]:
        course = verify_course_access(db, user, course_id, require_manage=False)
        default_titles = {
            "qa": f"《{course.title}》AI 导学问答",
            "summary": f"《{course.title}》课件内容总结",
            "lesson_prep": f"《{course.title}》智能备课",
            "wrong_diagnosis": f"《{course.title}》错题诊断解析",
        }
        title = (req.title or "").strip() or default_titles.get(req.session_type, "AI 对话会话")
        sess = AiChatSession(
            user_id=user.id,
            course_id=course_id,
            session_type=req.session_type,
            title=title[:200],
        )
        db.add(sess)
        db.commit()
        db.refresh(sess)
        return AiSessionResponse(
            id=sess.id,
            user_id=sess.user_id,
            course_id=sess.course_id,
            session_type=sess.session_type,
            title=sess.title,
            message_count=0,
            created_at=sess.created_at,
            updated_at=sess.updated_at,
        ).model_dump()

    @staticmethod
    def delete_session(db: Session, user: User, session_id: int) -> dict[str, Any]:
        sess = db.get(AiChatSession, session_id)
        if sess is None:
            raise AppException(ErrorCode.NOT_FOUND, "AI 会话不存在")
        if sess.user_id != user.id and user.role != "admin":
            raise AppException(ErrorCode.FORBIDDEN, "无权删除他人的 AI 会话")
        db.delete(sess)
        db.commit()
        return {"deleted_id": session_id}

    @staticmethod
    def list_session_messages(db: Session, user: User, session_id: int) -> dict[str, Any]:
        sess = db.get(AiChatSession, session_id)
        if sess is None:
            raise AppException(ErrorCode.NOT_FOUND, "AI 会话不存在")
        if sess.user_id != user.id and user.role != "admin":
            raise AppException(ErrorCode.FORBIDDEN, "无权查看他人的 AI 会话记录")

        msgs = list(
            db.scalars(
                select(AiChatMessage)
                .where(AiChatMessage.session_id == session_id)
                .order_by(AiChatMessage.created_at.asc(), AiChatMessage.id.asc())
            ).all()
        )
        items = [
            AiMessageResponse(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                content=m.content,
                citations=m.citations_json if isinstance(m.citations_json, list) else [],
                token_usage=int(m.token_usage or 0),
                created_at=m.created_at,
            ).model_dump()
            for m in msgs
        ]
        return {
            "session": AiSessionResponse(
                id=sess.id,
                user_id=sess.user_id,
                course_id=sess.course_id,
                session_type=sess.session_type,
                title=sess.title,
                message_count=len(items),
                created_at=sess.created_at,
                updated_at=sess.updated_at,
            ).model_dump(),
            "items": items,
            "total": len(items),
        }

    @staticmethod
    def _resolve_or_create_session(
        db: Session,
        user: User,
        course_id: int,
        session_id: int | None,
        session_type: str,
        default_title: str,
    ) -> AiChatSession:
        if session_id is not None:
            sess = db.get(AiChatSession, session_id)
            if sess is None:
                raise AppException(ErrorCode.NOT_FOUND, "指定的 AI 会话不存在")
            if sess.user_id != user.id:
                raise AppException(ErrorCode.FORBIDDEN, "无权访问他人的 AI 会话")
            if sess.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "该会话不属于当前课程，请切换会话")
            return sess
        sess = AiChatSession(
            user_id=user.id,
            course_id=course_id,
            session_type=session_type,
            title=default_title[:200],
        )
        db.add(sess)
        db.flush()
        return sess

    @staticmethod
    def prepare_tutor_qa_stream(
        db: Session,
        user: User,
        req: AiTutorQaRequest,
    ) -> AsyncIterator[str]:
        course = verify_course_access(db, user, req.course_id, require_manage=False)
        sess = AiTeachingService._resolve_or_create_session(
            db,
            user,
            course.id,
            req.session_id,
            "qa",
            req.question[:40],
        )

        # Recent conversation history (last 6 messages) for multi-turn continuity
        recent_msgs = list(
            db.scalars(
                select(AiChatMessage)
                .where(AiChatMessage.session_id == sess.id)
                .order_by(AiChatMessage.id.desc())
                .limit(6)
            ).all()
        )
        recent_msgs.reverse()

        # Persist user message
        user_msg = AiChatMessage(
            session_id=sess.id,
            role="user",
            content=req.question,
            citations_json=None,
            token_usage=0,
        )
        db.add(user_msg)
        sess.updated_at = datetime.now()
        db.commit()

        # PII mask user question before RAG search and external LLM call
        masked_q = PiiMasker.mask(
            req.question,
            real_names=[user.real_name] if user.real_name else (),
            usernames=[user.username] if user.username else (),
            user_codes=[user.user_code] if user.user_code else (),
            phones=[user.phone] if user.phone else (),
            emails=[user.email] if user.email else (),
        ).masked_text
        clean_search_q = re.sub(r"\[已脱敏[^\]]+\]", "", masked_q).strip() or masked_q

        # Course-isolated vector retrieval (Top-K=5, cosine >= 0.35)
        retrieved = vector_retriever.search(
            course_id=course.id,
            query=clean_search_q,
            top_k=req.top_k or settings.RAG_TOP_K,
            similarity_threshold=settings.RAG_SIMILARITY_THRESHOLD,
        )
        citations = _dedup_citations(retrieved)

        context_block = ""
        if retrieved:
            parts = []
            for idx, ch in enumerate(retrieved, start=1):
                parts.append(
                    f"[资料{idx}] 来源：《{ch.file_name}》（{ch.page_or_section}）\n{ch.text}"
                )
            context_block = "\n\n".join(parts)

        system_prompt = (
            f"你是课程《{course.title}》的专属 AI 导学助教。请基于本课程教学资料准确、清晰、分点回答学生问题。\n"
            + (
                "以下是从本课程知识库检索到的高相关资料切片，请优先依据这些资料作答，并在适当位置标注资料出处：\n\n"
                f"{context_block}"
                if context_block
                else "当前未在《" + course.title + "》的已索引课件中检索到高相关切片。请结合课程通识知识严谨解答，并在末尾温和提示学生：本次回答未命中本课课件引用，建议结合教材或向任课教师确认。"
            )
        )

        llm_messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for hm in recent_msgs:
            if hm.role in ("user", "assistant"):
                hm_masked = PiiMasker.mask(
                    hm.content,
                    real_names=[user.real_name] if user.real_name else (),
                    usernames=[user.username] if user.username else (),
                    user_codes=[user.user_code] if user.user_code else (),
                ).masked_text
                llm_messages.append({"role": hm.role, "content": hm_masked[:1500]})
        llm_messages.append({"role": "user", "content": masked_q})

        session_id = sess.id

        async def _stream() -> AsyncIterator[str]:
            parts: list[str] = []
            usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            try:
                async for ev in llm_client.stream_chat(llm_messages, temperature=0.35, max_tokens=2048):
                    if ev.event_type == "delta" and ev.content:
                        parts.append(ev.content)
                        yield format_sse_event("delta", {"content": ev.content})
                    elif ev.event_type == "usage" and ev.usage:
                        usage = ev.usage

                yield format_sse_event("citations", {"sources": citations})

                full_reply = "".join(parts).strip()
                assistant_msg = AiChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=full_reply,
                    citations_json=citations,
                    token_usage=int(usage.get("total_tokens", 0)),
                )
                db.add(assistant_msg)
                s_obj = db.get(AiChatSession, session_id)
                if s_obj is not None:
                    s_obj.updated_at = datetime.now()
                db.commit()
                db.refresh(assistant_msg)

                yield format_sse_event(
                    "done",
                    {
                        "session_id": session_id,
                        "message_id": assistant_msg.id,
                        "usage": usage,
                    },
                )
            except AppException as exc:
                yield format_sse_event("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:
                yield format_sse_event(
                    "error",
                    {
                        "code": ErrorCode.AI_SERVICE_UNAVAILABLE,
                        "message": f"AI 导学回答中断，请稍后重试（{type(exc).__name__}）",
                    },
                )

        return _stream()

    @staticmethod
    def prepare_tutor_summarize_stream(
        db: Session,
        user: User,
        req: AiTutorSummarizeRequest,
    ) -> AsyncIterator[str]:
        course = verify_course_access(db, user, req.course_id, require_manage=False)
        if req.resource_id is None and req.chapter_id is None:
            raise AppException(ErrorCode.PARAM_INVALID, "请至少选择一个课件资源或课程章节进行总结")

        target_label = course.title
        target_res: CourseResource | None = None
        if req.resource_id is not None:
            target_res = db.get(CourseResource, req.resource_id)
            if target_res is None or target_res.course_id != course.id:
                raise AppException(ErrorCode.NOT_FOUND, "目标教学资源不存在或不属于当前课程")
            target_label = target_res.title
        if req.chapter_id is not None:
            ch = db.get(Chapter, req.chapter_id)
            if ch is None or ch.course_id != course.id:
                raise AppException(ErrorCode.NOT_FOUND, "目标章节不存在或不属于当前课程")
            if target_res is None:
                target_label = ch.title

        chunks = vector_retriever.get_chunks_by_filter(
            course_id=course.id,
            resource_id=req.resource_id,
            chapter_id=req.chapter_id,
            limit=24,
        )

        # Fallback: parse target resource(s) on-the-fly if not indexed yet
        if not chunks:
            fallback_resources: list[CourseResource] = []
            if target_res is not None:
                fallback_resources = [target_res]
            elif req.chapter_id is not None:
                fallback_resources = list(
                    db.scalars(
                        select(CourseResource).where(
                            CourseResource.course_id == course.id,
                            CourseResource.chapter_id == req.chapter_id,
                        )
                    ).all()
                )
            for fr in fallback_resources:
                disk_path = None
                if fr.file_path:
                    try:
                        disk_path = resolve_safe_path(fr.file_path)
                    except AppException:
                        disk_path = None
                parsed = DocumentParser.parse_resource(
                    file_path=disk_path,
                    file_name=fr.file_name,
                    resource_type=fr.resource_type,
                    transcript_text=fr.transcript_text,
                    chunk_size=settings.RAG_CHUNK_SIZE,
                    chunk_overlap=settings.RAG_CHUNK_OVERLAP,
                )
                for c in parsed.chunks[:12]:
                    chunks.append(
                        RetrievedChunk(
                            chunk_id=f"live_{fr.id}_{c.chunk_index}",
                            text=c.text,
                            course_id=fr.course_id,
                            resource_id=fr.id,
                            chapter_id=fr.chapter_id,
                            file_name=fr.file_name,
                            page_or_section=c.page_or_section,
                            similarity=1.0,
                        )
                    )

        if not chunks:
            raise AppException(
                ErrorCode.PARAM_INVALID,
                "所选课件或章节暂无可提取的文本内容，请确认资源已完成文本索引或包含讲稿文本",
            )

        citations = _dedup_citations(chunks)
        joined_text = "\n\n".join(
            f"[{c.file_name} - {c.page_or_section}]\n{c.text}" for c in chunks[:18]
        )
        truncated_ctx, _ = truncate_head_tail(joined_text, max_chars=9000)

        sess = AiTeachingService._resolve_or_create_session(
            db,
            user,
            course.id,
            req.session_id,
            "summary",
            f"内容总结：{target_label}"[:200],
        )
        user_msg = AiChatMessage(
            session_id=sess.id,
            role="user",
            content=f"请总结《{target_label}》的核心内容"
            + (f"（侧重点：{req.focus_prompt}）" if req.focus_prompt else ""),
            token_usage=0,
        )
        db.add(user_msg)
        sess.updated_at = datetime.now()
        db.commit()

        llm_messages = [
            {
                "role": "system",
                "content": (
                    f"你是课程《{course.title}》的智能学习助教。请基于提供的课件切片，输出结构清晰的 Markdown 学习总结，"
                    "包含：1. 核心知识框架；2. 关键概念与公式/原理；3. 易错点与复习建议。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"总结目标：{target_label}\n"
                    + (f"补充要求：{req.focus_prompt}\n" if req.focus_prompt else "")
                    + f"\n以下是课件原文切片：\n\n{truncated_ctx}"
                ),
            },
        ]
        session_id = sess.id

        async def _stream() -> AsyncIterator[str]:
            parts: list[str] = []
            usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            try:
                async for ev in llm_client.stream_chat(llm_messages, temperature=0.3, max_tokens=2200):
                    if ev.event_type == "delta" and ev.content:
                        parts.append(ev.content)
                        yield format_sse_event("delta", {"content": ev.content})
                    elif ev.event_type == "usage" and ev.usage:
                        usage = ev.usage

                yield format_sse_event("citations", {"sources": citations})

                full_reply = "".join(parts).strip()
                assistant_msg = AiChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=full_reply,
                    citations_json=citations,
                    token_usage=int(usage.get("total_tokens", 0)),
                )
                db.add(assistant_msg)
                s_obj = db.get(AiChatSession, session_id)
                if s_obj is not None:
                    s_obj.updated_at = datetime.now()
                db.commit()
                db.refresh(assistant_msg)

                yield format_sse_event(
                    "done",
                    {
                        "session_id": session_id,
                        "message_id": assistant_msg.id,
                        "usage": usage,
                    },
                )
            except AppException as exc:
                yield format_sse_event("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:
                yield format_sse_event(
                    "error",
                    {
                        "code": ErrorCode.AI_SERVICE_UNAVAILABLE,
                        "message": f"课件内容总结中断，请稍后重试（{type(exc).__name__}）",
                    },
                )

        return _stream()

    # -------------------- Study Notes --------------------
    @staticmethod
    def _serialize_note(db: Session, note: StudyNote) -> dict[str, Any]:
        c = db.get(Course, note.course_id)
        ch = db.get(Chapter, note.chapter_id) if note.chapter_id else None
        kp = db.get(KnowledgePoint, note.knowledge_point_id) if note.knowledge_point_id else None
        return NoteResponse(
            id=note.id,
            student_id=note.student_id,
            course_id=note.course_id,
            course_title=c.title if c else None,
            chapter_id=note.chapter_id,
            chapter_title=ch.title if ch else None,
            knowledge_point_id=note.knowledge_point_id,
            knowledge_point_name=kp.name if kp else None,
            source_type=note.source_type,
            title=note.title,
            content_md=note.content_md,
            created_at=note.created_at,
            updated_at=note.updated_at,
        ).model_dump()

    @staticmethod
    def _validate_note_refs(
        db: Session, course_id: int, chapter_id: int | None, knowledge_point_id: int | None
    ) -> tuple[int | None, int | None]:
        resolved_ch = chapter_id
        if knowledge_point_id is not None:
            kp = db.get(KnowledgePoint, knowledge_point_id)
            if kp is None or kp.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选知识点不存在或不属于当前课程")
            if resolved_ch is None:
                resolved_ch = kp.chapter_id
        if resolved_ch is not None:
            ch = db.get(Chapter, resolved_ch)
            if ch is None or ch.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "所选章节不存在或不属于当前课程")
        return resolved_ch, knowledge_point_id

    @staticmethod
    def create_note_from_ai(db: Session, student: User, req: NoteFromAiRequest) -> dict[str, Any]:
        course = verify_course_access(db, student, req.course_id, require_manage=False)
        ch_id, kp_id = AiTeachingService._validate_note_refs(
            db, course.id, req.chapter_id, req.knowledge_point_id
        )

        title = (req.title or "").strip()
        content_md = (req.content_md or "").strip()

        if req.message_id is not None and not content_md:
            msg = db.get(AiChatMessage, req.message_id)
            if msg is None:
                raise AppException(ErrorCode.NOT_FOUND, "指定的 AI 对话消息不存在")
            sess = db.get(AiChatSession, msg.session_id)
            if sess is None or sess.user_id != student.id or sess.course_id != course.id:
                raise AppException(ErrorCode.FORBIDDEN, "无权将该 AI 消息转为笔记")

            prev_user = db.scalar(
                select(AiChatMessage)
                .where(
                    AiChatMessage.session_id == msg.session_id,
                    AiChatMessage.role == "user",
                    AiChatMessage.id < msg.id,
                )
                .order_by(AiChatMessage.id.desc())
                .limit(1)
            )
            parts: list[str] = []
            if prev_user and req.source_type == "ai_qa":
                parts.append(f"## 问题\n\n{prev_user.content}\n")
                parts.append(f"## AI 解答\n\n{msg.content}\n")
            else:
                parts.append(msg.content)

            if isinstance(msg.citations_json, list) and msg.citations_json:
                ref_lines = [
                    f"- 《{c.get('file_name', '')}》{c.get('page_or_section', '')}"
                    for c in msg.citations_json
                ]
                parts.append("\n## 参考课件出处\n\n" + "\n".join(ref_lines))
            content_md = "\n".join(parts).strip()
            if not title:
                title = (
                    (prev_user.content[:36] if prev_user else sess.title)
                    or f"《{course.title}》AI 学习笔记"
                )
        elif req.session_id is not None and not content_md:
            sess = db.get(AiChatSession, req.session_id)
            if sess is None or sess.user_id != student.id or sess.course_id != course.id:
                raise AppException(ErrorCode.FORBIDDEN, "无权将该 AI 会话转为笔记")
            msgs = list(
                db.scalars(
                    select(AiChatMessage)
                    .where(AiChatMessage.session_id == sess.id)
                    .order_by(AiChatMessage.id.asc())
                ).all()
            )
            if not msgs:
                raise AppException(ErrorCode.PARAM_INVALID, "该会话暂无对话内容，无法生成笔记")
            lines = [f"# {sess.title}\n"]
            for m in msgs:
                prefix = "### 提问" if m.role == "user" else "### AI 解答"
                lines.append(f"{prefix}\n\n{m.content}\n")
            content_md = "\n".join(lines).strip()
            if not title:
                title = sess.title

        if not content_md:
            raise AppException(ErrorCode.PARAM_INVALID, "请提供笔记内容或指定有效的 AI 消息/会话")
        if not title:
            title = f"《{course.title}》{'课件总结笔记' if req.source_type == 'ai_summary' else 'AI 导学笔记'}"

        note = StudyNote(
            student_id=student.id,
            course_id=course.id,
            chapter_id=ch_id,
            knowledge_point_id=kp_id,
            source_type=req.source_type,
            title=title[:200],
            content_md=content_md,
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        return AiTeachingService._serialize_note(db, note)

    @staticmethod
    def list_notes(
        db: Session,
        student: User,
        *,
        course_id: int | None = None,
        chapter_id: int | None = None,
        source_type: str | None = None,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        stmt = select(StudyNote).where(StudyNote.student_id == student.id)
        count_stmt = select(func.count(StudyNote.id)).where(StudyNote.student_id == student.id)
        filters = []
        if course_id is not None:
            filters.append(StudyNote.course_id == course_id)
        if chapter_id is not None:
            filters.append(StudyNote.chapter_id == chapter_id)
        if source_type:
            filters.append(StudyNote.source_type == source_type)
        if keyword and keyword.strip():
            kw = f"%{keyword.strip()}%"
            filters.append((StudyNote.title.ilike(kw)) | (StudyNote.content_md.ilike(kw)))
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = int(db.scalar(count_stmt) or 0)
        rows = list(
            db.scalars(
                stmt.order_by(StudyNote.updated_at.desc(), StudyNote.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )
        return {
            "items": [AiTeachingService._serialize_note(db, n) for n in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }

    @staticmethod
    def create_note(db: Session, student: User, req: NoteCreateRequest) -> dict[str, Any]:
        course = verify_course_access(db, student, req.course_id, require_manage=False)
        ch_id, kp_id = AiTeachingService._validate_note_refs(
            db, course.id, req.chapter_id, req.knowledge_point_id
        )
        note = StudyNote(
            student_id=student.id,
            course_id=course.id,
            chapter_id=ch_id,
            knowledge_point_id=kp_id,
            source_type="manual",
            title=req.title,
            content_md=req.content_md,
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        return AiTeachingService._serialize_note(db, note)

    @staticmethod
    def get_note(db: Session, student: User, note_id: int) -> dict[str, Any]:
        note = db.get(StudyNote, note_id)
        if note is None:
            raise AppException(ErrorCode.NOT_FOUND, "学习笔记不存在")
        if note.student_id != student.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权访问他人的学习笔记")
        return AiTeachingService._serialize_note(db, note)

    @staticmethod
    def update_note(
        db: Session, student: User, note_id: int, req: NoteUpdateRequest
    ) -> dict[str, Any]:
        note = db.get(StudyNote, note_id)
        if note is None:
            raise AppException(ErrorCode.NOT_FOUND, "学习笔记不存在")
        if note.student_id != student.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权修改他人的学习笔记")

        data = req.model_dump(exclude_unset=True)
        if "chapter_id" in data or "knowledge_point_id" in data:
            new_ch = data.get("chapter_id", note.chapter_id)
            new_kp = data.get("knowledge_point_id", note.knowledge_point_id)
            new_ch, new_kp = AiTeachingService._validate_note_refs(db, note.course_id, new_ch, new_kp)
            note.chapter_id = new_ch
            note.knowledge_point_id = new_kp
        if "title" in data and data["title"] is not None:
            note.title = data["title"]
        if "content_md" in data and data["content_md"] is not None:
            note.content_md = data["content_md"]
        note.updated_at = datetime.now()
        db.add(note)
        db.commit()
        db.refresh(note)
        return AiTeachingService._serialize_note(db, note)

    @staticmethod
    def delete_note(db: Session, student: User, note_id: int) -> dict[str, Any]:
        note = db.get(StudyNote, note_id)
        if note is None:
            raise AppException(ErrorCode.NOT_FOUND, "学习笔记不存在")
        if note.student_id != student.id:
            raise AppException(ErrorCode.FORBIDDEN, "无权删除他人的学习笔记")
        db.delete(note)
        db.commit()
        return {"deleted_id": note_id}

    # =========================================================================
    # (e) Dual-Source Wrong Question Diagnosis, Practice & AI Analysis
    # =========================================================================
    @staticmethod
    def get_wrong_questions_diagnosis(
        db: Session, student: User, course_id: int
    ) -> dict[str, Any]:
        course = verify_course_access(db, student, course_id, require_manage=False)

        # Source 1: wrong_questions (all for listing, is_mastered=False for weak stats)
        wq_rows = db.execute(
            select(WrongQuestion, Question, KnowledgePoint, Chapter)
            .join(Question, Question.id == WrongQuestion.question_id)
            .join(KnowledgePoint, KnowledgePoint.id == WrongQuestion.knowledge_point_id)
            .join(Chapter, Chapter.id == KnowledgePoint.chapter_id)
            .where(
                WrongQuestion.student_id == student.id,
                WrongQuestion.course_id == course.id,
            )
            .order_by(
                WrongQuestion.is_mastered.asc(),
                WrongQuestion.wrong_count.desc(),
                WrongQuestion.last_wrong_at.desc(),
            )
        ).all()

        # Source 2: published homeworks with score rate < 0.70 and knowledge_point_id set
        hw_rows = db.execute(
            select(HomeworkSubmission, Homework, KnowledgePoint, Chapter)
            .join(Homework, Homework.id == HomeworkSubmission.homework_id)
            .join(KnowledgePoint, KnowledgePoint.id == Homework.knowledge_point_id)
            .join(Chapter, Chapter.id == KnowledgePoint.chapter_id)
            .where(
                HomeworkSubmission.student_id == student.id,
                Homework.course_id == course.id,
                HomeworkSubmission.status == "published",
                HomeworkSubmission.final_score.is_not(None),
                Homework.knowledge_point_id.is_not(None),
            )
            .order_by(HomeworkSubmission.published_at.desc(), HomeworkSubmission.id.desc())
        ).all()

        weak_kp_buckets: dict[int, dict[str, Any]] = {}
        wrong_questions_out: list[dict[str, Any]] = []
        unmastered_wrong_count = 0

        for wq, q, kp, ch in wq_rows:
            wrong_questions_out.append(
                {
                    "id": wq.id,
                    "question_id": q.id,
                    "question_type": q.question_type,
                    "difficulty": q.difficulty,
                    "stem": q.stem,
                    "options_json": q.options_json,
                    "answer_json": q.answer_json,
                    "analysis": q.analysis,
                    "last_wrong_answer_json": wq.last_wrong_answer_json,
                    "source_type": wq.source_type,
                    "wrong_count": int(wq.wrong_count),
                    "is_mastered": bool(wq.is_mastered),
                    "ai_diagnosis": wq.ai_diagnosis,
                    "knowledge_point_id": kp.id,
                    "knowledge_point_name": kp.name,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "last_wrong_at": wq.last_wrong_at,
                }
            )
            if not wq.is_mastered:
                unmastered_wrong_count += 1
                b = weak_kp_buckets.setdefault(
                    kp.id,
                    {
                        "knowledge_point_id": kp.id,
                        "knowledge_point_name": kp.name,
                        "difficulty": kp.difficulty,
                        "chapter_id": ch.id,
                        "chapter_title": ch.title,
                        "unmastered_quiz_count": 0,
                        "weak_homework_count": 0,
                        "total_wrong_times": 0,
                        "sources": set(),
                        "latest_wrong_at": wq.last_wrong_at,
                    },
                )
                b["unmastered_quiz_count"] += 1
                b["total_wrong_times"] += int(wq.wrong_count or 1)
                b["sources"].add("quiz")
                if wq.last_wrong_at and (b["latest_wrong_at"] is None or wq.last_wrong_at > b["latest_wrong_at"]):
                    b["latest_wrong_at"] = wq.last_wrong_at

        weak_homeworks_out: list[dict[str, Any]] = []
        for sub, hw, kp, ch in hw_rows:
            max_s = float(hw.max_score or 0)
            if max_s <= 0:
                continue
            final_s = float(sub.final_score)
            rate = final_s / max_s
            if rate >= 0.70:
                continue
            event_at = sub.published_at or sub.submitted_at
            weak_homeworks_out.append(
                {
                    "homework_id": hw.id,
                    "submission_id": sub.id,
                    "title": hw.title,
                    "knowledge_point_id": kp.id,
                    "knowledge_point_name": kp.name,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "final_score": final_s,
                    "max_score": max_s,
                    "score_rate": round(rate * 100.0, 1),
                    "teacher_comment": sub.teacher_comment,
                    "published_at": event_at,
                }
            )
            b = weak_kp_buckets.setdefault(
                kp.id,
                {
                    "knowledge_point_id": kp.id,
                    "knowledge_point_name": kp.name,
                    "difficulty": kp.difficulty,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "unmastered_quiz_count": 0,
                    "weak_homework_count": 0,
                    "total_wrong_times": 0,
                    "sources": set(),
                    "latest_wrong_at": event_at,
                },
            )
            b["weak_homework_count"] += 1
            b["total_wrong_times"] += 1
            b["sources"].add("homework")
            if event_at and (b["latest_wrong_at"] is None or event_at > b["latest_wrong_at"]):
                b["latest_wrong_at"] = event_at

        # Attach recommended resources & practice question count per weak KP
        weak_kp_ids = list(weak_kp_buckets.keys())
        weak_chapter_ids = list({b["chapter_id"] for b in weak_kp_buckets.values()})

        course_res_list: list[CourseResource] = []
        if weak_chapter_ids or weak_kp_ids:
            course_res_list = list(
                db.scalars(
                    select(CourseResource).where(CourseResource.course_id == course.id)
                ).all()
            )
        kp_q_counts: dict[int, int] = {}
        if weak_kp_ids:
            kp_q_counts = dict(
                db.execute(
                    select(Question.knowledge_point_id, func.count(Question.id))
                    .where(
                        Question.course_id == course.id,
                        Question.knowledge_point_id.in_(weak_kp_ids),
                    )
                    .group_by(Question.knowledge_point_id)
                ).all()
            )

        weak_kps_out: list[dict[str, Any]] = []
        for b in weak_kp_buckets.values():
            kp_id = b["knowledge_point_id"]
            ch_id = b["chapter_id"]
            # Prefer resources directly linked to this KP, then resources in the same chapter
            matched_res = [
                r for r in course_res_list if r.knowledge_point_id == kp_id
            ] + [
                r
                for r in course_res_list
                if r.knowledge_point_id != kp_id and r.chapter_id == ch_id
            ]
            rec_resources = [
                {
                    "id": r.id,
                    "title": r.title,
                    "resource_type": r.resource_type,
                    "file_name": r.file_name,
                    "chapter_id": r.chapter_id,
                    "knowledge_point_id": r.knowledge_point_id,
                }
                for r in matched_res[:5]
            ]
            weak_kps_out.append(
                {
                    "knowledge_point_id": kp_id,
                    "knowledge_point_name": b["knowledge_point_name"],
                    "difficulty": b["difficulty"],
                    "chapter_id": ch_id,
                    "chapter_title": b["chapter_title"],
                    "unmastered_quiz_count": b["unmastered_quiz_count"],
                    "weak_homework_count": b["weak_homework_count"],
                    "total_wrong_times": b["total_wrong_times"],
                    "sources": sorted(b["sources"]),
                    "latest_wrong_at": b["latest_wrong_at"],
                    "practice_question_count": int(kp_q_counts.get(kp_id, 0)),
                    "recommended_resources": rec_resources,
                }
            )
        weak_kps_out.sort(key=lambda x: (-x["total_wrong_times"], x["knowledge_point_id"]))

        return {
            "course_id": course.id,
            "course_title": course.title,
            "summary": {
                "weak_kp_count": len(weak_kps_out),
                "unmastered_wrong_count": unmastered_wrong_count,
                "weak_homework_count": len(weak_homeworks_out),
                "total_wrong_times": sum(x["total_wrong_times"] for x in weak_kps_out),
            },
            "weak_knowledge_points": weak_kps_out,
            "wrong_questions": wrong_questions_out,
            "weak_homeworks": weak_homeworks_out,
        }

    @staticmethod
    def get_targeted_practice(
        db: Session,
        student: User,
        course_id: int,
        *,
        knowledge_point_id: int | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        verify_course_access(db, student, course_id, require_manage=False)

        target_kp_ids: list[int] = []
        if knowledge_point_id is not None:
            kp = db.get(KnowledgePoint, knowledge_point_id)
            if kp is None or kp.course_id != course_id:
                raise AppException(ErrorCode.NOT_FOUND, "所选知识点不存在或不属于当前课程")
            target_kp_ids = [kp.id]
        else:
            diag = AiTeachingService.get_wrong_questions_diagnosis(db, student, course_id)
            target_kp_ids = [w["knowledge_point_id"] for w in diag["weak_knowledge_points"]]

        if not target_kp_ids:
            return {"course_id": course_id, "knowledge_point_ids": [], "items": [], "total": 0}

        wrong_map = {
            wq.question_id: wq
            for wq in db.scalars(
                select(WrongQuestion).where(
                    WrongQuestion.student_id == student.id,
                    WrongQuestion.course_id == course_id,
                )
            ).all()
        }

        q_rows = db.execute(
            select(Question, KnowledgePoint, Chapter)
            .join(KnowledgePoint, KnowledgePoint.id == Question.knowledge_point_id)
            .join(Chapter, Chapter.id == Question.chapter_id)
            .where(
                Question.course_id == course_id,
                Question.knowledge_point_id.in_(target_kp_ids),
            )
        ).all()

        # Prioritize unmastered wrong questions first, then same-KP sibling questions
        def _priority(row: tuple[Question, KnowledgePoint, Chapter]) -> tuple[int, int]:
            q = row[0]
            wq = wrong_map.get(q.id)
            if wq is not None and not wq.is_mastered:
                return (0, -int(wq.wrong_count))
            if wq is None:
                return (1, q.id)
            return (2, q.id)

        sorted_rows = sorted(q_rows, key=_priority)[:limit]
        items = []
        for q, kp, ch in sorted_rows:
            wq = wrong_map.get(q.id)
            items.append(
                {
                    "question_id": q.id,
                    "course_id": q.course_id,
                    "chapter_id": ch.id,
                    "chapter_title": ch.title,
                    "knowledge_point_id": kp.id,
                    "knowledge_point_name": kp.name,
                    "question_type": q.question_type,
                    "difficulty": q.difficulty,
                    "stem": q.stem,
                    "options_json": q.options_json,
                    "is_from_wrong_book": wq is not None,
                    "wrong_question_id": wq.id if wq else None,
                    "wrong_count": int(wq.wrong_count) if wq else 0,
                    "is_mastered": bool(wq.is_mastered) if wq else False,
                }
            )
        return {
            "course_id": course_id,
            "knowledge_point_ids": target_kp_ids,
            "items": items,
            "total": len(items),
        }

    @staticmethod
    def check_practice_answer(
        db: Session, student: User, req: PracticeCheckRequest
    ) -> dict[str, Any]:
        q = db.get(Question, req.question_id)
        if q is None:
            raise AppException(ErrorCode.NOT_FOUND, "练习题目不存在")
        verify_course_access(db, student, q.course_id, require_manage=False)

        if q.question_type in ("single_choice", "multi_choice", "true_false"):
            is_correct = _evaluate_objective_answer(
                q.question_type, q.answer_json, req.student_answer_json
            )
        else:
            if req.self_assessed_correct is not None:
                is_correct = bool(req.self_assessed_correct)
            else:
                expected_str = str(q.answer_json or "").strip().lower()
                stu_str = (
                    str(req.student_answer_json.get("answer", "")).strip().lower()
                    if isinstance(req.student_answer_json, dict)
                    else str(req.student_answer_json or "").strip().lower()
                )
                is_correct = bool(stu_str) and (
                    stu_str == expected_str
                    or (len(expected_str) >= 4 and expected_str in stu_str)
                    or (len(stu_str) >= 4 and stu_str in expected_str)
                )

        now = datetime.now()
        wq = db.scalar(
            select(WrongQuestion).where(
                WrongQuestion.student_id == student.id,
                WrongQuestion.question_id == q.id,
            )
        )

        if is_correct:
            if wq is not None and req.mark_mastered_if_correct:
                wq.is_mastered = True
                wq.updated_at = now
                db.add(wq)
                db.commit()
                db.refresh(wq)
        else:
            if wq is None:
                wq = WrongQuestion(
                    student_id=student.id,
                    course_id=q.course_id,
                    knowledge_point_id=q.knowledge_point_id,
                    question_id=q.id,
                    source_type="practice",
                    last_wrong_answer_json=req.student_answer_json,
                    wrong_count=1,
                    is_mastered=False,
                    last_wrong_at=now,
                    updated_at=now,
                )
                db.add(wq)
            else:
                wq.last_wrong_answer_json = req.student_answer_json
                wq.wrong_count = int(wq.wrong_count or 0) + 1
                wq.is_mastered = False
                wq.last_wrong_at = now
                wq.updated_at = now
                db.add(wq)
            db.commit()
            db.refresh(wq)

        return {
            "question_id": q.id,
            "is_correct": is_correct,
            "answer_json": q.answer_json,
            "analysis": q.analysis,
            "wrong_question_id": wq.id if wq else None,
            "is_mastered": bool(wq.is_mastered) if wq else is_correct,
            "wrong_count": int(wq.wrong_count) if wq else 0,
        }

    @staticmethod
    def prepare_wrong_analysis_stream(
        db: Session,
        student: User,
        req: AiWrongAnalysisRequest,
    ) -> AsyncIterator[str]:
        course = verify_course_access(db, student, req.course_id, require_manage=False)

        wq: WrongQuestion | None = None
        question: Question | None = None
        weak_hw: Homework | None = None
        weak_sub: HomeworkSubmission | None = None
        kp_name = ""
        ch_title = ""
        prompt_subject = ""
        rag_query = ""

        if req.wrong_question_id is not None:
            wq = db.get(WrongQuestion, req.wrong_question_id)
            if wq is None or wq.student_id != student.id or wq.course_id != course.id:
                raise AppException(ErrorCode.NOT_FOUND, "错题记录不存在")
            question = db.get(Question, wq.question_id)
        elif req.question_id is not None:
            question = db.get(Question, req.question_id)
            if question is None or question.course_id != course.id:
                raise AppException(ErrorCode.NOT_FOUND, "题目不存在或不属于当前课程")
            wq = db.scalar(
                select(WrongQuestion).where(
                    WrongQuestion.student_id == student.id,
                    WrongQuestion.question_id == question.id,
                )
            )
        elif req.homework_id is not None:
            weak_hw = db.get(Homework, req.homework_id)
            if weak_hw is None or weak_hw.course_id != course.id:
                raise AppException(ErrorCode.NOT_FOUND, "目标作业不存在或不属于当前课程")
            weak_sub = db.scalar(
                select(HomeworkSubmission).where(
                    HomeworkSubmission.homework_id == weak_hw.id,
                    HomeworkSubmission.student_id == student.id,
                )
            )
        else:
            raise AppException(ErrorCode.PARAM_INVALID, "请指定需要解析的错题或薄弱作业")

        if question is not None:
            kp = db.get(KnowledgePoint, question.knowledge_point_id)
            ch = db.get(Chapter, question.chapter_id)
            kp_name = kp.name if kp else ""
            ch_title = ch.title if ch else ""
            rag_query = f"{kp_name} {question.stem}"
            prompt_subject = (
                f"【题型】{question.question_type}（难度：{question.difficulty}）\n"
                f"【所属章节/知识点】{ch_title} / {kp_name}\n"
                f"【题干】{question.stem}\n"
                f"【选项】{json.dumps(question.options_json, ensure_ascii=False) if question.options_json else '无'}\n"
                f"【标准答案】{json.dumps(question.answer_json, ensure_ascii=False)}\n"
                f"【学生最近错误作答】{json.dumps(wq.last_wrong_answer_json, ensure_ascii=False) if wq else '未记录'}\n"
                f"【原题解析】{question.analysis or '暂无'}"
            )
            title_hint = f"错因解析：{kp_name or question.stem[:24]}"
        else:
            assert weak_hw is not None
            kp = db.get(KnowledgePoint, weak_hw.knowledge_point_id) if weak_hw.knowledge_point_id else None
            ch = db.get(Chapter, weak_hw.chapter_id) if weak_hw.chapter_id else None
            kp_name = kp.name if kp else ""
            ch_title = ch.title if ch else ""
            rag_query = f"{kp_name} {weak_hw.title} {weak_hw.description[:200]}"
            stu_ans_raw = (weak_sub.extracted_text or weak_sub.content_text or "") if weak_sub else ""
            stu_ans_masked = PiiMasker.mask(
                stu_ans_raw[:3000],
                real_names=[student.real_name] if student.real_name else (),
                usernames=[student.username] if student.username else (),
                user_codes=[student.user_code] if student.user_code else (),
                phones=[student.phone] if student.phone else (),
                emails=[student.email] if student.email else (),
            ).masked_text
            prompt_subject = (
                f"【薄弱作业】{weak_hw.title}\n"
                f"【所属章节/知识点】{ch_title} / {kp_name}\n"
                f"【作业要求】{weak_hw.description[:800]}\n"
                f"【参考答案】{(weak_hw.reference_answer or '未提供')[:800]}\n"
                f"【得分情况】{float(weak_sub.final_score) if (weak_sub and weak_sub.final_score is not None) else '未知'} / {float(weak_hw.max_score)}\n"
                f"【教师评语】{(weak_sub.teacher_comment if weak_sub else None) or '无'}\n"
                f"【学生作答节选（已脱敏）】{stu_ans_masked or '无'}"
            )
            title_hint = f"薄弱作业诊断：{weak_hw.title[:28]}"

        retrieved = vector_retriever.search(
            course_id=course.id,
            query=rag_query,
            top_k=settings.RAG_TOP_K,
            similarity_threshold=settings.RAG_SIMILARITY_THRESHOLD,
        )
        citations = _dedup_citations(retrieved)
        ctx = "\n\n".join(
            f"[资料{i}] 《{c.file_name}》（{c.page_or_section}）\n{c.text}"
            for i, c in enumerate(retrieved, start=1)
        )

        sess = AiTeachingService._resolve_or_create_session(
            db, student, course.id, req.session_id, "wrong_diagnosis", title_hint
        )
        user_msg = AiChatMessage(
            session_id=sess.id,
            role="user",
            content=f"请帮我诊断分析：{title_hint}",
            token_usage=0,
        )
        db.add(user_msg)
        sess.updated_at = datetime.now()
        db.commit()

        llm_messages = [
            {
                "role": "system",
                "content": (
                    f"你是课程《{course.title}》的错题诊断专家。请用清晰、鼓励性的 Markdown 给出：\n"
                    "1. **错误根因剖析**（指出思维误区或概念混淆点）；\n"
                    "2. **正确解题思路与步骤**；\n"
                    "3. **关联知识点复习建议与防错口诀**。\n"
                    + (f"\n可参考本课程课件资料：\n{ctx}" if ctx else "")
                ),
            },
            {"role": "user", "content": prompt_subject},
        ]
        session_id = sess.id
        wrong_question_id = wq.id if wq is not None else None

        async def _stream() -> AsyncIterator[str]:
            parts: list[str] = []
            usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
            try:
                async for ev in llm_client.stream_chat(llm_messages, temperature=0.35, max_tokens=2048):
                    if ev.event_type == "delta" and ev.content:
                        parts.append(ev.content)
                        yield format_sse_event("delta", {"content": ev.content})
                    elif ev.event_type == "usage" and ev.usage:
                        usage = ev.usage

                yield format_sse_event("citations", {"sources": citations})

                full_reply = "".join(parts).strip()
                assistant_msg = AiChatMessage(
                    session_id=session_id,
                    role="assistant",
                    content=full_reply,
                    citations_json=citations,
                    token_usage=int(usage.get("total_tokens", 0)),
                )
                db.add(assistant_msg)
                s_obj = db.get(AiChatSession, session_id)
                if s_obj is not None:
                    s_obj.updated_at = datetime.now()

                saved_to_diagnosis = False
                if wrong_question_id is not None and full_reply:
                    wq_obj = db.get(WrongQuestion, wrong_question_id)
                    if wq_obj is not None:
                        wq_obj.ai_diagnosis = full_reply
                        wq_obj.updated_at = datetime.now()
                        db.add(wq_obj)
                        saved_to_diagnosis = True

                db.commit()
                db.refresh(assistant_msg)

                yield format_sse_event(
                    "done",
                    {
                        "session_id": session_id,
                        "message_id": assistant_msg.id,
                        "wrong_question_id": wrong_question_id,
                        "saved_to_diagnosis": saved_to_diagnosis,
                        "usage": usage,
                    },
                )
            except AppException as exc:
                yield format_sse_event("error", {"code": exc.code, "message": exc.message})
            except Exception as exc:
                yield format_sse_event(
                    "error",
                    {
                        "code": ErrorCode.AI_SERVICE_UNAVAILABLE,
                        "message": f"AI 错因解析失败，请稍后重试（{type(exc).__name__}）",
                    },
                )

        return _stream()

    # ------------------------------------------------------------------
    # 6. Teacher AI Question Bank Parsing & Atomic Batch Import
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_question_type_alias(raw_type: Any) -> str:
        s = str(raw_type or "single_choice").strip().lower()
        mapping = {
            "single_choice": "single_choice",
            "single": "single_choice",
            "单选题": "single_choice",
            "单选": "single_choice",
            "选择题": "single_choice",
            "multi_choice": "multi_choice",
            "multiple_choice": "multi_choice",
            "multi": "multi_choice",
            "多选题": "multi_choice",
            "多选": "multi_choice",
            "true_false": "true_false",
            "judge": "true_false",
            "boolean": "true_false",
            "判断题": "true_false",
            "判断": "true_false",
            "short_answer": "short_answer",
            "essay": "short_answer",
            "qa": "short_answer",
            "简答题": "short_answer",
            "简答": "short_answer",
            "问答题": "short_answer",
            "计算题": "short_answer",
            "填空题": "short_answer",
        }
        return mapping.get(s, "single_choice")

    @staticmethod
    def _normalize_difficulty_alias(raw_diff: Any) -> str:
        s = str(raw_diff or "medium").strip().lower()
        mapping = {
            "easy": "easy",
            "简单": "easy",
            "基础": "easy",
            "易": "easy",
            "medium": "medium",
            "中等": "medium",
            "中": "medium",
            "hard": "hard",
            "困难": "hard",
            "进阶": "hard",
            "难": "hard",
        }
        return mapping.get(s, "medium")

    @staticmethod
    def _normalize_choice_options(raw_opts: Any) -> list[dict[str, str]]:
        cleaned: list[dict[str, str]] = []
        if isinstance(raw_opts, dict):
            for idx, (k, v) in enumerate(raw_opts.items()):
                key = str(k or chr(65 + idx)).strip().upper()[:10]
                text = str(v or "").strip()
                if text:
                    cleaned.append({"key": key, "text": text})
        elif isinstance(raw_opts, list):
            for idx, item in enumerate(raw_opts):
                default_key = chr(65 + idx)
                if isinstance(item, dict):
                    key = str(item.get("key") or item.get("label") or default_key).strip().upper()[:10]
                    text = str(item.get("text") or item.get("content") or item.get("value") or "").strip()
                else:
                    s = str(item or "").strip()
                    m = re.match(r"^([A-Za-z])[\.、:：\)\s]+(.*)$", s)
                    if m:
                        key = m.group(1).upper()
                        text = m.group(2).strip()
                    else:
                        key = default_key
                        text = s
                text = re.sub(rf"^{re.escape(key)}[\.、:：\)]\s*", "", text).strip()
                if text:
                    cleaned.append({"key": key, "text": text})
        seen: set[str] = set()
        final_opts: list[dict[str, str]] = []
        for idx, opt in enumerate(cleaned[:6]):
            k = opt["key"] if opt["key"] not in seen else chr(65 + idx)
            seen.add(k)
            final_opts.append({"key": k, "text": opt["text"]})
        return final_opts

    @staticmethod
    async def parse_questions_with_ai(
        db: Session,
        teacher: User,
        course_id: int,
        *,
        raw_text: str | None = None,
        file: UploadFile | None = None,
        default_chapter_id: int | None = None,
        default_knowledge_point_id: int | None = None,
        max_questions: int = 30,
    ) -> AiQuestionParseResponse:
        course = verify_course_access(db, teacher, course_id, require_manage=True)

        chapters = list(
            db.scalars(
                select(Chapter)
                .where(Chapter.course_id == course_id)
                .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
            ).all()
        )
        kps = list(
            db.scalars(
                select(KnowledgePoint)
                .where(KnowledgePoint.course_id == course_id)
                .order_by(KnowledgePoint.chapter_id.asc(), KnowledgePoint.sort_order.asc(), KnowledgePoint.id.asc())
            ).all()
        )
        ch_map = {c.id: c for c in chapters}
        kp_map = {k.id: k for k in kps}
        kps_by_ch: dict[int, list[KnowledgePoint]] = {}
        for k in kps:
            kps_by_ch.setdefault(k.chapter_id, []).append(k)

        if default_chapter_id is not None and default_chapter_id not in ch_map:
            raise AppException(ErrorCode.PARAM_INVALID, "指定的默认章节不属于当前课程")
        if default_knowledge_point_id is not None:
            if default_knowledge_point_id not in kp_map:
                raise AppException(ErrorCode.PARAM_INVALID, "指定的默认知识点不属于当前课程")
            if default_chapter_id is None:
                default_chapter_id = kp_map[default_knowledge_point_id].chapter_id

        file_text = ""
        source_name = "粘贴题目文本"
        global_warnings: list[str] = []

        if file is not None and file.filename:
            display_name = sanitize_display_filename(file.filename)
            ext = Path(display_name).suffix.lower()
            if ext not in HOMEWORK_ATTACHMENT_EXTENSIONS:
                raise AppException(
                    ErrorCode.FILE_INVALID,
                    f"暂不支持 '{ext or '未知'}' 格式试卷解析，请上传 DOCX、PDF、TXT 或 MD 文件",
                )
            raw_bytes = await file.read()
            if len(raw_bytes) > MAX_DOCUMENT_SIZE:
                raise AppException(ErrorCode.FILE_INVALID, "上传试卷文件不能超过 20MB")
            if not raw_bytes:
                raise AppException(ErrorCode.PARAM_INVALID, "上传的试卷文件为空")

            source_name = display_name
            with tempfile.TemporaryDirectory(prefix="ocms_qparse_") as tmp_dir:
                tmp_path = Path(tmp_dir) / f"upload{ext}"
                tmp_path.write_bytes(raw_bytes)
                parsed_doc = DocumentParser.parse_resource(
                    file_path=tmp_path,
                    file_name=display_name,
                    resource_type="handout",
                    chunk_size=4000,
                    chunk_overlap=0,
                )
                if parsed_doc.is_scanned_pdf:
                    if not (raw_text and raw_text.strip()):
                        raise AppException(
                            ErrorCode.PARAM_INVALID,
                            "检测到扫描版纯图片 PDF，无法直接提取题目文本，请上传可选中文本的 PDF/DOCX/TXT 或直接粘贴题目文本",
                        )
                    global_warnings.append("上传的 PDF 为扫描件无法提取文字，本次仅解析您粘贴的文本内容。")
                elif parsed_doc.chunks:
                    file_text = "\n\n".join(c.text for c in parsed_doc.chunks).strip()
                elif parsed_doc.error_message and not (raw_text and raw_text.strip()):
                    raise AppException(ErrorCode.PARAM_INVALID, parsed_doc.error_message)

        pasted = (raw_text or "").strip()
        if file_text and pasted:
            combined_text = f"{file_text}\n\n---\n\n{pasted}"
            source_name = f"{source_name} + 粘贴文本"
        else:
            combined_text = file_text or pasted

        if not combined_text.strip():
            raise AppException(ErrorCode.PARAM_INVALID, "请上传试卷文档（DOCX/PDF/TXT/MD）或粘贴原始题目文本")

        extracted_char_count = len(combined_text)
        parse_max_chars = 12000
        truncated_text, is_truncated = truncate_head_tail(combined_text, max_chars=parse_max_chars)
        if is_truncated:
            global_warnings.append(
                f"输入试卷文本超过 {parse_max_chars} 字符，已执行头尾保留截断，建议将超长试卷分批导入以免漏题。"
            )

        mask_res = PiiMasker.mask(truncated_text)
        safe_text = mask_res.masked_text

        catalog_lines: list[str] = []
        for c in chapters:
            c_kps = kps_by_ch.get(c.id, [])
            kp_desc = "、".join(f"{k.id}:{k.name}" for k in c_kps) if c_kps else "（暂无知识点）"
            catalog_lines.append(f"- 章节ID {c.id}《{c.title}》 -> 知识点：[{kp_desc}]")
        catalog_str = "\n".join(catalog_lines) if catalog_lines else "（当前课程尚未配置章节与知识点）"

        system_prompt = (
            f"你是高校课程《{course.title}》的智能题库结构化解析专家。"
            "请从用户提供的原始试卷或习题文本中提取题目，严格输出 JSON 对象，格式如下：\n"
            "{\n"
            '  "questions": [\n'
            "    {\n"
            '      "question_type": "single_choice|multi_choice|true_false|short_answer",\n'
            '      "stem": "完整清晰的题干（去除原题号如 1. 或 (1)）",\n'
            '      "options_json": [{"key": "A", "text": "选项内容"}],\n'
            '      "answer_json": "单选题为单个大写字母如A；多选题为字母数组如[\"A\",\"B\"]；判断题为布尔值true/false；简答题为参考答案文本",\n'
            '      "analysis": "题目解析或考点说明（原文本无解析时可简明补充）",\n'
            '      "difficulty": "easy|medium|hard",\n'
            '      "chapter_id": 匹配的最佳章节ID或null,\n'
            '      "knowledge_point_id": 匹配的最佳知识点ID或null\n'
            "    }\n"
            "  ]\n"
            "}\n"
            f"约束要求：\n"
            f"1. 最多提取 {max_questions} 道题；判断题 options_json 置 null 或标准正确/错误项，简答题 options_json 置 null。\n"
            "2. 仅从以下本课程已有章节与知识点 ID 中选择最匹配的归属（不要编造不存在的 ID）：\n"
            f"{catalog_str}\n"
            "3. 若原文本未明确给出某道题的答案，仍请尽力给出参考答案并在解析中注明“AI 推测答案，请教师核对”。"
        )
        user_prompt = f"请将以下原始试卷/习题文本解析为标准题库 JSON：\n\n{safe_text}"

        raw_obj, _usage, _model = await llm_client.generate_json(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.15,
            max_tokens=4000,
        )

        raw_items = raw_obj.get("questions") if isinstance(raw_obj, dict) else None
        if not isinstance(raw_items, list):
            if isinstance(raw_obj, dict) and isinstance(raw_obj.get("items"), list):
                raw_items = raw_obj["items"]
            else:
                raise AppException(
                    ErrorCode.AI_SERVICE_UNAVAILABLE,
                    "AI 未能识别出有效的题目列表，请检查输入文本是否包含题目内容后重试",
                )

        fallback_kp: KnowledgePoint | None = (
            kp_map.get(default_knowledge_point_id)
            if default_knowledge_point_id is not None
            else (kps_by_ch.get(default_chapter_id, [None])[0] if default_chapter_id else (kps[0] if kps else None))
        )
        fallback_ch_id: int | None = (
            default_chapter_id
            if default_chapter_id is not None
            else (fallback_kp.chapter_id if fallback_kp is not None else (chapters[0].id if chapters else None))
        )
        if not chapters or not kps:
            global_warnings.append("当前课程尚未配置完整的章节或知识点，请先前往「章节与资源」创建后再执行入库。")

        drafts: list[AiParsedQuestionDraft] = []
        for raw_q in raw_items[:max_questions]:
            if not isinstance(raw_q, dict):
                continue
            stem = str(raw_q.get("stem") or raw_q.get("question") or "").strip()
            if not stem:
                continue

            q_type = AiTeachingService._normalize_question_type_alias(raw_q.get("question_type") or raw_q.get("type"))
            diff = AiTeachingService._normalize_difficulty_alias(raw_q.get("difficulty"))
            analysis = str(raw_q.get("analysis") or raw_q.get("explanation") or "").strip()
            item_warnings: list[str] = []

            ai_kp_id = raw_q.get("knowledge_point_id")
            ai_ch_id = raw_q.get("chapter_id")
            resolved_kp_id: int | None = None
            resolved_ch_id: int | None = None

            try:
                if ai_kp_id is not None and int(ai_kp_id) in kp_map:
                    resolved_kp_id = int(ai_kp_id)
                    resolved_ch_id = kp_map[resolved_kp_id].chapter_id
            except (TypeError, ValueError):
                pass

            if resolved_kp_id is None:
                try:
                    if ai_ch_id is not None and int(ai_ch_id) in ch_map:
                        resolved_ch_id = int(ai_ch_id)
                        ch_kps = kps_by_ch.get(resolved_ch_id, [])
                        if ch_kps:
                            resolved_kp_id = ch_kps[0].id
                except (TypeError, ValueError):
                    pass

            if resolved_kp_id is None and fallback_kp is not None:
                resolved_kp_id = fallback_kp.id
                resolved_ch_id = fallback_kp.chapter_id
            elif resolved_ch_id is None:
                resolved_ch_id = fallback_ch_id

            if resolved_ch_id is None or resolved_kp_id is None:
                item_warnings.append("未匹配到所属章节或知识点，入库前请手动指定")

            raw_ans = raw_q.get("answer_json")
            if raw_ans is None:
                raw_ans = raw_q.get("answer")

            options_json: list[dict[str, Any]] | None = None
            answer_json: Any = None

            if q_type in ("single_choice", "multi_choice"):
                opts = AiTeachingService._normalize_choice_options(raw_q.get("options_json") or raw_q.get("options"))
                if len(opts) < 2:
                    opts = opts + [{"key": chr(65 + i), "text": ""} for i in range(len(opts), 4)]
                    item_warnings.append("选择题选项不足 2 项，请补全选项内容")
                options_json = opts
                valid_keys = [o["key"] for o in opts]
                if q_type == "single_choice":
                    ans_k = _normalize_single_answer(raw_ans)
                    if ans_k in valid_keys:
                        answer_json = ans_k
                    else:
                        answer_json = valid_keys[0] if valid_keys else "A"
                        item_warnings.append("未识别到有效单选标准答案，已暂选首项，请核对")
                else:
                    ans_set = sorted(k for k in _normalize_multi_answer(raw_ans) if k in valid_keys)
                    if ans_set:
                        answer_json = ans_set
                    else:
                        answer_json = valid_keys[:2] if len(valid_keys) >= 2 else valid_keys
                        item_warnings.append("未识别到有效多选标准答案，请核对勾选")
            elif q_type == "true_false":
                options_json = [
                    {"key": "true", "text": "正确"},
                    {"key": "false", "text": "错误"},
                ]
                norm_bool = _normalize_single_answer(raw_ans)
                if norm_bool in ("true", "false"):
                    answer_json = norm_bool == "true"
                else:
                    answer_json = True
                    item_warnings.append("未识别到明确判断题答案，已暂设「正确」，请核对")
            else:
                options_json = None
                ans_text = (
                    str(raw_ans.get("answer", "")).strip()
                    if isinstance(raw_ans, dict)
                    else str(raw_ans or "").strip()
                )
                answer_json = ans_text
                if not ans_text:
                    item_warnings.append("简答题缺少参考答案，入库前请补充")

            drafts.append(
                AiParsedQuestionDraft(
                    chapter_id=resolved_ch_id,
                    chapter_title=ch_map[resolved_ch_id].title if resolved_ch_id in ch_map else None,
                    knowledge_point_id=resolved_kp_id,
                    knowledge_point_name=kp_map[resolved_kp_id].name if resolved_kp_id in kp_map else None,
                    question_type=q_type,  # type: ignore[arg-type]
                    stem=stem,
                    options_json=options_json,
                    answer_json=answer_json,
                    analysis=analysis,
                    difficulty=diff,  # type: ignore[arg-type]
                    warnings=item_warnings,
                )
            )

        if not drafts:
            raise AppException(
                ErrorCode.PARAM_INVALID,
                "未从输入内容中解析出有效题目，请确认文档或文本中包含清晰题干后重试",
            )

        return AiQuestionParseResponse(
            course_id=course_id,
            source_name=source_name,
            extracted_char_count=extracted_char_count,
            is_truncated=is_truncated,
            pii_masked_summary=mask_res.summary_text,
            total_parsed=len(drafts),
            warnings=global_warnings,
            items=drafts,
        )

    @staticmethod
    def batch_import_questions(
        db: Session,
        teacher: User,
        course_id: int,
        req: QuestionBatchImportRequest,
    ) -> QuestionBatchImportResponse:
        verify_course_access(db, teacher, course_id, require_manage=True)

        valid_chapters = {
            c.id: c
            for c in db.scalars(select(Chapter).where(Chapter.course_id == course_id)).all()
        }
        valid_kps = {
            k.id: k
            for k in db.scalars(select(KnowledgePoint).where(KnowledgePoint.course_id == course_id)).all()
        }

        created_rows: list[Question] = []
        for idx, item in enumerate(req.items, start=1):
            if item.chapter_id not in valid_chapters:
                raise AppException(ErrorCode.PARAM_INVALID, f"第 {idx} 题所选章节不属于当前课程")
            kp = valid_kps.get(item.knowledge_point_id)
            if kp is None:
                raise AppException(ErrorCode.PARAM_INVALID, f"第 {idx} 题所选知识点不属于当前课程")
            try:
                clean_opts, clean_ans = _validate_question_payload(
                    item.question_type,
                    item.options_json,
                    item.answer_json,
                )
            except AppException as exc:
                raise AppException(exc.code, f"第 {idx} 题：{exc.message}") from exc

            q = Question(
                course_id=course_id,
                chapter_id=item.chapter_id,
                knowledge_point_id=item.knowledge_point_id,
                question_type=item.question_type,
                stem=item.stem.strip(),
                options_json=clean_opts,
                answer_json=clean_ans,
                analysis=(item.analysis or "").strip() or None,
                difficulty=item.difficulty,
                created_by=teacher.id,
            )
            created_rows.append(q)

        db.add_all(created_rows)
        db.commit()
        for q in created_rows:
            db.refresh(q)

        return QuestionBatchImportResponse(
            course_id=course_id,
            imported_count=len(created_rows),
            question_ids=[q.id for q in created_rows],
        )
