from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    PasswordChangeRequest,
    RegisterRequest,
)
from app.schemas.common import ok
from app.services.auth_service import AuthService
from app.services.user_service import build_user_info
from app.storage.database import get_db

router = APIRouter(prefix="/auth", tags=["认证鉴权"])


@router.post("/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    res = AuthService.login(db, req)
    return ok(res.model_dump())


@router.post("/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    user = AuthService.register_user(db, req)
    return ok(user.model_dump())


@router.get("/me")
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ok(build_user_info(db, current_user).model_dump())


@router.put("/password")
def change_password(
    req: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = AuthService.change_password(db, current_user, req)
    return ok(data)
