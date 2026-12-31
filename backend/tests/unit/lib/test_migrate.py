import pytest

from app.lib.migrate import MigrationGate


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class Applier:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0

    def __call__(self) -> None:
        self.calls += 1
        if self.calls <= self.failures:
            raise RuntimeError("database is not reachable")


def test_適用に成功したら準備完了になり2回目は適用しない() -> None:
    applier = Applier(failures=0)
    gate = MigrationGate(applier, clock=Clock())
    assert gate.ensure_ready() is True
    assert gate.ensure_ready() is True
    assert applier.calls == 1


def test_適用に失敗したら準備未了のまま() -> None:
    gate = MigrationGate(Applier(failures=1), clock=Clock())
    assert gate.ensure_ready() is False


def test_失敗から15秒未満は再試行しない() -> None:
    applier = Applier(failures=1)
    clock = Clock()
    gate = MigrationGate(applier, clock=clock)
    gate.ensure_ready()
    clock.now += 14.9
    assert gate.ensure_ready() is False
    assert applier.calls == 1


def test_失敗から15秒たてば再試行し成功すれば準備完了になる() -> None:
    applier = Applier(failures=1)
    clock = Clock()
    gate = MigrationGate(applier, clock=clock)
    gate.ensure_ready()
    clock.now += 15.0
    assert gate.ensure_ready() is True
    assert applier.calls == 2


def test_失敗までに時間がかかっても_失敗した時点から15秒あける() -> None:
    """ロック待ちで20秒かかって失敗した直後に、次のリクエストがまた20秒待たないこと。"""
    clock = Clock()
    calls = 0

    def slow_failure() -> None:
        nonlocal calls
        calls += 1
        clock.now += 20.0
        raise RuntimeError("lock timeout")

    gate = MigrationGate(slow_failure, clock=clock)
    gate.ensure_ready()
    clock.now += 14.9
    assert gate.ensure_ready() is False
    assert calls == 1


def test_自動適用しない設定なら何もせず準備完了とみなす() -> None:
    applier = Applier(failures=0)
    gate = MigrationGate(applier, clock=Clock(), enabled=False)
    assert gate.ensure_ready() is True
    assert applier.calls == 0


@pytest.mark.parametrize(
    ("vercel_env", "auto_migrate", "expected"),
    [
        ("production", True, True),
        ("", True, True),
        ("preview", True, False),
        ("production", False, False),
    ],
)
def test_自動適用するのは設定が有効でプレビューでないときだけ(
    vercel_env: str, auto_migrate: bool, expected: bool
) -> None:
    from app.lib.migrate import should_auto_migrate

    assert should_auto_migrate(vercel_env=vercel_env, auto_migrate=auto_migrate) is expected


def test_DBの版が最新なら何もしない() -> None:
    from app.lib.migrate import decide_migration

    assert decide_migration(current="b", head="b", known={"a", "b"}) == "none"


def test_DBの版が古ければ適用する() -> None:
    from app.lib.migrate import decide_migration

    assert decide_migration(current="a", head="b", known={"a", "b"}) == "upgrade"


def test_空のDBなら適用する() -> None:
    from app.lib.migrate import decide_migration

    assert decide_migration(current=None, head="b", known={"a", "b"}) == "upgrade"


def test_コードの知らない版なら適用しない() -> None:
    from app.lib.migrate import decide_migration

    assert decide_migration(current="z", head="b", known={"a", "b"}) == "skip_newer_database"
