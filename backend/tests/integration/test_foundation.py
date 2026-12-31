"""基盤：マイグレーション、エラー応答、設定の検証、CSRF 対策。"""

import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text
from sqlalchemy.orm import Session

from app.features.users.models import Role
from app.lib.config import Settings, get_settings
from app.lib.db import Base, get_db
from app.lib.errors import GENERIC_ERROR_MESSAGE
from app.lib.migrate import upgrade_to_head
from app.lib.security_headers import PAGE_SECURITY_HEADERS
from app.main import create_app
from tests.support.environment import ORIGIN, TEST_URL

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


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


def _started_logs(caplog: pytest.LogCaptureFixture) -> list[dict]:
    messages = [json.loads(record.getMessage()) for record in caplog.records]
    return [message for message in messages if message.get("name") == "app.started"]


def test_起動時に_本番かどうかとVercel上かどうかを記録する(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """接続元IPの決め方は Vercel 上かどうかで変わるので、ログで確かめられること。"""
    on_vercel = Settings(
        _env_file=None,
        vercel="1",
        vercel_env="production",
        database_url="postgresql://user:db-password@host/db",
        secret_key="k" * 48,
        app_url="https://epimaker.example",
    )
    with caplog.at_level("INFO"):
        create_app(on_vercel)
    (started,) = _started_logs(caplog)
    assert started["production"] is True
    assert started["onVercel"] is True
    assert "db-password" not in json.dumps(started)

    caplog.clear()
    with caplog.at_level("INFO"):
        create_app(Settings(_env_file=None, app_env="development"))
    (started,) = _started_logs(caplog)
    assert started["production"] is False
    assert started["onVercel"] is False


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


@pytest.fixture
def frontend_client(tmp_path: Path) -> Iterator[TestClient]:
    """ビルド済みフロントの配信を有効にしたアプリ（FRONTEND_DIST）。"""
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<!doctype html><title>EpiMaker</title>", "utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log('app')", "utf-8")
    settings = get_settings().model_copy(update={"frontend_dist": str(tmp_path)})
    application = create_app(settings)
    try:
        with TestClient(application, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("path", ["/", "/login", "/episode/show/1", "/index.html"])
def test_画面のパスにはビルド済みのindexを返す(frontend_client: TestClient, path: str) -> None:
    # ブラウザが画面を開くときの Accept（FastAPI はこれを見て index.html に流す）
    response = frontend_client.get(path, headers={"Accept": "text/html,*/*;q=0.8"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<title>EpiMaker</title>" in response.text


def test_ビルド済みの静的ファイルをそのまま返す(frontend_client: TestClient) -> None:
    response = frontend_client.get("/assets/app.js")

    assert response.status_code == 200
    assert "console.log('app')" in response.text


@pytest.mark.parametrize("path", ["/api/unknown", "/api/episodes/unknown/path", "/api"])
def test_フロント配信が有効でもAPIのパスには画面を返さない(
    frontend_client: TestClient, path: str
) -> None:
    response = frontend_client.get(path, headers={"Accept": "text/html,*/*;q=0.8"})

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_画面以外の取得で存在しないファイルは404(frontend_client: TestClient) -> None:
    response = frontend_client.get("/assets/missing.js", headers={"Accept": "*/*"})

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_画面の応答にはセキュリティヘッダーを付ける(frontend_client: TestClient) -> None:
    response = frontend_client.get("/login", headers={"Accept": "text/html"})

    policy = response.headers["content-security-policy"]
    assert "default-src 'self'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "object-src 'none'" in policy
    assert "script-src 'self'" in policy
    assert "'unsafe-eval'" not in policy
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "same-origin"
    assert response.headers["x-frame-options"] == "DENY"


def test_Vercelの設定とバックエンドで同じセキュリティヘッダーを使う() -> None:
    """本番（Vercel がフロントを配信）と、FastAPI が配信する場合とで食い違わないようにする。"""
    config = json.loads((REPOSITORY_ROOT / "vercel.json").read_text(encoding="utf-8"))
    rules = config["services"]["frontend"]["headers"]
    for_all_paths = next(rule for rule in rules if rule["source"] == "/(.*)")
    declared = {header["key"]: header["value"] for header in for_all_paths["headers"]}

    assert declared == PAGE_SECURITY_HEADERS
