"""LINE ログイン v2.1。メールアドレスは求めない（確認済みかどうかを LINE が保証しないため）。"""

import httpx

from app.features.oauth.matching import Profile
from app.features.oauth.providers.base import (
    AuthRequest,
    CodeExchange,
    build_url,
    optional_text,
    pkce_params,
    post_form,
    require_text,
    require_token,
)
from app.lib.config import Settings

AUTHORIZE_URL = "https://access.line.me/oauth2/v2.1/authorize"
TOKEN_URL = "https://api.line.me/oauth2/v2.1/token"  # noqa: S105 - URL
VERIFY_URL = "https://api.line.me/oauth2/v2.1/verify"
SCOPE = "profile openid"


class LineProvider:
    name = "line"
    label = "LINE"

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.line_client_id and settings.line_client_secret)

    def authorize_url(self, settings: Settings, request: AuthRequest) -> str:
        return build_url(
            AUTHORIZE_URL,
            {
                "response_type": "code",
                "client_id": settings.line_client_id,
                "redirect_uri": request.redirect_uri,
                "scope": SCOPE,
                "nonce": request.nonce,
                **pkce_params(request),
            },
        )

    def fetch_profile(
        self, http: httpx.Client, settings: Settings, exchange: CodeExchange
    ) -> Profile:
        tokens = post_form(
            http,
            TOKEN_URL,
            {
                "grant_type": "authorization_code",
                "code": exchange.code,
                "redirect_uri": exchange.redirect_uri,
                "client_id": settings.line_client_id,
                "client_secret": settings.line_client_secret,
                "code_verifier": exchange.verifier,
            },
            step="line.token",
        )
        id_token = require_token(tokens, "id_token", step="line.token")
        # IDトークンの署名・宛先・期限・nonce は LINE の検証 API に確かめてもらう
        claims = post_form(
            http,
            VERIFY_URL,
            {"id_token": id_token, "client_id": settings.line_client_id, "nonce": exchange.nonce},
            step="line.verify",
        )
        return Profile(
            subject=require_text(claims, "sub", step="line.verify"),
            name=optional_text(claims, "name"),
            email=None,
        )
