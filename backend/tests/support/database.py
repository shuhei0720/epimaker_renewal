"""テスト用データベースの準備と、本番・開発DBを誤って使わないためのガード。"""

import os

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

DEPLOYED_ENVIRONMENTS = ("production", "preview")


def resolve_test_database_url() -> str:
    """テストに使ってよいDBのURLを返す。条件を満たさなければ実行を止める。"""
    if os.environ.get("VERCEL_ENV") in DEPLOYED_ENVIRONMENTS:
        raise RuntimeError("デプロイ環境ではテストを実行しません（VERCEL_ENV を確認してください）")
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        raise RuntimeError(
            "TEST_DATABASE_URL を設定してください"
            "（例: postgresql+psycopg://postgres:postgres@127.0.0.1:5432/epimaker_test）"
        )
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError(f"テスト用DBの名前は _test で終える必要があります: {database}")
    return url


def recreate_schema(url: str) -> None:
    """スキーマを空にしてから、マイグレーションを最初から適用する。"""
    from app.lib.migrate import upgrade_to_head

    engine = create_engine(url, poolclass=NullPool)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    upgrade_to_head(url)


def truncate_all(engine: Engine) -> None:
    """コミットを伴うテストの後始末。ロールの初期データだけ残す。"""
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE users, user_avatars, user_roles, episodes, episode_likes, comments, "
                "contacts, password_reset_tokens, ai_generations, rate_limits "
                "RESTART IDENTITY CASCADE"
            )
        )
