from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai_engine.vector_retriever import vector_retriever
from app.core.config import settings
from app.core.security import hash_password
from app.core.session_manager import session_manager
from app.main import app
from app.models import Base, Classroom, Major, Student, Teacher, User
from app.storage.database import get_db


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def seeded_dict(db_session: Session) -> dict[str, object]:
    m_cs = Major(
        discipline="工学",
        major_category="计算机类",
        name="计算机科学与技术",
        code="080901",
        sort_order=1,
    )
    m_se = Major(
        discipline="工学",
        major_category="计算机类",
        name="软件工程",
        code="080902",
        sort_order=2,
    )
    m_ds = Major(
        discipline="工学",
        major_category="计算机类",
        name="数据科学与大数据技术",
        code="080910",
        sort_order=3,
    )
    m_lit = Major(
        discipline="文学",
        major_category="中国语言文学类",
        name="汉语言文学",
        code="050101",
        sort_order=4,
    )
    db_session.add_all([m_cs, m_se, m_ds, m_lit])
    db_session.flush()

    c_cs2201 = Classroom(major_id=m_cs.id, name="计科2201", grade_year=2022)
    c_se2201 = Classroom(major_id=m_se.id, name="软工2201", grade_year=2022)
    c_se2202 = Classroom(major_id=m_se.id, name="软工2202", grade_year=2022)
    c_ds2401 = Classroom(major_id=m_ds.id, name="数科2401", grade_year=2024)
    c_lit2401 = Classroom(major_id=m_lit.id, name="汉文2401", grade_year=2024)
    db_session.add_all([c_cs2201, c_se2201, c_se2202, c_ds2401, c_lit2401])
    db_session.commit()
    return {
        "m_cs": m_cs,
        "m_se": m_se,
        "m_ds": m_ds,
        "m_lit": m_lit,
        "c_cs2201": c_cs2201,
        "c_se2201": c_se2201,
        "c_se2202": c_se2202,
        "c_ds2401": c_ds2401,
        "c_lit2401": c_lit2401,
    }


@pytest.fixture()
def seeded_users(db_session: Session, seeded_dict: dict[str, object]) -> dict[str, User]:
    m_cs: Major = seeded_dict["m_cs"]  # type: ignore[assignment]
    m_se: Major = seeded_dict["m_se"]  # type: ignore[assignment]
    c_cs2201: Classroom = seeded_dict["c_cs2201"]  # type: ignore[assignment]
    c_se2201: Classroom = seeded_dict["c_se2201"]  # type: ignore[assignment]

    users = {
        "admin": User(
            user_code="10000001",
            username="教务管理员",
            password_hash=hash_password("Admin@123"),
            real_name="系统管理员",
            role="admin",
            is_active=True,
        ),
        "teacher1": User(
            user_code="20260001",
            username="张教授",
            password_hash=hash_password("Teacher@123"),
            real_name="张教授",
            role="teacher",
            is_active=True,
        ),
        "teacher2": User(
            user_code="20260002",
            username="李老师",
            password_hash=hash_password("Teacher@123"),
            real_name="李老师",
            role="teacher",
            is_active=True,
        ),
        "student1": User(
            user_code="220101",
            username="小明同学",
            password_hash=hash_password("Student@123"),
            real_name="王小明",
            role="student",
            is_active=True,
        ),
        "student2": User(
            user_code="220102",
            username="小红同学",
            password_hash=hash_password("Student@123"),
            real_name="陈小红",
            role="student",
            is_active=True,
        ),
        "student3": User(
            user_code="220103",
            username="小刚同学",
            password_hash=hash_password("Student@123"),
            real_name="赵小刚",
            role="student",
            is_active=True,
        ),
    }
    db_session.add_all(users.values())
    db_session.flush()

    db_session.add_all(
        [
            Teacher(
                user_id=users["teacher1"].id,
                teacher_no="20260001",
                major_id=m_cs.id,
                title="教授",
                department="计算机学院",
            ),
            Teacher(
                user_id=users["teacher2"].id,
                teacher_no="20260002",
                major_id=m_se.id,
                title="讲师",
                department="软件学院",
            ),
            Student(
                user_id=users["student1"].id,
                student_no="220101",
                class_id=c_cs2201.id,
                enrollment_year=2022,
            ),
            Student(
                user_id=users["student2"].id,
                student_no="220102",
                class_id=c_cs2201.id,
                enrollment_year=2022,
            ),
            Student(
                user_id=users["student3"].id,
                student_no="220103",
                class_id=c_se2201.id,
                enrollment_year=2022,
            ),
        ]
    )
    db_session.commit()
    for u in users.values():
        db_session.refresh(u)
    return users


@pytest.fixture()
def client(
    db_session: Session,
    seeded_users: dict[str, User],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    chroma_dir = tmp_path / "chroma_data"
    chroma_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIR", str(chroma_dir))
    monkeypatch.setattr(settings, "EMBEDDING_PROVIDER", "local_onnx")
    vector_retriever.reset_client(chroma_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    session_manager.clear_all()
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    session_manager.clear_all()
    vector_retriever.reset_client(None)


def auth_headers(client: TestClient, user_code: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"user_code": user_code, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
