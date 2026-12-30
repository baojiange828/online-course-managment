import re
from datetime import datetime
from typing import Any, Iterator
from urllib.parse import quote

from fastapi import UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import verify_course_access
from app.core.exceptions import AppException, ErrorCode
from app.core.security import create_media_token, decode_token
from app.models.course import Chapter, CourseResource, KnowledgePoint, StudentResourceProgress
from app.models.user import User
from app.schemas.resource import (
    CourseProgressSummary,
    MediaTokenResponse,
    ProgressUpdateRequest,
    ProgressUpdateResponse,
    ResourceProgressBrief,
    ResourceResponse,
    ResourceUpdate,
)
from app.storage.file_storage import (
    delete_stored_file,
    resolve_safe_path,
    save_course_resource_file,
)

VALID_RESOURCE_TYPES = {"syllabus", "handout", "slide", "audio", "video", "other"}
RANGE_HEADER_RE = re.compile(r"^bytes=(\d*)-(\d*)$")
STREAM_CHUNK_SIZE = 64 * 1024  # 64 KB


def _iter_file_range(file_path, start: int, end: int) -> Iterator[bytes]:
    with open(file_path, "rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            chunk = f.read(min(STREAM_CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def _serialize_resource(
    res: CourseResource,
    progress: StudentResourceProgress | None = None,
    include_progress: bool = False,
) -> dict[str, Any]:
    prog_obj = None
    if include_progress:
        if progress is not None:
            prog_obj = ResourceProgressBrief(
                is_completed=bool(progress.is_completed),
                last_position_sec=int(progress.last_position_sec),
                completed_at=progress.completed_at,
                updated_at=progress.updated_at,
            )
        else:
            prog_obj = ResourceProgressBrief(is_completed=False, last_position_sec=0)

    return ResourceResponse(
        id=res.id,
        course_id=res.course_id,
        chapter_id=res.chapter_id,
        knowledge_point_id=res.knowledge_point_id,
        title=res.title,
        resource_type=res.resource_type,
        file_name=res.file_name,
        file_path=res.file_path,
        file_size=res.file_size,
        mime_type=res.mime_type,
        transcript_text=res.transcript_text,
        vector_status=res.vector_status,
        uploaded_by=res.uploaded_by,
        created_at=res.created_at,
        updated_at=res.updated_at,
        progress=prog_obj,
    ).model_dump()


class ResourceService:
    @staticmethod
    def list_course_resources(
        db: Session,
        user: User,
        course_id: int,
        *,
        chapter_id: int | None = None,
        knowledge_point_id: int | None = None,
        resource_type: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=False)

        stmt = select(CourseResource).where(CourseResource.course_id == course_id)
        count_stmt = select(func.count(CourseResource.id)).where(
            CourseResource.course_id == course_id
        )
        filters = []
        if chapter_id is not None:
            filters.append(CourseResource.chapter_id == chapter_id)
        if knowledge_point_id is not None:
            filters.append(CourseResource.knowledge_point_id == knowledge_point_id)
        if resource_type:
            filters.append(CourseResource.resource_type == resource_type)
        if filters:
            stmt = stmt.where(*filters)
            count_stmt = count_stmt.where(*filters)

        total = db.scalar(count_stmt) or 0
        rows = list(
            db.scalars(
                stmt.order_by(CourseResource.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            ).all()
        )

        prog_map: dict[int, StudentResourceProgress] = {}
        is_student = user.role == "student"
        if is_student and rows:
            progs = db.scalars(
                select(StudentResourceProgress).where(
                    StudentResourceProgress.student_id == user.id,
                    StudentResourceProgress.resource_id.in_([r.id for r in rows]),
                )
            ).all()
            prog_map = {p.resource_id: p for p in progs}

        items = [
            _serialize_resource(r, prog_map.get(r.id), include_progress=is_student)
            for r in rows
        ]
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    @staticmethod
    async def upload_resource(
        db: Session,
        user: User,
        course_id: int,
        *,
        title: str,
        resource_type: str,
        chapter_id: int | None,
        knowledge_point_id: int | None,
        transcript_text: str | None,
        upload_file: UploadFile,
    ) -> dict[str, Any]:
        verify_course_access(db, user, course_id, require_manage=True)

        clean_title = (title or "").strip()
        if not clean_title or len(clean_title) > 200:
            raise AppException(ErrorCode.PARAM_INVALID, "资源标题长度须在 1~200 字符之间")
        if resource_type not in VALID_RESOURCE_TYPES:
            raise AppException(ErrorCode.PARAM_INVALID, f"非法的资源类型: {resource_type}")

        resolved_chapter_id = chapter_id
        if knowledge_point_id is not None:
            kp = db.get(KnowledgePoint, knowledge_point_id)
            if kp is None or kp.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "知识点不存在或不属于当前课程")
            if resolved_chapter_id is None:
                resolved_chapter_id = kp.chapter_id

        if resolved_chapter_id is not None:
            ch = db.get(Chapter, resolved_chapter_id)
            if ch is None or ch.course_id != course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "章节不存在或不属于当前课程")
        else:
            first_ch_id = db.scalar(
                select(Chapter.id)
                .where(Chapter.course_id == course_id)
                .order_by(Chapter.sort_order.asc(), Chapter.id.asc())
                .limit(1)
            )
            if first_ch_id is not None:
                resolved_chapter_id = first_ch_id
            elif db.bind is not None and db.bind.dialect.name == "mysql":
                raise AppException(
                    ErrorCode.PARAM_INVALID,
                    "请先为该课程创建至少一个章节后再上传教学资源",
                )

        stored = await save_course_resource_file(course_id, upload_file)

        has_transcript = bool(transcript_text and transcript_text.strip())
        vector_status = "pending" if (not stored.is_media or has_transcript) else "not_applicable"

        res = CourseResource(
            course_id=course_id,
            chapter_id=resolved_chapter_id,
            knowledge_point_id=knowledge_point_id,
            title=clean_title,
            resource_type=resource_type,
            file_name=stored.file_name,
            file_path=stored.file_path,
            file_size=stored.file_size,
            mime_type=stored.mime_type,
            transcript_text=transcript_text,
            vector_status=vector_status,
            uploaded_by=user.id,
        )
        db.add(res)
        try:
            db.commit()
        except Exception:
            db.rollback()
            delete_stored_file(stored.file_path)
            raise
        db.refresh(res)
        if vector_status == "pending":
            from app.ai_engine.ai_teaching_service import AiTeachingService

            AiTeachingService.try_auto_index_resource(db, res)
        return _serialize_resource(res)

    @staticmethod
    def update_resource(
        db: Session, user: User, resource_id: int, req: ResourceUpdate
    ) -> dict[str, Any]:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")
        verify_course_access(db, user, res.course_id, require_manage=True)

        data = req.model_dump(exclude_unset=True)
        if "chapter_id" in data:
            if data["chapter_id"] is None:
                raise AppException(ErrorCode.PARAM_INVALID, "所属章节不能为空")
            ch = db.get(Chapter, data["chapter_id"])
            if ch is None or ch.course_id != res.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "章节不存在或不属于当前课程")
        if "knowledge_point_id" in data and data["knowledge_point_id"] is not None:
            kp = db.get(KnowledgePoint, data["knowledge_point_id"])
            if kp is None or kp.course_id != res.course_id:
                raise AppException(ErrorCode.PARAM_INVALID, "知识点不存在或不属于当前课程")

        old_chapter_id = res.chapter_id
        for k, v in data.items():
            setattr(res, k, v)
        transcript_changed = "transcript_text" in data
        chapter_changed = "chapter_id" in data and res.chapter_id != old_chapter_id
        if transcript_changed and data["transcript_text"] and data["transcript_text"].strip():
            res.vector_status = "pending"

        db.add(res)
        db.commit()
        db.refresh(res)
        if transcript_changed or (chapter_changed and res.vector_status in ("indexed", "pending")):
            from app.ai_engine.ai_teaching_service import AiTeachingService

            AiTeachingService.try_auto_index_resource(db, res)
        return _serialize_resource(res)

    @staticmethod
    def delete_resource(db: Session, user: User, resource_id: int) -> dict[str, Any]:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")
        verify_course_access(db, user, res.course_id, require_manage=True)
        file_path = res.file_path
        db.delete(res)
        db.commit()
        delete_stored_file(file_path)
        from app.ai_engine.vector_retriever import vector_retriever

        vector_retriever.delete_resource_chunks(resource_id)
        return {"deleted_id": resource_id}

    @staticmethod
    def issue_media_token(db: Session, user: User, resource_id: int) -> MediaTokenResponse:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")
        verify_course_access(db, user, res.course_id, require_manage=False)

        ttl = settings.MEDIA_TOKEN_EXPIRE_SECONDS
        token = create_media_token(
            user_id=user.id,
            resource_id=res.id,
            course_id=res.course_id,
            expires_seconds=ttl,
        )
        prefix = settings.API_V1_PREFIX
        return MediaTokenResponse(
            token=token,
            expires_in=ttl,
            preview_url=f"{prefix}/resources/{res.id}/preview?token={token}",
            download_url=f"{prefix}/resources/{res.id}/download?token={token}",
        )

    @staticmethod
    def authorize_media_request(
        db: Session,
        resource_id: int,
        *,
        token_query: str | None,
        authorization_header: str | None,
    ) -> CourseResource:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")

        if token_query:
            payload = decode_token(token_query, expected_scope="media_preview")
            if (
                payload.get("resource_id") != resource_id
                or payload.get("course_id") != res.course_id
            ):
                raise AppException(ErrorCode.UNAUTHORIZED, "媒体令牌与目标资源不匹配")
            return res

        if authorization_header and authorization_header.lower().startswith("bearer "):
            raw_token = authorization_header.split(" ", 1)[1].strip()
            payload = decode_token(raw_token, expected_scope="access")
            sub = payload.get("sub")
            if not sub:
                raise AppException(ErrorCode.UNAUTHORIZED, "无效的访问令牌")
            user = db.get(User, int(sub))
            if user is None or not user.is_active:
                raise AppException(ErrorCode.UNAUTHORIZED, "用户无效或已被禁用")
            verify_course_access(db, user, res.course_id, require_manage=False)
            return res

        raise AppException(ErrorCode.UNAUTHORIZED, "缺少有效的媒体访问令牌")

    @staticmethod
    def build_media_response(
        res: CourseResource,
        *,
        range_header: str | None = None,
        as_attachment: bool = False,
    ) -> Response:
        disk_path = resolve_safe_path(res.file_path)
        if not disk_path.exists() or not disk_path.is_file():
            raise AppException(ErrorCode.NOT_FOUND, "服务器磁盘上未找到该资源文件")

        file_size = disk_path.stat().st_size
        quoted_name = quote(res.file_name)
        disposition_type = "attachment" if as_attachment else "inline"
        base_headers = {
            "Accept-Ranges": "bytes",
            "Content-Disposition": f"{disposition_type}; filename*=UTF-8''{quoted_name}",
        }

        if range_header and not as_attachment and file_size > 0:
            match = RANGE_HEADER_RE.match(range_header.strip())
            if not match:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}"},
                )
            start_str, end_str = match.group(1), match.group(2)
            if not start_str and not end_str:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}"},
                )

            if start_str == "":
                suffix_len = int(end_str)
                if suffix_len <= 0:
                    return Response(
                        status_code=416,
                        headers={"Content-Range": f"bytes */{file_size}"},
                    )
                start = max(file_size - suffix_len, 0)
                end = file_size - 1
            else:
                start = int(start_str)
                end = int(end_str) if end_str != "" else file_size - 1

            if start >= file_size or end < start:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}"},
                )
            end = min(end, file_size - 1)
            content_length = end - start + 1

            headers = {
                **base_headers,
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(content_length),
            }
            return StreamingResponse(
                _iter_file_range(disk_path, start, end),
                status_code=206,
                media_type=res.mime_type or "application/octet-stream",
                headers=headers,
            )

        headers = {
            **base_headers,
            "Content-Length": str(file_size),
        }
        return StreamingResponse(
            _iter_file_range(disk_path, 0, file_size - 1) if file_size > 0 else iter([b""]),
            status_code=200,
            media_type=res.mime_type or "application/octet-stream",
            headers=headers,
        )

    @staticmethod
    def update_progress(
        db: Session,
        student: User,
        resource_id: int,
        req: ProgressUpdateRequest,
    ) -> ProgressUpdateResponse:
        res = db.get(CourseResource, resource_id)
        if res is None:
            raise AppException(ErrorCode.NOT_FOUND, "教学资源不存在")
        verify_course_access(db, student, res.course_id, require_manage=False)

        prog = db.scalar(
            select(StudentResourceProgress).where(
                StudentResourceProgress.student_id == student.id,
                StudentResourceProgress.resource_id == resource_id,
            )
        )
        now = datetime.now()
        if prog is None:
            prog = StudentResourceProgress(
                student_id=student.id,
                course_id=res.course_id,
                resource_id=resource_id,
                is_completed=bool(req.is_completed) if req.is_completed is not None else False,
                last_position_sec=req.last_position_sec or 0,
                completed_at=now if req.is_completed else None,
                updated_at=now,
            )
            db.add(prog)
        else:
            if req.last_position_sec is not None:
                prog.last_position_sec = req.last_position_sec
            if req.is_completed is not None:
                prog.is_completed = req.is_completed
                prog.completed_at = now if req.is_completed else None
            prog.updated_at = now
            db.add(prog)

        db.commit()
        db.refresh(prog)

        total_resources = (
            db.scalar(
                select(func.count(CourseResource.id)).where(
                    CourseResource.course_id == res.course_id
                )
            )
            or 0
        )
        completed_resources = (
            db.scalar(
                select(func.count(StudentResourceProgress.id))
                .join(CourseResource, CourseResource.id == StudentResourceProgress.resource_id)
                .where(
                    StudentResourceProgress.student_id == student.id,
                    StudentResourceProgress.course_id == res.course_id,
                    StudentResourceProgress.is_completed == True,  # noqa: E712
                )
            )
            or 0
        )
        progress_percent = (
            round(completed_resources * 100.0 / total_resources, 1)
            if total_resources > 0
            else 0.0
        )

        return ProgressUpdateResponse(
            resource_id=resource_id,
            course_id=res.course_id,
            is_completed=bool(prog.is_completed),
            last_position_sec=int(prog.last_position_sec),
            completed_at=prog.completed_at,
            updated_at=prog.updated_at,
            course_progress=CourseProgressSummary(
                completed_resources=int(completed_resources),
                total_resources=int(total_resources),
                progress_percent=progress_percent,
            ),
        )
