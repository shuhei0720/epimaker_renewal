"""ログイン中の会員を取り出す依存と、権限ごとの入口。"""

from dataclasses import dataclass
from datetime import datetime

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.features.auth.session import COOKIE_NAME, read_session_token
from app.features.users import service as users_service
from app.features.users.models import User
from app.lib.actor import Actor
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.errors import forbidden, not_activated, unauthenticated


@dataclass(frozen=True)
class CurrentUser:
    user: User
    is_admin: bool
    remember: bool

    @property
    def actor(self) -> Actor:
        return Actor(id=self.user.id, is_admin=self.is_admin)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> CurrentUser | None:
    """Cookie から会員を特定する。会員とロールは毎回DBから読む（削除や変更をすぐ反映するため）。"""
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    claims = read_session_token(settings, token, now=now)
    if claims is None:
        return None
    user = users_service.get_user(db, claims.user_id)
    if user is None or user.session_version != claims.session_version:
        return None
    return CurrentUser(
        user=user, is_admin=users_service.is_admin(db, user.id), remember=claims.remember
    )


def require_user(current: CurrentUser | None = Depends(get_current_user)) -> CurrentUser:
    if current is None:
        raise unauthenticated()
    return current


def require_activated(current: CurrentUser = Depends(require_user)) -> CurrentUser:
    if not users_service.is_activated(current.user):
        raise not_activated()
    return current


def require_admin(current: CurrentUser = Depends(require_activated)) -> CurrentUser:
    if not current.is_admin:
        raise forbidden()
    return current
