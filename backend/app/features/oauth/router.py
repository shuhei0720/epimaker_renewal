"""SNSログインの API。成功も失敗も画面へのリダイレクトで返す。"""

from datetime import datetime
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.features.auth.session import start_session
from app.features.oauth import service
from app.features.oauth.dependencies import get_oauth_http
from app.features.oauth.next_path import HOME_PATH, safe_next_path
from app.features.oauth.providers import PROVIDERS
from app.features.oauth.providers.base import Provider
from app.features.oauth.schemas import ProvidersOut
from app.features.oauth.state_cookie import (
    COOKIE_NAME,
    clear_state_cookie,
    read_state,
    set_state_cookie,
)
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.errors import not_found
from app.lib.logging import log_error, log_warn

router = APIRouter(prefix="/api/auth", tags=["oauth"])


def _provider(provider: str) -> Provider:
    found = PROVIDERS.get(provider)
    if found is None:
        raise not_found()
    return found


def _failure(
    provider: Provider, settings: Settings, reason: str, next_path: str = HOME_PATH
) -> RedirectResponse:
    """理由は記録にだけ残す。SNS側が返した文言は画面にもURLにも流さない。

    開こうとしていたページは持ち帰る（ログインし直したときに、そのページへ戻れるように）。
    """
    log_warn("oauth.failed", provider=provider.name, reason=reason)
    query = {"error": provider.name}
    if next_path != HOME_PATH:
        query["next"] = next_path
    response = RedirectResponse(f"{settings.app_origin}/login?{urlencode(query)}", status_code=302)
    clear_state_cookie(response, settings)
    return response


def _saved_next_path(
    request: Request, provider: Provider, settings: Settings, now: datetime
) -> str:
    """認可画面へ送り出すときに Cookie へ預けた行き先。このSNSで始めたものでなければ使わない。"""
    saved = read_state(settings, request.cookies.get(COOKIE_NAME), now=now)
    if saved is None or saved.provider != provider.name:
        return HOME_PATH
    return saved.next_path


@router.get("/providers", response_model=ProvidersOut)
def list_providers(settings: Settings = Depends(get_settings)) -> ProvidersOut:
    """設定済みのSNS。画面は、ここにあるSNSのボタンだけを出す（設定の無いSNSは押しても必ず失敗するため）。

    返すのは名前だけ。クライアントIDなどの設定値は返さない。
    """
    return ProvidersOut(providers=service.configured_provider_names(PROVIDERS, settings))


@router.get("/{provider}/redirect", include_in_schema=False)
def redirect_to_provider(
    found: Provider = Depends(_provider),
    requested_next: str | None = Query(default=None, alias="next"),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> RedirectResponse:
    # ログイン後に開くページ（AUTH-08）。サイト内のパスでなければ「みんなの投稿」にする
    next_path = safe_next_path(requested_next)
    try:
        authorize_url, state_token = service.begin(found, settings, next_path=next_path, now=now)
    except service.OAuthFailed as failure:
        return _failure(found, settings, failure.reason, next_path)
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
    next_path = _saved_next_path(request, found, settings, now)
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
        return _failure(found, settings, failure.reason, next_path)
    except Exception as error:  # noqa: BLE001 - ブラウザが直接開くURLなので JSON のエラーを見せない
        db.rollback()
        log_error("oauth.unexpected_failure", err=error, provider=found.name)
        return _failure(found, settings, "unexpected", next_path)
    response = RedirectResponse(f"{settings.app_origin}{next_path}", status_code=302)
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
