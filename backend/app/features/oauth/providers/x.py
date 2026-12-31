"""X（OAuth 2.0 + PKCE）。"""

import httpx

from app.features.oauth.matching import Profile
from app.features.oauth.providers.base import (
    AuthRequest,
    CodeExchange,
    build_url,
    get_json,
    optional_text,
    pkce_params,
    post_form,
    require_text,
    require_token,
)
from app.lib.config import Settings

AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"  # noqa: S105 - URL
ME_URL = "https://api.x.com/2/users/me"


class XProvider:
    name = "x"
    label = "X"

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.x_client_id and settings.x_client_secret)

    def authorize_url(self, settings: Settings, request: AuthRequest) -> str:
        return build_url(
            AUTHORIZE_URL,
            {
                "response_type": "code",
                "client_id": settings.x_client_id,
                "redirect_uri": request.redirect_uri,
                "scope": settings.x_scopes,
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
                "code_verifier": exchange.verifier,
            },
            step="x.token",
            auth=(settings.x_client_id, settings.x_client_secret),
        )
        access_token = require_token(tokens, "access_token", step="x.token")
        payload = get_json(
            http,
            ME_URL,
            token=access_token,
            step="x.me",
            params={"user.fields": "confirmed_email"},
        )
        data = payload.get("data")
        if not isinstance(data, dict):
            data = {}
        # confirmed_email は、X が確認を済ませたアドレスだけを返す（権限 users.email が要る）
        email = optional_text(data, "confirmed_email")
        return Profile(
            subject=require_text(data, "id", step="x.me"),
            name=optional_text(data, "name") or optional_text(data, "username"),
            email=email,
            email_verified=email is not None,
        )
