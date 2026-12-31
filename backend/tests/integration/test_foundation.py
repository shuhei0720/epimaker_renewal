"""基盤：マイグレーション、エラー応答、設定の検証、CSRF 対策。"""

import threading

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.features.users.models import Role
from app.lib.config import Settings
from app.lib.db import Base, get_db
from app.lib.errors import GENERIC_ERROR_MESSAGE
from app.lib.migrate import upgrade_to_head
from app.main import create_app
from tests.support.environment import ORIGIN, TEST_URL


def test_マイグレーション適用後のDBはモデルの定義と差分がない(engine: Engine) -> None:
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), Base.metadata)
    assert differences == []


def test_マイグレーションでロールadminとuserが入る(db: Session) -> None:
    names = db.scalars(select(Role.name).order_by(Role.id)).all()
    assert names == ["admin", "user"]


def test_同時に適用しても1回だけ適用されどちらも成功する(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    failures: list[BaseException] = []

    def run() -> None:
        try:
            upgrade_to_head(TEST_URL)
        except BaseException as error:  # noqa: BLE001
            failures.append(error)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert failures == []
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM roles")) == 2
        assert connection.scalar(text("SELECT count(*) FROM alembic_version")) == 1


def test_healthは真偽値だけを返す(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "database": True}


def test_APIの応答はキャッシュさせずnosniffを付ける(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "same-origin"


def test_存在しないAPIは統一した形の404を返す(client: TestClient) -> None:
    response = client.get("/api/no-such-endpoint")
    assert response.status_code == 404
    body = response.json()
    assert body["message"] == "ページが見つかりません。"
    assert body["code"] == "not_found"
    assert body["request_id"]


def test_想定外のエラーは固定の文言と問い合わせ番号だけを返す(app: FastAPI) -> None:
    def broken_database() -> None:
        raise RuntimeError("secret detail: password=hunter2")

    app.dependency_overrides[get_db] = broken_database
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/health")

    assert response.status_code == 500
    body = response.json()
    assert body["message"] == GENERIC_ERROR_MESSAGE
    assert body["code"] == "internal_error"
    assert len(body["request_id"]) >= 8
    assert "hunter2" not in response.text
    assert "RuntimeError" not in response.text
    assert response.headers["x-request-id"] == body["request_id"]


def test_別オリジンからの更新系リクエストは403(app: FastAPI) -> None:
    with TestClient(app, headers={"Origin": "https://evil.example"}) as client:
        response = client.post("/api/auth/logout")
    assert response.status_code == 403
    assert response.json()["code"] == "bad_origin"


def test_Originの無い更新系リクエストは403(app: FastAPI) -> None:
    with TestClient(app) as client:
        response = client.post("/api/auth/logout")
    assert response.status_code == 403


def test_同一オリジンの更新系リクエストはOrigin検査を通る(client: TestClient) -> None:
    response = client.post("/api/auth/logout")
    assert response.status_code == 401
    assert client.headers["origin"] == ORIGIN


def test_本番で必須の設定が欠けていると全APIが503になり値は返さない() -> None:
    settings = Settings(
        _env_file=None,
        vercel_env="production",
        database_url="postgresql://user:db-password@host/db",
        secret_key="short",
        app_url="https://epimaker.example",
    )
    with TestClient(create_app(settings)) as client:
        health = client.get("/api/health")
        me = client.get("/api/auth/me")

    for response in (health, me):
        assert response.status_code == 503
        assert response.json()["code"] == "misconfigured"
        assert "db-password" not in response.text
        assert "short" not in response.text
