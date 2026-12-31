"""エピソードといいねの API。固定パスを {id} より先に登録する。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.features.auth.dependencies import CurrentUser, require_activated
from app.features.auth.schemas import MessageOut
from app.features.comments import service as comments_service
from app.features.episodes import cards, service
from app.features.episodes.schemas import (
    EpisodeCard,
    EpisodeCreateInput,
    EpisodeDetail,
    EpisodeInput,
    LikeOut,
    VisibilityInput,
)
from app.lib.db import get_db
from app.lib.pagination import Page, PageNumber, RecordId
from app.lib.validation import parse_input

router = APIRouter(prefix="/api/episodes", tags=["episodes"])

JsonBody = Annotated[dict[str, Any], Body()]
CardPage = Page[EpisodeCard]


@router.get("", response_model=CardPage)
def list_public(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CardPage:
    listing = service.list_public(db, page=page)
    return cards.build_page(db, listing, current.actor, page=page, per_page=service.PER_PAGE)


@router.get("/ranking", response_model=CardPage)
def list_ranking(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CardPage:
    listing = service.list_ranking(db, page=page)
    return cards.build_page(
        db, listing, current.actor, page=page, per_page=service.PER_PAGE, ranked=True
    )


@router.get("/mine", response_model=CardPage)
def list_mine(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CardPage:
    listing, per_page = service.list_by_author(db, current.user.id, current.actor, page=page)
    return cards.build_page(db, listing, current.actor, page=page, per_page=per_page)


@router.get("/commented", response_model=CardPage)
def list_commented(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CardPage:
    listing = service.list_in(
        db,
        comments_service.commented_episode_ids(current.user.id),
        current.actor,
        page=page,
        public_only=False,
        order_by_listed_time=True,
    )
    return cards.build_page(db, listing, current.actor, page=page, per_page=service.PER_PAGE)


@router.get("/liked", response_model=CardPage)
def list_liked(
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CardPage:
    listing = service.list_liked_by(
        db, current.user.id, current.actor, page=page, public_only=False
    )
    return cards.build_page(db, listing, current.actor, page=page, per_page=service.PER_PAGE)


@router.post("", status_code=201, response_model=EpisodeDetail)
def create(
    payload: JsonBody,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> EpisodeDetail:
    data = parse_input(EpisodeCreateInput, payload)
    episode = service.create(db, current.actor, data)
    return cards.build_detail(db, episode, current.actor)


@router.get("/{episode_id}", response_model=EpisodeDetail)
def show(
    episode_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> EpisodeDetail:
    episode = service.get_viewable(db, episode_id, current.actor)
    return cards.build_detail(db, episode, current.actor)


@router.patch("/{episode_id}", response_model=EpisodeDetail)
def update(
    episode_id: RecordId,
    payload: JsonBody,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> EpisodeDetail:
    data = parse_input(EpisodeInput, payload)
    episode = service.update(db, current.actor, episode_id, data)
    return cards.build_detail(db, episode, current.actor)


@router.delete("/{episode_id}", response_model=MessageOut)
def delete(
    episode_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> MessageOut:
    service.delete(db, current.actor, episode_id)
    return MessageOut(message="エピソードを削除しました！")


@router.put("/{episode_id}/visibility", response_model=EpisodeDetail)
def set_visibility(
    episode_id: RecordId,
    payload: JsonBody,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> EpisodeDetail:
    data = parse_input(VisibilityInput, payload)
    episode = service.set_visibility(db, current.actor, episode_id, is_public=data.is_public)
    return cards.build_detail(db, episode, current.actor)


@router.put("/{episode_id}/like", response_model=LikeOut)
def like(
    episode_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> LikeOut:
    stat = service.like(db, current.actor, episode_id)
    return LikeOut(like_count=stat.count, liked_by_me=stat.liked)


@router.delete("/{episode_id}/like", response_model=LikeOut)
def unlike(
    episode_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> LikeOut:
    stat = service.unlike(db, current.actor, episode_id)
    return LikeOut(like_count=stat.count, liked_by_me=stat.liked)
