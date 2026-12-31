"""マイグレーションの適用と、失敗時に再試行するかどうかの判断。"""

import threading
import time
from collections.abc import Callable
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, create_engine, func, select, text
from sqlalchemy.pool import NullPool

from app.lib.logging import log_error, log_info, log_warn

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "migrations"
ADVISORY_LOCK_KEY = 728_190_451
RETRY_AFTER_SECONDS = 15.0


def should_auto_migrate(*, vercel_env: str, auto_migrate: bool) -> bool:
    """プレビュー環境からは適用しない（本番DBを誤って変えないため）。"""
    return auto_migrate and vercel_env != "preview"


def decide_migration(*, current: str | None, head: str | None, known: set[str]) -> str:
    """DBの版から、適用するかどうかを決める。

    コードの知らない版は「より新しいコードが適用済み」とみなして触らない
    （デプロイ中やロールバック後は新旧のコードが併存するため）。
    """
    if current == head:
        return "none"
    if current is not None and current not in known:
        return "skip_newer_database"
    return "upgrade"


class MigrationGate:
    """最初のDB利用時に一度だけ適用する。失敗したら時間をあけて再試行する。"""

    def __init__(
        self,
        apply: Callable[[], None],
        *,
        clock: Callable[[], float] = time.monotonic,
        enabled: bool = True,
    ) -> None:
        self._apply = apply
        self._clock = clock
        self._ready = not enabled
        self._last_failure: float | None = None
        self._lock = threading.Lock()

    def ensure_ready(self) -> bool:
        if self._ready:
            return True
        with self._lock:
            if self._ready:
                return True
            now = self._clock()
            if self._last_failure is not None and now - self._last_failure < RETRY_AFTER_SECONDS:
                return False
            try:
                self._apply()
            except Exception as error:  # noqa: BLE001 - 失敗は記録して 503 に変える
                # 失敗した時点から数える（ロック待ちで失敗までが長いと、すぐ再試行になってしまう）
                self._last_failure = self._clock()
                log_error("migrate.failed", err=error)
                return False
            self._ready = True
            return True


def alembic_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


def migration_needed(connection: Connection) -> bool:
    """この接続先のDBに、未適用のマイグレーションがあるかどうか。"""
    scripts = ScriptDirectory.from_config(alembic_config())
    current = MigrationContext.configure(connection).get_current_revision()
    action = decide_migration(
        current=current,
        head=scripts.get_current_head(),
        known={script.revision for script in scripts.walk_revisions()},
    )
    if action == "skip_newer_database":
        log_warn("migrate.database_is_newer", revision=current)
    return action == "upgrade"


def upgrade_to_head(database_url: str) -> None:
    """未適用分を適用する。同時に呼ばれても1回だけ適用されるよう排他ロックを取る。"""
    config = alembic_config()
    scripts = ScriptDirectory.from_config(config)
    head = scripts.get_current_head()
    engine = create_engine(
        database_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 10, "prepare_threshold": None},
    )
    try:
        with engine.connect() as connection:
            needed = migration_needed(connection)
            connection.rollback()
            if not needed:
                return
        with engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '20s'"))
            connection.execute(select(func.pg_advisory_xact_lock(ADVISORY_LOCK_KEY)))
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
        log_info("migrate.applied", revision=head)
    finally:
        engine.dispose()
