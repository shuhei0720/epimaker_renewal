"""管理者用の API（ユーザー一覧・編集・削除・ロール）。"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.features.auth.dependencies import CurrentUser, require_admin
from app.features.auth.schemas import MessageOut
from app.features.auth.session import start_session
from app.features.users import service
from app.features.users.schemas import AdminUserInput, AdminUserOut, AdminUserRow
from app.features.users.upload import read_avatar_upload
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.mail import Mailer, get_mailer
from app.lib.pagination import Page, PageNumber, RecordId
from app.lib.validation import parse_input

router = APIRouter(prefix="/api/admin/users", tags=["admin"])


class AdminUpdateOut(BaseModel):
    user: AdminUserOut
    email_changed: bool
    notice_sent: bool


@router.get("", response_model=Page[AdminUserRow])
def list_users(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Page[AdminUserRow]:
    return service.list_users(db, page=page)


@router.get("/{user_id}", response_model=AdminUserOut)
def show_user(
    user_id: RecordId,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    return service.admin_view(db, user_id)


@router.patch("/{user_id}", response_model=AdminUpdateOut)
def update_user(
    user_id: RecordId,
    response: Response,
    name: Annotated[str | None, Form()] = None,
    email: Annotated[str | None, Form()] = None,
    bio: Annotated[str | None, Form()] = None,
    avatar: Annotated[UploadFile | None, File()] = None,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> AdminUpdateOut:
    data = parse_input(AdminUserInput, {"name": name, "email": email, "bio": bio})
    result = service.admin_update(
        db,
        current.actor,
        user_id,
        data,
        read_avatar_upload(avatar),
        mailer=mailer,
        settings=settings,
    )
    if result.email_changed and user_id == current.user.id:
        start_session(
            response,
            settings,
            user_id=current.user.id,
            session_version=current.user.session_version,
            remember=current.remember,
            now=now,
        )
    return AdminUpdateOut(
        user=service.admin_view(db, user_id),
        email_changed=result.email_changed,
        notice_sent=result.notice_sent,
    )


@router.delete("/{user_id}", response_model=MessageOut)
def delete_user(
    user_id: RecordId,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> MessageOut:
    service.delete_user(db, current.actor, user_id)
    return MessageOut(message="ユーザーを削除しました")


@router.put("/{user_id}/roles/{role_id}", response_model=AdminUserOut)
def attach_role(
    user_id: RecordId,
    role_id: RecordId,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    service.attach_role(db, current.actor, user_id, role_id)
    return service.admin_view(db, user_id)


@router.delete("/{user_id}/roles/{role_id}", response_model=AdminUserOut)
def detach_role(
    user_id: RecordId,
    role_id: RecordId,
    current: CurrentUser = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminUserOut:
    service.detach_role(db, current.actor, user_id, role_id)
    return service.admin_view(db, user_id)
