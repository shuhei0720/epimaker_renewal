"""ai_generations テーブルへのクエリ。"""

from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.features.ai.models import AiGeneration

RESERVATION_LOCK_KEY = 728_190_452


def lock_reservations(db: Session) -> None:
    """回数の確認と記録を直列にする（トランザクションが終わると解放される）。"""
    db.execute(select(func.pg_advisory_xact_lock(RESERVATION_LOCK_KEY)))


def count_since(db: Session, since: datetime, *, user_id: int | None = None) -> int:
    statement = (
        select(func.count()).select_from(AiGeneration).where(AiGeneration.created_at > since)
    )
    if user_id is not None:
        statement = statement.where(AiGeneration.user_id == user_id)
    return db.scalar(statement) or 0


def record(db: Session, *, user_id: int, now: datetime) -> None:
    db.add(AiGeneration(user_id=user_id, created_at=now))


def purge_older_than(db: Session, cutoff: datetime) -> None:
    db.execute(delete(AiGeneration).where(AiGeneration.created_at < cutoff))
