"""SNSログインの API。成功も失敗も画面へのリダイレクトで返す。"""

from datetime import datetime

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.features.auth.session import start_session
from app.features.oauth import service
from app.features.oauth.dependencies import get_oauth_http
from app.features.oauth.providers import PROVIDERS
from app.features.oauth.providers.base import Provider
from app.features.oauth.state_cookie import COOKIE_NAME, clear_state_cookie, set_state_cookie
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.errors import not_found
from app.lib.logging import log_error, log_warn

router = APIRouter(prefix="/api/auth", tags=["oauth"])

AFTER_LOGIN_PATH = "/episode"


def _provider(provider: str) -> Provider:
    found = PROVIDERS.get(provider)
    if found is None:
        raise not_found()
    return found


def _failure(provider: Provider, settings: Settings, reason: str) -> RedirectResponse:
    """理由は記録にだけ残す。SNS側が返した文言は画面にもURLにも流さない。"""
    log_warn("oauth.failed", provider=provider.name, reason=reason)
    response = RedirectResponse(
        f"{settings.app_origin}/login?error={provider.name}", status_code=302
    )
    clear_state_cookie(response, settings)
    return response


@router.get("/{provider}/redirect", include_in_schema=False)
def redirect_to_provider(
    found: Provider = Depends(_provider),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> RedirectResponse:
    try:
        authorize_url, state_token = service.begin(found, settings, now=now)
    except service.OAuthFailed as failure:
        return _failure(found, settings, failure.reason)
    response = RedirectResponse(authorize_url, status_code=302)
    set_state_cookie(response, settings, state_token)
    return response


@router.get("/{provider}/callback", include_in_schema=False)
def handle_callback(
    request: Request,
    found: Provider = Depends(_provider),
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
    http: httpx.Client = Depends(get_oauth_http),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> RedirectResponse:
    try:
        user = service.complete(
            db,
            found,
            code=code,
            state=state,
            denied=error is not None,
            state_token=request.cookies.get(COOKIE_NAME),
            http=http,
            settings=settings,
            now=now,
        )
    except service.OAuthFailed as failure:
        return _failure(found, settings, failure.reason)
    except Exception as error:  # noqa: BLE001 - ブラウザが直接開くURLなので JSON のエラーを見せない
        db.rollback()
        log_error("oauth.unexpected_failure", err=error, provider=found.name)
        return _failure(found, settings, "unexpected")
    response = RedirectResponse(f"{settings.app_origin}{AFTER_LOGIN_PATH}", status_code=302)
    clear_state_cookie(response, settings)
    # 旧サイトと同じく「ログイン状態を保持する」なしの扱いにする
    start_session(
        response,
        settings,
        user_id=user.id,
        session_version=user.session_version,
        remember=False,
        now=now,
    )
    return response
