"""本人・管理者による会員情報の更新。メールアドレスを変えたときの後始末もここで行う。"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.users import policy, repository, service
from app.features.users.mails import email_changed_notice
from app.features.users.models import User
from app.features.users.schemas import AdminUserInput, ProfileInput
from app.lib import rate_limit
from app.lib.actor import Actor
from app.lib.config import Settings
from app.lib.errors import field_error
from app.lib.logging import log_info
from app.lib.mail import Mailer, MailError

EMAIL_LOCKED = "SNSログインの会員はメールアドレスを変更できません。"
EMAIL_CHANGES_PER_DAY = 5


@dataclass(frozen=True)
class ProfileUpdate:
    """更新の結果。通知メールを送れなかった場合も、応答で分かるようにする。"""

    email_changed: bool
    notice_sent: bool


def update_profile(
    db: Session,
    user: User,
    data: ProfileInput,
    avatar: bytes | None,
    *,
    mailer: Mailer,
    settings: Settings,
    now: datetime,
) -> ProfileUpdate:
    """本人によるアカウント更新。"""
    previous_email = user.email
    email_changed = data.email is not None and data.email != previous_email
    if email_changed:
        if not policy.can_change_email(password_hash=user.password_hash):
            raise field_error("email", EMAIL_LOCKED)
        verified_hash = user.password_hash
        service.verify_current_password(db, user, data.current_password, now=now)
        # 登録済みのアドレスを当てた回も数える（登録の有無を調べ続けられないようにする）
        rate_limit.enforce(
            db,
            action="email_change",
            subject=str(user.id),
            limit=EMAIL_CHANGES_PER_DAY,
            window=timedelta(days=1),
            now=now,
        )
        _ensure_email_is_free(db, data.email, except_user_id=user.id)
        user = service.lock_after_password_check(db, user, verified_hash)

    user.name = data.name
    user.bio = data.bio
    if avatar is not None:
        service.store_avatar(db, user, avatar)
    if email_changed:
        _change_email(db, user, data.email)
    _commit_unique(db)
    return _finish_update(mailer, settings, previous_email, email_changed=email_changed)


def admin_update(
    db: Session,
    actor: Actor,
    user_id: int,
    data: AdminUserInput,
    avatar: bytes | None,
    *,
    mailer: Mailer,
    settings: Settings,
) -> ProfileUpdate:
    """管理者による会員の更新。"""
    user = service.require_existing_user(db, user_id)
    previous_email = user.email
    email_changed = data.email is not None and data.email != previous_email
    if email_changed:
        if not policy.can_change_email(password_hash=user.password_hash):
            raise field_error("email", EMAIL_LOCKED)
        _ensure_email_is_free(db, data.email, except_user_id=user.id)

    user.name = data.name
    user.bio = data.bio
    if avatar is not None:
        service.store_avatar(db, user, avatar)
    if email_changed:
        _change_email(db, user, data.email)
    _commit_unique(db)
    log_info("admin.user_updated", userId=actor.id, targetUserId=user.id)
    return _finish_update(mailer, settings, previous_email, email_changed=email_changed)


def _ensure_email_is_free(db: Session, email: str | None, *, except_user_id: int) -> None:
    if email is None:
        return
    owner = repository.get_by_email(db, email)
    if owner is not None and owner.id != except_user_id:
        raise field_error("email", service.EMAIL_TAKEN)


def _change_email(db: Session, user: User, email: str | None) -> None:
    """メールアドレスを変えたら未確認に戻し、それまでのログイン状態を無効にする。

    行をロックして読み直してから書く。読み込み済みの古い値のまま書くと、同時に来た
    「確認の完了」と入れ違いになり、新しいアドレスが確認済みとして残ってしまう。
    """
    locked = service.lock(db, user)
    locked.email = email
    locked.email_verified_at = None
    service.bump_session_version(locked)


def _commit_unique(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise field_error("email", service.EMAIL_TAKEN) from None


def _finish_update(
    mailer: Mailer, settings: Settings, previous_email: str | None, *, email_changed: bool
) -> ProfileUpdate:
    """変更前のアドレスへ通知する。送れなくても変更は成立させ、結果を応答で伝える。"""
    if not email_changed or not previous_email:
        return ProfileUpdate(email_changed=email_changed, notice_sent=True)
    try:
        mailer.send(email_changed_notice(app_name=settings.app_name, to=previous_email))
    except MailError:
        return ProfileUpdate(email_changed=True, notice_sent=False)
    return ProfileUpdate(email_changed=True, notice_sent=True)
