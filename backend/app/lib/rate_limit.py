"""DB を使った回数制限。加算と判定を1つの SQL で行い、並列でもすり抜けない。"""

import hashlib
import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import DateTime, Integer, String, case, delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.lib.db import Base
from app.lib.errors import rate_limited

CLEANUP_PROBABILITY = 0.01


class RateLimit(Base):
    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    retry_after: int


def rate_limit_key(action: str, subject: str) -> str:
    """対象（メールアドレスやIP）を生のまま残さないようハッシュ化する。"""
    return hashlib.sha256(f"{action}\n{subject}".encode()).hexdigest()


def hit(
    db: Session, *, action: str, subject: str, limit: int, window: timedelta, now: datetime
) -> RateLimitResult:
    """1回分を数えて、上限以内かどうかを返す。

    失敗応答を返す場合でも回数を残すため、ここで直ちにコミットする。
    他の変更より前に呼ぶこと。
    """
    expires_at = now + window
    statement = insert(RateLimit).values(
        key=rate_limit_key(action, subject), count=1, expires_at=expires_at
    )
    expired = RateLimit.expires_at <= now
    statement = statement.on_conflict_do_update(
        index_elements=[RateLimit.key],
        set_={
            "count": case((expired, 1), else_=RateLimit.count + 1),
            "expires_at": case((expired, expires_at), else_=RateLimit.expires_at),
        },
    ).returning(RateLimit.count, RateLimit.expires_at)
    count, current_expiry = db.execute(statement).one()
    if random.random() < CLEANUP_PROBABILITY:  # noqa: S311 - 掃除の頻度を決めるだけ
        purge_expired(db, now=now)
    db.commit()
    retry_after = max(1, math.ceil((current_expiry - now).total_seconds()))
    return RateLimitResult(allowed=count <= limit, retry_after=retry_after)


def enforce(
    db: Session, *, action: str, subject: str, limit: int, window: timedelta, now: datetime
) -> None:
    """1回分を数え、上限を超えていたら 429 を送出する。

    `hit` と同じく、ここで直ちにコミットする。行のロックなど、他の変更より前に呼ぶこと。
    """
    result = hit(db, action=action, subject=subject, limit=limit, window=window, now=now)
    if not result.allowed:
        raise rate_limited(retry_after=result.retry_after)


def reset(db: Session, *, action: str, subject: str) -> None:
    db.execute(delete(RateLimit).where(RateLimit.key == rate_limit_key(action, subject)))


def purge_expired(db: Session, *, now: datetime) -> None:
    db.execute(delete(RateLimit).where(RateLimit.expires_at <= now))
