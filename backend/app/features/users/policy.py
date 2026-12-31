"""会員に関する判定（副作用のない関数だけを置く）。"""

from datetime import datetime

from app.features.users.models import ADMIN_ROLE


def is_activated(
    *, email_verified_at: datetime | None, provider_ids: tuple[str | None, ...]
) -> bool:
    """会員機能を使い始められるか：メール確認済み、または SNS と連携済み。"""
    return email_verified_at is not None or any(provider_ids)


def is_sns_only(*, password_hash: str | None) -> bool:
    return password_hash is None


def can_change_email(*, password_hash: str | None) -> bool:
    return not is_sns_only(password_hash=password_hash)


def can_delete_user(*, actor_id: int, target_id: int) -> bool:
    return actor_id != target_id


def can_remove_role(*, actor_id: int, target_id: int, role_name: str) -> bool:
    return not (actor_id == target_id and role_name == ADMIN_ROLE)
