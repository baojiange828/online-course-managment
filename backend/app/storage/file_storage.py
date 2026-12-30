import mimetypes
import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode

DOCUMENT_EXTENSIONS: set[str] = {
    ".pdf",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".txt",
    ".md",
    ".xls",
    ".xlsx",
    ".csv",
}

MEDIA_EXTENSIONS: set[str] = {
    ".mp4",
    ".webm",
    ".mov",
    ".mkv",
    ".mp3",
    ".wav",
    ".m4a",
    ".ogg",
    ".aac",
}

HOMEWORK_ATTACHMENT_EXTENSIONS: set[str] = {
    ".docx",
    ".pdf",
    ".txt",
    ".md",
}

ALLOWED_EXTENSIONS: set[str] = DOCUMENT_EXTENSIONS | MEDIA_EXTENSIONS

MAX_DOCUMENT_SIZE = 20 * 1024 * 1024  # 20 MB
MAX_MEDIA_SIZE = 200 * 1024 * 1024  # 200 MB
READ_CHUNK_SIZE = 1024 * 1024  # 1 MB

_EXTRA_MIME_MAP: dict[str, str] = {
    ".md": "text/markdown; charset=utf-8",
    ".pdf": "application/pdf",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".aac": "audio/aac",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@dataclass
class StoredFileInfo:
    file_name: str
    file_path: str
    file_size: int
    mime_type: str
    is_media: bool


def sanitize_display_filename(filename: str | None) -> str:
    if not filename:
        raise AppException(ErrorCode.FILE_INVALID, "上传文件名不能为空")
    # Strip any directory components (both POSIX and Windows separators)
    base = filename.replace("\\", "/").split("/")[-1].strip()
    base = re.sub(r"[\x00-\x1f<>:\"|?*]", "_", base)
    if not base or base in {".", ".."}:
        raise AppException(ErrorCode.FILE_INVALID, "非法的文件名")
    return base[:255]


def get_upload_root() -> Path:
    root = settings.upload_root_path
    root.mkdir(parents=True, exist_ok=True)
    return root


def validate_extension(filename: str) -> tuple[str, bool, int]:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(
            ErrorCode.FILE_INVALID,
            f"不支持的文件类型 '{ext or '未知'}'，仅支持文档（PDF/DOCX/PPTX/TXT/MD等）及常见音视频格式",
        )
    is_media = ext in MEDIA_EXTENSIONS
    max_size = MAX_MEDIA_SIZE if is_media else MAX_DOCUMENT_SIZE
    return ext, is_media, max_size


def guess_mime_type(filename: str, content_type: str | None = None) -> str:
    ext = Path(filename).suffix.lower()
    if ext in _EXTRA_MIME_MAP:
        return _EXTRA_MIME_MAP[ext]
    if content_type and content_type != "application/octet-stream":
        return content_type
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or "application/octet-stream"


def resolve_safe_path(relative_path: str, upload_root: Path | None = None) -> Path:
    if not relative_path or relative_path.startswith(("/", "\\")) or ":" in relative_path:
        raise AppException(ErrorCode.FORBIDDEN, "非法的文件路径")

    root = (upload_root or get_upload_root()).resolve()
    normalized = relative_path.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise AppException(ErrorCode.FORBIDDEN, "检测到非法路径穿越请求")

    target = (root / normalized).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise AppException(ErrorCode.FORBIDDEN, "文件路径越界") from exc
    return target


async def save_course_resource_file(
    course_id: int,
    upload_file: UploadFile,
    upload_root: Path | None = None,
) -> StoredFileInfo:
    display_name = sanitize_display_filename(upload_file.filename)
    ext, is_media, max_size = validate_extension(display_name)
    mime_type = guess_mime_type(display_name, upload_file.content_type)

    root = (upload_root or get_upload_root()).resolve()
    course_dir = root / "courses" / str(course_id)
    course_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    relative_path = f"courses/{course_id}/{stored_name}"
    target_path = resolve_safe_path(relative_path, upload_root=root)

    total_size = 0
    try:
        with open(target_path, "wb") as out_f:
            while True:
                chunk = await upload_file.read(READ_CHUNK_SIZE)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > max_size:
                    limit_mb = max_size // (1024 * 1024)
                    raise AppException(
                        ErrorCode.FILE_INVALID,
                        f"文件大小超出限制（上限 {limit_mb}MB）",
                    )
                out_f.write(chunk)
    except Exception:
        if target_path.exists():
            try:
                os.remove(target_path)
            except OSError:
                pass
        raise
    finally:
        await upload_file.close()

    return StoredFileInfo(
        file_name=display_name,
        file_path=relative_path,
        file_size=total_size,
        mime_type=mime_type,
        is_media=is_media,
    )


def delete_stored_file(relative_path: str, upload_root: Path | None = None) -> None:
    if not relative_path:
        return
    try:
        target = resolve_safe_path(relative_path, upload_root=upload_root)
    except AppException:
        return
    if target.exists() and target.is_file():
        try:
            target.unlink()
        except OSError:
            pass


def validate_homework_attachment(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in HOMEWORK_ATTACHMENT_EXTENSIONS:
        raise AppException(
            ErrorCode.FILE_INVALID,
            f"作业附件仅支持 DOCX、PDF、TXT、MD 格式，当前文件类型 '{ext or '未知'}' 不受支持",
        )
    return ext


async def save_homework_attachment_file(
    homework_id: int,
    upload_file: UploadFile,
    upload_root: Path | None = None,
) -> StoredFileInfo:
    display_name = sanitize_display_filename(upload_file.filename)
    ext = validate_homework_attachment(display_name)
    mime_type = guess_mime_type(display_name, upload_file.content_type)

    root = (upload_root or get_upload_root()).resolve()
    hw_dir = root / "homeworks" / str(homework_id)
    hw_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    relative_path = f"homeworks/{homework_id}/{stored_name}"
    target_path = resolve_safe_path(relative_path, upload_root=root)

    total_size = 0
    try:
        with open(target_path, "wb") as out_f:
            while True:
                chunk = await upload_file.read(READ_CHUNK_SIZE)
                if not chunk:
                    break
                total_size += len(chunk)
                if total_size > MAX_DOCUMENT_SIZE:
                    limit_mb = MAX_DOCUMENT_SIZE // (1024 * 1024)
                    raise AppException(
                        ErrorCode.FILE_INVALID,
                        f"作业附件大小超出限制（上限 {limit_mb}MB）",
                    )
                out_f.write(chunk)
    except Exception:
        if target_path.exists():
            try:
                os.remove(target_path)
            except OSError:
                pass
        raise
    finally:
        await upload_file.close()

    return StoredFileInfo(
        file_name=display_name,
        file_path=relative_path,
        file_size=total_size,
        mime_type=mime_type,
        is_media=False,
    )


def extract_text_from_homework_file(relative_path: str, upload_root: Path | None = None) -> str:
    """Extract plain text from DOCX/PDF/TXT/MD homework attachments safely."""
    if not relative_path:
        return ""
    try:
        target = resolve_safe_path(relative_path, upload_root=upload_root)
    except AppException:
        return ""
    if not target.exists() or not target.is_file():
        return ""

    ext = target.suffix.lower()
    try:
        if ext in {".txt", ".md"}:
            raw = target.read_bytes()
            for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
                try:
                    return raw.decode(enc).strip()
                except UnicodeDecodeError:
                    continue
            return ""
        if ext == ".docx":
            from docx import Document

            doc = Document(str(target))
            parts: list[str] = []
            for p in doc.paragraphs:
                txt = p.text.strip()
                if txt:
                    parts.append(txt)
            for table in doc.tables:
                for row in table.rows:
                    cells = [c.text.strip() for c in row.cells if c.text.strip()]
                    if cells:
                        parts.append(" | ".join(cells))
            return "\n".join(parts).strip()
        if ext == ".pdf":
            from pypdf import PdfReader

            reader = PdfReader(str(target))
            parts = []
            for page in reader.pages:
                txt = (page.extract_text() or "").strip()
                if txt:
                    parts.append(txt)
            return "\n".join(parts).strip()
    except Exception:
        return ""
    return ""
