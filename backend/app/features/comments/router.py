"""コメントの API。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.features.auth.dependencies import CurrentUser, require_activated
from app.features.auth.schemas import MessageOut
from app.features.comments import comment_view, service
from app.features.comments.schemas import CommentInput, CommentOut
from app.lib.db import get_db
from app.lib.pagination import Page, PageNumber, RecordId
from app.lib.validation import JsonBody, parse_input

router = APIRouter(prefix="/api", tags=["comments"])


@router.get("/episodes/{episode_id}/comments", response_model=Page[CommentOut])
def list_comments(
    episode_id: RecordId,
    page: PageNumber = 1,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> Page[CommentOut]:
    comments, total = service.list_for_episode(db, current.actor, episode_id, page=page)
    items = comment_view.build_comments(db, comments, current.actor)
    return Page(items=items, page=page, per_page=service.PER_PAGE, total=total)


@router.post("/episodes/{episode_id}/comments", status_code=201, response_model=CommentOut)
def create_comment(
    episode_id: RecordId,
    payload: JsonBody,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> CommentOut:
    data = parse_input(CommentInput, payload)
    comment = service.create(db, current.actor, episode_id, data)
    return comment_view.build_comments(db, [comment], current.actor)[0]


@router.delete("/comments/{comment_id}", response_model=MessageOut)
def delete_comment(
    comment_id: RecordId,
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
) -> MessageOut:
    service.delete(db, current.actor, comment_id)
    return MessageOut(message="コメントが削除されました")
