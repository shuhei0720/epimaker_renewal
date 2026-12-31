"""会員に関する入力と応答の形。"""

from dataclasses import dataclass
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, EmailStr, Field

from app.lib.text import TrimmedStr, blank_to_none, optional_text

Email = Annotated[EmailStr, BeforeValidator(blank_to_none), AfterValidator(str.lower)]
NameField = Annotated[TrimmedStr, Field(title="名前", min_length=1, max_length=255)]
EmailField = Annotated[Email, Field(title="メールアドレス", min_length=1, max_length=255)]
BioField = optional_text("自己紹介", max_length=1000)


class ProfileInput(BaseModel):
    name: NameField
    email: Annotated[Email | None, Field(title="メールアドレス", max_length=255)] = None
    bio: BioField = None
    current_password: Annotated[str | None, Field(title="現在のパスワード")] = None


class AdminUserInput(BaseModel):
    name: NameField
    email: Annotated[Email | None, Field(title="メールアドレス", max_length=255)] = None
    bio: BioField = None


class AccountOut(BaseModel):
    """本人（と管理者）にだけ返す会員情報。"""

    id: int
    name: str
    email: str | None
    avatar_url: str | None
    bio: str | None
    is_admin: bool
    is_activated: bool
    email_verified: bool
    has_password: bool
    can_change_email: bool


class ProfileOut(BaseModel):
    user: AccountOut
    email_changed: bool
    notice_sent: bool


@dataclass(frozen=True)
class UserSummary:
    """他の会員にも見せてよい最小限の情報（メールアドレスやSNSのIDは含めない）。"""

    id: int
    name: str
    avatar_url: str | None


class AuthorOut(BaseModel):
    id: int
    name: str
    avatar_url: str | None
    badge_level: int


class CommentAuthorOut(BaseModel):
    id: int
    name: str
    avatar_url: str | None


class UserPageOut(BaseModel):
    id: int
    name: str
    avatar_url: str | None
    bio: str | None
    level: int
    current_xp: int
    next_level_xp: int
    badge_level: int
    is_me: bool


class RoleOut(BaseModel):
    id: int
    name: str
    assigned: bool


class AdminUserOut(BaseModel):
    id: int
    name: str
    email: str | None
    avatar_url: str | None
    bio: str | None
    can_change_email: bool
    roles: list[RoleOut]


class AdminUpdateOut(BaseModel):
    user: AdminUserOut
    email_changed: bool
    notice_sent: bool


class AdminUserRow(BaseModel):
    id: int
    name: str
    email: str | None
    avatar_url: str | None
