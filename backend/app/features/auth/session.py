"""ログイン状態（セッション Cookie）の発行と読み取り。"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from fastapi import Response

from app.lib.config import Settings
from app.lib.signed_tokens import issue_token, read_token

COOKIE_NAME = "epimaker_session"
PURPOSE = "session"
REMEMBER_TTL = timedelta(days=30)
DEFAULT_TTL = timedelta(hours=24)


@dataclass(frozen=True)
class SessionClaims:
    user_id: int
    session_version: int
    remember: bool


def issue_session_token(
    settings: Settings, *, user_id: int, session_version: int, remember: bool, now: datetime
) -> str:
    claims = {"uid": user_id, "sv": session_version, "rem": remember}
    ttl = REMEMBER_TTL if remember else DEFAULT_TTL
    return issue_token(settings.signing_key, PURPOSE, claims, ttl=ttl, now=now)


def read_session_token(settings: Settings, token: str, *, now: datetime) -> SessionClaims | None:
    claims = read_token(settings.signing_key, PURPOSE, token, now=now)
    if claims is None:
        return None
    try:
        return SessionClaims(
            user_id=int(claims["uid"]),
            session_version=int(claims["sv"]),
            remember=bool(claims.get("rem", False)),
        )
    except (KeyError, TypeError, ValueError):
        return None


def start_session(
    response: Response,
    settings: Settings,
    *,
    user_id: int,
    session_version: int,
    remember: bool,
    now: datetime,
) -> None:
    """「記憶」ありは30日残る Cookie、なしはブラウザを閉じるまでの Cookie を出す。"""
    token = issue_session_token(
        settings, user_id=user_id, session_version=session_version, remember=remember, now=now
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(REMEMBER_TTL.total_seconds()) if remember else None,
        httponly=True,
        samesite="lax",
        secure=settings.is_production,
        path="/",
    )


def end_session(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        COOKIE_NAME, httponly=True, samesite="lax", secure=settings.is_production, path="/"
    )
