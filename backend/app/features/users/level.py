"""経験値からレベルとバッジを求める（計算の決まりは PF-03、バッジは PF-04）。"""

from dataclasses import dataclass

FIRST_LEVEL_XP = 500
GROWTH_RATE_PERCENT = 102


@dataclass(frozen=True)
class LevelProgress:
    level: int
    current_xp: int
    next_level_xp: int


def level_for_xp(total_xp: int) -> LevelProgress:
    """レベル1から始め、必要経験値を満たすたびに次へ進む。必要経験値は毎回1.02倍（切り捨て）。"""
    level = 1
    remaining = total_xp
    needed = FIRST_LEVEL_XP
    while remaining >= needed:
        remaining -= needed
        level += 1
        needed = needed * GROWTH_RATE_PERCENT // 100
    return LevelProgress(level=level, current_xp=remaining, next_level_xp=needed)


def badge_level(level: int) -> int:
    """バッジ画像の区切り（1, 10, 20, …, 100, 150, …, 500）。"""
    if level < 10:
        return 1
    if level < 100:
        return level // 10 * 10
    if level < 500:
        return (level - 100) // 50 * 50 + 100
    return 500
