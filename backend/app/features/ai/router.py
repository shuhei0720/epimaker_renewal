"""AI生成の API。"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.features.ai import service
from app.features.ai.claude_client import EpisodeGenerator
from app.features.ai.dependencies import get_episode_generator
from app.features.ai.schemas import AiEpisodeInput, AiEpisodeOut
from app.features.auth.dependencies import CurrentUser, require_activated
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.validation import parse_input

router = APIRouter(prefix="/api/ai", tags=["ai"])


@router.post("/episode", response_model=AiEpisodeOut)
def generate_episode(
    payload: Annotated[dict[str, Any], Body()],
    current: CurrentUser = Depends(require_activated),
    db: Session = Depends(get_db),
    generator: EpisodeGenerator | None = Depends(get_episode_generator),
    settings: Settings = Depends(get_settings),
    now: datetime = Depends(get_now),
) -> AiEpisodeOut:
    data = parse_input(AiEpisodeInput, payload)
    body = service.generate(
        db, current.user.id, data, generator=generator, settings=settings, now=now
    )
    return AiEpisodeOut(body=body)
