"""AI生成の手続き：回数を予約してから Claude を呼ぶ。"""

import random
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.features.ai import repository
from app.features.ai.claude_client import EpisodeGenerator, GenerationFailed
from app.features.ai.prompt import build_prompt
from app.features.ai.schemas import AiEpisodeInput
from app.lib.config import Settings
from app.lib.errors import AppError, rate_limited

FAILED = "エピソードの生成中にエラーが発生しました。"
LIMIT_REACHED = "本日のAI生成の上限に達しました。時間をおいてお試しください。"
MAX_BODY_LENGTH = 1000
WINDOW = timedelta(hours=24)
RETENTION = timedelta(days=30)
CLEANUP_PROBABILITY = 0.01


def generate(
    db: Session,
    user_id: int,
    data: AiEpisodeInput,
    *,
    generator: EpisodeGenerator | None,
    settings: Settings,
    now: datetime,
) -> str:
    if generator is None:
        raise AppError(503, FAILED, code="ai_unavailable")
    _reserve(db, user_id, settings=settings, now=now)
    try:
        text = generator.generate(build_prompt(data))
    except GenerationFailed:
        raise AppError(502, FAILED, code="ai_failed") from None
    return text[:MAX_BODY_LENGTH]


def _reserve(db: Session, user_id: int, *, settings: Settings, now: datetime) -> None:
    """上限の確認と記録を排他して行い、コミットしてから戻る。

    Claude を呼ぶ前にコミットするので、応答を待つ間はDB接続を持たない。
    失敗した呼び出しも費用がかかりうるため、1回として数えたままにする。
    """
    repository.lock_reservations(db)
    since = now - WINDOW
    over_user = repository.count_since(db, since, user_id=user_id) >= settings.ai_daily_limit
    over_site = repository.count_since(db, since) >= settings.ai_global_daily_limit
    if over_user or over_site:
        db.rollback()
        raise rate_limited(LIMIT_REACHED)
    repository.record(db, user_id=user_id, now=now)
    if random.random() < CLEANUP_PROBABILITY:  # noqa: S311 - 掃除の頻度を決めるだけ
        repository.purge_older_than(db, now - RETENTION)
    db.commit()
