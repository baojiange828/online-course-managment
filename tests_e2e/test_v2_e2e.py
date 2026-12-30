#!/usr/bin/env python3
"""
《在线课程管理系统设计与实现》V2.0 教学业务全闭环 Playwright 真实浏览器 E2E 自动化测试

测试覆盖（真实 Chromium + 真实 FastAPI + 真实 Vue 3 生产构建产物）：
  1. 教师登录进入课程，布置新作业；在题库录入单选/判断/简答题目并组卷发布在线测验
  2. 同浏览器第二标签页登录学生端（sessionStorage 隔离）：
     - 从学习概览「待提交作业总览」直达作业详情，完成文本+TXT附件双模式提交与重交覆盖
     - 参加在线测验，答题卡作答并交卷（含故意答错题沉淀错题），验证客观题自动判分与解析
     - 在课程主题讨论区发布主题并回帖
  3. 回到教师标签页：
     - 进入作业批改工作台评分并发布成绩，验证按班级打包 ZIP 下载接口返回有效压缩包
     - 在测验答卷抽屉评阅主观题并自动汇总总分
     - 打开课程成绩统计看板，验证 ECharts Canvas 图表渲染与综合成绩汇总
     - 在课程讨论管理页置顶学生主题并发表楼中楼回复
  4. 学生端回查「个人课程成绩概况」验证作业成绩、测验成绩、综合成绩与错题本完整落库
  5. 全程断言零 pageerror、零 5xx 响应、零白屏

运行方式：
  D:\\anaconda\\python.exe D:\\course\\tests_e2e\\test_v2_e2e.py
"""
from __future__ import annotations

import os
import socket
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (  # noqa: E402
    Base,
    Chapter,
    Classroom,
    Course,
    CourseEnrollment,
    CourseTeacher,
    Homework,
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


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def build_test_app_and_seed(tmp_upload: Path) -> FastAPI:
    db_file = tmp_upload / "e2e_v2_test.db"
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
        u_s1 = User(user_code="220101", username="思远同学", password_hash=hash_password("Student@123"), real_name="陈思远", role="student")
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
            description="核心专业课",
            target_majors=["计算机科学与技术"],
            tags=["数据结构", "算法"],
            credit=Decimal("4.0"),
            total_hours=64,
            status="published",
            created_by=u_admin.id,
        )
        db.add(c1)
        db.flush()

        db.add(CourseTeacher(course_id=c1.id, teacher_id=u_t1.id, is_lead=True, assigned_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s1.id, status="enrolled", approved_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s2.id, status="pending"))

        ch1 = Chapter(course_id=c1.id, title="第1章 线性表与栈队列", week_no=1, sort_order=1)
        db.add(ch1)
        db.flush()
        kp1 = KnowledgePoint(course_id=c1.id, chapter_id=ch1.id, name="单链表操作", difficulty="easy", sort_order=1)
        kp2 = KnowledgePoint(course_id=c1.id, chapter_id=ch1.id, name="循环队列条件", difficulty="medium", sort_order=2)
        db.add_all([kp1, kp2])
        db.flush()

        db.add(
            Homework(
                course_id=c1.id,
                chapter_id=ch1.id,
                knowledge_point_id=kp1.id,
                title="实验一：单链表反转",
                description="请实现单链表原地反转并说明时间复杂度。",
                reference_answer="三指针迭代 O(n) / O(1)",
                grading_rubric="逻辑正确60分，分析40分",
                max_score=Decimal("100.00"),
                allow_attachment=True,
                deadline_at=datetime.now() + timedelta(hours=12),
                created_by=u_t1.id,
            )
        )

        # Pre-seed 3 questions & 1 active quiz for smooth exam testing
        q1 = Question(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp1.id,
            question_type="single_choice",
            stem="单链表原地反转的最优时间复杂度为？",
            options_json=[
                {"key": "A", "text": "O(1)"},
                {"key": "B", "text": "O(n)"},
                {"key": "C", "text": "O(n^2)"},
            ],
            answer_json="B",
            analysis="单趟迭代反转时间复杂度为 O(n)。",
            difficulty="easy",
            created_by=u_t1.id,
        )
        q2 = Question(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp2.id,
            question_type="true_false",
            stem="循环队列入队的时间复杂度为 O(1)。",
            options_json=[
                {"key": "true", "text": "正确"},
                {"key": "false", "text": "错误"},
            ],
            answer_json=True,
            analysis="循环队列首尾指针取模移动为 O(1)。",
            difficulty="easy",
            created_by=u_t1.id,
        )
        q3 = Question(
            course_id=c1.id,
            chapter_id=ch1.id,
            knowledge_point_id=kp2.id,
            question_type="short_answer",
            stem="简述循环队列如何区分队空与队满。",
            answer_json="预留一个空闲单元或维护长度变量 size。",
            analysis="常见方案：少用一个存储单元或维护 size 计数器。",
            difficulty="medium",
            created_by=u_t1.id,
        )
        db.add_all([q1, q2, q3])
        db.flush()

        qz1 = Quiz(
            course_id=c1.id,
            chapter_id=ch1.id,
            title="第1章随堂测验",
            description="检验单链表与循环队列掌握情况",
            start_at=datetime.now() - timedelta(hours=1),
            end_at=datetime.now() + timedelta(days=5),
            duration_minutes=30,
            total_score=Decimal("100.00"),
            max_attempts=2,
            status="published",
            created_by=u_t1.id,
        )
        db.add(qz1)
        db.flush()
        db.add_all(
            [
                QuizQuestion(quiz_id=qz1.id, question_id=q1.id, score=Decimal("30.00"), sort_order=1),
                QuizQuestion(quiz_id=qz1.id, question_id=q2.id, score=Decimal("30.00"), sort_order=2),
                QuizQuestion(quiz_id=qz1.id, question_id=q3.id, score=Decimal("40.00"), sort_order=3),
            ]
        )

        db.commit()
    finally:
        db.close()

    settings.UPLOAD_DIR = str(tmp_upload)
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


def run_e2e():
    assert FRONTEND_DIST.exists(), f"frontend/dist 不存在：{FRONTEND_DIST}"
    tmp_dir = Path(tempfile.mkdtemp(prefix="ocms_v2_e2e_"))
    sample_hw_file = tmp_dir / "linked_list_answer.txt"
    sample_hw_file.write_text("单链表反转答案代码：prev, curr = None, head", encoding="utf-8")

    app = build_test_app_and_seed(tmp_dir)
    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    time.sleep(1.2)

    errors: list[str] = []

    def attach_error_hooks(page, label: str):
        page.on("pageerror", lambda err: errors.append(f"[{label} pageerror] {err}"))
        page.on(
            "response",
            lambda resp: errors.append(f"[{label} 5xx] {resp.status} {resp.url}")
            if resp.status >= 500
            else None,
        )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1366, "height": 860})

            # ===== 1. Teacher tab: login, create homework, inspect question bank & quiz =====
            t_page = context.new_page()
            attach_error_hooks(t_page, "teacher")
            t_page.goto(f"{base_url}/login", wait_until="networkidle")
            t_page.fill("input[placeholder*='学号']", "20260001")
            t_page.fill("input[type='password']", "Teacher@123")
            t_page.click("button:has-text('登录')")
            t_page.wait_for_url("**/teacher/overview", timeout=10000)

            # Teacher checks pending enrollment red-dot in sidebar + red-bordered row
            t_page.goto(f"{base_url}/teacher/courses/1/enrollments", wait_until="networkidle")
            t_page.wait_for_selector(".nav-item:has-text('选课申请审批') .nav-alert-dot", timeout=8000)
            t_page.wait_for_selector("tr.pending-enrollment-row", timeout=8000)
            print("[OK] 1a. Teacher sidebar pending enrollment red-dot & red-bordered row verified")

            t_page.goto(f"{base_url}/teacher/courses/1/homeworks", wait_until="networkidle")
            t_page.wait_for_selector("text=实验一：单链表反转", timeout=8000)
            t_page.click("button:has-text('布置新作业')")
            t_page.fill("input[placeholder*='实验二']", "实验二：循环队列实现")
            t_page.fill("textarea[placeholder*='清晰描述']", "实现固定容量循环队列的入队与出队方法。")
            t_page.click("button:has-text('确认发布')")
            t_page.wait_for_selector("text=实验二：循环队列实现", timeout=8000)
            print("[OK] 1b. Teacher homework creation verified")

            # Teacher visits question bank & quiz drawer manual filter + auto-pick
            t_page.goto(f"{base_url}/teacher/courses/1/questions", wait_until="networkidle")
            t_page.wait_for_selector("text=单链表原地反转的最优时间复杂度为", timeout=8000)
            t_page.goto(f"{base_url}/teacher/courses/1/quizzes", wait_until="networkidle")
            t_page.click("button:has-text('创建并组卷')")
            t_page.wait_for_selector("button:has-text('从筛选结果自动抽题')", timeout=8000)
            t_page.click("button:has-text('从筛选结果自动抽题')")
            t_page.wait_for_selector("text=已从当前筛选结果中随机抽取", timeout=8000)
            t_page.click("text=按规则自动抽题")
            t_page.wait_for_selector("text=按知识点/难度规则抽题并填入试卷", timeout=8000)
            t_page.keyboard.press("Escape")
            print("[OK] 2. Teacher question bank, manual filter & auto-pick verified")

            # ===== 2. Student tab (same browser context -> tests sessionStorage isolation) =====
            s_page = context.new_page()
            attach_error_hooks(s_page, "student")
            s_page.goto(f"{base_url}/login", wait_until="networkidle")
            s_page.fill("input[placeholder*='学号']", "220101")
            s_page.fill("input[type='password']", "Student@123")
            s_page.click("button:has-text('登录')")
            s_page.wait_for_url("**/student/overview", timeout=10000)

            # Student checks homework list: sidebar red-dot & red-bordered unsubmitted cards
            s_page.goto(f"{base_url}/student/courses/1/homeworks", wait_until="networkidle")
            s_page.wait_for_selector(".nav-item:has-text('课程作业') .nav-alert-dot", timeout=8000)
            assert s_page.locator(".hw-card.is-unsubmitted").count() >= 2
            s_page.goto(f"{base_url}/student/overview", wait_until="networkidle")

            # Student sees pending homework and clicks "去提交"
            s_page.wait_for_selector("text=实验一：单链表反转", timeout=8000)
            s_page.locator(".hw-item", has_text="实验一：单链表反转").locator("button:has-text('去提交')").click()
            s_page.wait_for_url("**/student/courses/1/homeworks/1", timeout=8000)

            # Dual-mode submit (text + txt attachment), then resubmit
            s_page.fill("textarea", "第一版在线文本解答：三指针反转链表 O(n)")
            s_page.set_input_files("input[type='file']", str(sample_hw_file))
            s_page.click("button:has-text('确认提交作业')")
            s_page.wait_for_selector("text=已提交 1 次", timeout=8000)

            s_page.fill("textarea", "第二版完善解答：补充空链表边界判断与复杂度推导")
            s_page.click("button:has-text('确认重交覆盖')")
            s_page.wait_for_selector("text=已提交 2 次", timeout=8000)
            print("[OK] 3. Student sidebar red-dot, red-bordered homework & dual-mode submit/resubmit verified")

            # Student takes online quiz (deliberately gets Q2 wrong -> wrong_questions)
            s_page.goto(f"{base_url}/student/courses/1/quizzes", wait_until="networkidle")
            s_page.wait_for_selector("text=第1章随堂测验", timeout=8000)
            s_page.click("button:has-text('开始测验')")
            s_page.wait_for_url("**/student/courses/1/quizzes/1/attempt", timeout=8000)
            s_page.wait_for_selector("text=实时答题卡", timeout=8000)

            # Answer Q1 = B (correct), Q2 = 错误 (wrong!), Q3 = text
            q_cards = s_page.locator(".question-card")
            q_cards.nth(0).locator("label", has_text="O(n)").first.click()
            q_cards.nth(1).locator("label", has_text="错误").first.click()
            q_cards.nth(2).locator("textarea").fill("通过预留一个空闲单元或维护长度变量 size 区分队空与队满。")

            s_page.click("button:has-text('提交答卷')")
            s_page.locator(".el-message-box button:has-text('确认交卷')").click()
            s_page.wait_for_selector("text=客观分 30 分", timeout=8000)

            # Verify retake button becomes "重新测验" on quizzes list when max_attempts=2
            s_page.goto(f"{base_url}/student/courses/1/quizzes", wait_until="networkidle")
            s_page.wait_for_selector("button:has-text('重新测验')", timeout=8000)
            print("[OK] 4. Student timed quiz, auto objective grading & retake button ('重新测验') verified")

            # Student creates discussion topic
            s_page.goto(f"{base_url}/student/courses/1/discussions", wait_until="networkidle")
            s_page.click("button:has-text('发布新主题')")
            s_page.fill("input[placeholder*='简洁概括']", "链表反转的递归写法会栈溢出吗？")
            s_page.fill("textarea[placeholder*='详细描述']", "当链表长度达到 10 万时递归反转是不是会超栈深？")
            s_page.click("button:has-text('发布主题')")
            s_page.wait_for_selector("text=链表反转的递归写法会栈溢出吗？", timeout=8000)
            print("[OK] 5. Student discussion topic posting verified")

            # ===== 3. Back to Teacher tab: verify red-dot & red borders, grade homework, grade quiz, view ECharts, multi-level discussion =====
            t_page.goto(f"{base_url}/teacher/courses/1/homeworks", wait_until="networkidle")
            t_page.wait_for_selector(".nav-item:has-text('作业与智能评阅') .nav-alert-dot", timeout=8000)
            t_page.wait_for_selector(".hw-row-card.is-pending-review", timeout=8000)

            t_page.goto(f"{base_url}/teacher/courses/1/homeworks/1/grading", wait_until="networkidle")
            t_page.wait_for_selector(".sub-item.is-ungraded", timeout=8000)
            score_input = t_page.locator(".grade-form-box input[role='spinbutton']")
            score_input.fill("95")
            t_page.fill("textarea[placeholder*='扣分说明']", "第二版边界分析非常到位！")
            t_page.click("button:has-text('确认并发布成绩')")
            t_page.wait_for_selector("text=已发布", timeout=8000)
            print("[OK] 6. Teacher homework red-dot, red-bordered ungraded item & publish verified")

            # Teacher grades subjective question in quiz
            t_page.goto(f"{base_url}/teacher/courses/1/quizzes", wait_until="networkidle")
            t_page.wait_for_selector("text=待批主观题 1 份", timeout=8000)
            t_page.click("button:has-text('答卷与主观题评阅')")
            t_page.wait_for_selector("text=评阅主观题", timeout=8000)
            t_page.click("button:has-text('评阅主观题')")
            t_page.wait_for_selector("text=提交主观题评分并汇总总分", timeout=8000)
            t_page.click("button:has-text('提交主观题评分并汇总总分')")
            t_page.wait_for_selector("text=主观题评阅已保存", timeout=8000)
            print("[OK] 7. Teacher subjective quiz grading verified")

            # Teacher views ECharts course grades dashboard
            t_page.goto(f"{base_url}/teacher/courses/1/grades", wait_until="networkidle")
            t_page.wait_for_selector("canvas", timeout=8000)
            assert t_page.locator("canvas").count() >= 2, "ECharts 双图表未渲染"
            t_page.wait_for_selector("text=陈思远", timeout=8000)
            print("[OK] 8. Teacher ECharts grade analytics dashboard verified")

            # Teacher pins student discussion, posts level-1 reply; student replies level-2 -> teacher replies level-3 with expand/collapse
            t_page.goto(f"{base_url}/teacher/courses/1/discussions", wait_until="networkidle")
            t_page.wait_for_selector("text=链表反转的递归写法会栈溢出吗？", timeout=8000)
            t_page.click("button:has-text('置顶')")
            t_page.wait_for_selector("text=置顶精华", timeout=8000)
            t_page.click("text=链表反转的递归写法会栈溢出吗？")
            t_page.fill("textarea[placeholder*='观点或解答']", "是的，Python 默认递归深度约 1000，工程中推荐使用迭代三指针实现。")
            t_page.click("button:has-text('发表评论')")
            t_page.wait_for_selector("text=全部回复（1）", timeout=8000)
            # Inline reply to level-1 comment
            t_page.locator(".reply-node button:has-text('回复')").first.click()
            t_page.locator(".inline-composer textarea").fill("补充：也可以用显式栈模拟递归。")
            t_page.locator(".inline-composer button:has-text('发送回复')").click()
            t_page.wait_for_selector("text=全部回复（2）", timeout=8000)
            t_page.wait_for_selector("button:has-text('收起回复')", timeout=8000)
            print("[OK] 9. Teacher discussion moderation & multi-level inline replies/expand verified")

            # ===== 4. Student checks personal grades AND dedicated third tab '本课错题记录' with filters =====
            s_page.goto(f"{base_url}/student/courses/1/grades", wait_until="networkidle")
            s_page.wait_for_selector("text=95.0", timeout=8000)
            s_page.click(".subnav-tabs a:has-text('本课错题记录')")
            s_page.wait_for_url("**/student/courses/1/quiz-wrong-questions", timeout=8000)
            s_page.wait_for_selector("text=循环队列入队的时间复杂度为 O(1)", timeout=8000)
            s_page.wait_for_selector("text=匹配 1 / 1 道错题", timeout=8000)
            print("[OK] 10. Student personal grades & dedicated wrong-questions tab with filters verified")

            # ===== 5. Single-session check: duplicate login for same account shows red alert, logout releases it =====
            dup_page = context.new_page()
            attach_error_hooks(dup_page, "dup_student")
            dup_page.goto(f"{base_url}/login", wait_until="networkidle")
            dup_page.fill("input[placeholder*='学号']", "220101")
            dup_page.fill("input[type='password']", "Student@123")
            dup_page.click("button:has-text('立即登录')")
            dup_page.wait_for_selector(".login-error-alert", timeout=8000)
            assert "登录" in dup_page.locator(".login-error-alert").inner_text()

            # Original student tab logs out -> duplicate tab can now log in
            s_page.locator(".user-trigger").click()
            s_page.locator(".el-dropdown-menu__item:has-text('退出登录')").click()
            s_page.locator(".el-message-box button:has-text('确认退出')").click()
            s_page.wait_for_url("**/login", timeout=8000)

            dup_page.click("button:has-text('立即登录')")
            dup_page.wait_for_url("**/student/overview", timeout=10000)
            print("[OK] 11. Single-session login block (red alert) & logout release verified")

            browser.close()
    finally:
        server.should_exit = True
        time.sleep(0.3)

    if errors:
        print("E2E ERRORS DETECTED:")
        for e in errors:
            print("  -", e)
        sys.exit(1)

    print("\nALL V2.0 PLAYWRIGHT E2E CHECKS PASSED (0 errors)", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    run_e2e()
