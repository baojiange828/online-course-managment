import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import ExpiredSignatureError, JWTError, jwt

from app.core.config import settings
from app.core.exceptions import AppException, ErrorCode


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(raw, salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def create_access_token(
    user_id: int,
    username: str,
    role: str,
    expires_minutes: int | None = None,
    jti: str | None = None,
) -> str:
    expire_delta = timedelta(minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES)
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "username": username,
        "role": role,
        "scope": "access",
        "jti": jti or uuid.uuid4().hex,
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_media_token(
    user_id: int,
    resource_id: int,
    course_id: int,
    expires_seconds: int | None = None,
) -> str:
    ttl = expires_seconds if expires_seconds is not None else settings.MEDIA_TOKEN_EXPIRE_SECONDS
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "resource_id": resource_id,
        "course_id": course_id,
        "scope": "media_preview",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_scope: str | None = None) -> dict[str, Any]:
    if not token:
        raise AppException(ErrorCode.UNAUTHORIZED, "缺少访问令牌")
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except ExpiredSignatureError as exc:
        raise AppException(ErrorCode.UNAUTHORIZED, "令牌已过期，请重新获取") from exc
    except JWTError as exc:
        raise AppException(ErrorCode.UNAUTHORIZED, "无效的访问令牌") from exc

    if expected_scope and payload.get("scope") != expected_scope:
        raise AppException(ErrorCode.UNAUTHORIZED, "令牌权限范围不匹配")
    return payload
