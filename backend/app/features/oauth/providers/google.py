"""Google（OpenID Connect）。"""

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

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - URL
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
SCOPE = "openid profile email"


class GoogleProvider:
    name = "google"
    label = "Google"

    def is_configured(self, settings: Settings) -> bool:
        return bool(settings.google_client_id and settings.google_client_secret)

    def authorize_url(self, settings: Settings, request: AuthRequest) -> str:
        return build_url(
            AUTHORIZE_URL,
            {
                "response_type": "code",
                "client_id": settings.google_client_id,
                "redirect_uri": request.redirect_uri,
                "scope": SCOPE,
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
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "code_verifier": exchange.verifier,
            },
            step="google.token",
        )
        access_token = require_token(tokens, "access_token", step="google.token")
        info = get_json(http, USERINFO_URL, token=access_token, step="google.userinfo")
        return Profile(
            subject=require_text(info, "sub", step="google.userinfo"),
            name=optional_text(info, "name"),
            email=optional_text(info, "email"),
            email_verified=info.get("email_verified") is True,
        )
