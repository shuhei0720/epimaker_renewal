"""Alembic の実行環境。全テーブルの定義を読み込んでから比較・適用する。"""

from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

import app.features.ai.models
import app.features.auth.models
import app.features.comments.models
import app.features.contact.models
import app.features.episodes.models
import app.features.users.models
import app.lib.rate_limit  # noqa: F401
from app.lib.config import get_settings
from app.lib.db import Base, normalize_database_url

target_metadata = Base.metadata


def run_migrations() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    settings = get_settings()
    url = normalize_database_url(settings.migration_database_url or settings.database_url)
    engine = create_engine(url, poolclass=NullPool)
    with engine.connect() as own_connection:
        context.configure(connection=own_connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
