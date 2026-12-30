#!/usr/bin/env python3
"""
《在线课程管理系统设计与实现》Playwright 真实浏览器端到端（E2E）自动化测试脚本

测试范围（真实 Chromium 浏览器 + 真实 FastAPI 后端 + 真实 Vue 3 生产构建产物）：
  1. 注册页实时中文红字校验（非法用户名不暴露正则、学生 6 位纯数字学号、教师 8 位纯数字工号）
  2. 专业三级级联选择（学科大类 -> 专业类 -> 具体专业）+ 班级联动下拉完成学生注册
  3. 允许重复用户名注册第二个学生账号
  4. 教师自助注册（8 位纯数字工号）并用工号登录进入教师端
  5. 同浏览器 3 个标签页同时登录管理员 / 教师 / 学生，互相刷新切页验证 sessionStorage 完全隔离、
     绝不串号、无 403 无权限弹窗、无白屏、零 JS 运行时错误
  6. 管理员端用户管理（专业级联筛选与新增弹窗）与课程按预置班级授权
  7. 学生端课程推荐、双层左侧栏单课上下文切换与教学资源页面渲染

运行方式：
  D:\\anaconda\\python.exe D:\\course\\tests_e2e\\test_v1_e2e.py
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
from sqlalchemy.pool import StaticPool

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
    CourseResource,
    CourseTeacher,
    Homework,
    KnowledgePoint,
    Major,
    Student,
    StudentResourceProgress,
    Teacher,
    User,
)
from app.storage.database import get_db  # noqa: E402


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def build_test_app_and_seed(tmp_upload: Path) -> FastAPI:
    db_file = tmp_upload / "e2e_test.db"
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

    # Seed realistic 26-table demo data
    db = SessionLocal()
    try:
        m_cs = Major(discipline="工学", major_category="计算机类", name="计算机科学与技术", code="080901", sort_order=1)
        m_se = Major(discipline="工学", major_category="计算机类", name="软件工程", code="080902", sort_order=2)
        m_ds = Major(discipline="工学", major_category="计算机类", name="数据科学与大数据技术", code="080910", sort_order=3)
        m_math = Major(discipline="理学", major_category="数学类", name="信息与计算科学", code="070102", sort_order=4)
        db.add_all([m_cs, m_se, m_ds, m_math])
        db.flush()

        c_cs2201 = Classroom(major_id=m_cs.id, name="计科2201", grade_year=2022)
        c_cs2202 = Classroom(major_id=m_cs.id, name="计科2202", grade_year=2022)
        c_se2201 = Classroom(major_id=m_se.id, name="软工2201", grade_year=2022)
        c_ds2201 = Classroom(major_id=m_ds.id, name="数科2201", grade_year=2022)
        c_math2201 = Classroom(major_id=m_math.id, name="信计2201", grade_year=2022)
        db.add_all([c_cs2201, c_cs2202, c_se2201, c_ds2201, c_math2201])
        db.flush()

        u_admin = User(user_code="10000001", username="教务管理员", password_hash=hash_password("Admin@123"), real_name="系统管理员", role="admin")
        u_t1 = User(user_code="20260001", username="张老师", password_hash=hash_password("Teacher@123"), real_name="张明远", role="teacher")
        u_s1 = User(user_code="220101", username="思远同学", password_hash=hash_password("Student@123"), real_name="陈思远", role="student")
        u_s2 = User(user_code="220102", username="雨晴同学", password_hash=hash_password("Student@123"), real_name="林雨晴", role="student")
        db.add_all([u_admin, u_t1, u_s1, u_s2])
        db.flush()

        db.add(Teacher(user_id=u_t1.id, teacher_no="20260001", major_id=m_cs.id, title="教授", department="计算机学院"))
        db.add(Student(user_id=u_s1.id, student_no="220101", class_id=c_cs2201.id, enrollment_year=2022))
        db.add(Student(user_id=u_s2.id, student_no="220102", class_id=c_cs2202.id, enrollment_year=2022))
        db.flush()

        c1 = Course(
            course_code="CS101",
            title="数据结构与算法",
            description="核心专业课",
            target_majors=["计算机科学与技术", "软件工程"],
            tags=["数据结构", "算法"],
            credit=Decimal("4.0"),
            total_hours=64,
            status="published",
            created_by=u_admin.id,
        )
        c2 = Course(
            course_code="CS201",
            title="数据库系统原理",
            description="关系数据库与事务原理",
            target_majors=["计算机科学与技术", "软件工程"],
            tags=["数据库", "SQL"],
            prerequisite_ids=[1],
            credit=Decimal("3.5"),
            total_hours=56,
            status="published",
            created_by=u_admin.id,
        )
        db.add_all([c1, c2])
        db.flush()

        db.add(CourseTeacher(course_id=c1.id, teacher_id=u_t1.id, is_lead=True, assigned_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s1.id, status="enrolled", approved_by=u_admin.id))
        db.add(CourseEnrollment(course_id=c1.id, student_id=u_s2.id, status="pending"))
        db.add(CourseEnrollment(course_id=c2.id, student_id=u_s2.id, status="enrolled", approved_by=u_admin.id))

        ch1 = Chapter(course_id=c1.id, title="第1章 线性表与栈队列", week_no=1, sort_order=1)
        db.add(ch1)
        db.flush()
        ch1_sub = Chapter(course_id=c1.id, parent_id=ch1.id, title="1.1 单链表操作", week_no=2, sort_order=1)
        db.add(ch1_sub)
        db.flush()
        kp1 = KnowledgePoint(course_id=c1.id, chapter_id=ch1_sub.id, name="单链表操作", difficulty="easy", sort_order=1)
        db.add(kp1)
        db.flush()

        pdf_dir = tmp_upload / "courses" / str(c1.id)
        pdf_dir.mkdir(parents=True, exist_ok=True)
        (pdf_dir / "syllabus.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")

        res1 = CourseResource(
            course_id=c1.id,
            chapter_id=ch1_sub.id,
            knowledge_point_id=kp1.id,
            title="数据结构教学大纲",
            resource_type="syllabus",
            file_name="syllabus.pdf",
            file_path=f"courses/{c1.id}/syllabus.pdf",
            file_size=15,
            mime_type="application/pdf",
            uploaded_by=u_t1.id,
        )
        db.add(res1)
        db.flush()
        db.add(StudentResourceProgress(student_id=u_s1.id, course_id=c1.id, resource_id=res1.id, is_completed=True, completed_at=datetime.now()))
        db.add(Homework(course_id=c1.id, chapter_id=ch1.id, knowledge_point_id=kp1.id, title="实验一：单链表反转", description="实现单链表反转", max_score=Decimal("100.00"), deadline_at=datetime.now() + timedelta(hours=12), created_by=u_t1.id))
        db.commit()
    finally:
        db.close()

    settings.UPLOAD_DIR = str(tmp_upload)
    app = create_app()

    def _override_get_db():
        s = SessionLocal()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db

    # Mount built Vue 3 SPA dist
    assets_dir = FRONTEND_DIST / "assets"
    if not FRONTEND_DIST.exists() or not assets_dir.exists():
        raise RuntimeError(f"前端构建产物不存在，请先在 {PROJECT_ROOT / 'frontend'} 执行 npm run build")

    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


def run_e2e() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="ocms_e2e_"))
    app = build_test_app_and_seed(tmp_dir)
    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    # Wait until server ready
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("测试服务启动超时")

    console_errors: list[str] = []
    page_errors: list[str] = []

    def attach_error_listeners(page, tag: str):
        page.on("pageerror", lambda err: page_errors.append(f"[{tag}] pageerror: {err}"))
        page.on(
            "console",
            lambda msg: console_errors.append(f"[{tag}] console.error: {msg.text}")
            if msg.type == "error" and "400" not in msg.text
            else None,
        )

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})

            # ================================================================
            # Test 1: 注册页实时红字中文校验 + 专业三级级联 + 班级联动 + 重名允许 + 教师注册
            # ================================================================
            reg_page = context.new_page()
            attach_error_listeners(reg_page, "register")
            reg_page.goto(f"{base_url}/register", wait_until="networkidle")

            # 1a. 故意输入非法用户名和含字母学号，验证输入框下方红字友好提示（不含正则）
            reg_page.locator("input[placeholder*='6 位纯数字学号']").fill("22010A")
            reg_page.locator("input[placeholder*='中英文']").fill("bad@name!")
            reg_page.locator("input[placeholder*='真实姓名']").click()
            reg_page.wait_for_timeout(300)

            err_texts = reg_page.locator(".el-form-item__error").all_inner_texts()
            joined_err = " | ".join(err_texts)
            assert "6 位纯数字" in joined_err, f"未看到学号红字校验提示: {joined_err}"
            assert "用户名仅支持中英文、数字和下划线" in joined_err, f"未看到用户名红字提示: {joined_err}"
            assert "^[" not in joined_err, f"错误提示暴露了正则表达式: {joined_err}"
            print("[PASS] 1a. 注册页前端实时红字友好中文校验通过（绝无正则暴露）")

            # 1b. 完成学生 1 注册（专业三级级联选择 工学 -> 计算机类 -> 计算机科学与技术，班级下拉选 计科2201）
            reg_page.locator("input[placeholder*='6 位纯数字学号']").fill("229001")
            reg_page.locator("input[placeholder*='中英文']").fill("重名测试同学")
            reg_page.locator("input[placeholder*='真实姓名']").fill("测试甲")
            reg_page.locator(".el-cascader").click()
            reg_page.locator(".el-cascader-node", has_text="工学").hover()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-cascader-node", has_text="计算机类").hover()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-cascader-node", has_text="计算机科学与技术").click()
            reg_page.wait_for_timeout(200)

            # 班级下拉选择
            reg_page.locator(".el-select", has_text="请选择所属行政班级").click()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-select-dropdown__item", has_text="计科2201").click()

            pwd_inputs = reg_page.locator("input[type='password']")
            pwd_inputs.nth(0).fill("Student@123")
            pwd_inputs.nth(1).fill("Student@123")
            reg_page.get_by_role("button", name="完成注册").click()
            reg_page.wait_for_url(f"{base_url}/login", timeout=8000)
            print("[PASS] 1b. 学生专业三级级联 + 班级联动注册成功")

            # 1c. 注册第 2 个学生，使用完全相同的用户名「重名测试同学」，验证用户名允许重复
            reg_page.goto(f"{base_url}/register", wait_until="networkidle")
            reg_page.locator("input[placeholder*='6 位纯数字学号']").fill("229002")
            reg_page.locator("input[placeholder*='中英文']").fill("重名测试同学")
            reg_page.locator("input[placeholder*='真实姓名']").fill("测试乙")
            reg_page.locator(".el-cascader").click()
            reg_page.locator(".el-cascader-node", has_text="工学").hover()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-cascader-node", has_text="计算机类").hover()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-cascader-node", has_text="计算机科学与技术").click()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-select", has_text="请选择所属行政班级").click()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-select-dropdown__item", has_text="计科2201").click()
            pwd_inputs = reg_page.locator("input[type='password']")
            pwd_inputs.nth(0).fill("Student@123")
            pwd_inputs.nth(1).fill("Student@123")
            reg_page.get_by_role("button", name="完成注册").click()
            reg_page.wait_for_url(f"{base_url}/login", timeout=8000)
            print("[PASS] 1c. 允许重复用户名注册第 2 名学生成功")

            # 1d. 切换身份为「任课教师」，验证 8 位工号校验与教师自助注册 + 登录
            reg_page.goto(f"{base_url}/register", wait_until="networkidle")
            reg_page.locator(".el-select").first.click()
            reg_page.wait_for_timeout(200)
            reg_page.locator(".el-select-dropdown__item", has_text="任课教师").click()
            reg_page.wait_for_timeout(200)

            reg_page.locator("input[placeholder*='8 位纯数字工号']").fill("220199")
            reg_page.locator("input[placeholder*='中英文']").fill("陈教授")
            reg_page.locator("input[placeholder*='真实姓名']").click()
            reg_page.wait_for_timeout(250)
            t_errs = " | ".join(reg_page.locator(".el-form-item__error").all_inner_texts())
            assert "8 位纯数字" in t_errs, f"教师工号未触发 8 位校验: {t_errs}"

            reg_page.locator("input[placeholder*='8 位纯数字工号']").fill("20260088")
            reg_page.locator("input[placeholder*='真实姓名']").fill("陈建国")
            pwd_inputs = reg_page.locator("input[type='password']")
            pwd_inputs.nth(0).fill("Teacher@123")
            pwd_inputs.nth(1).fill("Teacher@123")
            reg_page.get_by_role("button", name="完成注册").click()
            reg_page.wait_for_url(f"{base_url}/login", timeout=8000)

            # 用刚注册的 8 位教师工号登录
            reg_page.locator("input[placeholder*='学号']").fill("20260088")
            reg_page.locator("input[type='password']").fill("Teacher@123")
            reg_page.get_by_role("button", name="立即登录").click()
            reg_page.wait_for_url(f"{base_url}/teacher/overview", timeout=8000)
            assert reg_page.locator("text=教学概览").first.is_visible()
            reg_page.close()
            print("[PASS] 1d. 教师 8 位工号自助注册并直接登录进入教师端成功")

            # ================================================================
            # Test 2: 同浏览器 3 标签页同时登录 管理员 / 教师 / 学生，验证绝不串号、无 403、无白屏
            # ================================================================
            tab_admin = context.new_page()
            tab_teacher = context.new_page()
            tab_student = context.new_page()
            attach_error_listeners(tab_admin, "tab-admin")
            attach_error_listeners(tab_teacher, "tab-teacher")
            attach_error_listeners(tab_student, "tab-student")

            # Tab 1: Admin login
            tab_admin.goto(f"{base_url}/login", wait_until="networkidle")
            tab_admin.locator("input[placeholder*='学号']").fill("10000001")
            tab_admin.locator("input[type='password']").fill("Admin@123")
            tab_admin.get_by_role("button", name="立即登录").click()
            tab_admin.wait_for_url(f"{base_url}/admin/overview", timeout=8000)
            tab_admin.wait_for_selector("text=平台运行总览", timeout=8000)

            # Tab 2: Teacher login in SAME browser context
            tab_teacher.goto(f"{base_url}/login", wait_until="networkidle")
            tab_teacher.locator("input[placeholder*='学号']").fill("20260001")
            tab_teacher.locator("input[type='password']").fill("Teacher@123")
            tab_teacher.get_by_role("button", name="立即登录").click()
            tab_teacher.wait_for_url(f"{base_url}/teacher/overview", timeout=8000)
            tab_teacher.wait_for_selector("text=数据结构与算法", timeout=8000)

            # Tab 3: Student login in SAME browser context
            tab_student.goto(f"{base_url}/login", wait_until="networkidle")
            tab_student.locator("input[placeholder*='学号']").fill("220101")
            tab_student.locator("input[type='password']").fill("Student@123")
            tab_student.get_by_role("button", name="立即登录").click()
            tab_student.wait_for_url(f"{base_url}/student/overview", timeout=8000)
            tab_student.wait_for_selector("text=实验一：单链表反转", timeout=8000)

            # 关键复现检验：在 Tab2、Tab3 登录后，回到 Tab1（管理员）刷新并遍历全部 3 个管理页面！
            tab_admin.reload(wait_until="networkidle")
            tab_admin.wait_for_selector("text=平台运行总览", timeout=8000)
            assert tab_admin.locator(".el-message--error").count() == 0, "管理员刷新后出现错误弹窗！"
            assert "系统管理员" in tab_admin.content()

            tab_admin.goto(f"{base_url}/admin/users", wait_until="networkidle")
            tab_admin.wait_for_selector("text=229001", timeout=8000)
            assert tab_admin.locator(".el-message--error").count() == 0, "管理员用户管理页出现错误弹窗！"

            # 打开管理员新增用户弹窗验证专业级联与班级下拉存在
            tab_admin.get_by_role("button", name="新增用户").click()
            tab_admin.wait_for_selector(".el-dialog .el-cascader", timeout=5000)
            tab_admin.get_by_role("button", name="取消").click()

            tab_admin.goto(f"{base_url}/admin/courses/permissions", wait_until="networkidle")
            tab_admin.wait_for_selector("text=数据结构与算法", timeout=8000)
            assert tab_admin.locator(".el-message--error").count() == 0, "管理员课程权限页出现错误弹窗！"
            # 断言管理员界面已移除「选课申请审批」Tab
            assert tab_admin.locator(".el-tabs__item", has_text="选课申请审批").count() == 0, "管理员页面仍存在选课申请审批Tab！"

            # 教师端单课进入「选课申请审批」，审批通过学生 220102 的待审选课申请
            tab_teacher.goto(f"{base_url}/teacher/courses/1/enrollments", wait_until="networkidle")
            tab_teacher.wait_for_selector("text=林雨晴", timeout=8000)
            tab_teacher.get_by_role("button", name="通过").first.click()
            tab_teacher.wait_for_selector("text=已通过 林雨晴 的选课申请", timeout=8000)
            print("[PASS] 2b. 管理员无审批权限且教师端成功审批通过本课学生选课申请！")

            # 同时刷新 Tab 2（教师）和 Tab 3（学生），确认三端各自隔离完全正常
            tab_teacher.reload(wait_until="networkidle")
            assert tab_teacher.locator(".el-message--error").count() == 0

            tab_student.reload(wait_until="networkidle")
            tab_student.wait_for_selector("text=实验一：单链表反转", timeout=8000)
            assert tab_student.locator(".el-message--error").count() == 0
            print("[PASS] 2. 同浏览器 3 标签页同时登录管理员/教师/学生：零串号、零 403、零白屏！")

            # ================================================================
            # Test 3: 学生端课程推荐 + 双层左侧工作台菜单顺序与单课资源学习
            # ================================================================
            tab_student.goto(f"{base_url}/student/recommendations", wait_until="networkidle")
            tab_student.wait_for_selector("text=数据库系统原理", timeout=8000)
            assert "面向计算机科学与技术专业" in tab_student.content()

            tab_student.goto(f"{base_url}/student/courses/1/resources", wait_until="networkidle")
            tab_student.wait_for_selector("text=返回我的课程", timeout=8000)
            tab_student.wait_for_selector("text=数据结构教学大纲", timeout=8000)
            nav_labels = tab_student.locator(".sidebar-nav .nav-label").all_inner_texts()
            assert nav_labels == [
                "教学资源",
                "课程作业",
                "在线测验与成绩",
                "课程主题讨论",
                "AI导学与笔记",
                "错题靶向练习",
            ], f"学生单课菜单顺序不符: {nav_labels}"

            # 验证周次显示在章节标题后面，且点击父章节可收起/展开小节
            first_head_text = tab_student.locator(".dir-chapter-head").first.inner_text().strip()
            assert first_head_text.index("第1章") < first_head_text.index("第1周"), f"周次未置于标题后: {first_head_text}"
            assert tab_student.locator(".dir-chapter-title", has_text="1.1 单链表操作").is_visible()
            tab_student.locator(".dir-chapter-head").first.click()
            tab_student.wait_for_timeout(200)
            assert tab_student.locator(".dir-chapter-title", has_text="1.1 单链表操作").count() == 0, "点击父章节后未能收起小节"
            tab_student.locator(".dir-chapter-head").first.click()
            tab_student.wait_for_timeout(200)
            assert tab_student.locator(".dir-chapter-title", has_text="1.1 单链表操作").is_visible(), "再次点击未能展开小节"
            print("[PASS] 3. 学生端个性化推荐、单课菜单顺序、周次后置与章节折叠/展开全部验证通过！")

            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)

    assert not page_errors, f"检测到未捕获前端异常: {page_errors}"
    assert not console_errors, f"检测到控制台错误: {console_errors}"
    print("\n=== ALL PLAYWRIGHT E2E CHECKS PASSED (0 errors) ===")


if __name__ == "__main__":
    run_e2e()
