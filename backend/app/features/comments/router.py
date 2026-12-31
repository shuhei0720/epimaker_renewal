"""コメントの API。"""

from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.features.auth.dependencies import CurrentUser, require_activated
from app.features.auth.schemas import MessageOut
from app.features.comments import policy, service
from app.features.comments.models import Comment
from app.features.comments.schemas import CommentInput, CommentOut
from app.features.users import service as users_service
from app.features.users.schemas import CommentAuthorOut
from app.lib.actor import Actor
from app.lib.db import get_db
from app.lib.pagination import Page, PageNumber, RecordId
from app.lib.validation import parse_input

router = APIRouter(prefix="/api", tags=["comments"])


def _to_out(db: Session, comments: Sequence[Comment], viewer: Actor) -> list[CommentOut]:
    authors = users_service.get_summaries(
        db, [comment.user_id for comment in comments if comment.user_id is not None]
    )
    result = []
    for comment in comments:
        summary = authors.get(comment.user_id) if comment.user_id is not None else None
        author = (
            CommentAuthorOut(id=summary.id, name=summary.name, avatar_url=summary.avatar_url)
            if summary
            else None
        )
        result.append(
            CommentOut(
                id=comment.id,
                body=comment.body,
                created_at=comment.created_at,
                author=author,
                can_delete=policy.can_delete_comment(viewer, author_id=comment.user_id),
            )
        )
    return result


@router.get("/episodes/{episode_id}/comments", response_model=Page[CommentOut])
def list_comments(
    episode_id: RecordId,
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> Page[CommentOut]:
    comments, total = service.list_for_episode(db, current.actor, episode_id, page=page)
    items = _to_out(db, comments, current.actor)
    return Page(items=items, page=page, per_page=service.PER_PAGE, total=total)


@router.post("/episodes/{episode_id}/comments", status_code=201, response_model=CommentOut)
def create_comment(
    episode_id: RecordId,
    payload: Annotated[dict[str, Any], Body()],
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CommentOut:
    data = parse_input(CommentInput, payload)
    comment = service.create(db, current.actor, episode_id, data)
    return _to_out(db, [comment], current.actor)[0]


@router.delete("/comments/{comment_id}", response_model=MessageOut)
def delete_comment(
    comment_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> MessageOut:
    service.delete(db, current.actor, comment_id)
    return MessageOut(message="コメントが削除されました")
