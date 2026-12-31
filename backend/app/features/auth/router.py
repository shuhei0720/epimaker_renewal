"""認証の API。"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, File, Form, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.features.auth import service
from app.features.auth.dependencies import CurrentUser, get_current_user, require_user
from app.features.auth.schemas import (
    ForgotPasswordInput,
    LoginInput,
    MessageOut,
    RegisterInput,
    RegisterOut,
    ResendOut,
    ResetPasswordInput,
    SessionOut,
    UpdatePasswordInput,
    VerifyEmailInput,
)
from app.features.auth.session import end_session, start_session
from app.features.users import service as users_service
from app.features.users.upload import read_avatar_upload
from app.lib.client_ip import client_ip
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.mail import Mailer, get_mailer
from app.lib.validation import parse_input

router = APIRouter(prefix="/api/auth", tags=["auth"])

JsonBody = Annotated[dict[str, Any], Body()]


@router.post("/register", status_code=201, response_model=RegisterOut)
def register(
    request: Request,
    response: Response,
    name: Annotated[str | None, Form()] = None,
    email: Annotated[str | None, Form()] = None,
    password: Annotated[str | None, Form()] = None,
    password_confirmation: Annotated[str | None, Form()] = None,
    avatar: Annotated[UploadFile | None, File()] = None,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> RegisterOut:
    data = parse_input(
        RegisterInput,
        {
            "name": name,
            "email": email,
            "password": password,
            "password_confirmation": password_confirmation or "",
        },
    )
    result = service.register(
        db,
        data,
        read_avatar_upload(avatar),
        ip=client_ip(request, settings),
        mailer=mailer,
        settings=settings,
        now=now,
    )
    user = result.user
    start_session(
        response,
        settings,
        user_id=user.id,
        session_version=user.session_version,
        remember=False,
        now=now,
    )
    return RegisterOut(
        user=users_service.to_account(user, is_admin=False), mail_sent=result.mail_sent
    )


@router.post("/login", response_model=SessionOut)
def login(
    request: Request,
    response: Response,
    payload: JsonBody,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> SessionOut:
    data = parse_input(LoginInput, payload)
    user = service.login(db, data, ip=client_ip(request, settings), settings=settings, now=now)
    start_session(
        response,
        settings,
        user_id=user.id,
        session_version=user.session_version,
        remember=data.remember,
        now=now,
    )
    is_admin = users_service.is_admin(db, user.id)
    return SessionOut(user=users_service.to_account(user, is_admin=is_admin))


@router.post("/logout", response_model=MessageOut)
def logout(
    response: Response,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageOut:
    service.logout(db, current.user)
    end_session(response, settings)
    return MessageOut(message="ログアウトしました。")


@router.get("/me", response_model=SessionOut)
def me(current: CurrentUser | None = Depends(get_current_user)) -> SessionOut:
    if current is None:
        return SessionOut(user=None)
    return SessionOut(user=users_service.to_account(current.user, is_admin=current.is_admin))


@router.post("/verify-email", response_model=SessionOut)
def verify_email(
    payload: JsonBody,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> SessionOut:
    data = parse_input(VerifyEmailInput, payload)
    service.verify_email(db, current.user, data.token, settings=settings, now=now)
    is_admin = users_service.is_admin(db, current.user.id)
    return SessionOut(user=users_service.to_account(current.user, is_admin=is_admin))


@router.post("/verification-notification", response_model=ResendOut)
def resend_verification(
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> ResendOut:
    already_verified = service.resend_verification(
        db, current.user, mailer=mailer, settings=settings, now=now
    )
    message = service.ALREADY_VERIFIED if already_verified else service.RESENT
    return ResendOut(message=message, already_verified=already_verified)


@router.post("/forgot-password", response_model=MessageOut)
def forgot_password(
    request: Request,
    payload: JsonBody,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> MessageOut:
    data = parse_input(ForgotPasswordInput, payload)
    service.forgot_password(
        db,
        data.email,
        ip=client_ip(request, settings),
        mailer=mailer,
        settings=settings,
        now=now,
    )
    return MessageOut(message=service.RESET_SENT)


@router.post("/reset-password", response_model=MessageOut)
def reset_password(
    payload: JsonBody,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> MessageOut:
    data = parse_input(ResetPasswordInput, payload)
    service.reset_password(db, data, settings=settings, now=now)
    return MessageOut(message=service.RESET_DONE)


@router.put("/password", response_model=MessageOut)
def update_password(
    response: Response,
    payload: JsonBody,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> MessageOut:
    data = parse_input(UpdatePasswordInput, payload)
    service.update_password(db, current.user, data, settings=settings, now=now)
    # 他の端末は無効になる。操作した端末だけ新しい Cookie でログインを続ける
    start_session(
        response,
        settings,
        user_id=current.user.id,
        session_version=current.user.session_version,
        remember=current.remember,
        now=now,
    )
    return MessageOut(message="保存されました")
