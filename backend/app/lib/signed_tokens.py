"""用途と期限つきの署名トークン（セッション・メール確認・SNSログインの state）。"""

from datetime import datetime, timedelta
from typing import Any

import jwt

ALGORITHM = "HS256"


def issue_token(
    key: str, purpose: str, claims: dict[str, Any], *, ttl: timedelta, now: datetime
) -> str:
    payload = {**claims, "purpose": purpose, "iat": int(now.timestamp())}
    payload["exp"] = int((now + ttl).timestamp())
    return jwt.encode(payload, key, algorithm=ALGORITHM)


def read_token(key: str, purpose: str, token: str, *, now: datetime) -> dict[str, Any] | None:
    """署名・用途・期限を確かめて中身を返す。1つでも合わなければ None。"""
    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=[ALGORITHM],
            options={"verify_exp": False, "verify_iat": False, "require": ["exp", "purpose"]},
        )
    except jwt.InvalidTokenError:
        return None
    if payload.get("purpose") != purpose:
        return None
    if int(now.timestamp()) >= int(payload["exp"]):
        return None
    return payload
