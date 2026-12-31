"""episodes・episode_likes テーブルへのクエリ。"""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, Select, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.features.episodes.models import Episode, EpisodeLike


def get(db: Session, episode_id: int) -> Episode | None:
    return db.get(Episode, episode_id)


def add(db: Session, episode: Episode) -> None:
    db.add(episode)
    db.flush()


def remove(db: Session, episode: Episode) -> None:
    db.delete(episode)


def public_only() -> ColumnElement[bool]:
    return Episode.is_public.is_(True)


def authored_by(user_id: int) -> ColumnElement[bool]:
    return Episode.user_id == user_id


def public_or_owned_by(user_id: int) -> ColumnElement[bool]:
    """一覧に並べてよいもの：公開、または自分が作成者。"""
    return or_(Episode.is_public.is_(True), Episode.user_id == user_id)


def _newest_first() -> tuple[ColumnElement, ColumnElement]:
    return (Episode.created_at.desc(), Episode.id.desc())


def _page(
    db: Session, statement: Select[tuple[Episode]], *, offset: int, limit: int
) -> tuple[Sequence[Episode], int]:
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery())) or 0
    episodes = db.scalars(statement.offset(offset).limit(limit)).all()
    return episodes, total


def list_where(
    db: Session, condition: ColumnElement[bool], *, offset: int, limit: int
) -> tuple[Sequence[Episode], int]:
    statement = select(Episode).where(condition).order_by(*_newest_first())
    return _page(db, statement, offset=offset, limit=limit)


def list_ranking(db: Session, *, offset: int, limit: int) -> tuple[Sequence[Episode], int]:
    """公開エピソードを、いいね数の多い順（同数は新しい順）に並べる。"""
    like_count = (
        select(func.count())
        .where(EpisodeLike.episode_id == Episode.id)
        .correlate(Episode)
        .scalar_subquery()
    )
    statement = select(Episode).where(public_only()).order_by(like_count.desc(), *_newest_first())
    return _page(db, statement, offset=offset, limit=limit)


def list_liked_by(
    db: Session, user_id: int, condition: ColumnElement[bool], *, offset: int, limit: int
) -> tuple[Sequence[Episode], int]:
    statement = (
        select(Episode)
        .join(EpisodeLike, EpisodeLike.episode_id == Episode.id)
        .where(EpisodeLike.user_id == user_id, condition)
        .order_by(*_newest_first())
    )
    return _page(db, statement, offset=offset, limit=limit)


def list_in(
    db: Session,
    episode_ids: Select[tuple[int, datetime]],
    condition: ColumnElement[bool],
    *,
    order_by_listed_time: bool,
    offset: int,
    limit: int,
) -> tuple[Sequence[Episode], int]:
    """他機能から渡された「episode_id と時刻」のサブクエリで絞り込む。

    サブクエリは episode_id と listed_at の2列を持つこと。
    """
    listed = episode_ids.subquery()
    statement = select(Episode).join(listed, listed.c.episode_id == Episode.id).where(condition)
    if order_by_listed_time:
        statement = statement.order_by(listed.c.listed_at.desc(), Episode.id.desc())
    else:
        statement = statement.order_by(*_newest_first())
    return _page(db, statement, offset=offset, limit=limit)


def sum_body_bytes(db: Session, user_ids: Sequence[int]) -> dict[int, int]:
    if not user_ids:
        return {}
    statement = (
        select(Episode.user_id, func.coalesce(func.sum(func.octet_length(Episode.body)), 0))
        .where(Episode.user_id.in_(user_ids))
        .group_by(Episode.user_id)
    )
    return {user_id: int(total) for user_id, total in db.execute(statement).all()}


def like_counts(db: Session, episode_ids: Sequence[int]) -> dict[int, int]:
    if not episode_ids:
        return {}
    statement = (
        select(EpisodeLike.episode_id, func.count())
        .where(EpisodeLike.episode_id.in_(episode_ids))
        .group_by(EpisodeLike.episode_id)
    )
    return {episode_id: int(count) for episode_id, count in db.execute(statement).all()}


def liked_ids(db: Session, episode_ids: Sequence[int], user_id: int) -> set[int]:
    if not episode_ids:
        return set()
    statement = select(EpisodeLike.episode_id).where(
        EpisodeLike.episode_id.in_(episode_ids), EpisodeLike.user_id == user_id
    )
    return set(db.scalars(statement).all())


def add_like(db: Session, *, episode_id: int, user_id: int) -> None:
    """すでに付いていれば何もしない（同時に2回呼ばれても1件）。"""
    statement = insert(EpisodeLike).values(episode_id=episode_id, user_id=user_id)
    db.execute(statement.on_conflict_do_nothing(index_elements=["episode_id", "user_id"]))


def remove_like(db: Session, *, episode_id: int, user_id: int) -> None:
    db.execute(
        delete(EpisodeLike).where(
            EpisodeLike.episode_id == episode_id, EpisodeLike.user_id == user_id
        )
    )


def list_public_for_sitemap(db: Session, *, limit: int) -> Sequence[tuple[int, datetime]]:
    statement = (
        select(Episode.id, Episode.updated_at)
        .where(public_only())
        .order_by(*_newest_first())
        .limit(limit)
    )
    return [(episode_id, updated_at) for episode_id, updated_at in db.execute(statement).all()]
