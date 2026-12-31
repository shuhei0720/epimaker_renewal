"""会員の表示用データの組み立て（会員の情報と、エピソードから求める経験値を合わせる）。"""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.features.episodes import service as episodes_service
from app.features.users import service as users_service
from app.features.users.level import badge_level, level_for_xp
from app.features.users.schemas import AuthorOut, UserPageOut
from app.lib.actor import Actor
from app.lib.errors import not_found


def build_authors(db: Session, user_ids: Sequence[int]) -> dict[int, AuthorOut]:
    """作成者の表示情報をまとめて作る（クエリ回数は人数に依存しない）。"""
    summaries = users_service.get_summaries(db, user_ids)
    xp_by_user = episodes_service.sum_body_bytes(db, list(summaries))
    return {
        user_id: AuthorOut(
            id=summary.id,
            name=summary.name,
            avatar_url=summary.avatar_url,
            badge_level=badge_level(level_for_xp(xp_by_user.get(user_id, 0)).level),
        )
        for user_id, summary in summaries.items()
    }


def build_user_page(db: Session, user_id: int, viewer: Actor) -> UserPageOut:
    user = users_service.get_user(db, user_id)
    if user is None:
        raise not_found()
    xp = episodes_service.sum_body_bytes(db, [user.id]).get(user.id, 0)
    progress = level_for_xp(xp)
    return UserPageOut(
        id=user.id,
        name=user.name,
        avatar_url=users_service.avatar_url(user),
        bio=user.bio,
        level=progress.level,
        current_xp=progress.current_xp,
        next_level_xp=progress.next_level_xp,
        badge_level=badge_level(progress.level),
        is_me=viewer.id == user.id,
    )
