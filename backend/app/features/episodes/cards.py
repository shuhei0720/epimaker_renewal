"""エピソードの表示用データの組み立て（作成者・いいね・コメント数を合わせる）。"""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.features.comments import service as comments_service
from app.features.episodes import policy
from app.features.episodes import service as episodes_service
from app.features.episodes.models import Episode
from app.features.episodes.schemas import EpisodeCard, EpisodeDetail
from app.features.users.profile_view import build_authors
from app.lib.actor import Actor
from app.lib.pagination import Page

DETAIL_FIELDS = (
    "when_text",
    "where_text",
    "who_text",
    "what_text",
    "do_text",
    "why_text",
    "how_text",
    "point",
    "beginning",
    "development",
    "turn",
    "conclusion",
)


def build_cards(
    db: Session, episodes: Sequence[Episode], viewer: Actor, *, first_rank: int | None = None
) -> list[EpisodeCard]:
    """一覧1ページ分のカードを作る。関連データは件数によらず一定回数のクエリで取る。"""
    episode_ids = [episode.id for episode in episodes]
    authors = build_authors(db, [e.user_id for e in episodes if e.user_id is not None])
    likes = episodes_service.like_stats(db, episode_ids, viewer.id)
    comment_counts = comments_service.count_by_episode(db, episode_ids)
    return [
        EpisodeCard(
            id=episode.id,
            title=episode.title,
            body=episode.body,
            is_public=episode.is_public,
            created_at=episode.created_at,
            author=authors.get(episode.user_id) if episode.user_id is not None else None,
            like_count=likes[episode.id].count,
            liked_by_me=likes[episode.id].liked,
            comment_count=comment_counts.get(episode.id, 0),
            rank=first_rank + index if first_rank is not None else None,
        )
        for index, episode in enumerate(episodes)
    ]


def build_page(
    db: Session,
    listing: tuple[Sequence[Episode], int],
    viewer: Actor,
    *,
    page: int,
    per_page: int,
    ranked: bool = False,
) -> Page[EpisodeCard]:
    episodes, total = listing
    first_rank = (page - 1) * per_page + 1 if ranked else None
    cards = build_cards(db, episodes, viewer, first_rank=first_rank)
    return Page(items=cards, page=page, per_page=per_page, total=total)


def build_detail(db: Session, episode: Episode, viewer: Actor) -> EpisodeDetail:
    card = build_cards(db, [episode], viewer)[0]
    owner_id = episode.user_id
    return EpisodeDetail(
        **card.model_dump(),
        **{name: getattr(episode, name) for name in DETAIL_FIELDS},
        can_edit=policy.can_edit(viewer, owner_id=owner_id),
        can_delete=policy.can_delete(viewer, owner_id=owner_id),
        can_toggle_visibility=policy.can_toggle_visibility(viewer, owner_id=owner_id),
        can_share=policy.can_share(viewer, owner_id=owner_id),
    )
