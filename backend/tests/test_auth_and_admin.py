from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Base, User
from tests.conftest import auth_headers


def test_health_and_all_22_tables_registered(client: TestClient):
    assert len(Base.metadata.tables) == 22
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["code"] == 0
    assert body["data"]["status"] == "ok"


def test_auth_login_register_me_and_password(client: TestClient):
    # Invalid credentials -> 40101
    bad = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrong"},
    )
    assert bad.status_code == 401
    assert bad.json()["code"] == 40101

    # Register new student
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_stu_01",
            "password": "Password@123",
            "real_name": "新生甲",
            "user_code": "20249999",
            "major": "数据科学",
            "class_name": "数科2401",
            "email": "new_stu@example.com",
        },
    )
    assert reg.status_code == 200
    assert reg.json()["data"]["role"] == "student"

    # Duplicate username -> 40001
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "username": "new_stu_01",
            "password": "Password@123",
            "real_name": "新生乙",
            "user_code": "20249998",
            "major": "数据科学",
            "class_name": "数科2401",
        },
    )
    assert dup.status_code == 400
    assert dup.json()["code"] == 40001

    # Login and /auth/me
    headers = auth_headers(client, "new_stu_01", "Password@123")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["data"]["username"] == "new_stu_01"

    # Change password with wrong old password -> 40001
    bad_pw = client.put(
        "/api/v1/auth/password",
        headers=headers,
        json={"old_password": "wrong", "new_password": "NewPassword@123"},
    )
    assert bad_pw.status_code == 400
    assert bad_pw.json()["code"] == 40001

    # Change password success
    ok_pw = client.put(
        "/api/v1/auth/password",
        headers=headers,
        json={"old_password": "Password@123", "new_password": "NewPassword@123"},
    )
    assert ok_pw.status_code == 200
    assert ok_pw.json()["data"]["updated"] is True

    # Login with new password works
    new_headers = auth_headers(client, "new_stu_01", "NewPassword@123")
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200


def test_rbac_enforcement(client: TestClient):
    # Unauthenticated -> 40101
    r_unauth = client.get("/api/v1/auth/me")
    assert r_unauth.status_code == 401
    assert r_unauth.json()["code"] == 40101

    stu_headers = auth_headers(client, "student1", "Student@123")
    tch_headers = auth_headers(client, "teacher1", "Teacher@123")

    # Student accessing admin endpoint -> 40301
    r1 = client.get("/api/v1/admin/users", headers=stu_headers)
    assert r1.status_code == 403
    assert r1.json()["code"] == 40301

    # Teacher accessing admin overview -> 40301
    r2 = client.get("/api/v1/admin/overview", headers=tch_headers)
    assert r2.status_code == 403
    assert r2.json()["code"] == 40301

    # Teacher accessing student overview -> 40301
    r3 = client.get("/api/v1/student/overview", headers=tch_headers)
    assert r3.status_code == 403
    assert r3.json()["code"] == 40301


def test_admin_users_courses_teachers_and_enrollments(
    client: TestClient, seeded_users: dict[str, User], db_session: Session
):
    admin_h = auth_headers(client, "admin", "Admin@123")

    # List users with filters
    res = client.get("/api/v1/admin/users?role=student&class_name=计科2201", headers=admin_h)
    assert res.status_code == 200
    assert res.json()["data"]["total"] == 2

    # Create, update, disable, and delete a user
    created_u = client.post(
        "/api/v1/admin/users",
        headers=admin_h,
        json={
            "username": "temp_user",
            "password": "TempUser@123",
            "real_name": "临时用户",
            "role": "student",
            "user_code": "TMP001",
            "major": "软件工程",
            "class_name": "软工2202",
        },
    )
    assert created_u.status_code == 200
    uid = created_u.json()["data"]["id"]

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
        json={"username": "temp_user", "password": "TempUser@123"},
    )
    assert disabled_login.status_code == 403
    assert disabled_login.json()["code"] == 40301

    del_u = client.delete(f"/api/v1/admin/users/{uid}", headers=admin_h)
    assert del_u.status_code == 200

    # Admin cannot delete self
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

    # Batch enroll by class (计科2201 has student1 & student2)
    be_cls = client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_class", "class_name": "计科2201"},
    )
    assert be_cls.status_code == 200
    assert be_cls.json()["data"]["enrolled_count"] == 2

    # Idempotent re-run by_class still succeeds with count 2
    be_cls2 = client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_class", "class_name": "计科2201"},
    )
    assert be_cls2.status_code == 200
    assert be_cls2.json()["data"]["enrolled_count"] == 2

    # Student3 submits enroll-request, admin approves/rejects
    stu3_h = auth_headers(client, "student3", "Student@123")
    req_resp = client.post(f"/api/v1/courses/{course_id}/enroll-request", headers=stu3_h)
    assert req_resp.status_code == 200
    enr_id = req_resp.json()["data"]["id"]
    assert req_resp.json()["data"]["status"] == "pending"

    # Duplicate request -> 40903
    dup_req = client.post(f"/api/v1/courses/{course_id}/enroll-request", headers=stu3_h)
    assert dup_req.status_code == 409
    assert dup_req.json()["code"] == 40903

    # Admin lists enrollments and approves student3
    enr_list = client.get(f"/api/v1/admin/courses/{course_id}/enrollments", headers=admin_h)
    assert enr_list.status_code == 200
    assert enr_list.json()["data"]["total"] == 3

    approve = client.put(
        f"/api/v1/admin/enrollments/{enr_id}",
        headers=admin_h,
        json={"status": "enrolled"},
    )
    assert approve.status_code == 200
    assert approve.json()["data"]["status"] == "enrolled"
