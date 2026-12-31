"""データベース接続とセッション。"""

from collections.abc import Iterator
from datetime import datetime
from functools import lru_cache

from sqlalchemy import DateTime, Engine, create_engine, func
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.lib.config import get_settings
from app.lib.errors import GENERIC_ERROR_MESSAGE, AppError
from app.lib.migrate import (
    MigrationGate,
    migration_needed,
    should_auto_migrate,
    upgrade_to_head,
)


class Base(DeclarativeBase):
    pass


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


def normalize_database_url(url: str) -> str:
    """ホスティング各社の接続文字列（postgres:// など）を psycopg 用にそろえる。"""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        normalize_database_url(settings.database_url),
        pool_size=2,
        max_overflow=3,
        pool_pre_ping=True,
        pool_recycle=300,
        hide_parameters=True,
        connect_args={"connect_timeout": 10, "prepare_threshold": None},
    )


@lru_cache
def get_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@lru_cache
def get_migration_gate() -> MigrationGate:
    settings = get_settings()
    url = normalize_database_url(settings.migration_database_url or settings.database_url)

    def apply() -> None:
        # 版の確認は通常の接続で済ませる。適用が必要なときだけ、専用（直接接続）のURLにつなぐ。
        # こうしておくと、直接接続だけが不調でも、スキーマが最新ならサービスは止まらない
        with get_engine().connect() as connection:
            if not migration_needed(connection):
                return
        upgrade_to_head(url)

    return MigrationGate(
        apply,
        enabled=should_auto_migrate(
            vercel_env=settings.vercel_env, auto_migrate=settings.auto_migrate
        ),
    )


def get_db() -> Iterator[Session]:
    """リクエストごとのセッション。コミットは service が明示的に行う。"""
    if not get_migration_gate().ensure_ready():
        raise AppError(503, GENERIC_ERROR_MESSAGE, code="not_ready")
    session = get_sessionmaker()()
    try:
        yield session
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
