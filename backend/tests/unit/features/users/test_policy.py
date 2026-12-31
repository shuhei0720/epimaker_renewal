from datetime import UTC, datetime

from app.features.users.policy import (
    can_change_email,
    can_delete_user,
    can_remove_role,
    is_activated,
    is_sns_only,
)

VERIFIED = datetime(2026, 1, 1, tzinfo=UTC)


def test_メール確認済みなら利用開始済み() -> None:
    assert is_activated(email_verified_at=VERIFIED, provider_ids=(None, None, None)) is True


def test_SNSのIDを1つでも持てば利用開始済み() -> None:
    assert is_activated(email_verified_at=None, provider_ids=(None, "line-1", None)) is True


def test_どちらも無ければ利用開始前() -> None:
    assert is_activated(email_verified_at=None, provider_ids=(None, None, None)) is False


def test_パスワードを持たない会員はSNSだけの会員() -> None:
    assert is_sns_only(password_hash=None) is True
    assert is_sns_only(password_hash="$2b$...") is False


def test_メールアドレスを変更できるのはパスワードを持つ会員だけ() -> None:
    assert can_change_email(password_hash="$2b$...") is True
    assert can_change_email(password_hash=None) is False


def test_管理者は自分自身を削除できない() -> None:
    assert can_delete_user(actor_id=1, target_id=1) is False
    assert can_delete_user(actor_id=1, target_id=2) is True


def test_管理者は自分のadminロールを外せない() -> None:
    assert can_remove_role(actor_id=1, target_id=1, role_name="admin") is False


def test_自分のadmin以外のロールと他人のロールは外せる() -> None:
    assert can_remove_role(actor_id=1, target_id=1, role_name="user") is True
    assert can_remove_role(actor_id=1, target_id=2, role_name="admin") is True
