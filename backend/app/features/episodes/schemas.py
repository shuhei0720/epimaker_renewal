"""エピソードの入力と応答の形。"""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.features.users.schemas import AuthorOut
from app.lib.pagination import Page
from app.lib.text import TrimmedStr, optional_text


class EpisodeInput(BaseModel):
    title: Annotated[TrimmedStr, Field(title="タイトル", min_length=1, max_length=200)]
    when_text: optional_text("いつ？", max_length=200) = None
    where_text: optional_text("どこで？", max_length=200) = None
    who_text: optional_text("だれが？", max_length=200) = None
    what_text: optional_text("なにを？", max_length=200) = None
    do_text: optional_text("どうした？", max_length=200) = None
    why_text: optional_text("なぜ？", max_length=200) = None
    how_text: optional_text("どのように？", max_length=200) = None
    point: optional_text("面白ポイント", max_length=200) = None
    beginning: optional_text("起", max_length=400) = None
    development: optional_text("承", max_length=400) = None
    turn: optional_text("転", max_length=400) = None
    conclusion: optional_text("結", max_length=400) = None
    body: Annotated[TrimmedStr, Field(title="エピソード", min_length=1, max_length=1000)]


class EpisodeCreateInput(EpisodeInput):
    is_public: bool = True


class VisibilityInput(BaseModel):
    is_public: bool


class EpisodeCard(BaseModel):
    id: int
    title: str
    body: str
    is_public: bool
    created_at: datetime
    author: AuthorOut | None
    like_count: int
    liked_by_me: bool
    comment_count: int
    rank: int | None = None


CardPage = Page[EpisodeCard]


class EpisodeDetail(EpisodeCard):
    when_text: str | None
    where_text: str | None
    who_text: str | None
    what_text: str | None
    do_text: str | None
    why_text: str | None
    how_text: str | None
    point: str | None
    beginning: str | None
    development: str | None
    turn: str | None
    conclusion: str | None
    can_edit: bool
    can_delete: bool
    can_toggle_visibility: bool
    can_share: bool


class LikeOut(BaseModel):
    like_count: int
    liked_by_me: bool
