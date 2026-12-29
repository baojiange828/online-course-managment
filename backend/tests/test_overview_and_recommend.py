from datetime import datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import (
    Chapter,
    Classroom,
    Course,
    CourseEnrollment,
    CourseResource,
    CourseTeacher,
    Homework,
    HomeworkSubmission,
    KnowledgePoint,
    Question,
    Student,
    StudentResourceProgress,
    User,
    WrongQuestion,
)
from tests.conftest import auth_headers


def test_three_role_overviews_and_dual_source_weak_kps(
    client: TestClient, seeded_users: dict[str, User], db_session: Session
):
    admin = seeded_users["admin"]
    t1 = seeded_users["teacher1"]
    s1 = seeded_users["student1"]
    s2 = seeded_users["student2"]

    c1 = Course(
        course_code="DB101",
        title="数据库系统概论",
        status="published",
        credit=Decimal("3.0"),
        total_hours=48,
        created_by=admin.id,
    )
    db_session.add(c1)
    db_session.flush()

    db_session.add(
        CourseTeacher(course_id=c1.id, teacher_id=t1.id, is_lead=True, assigned_by=admin.id)
    )
    db_session.add_all(
        [
            CourseEnrollment(course_id=c1.id, student_id=s1.id, status="enrolled"),
            CourseEnrollment(course_id=c1.id, student_id=s2.id, status="pending"),
        ]
    )

    ch = Chapter(course_id=c1.id, title="关系代数与SQL", week_no=1, sort_order=1)
    db_session.add(ch)
    db_session.flush()

    kp_sql = KnowledgePoint(course_id=c1.id, chapter_id=ch.id, name="多表连接查询")
    kp_norm = KnowledgePoint(course_id=c1.id, chapter_id=ch.id, name="范式分解")
    db_session.add_all([kp_sql, kp_norm])
    db_session.flush()

    # Two resources, student1 completed one -> 50.0%
    r1 = CourseResource(
        course_id=c1.id,
        chapter_id=ch.id,
        knowledge_point_id=kp_sql.id,
        title="SQL讲义",
        resource_type="handout",
        file_name="sql.pdf",
        file_path="courses/1/sql.pdf",
        file_size=1024,
        mime_type="application/pdf",
        uploaded_by=t1.id,
    )
    r2 = CourseResource(
        course_id=c1.id,
        chapter_id=ch.id,
        knowledge_point_id=kp_norm.id,
        title="范式课件",
        resource_type="slide",
        file_name="norm.pptx",
        file_path="courses/1/norm.pptx",
        file_size=2048,
        mime_type="application/octet-stream",
        uploaded_by=t1.id,
    )
    db_session.add_all([r1, r2])
    db_session.flush()

    db_session.add(
        StudentResourceProgress(
            student_id=s1.id,
            course_id=c1.id,
            resource_id=r1.id,
            is_completed=True,
            last_position_sec=0,
            completed_at=datetime.now(),
        )
    )

    # Homeworks: hw_urgent (due in 6h, not submitted), hw_low (submitted & published with 55/100 < 70%)
    now = datetime.now()
    hw_urgent = Homework(
        course_id=c1.id,
        chapter_id=ch.id,
        knowledge_point_id=kp_sql.id,
        title="实验一 SQL基础",
        description="完成查询语句",
        max_score=Decimal("100.00"),
        deadline_at=now + timedelta(hours=6),
        created_by=t1.id,
    )
    hw_low = Homework(
        course_id=c1.id,
        chapter_id=ch.id,
        knowledge_point_id=kp_norm.id,
        title="实验二 范式设计",
        description="设计第三范式模式",
        max_score=Decimal("100.00"),
        deadline_at=now + timedelta(days=3),
        created_by=t1.id,
    )
    hw_pending_grade = Homework(
        course_id=c1.id,
        chapter_id=ch.id,
        title="实验三 事务隔离",
        description="分析隔离级别",
        max_score=Decimal("100.00"),
        deadline_at=now + timedelta(days=5),
        created_by=t1.id,
    )
    db_session.add_all([hw_urgent, hw_low, hw_pending_grade])
    db_session.flush()

    db_session.add_all(
        [
            HomeworkSubmission(
                homework_id=hw_low.id,
                student_id=s1.id,
                content_text="答案",
                status="published",
                final_score=Decimal("55.00"),
                published_at=now,
            ),
            HomeworkSubmission(
                homework_id=hw_pending_grade.id,
                student_id=s1.id,
                content_text="待批改答案",
                status="submitted",
            ),
        ]
    )

    # Wrong question on kp_sql (wrong_count=2, is_mastered=False)
    q1 = Question(
        course_id=c1.id,
        chapter_id=ch.id,
        knowledge_point_id=kp_sql.id,
        question_type="single_choice",
        stem="LEFT JOIN 返回哪些行?",
        options_json=[{"key": "A", "text": "左表全部行"}],
        answer_json=["A"],
        created_by=t1.id,
    )
    db_session.add(q1)
    db_session.flush()
    db_session.add(
        WrongQuestion(
            student_id=s1.id,
            course_id=c1.id,
            knowledge_point_id=kp_sql.id,
            question_id=q1.id,
            source_type="quiz",
            wrong_count=2,
            is_mastered=False,
        )
    )
    db_session.commit()

    # 1. Admin overview
    admin_h = auth_headers(client, "10000001", "Admin@123")
    a_ov = client.get("/api/v1/admin/overview", headers=admin_h).json()["data"]
    assert a_ov["total_users"] == 6
    assert a_ov["student_count"] == 3
    assert a_ov["teacher_count"] == 2
    assert a_ov["course_count"] == 1
    assert a_ov["active_class_count"] == 2  # 计科2201, 软工2201
    assert a_ov["pending_enrollment_count"] == 1
    assert len(a_ov["recent_courses"]) == 1

    # 2. Teacher overview
    t1_h = auth_headers(client, "20260001", "Teacher@123")
    t_ov = client.get("/api/v1/teacher/overview", headers=t1_h).json()["data"]
    assert t_ov["course_count"] == 1
    assert t_ov["total_students"] == 1
    assert t_ov["resource_count"] == 2
    assert t_ov["pending_grading_count"] == 1
    assert t_ov["courses"][0]["pending_grading_count"] == 1

    # 3. Student overview
    s1_h = auth_headers(client, "220101", "Student@123")
    s_ov = client.get("/api/v1/student/overview", headers=s1_h).json()["data"]
    assert s_ov["enrolled_course_count"] == 1
    assert s_ov["pending_homework_count"] == 1
    assert s_ov["pending_homeworks"][0]["homework_id"] == hw_urgent.id
    assert s_ov["pending_homeworks"][0]["is_urgent"] is True
    assert s_ov["pending_homeworks"][0]["is_overdue"] is False
    assert s_ov["avg_progress_percent"] == 50.0
    assert s_ov["course_progress"][0]["progress_percent"] == 50.0
    # Dual-source weak KPs: kp_sql (2 from wrong_questions) + kp_norm (1 from low-score homework)
    assert s_ov["weak_kp_count"] == 2
    assert s_ov["weak_knowledge_points"][0]["knowledge_point_name"] == "多表连接查询"
    assert s_ov["weak_knowledge_points"][0]["weak_count"] == 2
    assert s_ov["weak_knowledge_points"][1]["knowledge_point_name"] == "范式分解"
    assert s_ov["weak_knowledge_points"][1]["weak_count"] == 1


def test_course_recommendation_scoring_and_cold_start(
    client: TestClient,
    seeded_users: dict[str, User],
    seeded_dict: dict[str, object],
    db_session: Session,
):
    admin = seeded_users["admin"]
    s1 = seeded_users["student1"]  # 计算机科学与技术
    s2 = seeded_users["student2"]  # 计算机科学与技术
    s3 = seeded_users["student3"]  # 软件工程
    c_lit2401: Classroom = seeded_dict["c_lit2401"]  # type: ignore[assignment]

    # Extra cold-start student with unique major & zero enrollments
    cold_stu = User(
        user_code="240099",
        username="冷启动同学",
        password_hash=s1.password_hash,
        real_name="冷启动同学",
        role="student",
        is_active=True,
    )
    db_session.add(cold_stu)
    db_session.flush()
    db_session.add(
        Student(
            user_id=cold_stu.id,
            student_no="240099",
            class_id=c_lit2401.id,
            enrollment_year=2024,
        )
    )
    db_session.flush()

    # Prerequisite course already enrolled by student1
    c_prereq = Course(
        course_code="CS100",
        title="程序设计基础",
        target_majors=["计算机科学与技术"],
        tags=["Python", "编程"],
        credit=Decimal("3.0"),
        total_hours=48,
        status="published",
        created_by=admin.id,
    )
    db_session.add(c_prereq)
    db_session.flush()

    # Candidate A: matches major (1.0) + prereq (1.0) + tag (Python) + same-major popularity (1/1=1.0) -> 100.0
    c_top = Course(
        course_code="CS202",
        title="人工智能导论",
        target_majors=["计算机科学与技术"],
        tags=["Python", "人工智能"],
        prerequisite_ids=[c_prereq.id],
        credit=Decimal("3.0"),
        total_hours=48,
        status="published",
        created_by=admin.id,
    )
    # Candidate B: matches major only (1.0), 0 prereq/tag, 0 same-major pop -> 50.0
    c_mid = Course(
        course_code="CS203",
        title="计算机组成原理",
        target_majors=["计算机科学与技术"],
        tags=["硬件"],
        credit=Decimal("3.5"),
        total_hours=56,
        status="published",
        created_by=admin.id,
    )
    # Candidate C: unrelated major, no prereq/tag, popular globally (s2? no, s3 enrolled -> total=1, major=0)
    c_hot_global = Course(
        course_code="SE301",
        title="软件工程实践",
        target_majors=["软件工程"],
        tags=["项目管理"],
        credit=Decimal("2.0"),
        total_hours=32,
        status="published",
        created_by=admin.id,
    )
    db_session.add_all([c_top, c_mid, c_hot_global])
    db_session.flush()

    # Enrollments:
    # - s1 enrolled in c_prereq; pending on c_mid
    # - s2 (CS major) enrolled in c_top (gives c_top same-major popularity = 1, total = 1)
    # - s2 & s3 enrolled in c_hot_global? Let's enroll s3 in c_hot_global and s2 in c_hot_global (total = 2)
    db_session.add_all(
        [
            CourseEnrollment(course_id=c_prereq.id, student_id=s1.id, status="enrolled"),
            CourseEnrollment(course_id=c_mid.id, student_id=s1.id, status="pending"),
            CourseEnrollment(course_id=c_top.id, student_id=s2.id, status="enrolled"),
            CourseEnrollment(course_id=c_hot_global.id, student_id=s3.id, status="enrolled"),
            CourseEnrollment(course_id=c_hot_global.id, student_id=s2.id, status="enrolled"),
        ]
    )
    db_session.commit()

    # 1. Personalized recommendations for student1
    s1_h = auth_headers(client, "220101", "Student@123")
    rec_resp = client.get("/api/v1/recommendations/courses", headers=s1_h)
    assert rec_resp.status_code == 200
    items = rec_resp.json()["data"]["items"]

    # Already enrolled c_prereq must be excluded
    returned_ids = [it["course_id"] for it in items]
    assert c_prereq.id not in returned_ids
    assert returned_ids == [c_top.id, c_mid.id, c_hot_global.id]

    top_item = items[0]
    assert top_item["match_score"] > items[1]["match_score"] > items[2]["match_score"]
    assert "面向计算机科学与技术专业核心/拓展培养方向" in top_item["reasons"]
    assert "《程序设计基础》" in top_item["reasons"]
    assert "同专业已有 1 人选修" in top_item["reasons"]

    mid_item = items[1]
    assert mid_item["enrollment_status"] == "pending"
    assert mid_item["match_score"] == 50.0

    # 2. Cold-start student: no major match, no prereq/tags -> ranked strictly by global enrollment count
    cold_h = auth_headers(client, "240099", "Student@123")
    cold_rec = client.get("/api/v1/recommendations/courses", headers=cold_h).json()["data"]["items"]
    # Global enrollment counts: c_hot_global=2, c_prereq=1, c_top=1, c_mid=0
    assert cold_rec[0]["course_id"] == c_hot_global.id
    assert "全平台热门课程，当前已有 2 人选修" in cold_rec[0]["reasons"]
    assert cold_rec[-1]["course_id"] == c_mid.id
    assert "全平台热门课程，当前已有 0 人选修" in cold_rec[-1]["reasons"]
