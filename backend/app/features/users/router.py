"""ユーザーページ・プロフィール画像・自分のアカウントの API。"""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.features.auth.dependencies import CurrentUser, require_user
from app.features.auth.session import start_session
from app.features.comments import service as comments_service
from app.features.episodes import cards
from app.features.episodes import service as episodes_service
from app.features.episodes.schemas import EpisodeCard
from app.features.users import profile_view, service
from app.features.users.schemas import AccountOut, ProfileInput, UserPageOut
from app.features.users.upload import read_avatar_upload
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.errors import not_found
from app.lib.mail import Mailer, get_mailer
from app.lib.pagination import Page
from app.lib.validation import parse_input

router = APIRouter(prefix="/api", tags=["users"])

PageNumber = Annotated[int, Query(ge=1)]
CardPage = Page[EpisodeCard]
AVATAR_CACHE = "public, max-age=31536000, immutable"


class ProfileOut(BaseModel):
    user: AccountOut
    email_changed: bool
    notice_sent: bool


@router.get("/users/{user_id}", response_model=UserPageOut)
def show_user(
    user_id: int,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> UserPageOut:
    return profile_view.build_user_page(db, user_id, current.actor)


@router.get("/users/{user_id}/episodes", response_model=CardPage)
def user_episodes(
    user_id: int,
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> CardPage:
    _require_existing(db, user_id)
    listing, per_page = episodes_service.list_by_author(db, user_id, current.actor, page=page)
    return cards.build_page(db, listing, current.actor, page=page, per_page=per_page)


@router.get("/users/{user_id}/liked-episodes", response_model=CardPage)
def user_liked_episodes(
    user_id: int,
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> CardPage:
    _require_existing(db, user_id)
    listing = episodes_service.list_liked_by(
        db, user_id, current.actor, page=page, public_only=True
    )
    return cards.build_page(
        db, listing, current.actor, page=page, per_page=episodes_service.PER_PAGE
    )


@router.get("/users/{user_id}/commented-episodes", response_model=CardPage)
def user_commented_episodes(
    user_id: int,
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
) -> CardPage:
    _require_existing(db, user_id)
    listing = episodes_service.list_in(
        db,
        comments_service.commented_episode_ids(user_id),
        current.actor,
        page=page,
        public_only=True,
        order_by_listed_time=False,
    )
    return cards.build_page(
        db, listing, current.actor, page=page, per_page=episodes_service.PER_PAGE
    )


@router.get("/users/{user_id}/avatar")
def user_avatar(user_id: int, db: Session = Depends(get_db)) -> Response:
    """作り直した WebP だけを返す。URL に版番号が付くので長期キャッシュできる。"""
    data = service.read_avatar(db, user_id)
    if data is None:
        raise not_found()
    return Response(content=data, media_type="image/webp", headers={"Cache-Control": AVATAR_CACHE})


@router.get("/profile", response_model=AccountOut)
def show_profile(current: CurrentUser = Depends(require_user)) -> AccountOut:
    return service.to_account(current.user, is_admin=current.is_admin)


@router.patch("/profile", response_model=ProfileOut)
def update_profile(
    response: Response,
    name: Annotated[str | None, Form()] = None,
    email: Annotated[str | None, Form()] = None,
    bio: Annotated[str | None, Form()] = None,
    current_password: Annotated[str | None, Form()] = None,
    avatar: Annotated[UploadFile | None, File()] = None,
    current: CurrentUser = Depends(require_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> ProfileOut:
    data = parse_input(
        ProfileInput,
        {"name": name, "email": email, "bio": bio, "current_password": current_password},
    )
    result = service.update_profile(
        db,
        current.user,
        data,
        read_avatar_upload(avatar),
        mailer=mailer,
        settings=settings,
        now=now,
    )
    if result.email_changed:
        # 他の端末は無効になる。操作した端末だけ新しい Cookie でログインを続ける
        start_session(
            response,
            settings,
            user_id=current.user.id,
            session_version=current.user.session_version,
            remember=current.remember,
            now=now,
        )
    return ProfileOut(
        user=service.to_account(current.user, is_admin=current.is_admin),
        email_changed=result.email_changed,
        notice_sent=result.notice_sent,
    )


def _require_existing(db: Session, user_id: int) -> None:
    if service.get_user(db, user_id) is None:
        raise not_found()
