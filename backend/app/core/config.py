from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "在线课程管理系统"
    APP_VERSION: str = "3.0.0"
    API_V1_PREFIX: str = "/api/v1"

    # Optional full override (used in tests or custom deployments)
    DATABASE_URL: str | None = None

    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "YOUR_MYSQL_PASSWORD_HERE"
    MYSQL_DATABASE: str = "online_course_mgmt"

    JWT_SECRET_KEY: str = "dev-change-this-secret-key-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440
    MEDIA_TOKEN_EXPIRE_SECONDS: int = 300

    UPLOAD_DIR: str = "./uploads"
    CHROMA_PERSIST_DIR: str = "./chroma_data"

    # AI configs (V3.0)
    LLM_BASE_URL: str = "https://api.deepseek.com"
    LLM_MODEL: str = "deepseek-chat"
    LLM_API_KEY: str = ""
    LLM_TIMEOUT_SECONDS: float = 60.0
    LLM_MAX_RETRIES: int = 2

    EMBEDDING_PROVIDER: str = "local_onnx"
    EMBEDDING_BASE_URL: str = ""
    EMBEDDING_MODEL: str = ""
    EMBEDDING_API_KEY: str = ""

    RAG_CHUNK_SIZE: int = 500
    RAG_CHUNK_OVERLAP: int = 80
    RAG_TOP_K: int = 5
    RAG_SIMILARITY_THRESHOLD: float = 0.35
    GRADING_MAX_CHARS: int = 8000

    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.DATABASE_URL:
            return self.DATABASE_URL
        user = quote_plus(self.MYSQL_USER)
        password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    @property
    def upload_root_path(self) -> Path:
        raw = Path(self.UPLOAD_DIR)
        if raw.is_absolute():
            return raw.resolve()
        return (BACKEND_ROOT / raw).resolve()

    @property
    def chroma_persist_path(self) -> Path:
        raw = Path(self.CHROMA_PERSIST_DIR)
        if raw.is_absolute():
            return raw.resolve()
        return (BACKEND_ROOT / raw).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
