"""Claude API との通信の境界。ここ以外から Claude を呼ばない。

SDK（anthropic）は読み込みに1秒ほどかかるので、ファイルの先頭では読み込まない。
AI生成を使わないアクセスまで、休止からの起動が遅くなるのを避ける。
"""

from typing import Protocol

from app.features.ai.prompt import SYSTEM_PROMPT
from app.lib.config import Settings
from app.lib.logging import log_error

MAX_TOKENS = 3000
TIMEOUT_SECONDS = 45.0
MAX_RETRIES = 1
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# 安全上の理由で断られたときに、サーバー側で別モデルへ切り替える機能に対応するモデル
FALLBACK_MODELS = frozenset(
    {
        "claude-fable-5-2",
        "claude-fable-5-1",
        "claude-opus-5-6",
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-sonnet-5-6",
        "claude-sonnet-5-5",
    }
)


class GenerationFailed(Exception):
    """生成できなかった（API のエラー・時間切れ・拒否・打ち切り・本文なし）。"""


class EpisodeGenerator(Protocol):
    def generate(self, prompt: str) -> str: ...


class ClaudeEpisodeGenerator:
    def __init__(
        self,
        settings: Settings,
        *,
        base_url: str | None = None,
        timeout: float = TIMEOUT_SECONDS,
        max_retries: int = MAX_RETRIES,
    ) -> None:
        import anthropic  # 使うときに読み込む（理由はファイルの先頭）

        self._model = settings.anthropic_model
        self._effort = settings.ai_effort
        self._api_error = anthropic.AnthropicError
        self._client = anthropic.Anthropic(
            api_key=settings.anthropic_api_key,
            base_url=base_url,
            timeout=timeout,
            max_retries=max_retries,
        )

    def generate(self, prompt: str) -> str:
        try:
            message = self._request(prompt)
        except self._api_error as error:
            log_error("ai.request_failed", err=error, model=self._model)
            raise GenerationFailed("api_error") from error

        if message.stop_reason in ("refusal", "max_tokens"):
            log_error("ai.unusable_response", reason=message.stop_reason, model=self._model)
            raise GenerationFailed(str(message.stop_reason))
        text = "".join(block.text for block in message.content if block.type == "text").strip()
        if not text:
            log_error("ai.unusable_response", reason="empty", model=self._model)
            raise GenerationFailed("empty")
        return text

    # 戻り値の型は書かない（SDK の応答型が通常版とベータ版で異なる）
    def _request(self, prompt: str):
        common = {
            "model": self._model,
            "max_tokens": MAX_TOKENS,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
            "output_config": {"effort": self._effort},
        }
        if self._model in FALLBACK_MODELS:
            return self._client.beta.messages.create(
                **common, betas=[FALLBACK_BETA], fallbacks="default"
            )
        return self._client.messages.create(**common)
