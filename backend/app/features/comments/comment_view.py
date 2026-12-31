"""コメントの表示用データの組み立て（作成者と削除の可否を合わせる）。"""

from collections.abc import Sequence

from sqlalchemy.orm import Session

from app.features.comments import policy
from app.features.comments.models import Comment
from app.features.comments.schemas import CommentOut
from app.features.users import service as users_service
from app.features.users.schemas import CommentAuthorOut
from app.lib.actor import Actor


def build_comments(db: Session, comments: Sequence[Comment], viewer: Actor) -> list[CommentOut]:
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
