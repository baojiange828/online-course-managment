from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Base, Classroom, Major, User
from tests.conftest import auth_headers


def test_health_and_all_26_tables_registered(client: TestClient):
    assert len(Base.metadata.tables) == 26
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "ok"


def test_public_dict_majors_tree_and_classes(client: TestClient, seeded_dict: dict[str, object]):
    m_cs: Major = seeded_dict["m_cs"]  # type: ignore[assignment]
    resp = client.get("/api/v1/dict/majors-tree")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data["tree"]) >= 2
    assert len(data["majors"]) == 4
    assert len(data["classes"]) == 5

    cls_resp = client.get(f"/api/v1/dict/classes?major_id={m_cs.id}")
    assert cls_resp.status_code == 200
    cls_items = cls_resp.json()["data"]["items"]
    assert len(cls_items) == 1
    assert cls_items[0]["name"] == "计科2201"


def test_auth_login_dual_role_register_duplicate_username_and_friendly_errors(
    client: TestClient, seeded_dict: dict[str, object]
):
    m_ds: Major = seeded_dict["m_ds"]  # type: ignore[assignment]
    m_cs: Major = seeded_dict["m_cs"]  # type: ignore[assignment]
    c_ds2401: Classroom = seeded_dict["c_ds2401"]  # type: ignore[assignment]

    # Invalid credentials -> 40101
    bad = client.post(
        "/api/v1/auth/login",
        json={"user_code": "10000001", "password": "wrong"},
    )
    assert bad.status_code == 401
    assert bad.json()["code"] == 40101

    # Invalid username characters -> friendly Chinese error without raw regex
    bad_uname = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "240101",
            "username": "bad@name!",
            "password": "Password@123",
            "real_name": "测试甲",
            "major_id": m_ds.id,
            "class_id": c_ds2401.id,
        },
    )
    assert bad_uname.status_code == 400
    assert bad_uname.json()["code"] == 40001
    assert "用户名仅支持中英文、数字和下划线" in bad_uname.json()["message"]
    assert "^[" not in bad_uname.json()["message"]

    # Student code must be 6 digits (no letters, not 8 digits)
    bad_stu_code = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "24010A",
            "username": "同学甲",
            "password": "Password@123",
            "real_name": "测试甲",
            "major_id": m_ds.id,
            "class_id": c_ds2401.id,
        },
    )
    assert bad_stu_code.status_code == 400
    assert "6 位纯数字" in bad_stu_code.json()["message"]

    # Mismatched major_id and class_id -> 40001
    mismatch = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "240101",
            "username": "重名同学",
            "password": "Password@123",
            "real_name": "新生甲",
            "major_id": m_cs.id,
            "class_id": c_ds2401.id,
        },
    )
    assert mismatch.status_code == 400
    assert "不属于当前选定的专业" in mismatch.json()["message"]

    # Register student 1
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "240101",
            "username": "重名同学",
            "password": "Password@123",
            "real_name": "新生甲",
            "major_id": m_ds.id,
            "class_id": c_ds2401.id,
            "email": "new_stu@example.com",
        },
    )
    assert reg1.status_code == 200
    assert reg1.json()["data"]["role"] == "student"
    assert reg1.json()["data"]["class_name"] == "数科2401"
    assert reg1.json()["data"]["major"] == "数据科学与大数据技术"

    # Register student 2 with SAME username (allowed!) and different 6-digit student_no
    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "240102",
            "username": "重名同学",
            "password": "Password@123",
            "real_name": "新生乙",
            "major_id": m_ds.id,
            "class_id": c_ds2401.id,
        },
    )
    assert reg2.status_code == 200
    assert reg2.json()["data"]["username"] == "重名同学"

    # Duplicate student_no -> 40001
    dup_code = client.post(
        "/api/v1/auth/register",
        json={
            "role": "student",
            "user_code": "240101",
            "username": "另一个名字",
            "password": "Password@123",
            "real_name": "新生丙",
            "major_id": m_ds.id,
            "class_id": c_ds2401.id,
        },
    )
    assert dup_code.status_code == 400
    assert dup_code.json()["code"] == 40001

    # Teacher self-registration: 6 digits rejected, 8 digits accepted
    bad_tch = client.post(
        "/api/v1/auth/register",
        json={
            "role": "teacher",
            "user_code": "240199",
            "username": "陈老师",
            "password": "Password@123",
            "real_name": "陈建国",
        },
    )
    assert bad_tch.status_code == 400
    assert "8 位纯数字" in bad_tch.json()["message"]

    reg_tch = client.post(
        "/api/v1/auth/register",
        json={
            "role": "teacher",
            "user_code": "20260099",
            "username": "重名同学",
            "password": "Password@123",
            "real_name": "陈建国",
            "major_id": m_cs.id,
            "title": "副教授",
            "department": "计算机学院",
        },
    )
    assert reg_tch.status_code == 200
    assert reg_tch.json()["data"]["role"] == "teacher"
    assert reg_tch.json()["data"]["major"] == "计算机科学与技术"
    assert reg_tch.json()["data"]["title"] == "副教授"

    # Teacher logs in via 8-digit teacher_no and accesses teacher overview
    tch_h = auth_headers(client, "20260099", "Password@123")
    assert client.get("/api/v1/teacher/overview", headers=tch_h).status_code == 200

    # Student logs in via 6-digit student_no and changes password
    stu_h = auth_headers(client, "240101", "Password@123")
    me = client.get("/api/v1/auth/me", headers=stu_h)
    assert me.status_code == 200
    assert me.json()["data"]["user_code"] == "240101"
    assert me.json()["data"]["class_id"] == c_ds2401.id

    bad_pw = client.put(
        "/api/v1/auth/password",
        headers=stu_h,
        json={"old_password": "wrong", "new_password": "NewPassword@123"},
    )
    assert bad_pw.status_code == 400
    assert bad_pw.json()["code"] == 40001

    ok_pw = client.put(
        "/api/v1/auth/password",
        headers=stu_h,
        json={"old_password": "Password@123", "new_password": "NewPassword@123"},
    )
    assert ok_pw.status_code == 200
    assert ok_pw.json()["data"]["updated"] is True

    # Single-session enforcement: duplicate login while still active is rejected with 40905
    dup_login = client.post(
        "/api/v1/auth/login",
        json={"user_code": "240101", "password": "NewPassword@123"},
    )
    assert dup_login.status_code == 409
    assert dup_login.json()["code"] == 40905
    assert "登录" in dup_login.json()["message"]

    # Logout releases the session and invalidates old token immediately
    r_logout = client.post("/api/v1/auth/logout", headers=stu_h)
    assert r_logout.status_code == 200
    assert client.get("/api/v1/auth/me", headers=stu_h).status_code == 401

    new_h = auth_headers(client, "240101", "NewPassword@123")
    assert client.get("/api/v1/auth/me", headers=new_h).status_code == 200
    assert client.post("/api/v1/auth/heartbeat", headers=new_h).status_code == 200


def test_single_session_idle_timeout_release(client: TestClient):
    from app.core.session_manager import session_manager

    h1 = auth_headers(client, "220101", "Student@123")
    me = client.get("/api/v1/auth/me", headers=h1).json()["data"]
    # Duplicate login blocked while active
    r_block = client.post(
        "/api/v1/auth/login",
        json={"user_code": "220101", "password": "Student@123"},
    )
    assert r_block.status_code == 409
    assert r_block.json()["code"] == 40905

    # Simulate tab closed without logout -> idle TTL expires -> can log in again
    session_manager.force_expire_idle_for_test(me["id"])
    h2 = auth_headers(client, "220101", "Student@123")
    assert client.get("/api/v1/auth/me", headers=h2).status_code == 200
    # Old token stays invalid
    assert client.get("/api/v1/auth/me", headers=h1).status_code == 401


def test_rbac_enforcement(client: TestClient):
    r_unauth = client.get("/api/v1/auth/me")
    assert r_unauth.status_code == 401
    assert r_unauth.json()["code"] == 40101

    stu_headers = auth_headers(client, "220101", "Student@123")
    tch_headers = auth_headers(client, "20260001", "Teacher@123")

    r1 = client.get("/api/v1/admin/users", headers=stu_headers)
    assert r1.status_code == 403
    assert r1.json()["code"] == 40301

    r2 = client.get("/api/v1/admin/overview", headers=tch_headers)
    assert r2.status_code == 403
    assert r2.json()["code"] == 40301

    r3 = client.get("/api/v1/student/overview", headers=tch_headers)
    assert r3.status_code == 403
    assert r3.json()["code"] == 40301


def test_admin_users_courses_teachers_and_enrollments(
    client: TestClient,
    seeded_users: dict[str, User],
    seeded_dict: dict[str, object],
    db_session: Session,
):
    c_cs2201: Classroom = seeded_dict["c_cs2201"]  # type: ignore[assignment]
    c_se2202: Classroom = seeded_dict["c_se2202"]  # type: ignore[assignment]
    m_se: Major = seeded_dict["m_se"]  # type: ignore[assignment]
    admin_h = auth_headers(client, "10000001", "Admin@123")

    # List users filtered by class_id
    res = client.get(f"/api/v1/admin/users?role=student&class_id={c_cs2201.id}", headers=admin_h)
    assert res.status_code == 200
    assert res.json()["data"]["total"] == 2

    # Create, update, disable, and delete a student user
    created_u = client.post(
        "/api/v1/admin/users",
        headers=admin_h,
        json={
            "user_code": "229901",
            "username": "临时同学",
            "password": "TempUser@123",
            "real_name": "临时用户",
            "role": "student",
            "major_id": m_se.id,
            "class_id": c_se2202.id,
        },
    )
    assert created_u.status_code == 200
    uid = created_u.json()["data"]["id"]
    assert created_u.json()["data"]["class_name"] == "软工2202"

    upd_u = client.put(
        f"/api/v1/admin/users/{uid}",
        headers=admin_h,
        json={"real_name": "临时用户修改", "is_active": False},
    )
    assert upd_u.status_code == 200
    assert upd_u.json()["data"]["is_active"] is False

    # Disabled user cannot login -> 40301
    disabled_login = client.post(
        "/api/v1/auth/login",
        json={"user_code": "229901", "password": "TempUser@123"},
    )
    assert disabled_login.status_code == 403
    assert disabled_login.json()["code"] == 40301

    del_u = client.delete(f"/api/v1/admin/users/{uid}", headers=admin_h)
    assert del_u.status_code == 200

    del_self = client.delete(
        f"/api/v1/admin/users/{seeded_users['admin'].id}", headers=admin_h
    )
    assert del_self.status_code == 400
    assert del_self.json()["code"] == 40001

    # Create course
    c_resp = client.post(
        "/api/v1/admin/courses",
        headers=admin_h,
        json={
            "course_code": "CS201",
            "title": "数据结构与算法",
            "description": "核心专业课",
            "target_majors": ["计算机科学与技术", "软件工程"],
            "tags": ["数据结构", "算法"],
            "credit": 3.5,
            "total_hours": 56,
            "status": "published",
        },
    )
    assert c_resp.status_code == 200
    course_id = c_resp.json()["data"]["id"]

    # Assign multiple teachers
    t_resp = client.put(
        f"/api/v1/admin/courses/{course_id}/teachers",
        headers=admin_h,
        json={
            "teachers": [
                {"teacher_id": seeded_users["teacher1"].id, "is_lead": True},
                {"teacher_id": seeded_users["teacher2"].id, "is_lead": False},
            ]
        },
    )
    assert t_resp.status_code == 200
    assert len(t_resp.json()["data"]) == 2
    assert t_resp.json()["data"][0]["is_lead"] is True

    # Reject assigning student as teacher
    bad_t = client.put(
        f"/api/v1/admin/courses/{course_id}/teachers",
        headers=admin_h,
        json={"teachers": [{"teacher_id": seeded_users["student1"].id, "is_lead": True}]},
    )
    assert bad_t.status_code == 400
    assert bad_t.json()["code"] == 40001

    # Batch enroll by class_id (计科2201 has student1 & student2)
    be_cls = client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_class", "class_id": c_cs2201.id},
    )
    assert be_cls.status_code == 200
    assert be_cls.json()["data"]["enrolled_count"] == 2

    # Idempotent re-run
    be_cls2 = client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_class", "class_id": c_cs2201.id},
    )
    assert be_cls2.status_code == 200
    assert be_cls2.json()["data"]["enrolled_count"] == 2

    # Student3 submits enroll-request, admin approves
    stu3_h = auth_headers(client, "220103", "Student@123")
    req_resp = client.post(f"/api/v1/courses/{course_id}/enroll-request", headers=stu3_h)
    assert req_resp.status_code == 200
    enr_id = req_resp.json()["data"]["id"]
    assert req_resp.json()["data"]["status"] == "pending"

    dup_req = client.post(f"/api/v1/courses/{course_id}/enroll-request", headers=stu3_h)
    assert dup_req.status_code == 409
    assert dup_req.json()["code"] == 40903

    # Admin does NOT have enrollment approval permission (40301)
    admin_review = client.put(
        f"/api/v1/courses/{course_id}/enrollments/{enr_id}",
        headers=admin_h,
        json={"status": "enrolled"},
    )
    assert admin_review.status_code == 403
    assert admin_review.json()["code"] == 40301

    # Assigned course teacher lists and approves student3
    tch1_h = auth_headers(client, "20260001", "Teacher@123")
    enr_list = client.get(f"/api/v1/courses/{course_id}/enrollments", headers=tch1_h)
    assert enr_list.status_code == 200
    assert enr_list.json()["data"]["total"] == 3

    approve = client.put(
        f"/api/v1/courses/{course_id}/enrollments/{enr_id}",
        headers=tch1_h,
        json={"status": "enrolled"},
    )
    assert approve.status_code == 200
    assert approve.json()["data"]["status"] == "enrolled"
    assert approve.json()["data"]["approved_by"] == seeded_users["teacher1"].id
