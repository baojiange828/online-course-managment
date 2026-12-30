from __future__ import annotations

import io
import json
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pptx import Presentation
from pypdf import PdfWriter
from sqlalchemy.orm import Session

from app.ai_engine import ai_teaching_service as ai_svc_mod
from app.ai_engine.document_parser import DocumentParser, truncate_head_tail
from app.ai_engine.llm_client import LlmStreamEvent
from app.ai_engine.pii_masker import PiiMasker
from app.core.exceptions import AppException, ErrorCode
from app.models import HomeworkSubmission, User, WrongQuestion
from tests.conftest import auth_headers


def _parse_sse_events(raw_text: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    cur_event = "message"
    data_lines: list[str] = []
    for line in raw_text.splitlines():
        if line == "":
            if data_lines:
                payload_str = "\n".join(data_lines)
                try:
                    payload = json.loads(payload_str)
                except json.JSONDecodeError:
                    payload = {"raw": payload_str}
                events.append((cur_event, payload))
            cur_event = "message"
            data_lines = []
        elif line.startswith("event:"):
            cur_event = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].strip())
    if data_lines:
        payload_str = "\n".join(data_lines)
        try:
            payload = json.loads(payload_str)
        except json.JSONDecodeError:
            payload = {"raw": payload_str}
        events.append((cur_event, payload))
    return events


def _make_blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_docx_bytes(heading: str, body: str) -> bytes:
    doc = DocxDocument()
    doc.add_heading(heading, level=1)
    doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pptx_bytes(title: str, body: str) -> bytes:
    prs = Presentation()
    layout = prs.slide_layouts[1]
    slide = prs.slides.add_slide(layout)
    slide.shapes.title.text = title
    slide.placeholders[1].text = body
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


class FakeLlmClient:
    def __init__(self) -> None:
        self.stream_calls: list[list[dict[str, str]]] = []
        self.json_calls: list[list[dict[str, str]]] = []
        self.stream_chunks: list[str] = ["这是模拟的 ", "AI 流式回答。"]
        self.json_response: dict[str, Any] = {}
        self.raise_on_json: Exception | None = None
        self.raise_on_stream: Exception | None = None

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.4,
        max_tokens: int = 2500,
    ) -> AsyncIterator[LlmStreamEvent]:
        self.stream_calls.append(messages)
        if self.raise_on_stream:
            raise self.raise_on_stream
        for ch in self.stream_chunks:
            yield LlmStreamEvent(event_type="delta", content=ch)
        yield LlmStreamEvent(
            event_type="usage",
            usage={"prompt_tokens": 120, "completion_tokens": 45, "total_tokens": 165},
        )

    async def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2500,
    ) -> tuple[dict[str, Any], dict[str, int], str]:
        self.json_calls.append(messages)
        if self.raise_on_json:
            raise self.raise_on_json
        return (
            self.json_response,
            {"prompt_tokens": 150, "completion_tokens": 80, "total_tokens": 230},
            "deepseek-chat-mock",
        )


def _setup_two_courses(
    client: TestClient, seeded_users: dict[str, User]
) -> tuple[dict[str, int], dict[str, str]]:
    admin_h = auth_headers(client, "10000001", "Admin@123")
    tch1_h = auth_headers(client, "20260001", "Teacher@123")

    c1 = client.post(
        "/api/v1/admin/courses",
        headers=admin_h,
        json={
            "course_code": "CS401",
            "title": "数据结构与算法",
            "target_majors": ["计算机科学与技术"],
            "tags": ["数据结构", "算法"],
            "credit": 4.0,
            "total_hours": 64,
        },
    ).json()["data"]["id"]

    c2 = client.post(
        "/api/v1/admin/courses",
        headers=admin_h,
        json={
            "course_code": "CS402",
            "title": "计算机网络",
            "target_majors": ["计算机科学与技术"],
            "tags": ["网络", "TCP"],
            "credit": 3.0,
            "total_hours": 48,
        },
    ).json()["data"]["id"]

    for cid in (c1, c2):
        client.put(
            f"/api/v1/admin/courses/{cid}/teachers",
            headers=admin_h,
            json={"teachers": [{"teacher_id": seeded_users["teacher1"].id, "is_lead": True}]},
        )
        client.post(
            f"/api/v1/admin/courses/{cid}/enrollments",
            headers=admin_h,
            json={
                "mode": "by_students",
                "student_ids": [seeded_users["student1"].id, seeded_users["student2"].id],
            },
        )

    ch1 = client.post(
        f"/api/v1/courses/{c1}/chapters",
        headers=tch1_h,
        json={"title": "第一章 树与二叉树", "week_no": 1, "sort_order": 1},
    ).json()["data"]["id"]
    kp1 = client.post(
        f"/api/v1/chapters/{ch1}/knowledge-points",
        headers=tch1_h,
        json={"name": "红黑树性质", "difficulty": "hard", "sort_order": 1},
    ).json()["data"]["id"]
    kp2 = client.post(
        f"/api/v1/chapters/{ch1}/knowledge-points",
        headers=tch1_h,
        json={"name": "二叉堆与优先队列", "difficulty": "medium", "sort_order": 2},
    ).json()["data"]["id"]
    kp3 = client.post(
        f"/api/v1/chapters/{ch1}/knowledge-points",
        headers=tch1_h,
        json={"name": "二叉树遍历", "difficulty": "easy", "sort_order": 3},
    ).json()["data"]["id"]

    ch2 = client.post(
        f"/api/v1/courses/{c2}/chapters",
        headers=tch1_h,
        json={"title": "第一章 传输层协议", "week_no": 1, "sort_order": 1},
    ).json()["data"]["id"]

    return (
        {
            "c1": c1,
            "c2": c2,
            "ch1": ch1,
            "ch2": ch2,
            "kp1": kp1,
            "kp2": kp2,
            "kp3": kp3,
        },
        tch1_h,
    )


# ---------------------------------------------------------------------------
# 1. Unit tests: PII Masker, Head-Tail Truncation, Multi-format DocumentParser
# ---------------------------------------------------------------------------
def test_pii_masker_and_head_tail_truncation():
    raw = (
        "提交人：王小明，用户名小明同学，学号：220101，手机号 13812345678，"
        "联系邮箱 xiaoming@example.edu.cn。这是我对红黑树旋转操作的分析。"
    )
    res = PiiMasker.mask(
        raw,
        real_names=["王小明"],
        usernames=["小明同学"],
        user_codes=["220101"],
        phones=["13812345678"],
        emails=["xiaoming@example.edu.cn"],
    )
    assert "王小明" not in res.masked_text
    assert "小明同学" not in res.masked_text
    assert "220101" not in res.masked_text
    assert "13812345678" not in res.masked_text
    assert "xiaoming@example.edu.cn" not in res.masked_text
    assert "[已脱敏姓名]" in res.masked_text
    assert "[已脱敏学工号]" in res.masked_text
    assert "[已脱敏手机号]" in res.masked_text
    assert "[已脱敏邮箱]" in res.masked_text
    assert res.total_masked >= 5
    assert "已脱敏" in res.summary_text

    # Truncation check
    short_txt, short_flag = truncate_head_tail("短文本内容", max_chars=8000)
    assert short_flag is False
    assert short_txt == "短文本内容"

    head_tag = "HEAD_MARKER_START_"
    tail_tag = "_TAIL_MARKER_END"
    long_txt = head_tag + ("算法推导过程。" * 1800) + tail_tag
    assert len(long_txt) > 8000
    trunc, is_trunc = truncate_head_tail(long_txt, max_chars=8000)
    assert is_trunc is True
    assert len(trunc) <= 8000
    assert trunc.startswith(head_tag)
    assert trunc.endswith(tail_tag)
    assert "头尾保留截断" in trunc


def test_document_parser_multi_formats_and_scanned_pdf(tmp_path: Path):
    # DOCX
    docx_p = tmp_path / "notes.docx"
    docx_p.write_bytes(_make_docx_bytes("红黑树定义", "红黑树是一种自平衡二叉查找树，满足五条核心性质。" * 30))
    res_docx = DocumentParser.parse_resource(
        file_path=docx_p, file_name="notes.docx", resource_type="handout", chunk_size=500, chunk_overlap=80
    )
    assert not res_docx.is_scanned_pdf
    assert len(res_docx.chunks) >= 2
    assert res_docx.chunks[0].page_or_section == "红黑树定义"
    assert all(len(c.text) <= 500 for c in res_docx.chunks)

    # PPTX
    pptx_p = tmp_path / "slides.pptx"
    pptx_p.write_bytes(_make_pptx_bytes("TCP三次握手", "SYN、SYN-ACK、ACK完成可靠连接建立。"))
    res_pptx = DocumentParser.parse_resource(
        file_path=pptx_p, file_name="slides.pptx", resource_type="slide"
    )
    assert len(res_pptx.chunks) == 1
    assert res_pptx.chunks[0].page_or_section == "第 1 页幻灯片"
    assert "三次握手" in res_pptx.chunks[0].text

    # Scanned image-only / blank PDF
    pdf_p = tmp_path / "scanned.pdf"
    pdf_p.write_bytes(_make_blank_pdf_bytes())
    res_pdf = DocumentParser.parse_resource(
        file_path=pdf_p, file_name="scanned.pdf", resource_type="handout"
    )
    assert res_pdf.is_scanned_pdf is True
    assert res_pdf.chunks == []
    assert "扫描版" in (res_pdf.error_message or "")

    # Media with transcript vs without transcript
    res_media_empty = DocumentParser.parse_resource(
        file_path=None, file_name="lecture.mp4", resource_type="video", transcript_text=""
    )
    assert res_media_empty.is_not_applicable is True

    res_media_ok = DocumentParser.parse_resource(
        file_path=None,
        file_name="lecture.mp4",
        resource_type="video",
        transcript_text="本视频讲解 Dijkstra 最短路径算法的贪心证明。",
    )
    assert len(res_media_ok.chunks) == 1
    assert res_media_ok.chunks[0].page_or_section == "音视频讲稿"


# ---------------------------------------------------------------------------
# 2. Resource Indexing + Scanned PDF + Course-Isolated RAG QA + Summarize + Notes
# ---------------------------------------------------------------------------
def test_indexing_course_isolated_rag_summarize_and_notes(
    client: TestClient, seeded_users: dict[str, User], monkeypatch: pytest.MonkeyPatch
):
    fake_llm = FakeLlmClient()
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")
    stu2_h = auth_headers(client, "220102", "Student@123")

    # Upload Course 1 markdown resource (auto-indexed)
    c1_md = (
        "# 红黑树平衡性质\n"
        "红黑树是一种自平衡二叉查找树，节点非红即黑，根节点必须为黑色，"
        "任意路径上黑高相同，保证查找插入删除最坏时间复杂度为 O(log n)。\n"
    ).encode("utf-8")
    r_c1 = client.post(
        f"/api/v1/courses/{ids['c1']}/resources",
        headers=tch1_h,
        data={
            "title": "红黑树核心讲义",
            "resource_type": "handout",
            "chapter_id": str(ids["ch1"]),
            "knowledge_point_id": str(ids["kp1"]),
        },
        files={"file": ("rbtree.md", c1_md, "text/markdown")},
    )
    assert r_c1.status_code == 200
    c1_res_id = r_c1.json()["data"]["id"]

    # Manual re-index returns indexed & chunk_count >= 1
    idx_ok = client.post(f"/api/v1/resources/{c1_res_id}/index", headers=tch1_h)
    assert idx_ok.status_code == 200
    assert idx_ok.json()["data"]["vector_status"] == "indexed"
    assert idx_ok.json()["data"]["chunk_count"] >= 1

    # Upload Course 2 PPTX resource (distinct topic: TCP congestion control)
    c2_pptx = _make_pptx_bytes(
        "TCP拥塞控制",
        "TCP拥塞控制包含慢启动、拥塞避免、快重传和快恢复四个阶段，避免网络拥塞崩溃。",
    )
    r_c2 = client.post(
        f"/api/v1/courses/{ids['c2']}/resources",
        headers=tch1_h,
        data={"title": "TCP拥塞控制课件", "resource_type": "slide", "chapter_id": str(ids["ch2"])},
        files={"file": ("tcp.pptx", c2_pptx, "application/vnd.openxmlformats-officedocument.presentationml.presentation")},
    )
    assert r_c2.status_code == 200
    c2_res_id = r_c2.json()["data"]["id"]
    idx_c2 = client.post(f"/api/v1/resources/{c2_res_id}/index", headers=tch1_h)
    assert idx_c2.json()["data"]["vector_status"] == "indexed"

    # Upload scanned blank PDF -> upload succeeds (not blocked), index marks vector_status='failed' with clear Chinese hint
    r_scan = client.post(
        f"/api/v1/courses/{ids['c1']}/resources",
        headers=tch1_h,
        data={"title": "扫描版教材", "resource_type": "handout", "chapter_id": str(ids["ch1"])},
        files={"file": ("scan_only.pdf", _make_blank_pdf_bytes(), "application/pdf")},
    )
    assert r_scan.status_code == 200
    scan_res_id = r_scan.json()["data"]["id"]
    idx_scan = client.post(f"/api/v1/resources/{scan_res_id}/index", headers=tch1_h)
    assert idx_scan.status_code == 200
    assert idx_scan.json()["data"]["vector_status"] == "failed"
    assert idx_scan.json()["data"]["is_scanned_pdf"] is True
    assert "扫描版" in idx_scan.json()["data"]["message"]

    # Course-isolated RAG QA: ask Course 1 about 红黑树 (include PII to verify masking!)
    fake_llm.stream_chunks = ["红黑树通过着色与旋转", "维持 O(log n) 平衡高度。"]
    qa_resp = client.post(
        "/api/v1/ai/tutor/qa",
        headers=stu1_h,
        json={
            "course_id": ids["c1"],
            "question": "我是王小明学号220101，请解释红黑树的平衡性质和黑高要求？",
        },
    )
    assert qa_resp.status_code == 200
    assert "text/event-stream" in qa_resp.headers["content-type"]
    qa_events = _parse_sse_events(qa_resp.text)
    event_names = [e[0] for e in qa_events]
    assert "delta" in event_names
    assert "citations" in event_names
    assert "done" in event_names

    # Verify PII masked in LLM prompt
    sent_prompt = json.dumps(fake_llm.stream_calls[-1], ensure_ascii=False)
    assert "王小明" not in sent_prompt
    assert "220101" not in sent_prompt

    # Verify citations only come from Course 1's rbtree.md
    cit_payload = next(p for name, p in qa_events if name == "citations")
    assert len(cit_payload["sources"]) >= 1
    assert all(s["resource_id"] == c1_res_id for s in cit_payload["sources"])
    assert cit_payload["sources"][0]["file_name"] == "rbtree.md"

    done_payload = next(p for name, p in qa_events if name == "done")
    session_id = done_payload["session_id"]
    assistant_msg_id = done_payload["message_id"]

    # Course isolation test: ask Course 1 about Course 2's TCP拥塞控制 -> must NOT cite c2_res_id!
    qa_iso = client.post(
        "/api/v1/ai/tutor/qa",
        headers=stu1_h,
        json={"course_id": ids["c1"], "question": "TCP拥塞控制的慢启动与快恢复阶段是什么？"},
    )
    iso_events = _parse_sse_events(qa_iso.text)
    iso_cits = next(p for name, p in iso_events if name == "citations")["sources"]
    assert all(s["resource_id"] != c2_res_id for s in iso_cits)

    # Session listing & messages persistence
    sess_list = client.get(f"/api/v1/courses/{ids['c1']}/ai/sessions", headers=stu1_h)
    assert sess_list.status_code == 200
    assert sess_list.json()["data"]["total"] >= 2

    msgs_resp = client.get(f"/api/v1/ai/sessions/{session_id}/messages", headers=stu1_h)
    assert msgs_resp.status_code == 200
    assert msgs_resp.json()["data"]["total"] == 2
    assert msgs_resp.json()["data"]["items"][1]["id"] == assistant_msg_id

    # Other student cannot read or delete student1's session -> 40301
    assert client.get(f"/api/v1/ai/sessions/{session_id}/messages", headers=stu2_h).json()["code"] == 40301
    assert client.delete(f"/api/v1/ai/sessions/{session_id}", headers=stu2_h).json()["code"] == 40301

    # Summarize resource (SSE)
    fake_llm.stream_chunks = ["# 红黑树总结\n", "- 节点非红即黑\n- 根为黑色"]
    sum_resp = client.post(
        "/api/v1/ai/tutor/summarize",
        headers=stu1_h,
        json={"course_id": ids["c1"], "resource_id": c1_res_id},
    )
    assert sum_resp.status_code == 200
    sum_events = _parse_sse_events(sum_resp.text)
    assert any(n == "done" for n, _ in sum_events)
    sum_cits = next(p for n, p in sum_events if n == "citations")["sources"]
    assert any(s["resource_id"] == c1_res_id for s in sum_cits)

    # One-click convert AI message to study note + Notes CRUD
    note_from_ai = client.post(
        "/api/v1/notes/from-ai",
        headers=stu1_h,
        json={
            "course_id": ids["c1"],
            "source_type": "ai_qa",
            "message_id": assistant_msg_id,
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp1"],
        },
    )
    assert note_from_ai.status_code == 200
    note_id = note_from_ai.json()["data"]["id"]
    assert note_from_ai.json()["data"]["source_type"] == "ai_qa"
    assert "rbtree.md" in note_from_ai.json()["data"]["content_md"]

    # Manual note + list + update + owner check + delete
    manual_note = client.post(
        "/api/v1/notes",
        headers=stu1_h,
        json={"course_id": ids["c1"], "title": "手写复习笔记", "content_md": "## 重点\n掌握旋转规则"},
    )
    assert manual_note.status_code == 200
    manual_id = manual_note.json()["data"]["id"]

    list_notes = client.get(f"/api/v1/notes?course_id={ids['c1']}", headers=stu1_h)
    assert list_notes.json()["data"]["total"] == 2

    upd_note = client.put(
        f"/api/v1/notes/{note_id}",
        headers=stu1_h,
        json={"title": "红黑树核心问答笔记（已修订）"},
    )
    assert upd_note.status_code == 200
    assert upd_note.json()["data"]["title"] == "红黑树核心问答笔记（已修订）"

    assert client.get(f"/api/v1/notes/{note_id}", headers=stu2_h).json()["code"] == 40301
    assert client.delete(f"/api/v1/notes/{manual_id}", headers=stu1_h).status_code == 200
    assert client.delete(f"/api/v1/ai/sessions/{session_id}", headers=stu1_h).status_code == 200


# ---------------------------------------------------------------------------
# 3. Teacher Smart Lesson Preparation (SSE + Append / Replace Import)
# ---------------------------------------------------------------------------
def test_teacher_lesson_prep_sse_and_import(
    client: TestClient, seeded_users: dict[str, User], monkeypatch: pytest.MonkeyPatch
):
    fake_llm = FakeLlmClient()
    fake_llm.stream_chunks = ["# 数据结构与算法教学大纲\n\n", "## 第一章 线性表\n掌握顺序表与链表。"]
    fake_llm.json_response = {
        "syllabus_md": "# 数据结构与算法教学大纲\n\n面向计科本科核心课程。",
        "chapters": [
            {
                "title": "第2章 线性表与链表",
                "week_no": 2,
                "summary": "掌握顺序表与单双链表操作。",
                "knowledge_points": [
                    {"name": "顺序表插入删除", "description": "时间复杂度 O(n)", "difficulty": "easy"},
                    {"name": "单链表逆置", "description": "双指针原地反转", "difficulty": "medium"},
                ],
            },
            {
                "title": "第3章 图论基础",
                "week_no": 5,
                "summary": "掌握图的存储与最短路算法。",
                "knowledge_points": [
                    {"name": "Dijkstra算法", "description": "非负权单源最短路径", "difficulty": "hard"},
                ],
            },
        ],
    }
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")

    # Student forbidden
    stu_try = client.post(
        "/api/v1/ai/lesson-prep/generate",
        headers=stu1_h,
        json={"course_id": ids["c1"], "topic": "算法", "objectives": "掌握算法"},
    )
    assert stu_try.status_code == 403

    # Teacher SSE generate
    gen_resp = client.post(
        "/api/v1/ai/lesson-prep/generate",
        headers=tch1_h,
        json={
            "course_id": ids["c1"],
            "topic": "数据结构与算法进阶",
            "objectives": "系统掌握线性表、树与图论核心算法及复杂度分析",
            "total_hours": 64,
            "total_weeks": 16,
        },
    )
    assert gen_resp.status_code == 200
    events = _parse_sse_events(gen_resp.text)
    done_data = next(p for name, p in events if name == "done")
    structured = done_data["structured_data"]
    assert len(structured["chapters"]) == 2
    assert structured["chapters"][0]["knowledge_points"][0]["difficulty"] == "easy"

    # Append import: existing 1 chapter + 2 new chapters = 3 chapters
    imp_append = client.post(
        f"/api/v1/courses/{ids['c1']}/lesson-prep/import",
        headers=tch1_h,
        json={
            "mode": "append",
            "syllabus_md": structured["syllabus_md"],
            "chapters": structured["chapters"],
        },
    )
    assert imp_append.status_code == 200
    assert imp_append.json()["data"]["imported_chapters"] == 2
    assert imp_append.json()["data"]["imported_knowledge_points"] == 3

    tree_after_append = client.get(f"/api/v1/courses/{ids['c1']}/chapters", headers=tch1_h).json()["data"]
    assert len(tree_after_append) == 3

    # Replace import: replaces all existing chapters with the 2 imported chapters
    imp_replace = client.post(
        f"/api/v1/courses/{ids['c1']}/lesson-prep/import",
        headers=tch1_h,
        json={
            "mode": "replace",
            "syllabus_md": "# 全新替换大纲",
            "chapters": structured["chapters"],
        },
    )
    assert imp_replace.status_code == 200
    tree_after_replace = client.get(f"/api/v1/courses/{ids['c1']}/chapters", headers=tch1_h).json()["data"]
    assert len(tree_after_replace) == 2
    course_detail = client.get(f"/api/v1/courses/{ids['c1']}", headers=tch1_h).json()["data"]
    assert course_detail["syllabus_content"] == "# 全新替换大纲"


# ---------------------------------------------------------------------------
# 4. Teacher Smart Homework Grading (PII, >8000 Truncation, State Machine, Rollback)
# ---------------------------------------------------------------------------
def test_ai_grading_state_machine_pii_truncation_and_rollback(
    client: TestClient,
    db_session: Session,
    seeded_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
):
    fake_llm = FakeLlmClient()
    fake_llm.json_response = {
        "suggested_score": 86.5,
        "deduction_details": [
            {"item": "边界条件证明", "deduct": 8.5, "reason": "缺少空树边界说明"},
            {"item": "复杂度推导", "deduct": 5.0, "reason": "未写出递推式"},
        ],
        "suggested_comment": "整体思路清晰，但边界条件分析不够完备。",
    }
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")
    stu2_h = auth_headers(client, "220102", "Student@123")

    deadline = (datetime.now() + timedelta(days=5)).isoformat()
    hw_id = client.post(
        f"/api/v1/courses/{ids['c1']}/homeworks",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp1"],
            "title": "红黑树插入平衡作业",
            "description": "请推导红黑树插入后的旋转修复过程。",
            "reference_answer": "通过变色、左旋与右旋恢复五条性质。",
            "grading_rubric": "逻辑完整 60 分，复杂度与边界 40 分。",
            "max_score": 100.0,
            "deadline_at": deadline,
        },
    ).json()["data"]["id"]

    # Student 1 submits >8500 chars with PII
    long_answer = (
        "姓名：王小明，学号：220101，手机号13987654321，邮箱stu1@school.edu.cn。\n"
        + ("红黑树插入分析正文内容。" * 850)
        + "\n结论：最终树高不超过 2log(n+1)。"
    )
    assert len(long_answer) > 8000
    sub1_id = client.post(
        f"/api/v1/homeworks/{hw_id}/submissions",
        headers=stu1_h,
        data={"content_text": long_answer},
    ).json()["data"]["id"]

    # Student 2 submits short answer
    sub2_id = client.post(
        f"/api/v1/homeworks/{hw_id}/submissions",
        headers=stu2_h,
        data={"content_text": "陈小红的红黑树插入作业：先按BST插入红色节点，再按叔节点颜色分情况修复。"},
    ).json()["data"]["id"]

    # Batch AI grading for sub1
    batch_resp = client.post(
        "/api/v1/ai/grading/batch",
        headers=tch1_h,
        json={"homework_id": hw_id, "submission_ids": [sub1_id]},
    )
    assert batch_resp.status_code == 200
    b_data = batch_resp.json()["data"]
    assert b_data["succeeded"] == 1
    assert b_data["failed"] == 0
    item1 = b_data["results"][0]
    assert item1["status"] == "ai_draft"  # MUST NOT be published!
    rec1 = item1["ai_grading_record"]
    assert rec1["review_status"] == "pending_review"
    assert rec1["suggested_score"] == 86.5
    assert rec1["is_truncated"] is True
    assert "已脱敏" in rec1["pii_masked_summary"]

    # Verify prompt sent to LLM had PII stripped and truncation marker injected
    llm_prompt_str = json.dumps(fake_llm.json_calls[-1], ensure_ascii=False)
    assert "王小明" not in llm_prompt_str
    assert "220101" not in llm_prompt_str
    assert "13987654321" not in llm_prompt_str
    assert "stu1@school.edu.cn" not in llm_prompt_str
    assert "头尾保留截断" in llm_prompt_str

    # GET /homeworks/{id}/submissions includes ai_grading_record
    subs_list = client.get(f"/api/v1/homeworks/{hw_id}/submissions", headers=tch1_h).json()["data"]["items"]
    sub1_view = next(x for x in subs_list if x["id"] == sub1_id)
    assert sub1_view["status"] == "ai_draft"
    assert sub1_view["ai_grading_record"] is not None
    assert sub1_view["ai_grading_record"]["is_truncated"] is True

    # Student1 still CANNOT see unpublished score!
    my_sub1 = client.get(f"/api/v1/homeworks/{hw_id}/submissions/my", headers=stu1_h).json()["data"]
    assert my_sub1["status"] == "ai_draft"
    assert my_sub1["final_score"] is None

    # Teacher saves draft first -> stays ai_draft & pending_review
    draft_resp = client.put(
        f"/api/v1/submissions/{sub1_id}/grade",
        headers=tch1_h,
        json={"final_score": 89.0, "teacher_comment": "复核微调草稿", "action": "save_draft"},
    )
    assert draft_resp.status_code == 200
    assert draft_resp.json()["data"]["status"] == "ai_draft"
    assert draft_resp.json()["data"]["ai_grading_record"]["review_status"] == "pending_review"

    # Teacher confirms and publishes -> status becomes published & review_status becomes modified
    pub_resp = client.put(
        f"/api/v1/submissions/{sub1_id}/grade",
        headers=tch1_h,
        json={"final_score": 90.0, "teacher_comment": "复核通过，分析深入。", "action": "publish"},
    )
    assert pub_resp.status_code == 200
    assert pub_resp.json()["data"]["status"] == "published"
    assert pub_resp.json()["data"]["final_score"] == 90.0
    assert pub_resp.json()["data"]["ai_grading_record"]["review_status"] == "modified"

    # Failure rollback test: LLM raises 50301 -> sub2 rolls back from ai_grading -> submitted
    fake_llm.raise_on_json = AppException(ErrorCode.AI_SERVICE_UNAVAILABLE, "模拟 DeepSeek 超时")
    fail_batch = client.post(
        "/api/v1/ai/grading/batch",
        headers=tch1_h,
        json={"homework_id": hw_id, "submission_ids": [sub2_id]},
    )
    assert fail_batch.status_code == 200
    f_data = fail_batch.json()["data"]
    assert f_data["failed"] == 1
    assert f_data["results"][0]["status"] == "submitted"
    assert f_data["results"][0]["degraded_to_manual"] is True

    # Verify DB status really rolled back to submitted
    db_session.expire_all()
    sub2_db = db_session.get(HomeworkSubmission, sub2_id)
    assert sub2_db is not None and sub2_db.status == "submitted"

    # Verify ai_grading lock blocks manual publish with 40904
    sub2_db.status = "ai_grading"
    db_session.commit()
    locked_resp = client.put(
        f"/api/v1/submissions/{sub2_id}/grade",
        headers=tch1_h,
        json={"final_score": 80.0, "teacher_comment": "人工评分", "action": "publish"},
    )
    assert locked_resp.status_code == 409
    assert locked_resp.json()["code"] == 40904


# ---------------------------------------------------------------------------
# 5. Dual-Source Wrong Question Diagnosis, Targeted Practice & AI Wrong Analysis
# ---------------------------------------------------------------------------
def test_dual_source_wrong_diagnosis_practice_and_ai_analysis(
    client: TestClient,
    db_session: Session,
    seeded_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
):
    fake_llm = FakeLlmClient()
    fake_llm.stream_chunks = ["### 错因剖析\n", "混淆了红黑树根节点颜色规则，根节点必须为黑色。"]
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")

    # Add a resource linked to KP1 so diagnosis recommends it
    client.post(
        f"/api/v1/courses/{ids['c1']}/resources",
        headers=tch1_h,
        data={
            "title": "红黑树补习讲义",
            "resource_type": "handout",
            "chapter_id": str(ids["ch1"]),
            "knowledge_point_id": str(ids["kp1"]),
        },
        files={"file": ("rb_review.txt", "红黑树根节点必须为黑色，不能出现连续红色节点。".encode("utf-8"), "text/plain")},
    )

    # Create 2 questions for KP1 and 1 question for KP2
    q1_id = client.post(
        f"/api/v1/courses/{ids['c1']}/questions",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp1"],
            "question_type": "single_choice",
            "stem": "红黑树的根节点颜色必须是？",
            "options_json": [{"key": "A", "text": "红色"}, {"key": "B", "text": "黑色"}],
            "answer_json": "B",
            "analysis": "根据红黑树定义，根节点必须为黑色。",
            "difficulty": "easy",
        },
    ).json()["data"]["id"]

    q2_id = client.post(
        f"/api/v1/courses/{ids['c1']}/questions",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp1"],
            "question_type": "true_false",
            "stem": "红黑树允许两个红色节点直接相连。",
            "answer_json": False,
            "analysis": "红色节点的子节点必须均为黑色。",
            "difficulty": "medium",
        },
    ).json()["data"]["id"]

    q3_id = client.post(
        f"/api/v1/courses/{ids['c1']}/questions",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp2"],
            "question_type": "single_choice",
            "stem": "大顶堆堆顶元素是？",
            "options_json": [{"key": "A", "text": "最大值"}, {"key": "B", "text": "最小值"}],
            "answer_json": "A",
            "analysis": "大顶堆满足父节点大于等于子节点。",
            "difficulty": "easy",
        },
    ).json()["data"]["id"]

    # Source 1: Student fails q1 in a published quiz -> auto records wrong_questions(is_mastered=0) on KP1
    now = datetime.now()
    qz_id = client.post(
        f"/api/v1/courses/{ids['c1']}/quizzes",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "title": "树结构小测",
            "start_at": (now - timedelta(hours=1)).isoformat(),
            "end_at": (now + timedelta(hours=2)).isoformat(),
            "duration_minutes": 30,
            "max_attempts": 1,
            "status": "published",
            "questions": [{"question_id": q1_id, "score": 100.0, "sort_order": 1}],
        },
    ).json()["data"]["id"]
    att_id = client.post(f"/api/v1/quizzes/{qz_id}/attempts", headers=stu1_h).json()["data"]["id"]
    client.post(
        f"/api/v1/quiz-attempts/{att_id}/submit",
        headers=stu1_h,
        json={"answers": [{"question_id": q1_id, "student_answer_json": "A"}]},
    )

    # Source 2: Student gets low published homework score (55/100 < 70%) on KP2, and high score (88/100) on KP3
    deadline = (now + timedelta(days=3)).isoformat()
    hw_low_id = client.post(
        f"/api/v1/courses/{ids['c1']}/homeworks",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp2"],
            "title": "二叉堆建堆作业",
            "description": "实现自底向上建堆",
            "max_score": 100.0,
            "deadline_at": deadline,
        },
    ).json()["data"]["id"]
    sub_low_id = client.post(
        f"/api/v1/homeworks/{hw_low_id}/submissions",
        headers=stu1_h,
        data={"content_text": "建堆过程略"},
    ).json()["data"]["id"]
    client.put(
        f"/api/v1/submissions/{sub_low_id}/grade",
        headers=tch1_h,
        json={"final_score": 55.0, "teacher_comment": "缺少下滤细节", "action": "publish"},
    )

    hw_high_id = client.post(
        f"/api/v1/courses/{ids['c1']}/homeworks",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp3"],
            "title": "二叉树遍历作业",
            "description": "实现中序遍历",
            "max_score": 100.0,
            "deadline_at": deadline,
        },
    ).json()["data"]["id"]
    sub_high_id = client.post(
        f"/api/v1/homeworks/{hw_high_id}/submissions",
        headers=stu1_h,
        data={"content_text": "中序遍历完整代码"},
    ).json()["data"]["id"]
    client.put(
        f"/api/v1/submissions/{sub_high_id}/grade",
        headers=tch1_h,
        json={"final_score": 88.0, "teacher_comment": "优秀", "action": "publish"},
    )

    # Check dual-source diagnosis
    diag = client.get(f"/api/v1/courses/{ids['c1']}/wrong-questions/diagnosis", headers=stu1_h).json()["data"]
    assert diag["summary"]["weak_kp_count"] == 2
    assert diag["summary"]["unmastered_wrong_count"] == 1
    assert diag["summary"]["weak_homework_count"] == 1

    weak_kp_ids = {w["knowledge_point_id"] for w in diag["weak_knowledge_points"]}
    assert weak_kp_ids == {ids["kp1"], ids["kp2"]}
    assert ids["kp3"] not in weak_kp_ids

    kp1_diag = next(w for w in diag["weak_knowledge_points"] if w["knowledge_point_id"] == ids["kp1"])
    assert "quiz" in kp1_diag["sources"]
    assert len(kp1_diag["recommended_resources"]) >= 1

    kp2_diag = next(w for w in diag["weak_knowledge_points"] if w["knowledge_point_id"] == ids["kp2"])
    assert "homework" in kp2_diag["sources"]
    assert len(diag["weak_homeworks"]) == 1
    assert diag["weak_homeworks"][0]["score_rate"] == 55.0

    # Verify student overview matches dual-source weak knowledge points
    ov = client.get("/api/v1/student/overview", headers=stu1_h).json()["data"]
    ov_kp_ids = {w["knowledge_point_id"] for w in ov["weak_knowledge_points"]}
    assert ov_kp_ids == {ids["kp1"], ids["kp2"]}

    # Targeted practice returns questions for KP1/KP2 without exposing answer_json
    prac = client.get(f"/api/v1/courses/{ids['c1']}/wrong-questions/practice", headers=stu1_h).json()["data"]
    prac_qids = {item["question_id"] for item in prac["items"]}
    assert {q1_id, q2_id, q3_id}.issubset(prac_qids)
    assert all("answer_json" not in item for item in prac["items"])

    # AI wrong analysis (SSE) writes back ai_diagnosis to wrong_questions
    wq_id = diag["wrong_questions"][0]["id"]
    ana_resp = client.post(
        "/api/v1/ai/tutor/wrong-analysis",
        headers=stu1_h,
        json={"course_id": ids["c1"], "wrong_question_id": wq_id},
    )
    assert ana_resp.status_code == 200
    ana_events = _parse_sse_events(ana_resp.text)
    ana_done = next(p for name, p in ana_events if name == "done")
    assert ana_done["saved_to_diagnosis"] is True
    db_session.expire_all()
    wq_db = db_session.get(WrongQuestion, wq_id)
    assert wq_db is not None and "根节点必须为黑色" in (wq_db.ai_diagnosis or "")

    # Practice check: wrong answer keeps is_mastered=False and increments wrong_count
    chk_wrong = client.post(
        "/api/v1/wrong-questions/practice/check",
        headers=stu1_h,
        json={"question_id": q1_id, "student_answer_json": "A"},
    ).json()["data"]
    assert chk_wrong["is_correct"] is False
    assert chk_wrong["is_mastered"] is False
    assert chk_wrong["wrong_count"] == 2

    # Practice check: correct answer marks is_mastered=True
    chk_right = client.post(
        "/api/v1/wrong-questions/practice/check",
        headers=stu1_h,
        json={"question_id": q1_id, "student_answer_json": "B"},
    ).json()["data"]
    assert chk_right["is_correct"] is True
    assert chk_right["is_mastered"] is True

    # After mastering KP1's wrong question, diagnosis now only has KP2 weak homework!
    diag_after = client.get(f"/api/v1/courses/{ids['c1']}/wrong-questions/diagnosis", headers=stu1_h).json()["data"]
    assert diag_after["summary"]["unmastered_wrong_count"] == 0
    assert {w["knowledge_point_id"] for w in diag_after["weak_knowledge_points"]} == {ids["kp2"]}


# ---------------------------------------------------------------------------
# 6. QA Audit Regression Tests (Replace FK/Vector Cleanup, Natural Chinese RAG, Chapter Move Sync)
# ---------------------------------------------------------------------------
def test_qa_audit_fixes_replace_guard_natural_rag_and_chapter_sync(
    client: TestClient,
    seeded_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
):
    from app.ai_engine.vector_retriever import vector_retriever
    from app.storage.file_storage import resolve_safe_path

    fake_llm = FakeLlmClient()
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")

    # (Fix 2) Natural Chinese query with conversational/instruction phrases >= 0.35, unrelated < 0.25
    stack_md = (
        "# 栈的定义与操作\n"
        "栈（Stack）是一种遵循后进先出（LIFO）原则的受限线性表，"
        "仅允许在栈顶进行压栈（push）和出栈（pop）操作。\n"
    ).encode("utf-8")
    r_stack = client.post(
        f"/api/v1/courses/{ids['c1']}/resources",
        headers=tch1_h,
        data={"title": "栈讲义", "resource_type": "handout", "chapter_id": str(ids["ch1"])},
        files={"file": ("stack.md", stack_md, "text/markdown")},
    )
    assert r_stack.status_code == 200
    stack_res_id = r_stack.json()["data"]["id"]

    hits = vector_retriever.search(
        course_id=ids["c1"],
        query="栈遵循什么存取原则？请一句话回答。",
        top_k=5,
        similarity_threshold=0.35,
    )
    assert len(hits) >= 1
    assert hits[0].resource_id == stack_res_id
    assert hits[0].similarity >= 0.35

    # Unrelated queries must NOT trigger false recall (< 0.25)
    for unrelated_q in (
        "TCP拥塞控制的慢启动和快恢复阶段是什么？",
        "数据库事务的ACID原子性和持久性怎么保证？",
    ):
        no_hits = vector_retriever.search(
            course_id=ids["c1"],
            query=unrelated_q,
            top_k=5,
            similarity_threshold=0.25,
        )
        assert no_hits == []

    # (Fix 3) Moving an indexed resource to another chapter updates Chroma metadata for chapter summarize
    ch1_new = client.post(
        f"/api/v1/courses/{ids['c1']}/chapters",
        headers=tch1_h,
        json={"title": "第二章 栈与队列", "week_no": 2, "sort_order": 2},
    ).json()["data"]["id"]
    upd_ch = client.put(
        f"/api/v1/resources/{stack_res_id}",
        headers=tch1_h,
        json={"chapter_id": ch1_new},
    )
    assert upd_ch.status_code == 200
    assert upd_ch.json()["data"]["vector_status"] == "indexed"
    assert vector_retriever.get_chunks_by_filter(course_id=ids["c1"], chapter_id=ids["ch1"]) == []
    moved_chunks = vector_retriever.get_chunks_by_filter(course_id=ids["c1"], chapter_id=ch1_new)
    assert len(moved_chunks) >= 1
    assert all(c.chapter_id == ch1_new for c in moved_chunks)

    fake_llm.stream_chunks = ["## 栈与队列总结\n", "栈遵循 LIFO 后进先出原则。"]
    sum_resp = client.post(
        "/api/v1/ai/tutor/summarize",
        headers=stu1_h,
        json={"course_id": ids["c1"], "chapter_id": ch1_new},
    )
    assert sum_resp.status_code == 200
    sum_events = _parse_sse_events(sum_resp.text)
    sum_cits = next(p for n, p in sum_events if n == "citations")["sources"]
    assert any(s["resource_id"] == stack_res_id for s in sum_cits)

    # (Fix 1a) Replace import blocked cleanly with friendly Chinese message when course has question_bank rows
    client.post(
        f"/api/v1/courses/{ids['c1']}/questions",
        headers=tch1_h,
        json={
            "chapter_id": ids["ch1"],
            "knowledge_point_id": ids["kp1"],
            "question_type": "true_false",
            "stem": "栈遵循先进先出原则。",
            "answer_json": False,
            "difficulty": "easy",
        },
    )
    blocked_replace = client.post(
        f"/api/v1/courses/{ids['c1']}/lesson-prep/import",
        headers=tch1_h,
        json={
            "mode": "replace",
            "syllabus_md": "# 尝试覆盖大纲",
            "chapters": [{"title": "新第一章", "week_no": 1, "summary": "概要", "knowledge_points": []}],
        },
    )
    assert blocked_replace.status_code == 400
    assert blocked_replace.json()["code"] == 40001
    assert "追加导入" in blocked_replace.json()["message"]
    assert "IntegrityError" not in blocked_replace.json()["message"]

    # (Fix 1b) Replace import on course without questions cleans up cascade-deleted resource files & Chroma chunks
    c2_res = client.post(
        f"/api/v1/courses/{ids['c2']}/resources",
        headers=tch1_h,
        data={"title": "TCP讲义", "resource_type": "handout", "chapter_id": str(ids["ch2"])},
        files={"file": ("tcp_old.md", "# TCP拥塞控制\n慢启动与拥塞避免阶段。".encode("utf-8"), "text/markdown")},
    ).json()["data"]
    c2_disk_path = resolve_safe_path(c2_res["file_path"])
    assert c2_disk_path.exists()
    assert len(vector_retriever.get_chunks_by_filter(course_id=ids["c2"])) >= 1

    ok_replace = client.post(
        f"/api/v1/courses/{ids['c2']}/lesson-prep/import",
        headers=tch1_h,
        json={
            "mode": "replace",
            "syllabus_md": "# 计算机网络新版大纲",
            "chapters": [
                {
                    "title": "第1章 网络体系结构",
                    "week_no": 1,
                    "summary": "OSI与TCP/IP模型",
                    "knowledge_points": [{"name": "五层协议栈", "description": "物理到应用层", "difficulty": "easy"}],
                }
            ],
        },
    )
    assert ok_replace.status_code == 200
    assert not c2_disk_path.exists()
    assert vector_retriever.get_chunks_by_filter(course_id=ids["c2"]) == []


# ---------------------------------------------------------------------------
# 7. Teacher AI Question Bank Smart Parse (DOCX/PDF/Text) & Atomic Batch Import
# ---------------------------------------------------------------------------
def test_ai_question_bank_parse_and_batch_import(
    client: TestClient,
    seeded_users: dict[str, User],
    monkeypatch: pytest.MonkeyPatch,
):
    fake_llm = FakeLlmClient()
    ids, tch1_h = _setup_two_courses(client, seeded_users)
    stu1_h = auth_headers(client, "220101", "Student@123")

    fake_llm.json_response = {
        "questions": [
            {
                "question_type": "单选题",
                "stem": "红黑树根节点必须是什么颜色？",
                "options_json": [
                    {"key": "A", "text": "红色"},
                    {"key": "B", "text": "黑色"},
                    {"key": "C", "text": "任意颜色"},
                ],
                "answer_json": "B",
                "analysis": "红黑树性质 2 规定根节点必为黑色。",
                "difficulty": "简单",
                "chapter_id": ids["ch1"],
                "knowledge_point_id": ids["kp1"],
            },
            {
                "question_type": "multi_choice",
                "stem": "关于二叉堆的说法，哪些正确？",
                "options_json": ["A. 是完全二叉树", "B. 适合实现优先队列", "C. 查找任意元素为O(1)"],
                "answer_json": ["A", "B"],
                "analysis": "二叉堆基于完全二叉树，适合优先队列。",
                "difficulty": "medium",
                "chapter_id": ids["ch1"],
                "knowledge_point_id": ids["kp2"],
            },
            {
                "question_type": "判断题",
                "stem": "红黑树任意路径上黑高相同。",
                "answer_json": True,
                "analysis": "红黑树性质 5。",
                "difficulty": "easy",
                "chapter_id": ids["ch1"],
                "knowledge_point_id": ids["kp1"],
            },
            {
                "question_type": "简答题",
                "stem": "简述红黑树相比 AVL 树的优势。",
                "answer_json": "红黑树通过放宽平衡条件减少插入删除时的旋转次数，综合写性能更优。",
                "analysis": "考查平衡树取舍。",
                "difficulty": "hard",
                "chapter_id": ids["ch1"],
                "knowledge_point_id": ids["kp1"],
            },
        ]
    }
    monkeypatch.setattr(ai_svc_mod, "llm_client", fake_llm)

    # Student forbidden -> 40301
    r_stu = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/ai-parse",
        headers=stu1_h,
        data={"raw_text": "1. 测试题"},
    )
    assert r_stu.status_code == 403

    # Empty input -> 40001
    r_empty = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/ai-parse",
        headers=tch1_h,
        data={"raw_text": "   "},
    )
    assert r_empty.status_code == 400
    assert r_empty.json()["code"] == 40001

    # Invalid file extension -> 40002
    r_bad_ext = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/ai-parse",
        headers=tch1_h,
        files={"file": ("virus.exe", b"MZ123", "application/octet-stream")},
    )
    assert r_bad_ext.status_code == 400
    assert r_bad_ext.json()["code"] == 40002

    # Scanned blank PDF without pasted text -> 40001 friendly hint
    r_scan = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/ai-parse",
        headers=tch1_h,
        files={"file": ("scan.pdf", _make_blank_pdf_bytes(), "application/pdf")},
    )
    assert r_scan.status_code == 400
    assert "扫描版" in r_scan.json()["message"]

    # Parse valid DOCX + pasted text containing PII -> masks PII & returns 4 normalized drafts (does NOT insert yet!)
    docx_bytes = _make_docx_bytes(
        "数据结构期末试卷",
        "出卷联系手机 13800138000，邮箱 teacher@edu.cn。1. 红黑树根节点颜色？2. 二叉堆性质？",
    )
    r_parse = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/ai-parse",
        headers=tch1_h,
        data={"raw_text": "3. 红黑树黑高相同吗？\n4. 简述红黑树优势。", "max_questions": "10"},
        files={
            "file": (
                "exam.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_parse.status_code == 200, r_parse.text
    p_data = r_parse.json()["data"]
    assert p_data["total_parsed"] == 4
    assert p_data["is_truncated"] is False
    assert "已脱敏" in p_data["pii_masked_summary"]
    assert len(p_data["items"]) == 4
    assert p_data["items"][0]["question_type"] == "single_choice"
    assert p_data["items"][1]["question_type"] == "multi_choice"
    assert p_data["items"][1]["options_json"][0] == {"key": "A", "text": "是完全二叉树"}
    assert p_data["items"][2]["question_type"] == "true_false"
    assert p_data["items"][2]["answer_json"] is True
    assert p_data["items"][3]["question_type"] == "short_answer"

    # Verify PII was stripped from LLM prompt
    prompt_str = json.dumps(fake_llm.json_calls[-1], ensure_ascii=False)
    assert "13800138000" not in prompt_str
    assert "teacher@edu.cn" not in prompt_str

    # Ensure parse did NOT write into question_bank before teacher confirms
    before_list = client.get(f"/api/v1/courses/{ids['c1']}/questions", headers=tch1_h).json()["data"]
    assert before_list["total"] == 0

    # Batch import invalid item -> atomic rejection with item index
    bad_imp = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/batch-import",
        headers=tch1_h,
        json={
            "items": [
                {
                    "chapter_id": ids["ch1"],
                    "knowledge_point_id": ids["kp1"],
                    "question_type": "single_choice",
                    "stem": "合法题",
                    "options_json": [{"key": "A", "text": "1"}, {"key": "B", "text": "2"}],
                    "answer_json": "A",
                    "difficulty": "easy",
                },
                {
                    "chapter_id": ids["ch1"],
                    "knowledge_point_id": ids["kp1"],
                    "question_type": "single_choice",
                    "stem": "非法答案题",
                    "options_json": [{"key": "A", "text": "1"}, {"key": "B", "text": "2"}],
                    "answer_json": "Z",
                    "difficulty": "easy",
                },
            ]
        },
    )
    assert bad_imp.status_code == 400
    assert "第 2 题" in bad_imp.json()["message"]
    assert client.get(f"/api/v1/courses/{ids['c1']}/questions", headers=tch1_h).json()["data"]["total"] == 0

    # Batch import all 4 parsed drafts -> succeeds atomically
    imp_payload = [
        {
            "chapter_id": it["chapter_id"],
            "knowledge_point_id": it["knowledge_point_id"],
            "question_type": it["question_type"],
            "stem": it["stem"],
            "options_json": it["options_json"],
            "answer_json": it["answer_json"],
            "analysis": it["analysis"],
            "difficulty": it["difficulty"],
        }
        for it in p_data["items"]
    ]
    r_imp = client.post(
        f"/api/v1/courses/{ids['c1']}/questions/batch-import",
        headers=tch1_h,
        json={"items": imp_payload},
    )
    assert r_imp.status_code == 200, r_imp.text
    assert r_imp.json()["data"]["imported_count"] == 4
    assert len(r_imp.json()["data"]["question_ids"]) == 4

    after_list = client.get(f"/api/v1/courses/{ids['c1']}/questions", headers=tch1_h).json()["data"]
    assert after_list["total"] == 4

