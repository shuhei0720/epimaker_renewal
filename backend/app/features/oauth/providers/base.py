"""各SNSに共通の型と、HTTPのやり取り。"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx

from app.features.oauth.matching import Profile
from app.lib.config import Settings
from app.lib.logging import log_warn

MAX_TOKEN_LENGTH = 16_384


class ProviderError(Exception):
    """SNS側とのやり取りに失敗した（通信・エラー応答・想定外の内容）。"""


@dataclass(frozen=True)
class AuthRequest:
    """認可画面へ送り出すときの値。"""

    redirect_uri: str
    state: str
    challenge: str
    nonce: str


@dataclass(frozen=True)
class CodeExchange:
    """戻ってきた認可コードをトークンに換えるときの値。"""

    redirect_uri: str
    code: str
    verifier: str
    nonce: str


class Provider(Protocol):
    name: str
    label: str

    def is_configured(self, settings: Settings) -> bool: ...
    def authorize_url(self, settings: Settings, request: AuthRequest) -> str: ...
    def fetch_profile(
        self, http: httpx.Client, settings: Settings, exchange: CodeExchange
    ) -> Profile: ...


def build_url(base: str, params: dict[str, str]) -> str:
    return f"{base}?{urlencode(params)}"


def pkce_params(request: AuthRequest) -> dict[str, str]:
    return {
        "state": request.state,
        "code_challenge": request.challenge,
        "code_challenge_method": "S256",
    }


def post_form(
    http: httpx.Client,
    url: str,
    data: dict[str, str],
    *,
    step: str,
    auth: tuple[str, str] | None = None,
) -> dict[str, Any]:
    return _read(lambda: http.post(url, data=data, auth=auth), step)


def get_json(
    http: httpx.Client, url: str, *, token: str, step: str, params: dict[str, str] | None = None
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"}
    return _read(lambda: http.get(url, headers=headers, params=params), step)


def require_text(payload: dict[str, Any], key: str, *, step: str, max_length: int = 255) -> str:
    """必須の値（会員のIDなど）を文字列で取り出す。無ければ失敗にする。"""
    value = payload.get(key)
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not value or len(value) > max_length:
        log_warn("oauth.unexpected_response", step=step, missing=key)
        raise ProviderError(step)
    return value


def require_token(payload: dict[str, Any], key: str, *, step: str) -> str:
    """トークンを取り出す（IDトークンは長いので、上限は大きめにする）。"""
    return require_text(payload, key, step=step, max_length=MAX_TOKEN_LENGTH)


def optional_text(payload: dict[str, Any], key: str) -> str | None:
    value = payload.get(key)
    return value if isinstance(value, str) else None


def _read(send: Callable[[], httpx.Response], step: str) -> dict[str, Any]:
    """応答の本文やトークンはログに残さない（段階と状態コードだけ）。"""
    try:
        response = send()
    except httpx.HTTPError as error:
        log_warn("oauth.request_failed", step=step, error=type(error).__name__)
        raise ProviderError(step) from error
    if response.status_code != 200:
        log_warn("oauth.request_rejected", step=step, status=response.status_code)
        raise ProviderError(step)
    try:
        payload = response.json()
    except ValueError as error:
        log_warn("oauth.unexpected_response", step=step)
        raise ProviderError(step) from error
    if not isinstance(payload, dict):
        log_warn("oauth.unexpected_response", step=step)
        raise ProviderError(step)
    return payload
