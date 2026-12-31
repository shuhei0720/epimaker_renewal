"""comments テーブルへのクエリ。"""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.features.comments.models import Comment


def get(db: Session, comment_id: int) -> Comment | None:
    return db.get(Comment, comment_id)


def add(db: Session, comment: Comment) -> None:
    db.add(comment)
    db.flush()


def remove(db: Session, comment: Comment) -> None:
    db.delete(comment)


def list_for_episode(
    db: Session, episode_id: int, *, offset: int, limit: int
) -> tuple[Sequence[Comment], int]:
    total = (
        db.scalar(select(func.count()).select_from(Comment).where(Comment.episode_id == episode_id))
        or 0
    )
    statement = (
        select(Comment)
        .where(Comment.episode_id == episode_id)
        .order_by(Comment.created_at, Comment.id)
        .offset(offset)
        .limit(limit)
    )
    return db.scalars(statement).all(), total


def count_by_episode(db: Session, episode_ids: Sequence[int]) -> dict[int, int]:
    if not episode_ids:
        return {}
    statement = (
        select(Comment.episode_id, func.count())
        .where(Comment.episode_id.in_(episode_ids))
        .group_by(Comment.episode_id)
    )
    return {episode_id: int(count) for episode_id, count in db.execute(statement).all()}


def commented_episode_ids(user_id: int) -> Select[tuple[int, datetime]]:
    """ある会員がコメントしたエピソードと、最後にコメントした時刻（エピソードごとに1行）。"""
    return (
        select(
            Comment.episode_id.label("episode_id"),
            func.max(Comment.created_at).label("listed_at"),
        )
        .where(Comment.user_id == user_id)
        .group_by(Comment.episode_id)
    )
