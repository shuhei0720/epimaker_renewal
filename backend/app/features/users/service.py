"""会員の作成・削除・ロールと、パスワードやログイン状態の操作。他の機能が会員を扱うときの窓口でもある。

本人・管理者による会員情報の更新は profile_update.py にある。
"""

from collections.abc import Sequence
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.users import policy, repository
from app.features.users.avatar import InvalidAvatar, normalize_avatar
from app.features.users.models import ADMIN_ROLE, USER_ROLE, User
from app.features.users.schemas import (
    AccountOut,
    AdminUserOut,
    AdminUserRow,
    RoleOut,
    UserSummary,
)
from app.lib import rate_limit
from app.lib.actor import Actor
from app.lib.config import Settings
from app.lib.errors import AppError, field_error, not_found
from app.lib.logging import log_info
from app.lib.pagination import Page, page_window
from app.lib.passwords import verify_password

EMAIL_TAKEN = "メールアドレスの値は既に存在しています。"
WRONG_PASSWORD = "パスワードが正しくありません。"  # noqa: S105 - 画面に出す文言
INVALID_AVATAR = "プロフィール画像には画像ファイルを指定してください。"
ADMIN_USERS_PER_PAGE = 50
CURRENT_PASSWORD_ATTEMPTS_PER_MINUTE = 5


def avatar_url(user: User) -> str | None:
    if user.avatar_version <= 0:
        return None
    return f"/api/users/{user.id}/avatar?v={user.avatar_version}"


def provider_ids(user: User) -> tuple[str | None, ...]:
    return (user.google_id, user.line_id, user.x_id)


def is_activated(user: User) -> bool:
    return policy.is_activated(
        email_verified_at=user.email_verified_at, provider_ids=provider_ids(user)
    )


def to_account(user: User, *, is_admin: bool) -> AccountOut:
    return AccountOut(
        id=user.id,
        name=user.name,
        email=user.email,
        avatar_url=avatar_url(user),
        bio=user.bio,
        is_admin=is_admin,
        is_activated=is_activated(user),
        email_verified=user.email_verified_at is not None,
        has_password=not policy.is_sns_only(password_hash=user.password_hash),
        can_change_email=policy.can_change_email(password_hash=user.password_hash),
    )


def get_user(db: Session, user_id: int) -> User | None:
    return repository.get(db, user_id)


def require_existing_user(db: Session, user_id: int) -> User:
    """会員を返す。いなければ 404 にする。"""
    user = repository.get(db, user_id)
    if user is None:
        raise not_found()
    return user


def find_by_email(db: Session, email: str) -> User | None:
    return repository.get_by_email(db, email)


def find_by_provider(db: Session, provider: str, subject: str) -> User | None:
    return repository.get_by_provider(db, provider, subject)


def is_admin(db: Session, user_id: int) -> bool:
    return ADMIN_ROLE in repository.role_names(db, user_id)


def get_summaries(db: Session, user_ids: Sequence[int]) -> dict[int, UserSummary]:
    """複数の会員の公開してよい情報を、1回のクエリでまとめて返す。"""
    users = repository.get_many(db, sorted(set(user_ids)))
    return {
        user.id: UserSummary(id=user.id, name=user.name, avatar_url=avatar_url(user))
        for user in users
    }


def create_user(
    db: Session,
    *,
    name: str,
    email: str | None,
    password_hash: str | None,
    email_verified_at: datetime | None = None,
    provider: str | None = None,
    subject: str | None = None,
) -> User:
    """会員を作り、一般ロールを付ける。メールアドレスの重複は 422 にする。"""
    if email is not None and repository.get_by_email(db, email) is not None:
        raise field_error("email", EMAIL_TAKEN)
    user = User(
        name=name,
        email=email,
        password_hash=password_hash,
        email_verified_at=email_verified_at,
    )
    if provider is not None:
        setattr(user, f"{provider}_id", subject)
    try:
        with db.begin_nested():
            db.add(user)
            db.flush()
    except IntegrityError:
        raise field_error("email", EMAIL_TAKEN) from None
    role = repository.get_role_by_name(db, USER_ROLE)
    if role is not None:
        repository.add_role(db, user_id=user.id, role_id=role.id)
    return user


def store_avatar(db: Session, user: User, data: bytes) -> None:
    try:
        normalized = normalize_avatar(data)
    except InvalidAvatar:
        raise field_error("avatar", INVALID_AVATAR) from None
    repository.save_avatar(db, user_id=user.id, data=normalized)
    user.avatar_version += 1


def read_avatar(db: Session, user_id: int) -> bytes | None:
    return repository.get_avatar(db, user_id)


def verify_current_password(
    db: Session, user: User, password: str | None, *, now: datetime
) -> None:
    """現在のパスワードを確かめる。総当たりを防ぐため、試行のたびに回数を数える。"""
    rate_limit.enforce(
        db,
        action="current_password",
        subject=str(user.id),
        limit=CURRENT_PASSWORD_ATTEMPTS_PER_MINUTE,
        window=timedelta(minutes=1),
        now=now,
    )
    if not password or not verify_password(password, user.password_hash):
        raise field_error("current_password", WRONG_PASSWORD)
    rate_limit.reset(db, action="current_password", subject=str(user.id))


def lock(db: Session, user: User) -> User:
    """会員の行をロックして最新の状態にする（確認してから書く処理の前に呼ぶ）。"""
    locked = repository.get_for_update(db, user.id)
    if locked is None:
        raise not_found()
    return locked


def lock_after_password_check(db: Session, user: User, verified_hash: str | None) -> User:
    """現在のパスワードを照合したあと、書き込む直前に呼ぶ。

    照合している間に再設定が済んでいたら、照合したのは古いパスワードなので通さない
    （締め出したはずの古いパスワードで、パスワードやメールアドレスを書き換えさせない）。
    途中でコミットするとロックが外れるので、回数を数える処理などはこの前に済ませておく。
    """
    locked = lock(db, user)
    if locked.password_hash != verified_hash:
        raise field_error("current_password", WRONG_PASSWORD)
    return locked


def mark_email_verified(user: User, *, now: datetime) -> None:
    if user.email_verified_at is None:
        user.email_verified_at = now


def set_password(user: User, password_hash: str) -> None:
    """パスワードを変えたら、それまでのログイン状態はすべて無効にする。"""
    user.password_hash = password_hash
    bump_session_version(user)


def bump_session_version(user: User) -> None:
    """DB側で加算する（読んだ値に足すと、同時に来た失効の片方が失われる）。"""
    user.session_version = User.session_version + 1


def clear_provider_ids(user: User) -> None:
    user.google_id = None
    user.line_id = None
    user.x_id = None


def release_email(user: User) -> None:
    """未確認のまま登録されていたメールアドレスを外す（持ち主であると確かめられていないため）。"""
    user.email = None
    user.email_verified_at = None


def link_provider(user: User, provider: str, subject: str) -> None:
    setattr(user, f"{provider}_id", subject)


def provider_id_of(user: User, provider: str) -> str | None:
    return getattr(user, f"{provider}_id")


def grant_initial_admin_if_eligible(db: Session, user: User, settings: Settings) -> None:
    """設定されたアドレスの持ち主であると確かめられた会員を、最初の管理者にする。"""
    target = settings.initial_admin_email.strip().lower()
    if not target or user.email != target or user.email_verified_at is None:
        return
    if repository.count_admins(db) > 0:
        return
    role = repository.get_role_by_name(db, ADMIN_ROLE)
    if role is None:
        return
    repository.add_role(db, user_id=user.id, role_id=role.id)
    log_info("users.initial_admin_granted", userId=user.id)


def list_users(db: Session, *, page: int) -> Page[AdminUserRow]:
    offset, limit = page_window(page=page, per_page=ADMIN_USERS_PER_PAGE)
    users, total = repository.list_page(db, offset=offset, limit=limit)
    rows = [
        AdminUserRow(id=user.id, name=user.name, email=user.email, avatar_url=avatar_url(user))
        for user in users
    ]
    return Page(items=rows, page=page, per_page=ADMIN_USERS_PER_PAGE, total=total)


def admin_view(db: Session, user_id: int) -> AdminUserOut:
    user = require_existing_user(db, user_id)
    assigned = set(repository.role_names(db, user.id))
    roles = [
        RoleOut(id=role.id, name=role.name, assigned=role.name in assigned)
        for role in repository.all_roles(db)
    ]
    return AdminUserOut(
        id=user.id,
        name=user.name,
        email=user.email,
        avatar_url=avatar_url(user),
        bio=user.bio,
        can_change_email=policy.can_change_email(password_hash=user.password_hash),
        roles=roles,
    )


def delete_user(db: Session, actor: Actor, user_id: int) -> None:
    user = require_existing_user(db, user_id)
    if not policy.can_delete_user(actor_id=actor.id, target_id=user.id):
        raise AppError(422, "自分自身は削除できません。", code="cannot_delete_self")
    db.delete(user)
    db.commit()
    log_info("admin.user_deleted", userId=actor.id, targetUserId=user_id)


def attach_role(db: Session, actor: Actor, user_id: int, role_id: int) -> None:
    user = require_existing_user(db, user_id)
    role = repository.get_role(db, role_id)
    if role is None:
        raise not_found()
    repository.add_role(db, user_id=user.id, role_id=role.id)
    db.commit()
    log_info("admin.role_attached", userId=actor.id, targetUserId=user.id, role=role.name)


def detach_role(db: Session, actor: Actor, user_id: int, role_id: int) -> None:
    user = require_existing_user(db, user_id)
    role = repository.get_role(db, role_id)
    if role is None:
        raise not_found()
    if not policy.can_remove_role(actor_id=actor.id, target_id=user.id, role_name=role.name):
        raise AppError(422, "自分の管理者ロールは削除できません。", code="cannot_demote_self")
    repository.remove_role(db, user_id=user.id, role_id=role.id)
    db.commit()
    log_info("admin.role_detached", userId=actor.id, targetUserId=user.id, role=role.name)
