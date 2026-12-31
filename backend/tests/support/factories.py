"""テストデータの作成。値を省くと、重複しない既定値で作る。

作ったデータは commit する（テスト用セッションではセーブポイントの確定になり、
アプリがエラー時に行う rollback で消えない。テスト終了時には外側のトランザクションごと巻き戻る）。
"""

import itertools
from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.auth.session import COOKIE_NAME, issue_session_token
from app.features.comments.models import Comment
from app.features.episodes.models import Episode, EpisodeLike
from app.features.users.models import ADMIN_ROLE, USER_ROLE, Role, User, UserRole
from app.lib.config import get_settings
from app.lib.passwords import hash_password
from tests.support.environment import NOW

PASSWORD = "password123"
_PASSWORD_HASH = hash_password(PASSWORD, rounds=4)
_sequence = itertools.count(1)


def make_user(
    db: Session,
    *,
    name: str | None = None,
    email: str | None = "auto",
    password: str | None = PASSWORD,
    verified: bool = True,
    admin: bool = False,
    google_id: str | None = None,
    line_id: str | None = None,
    x_id: str | None = None,
    bio: str | None = None,
) -> User:
    number = next(_sequence)
    if password is None:
        password_hash = None
    elif password == PASSWORD:
        password_hash = _PASSWORD_HASH
    else:
        password_hash = hash_password(password, rounds=4)
    user = User(
        name=name or f"会員{number}",
        email=f"user{number}@example.com" if email == "auto" else email,
        password_hash=password_hash,
        email_verified_at=NOW if verified else None,
        google_id=google_id,
        line_id=line_id,
        x_id=x_id,
        bio=bio,
    )
    db.add(user)
    db.flush()
    for role_name in (USER_ROLE, *([ADMIN_ROLE] if admin else [])):
        role_id = db.scalars(select(Role.id).where(Role.name == role_name)).one()
        db.add(UserRole(user_id=user.id, role_id=role_id))
    db.commit()
    return user


def login_as(client: TestClient, user: User, *, at: datetime = NOW) -> None:
    """ログイン済みの Cookie を直接持たせる（毎回のパスワード照合を省く）。"""
    token = issue_session_token(
        get_settings(),
        user_id=user.id,
        session_version=user.session_version,
        remember=False,
        now=at,
    )
    client.cookies.delete(COOKIE_NAME)
    client.cookies.set(COOKIE_NAME, token)


def logout(client: TestClient) -> None:
    client.cookies.delete(COOKIE_NAME)


def make_episode(
    db: Session,
    *,
    user: User | None,
    title: str | None = None,
    body: str = "本文です。",
    is_public: bool = True,
    created_at: datetime | None = None,
    **fields: str | None,
) -> Episode:
    number = next(_sequence)
    episode = Episode(
        user_id=user.id if user else None,
        title=title or f"エピソード{number}",
        body=body,
        is_public=is_public,
        **fields,
    )
    if created_at is not None:
        episode.created_at = created_at
    db.add(episode)
    db.commit()
    return episode


def make_like(db: Session, *, episode: Episode, user: User | None) -> EpisodeLike:
    like = EpisodeLike(episode_id=episode.id, user_id=user.id if user else None)
    db.add(like)
    db.commit()
    return like


def make_comment(
    db: Session,
    *,
    episode: Episode,
    user: User | None,
    body: str = "コメントです。",
    created_at: datetime | None = None,
) -> Comment:
    comment = Comment(episode_id=episode.id, user_id=user.id if user else None, body=body)
    if created_at is not None:
        comment.created_at = created_at
    db.add(comment)
    db.commit()
    return comment
