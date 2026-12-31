"""テストで使う固定の現在時刻。単体テストからも読めるよう、ここでは環境変数もDBも触らない。"""

from datetime import UTC, datetime

NOW = datetime(2026, 6, 1, 3, 0, 0, tzinfo=UTC)
