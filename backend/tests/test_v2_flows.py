import io
import zipfile
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from tests.conftest import auth_headers


def _bootstrap_course_with_structure(client: TestClient) -> dict[str, int]:
    """Create a course, assign teacher1, enroll student1 & student2, add chapter & knowledge points."""
    admin_h = auth_headers(client, "10000001", "Admin@123")
    t1_h = auth_headers(client, "20260001", "Teacher@123")

    # Lookup teacher1 & student ids via admin users
    users = client.get("/api/v1/admin/users?page_size=50", headers=admin_h).json()["data"]["items"]
    t1_id = next(u["id"] for u in users if u["user_code"] == "20260001")
    s1_id = next(u["id"] for u in users if u["user_code"] == "220101")
    s2_id = next(u["id"] for u in users if u["user_code"] == "220102")
    s3_id = next(u["id"] for u in users if u["user_code"] == "220103")

    c_resp = client.post(
        "/api/v1/admin/courses",
        headers=admin_h,
        json={
            "course_code": "V2CS201",
            "title": "数据库系统原理V2",
            "description": "V2 测试课程",
            "credit": 3.5,
            "total_hours": 56,
            "status": "published",
        },
    )
    assert c_resp.status_code == 200, c_resp.text
    course_id = c_resp.json()["data"]["id"]

    # Assign teacher1
    r = client.put(
        f"/api/v1/admin/courses/{course_id}/teachers",
        headers=admin_h,
        json={"teachers": [{"teacher_id": t1_id, "is_lead": True}]},
    )
    assert r.status_code == 200, r.text

    # Enroll student1, student2 (cs2201) and student3 (se2201)
    r = client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_students", "student_ids": [s1_id, s2_id, s3_id]},
    )
    assert r.status_code == 200, r.text

    # Create chapter & two knowledge points
    ch_resp = client.post(
        f"/api/v1/courses/{course_id}/chapters",
        headers=t1_h,
        json={"title": "第1章 关系模型与SQL", "week_no": 1, "sort_order": 1},
    )
    assert ch_resp.status_code == 200, ch_resp.text
    chapter_id = ch_resp.json()["data"]["id"]

    kp1_resp = client.post(
        f"/api/v1/chapters/{chapter_id}/knowledge-points",
        headers=t1_h,
        json={"name": "SQL多表连接", "difficulty": "easy", "sort_order": 1},
    )
    kp2_resp = client.post(
        f"/api/v1/chapters/{chapter_id}/knowledge-points",
        headers=t1_h,
        json={"name": "事务隔离级别", "difficulty": "hard", "sort_order": 2},
    )
    assert kp1_resp.status_code == 200 and kp2_resp.status_code == 200

    return {
        "course_id": course_id,
        "chapter_id": chapter_id,
        "kp1_id": kp1_resp.json()["data"]["id"],
        "kp2_id": kp2_resp.json()["data"]["id"],
        "t1_id": t1_id,
        "s1_id": s1_id,
        "s2_id": s2_id,
        "s3_id": s3_id,
        "t1_h": t1_h,
    }


def test_homework_full_lifecycle_resubmit_overdue_zip_and_grade(client: TestClient):
    ctx = _bootstrap_course_with_structure(client)
    t1_h = ctx["t1_h"]
    s1_h = auth_headers(client, "220101", "Student@123")
    s3_h = auth_headers(client, "220103", "Student@123")

    # 1. Teacher creates active homework (deadline in 12h -> urgent) + overdue homework
    hw_active = client.post(
        f"/api/v1/courses/{ctx['course_id']}/homeworks",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "knowledge_point_id": ctx["kp1_id"],
            "title": "SQL连接实验",
            "description": "请写出 LEFT JOIN 与 INNER JOIN 区别并附源码。",
            "reference_answer": "LEFT JOIN 保留左表不匹配行。",
            "grading_rubric": "逻辑清晰60分，代码正确40分。",
            "max_score": 100,
            "allow_attachment": True,
            "deadline_at": (datetime.now() + timedelta(hours=12)).isoformat(),
        },
    ).json()["data"]

    hw_overdue = client.post(
        f"/api/v1/courses/{ctx['course_id']}/homeworks",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "title": "已逾期作业",
            "description": "测试逾期拦截",
            "max_score": 100,
            "allow_attachment": True,
            "deadline_at": (datetime.now() - timedelta(hours=2)).isoformat(),
        },
    ).json()["data"]

    # 2. Student1 sees both in pending list and course detail pending_homework_count == 2
    course_before = client.get(f"/api/v1/courses/{ctx['course_id']}", headers=s1_h).json()["data"]
    assert course_before["pending_homework_count"] == 2
    pending = client.get("/api/v1/homeworks/pending", headers=s1_h).json()["data"]["items"]
    assert len(pending) == 2
    p_map = {p["homework_id"]: p for p in pending}
    assert p_map[hw_active["id"]]["is_urgent"] is True
    assert p_map[hw_overdue["id"]]["is_overdue"] is True

    # 3. Overdue submit blocked with 40901
    r_over = client.post(
        f"/api/v1/homeworks/{hw_overdue['id']}/submissions",
        headers=s1_h,
        data={"content_text": "补交测试"},
    )
    assert r_over.status_code == 409
    assert r_over.json()["code"] == 40901

    # 4. Disallowed file extension blocked with 40002
    r_bad_ext = client.post(
        f"/api/v1/homeworks/{hw_active['id']}/submissions",
        headers=s1_h,
        data={"content_text": "含非法附件"},
        files={"file": ("hack.exe", b"MZ...", "application/octet-stream")},
    )
    assert r_bad_ext.status_code == 400
    assert r_bad_ext.json()["code"] == 40002

    # 5. Dual-mode submit (text + txt attachment), then resubmit before deadline
    r_sub1 = client.post(
        f"/api/v1/homeworks/{hw_active['id']}/submissions",
        headers=s1_h,
        data={"content_text": "第一版作答"},
        files={"file": ("answer_v1.txt", "SQL答案第一版".encode("utf-8"), "text/plain")},
    )
    assert r_sub1.status_code == 200, r_sub1.text
    assert r_sub1.json()["data"]["submit_count"] == 1
    assert r_sub1.json()["data"]["attachment_name"] == "answer_v1.txt"
    course_after_sub = client.get(f"/api/v1/courses/{ctx['course_id']}", headers=s1_h).json()["data"]
    assert course_after_sub["pending_homework_count"] == 1

    r_sub2 = client.post(
        f"/api/v1/homeworks/{hw_active['id']}/submissions",
        headers=s1_h,
        data={"content_text": "第二版修正作答"},
        files={"file": ("answer_v2.md", "# SQL答案第二版".encode("utf-8"), "text/markdown")},
    )
    assert r_sub2.status_code == 200
    sub_id = r_sub2.json()["data"]["id"]
    assert r_sub2.json()["data"]["submit_count"] == 2
    assert r_sub2.json()["data"]["attachment_name"] == "answer_v2.md"

    # Student3 (se2201) submits text only
    r_sub_s3 = client.post(
        f"/api/v1/homeworks/{hw_active['id']}/submissions",
        headers=s3_h,
        data={"content_text": "软工同学的纯文本作答"},
    )
    assert r_sub_s3.status_code == 200

    # 6. Teacher exports ZIP filtered by class_name="计科2201"
    zip_resp = client.get(
        f"/api/v1/homeworks/{hw_active['id']}/submissions/export?class_name=计科2201",
        headers=t1_h,
    )
    assert zip_resp.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(zip_resp.content))
    names = zf.namelist()
    assert any("220101_王小明_answer_v2.md" in n for n in names)
    assert not any("220103" in n for n in names)

    # 7. Teacher saves draft first -> student cannot see draft score; then publishes -> student sees score
    r_draft = client.put(
        f"/api/v1/submissions/{sub_id}/grade",
        headers=t1_h,
        json={"final_score": 88, "teacher_comment": "草稿评语", "action": "save_draft"},
    )
    assert r_draft.status_code == 200
    my_before = client.get(f"/api/v1/homeworks/{hw_active['id']}/submissions/my", headers=s1_h).json()["data"]
    assert my_before["final_score"] is None
    assert my_before["teacher_comment"] is None

    r_pub = client.put(
        f"/api/v1/submissions/{sub_id}/grade",
        headers=t1_h,
        json={"final_score": 92, "teacher_comment": "思路非常清晰！", "action": "publish"},
    )
    assert r_pub.status_code == 200
    my_after = client.get(f"/api/v1/homeworks/{hw_active['id']}/submissions/my", headers=s1_h).json()["data"]
    assert my_after["status"] == "published"
    assert my_after["final_score"] == 92.0
    assert my_after["teacher_comment"] == "思路非常清晰！"

    # Verify student1 single-source course final score auto-scaled to 100% -> 92.0
    my_grades = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/my", headers=s1_h).json()["data"]
    assert my_grades["final_score"] == 92.0
    assert my_grades["effective_hw_weight"] == 1.0


def test_quiz_bank_auto_grading_subjective_wrong_questions_and_stats(client: TestClient):
    ctx = _bootstrap_course_with_structure(client)
    t1_h = ctx["t1_h"]
    s1_h = auth_headers(client, "220101", "Student@123")

    # 1. Create 4 question types
    q1 = client.post(
        f"/api/v1/courses/{ctx['course_id']}/questions",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "knowledge_point_id": ctx["kp1_id"],
            "question_type": "single_choice",
            "stem": "以下哪种 JOIN 会保留左表未匹配行？",
            "options_json": [
                {"key": "A", "text": "INNER JOIN"},
                {"key": "B", "text": "LEFT JOIN"},
                {"key": "C", "text": "CROSS JOIN"},
            ],
            "answer_json": "B",
            "analysis": "LEFT JOIN 保留左表全部记录。",
            "difficulty": "easy",
        },
    ).json()["data"]

    q2 = client.post(
        f"/api/v1/courses/{ctx['course_id']}/questions",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "knowledge_point_id": ctx["kp2_id"],
            "question_type": "multi_choice",
            "stem": "事务 ACID 特性包含哪些？",
            "options_json": [
                {"key": "A", "text": "原子性"},
                {"key": "B", "text": "一致性"},
                {"key": "C", "text": "随机性"},
                {"key": "D", "text": "隔离性"},
            ],
            "answer_json": ["A", "B", "D"],
            "analysis": "ACID 包括原子性、一致性、隔离性、持久性。",
            "difficulty": "medium",
        },
    ).json()["data"]

    q3 = client.post(
        f"/api/v1/courses/{ctx['course_id']}/questions",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "knowledge_point_id": ctx["kp2_id"],
            "question_type": "true_false",
            "stem": "InnoDB 默认隔离级别为可重复读（REPEATABLE READ）。",
            "answer_json": True,
            "analysis": "MySQL InnoDB 默认隔离级别为 RR。",
            "difficulty": "easy",
        },
    ).json()["data"]

    q4 = client.post(
        f"/api/v1/courses/{ctx['course_id']}/questions",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "knowledge_point_id": ctx["kp2_id"],
            "question_type": "short_answer",
            "stem": "简述 MVCC 快照读如何避免不可重复读。",
            "answer_json": "通过 Undo Log 版本链与 ReadView 可见性判断实现。",
            "difficulty": "hard",
        },
    ).json()["data"]

    # 2. Auto-preview check (supports knowledge_point_ids + difficulty without requiring question_type)
    preview = client.post(
        f"/api/v1/courses/{ctx['course_id']}/quizzes/auto-preview",
        headers=t1_h,
        json={
            "auto_rules": [
                {"question_type": "single_choice", "count": 1, "score_per_question": 25},
                {
                    "question_type": None,
                    "count": 1,
                    "score_per_question": 25,
                    "difficulty": "medium",
                    "knowledge_point_ids": [ctx["kp2_id"]],
                },
            ]
        },
    )
    assert preview.status_code == 200
    assert len(preview.json()["data"]["items"]) == 2

    # 3. Create published quiz (total 100, max_attempts=1)
    quiz = client.post(
        f"/api/v1/courses/{ctx['course_id']}/quizzes",
        headers=t1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "title": "第1章综合测验",
            "start_at": (datetime.now() - timedelta(hours=1)).isoformat(),
            "end_at": (datetime.now() + timedelta(days=2)).isoformat(),
            "duration_minutes": 45,
            "max_attempts": 1,
            "status": "published",
            "questions": [
                {"question_id": q1["id"], "score": 25, "sort_order": 1},
                {"question_id": q2["id"], "score": 25, "sort_order": 2},
                {"question_id": q3["id"], "score": 20, "sort_order": 3},
                {"question_id": q4["id"], "score": 30, "sort_order": 4},
            ],
        },
    ).json()["data"]
    assert quiz["total_score"] == 100.0

    # 4. Student starts attempt (answers hidden!)
    att = client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", headers=s1_h).json()["data"]
    assert att["status"] == "in_progress"
    assert all("answer_json" not in q for q in att["questions"])

    # 4b. Save draft answers (must persist across resume without prematurely triggering wrong_questions)
    r_draft_ans = client.put(
        f"/api/v1/quiz-attempts/{att['id']}/draft",
        headers=s1_h,
        json={
            "answers": [
                {"question_id": q1["id"], "answer": "B"},
                {"question_id": q2["id"], "answer": ["A", "C"]},
                {"question_id": q4["id"], "answer": "草稿中的简答题答案"},
            ]
        },
    )
    assert r_draft_ans.status_code == 200
    assert r_draft_ans.json()["data"]["saved_count"] == 3

    resumed = client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", headers=s1_h).json()["data"]
    assert resumed["id"] == att["id"]
    resumed_map = {q["question_id"]: q["student_answer_json"] for q in resumed["questions"]}
    assert resumed_map[q1["id"]] == "B"
    assert resumed_map[q2["id"]] == ["A", "C"]
    assert resumed_map[q4["id"]] == "草稿中的简答题答案"
    # Draft must NOT create wrong_questions before actual submit
    my_g_before = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/my", headers=s1_h).json()["data"]
    assert len(my_g_before["wrong_questions"]) == 0

    # 5. Student submits: q1 right (25), q2 wrong (0 -> wrong_questions), q3 right (20), q4 short answer
    sub_res = client.post(
        f"/api/v1/quiz-attempts/{att['id']}/submit",
        headers=s1_h,
        json={
            "answers": [
                {"question_id": q1["id"], "answer": "B"},
                {"question_id": q2["id"], "answer": ["A", "C"]},
                {"question_id": q3["id"], "answer": True},
                {"question_id": q4["id"], "answer": "通过 Undo Log 和 ReadView 控制版本可见性"},
            ]
        },
    ).json()["data"]
    assert sub_res["status"] == "submitted"  # waiting subjective grading
    assert sub_res["objective_score"] == 45.0
    assert sub_res["total_score"] == 45.0

    # 6. Second attempt blocked with 40902 (max_attempts=1)
    r_again = client.post(f"/api/v1/quizzes/{quiz['id']}/attempts", headers=s1_h)
    assert r_again.status_code == 409
    assert r_again.json()["code"] == 40902

    # 7. Teacher grades subjective question -> attempt becomes graded (45 + 25 = 70)
    graded = client.put(
        f"/api/v1/quiz-attempts/{att['id']}/grade",
        headers=t1_h,
        json={
            "items": [
                {
                    "question_id": q4["id"],
                    "score": 25,
                    "is_correct": True,
                    "teacher_feedback": "回答准确，可补充事务 ID 比较规则。",
                }
            ]
        },
    ).json()["data"]
    assert graded["status"] == "graded"
    assert graded["subjective_score"] == 25.0
    assert graded["total_score"] == 70.0

    # 8. Student personal grades & wrong question check
    my_g = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/my", headers=s1_h).json()["data"]
    assert my_g["avg_quiz_score"] == 70.0
    assert my_g["final_score"] == 70.0
    assert len(my_g["wrong_questions"]) == 1
    assert my_g["wrong_questions"][0]["question_id"] == q2["id"]
    assert my_g["wrong_questions"][0]["difficulty"] == "medium"

    # 9. Teacher grade stats + CSV & XLSX export
    stats = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/stats", headers=t1_h).json()["data"]
    assert stats["summary"]["graded_count"] == 1
    assert stats["summary"]["avg_score"] == 70.0
    assert len(stats["knowledge_point_stats"]) == 2

    csv_resp = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/export?format=csv", headers=t1_h)
    assert csv_resp.status_code == 200
    assert "王小明" in csv_resp.content.decode("utf-8-sig")

    xlsx_resp = client.get(f"/api/v1/courses/{ctx['course_id']}/grades/export?format=xlsx", headers=t1_h)
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"


def test_discussion_topics_nested_replies_and_teacher_moderation(client: TestClient):
    ctx = _bootstrap_course_with_structure(client)
    t1_h = ctx["t1_h"]
    s1_h = auth_headers(client, "220101", "Student@123")
    s2_h = auth_headers(client, "220102", "Student@123")

    # 1. Student creates a discussion topic
    t_resp = client.post(
        f"/api/v1/courses/{ctx['course_id']}/topics",
        headers=s1_h,
        json={
            "chapter_id": ctx["chapter_id"],
            "title": "关于 LEFT JOIN 过滤条件的疑问",
            "content": "请问写在 ON 和 WHERE 里具体有什么区别？",
        },
    )
    assert t_resp.status_code == 200
    topic_id = t_resp.json()["data"]["id"]

    # 2. Student cannot pin or delete topic
    r_forbid_pin = client.put(
        f"/api/v1/topics/{topic_id}",
        headers=s1_h,
        json={"is_pinned": True},
    )
    assert r_forbid_pin.status_code == 403
    r_forbid_del = client.delete(f"/api/v1/topics/{topic_id}", headers=s1_h)
    assert r_forbid_del.status_code == 403

    # 3. Teacher pins and edits topic
    r_pin = client.put(
        f"/api/v1/topics/{topic_id}",
        headers=t1_h,
        json={"is_pinned": True, "title": "【精华】关于 LEFT JOIN 过滤条件的疑问"},
    )
    assert r_pin.status_code == 200
    assert r_pin.json()["data"]["is_pinned"] is True

    # 4. Teacher replies (level 1), student2 replies to teacher (level 2), student1 replies to student2 (level 3)
    r1 = client.post(
        f"/api/v1/topics/{topic_id}/replies",
        headers=t1_h,
        json={"content": "写在 ON 中会保留左表未匹配记录，写在 WHERE 中会过滤掉 NULL 行。"},
    ).json()["data"]
    assert r1["reply_count"] == 1
    parent_reply_id = r1["replies"][0]["id"]

    r2 = client.post(
        f"/api/v1/topics/{topic_id}/replies",
        headers=s2_h,
        json={"parent_reply_id": parent_reply_id, "content": "感谢老师，一下明白了！"},
    ).json()["data"]
    assert r2["reply_count"] == 2
    assert len(r2["replies"]) == 1
    assert len(r2["replies"][0]["children"]) == 1
    level2_id = r2["replies"][0]["children"][0]["id"]
    assert r2["replies"][0]["children"][0]["parent_author_name"] == "张教授"

    r3 = client.post(
        f"/api/v1/topics/{topic_id}/replies",
        headers=s1_h,
        json={"parent_reply_id": level2_id, "content": "同感，我也卡在这里很久！"},
    ).json()["data"]
    assert r3["reply_count"] == 3
    assert r3["replies"][0]["descendant_count"] == 2
    assert len(r3["replies"][0]["children"][0]["children"]) == 1
    assert r3["replies"][0]["children"][0]["children"][0]["parent_author_name"] == "陈小红"

    # 5. Student1 deletes own level-3 reply, then Student2 deletes level-2 reply -> reply_count drops to 1
    level3_id = r3["replies"][0]["children"][0]["children"][0]["id"]
    assert client.delete(f"/api/v1/replies/{level3_id}", headers=s1_h).status_code == 200
    assert client.delete(f"/api/v1/replies/{level2_id}", headers=s2_h).status_code == 200
    detail = client.get(f"/api/v1/topics/{topic_id}", headers=s1_h).json()["data"]
    assert detail["reply_count"] == 1

    # 6. Teacher deletes topic
    r_del_topic = client.delete(f"/api/v1/topics/{topic_id}", headers=t1_h)
    assert r_del_topic.status_code == 200
    topics_after = client.get(f"/api/v1/courses/{ctx['course_id']}/topics", headers=s1_h).json()["data"]["items"]
    assert len(topics_after) == 0
