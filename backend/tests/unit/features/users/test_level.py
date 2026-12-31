import pytest

from app.features.users.level import badge_level, level_for_xp


@pytest.mark.parametrize(
    ("xp", "level", "current", "needed"),
    [
        (0, 1, 0, 500),
        (499, 1, 499, 500),
        (500, 2, 0, 510),
        (1009, 2, 509, 510),
        (1010, 3, 0, 520),
        (2060, 5, 0, 540),
        (4865, 9, 582, 583),
        (4866, 10, 0, 594),
    ],
)
def test_経験値からレベルと進捗を求める(xp: int, level: int, current: int, needed: int) -> None:
    progress = level_for_xp(xp)
    assert (progress.level, progress.current_xp, progress.next_level_xp) == (level, current, needed)


@pytest.mark.parametrize(
    ("level", "badge"),
    [
        (1, 1),
        (9, 1),
        (10, 10),
        (19, 10),
        (99, 90),
        (100, 100),
        (149, 100),
        (150, 150),
        (499, 450),
        (500, 500),
        (999, 500),
    ],
)
def test_レベルからバッジの区切りを求める(level: int, badge: int) -> None:
    assert badge_level(level) == badge
