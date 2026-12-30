from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from app.storage.file_storage import MEDIA_EXTENSIONS

_VALID_CHAR_RE = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_SENTENCE_BREAKS = ("\n\n", "\n", "。", "！", "？", "；", ". ", "! ", "? ", "; ")


@dataclass
class DocumentChunk:
    text: str
    page_or_section: str
    chunk_index: int


@dataclass
class ParseResult:
    chunks: list[DocumentChunk]
    is_scanned_pdf: bool = False
    is_not_applicable: bool = False
    error_message: str | None = None
    total_chars: int = 0


def _clean_text(text: str) -> str:
    cleaned = text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = "\n".join(line.rstrip() for line in cleaned.split("\n"))
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def _has_meaningful_text(text: str, min_valid_chars: int = 5) -> bool:
    if not text:
        return False
    return len(_VALID_CHAR_RE.findall(text)) >= min_valid_chars


def split_text_into_chunks(
    text: str,
    page_or_section: str,
    *,
    chunk_size: int = 500,
    chunk_overlap: int = 80,
    start_index: int = 0,
) -> list[DocumentChunk]:
    """Split text into overlapping chunks while preferring natural sentence/paragraph boundaries."""
    cleaned = _clean_text(text)
    if not cleaned:
        return []

    chunk_size = max(50, int(chunk_size))
    chunk_overlap = max(0, min(int(chunk_overlap), chunk_size // 2))

    chunks: list[DocumentChunk] = []
    n = len(cleaned)
    start = 0
    idx = start_index

    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            # Prefer a natural boundary in the latter half of the window
            search_start = start + int(chunk_size * 0.55)
            best_break = -1
            for sep in _SENTENCE_BREAKS:
                pos = cleaned.rfind(sep, search_start, end)
                if pos != -1:
                    candidate = pos + len(sep)
                    if candidate > best_break:
                        best_break = candidate
            if best_break > start:
                end = best_break

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(
                DocumentChunk(
                    text=piece,
                    page_or_section=page_or_section,
                    chunk_index=idx,
                )
            )
            idx += 1

        if end >= n:
            break
        next_start = max(end - chunk_overlap, start + 1)
        start = next_start

    return chunks


def truncate_head_tail(text: str, max_chars: int = 8000) -> tuple[str, bool]:
    """Truncate overly long text keeping both head and tail with an explicit truncation marker."""
    if text is None:
        return "", False
    orig_len = len(text)
    if orig_len <= max_chars:
        return text, False

    placeholder_marker = (
        f"\n\n[...内容超长已执行头尾保留截断：原文共 {orig_len} 字符，"
        f"已省略中段 {orig_len} 字符，仅保留首尾关键内容...]\n\n"
    )
    budget = max(200, max_chars - len(placeholder_marker))
    head_len = int(budget * 0.6)
    tail_len = budget - head_len
    omitted = max(1, orig_len - head_len - tail_len)
    marker = (
        f"\n\n[...内容超长已执行头尾保留截断：原文共 {orig_len} 字符，"
        f"已省略中段 {omitted} 字符，仅保留首尾关键内容...]\n\n"
    )
    # Adjust tail slightly if marker length shifted
    overflow = (head_len + len(marker) + tail_len) - max_chars
    if overflow > 0 and tail_len > overflow:
        tail_len -= overflow
        omitted = max(1, orig_len - head_len - tail_len)
        marker = (
            f"\n\n[...内容超长已执行头尾保留截断：原文共 {orig_len} 字符，"
            f"已省略中段 {omitted} 字符，仅保留首尾关键内容...]\n\n"
        )
    truncated = f"{text[:head_len]}{marker}{text[-tail_len:] if tail_len > 0 else ''}"
    return truncated, True


def _decode_bytes(raw: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return ""


class DocumentParser:
    """Multi-format courseware parser supporting PDF/DOCX/PPTX/TXT/MD and media transcripts."""

    @staticmethod
    def _extract_pdf_sections(file_path: Path) -> tuple[list[tuple[str, str]], int]:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        page_count = len(reader.pages)
        sections: list[tuple[str, str]] = []
        for idx, page in enumerate(reader.pages, start=1):
            raw_txt = (page.extract_text() or "").strip()
            if raw_txt:
                sections.append((f"第 {idx} 页", raw_txt))
        return sections, page_count

    @staticmethod
    def _extract_docx_sections(file_path: Path) -> list[tuple[str, str]]:
        from docx import Document

        doc = Document(str(file_path))
        sections: list[tuple[str, str]] = []
        current_heading = "正文"
        buf: list[str] = []

        for p in doc.paragraphs:
            txt = p.text.strip()
            if not txt:
                continue
            style_name = (p.style.name if p.style else "") or ""
            if style_name.lower().startswith("heading") or "标题" in style_name:
                if buf:
                    sections.append((current_heading, "\n".join(buf)))
                    buf = []
                current_heading = txt[:80]
                buf.append(txt)
            else:
                buf.append(txt)

        if buf:
            sections.append((current_heading, "\n".join(buf)))

        table_lines: list[str] = []
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    table_lines.append(" | ".join(cells))
        if table_lines:
            sections.append(("文档表格", "\n".join(table_lines)))
        return sections

    @staticmethod
    def _extract_pptx_sections(file_path: Path) -> list[tuple[str, str]]:
        from pptx import Presentation

        prs = Presentation(str(file_path))
        sections: list[tuple[str, str]] = []
        for idx, slide in enumerate(prs.slides, start=1):
            parts: list[str] = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False) and shape.text_frame:
                    txt = shape.text_frame.text.strip()
                    if txt:
                        parts.append(txt)
                if getattr(shape, "has_table", False) and shape.table:
                    for row in shape.table.rows:
                        cells = [c.text.strip() for c in row.cells if c.text.strip()]
                        if cells:
                            parts.append(" | ".join(cells))
            if slide.has_notes_slide and slide.notes_slide and slide.notes_slide.notes_text_frame:
                note_txt = slide.notes_slide.notes_text_frame.text.strip()
                if note_txt:
                    parts.append(f"演讲备注：{note_txt}")
            if parts:
                sections.append((f"第 {idx} 页幻灯片", "\n".join(parts)))
        return sections

    @staticmethod
    def _extract_text_or_md_sections(file_path: Path, is_markdown: bool) -> list[tuple[str, str]]:
        raw = _decode_bytes(file_path.read_bytes())
        if not raw.strip():
            return []
        if not is_markdown:
            return [("正文", raw)]

        sections: list[tuple[str, str]] = []
        current_heading = "正文"
        buf: list[str] = []
        for line in raw.splitlines():
            m = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*$", line)
            if m:
                if buf:
                    sections.append((current_heading, "\n".join(buf)))
                    buf = []
                current_heading = m.group(1).strip()[:80]
                buf.append(line)
            else:
                buf.append(line)
        if buf:
            sections.append((current_heading, "\n".join(buf)))
        return sections

    @classmethod
    def parse_resource(
        cls,
        *,
        file_path: Path | None,
        file_name: str,
        resource_type: str,
        transcript_text: str | None = None,
        chunk_size: int = 500,
        chunk_overlap: int = 80,
    ) -> ParseResult:
        ext = Path(file_name or "").suffix.lower()
        clean_transcript = _clean_text(transcript_text or "")
        is_media = resource_type in ("audio", "video") or ext in MEDIA_EXTENSIONS

        if is_media:
            if not _has_meaningful_text(clean_transcript, min_valid_chars=2):
                return ParseResult(
                    chunks=[],
                    is_not_applicable=True,
                    error_message="该音视频资源尚未提供讲稿或字幕文本，无需向量索引",
                )
            chunks = split_text_into_chunks(
                clean_transcript,
                "音视频讲稿",
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
            return ParseResult(chunks=chunks, total_chars=len(clean_transcript))

        sections: list[tuple[str, str]] = []
        if file_path is not None and file_path.exists() and file_path.is_file():
            try:
                if ext == ".pdf":
                    pdf_sections, _page_count = cls._extract_pdf_sections(file_path)
                    combined_pdf = "\n".join(s[1] for s in pdf_sections)
                    if not _has_meaningful_text(combined_pdf, min_valid_chars=5):
                        if _has_meaningful_text(clean_transcript, min_valid_chars=5):
                            sections.append(("附带讲稿", clean_transcript))
                        else:
                            return ParseResult(
                                chunks=[],
                                is_scanned_pdf=True,
                                error_message=(
                                    "检测到该 PDF 为扫描版纯图片文档，无法提取有效文本。"
                                    "请上传可选中文本版 PDF，或在编辑资源时补充讲稿文本后重新索引。"
                                ),
                            )
                    else:
                        sections.extend(pdf_sections)
                elif ext == ".docx":
                    sections.extend(cls._extract_docx_sections(file_path))
                elif ext == ".pptx":
                    sections.extend(cls._extract_pptx_sections(file_path))
                elif ext in {".txt", ".md", ".csv"}:
                    sections.extend(
                        cls._extract_text_or_md_sections(file_path, is_markdown=(ext == ".md"))
                    )
                else:
                    if _has_meaningful_text(clean_transcript, min_valid_chars=2):
                        sections.append(("附带讲稿", clean_transcript))
                    else:
                        return ParseResult(
                            chunks=[],
                            is_not_applicable=True,
                            error_message=f"文件格式 {ext or '未知'} 暂不支持自动文本解析，可补充讲稿文本后建立索引",
                        )
            except Exception as exc:
                if _has_meaningful_text(clean_transcript, min_valid_chars=5):
                    sections.append(("附带讲稿", clean_transcript))
                else:
                    return ParseResult(
                        chunks=[],
                        error_message=f"文档解析失败（{type(exc).__name__}），请检查文件是否损坏或补充讲稿文本",
                    )

        # Append extra transcript if document also carries teacher notes
        if (
            clean_transcript
            and not any(label == "附带讲稿" for label, _ in sections)
            and _has_meaningful_text(clean_transcript, min_valid_chars=2)
        ):
            sections.append(("附带讲稿", clean_transcript))

        all_chunks: list[DocumentChunk] = []
        total_chars = 0
        for label, body in sections:
            total_chars += len(body)
            new_chunks = split_text_into_chunks(
                body,
                label,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                start_index=len(all_chunks),
            )
            all_chunks.extend(new_chunks)

        if not all_chunks:
            return ParseResult(
                chunks=[],
                error_message="未能从该资源中提取到有效文本内容，请确认文件内容非空或补充讲稿文本",
            )

        return ParseResult(chunks=all_chunks, total_chars=total_chars)
