from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import hash_password
from app.main import app
from app.models import Base, User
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
def seeded_users(db_session: Session) -> dict[str, User]:
    users = {
        "admin": User(
            username="admin",
            password_hash=hash_password("Admin@123"),
            real_name="系统管理员",
            role="admin",
            user_code="ADM001",
            is_active=True,
        ),
        "teacher1": User(
            username="teacher1",
            password_hash=hash_password("Teacher@123"),
            real_name="张教授",
            role="teacher",
            user_code="TCH001",
            major="计算机科学与技术",
            is_active=True,
        ),
        "teacher2": User(
            username="teacher2",
            password_hash=hash_password("Teacher@123"),
            real_name="李老师",
            role="teacher",
            user_code="TCH002",
            major="软件工程",
            is_active=True,
        ),
        "student1": User(
            username="student1",
            password_hash=hash_password("Student@123"),
            real_name="王小明",
            role="student",
            user_code="20220001",
            major="计算机科学与技术",
            class_name="计科2201",
            is_active=True,
        ),
        "student2": User(
            username="student2",
            password_hash=hash_password("Student@123"),
            real_name="陈小红",
            role="student",
            user_code="20220002",
            major="计算机科学与技术",
            class_name="计科2201",
            is_active=True,
        ),
        "student3": User(
            username="student3",
            password_hash=hash_password("Student@123"),
            real_name="赵小刚",
            role="student",
            user_code="20220003",
            major="软件工程",
            class_name="软工2201",
            is_active=True,
        ),
    }
    db_session.add_all(users.values())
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
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def auth_headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
