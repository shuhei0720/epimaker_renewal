"""コメントの入力と応答の形。"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.features.users.schemas import CommentAuthorOut
from app.lib.text import TrimmedStr


class CommentInput(BaseModel):
    body: Annotated[TrimmedStr, Field(title="コメント", min_length=1, max_length=1000)]


class CommentOut(BaseModel):
    id: int
    body: str
    created_at: datetime
    author: CommentAuthorOut | None
    can_delete: bool
