"""コメントの投稿・一覧・削除。"""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import Select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.comments import policy, repository
from app.features.comments.models import Comment
from app.features.comments.schemas import CommentInput
from app.features.episodes import service as episodes_service
from app.lib.actor import Actor
from app.lib.errors import forbidden, not_found
from app.lib.pagination import page_window

PER_PAGE = 100


def list_for_episode(
    db: Session, viewer: Actor, episode_id: int, *, page: int
) -> tuple[Sequence[Comment], int]:
    episode = episodes_service.get_viewable(db, episode_id, viewer)
    offset, limit = page_window(page=page, per_page=PER_PAGE)
    return repository.list_for_episode(db, episode.id, offset=offset, limit=limit)


def create(db: Session, author: Actor, episode_id: int, data: CommentInput) -> Comment:
    episode = episodes_service.get_viewable(db, episode_id, author)
    comment = Comment(episode_id=episode.id, user_id=author.id, body=data.body)
    try:
        repository.add(db, comment)
        db.commit()
    except IntegrityError:
        # 確かめた直後にエピソードが削除された
        db.rollback()
        raise not_found() from None
    return comment


def delete(db: Session, actor: Actor, comment_id: int) -> None:
    comment = repository.get(db, comment_id)
    if comment is None:
        raise not_found()
    if not policy.can_delete_comment(actor, author_id=comment.user_id):
        # 見られないエピソードのコメントは、存在自体を明かさない
        episodes_service.get_viewable(db, comment.episode_id, actor)
        raise forbidden()
    repository.remove(db, comment)
    db.commit()


def count_by_episode(db: Session, episode_ids: Sequence[int]) -> dict[int, int]:
    return repository.count_by_episode(db, episode_ids)


def commented_episode_ids(user_id: int) -> Select[tuple[int, datetime]]:
    """episodes 機能に渡す絞り込み用のサブクエリ（episode_id と listed_at）。"""
    return repository.commented_episode_ids(user_id)
