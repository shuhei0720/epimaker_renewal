"""SNSログインで、どの会員として扱うかの判断（D-08）。DB にも HTTP にも触れない。"""

from dataclasses import dataclass
from enum import Enum

from email_validator import EmailNotValidError, validate_email

MAX_NAME_LENGTH = 255
MAX_EMAIL_LENGTH = 255


@dataclass(frozen=True)
class Profile:
    """SNS側から受け取った本人の情報。"""

    subject: str
    name: str | None
    email: str | None
    email_verified: bool = False

    @property
    def verified_email(self) -> str | None:
        """SNS側が「本人のものと確認済み」と保証したメールアドレスだけを返す。"""
        if not self.email_verified or not self.email:
            return None
        try:
            normalized = validate_email(self.email.strip(), check_deliverability=False).normalized
        except EmailNotValidError:
            return None
        normalized = normalized.lower()
        return normalized if len(normalized) <= MAX_EMAIL_LENGTH else None

    def display_name(self, provider_label: str) -> str:
        name = (self.name or "").strip()[:MAX_NAME_LENGTH]
        return name or f"{provider_label}ユーザー"


@dataclass(frozen=True)
class Member:
    """照合の相手になる既存の会員。"""

    id: int
    email_verified: bool
    provider_subject: str | None  # この会員が持つ、同じプロバイダのID


class Action(Enum):
    LOGIN = "login"
    LINK = "link"
    REJECT = "reject"
    RELEASE_EMAIL_AND_CREATE = "release_email_and_create"
    CREATE = "create"


@dataclass(frozen=True)
class Decision:
    action: Action
    user_id: int | None = None


def decide(*, by_subject: Member | None, by_email: Member | None) -> Decision:
    """by_subject はSNS側のIDが一致した会員、by_email は確認済みメールアドレスが一致した会員。"""
    if by_subject is not None:
        return Decision(Action.LOGIN, by_subject.id)
    if by_email is None:
        return Decision(Action.CREATE)
    if not by_email.email_verified:
        # 相手はそのアドレスの持ち主だと確かめられていない。会員ごと引き継ぐと、
        # 先回りで登録した他人のパスワードや別のSNS連携が残るので、アドレスだけを外す
        return Decision(Action.RELEASE_EMAIL_AND_CREATE, by_email.id)
    if by_email.provider_subject is not None:
        return Decision(Action.REJECT)
    return Decision(Action.LINK, by_email.id)
