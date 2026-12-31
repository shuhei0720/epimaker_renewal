"""登録・ログイン・メール確認・パスワード再設定の手続き。"""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import lru_cache
from urllib.parse import quote

from sqlalchemy.orm import Session

from app.features.auth import repository
from app.features.auth.mails import password_reset_mail, verification_mail
from app.features.auth.password_rules import check_new_password
from app.features.auth.schemas import (
    LoginInput,
    RegisterInput,
    ResetPasswordInput,
    UpdatePasswordInput,
)
from app.features.users import service as users_service
from app.features.users.models import User
from app.lib import rate_limit
from app.lib.config import Settings
from app.lib.errors import AppError, field_error, forbidden, rate_limited
from app.lib.mail import Mailer, MailError
from app.lib.passwords import hash_password, verify_password
from app.lib.signed_tokens import issue_token, read_token

LOGIN_FAILED = "ログイン情報が存在しません。"
RESET_SENT = "パスワードリセットメールを送信しました。"
RESET_DONE = "パスワードをリセットしました。"
RESET_INVALID = "このリセットURLは無効です。"
VERIFY_INVALID = "この確認リンクは無効です。確認メールを再送してください。"
MAIL_FAILED = "メールを送信できませんでした。時間をおいて再度お試しください。"
NO_EMAIL = "メールアドレスが登録されていません。"
RESENT = "確認メールを再送しました。"
ALREADY_VERIFIED = "メールアドレスは確認済みです。"

VERIFY_PURPOSE = "verify_email"
VERIFY_TTL = timedelta(minutes=60)
RESET_TTL = timedelta(minutes=60)


@dataclass(frozen=True)
class Registration:
    user: User
    mail_sent: bool


def register(
    db: Session,
    data: RegisterInput,
    avatar: bytes | None,
    *,
    ip: str,
    mailer: Mailer,
    settings: Settings,
    now: datetime,
) -> Registration:
    check_new_password(data.password, data.password_confirmation)
    _limit(db, "register:ip", ip, limit=10, window=timedelta(hours=1), now=now)
    user = users_service.create_user(
        db,
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password, rounds=settings.bcrypt_rounds),
    )
    if avatar is not None:
        users_service.store_avatar(db, user, avatar)
    db.commit()
    try:
        _send_verification(user, mailer=mailer, settings=settings, now=now)
    except MailError:
        return Registration(user=user, mail_sent=False)
    return Registration(user=user, mail_sent=True)


def login(db: Session, data: LoginInput, *, ip: str, settings: Settings, now: datetime) -> User:
    """照合の前に回数を数える。上限を超えたら、正しいパスワードでも拒否する。"""
    pair = f"{data.email}|{ip}"
    by_ip = rate_limit.hit(
        db, action="login:ip", subject=ip, limit=30, window=timedelta(minutes=1), now=now
    )
    by_pair = rate_limit.hit(
        db, action="login:pair", subject=pair, limit=5, window=timedelta(minutes=1), now=now
    )
    for result in (by_pair, by_ip):
        if not result.allowed:
            raise rate_limited(
                f"ログイン試行の規定数に達しました。{result.retry_after}秒後に再度お試しください。",
                retry_after=result.retry_after,
            )

    user = users_service.find_by_email(db, data.email)
    # 会員がいない・パスワードが無い場合も同じ時間をかけ、応答時間から登録の有無を分からなくする
    password_hash = user.password_hash if user and user.password_hash else _dummy_hash(settings)
    matched = verify_password(data.password, password_hash)
    if user is None or user.password_hash is None or not matched:
        raise field_error("email", LOGIN_FAILED)

    rate_limit.reset(db, action="login:pair", subject=pair)
    users_service.grant_initial_admin_if_eligible(db, user, settings)
    db.commit()
    return user


def logout(db: Session, user: User) -> None:
    """ログアウトは、その会員のすべての端末に効かせる。"""
    users_service.bump_session_version(user)
    db.commit()


def resend_verification(
    db: Session, user: User, *, mailer: Mailer, settings: Settings, now: datetime
) -> bool:
    """確認メールを送り直す。すでに確認済みなら送らずに True を返す。"""
    if user.email is None:
        raise field_error("email", NO_EMAIL)
    if user.email_verified_at is not None:
        return True
    subject = str(user.id)
    _limit(db, "verify:minute", subject, limit=6, window=timedelta(minutes=1), now=now)
    _limit(db, "verify:day", subject, limit=20, window=timedelta(days=1), now=now)
    try:
        _send_verification(user, mailer=mailer, settings=settings, now=now)
    except MailError:
        raise AppError(502, MAIL_FAILED, code="mail_failed") from None
    return False


def verify_email(db: Session, user: User, token: str, *, settings: Settings, now: datetime) -> None:
    """リンクのトークンが、ログイン中の会員の今のメールアドレス宛てに出したものなら確認済みにする。"""
    claims = read_token(settings.signing_key, VERIFY_PURPOSE, token, now=now)
    if claims is None or claims.get("uid") != user.id:
        raise field_error("token", VERIFY_INVALID)
    # 同時に来たメールアドレスの変更と入れ違いにならないよう、行をロックした最新の値で確かめる
    user = users_service.lock(db, user)
    if claims.get("email") != user.email:
        raise field_error("token", VERIFY_INVALID)
    users_service.mark_email_verified(user, now=now)
    users_service.grant_initial_admin_if_eligible(db, user, settings)
    db.commit()


def forgot_password(
    db: Session, email: str, *, ip: str, mailer: Mailer, settings: Settings, now: datetime
) -> None:
    """会員の有無・送信の成否にかかわらず、呼び出し側は同じ応答を返す。"""
    pair = f"{email}|{ip}"
    _limit(db, "forgot:pair", pair, limit=1, window=timedelta(minutes=1), now=now)
    # アドレスごとの枠（下の20回/日）を、他人が使い切って本人の再設定を止められないようにする。
    # 1つの接続元が同じアドレスへ送れるのは1日5回まで。接続元の1時間の枠は戻るので、これが無いと
    # 2時間かければ1つの接続元で使い切れてしまう。ここで断った分は、アドレスの枠を減らさない
    _limit(db, "forgot:pair:day", pair, limit=5, window=timedelta(days=1), now=now)
    _limit(db, "forgot:ip", ip, limit=10, window=timedelta(hours=1), now=now)
    by_address = rate_limit.hit(
        db, action="forgot:email", subject=email, limit=20, window=timedelta(days=1), now=now
    )
    if not by_address.allowed:
        # 上限に達したことは応答で知らせず、メールだけ送らない
        return

    user = users_service.find_by_email(db, email)
    if user is None:
        return
    token = secrets.token_urlsafe(32)
    repository.purge_reset_tokens(db, older_than=now - timedelta(days=1))
    repository.save_reset_token(db, email=email, token_hash=_hash_token(token), now=now)
    db.commit()
    url = f"{settings.app_origin}/reset-password/{token}?email={quote(email, safe='')}"
    try:
        mailer.send(password_reset_mail(app_name=settings.app_name, to=email, url=url))
    except MailError:
        # 登録の有無を漏らさないため成功時と同じ応答にする（失敗は送信側で記録済み）
        return


def reset_password(
    db: Session, data: ResetPasswordInput, *, settings: Settings, now: datetime
) -> None:
    check_new_password(data.password, data.password_confirmation)
    stored = repository.get_reset_token(db, data.email)
    user = users_service.find_by_email(db, data.email)
    valid = (
        stored is not None
        and user is not None
        and hmac.compare_digest(stored.token_hash, _hash_token(data.token))
        and now < stored.created_at + RESET_TTL
    )
    if not valid or user is None:
        raise field_error("email", RESET_INVALID)
    # 同じリンクが同時に2回送られても、トークンを消せた側だけを成功にする
    if not repository.consume_reset_token(db, data.email, _hash_token(data.token)):
        raise field_error("email", RESET_INVALID)

    if user.email_verified_at is None:
        # 持ち主と確かめられていないアドレスに付いていたSNS連携は、他人のものかもしれないので外す
        users_service.clear_provider_ids(user)
    users_service.set_password(user, hash_password(data.password, rounds=settings.bcrypt_rounds))
    db.commit()


def update_password(
    db: Session, user: User, data: UpdatePasswordInput, *, settings: Settings, now: datetime
) -> None:
    if user.password_hash is None:
        raise forbidden()
    check_new_password(data.password, data.password_confirmation)
    verified_hash = user.password_hash
    users_service.verify_current_password(db, user, data.current_password, now=now)
    new_hash = hash_password(data.password, rounds=settings.bcrypt_rounds)
    # 照合している間に再設定が済んでいたら、照合したのは古いパスワードなので通さない
    # （締め出したはずの古いパスワードで、新しいパスワードを上書きさせない）
    user = users_service.lock(db, user)
    if user.password_hash != verified_hash:
        raise field_error("current_password", users_service.WRONG_PASSWORD)
    users_service.set_password(user, new_hash)
    db.commit()


def _send_verification(user: User, *, mailer: Mailer, settings: Settings, now: datetime) -> None:
    if user.email is None:
        return
    token = issue_token(
        settings.signing_key,
        VERIFY_PURPOSE,
        {"uid": user.id, "email": user.email},
        ttl=VERIFY_TTL,
        now=now,
    )
    url = f"{settings.app_origin}/verify-email/confirm?token={token}"
    mailer.send(verification_mail(app_name=settings.app_name, to=user.email, url=url))


def _limit(
    db: Session, action: str, subject: str, *, limit: int, window: timedelta, now: datetime
) -> None:
    result = rate_limit.hit(db, action=action, subject=subject, limit=limit, window=window, now=now)
    if not result.allowed:
        raise rate_limited(retry_after=result.retry_after)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@lru_cache
def _dummy_hash_for(rounds: int) -> str:
    return hash_password(secrets.token_urlsafe(16), rounds=rounds)


def _dummy_hash(settings: Settings) -> str:
    return _dummy_hash_for(settings.bcrypt_rounds)
