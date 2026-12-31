"""操作している会員（認可の判定に渡す最小限の情報）。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Actor:
    id: int
    is_admin: bool
