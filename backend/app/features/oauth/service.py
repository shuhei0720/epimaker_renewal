"""SNSログインの手続き：送り出し → 戻りの検証 → 会員の照合。"""

import hmac
import secrets
from collections.abc import Mapping
from datetime import datetime

import httpx
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.features.oauth import pkce
from app.features.oauth.matching import Action, Member, Profile, decide
from app.features.oauth.providers.base import AuthRequest, CodeExchange, Provider, ProviderError
from app.features.oauth.state_cookie import SavedState, issue_state, read_state
from app.features.users import service as users_service
from app.features.users.models import User
from app.lib.config import Settings
from app.lib.errors import AppError
from app.lib.logging import log_info, log_warn


class OAuthFailed(Exception):
    """SNSログインを完了できなかった。理由は記録用で、画面には出さない。"""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def configured_provider_names(providers: Mapping[str, Provider], settings: Settings) -> list[str]:
    """設定済みのSNSの名前。`begin` が認可画面へ送り出すかどうかと、同じ判定を使う。"""
    return [name for name, provider in providers.items() if provider.is_configured(settings)]


def callback_url(settings: Settings, provider: Provider) -> str:
    """戻り先は設定の APP_URL と固定のパスだけから作る（リクエストの値を使わない）。"""
    return f"{settings.app_origin}/api/auth/{provider.name}/callback"


def begin(
    provider: Provider, settings: Settings, *, next_path: str, now: datetime
) -> tuple[str, str]:
    """認可画面のURLと、Cookie に入れる値を返す。next_path は検証済みのサイト内のパス。"""
    if not provider.is_configured(settings):
        raise OAuthFailed("not_configured")
    saved = SavedState(
        provider=provider.name,
        state=secrets.token_urlsafe(32),
        verifier=pkce.new_verifier(),
        nonce=secrets.token_urlsafe(32),
        next_path=next_path,
    )
    request = AuthRequest(
        redirect_uri=callback_url(settings, provider),
        state=saved.state,
        challenge=pkce.challenge_for(saved.verifier),
        nonce=saved.nonce,
    )
    return provider.authorize_url(settings, request), issue_state(settings, saved, now=now)


def complete(
    db: Session,
    provider: Provider,
    *,
    code: str | None,
    state: str | None,
    denied: bool,
    state_token: str | None,
    http: httpx.Client,
    settings: Settings,
    now: datetime,
) -> User:
    """戻りを検証し、ログインさせる会員を返す。失敗は OAuthFailed。"""
    if not provider.is_configured(settings):
        raise OAuthFailed("not_configured")
    saved = read_state(settings, state_token, now=now)
    if saved is None:
        raise OAuthFailed("state_missing")
    same_state = hmac.compare_digest(saved.state.encode(), (state or "").encode())
    if saved.provider != provider.name or not same_state:
        raise OAuthFailed("state_mismatch")
    if denied or not code:
        raise OAuthFailed("denied")
    exchange = CodeExchange(
        redirect_uri=callback_url(settings, provider),
        code=code,
        verifier=saved.verifier,
        nonce=saved.nonce,
    )
    try:
        profile = provider.fetch_profile(http, settings, exchange)
    except ProviderError:
        raise OAuthFailed("provider_error") from None
    return sign_in(db, provider, profile, settings=settings, now=now)


def sign_in(
    db: Session, provider: Provider, profile: Profile, *, settings: Settings, now: datetime
) -> User:
    email = profile.verified_email
    by_subject = users_service.find_by_provider(db, provider.name, profile.subject)
    by_email = users_service.find_by_email(db, email) if email else None
    decision = decide(
        by_subject=_as_member(by_subject, provider), by_email=_as_member(by_email, provider)
    )
    try:
        if decision.action is Action.RELEASE_EMAIL_AND_CREATE and by_email is not None:
            # 読み込んだあとで相手のメール確認やアドレス変更が済んでいるかもしれない。
            # 行をロックした最新の値で判定し直す（確認を終えた会員からアドレスを外さない）
            by_email = users_service.lock(db, by_email)
            if by_email.email != email:
                by_email = None
            decision = decide(
                by_subject=_as_member(by_subject, provider),
                by_email=_as_member(by_email, provider),
            )
        if decision.action is Action.REJECT:
            raise OAuthFailed("already_linked_to_another")
        if decision.action is Action.LOGIN and by_subject is not None:
            user = by_subject
        elif decision.action is Action.LINK and by_email is not None:
            users_service.link_provider(by_email, provider.name, profile.subject)
            user = by_email
        else:
            if decision.action is Action.RELEASE_EMAIL_AND_CREATE and by_email is not None:
                users_service.release_email(by_email)
                db.flush()
                log_info("oauth.unverified_email_released", userId=by_email.id)
            user = users_service.create_user(
                db,
                name=profile.display_name(provider.label),
                email=email,
                password_hash=None,
                email_verified_at=now if email else None,
                provider=provider.name,
                subject=profile.subject,
            )
        users_service.grant_initial_admin_if_eligible(db, user, settings)
        db.commit()
    except (AppError, IntegrityError):
        # 同じ人の同時ログインなどで一意制約に当たった。やり直せば通るので失敗として戻す
        db.rollback()
        log_warn("oauth.conflict", provider=provider.name)
        raise OAuthFailed("conflict") from None
    log_info("oauth.signed_in", provider=provider.name, userId=user.id, how=decision.action.value)
    return user


def _as_member(user: User | None, provider: Provider) -> Member | None:
    if user is None:
        return None
    return Member(
        id=user.id,
        email_verified=user.email_verified_at is not None,
        provider_subject=users_service.provider_id_of(user, provider.name),
    )
