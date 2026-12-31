"""現在時刻。テストで差し替えられるよう依存として渡す。"""

from datetime import UTC, datetime


def get_now() -> datetime:
    return datetime.now(UTC)
