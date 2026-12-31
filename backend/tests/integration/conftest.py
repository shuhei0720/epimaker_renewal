"""結合テスト共通の準備。環境変数はアプリを import する前に決める。"""

from collections.abc import Iterator

import pytest

from tests.support.environment import ORIGIN, TEST_URL  # isort: skip

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.lib.clock import get_now
from app.lib.db import get_db
from app.lib.mail import get_mailer
from app.main import create_app
from tests.support.clock import NOW
from tests.support.database import recreate_schema, truncate_all
from tests.support.fakes import FixedClock, RecordingMailer


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    recreate_schema(TEST_URL)
    engine = create_engine(TEST_URL, hide_parameters=True)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    """テストごとに外側のトランザクションで包み、終わったら巻き戻す。

    アプリ内の commit はセーブポイントの確定になるので、テスト間でデータは残らない。
    """
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def mailer() -> RecordingMailer:
    return RecordingMailer()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def app(db: Session, mailer: RecordingMailer, clock: FixedClock) -> FastAPI:
    application = create_app()

    def override_db() -> Iterator[Session]:
        try:
            yield db
        except BaseException:
            db.rollback()
            raise

    application.dependency_overrides[get_db] = override_db
    application.dependency_overrides[get_mailer] = lambda: mailer
    application.dependency_overrides[get_now] = clock
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """同一オリジンのブラウザ役。更新系に必要な Origin ヘッダーを常に付ける。"""
    with TestClient(app, headers={"Origin": ORIGIN}, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def committed_engine(engine: Engine) -> Iterator[Engine]:
    """同時実行のテスト用。実際にコミットし、終わったら全テーブルを空に戻す。"""
    truncate_all(engine)
    try:
        yield engine
    finally:
        truncate_all(engine)
