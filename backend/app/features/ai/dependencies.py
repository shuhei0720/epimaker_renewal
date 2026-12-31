"""AI生成の依存（テストでは通信の境界だけを差し替える）。"""

from fastapi import Depends

from app.features.ai.claude_client import ClaudeEpisodeGenerator, EpisodeGenerator
from app.lib.config import Settings, get_settings


def get_episode_generator(settings: Settings = Depends(get_settings)) -> EpisodeGenerator | None:
    """APIキーが未設定なら None（呼び出し側が 503 を返す）。"""
    if not settings.anthropic_api_key:
        return None
    return ClaudeEpisodeGenerator(settings)
