"""認可画面へ送り出してから戻るまでの値を、署名付きの Cookie で持つ。"""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from fastapi import Response

from app.features.oauth.next_path import HOME_PATH, safe_next_path
from app.lib.config import Settings
from app.lib.signed_tokens import issue_token, read_token

COOKIE_NAME = "epimaker_oauth"
COOKIE_PATH = "/api/auth"
PURPOSE = "oauth_state"
TTL = timedelta(minutes=10)


@dataclass(frozen=True)
class SavedState:
    provider: str
    state: str
    verifier: str
    nonce: str
    # ログインに成功したあとで開くページ（サイト内のパス）
    next_path: str = HOME_PATH


def issue_state(settings: Settings, saved: SavedState, *, now: datetime) -> str:
    return issue_token(settings.signing_key, PURPOSE, asdict(saved), ttl=TTL, now=now)


def read_state(settings: Settings, token: str | None, *, now: datetime) -> SavedState | None:
    if not token:
        return None
    claims = read_token(settings.signing_key, PURPOSE, token, now=now)
    if claims is None:
        return None
    try:
        return SavedState(
            provider=str(claims["provider"]),
            state=str(claims["state"]),
            verifier=str(claims["verifier"]),
            nonce=str(claims["nonce"]),
            # 署名があるので改ざんはされないが、開く直前にもう一度確かめる
            next_path=safe_next_path(_text_or_none(claims.get("next_path"))),
        )
    except KeyError:
        return None


def _text_or_none(value: object) -> str | None:
    return value if isinstance(value, str) else None


def set_state_cookie(response: Response, settings: Settings, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        path=COOKIE_PATH,
    )


def clear_state_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        COOKIE_NAME, httponly=True, samesite="lax", secure=settings.is_production, path=COOKIE_PATH
    )
