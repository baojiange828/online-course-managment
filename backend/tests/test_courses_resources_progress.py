from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.exceptions import AppException, ErrorCode
from app.core.security import create_media_token
from app.models import User
from app.storage.file_storage import MAX_DOCUMENT_SIZE, MAX_MEDIA_SIZE, resolve_safe_path
from tests.conftest import auth_headers


def _setup_course_and_auth(client: TestClient, seeded_users: dict[str, User]) -> int:
    admin_h = auth_headers(client, "10000001", "Admin@123")
    c_resp = client.post(
        "/api/v1/admin/courses",
        headers=admin_h,
        json={
            "course_code": "CS301",
            "title": "操作系统原理",
            "target_majors": ["计算机科学与技术"],
            "tags": ["OS", "系统"],
            "credit": 4.0,
            "total_hours": 64,
        },
    )
    course_id = c_resp.json()["data"]["id"]
    client.put(
        f"/api/v1/admin/courses/{course_id}/teachers",
        headers=admin_h,
        json={"teachers": [{"teacher_id": seeded_users["teacher1"].id, "is_lead": True}]},
    )
    client.post(
        f"/api/v1/admin/courses/{course_id}/enrollments",
        headers=admin_h,
        json={"mode": "by_students", "student_ids": [seeded_users["student1"].id]},
    )
    return course_id


def test_course_boundary_chapters_kps_resources_range_and_progress(
    client: TestClient, seeded_users: dict[str, User]
):
    course_id = _setup_course_and_auth(client, seeded_users)
    tch1_h = auth_headers(client, "20260001", "Teacher@123")
    tch2_h = auth_headers(client, "20260002", "Teacher@123")
    stu1_h = auth_headers(client, "220101", "Student@123")
    stu3_h = auth_headers(client, "220103", "Student@123")

    # Boundary: unassigned teacher2 & unenrolled student3 get 40301
    assert client.get(f"/api/v1/courses/{course_id}", headers=tch2_h).json()["code"] == 40301
    assert client.get(f"/api/v1/courses/{course_id}", headers=stu3_h).json()["code"] == 40301
    assert client.get(f"/api/v1/courses/{course_id}", headers=stu1_h).status_code == 200

    # /courses/my
    my_stu1 = client.get("/api/v1/courses/my", headers=stu1_h)
    assert my_stu1.status_code == 200
    assert my_stu1.json()["data"]["total"] == 1
    my_tch1 = client.get("/api/v1/courses/my", headers=tch1_h)
    assert my_tch1.json()["data"]["total"] == 1
    assert my_tch1.json()["data"]["items"][0]["is_lead"] is True

    # Chapters CRUD (parent + child)
    ch1 = client.post(
        f"/api/v1/courses/{course_id}/chapters",
        headers=tch1_h,
        json={"title": "第一章 进程管理", "week_no": 1, "sort_order": 1},
    ).json()["data"]
    ch1_sub = client.post(
        f"/api/v1/courses/{course_id}/chapters",
        headers=tch1_h,
        json={"title": "1.1 进程调度", "parent_id": ch1["id"], "week_no": 2, "sort_order": 1},
    ).json()["data"]

    # Student cannot create chapter -> 40301
    stu_ch = client.post(
        f"/api/v1/courses/{course_id}/chapters",
        headers=stu1_h,
        json={"title": "越权章节"},
    )
    assert stu_ch.status_code == 403
    assert stu_ch.json()["code"] == 40301

    # Knowledge points CRUD & duplicate check
    kp1 = client.post(
        f"/api/v1/chapters/{ch1_sub['id']}/knowledge-points",
        headers=tch1_h,
        json={"name": "时间片轮转调度", "difficulty": "medium", "sort_order": 1},
    )
    assert kp1.status_code == 200
    kp1_id = kp1.json()["data"]["id"]

    dup_kp = client.post(
        f"/api/v1/chapters/{ch1_sub['id']}/knowledge-points",
        headers=tch1_h,
        json={"name": "时间片轮转调度"},
    )
    assert dup_kp.status_code == 400
    assert dup_kp.json()["code"] == 40001

    # Upload invalid file extension -> 40002
    bad_ext = client.post(
        f"/api/v1/courses/{course_id}/resources",
        headers=tch1_h,
        data={"title": "恶意程序", "resource_type": "other", "chapter_id": str(ch1["id"])},
        files={"file": ("malware.exe", b"MZ123456", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400
    assert bad_ext.json()["code"] == 40002

    # Upload valid PDF document
    pdf_bytes = b"%PDF-1.4\n0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ\n%%EOF"
    res_pdf = client.post(
        f"/api/v1/courses/{course_id}/resources",
        headers=tch1_h,
        data={
            "title": "进程管理讲义",
            "resource_type": "handout",
            "chapter_id": str(ch1_sub["id"]),
            "knowledge_point_id": str(kp1_id),
        },
        files={"file": ("lecture1.pdf", pdf_bytes, "application/pdf")},
    )
    assert res_pdf.status_code == 200
    pdf_id = res_pdf.json()["data"]["id"]
    # Dummy bytes PDF fails text extraction without blocking upload (V3 auto-index)
    assert res_pdf.json()["data"]["vector_status"] in ("pending", "failed")

    # Upload MP4 video with transcript_text
    video_bytes = b"0123456789abcdefghij0123456789ABCDEFGHIJ"  # 40 bytes
    res_vid = client.post(
        f"/api/v1/courses/{course_id}/resources",
        headers=tch1_h,
        data={
            "title": "调度算法录播课",
            "resource_type": "video",
            "chapter_id": str(ch1_sub["id"]),
            "transcript_text": "本节讲解时间片轮转调度算法。",
        },
        files={"file": ("lesson1.mp4", video_bytes, "video/mp4")},
    )
    assert res_vid.status_code == 200
    vid_id = res_vid.json()["data"]["id"]
    assert res_vid.json()["data"]["vector_status"] in ("pending", "indexed")

    # Unenrolled student3 cannot issue media token -> 40301
    assert (
        client.get(f"/api/v1/resources/{vid_id}/media-token", headers=stu3_h).json()["code"]
        == 40301
    )

    # Enrolled student1 gets 5-min media token
    tok_resp = client.get(f"/api/v1/resources/{vid_id}/media-token", headers=stu1_h)
    assert tok_resp.status_code == 200
    tok_data = tok_resp.json()["data"]
    assert tok_data["expires_in"] == 300
    media_token = tok_data["token"]

    # Missing token on preview -> 40101
    no_tok = client.get(f"/api/v1/resources/{vid_id}/preview")
    assert no_tok.status_code == 401
    assert no_tok.json()["code"] == 40101

    # Mismatched resource_id token -> 40101
    wrong_tok = client.get(f"/api/v1/resources/{pdf_id}/preview?token={media_token}")
    assert wrong_tok.status_code == 401
    assert wrong_tok.json()["code"] == 40101

    # Expired media token -> 40101
    expired_tok = create_media_token(
        user_id=seeded_users["student1"].id,
        resource_id=vid_id,
        course_id=course_id,
        expires_seconds=-10,
    )
    exp_resp = client.get(f"/api/v1/resources/{vid_id}/preview?token={expired_tok}")
    assert exp_resp.status_code == 401
    assert exp_resp.json()["code"] == 40101

    # Full preview (200 OK)
    full_prev = client.get(tok_data["preview_url"])
    assert full_prev.status_code == 200
    assert full_prev.content == video_bytes
    assert full_prev.headers["accept-ranges"] == "bytes"

    # Partial preview with Range header -> 206 Partial Content
    part_prev = client.get(tok_data["preview_url"], headers={"Range": "bytes=10-19"})
    assert part_prev.status_code == 206
    assert part_prev.content == b"abcdefghij"
    assert part_prev.headers["content-range"] == "bytes 10-19/40"
    assert part_prev.headers["content-length"] == "10"

    # Suffix range bytes=-5 -> 206
    suffix_prev = client.get(tok_data["preview_url"], headers={"Range": "bytes=-5"})
    assert suffix_prev.status_code == 206
    assert suffix_prev.content == b"FGHIJ"

    # Out-of-bounds range -> 416
    bad_range = client.get(tok_data["preview_url"], headers={"Range": "bytes=100-200"})
    assert bad_range.status_code == 416

    # Download with media token -> attachment header
    dl_resp = client.get(tok_data["download_url"])
    assert dl_resp.status_code == 200
    assert "attachment" in dl_resp.headers["content-disposition"]
    assert dl_resp.content == video_bytes

    # Student reports playback progress & completion on video (1 of 2 resources -> 50.0%)
    prog1 = client.put(
        f"/api/v1/resources/{vid_id}/progress",
        headers=stu1_h,
        json={"last_position_sec": 125, "is_completed": True},
    )
    assert prog1.status_code == 200
    p1_data = prog1.json()["data"]
    assert p1_data["is_completed"] is True
    assert p1_data["last_position_sec"] == 125
    assert p1_data["course_progress"] == {
        "completed_resources": 1,
        "total_resources": 2,
        "progress_percent": 50.0,
    }

    # Verify chapter tree returns nested children, knowledge_points, resources & student progress
    tree_resp = client.get(f"/api/v1/courses/{course_id}/chapters", headers=stu1_h)
    assert tree_resp.status_code == 200
    roots = tree_resp.json()["data"]
    assert len(roots) == 1
    assert len(roots[0]["children"]) == 1
    sub = roots[0]["children"][0]
    assert len(sub["knowledge_points"]) == 1
    assert len(sub["resources"]) == 2
    vid_in_tree = next(r for r in sub["resources"] if r["id"] == vid_id)
    assert vid_in_tree["progress"]["is_completed"] is True
    assert vid_in_tree["progress"]["last_position_sec"] == 125

    # Reject setting chapter_id to null -> 40001
    null_ch_res = client.put(
        f"/api/v1/resources/{pdf_id}",
        headers=tch1_h,
        json={"chapter_id": None},
    )
    assert null_ch_res.status_code == 400
    assert null_ch_res.json()["code"] == 40001

    # Update & delete resource
    upd_res = client.put(
        f"/api/v1/resources/{pdf_id}",
        headers=tch1_h,
        json={"title": "进程管理讲义(修订版)"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["data"]["title"] == "进程管理讲义(修订版)"

    del_res = client.delete(f"/api/v1/resources/{pdf_id}", headers=tch1_h)
    assert del_res.status_code == 200


def test_path_traversal_protection_and_size_limit(
    client: TestClient, seeded_users: dict[str, User], monkeypatch: pytest.MonkeyPatch
):
    with pytest.raises(AppException) as exc_info:
        resolve_safe_path("../../etc/passwd")
    assert exc_info.value.code == ErrorCode.FORBIDDEN

    with pytest.raises(AppException) as exc_info2:
        resolve_safe_path("/absolute/path.pdf")
    assert exc_info2.value.code == ErrorCode.FORBIDDEN

    # Oversized document triggers 40002
    import app.storage.file_storage as fs_mod

    monkeypatch.setattr(fs_mod, "MAX_DOCUMENT_SIZE", 10)
    course_id = _setup_course_and_auth(client, seeded_users)
    tch1_h = auth_headers(client, "20260001", "Teacher@123")
    big_resp = client.post(
        f"/api/v1/courses/{course_id}/resources",
        headers=tch1_h,
        data={"title": "超限文档", "resource_type": "handout"},
        files={"file": ("big.pdf", b"0123456789ABCDEF", "application/pdf")},
    )
    assert big_resp.status_code == 400
    assert big_resp.json()["code"] == 40002
    assert MAX_DOCUMENT_SIZE == 20 * 1024 * 1024
    assert MAX_MEDIA_SIZE == 300 * 1024 * 1024
