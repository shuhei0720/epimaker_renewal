"""エピソードといいねの操作。認可は policy に聞いてから実行する。"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import ColumnElement, Select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.episodes import policy, repository
from app.features.episodes.models import Episode
from app.features.episodes.schemas import EpisodeCreateInput, EpisodeInput
from app.lib.actor import Actor
from app.lib.errors import forbidden, not_found
from app.lib.logging import log_warn
from app.lib.pagination import page_window

PER_PAGE = 10
OTHERS_PER_PAGE = 5
SITEMAP_LIMIT = 5000

Listing = tuple[Sequence[Episode], int]


@dataclass(frozen=True)
class LikeStat:
    count: int
    liked: bool


def get_viewable(db: Session, episode_id: int, viewer: Actor) -> Episode:
    """見られないエピソードは、存在しないものと同じ 404 にする。"""
    episode = repository.get(db, episode_id)
    if episode is None or not policy.can_view(
        viewer, owner_id=episode.user_id, is_public=episode.is_public
    ):
        raise not_found()
    return episode


def create(db: Session, author: Actor, data: EpisodeCreateInput) -> Episode:
    episode = Episode(user_id=author.id, **data.model_dump())
    repository.add(db, episode)
    db.commit()
    return episode


def update(db: Session, actor: Actor, episode_id: int, data: EpisodeInput) -> Episode:
    episode = get_viewable(db, episode_id, actor)
    if not policy.can_edit(actor, owner_id=episode.user_id):
        raise forbidden()
    for name, value in data.model_dump().items():
        setattr(episode, name, value)
    db.commit()
    return episode


def delete(db: Session, actor: Actor, episode_id: int) -> None:
    episode = get_viewable(db, episode_id, actor)
    if not policy.can_delete(actor, owner_id=episode.user_id):
        raise forbidden()
    repository.remove(db, episode)
    db.commit()


def set_visibility(db: Session, actor: Actor, episode_id: int, *, is_public: bool) -> Episode:
    episode = get_viewable(db, episode_id, actor)
    if not policy.can_toggle_visibility(actor, owner_id=episode.user_id):
        raise forbidden()
    episode.is_public = is_public
    db.commit()
    return episode


def like(db: Session, actor: Actor, episode_id: int) -> LikeStat:
    episode = get_viewable(db, episode_id, actor)
    try:
        repository.add_like(db, episode_id=episode.id, user_id=actor.id)
        db.commit()
    except IntegrityError:
        # 確かめた直後にエピソードが削除された
        db.rollback()
        raise not_found() from None
    return like_stats(db, [episode.id], actor.id)[episode.id]


def unlike(db: Session, actor: Actor, episode_id: int) -> LikeStat:
    episode = get_viewable(db, episode_id, actor)
    repository.remove_like(db, episode_id=episode.id, user_id=actor.id)
    db.commit()
    return like_stats(db, [episode.id], actor.id)[episode.id]


def list_public(db: Session, *, page: int) -> Listing:
    offset, limit = page_window(page=page, per_page=PER_PAGE)
    return repository.list_where(db, repository.public_only(), offset=offset, limit=limit)


def list_ranking(db: Session, *, page: int) -> Listing:
    offset, limit = page_window(page=page, per_page=PER_PAGE)
    return repository.list_ranking(db, offset=offset, limit=limit)


def list_by_author(db: Session, author_id: int, viewer: Actor, *, page: int) -> tuple[Listing, int]:
    """本人には非公開も含め10件ずつ、他人には公開のみ5件ずつ。件数も併せて返す。"""
    is_self = viewer.id == author_id
    per_page = PER_PAGE if is_self else OTHERS_PER_PAGE
    condition = repository.authored_by(author_id)
    if not is_self:
        condition = condition & repository.public_only()
    offset, limit = page_window(page=page, per_page=per_page)
    return repository.list_where(db, condition, offset=offset, limit=limit), per_page


def list_liked_by(
    db: Session, user_id: int, viewer: Actor, *, page: int, public_only: bool
) -> Listing:
    offset, limit = page_window(page=page, per_page=PER_PAGE)
    return repository.list_liked_by(
        db, user_id, _listable(viewer, public_only=public_only), offset=offset, limit=limit
    )


def list_in(
    db: Session,
    episode_ids: Select[tuple[int, datetime]],
    viewer: Actor,
    *,
    page: int,
    public_only: bool,
    order_by_listed_time: bool,
) -> Listing:
    """他機能が示したエピソード（コメントしたもの等）を、見せてよいものに絞って返す。"""
    offset, limit = page_window(page=page, per_page=PER_PAGE)
    return repository.list_in(
        db,
        episode_ids,
        _listable(viewer, public_only=public_only),
        order_by_listed_time=order_by_listed_time,
        offset=offset,
        limit=limit,
    )


def sum_body_bytes(db: Session, user_ids: Sequence[int]) -> dict[int, int]:
    """会員ごとの本文の合計バイト数（経験値の元。非公開も含める）。"""
    return repository.sum_body_bytes(db, sorted(set(user_ids)))


def like_stats(db: Session, episode_ids: Sequence[int], viewer_id: int) -> dict[int, LikeStat]:
    counts = repository.like_counts(db, episode_ids)
    liked = repository.liked_ids(db, episode_ids, viewer_id)
    return {
        episode_id: LikeStat(count=counts.get(episode_id, 0), liked=episode_id in liked)
        for episode_id in episode_ids
    }


def list_for_sitemap(db: Session) -> Sequence[tuple[int, datetime]]:
    """公開エピソードを新しい順に、上限件数まで返す。

    上限は、ホスティングの応答サイズの制限に収めるためのもの。超えた分は載らないので、
    気づけるように警告を記録する（そのときはサイトマップの分割を検討する）。
    """
    rows = repository.list_public_for_sitemap(db, limit=SITEMAP_LIMIT + 1)
    if len(rows) > SITEMAP_LIMIT:
        log_warn("sitemap.truncated", limit=SITEMAP_LIMIT)
    return rows[:SITEMAP_LIMIT]


def _listable(viewer: Actor, *, public_only: bool) -> ColumnElement[bool]:
    if public_only:
        return repository.public_only()
    return repository.public_or_owned_by(viewer.id)
