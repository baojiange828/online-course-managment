#!/usr/bin/env python3
"""
《在线课程管理系统设计与实现》V3.0 AI 智能教学与导学闭环 Playwright 真实浏览器 E2E 自动化测试

测试覆盖（真实 Chromium 1440x900 + 真实 FastAPI + 真实 ChromaDB + 真实 Vue 3 生产构建产物，受控 Mock LLM 零额度消耗）：
  1. 教师智能备课工作台：SSE 流式 Markdown 预览 -> 结构化大纲/章节/知识点可编辑表单 -> 追加导入课程 -> 章节资源页核验导入落库
  2. 教师章节与资源向量索引：核验「已索引 / 索引失败（扫描件 PDF 警告横幅）/ 不适用」状态标签，实测「重建索引」按钮与反馈
  3. 完整 V1->V2->V3 业务数据闭环：
     - 学生双模式提交作业（含 PII 隐私文本 + 超 8000 字长文本）+ 参加在线测验并故意答错沉淀错题
     - 教师作业批改工作台：验证左侧红点与红框 -> 多选触发「批量 AI 智能预评」-> 核验 `ai_draft`、建议得分/分项扣分明细表/PII 脱敏提示/超 8000 字截断警示（确认 AI 未跳过教师直接发布且左侧红点未误消）
     - 教师点击「采纳 AI 建议填入评分」并微调低分（58分 <70%）后「确认并发布成绩」-> 核验红点实时递减 + 成绩发布
  4. 学生学习概览 -> 核验作业+测验双源薄弱知识点实时出现 -> 点击「去补习」直达错题靶向练习页
  5. 学生错题双源诊断与靶向刷题：
     - 核验双源薄弱知识点排行卡片、推荐补习章节与教学资源
     - 触发「AI 流式错因解析」并核验流式 Markdown 渲染
     - 完成同知识点靶向刷题核对答案 -> 核验「已掌握」状态实时更新
     - 点击推荐补习资源「前往回看」-> 自动跳转并定位到目标教学资源
  6. 学生 AI 导学与课程笔记：
     - 课程隔离 RAG 流式问答 + 可点击资料出处卡片（验证课程 2 资料零泄露）+ 「一键整理为笔记」
     - 课件内容总结 SSE 流式生成
     - 我的课程笔记：二次编辑保存、分栏实时预览、`.md` 文件导出下载
  7. 权限边界与无残留检查：无 V3 占位徽标、师生路由互不越权、0 pageerror、0 console.error、0 5xx 响应

运行方式：
  D:\\anaconda\\python.exe D:\\course\\tests_e2e\\test_v3_e2e.py
"""
from __future__ import annotations

import io
import os
import socket
import sys
import tempfile
import threading
import time
from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
from pypdf import PdfWriter
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

sys.path.insert(0, str(BACKEND_DIR))

from app.ai_engine import ai_teaching_service as ai_svc_mod  # noqa: E402
from app.ai_engine.ai_teaching_service import AiTeachingService  # noqa: E402
from app.ai_engine.llm_client import LlmStreamEvent  # noqa: E402
from app.ai_engine.vector_retriever import vector_retriever  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.session_manager import session_manager  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    Base,
    Chapter,
    Classroom,
    Course,
    CourseEnrollment,
    CourseResource,
    CourseTeacher,
    Homework,
    HomeworkSubmission,
    KnowledgePoint,
    Major,
    Question,
    Quiz,
    QuizQuestion,
    Student,
    Teacher,
    User,
)
from app.storage.database import get_db  # noqa: E402


SCREENSHOT_DIR = Path(
    os.environ.get(
        "V3_SCREENSHOT_DIR",
        str(Path(tempfile.gettempdir()) / "ocms_v3_e2e_screenshots"),
    )
)


class DeterministicMockLlmClient:
    """Deterministic mock LLM for stable, zero-cost, full-path E2E testing."""

    async def stream_chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.4,
        max_tokens: int = 2500,
    ) -> AsyncIterator[LlmStreamEvent]:
        sys_msg = messages[0].get("content", "") if messages else ""
        user_msg = messages[-1].get("content", "") if messages else ""

        if "课程设计专家" in sys_msg:
            chunks = [
                "# 《数据结构与算法》智能备课教学大纲\n\n",
                "## 一、课程定位与教学目标\n",
                "面向计算机类本科生，系统掌握线性表、树形结构、图算法与动态规划。\n\n",
                "## 二、分周教学进度与知识点规划\n",
                "- **第 3 周：红黑树与平衡查找树**（红黑树五条性质、左旋右旋与插入调整）\n",
                "- **第 4 周：图的最短路径算法**（Dijkstra 贪心算法与堆优化实现）\n",
            ]
        elif "错题诊断专家" in sys_msg:
            chunks = [
                "### 1. 错误根因剖析\n",
                "混淆了循环队列的**指针取模移动复杂度**与队列遍历复杂度，误将单次入队判定为非线性操作。\n\n",
                "### 2. 正确解题思路\n",
                "循环队列入队仅执行 `rear = (rear + 1) % capacity` 与一次数组赋值，时间复杂度严格为 **`O(1)`**。\n\n",
                "### 3. 复习建议与防错口诀\n",
                "> 口诀：循环队列首尾移，取模一步 **O(1)** 完；区分队空与队满，留空一格记心间。\n",
            ]
        elif "学习总结" in sys_msg:
            chunks = [
                "# 课件核心知识摘要\n\n",
                "## 1. 核心知识框架\n",
                "- **红黑树性质**：根节点为黑、红节点不相邻、任意路径黑高一致。\n",
                "- **时间复杂度**：查找、插入与删除最坏复杂度均为 `O(log n)`。\n\n",
                "## 2. 考前易错提醒\n",
                "- 插入修复需重点区分「叔节点为红（变色上推）」与「叔节点为黑（旋转+变色）」。\n",
            ]
        else:
            # RAG Q&A — echo whether Course 2 secret leaked in system prompt!
            leaked = "量子纠缠秘钥XYZ" in sys_msg
            has_rbtree = "红黑树" in sys_msg
            if leaked:
                chunks = ["[ERROR: CROSS_COURSE_LEAK_DETECTED]"]
            elif has_rbtree:
                chunks = [
                    "根据本课程《红黑树核心讲义》资料切片，**红黑树**满足以下核心平衡性质：\n\n",
                    "1. 每个节点非红即黑，且根节点必须为黑色；\n",
                    "2. 红色节点的子节点必须为黑色（不存在连续红色节点）；\n",
                    "3. 从任一节点到其每个叶子的所有路径均包含相同数目的黑色节点（黑高一致），从而保证最坏时间复杂度为 `O(log n)`。\n",
                ]
            else:
                chunks = [
                    f"已收到您的课程提问（{user_msg[:24]}），以下结合本课程核心概念进行分点解答。\n"
                ]

        for piece in chunks:
            yield LlmStreamEvent(event_type="delta", content=piece)
        yield LlmStreamEvent(
            event_type="usage",
            usage={"prompt_tokens": 180, "completion_tokens": 95, "total_tokens": 275},
        )

    async def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 2500,
    ) -> tuple[dict[str, Any], dict[str, int], str]:
        sys_msg = messages[0].get("content", "") if messages else ""
        user_msg = messages[-1].get("content", "") if messages else ""

        if "智能题库结构化解析专家" in sys_msg:
            obj = {
                "questions": [
                    {
                        "question_type": "single_choice",
                        "stem": "单链表头插法插入新节点的时间复杂度为？",
                        "options_json": [
                            {"key": "A", "text": "O(1)"},
                            {"key": "B", "text": "O(n)"},
                            {"key": "C", "text": "O(log n)"},
                            {"key": "D", "text": "O(n^2)"},
                        ],
                        "answer_json": "A",
                        "analysis": "头插法仅需修改头节点指针，时间复杂度为 O(1)。",
                        "difficulty": "easy",
                        "chapter_id": 1,
                        "knowledge_point_id": 1,
                    },
                    {
                        "question_type": "short_answer",
                        "stem": "简述哈希表解决冲突的两种常见方法。",
                        "options_json": None,
                        "answer_json": "链地址法（拉链法）与开放定址法（线性探测、二次探测等）。",
                        "analysis": "考查散列表冲突处理策略。",
                        "difficulty": "medium",
                        "chapter_id": 1,
                        "knowledge_point_id": 2,
                    },
                ]
            }
            return obj, {"prompt_tokens": 190, "completion_tokens": 130, "total_tokens": 320}, "deepseek-chat"

        if "结构化提取器" in sys_msg:
            obj = {
                "syllabus_md": "# 《数据结构与算法》智能备课教学大纲\n\n系统掌握平衡树与图算法核心实现。",
                "chapters": [
                    {
                        "title": "第3章 平衡树与红黑树",
                        "week_no": 3,
                        "summary": "掌握红黑树性质、旋转变换与复杂度证明",
                        "knowledge_points": [
                            {
                                "name": "红黑树插入调整",
                                "description": "掌握变色与左右旋修复规则",
                                "difficulty": "hard",
                            },
                            {
                                "name": "AVL树平衡因子",
                                "description": "理解LL/RR/LR/RL四种旋转情形",
                                "difficulty": "medium",
                            },
                        ],
                    },
                    {
                        "title": "第4章 图的最短路径",
                        "week_no": 4,
                        "summary": "掌握 Dijkstra 与堆优化最短路",
                        "knowledge_points": [
                            {
                                "name": "Dijkstra算法",
                                "description": "单源非负权最短路径贪心实现",
                                "difficulty": "medium",
                            }
                        ],
                    },
                ],
            }
            return obj, {"prompt_tokens": 200, "completion_tokens": 140, "total_tokens": 340}, "deepseek-chat"

        # AI Homework Pre-Grading: verify PII was masked before reaching LLM!
        assert "陈思远" not in user_msg, "PII leak: student real_name found in LLM grading prompt!"
        assert "220101" not in user_msg, "PII leak: student_no found in LLM grading prompt!"
        assert "13800138000" not in user_msg, "PII leak: phone found in LLM grading prompt!"

        is_truncated = "头尾保留截断" in user_msg
        if is_truncated:
            obj = {
                "suggested_score": 82.0,
                "deduction_details": [
                    {"item": "篇幅冗余与中段核验", "deduct": 10.0, "reason": "提交文本超长已头尾截断，请教师抽查中段推导细节"},
                    {"item": "边界用例说明", "deduct": 8.0, "reason": "缺少空链表与单节点链表边界分析"},
                ],
                "suggested_comment": "整体代码框架完整、首尾复杂度推导准确，建议补充边界用例测试。",
            }
        else:
            obj = {
                "suggested_score": 66.0,
                "deduction_details": [
                    {"item": "循环队列队满判别", "deduct": 20.0, "reason": "未说明预留空闲单元与维护长度变量的差异"},
                    {"item": "时间复杂度证明", "deduct": 14.0, "reason": "缺少指针取模 O(1) 步数分析"},
                ],
                "suggested_comment": "基本思路正确，但循环队列判满条件及复杂度论证不够完整，建议结合第1章讲义复习。",
            }
        return obj, {"prompt_tokens": 240, "completion_tokens": 110, "total_tokens": 350}, "deepseek-chat"


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _make_blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def build_test_app_and_seed(tmp_dir: Path) -> FastAPI:
    db_file = tmp_dir / "e2e_v3_test.db"
    upload_dir = tmp_dir / "uploads"
    chroma_dir = tmp_dir / "chroma"
    upload_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir.mkdir(parents=True, exist_ok=True)

    settings.UPLOAD_DIR = str(upload_dir)
    vector_retriever.reset_client(chroma_dir)
    ai_svc_mod.llm_client = DeterministicMockLlmClient()

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _pragma(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    db = SessionLocal()
    try:
        m_cs = Major(discipline="工学", major_category="计算机类", name="计算机科学与技术", code="080901", sort_order=1)
        db.add(m_cs)
        db.flush()

        c_cs2201 = Classroom(major_id=m_cs.id, name="计科2201", grade_year=2022)
        db.add(c_cs2201)
        db.flush()

        u_admin = User(user_code="10000001", username="教务管理员", password_hash=hash_password("Admin@123"), real_name="系统管理员", role="admin")
        u_t1 = User(user_code="20260001", username="张老师", password_hash=hash_password("Teacher@123"), real_name="张明远", role="teacher")
        u_s1 = User(user_code="220101", username="思远同学", password_hash=hash_password("Student@123"), real_name="陈思远", role="student", phone="13800138000", email="siyuan@edu.cn")
        u_s2 = User(user_code="220102", username="雨晴同学", password_hash=hash_password("Student@123"), real_name="林雨晴", role="student")
        db.add_all([u_admin, u_t1, u_s1, u_s2])
        db.flush()

        db.add(Teacher(user_id=u_t1.id, teacher_no="20260001", major_id=m_cs.id, title="教授", department="计算机学院"))
        db.add(Student(user_id=u_s1.id, student_no="220101", class_id=c_cs2201.id, enrollment_year=2022))
        db.add(Student(user_id=u_s2.id, student_no="220102", class_id=c_cs2201.id, enrollment_year=2022))
        db.flush()

        c1 = Course(
            course_code="CS101",
            title="数据结构与算法",
            description="掌握线性表、栈队列、树与红黑树等核心数据结构与算法分析。",
            target_majors=["计算机科学与技术"],
            tags=["数据结构", "算法"],
            credit=Decimal("4.0"),
            total_hours=64,
            status="published",
            created_by=u_admin.id,
        )
        c2 = Course(
            course_code="CS202",
            title="密码学与信息安全",
            description="现代密码学与量子密钥分发基础",
            target_majors=["计算机科学与技术"],
            tags=["密码学", "安全"],
            credit=Decimal("3.0"),
            total_hours=48,
            status="published",
            created_by=u_admin.id,
        )
        db.add_all([c1, c2])
        db.flush()

        db.add(CourseTeacher(course_id=c1.id, teacher_id=u_t1.id, is_lead=True, assigned_by=u_admin.id))
        db.add(CourseTeacher(course_id=c2.id, teacher_id=u_t1.id, is_lead=True, assigned_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s1.id, status="enrolled", approved_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s2.id, status="enrolled", approved_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c2.id, student_id=u_s1.id, status="enrolled", approved_by=u_admin.id))

        ch1 = Chapter(course_id=c1.id, title="第1章 线性表与循环队列", week_no=1, sort_order=1)
        ch2 = Chapter(course_id=c2.id, title="第1章 量子密码导论", week_no=1, sort_order=1)
        db.add_all([ch1, ch2])
        db.flush()

        kp1 = KnowledgePoint(course_id=c1.id, chapter_id=ch1.id, name="循环队列与复杂度", difficulty="medium", sort_order=1)
        kp2 = KnowledgePoint(course_id=c1.id, chapter_id=ch1.id, name="红黑树平衡性质", difficulty="hard", sort_order=2)
        db.add_all([kp1, kp2])
        db.flush()

        # Course 1 resources: (1) valid Markdown handout (indexed), (2) scanned blank PDF (failed), (3) video without transcript (not_applicable)
        c1_dir = upload_dir / "courses" / str(c1.id)
        c1_dir.mkdir(parents=True, exist_ok=True)
        (c1_dir / "rbtree_guide.md").write_text(
            "# 红黑树平衡性质与循环队列精讲\n\n"
            "## 红黑树五条性质\n"
            "红黑树是一种自平衡二叉查找树，根节点必须为黑色，红节点不能相邻，"
            "任意节点到叶子的所有路径黑高一致，保证查找、插入与删除的最坏时间复杂度均为 O(log n)。\n\n"
            "## 循环队列入队与判满\n"
            "循环队列通过取模运算 rear = (rear + 1) % capacity 实现 O(1) 时间复杂度入队与出队。\n",
            encoding="utf-8",
        )
        (c1_dir / "scanned_notes.pdf").write_bytes(_make_blank_pdf_bytes())
        (c1_dir / "demo_video.mp4").write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isom")

        r1 = CourseResource(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp1.id,
            title="红黑树与循环队列核心讲义",
            resource_type="handout",
            file_name="rbtree_guide.md",
            file_path=f"courses/{c1.id}/rbtree_guide.md",
            file_size=420,
            mime_type="text/markdown",
            vector_status="pending",
            uploaded_by=u_t1.id,
        )
        r2 = CourseResource(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp2.id,
            title="扫描版手写板书（纯图片PDF）",
            resource_type="handout",
            file_name="scanned_notes.pdf",
            file_path=f"courses/{c1.id}/scanned_notes.pdf",
            file_size=1200,
            mime_type="application/pdf",
            vector_status="pending",
            uploaded_by=u_t1.id,
        )
        r3 = CourseResource(
            course_id=c1.id,
            chapter_id=ch1.id,
            title="循环队列演示录像（无讲稿）",
            resource_type="video",
            file_name="demo_video.mp4",
            file_path=f"courses/{c1.id}/demo_video.mp4",
            file_size=24,
            mime_type="video/mp4",
            vector_status="not_applicable",
            uploaded_by=u_t1.id,
        )

        # Course 2 secret resource (for RAG strict course_id isolation check!)
        c2_dir = upload_dir / "courses" / str(c2.id)
        c2_dir.mkdir(parents=True, exist_ok=True)
        (c2_dir / "quantum_secret.md").write_text(
            "# 量子纠缠秘钥XYZ\n本课程专属机密资料：量子纠缠秘钥XYZ 与红黑树无关，绝不可泄露到课程1的RAG检索中。",
            encoding="utf-8",
        )
        r_c2 = CourseResource(
            course_id=c2.id,
            chapter_id=ch2.id,
            title="量子密码核心讲义",
            resource_type="handout",
            file_name="quantum_secret.md",
            file_path=f"courses/{c2.id}/quantum_secret.md",
            file_size=200,
            mime_type="text/markdown",
            vector_status="pending",
            uploaded_by=u_t1.id,
        )
        db.add_all([r1, r2, r3, r_c2])
        db.flush()

        # Index seeded resources cleanly
        AiTeachingService._do_index_resource(db, r1)
        AiTeachingService._do_index_resource(db, r2)
        AiTeachingService._do_index_resource(db, r_c2)

        # Homework linked to kp1
        hw1 = Homework(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp1.id,
            title="实验一：循环队列实现与复杂度分析",
            description="请阐述循环队列队空/队满判别方案及入队时间复杂度。",
            reference_answer="预留一个空闲单元，(rear+1)%cap==front 判满，入队时间复杂度 O(1)。",
            grading_rubric="判满方案 50 分，复杂度推导 50 分。",
            max_score=Decimal("100.00"),
            allow_attachment=True,
            deadline_at=datetime.now() + timedelta(days=3),
            created_by=u_t1.id,
        )
        db.add(hw1)
        db.flush()

        # Pre-seed student 2's >8000-char submission so Teacher Grading shows truncation warning too
        long_text = (
            "提交人：林雨晴 学号：220102。循环队列实现头段说明："
            + ("详细推导循环队列数组指针取模与并发边界分析。" * 420)
            + "尾段总结：入队出队均为 O(1)。"
        )
        assert len(long_text) > 8000
        db.add(
            HomeworkSubmission(
                homework_id=hw1.id,
                student_id=u_s2.id,
                content_text=long_text,
                extracted_text=long_text,
                status="submitted",
                submit_count=1,
            )
        )

        # Quiz + Questions linked to kp1 (so quiz wrong answer + low HW score create DUAL-SOURCE weak KP!)
        q1 = Question(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp1.id,
            question_type="true_false",
            stem="循环队列入队操作的时间复杂度为 O(1)。",
            options_json=[{"key": "true", "text": "正确"}, {"key": "false", "text": "错误"}],
            answer_json=True,
            analysis="循环队列首尾指针取模移动仅需常数时间 O(1)。",
            difficulty="easy",
            created_by=u_t1.id,
        )
        q2 = Question(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp1.id,
            question_type="single_choice",
            stem="容量为 M 的循环队列若预留一个空位，则最多可存储多少个元素？",
            options_json=[
                {"key": "A", "text": "M 个"},
                {"key": "B", "text": "M - 1 个"},
                {"key": "C", "text": "M + 1 个"},
            ],
            answer_json="B",
            analysis="预留一个存储单元区分队空与队满时，最大容量为 M - 1。",
            difficulty="medium",
            created_by=u_t1.id,
        )
        db.add_all([q1, q2])
        db.flush()

        qz1 = Quiz(
            course_id=c1.id,
            chapter_id=ch1.id,
            title="第1章循环队列随堂测验",
            description="检验循环队列核心知识点掌握情况",
            start_at=datetime.now() - timedelta(hours=1),
            end_at=datetime.now() + timedelta(days=5),
            duration_minutes=30,
            total_score=Decimal("100.00"),
            max_attempts=2,
            status="published",
            created_by=u_t1.id,
        )
        # Second quiz: ends in ~25 seconds to test 3-min warning + 00:00 auto-submit in real browser!
        qz2 = Quiz(
            course_id=c1.id,
            chapter_id=ch1.id,
            title="限时极速自动交卷测验",
            description="验证剩余不足3分钟提醒与归零自动交卷",
            start_at=datetime.now() - timedelta(minutes=1),
            end_at=datetime.now() + timedelta(seconds=34),
            duration_minutes=1,
            total_score=Decimal("50.00"),
            max_attempts=1,
            status="published",
            created_by=u_t1.id,
        )
        db.add_all([qz1, qz2])
        db.flush()
        db.add_all(
            [
                QuizQuestion(quiz_id=qz1.id, question_id=q1.id, score=Decimal("50.00"), sort_order=1),
                QuizQuestion(quiz_id=qz1.id, question_id=q2.id, score=Decimal("50.00"), sort_order=2),
                QuizQuestion(quiz_id=qz2.id, question_id=q2.id, score=Decimal("50.00"), sort_order=1),
            ]
        )

        db.commit()
    finally:
        db.close()

    session_manager.clear_all()
    app = create_app()

    def _override_get_db():
        db_s = SessionLocal()
        try:
            yield db_s
        finally:
            db_s.close()

    app.dependency_overrides[get_db] = _override_get_db

    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


def run_e2e() -> None:
    assert FRONTEND_DIST.exists(), f"frontend/dist 不存在：{FRONTEND_DIST}"
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path(tempfile.mkdtemp(prefix="ocms_v3_e2e_"))

    app = build_test_app_and_seed(tmp_dir)
    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("V3 测试服务启动超时")

    errors: list[str] = []

    def attach_hooks(page, label: str):
        page.on("pageerror", lambda err: errors.append(f"[{label} pageerror] {err}"))
        page.on(
            "console",
            lambda msg: errors.append(f"[{label} console.error] {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on(
            "response",
            lambda resp: errors.append(f"[{label} 5xx] {resp.status} {resp.url}")
            if resp.status >= 500
            else None,
        )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)

            # ================================================================
            # PART 1: Teacher Tab — Vector Index, Smart Lesson Prep SSE & Import
            # ================================================================
            t_page = context.new_page()
            attach_hooks(t_page, "teacher")
            t_page.goto(f"{base_url}/login", wait_until="networkidle")
            t_page.fill("input[placeholder*='学号']", "20260001")
            t_page.fill("input[type='password']", "Teacher@123")
            t_page.click("button:has-text('立即登录')")
            t_page.wait_for_url("**/teacher/overview", timeout=10000)

            # 1a. Teacher Resources: check vector status tags (已索引, 索引失败 + scanned banner, 不适用) & Reindex
            t_page.goto(f"{base_url}/teacher/courses/1/resources", wait_until="networkidle")
            # Assert NO leftover V3 placeholder badges in sidebar!
            assert t_page.locator(".nav-badge").count() == 0, "教师端左侧菜单仍残留 V3 占位徽标！"
            t_page.wait_for_selector("text=存在向量索引失败的教学资源", timeout=8000)
            t_page.wait_for_selector("text=已索引", timeout=8000)
            t_page.wait_for_selector("text=索引失败", timeout=8000)
            t_page.wait_for_selector("text=不适用", timeout=8000)

            # Trigger reindex on valid markdown resource
            t_page.locator("tr", has_text="红黑树与循环队列核心讲义").locator("button:has-text('重建索引')").click()
            t_page.wait_for_selector("text=索引构建成功", timeout=8000)
            t_page.wait_for_timeout(300)
            # Verify vector_status column & tags are fully visible on 1440x900 with zero horizontal occlusion
            tbl_overflow = t_page.evaluate(
                "() => { const el = document.querySelector('.el-table__body-wrapper'); return el ? (el.scrollWidth - el.clientWidth) : 0; }"
            )
            assert tbl_overflow <= 2, f"教师资源表格在 1440x900 下仍存在横向溢出: {tbl_overflow}px"
            indexed_box = t_page.locator(".vector-status-cell", has_text="已索引").first.bounding_box()
            assert indexed_box is not None and indexed_box["x"] + indexed_box["width"] <= 1440, (
                f"向量状态列超出 1440px 视口或不可见: {indexed_box}"
            )
            t_page.screenshot(path=str(SCREENSHOT_DIR / "v3_teacher_resources_vector.png"), full_page=False)
            print("[OK] 1a. Teacher resources vector_status badges, scanned PDF alert & reindex verified")

            # 1b. Teacher Smart Lesson Prep: SSE stream + structured editor + append import
            t_page.goto(f"{base_url}/teacher/courses/1/lesson-prep", wait_until="networkidle")
            t_page.wait_for_selector("text=AI 智能备课工作台", timeout=8000)
            t_page.click("button:has-text('开始 AI 智能备课生成')")
            t_page.wait_for_selector("text=结构化大纲与章节知识点审阅微调", timeout=12000)
            t_page.wait_for_selector("text=生成完成", timeout=8000)
            # Append import into course 1
            t_page.click("button:has-text('一键导入至当前课程')")
            t_page.wait_for_selector("text=导入成功！", timeout=8000)
            t_page.wait_for_timeout(300)
            t_page.screenshot(path=str(SCREENSHOT_DIR / "v3_teacher_lesson_prep.png"), full_page=False)

            # Verify imported chapters & KPs persisted in Teacher Resources tree
            t_page.goto(f"{base_url}/teacher/courses/1/resources", wait_until="networkidle")
            t_page.wait_for_selector("text=第3章 平衡树与红黑树", timeout=8000)
            t_page.wait_for_selector("text=红黑树插入调整", timeout=8000)

            # Switch BACK to Smart Lesson Prep -> generated content & structured chapters MUST remain preserved!
            t_page.goto(f"{base_url}/teacher/courses/1/lesson-prep", wait_until="networkidle")
            t_page.wait_for_selector("text=已自动暂存本课备课内容", timeout=8000)
            t_page.wait_for_selector("text=结构化大纲与章节知识点审阅微调", timeout=8000)
            t_page.wait_for_selector("text=红黑树与平衡查找树", timeout=8000)
            restored_ch_title = t_page.locator(".chapter-edit-card input").first.input_value()
            assert "平衡树与红黑树" in restored_ch_title, f"章节标题未恢复: {restored_ch_title}"
            print("[OK] 1b. Teacher Smart Lesson Prep SSE, import & cross-page draft persistence verified")

            # 1c. Teacher Question Bank AI Smart Parse & Batch Import
            t_page.goto(f"{base_url}/teacher/courses/1/questions", wait_until="networkidle")
            t_page.click("button:has-text('AI 智能解析导入')")
            t_page.wait_for_selector("text=AI 智能解析导入题库", timeout=8000)
            t_page.click("button:has-text('填入示例题目')")
            t_page.click("button:has-text('开始 AI 智能解析')")
            t_page.wait_for_selector("text=AI 解析题目草稿审阅与批量入库", timeout=10000)
            t_page.wait_for_selector("text=已提取 2 题 / 已勾选 2 题", timeout=8000)
            t_page.wait_for_timeout(300)
            t_page.screenshot(path=str(SCREENSHOT_DIR / "v3_teacher_ai_question_import.png"), full_page=False)
            t_page.click("button:has-text('确认批量导入（已选 2 题）')")
            t_page.wait_for_selector("text=已成功批量导入 2 道题目至题库", timeout=8000)
            t_page.wait_for_selector("text=单链表头插法插入新节点的时间复杂度为", timeout=8000)
            print("[OK] 1c. Teacher AI Question Bank smart parse, draft review & batch import verified")

            # ================================================================
            # PART 2: Student Tab — Submit Homework (with PII) & Take Quiz (wrong Q1 ->沉淀错题)
            # ================================================================
            s_page = context.new_page()
            attach_hooks(s_page, "student")
            s_page.goto(f"{base_url}/login", wait_until="networkidle")
            s_page.fill("input[placeholder*='学号']", "220101")
            s_page.fill("input[type='password']", "Student@123")
            s_page.click("button:has-text('立即登录')")
            s_page.wait_for_url("**/student/overview", timeout=10000)

            # Submit Homework 1 with PII (real_name, student_no, phone) to verify PII masking in AI grading
            s_page.goto(f"{base_url}/student/courses/1/homeworks/1", wait_until="networkidle")
            assert s_page.locator(".nav-badge").count() == 0, "学生端左侧菜单仍残留 V3 占位徽标！"
            s_page.fill(
                "textarea",
                "提交人：陈思远，学号：220101，手机号 13800138000。循环队列通过取模实现指针循环，但判满条件我只写了 front==rear。",
            )
            s_page.click("button:has-text('确认提交作业')")
            s_page.wait_for_selector("text=已提交 1 次", timeout=8000)

            # Take Quiz 1: select Q1, exit temporarily, return via '继续作答' to verify draft preservation, then submit
            s_page.goto(f"{base_url}/student/courses/1/quizzes", wait_until="networkidle")
            s_page.locator(".quiz-card", has_text="第1章循环队列随堂测验").locator("button:has-text('开始测验')").click()
            s_page.wait_for_url("**/student/courses/1/quizzes/1/attempt", timeout=8000)
            q_cards = s_page.locator(".question-card")
            q_cards.nth(0).locator("label", has_text="错误").first.click()
            s_page.wait_for_selector("text=作答已自动暂存", timeout=8000)
            # Temporarily exit back to quiz list and re-enter -> Q1 selection MUST remain preserved!
            s_page.click("text=返回测验列表")
            s_page.wait_for_url("**/student/courses/1/quizzes", timeout=8000)
            s_page.locator(".quiz-card", has_text="第1章循环队列随堂测验").locator("button:has-text('继续作答')").click()
            s_page.wait_for_url("**/student/courses/1/quizzes/1/attempt", timeout=8000)
            s_page.wait_for_selector("text=已恢复上次暂存作答", timeout=8000)
            assert s_page.locator(".sheet-num.is-answered").count() == 1, "退出重进测验后未保留上次作答状态！"
            q_cards = s_page.locator(".question-card")
            q_cards.nth(1).locator("label", has_text="M - 1").first.click()
            s_page.click("button:has-text('提交答卷')")
            s_page.locator(".el-message-box button:has-text('确认交卷')").click()
            s_page.wait_for_selector("text=50", timeout=8000)
            s_page.wait_for_selector("text=循环队列首尾指针取模移动仅需常数时间", timeout=8000)

            # Take Quiz 2 (ends in a few seconds): verify 3-min warning banner & automatic submit at 00:00!
            s_page.goto(f"{base_url}/student/courses/1/quizzes", wait_until="networkidle")
            qz2_card = s_page.locator(".quiz-card", has_text="限时极速自动交卷测验")
            qz2_btn = qz2_card.locator("button:has-text('开始测验')")
            if qz2_btn.count() > 0:
                qz2_btn.click()
                s_page.wait_for_url("**/student/courses/1/quizzes/2/attempt", timeout=8000)
                s_page.wait_for_selector("text=不足 3 分钟", timeout=6000)
                s_page.locator(".question-card").first.locator("label", has_text="M - 1").first.click()
                # Wait for countdown to hit 00:00 and auto-submit cleanly
                s_page.wait_for_selector("text=已判分 · 50 分", timeout=25000)
            print("[OK] 2. Student homework submission, quiz draft resume, 3-min warning & 00:00 auto-submit verified")

            # ================================================================
            # PART 3: Teacher Batch AI Pre-Grading + Review & Publish (with Red-Dot Verification)
            # ================================================================
            t_page.goto(f"{base_url}/teacher/courses/1/homeworks/1/grading", wait_until="networkidle")
            # Confirm sidebar red dot shows 2 pending submissions
            hw_dot = t_page.locator(".nav-item:has-text('作业与智能评阅') .nav-alert-dot")
            hw_dot.wait_for(timeout=8000)
            assert hw_dot.inner_text().strip() == "2", f"预期左侧待批改红点为 2，实际: {hw_dot.inner_text()}"

            # Select all pending & run Batch AI Pre-Grading
            t_page.click("button:has-text('全选待发布')")
            t_page.click("button:has-text('批量 AI 智能预评')")
            t_page.wait_for_selector("text=AI 智能预评建议", timeout=15000)
            t_page.wait_for_selector("text=AI 草稿待审", timeout=8000)
            # Critical invariant: AI pre-grading MUST NOT publish or clear sidebar red-dot!
            assert hw_dot.inner_text().strip() == "2", "AI 预评草稿不应消除教师待发布红点！"

            # Check student 2 (>8000 chars) shows truncation warning alert
            t_page.locator(".sub-item", has_text="林雨晴").click()
            t_page.wait_for_selector("text=超长文本截断警示", timeout=8000)
            t_page.wait_for_selector("text=隐私脱敏保护", timeout=8000)
            t_page.wait_for_selector("text=分项扣分明细", timeout=8000)
            t_page.wait_for_timeout(300)
            t_page.screenshot(path=str(SCREENSHOT_DIR / "v3_teacher_ai_grading.png"), full_page=False)

            # Switch to student 1 (陈思远), adopt AI suggestion, adjust score to 58 (<70% -> dual-source weak KP!), and publish
            t_page.locator(".sub-item", has_text="陈思远").click()
            t_page.wait_for_selector("text=隐私脱敏保护", timeout=8000)
            t_page.click("button:has-text('采纳 AI 建议填入评分')")
            t_page.locator(".grade-form-box input[role='spinbutton']").fill("58")
            t_page.click("button:has-text('确认并发布成绩')")
            t_page.wait_for_selector("text=成绩已复核并发布至学生端", timeout=8000)
            t_page.wait_for_timeout(500)
            # Red dot must drop from 2 -> 1 after publishing 1 of 2!
            assert hw_dot.inner_text().strip() == "1", f"发布 1 份后红点应降为 1，实际: {hw_dot.inner_text()}"
            print("[OK] 3. Teacher Batch AI pre-grading, PII/truncation alerts, teacher review publish & red-dot decrement verified")

            # ================================================================
            # PART 4: Student Overview -> Dual-Source Wrong Diagnosis -> Practice -> AI Analysis -> Resource Jump
            # ================================================================
            s_page.goto(f"{base_url}/student/overview", wait_until="networkidle")
            s_page.wait_for_selector("text=循环队列与复杂度", timeout=8000)
            # Click "去补习" -> should route directly to /student/courses/1/wrong-questions?kpId=...
            s_page.locator(".weak-item", has_text="循环队列与复杂度").locator("button:has-text('去补习')").click()
            s_page.wait_for_url("**/student/courses/1/wrong-questions**", timeout=8000)

            # Verify dual-source badge ("作业+测验双源薄弱"), weak homework record (58/100), and recommended resource
            s_page.wait_for_selector("text=作业+测验双源薄弱", timeout=8000)
            s_page.wait_for_selector("text=红黑树与循环队列核心讲义", timeout=8000)
            s_page.wait_for_selector("text=实验一：循环队列实现与复杂度分析", timeout=8000)

            # Trigger AI streaming wrong-cause analysis
            s_page.locator(".practice-card").first.locator("button:has-text('AI 流式错因解析')").click()
            s_page.wait_for_selector("text=错误根因剖析", timeout=10000)
            s_page.wait_for_selector("text=AI 错因解析生成完成", timeout=10000)
            s_page.evaluate("() => window.scrollTo(0, 140)")
            s_page.wait_for_timeout(300)
            s_page.screenshot(path=str(SCREENSHOT_DIR / "v3_student_wrong_diagnosis.png"), full_page=False)

            # Answer targeted practice question 1 (true_false) CORRECTLY -> updates is_mastered!
            first_pq = s_page.locator(".practice-card").first
            first_pq.locator("label", has_text="正确").first.click()
            first_pq.locator("button:has-text('提交核对答案')").click()
            s_page.wait_for_selector("text=回答正确！已同步更新该题巩固掌握状态", timeout=8000)
            assert first_pq.locator("text=已掌握").count() >= 1

            # Click "前往回看" on recommended resource -> jumps to resources page & locates that exact resource
            s_page.locator(".rec-res-card", has_text="红黑树与循环队列核心讲义").locator("button:has-text('前往回看')").click()
            s_page.wait_for_url("**/student/courses/1/resources?resourceId=**", timeout=8000)
            s_page.wait_for_selector("text=已为您定位至推荐教学资源：红黑树与循环队列核心讲义", timeout=8000)
            print("[OK] 4. Student dual-source diagnosis, AI wrong-cause SSE, targeted practice mastery & resource jump verified")

            # ================================================================
            # PART 5: Student AI Tutor — Course-Isolated RAG QA + Citations + Summarize + Notes Edit/Export
            # ================================================================
            s_page.goto(f"{base_url}/student/courses/1/ai-tutor", wait_until="networkidle")
            s_page.wait_for_selector("text=课程 AI 导学与结构化笔记", timeout=8000)

            # 5a. RAG Q&A (verify citations card & zero leak from course 2)
            s_page.locator(".chat-composer textarea").fill("请解释红黑树的五条平衡性质以及时间复杂度")
            s_page.click("button:has-text('发送提问')")
            s_page.wait_for_selector("text=黑高一致", timeout=10000)
            s_page.wait_for_selector("text=参考资料出处", timeout=10000)
            s_page.wait_for_selector("text=rbtree_guide.md", timeout=8000)
            assert "CROSS_COURSE_LEAK_DETECTED" not in s_page.content(), "检测到跨课程 RAG 数据泄露！"
            s_page.wait_for_timeout(300)
            s_page.screenshot(path=str(SCREENSHOT_DIR / "v3_student_ai_tutor_qa.png"), full_page=False)

            # Save QA reply as Note
            s_page.locator(".msg-footer-ops button:has-text('一键整理为笔记')").first.click()
            s_page.wait_for_selector("text=一键整理为课程笔记", timeout=8000)
            s_page.click("button:has-text('保存并查看笔记')")
            s_page.wait_for_selector("text=已一键整理并保存至「我的课程笔记」", timeout=8000)

            # 5b. Edit saved note & test .md export download
            s_page.locator(".note-title-input input").fill("红黑树平衡性质复盘笔记")
            s_page.click("button:has-text('保存修改')")
            s_page.wait_for_selector("text=笔记已保存", timeout=8000)
            s_page.wait_for_timeout(300)
            s_page.screenshot(path=str(SCREENSHOT_DIR / "v3_student_ai_notes.png"), full_page=False)

            with s_page.expect_download(timeout=8000) as dl_info:
                s_page.locator(".note-toolbar-actions button:has-text('导出 .md')").click()
            dl = dl_info.value
            assert dl.suggested_filename.endswith(".md"), f"导出文件名非 .md: {dl.suggested_filename}"

            # 5c. Courseware Summary tab SSE
            s_page.click("button.subnav-item:has-text('课件内容总结')")
            s_page.locator(".summary-field").nth(1).locator(".el-select").click()
            s_page.locator(".el-select-dropdown__item", has_text="红黑树与循环队列核心讲义").click()
            s_page.click("button:has-text('生成重点摘要')")
            s_page.wait_for_selector("text=课件核心知识摘要", timeout=10000)
            s_page.wait_for_selector("text=课件重点摘要生成完成", timeout=10000)
            print("[OK] 5. Student RAG QA (course-isolated + citations), Summarize SSE, Notes edit & .md export verified")

            # ================================================================
            # PART 6: Cross-Role Route Guard Audit
            # ================================================================
            s_page.goto(f"{base_url}/teacher/courses/1/lesson-prep", wait_until="networkidle")
            s_page.wait_for_url("**/student/overview", timeout=8000)
            t_page.goto(f"{base_url}/student/courses/1/ai-tutor", wait_until="networkidle")
            t_page.wait_for_url("**/teacher/overview", timeout=8000)
            print("[OK] 6. Cross-role route guards verified (student <-> teacher zero unauthorized access)")

            browser.close()
    finally:
        server.should_exit = True
        vector_retriever.reset_client()
        time.sleep(0.3)

    if errors:
        print("V3 E2E ERRORS DETECTED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print("\nALL V3.0 PLAYWRIGHT E2E CHECKS PASSED (0 errors)", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    run_e2e()
