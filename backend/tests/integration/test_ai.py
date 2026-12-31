"""AI生成（AI-01〜04）。Claude との通信の境界だけを差し替える。"""

import json
import threading
import time
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.features.ai import repository, service
from app.features.ai.claude_client import ClaudeEpisodeGenerator, GenerationFailed
from app.features.ai.dependencies import get_episode_generator
from app.features.ai.models import AiGeneration
from app.features.ai.schemas import AiEpisodeInput
from app.lib.config import get_settings
from app.lib.errors import AppError
from tests.support.environment import NOW
from tests.support.factories import login_as, make_user
from tests.support.fakes import FixedClock

URL = "/api/ai/episode"
FAILED = "エピソードの生成中にエラーが発生しました。"
LIMIT_REACHED = "本日のAI生成の上限に達しました。時間をおいてお試しください。"
INPUT = {"when_text": "昨日", "who_text": "友人が", "do_text": "転んだ"}


class FakeGenerator:
    def __init__(self) -> None:
        self.prompts: list[str] = []
        self.result = "清書されたエピソードです。"
        self.error: Exception | None = None

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if self.error is not None:
            raise self.error
        return self.result


@pytest.fixture
def generator(app: FastAPI) -> FakeGenerator:
    fake = FakeGenerator()
    app.dependency_overrides[get_episode_generator] = lambda: fake
    return fake


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(AiGeneration)) or 0


def test_生成に成功すると本文を返し回数が1増える(
    client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    login_as(client, make_user(db))

    response = client.post(URL, json=INPUT)

    assert response.status_code == 200
    assert response.json() == {"body": "清書されたエピソードです。"}
    assert count(db) == 1
    assert "昨日友人が転んだ。" in generator.prompts[0]


def test_入力が空でも実行できる(client: TestClient, db: Session, generator: FakeGenerator) -> None:
    login_as(client, make_user(db))
    assert client.post(URL, json={}).status_code == 200


def test_1人1日20回までで21回目は429(
    client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    login_as(client, make_user(db))

    for _ in range(20):
        assert client.post(URL, json=INPUT).status_code == 200
    blocked = client.post(URL, json=INPUT)

    assert blocked.status_code == 429
    assert blocked.json()["message"] == LIMIT_REACHED
    assert len(generator.prompts) == 20
    assert count(db) == 20


def test_24時間より前の分は数えない(
    client: TestClient, db: Session, generator: FakeGenerator, clock: FixedClock
) -> None:
    login_as(client, make_user(db))
    for _ in range(20):
        client.post(URL, json=INPUT)

    clock.advance(hours=23, minutes=59)
    assert client.post(URL, json=INPUT).status_code == 429
    login_as(client, make_user(db), at=clock.now)
    assert client.post(URL, json=INPUT).status_code == 200


def test_24時間たてばまた生成できる(
    client: TestClient, db: Session, generator: FakeGenerator, clock: FixedClock
) -> None:
    user = make_user(db)
    login_as(client, user)
    for _ in range(20):
        client.post(URL, json=INPUT)

    clock.advance(hours=24, seconds=1)
    login_as(client, user, at=clock.now)
    assert client.post(URL, json=INPUT).status_code == 200


def test_サイト全体の上限ちょうどは成功し超えると429(
    app: FastAPI, client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    settings = get_settings().model_copy(update={"ai_global_daily_limit": 3})
    app.dependency_overrides[get_settings] = lambda: settings

    for _ in range(3):
        login_as(client, make_user(db))
        assert client.post(URL, json=INPUT).status_code == 200
    login_as(client, make_user(db))
    blocked = client.post(URL, json=INPUT)

    assert blocked.status_code == 429
    assert blocked.json()["message"] == LIMIT_REACHED


def test_Claude側の失敗は502で回数は数える(
    client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    login_as(client, make_user(db))
    generator.error = GenerationFailed("api_error")

    response = client.post(URL, json=INPUT)

    assert response.status_code == 502
    assert response.json()["message"] == FAILED
    assert count(db) == 1


def test_APIキーが未設定なら503で回数は数えない(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    app.dependency_overrides[get_episode_generator] = lambda: None
    login_as(client, make_user(db))

    response = client.post(URL, json=INPUT)

    assert response.status_code == 503
    assert response.json()["message"] == FAILED
    assert count(db) == 0


def test_201文字の項目は422でClaudeを呼ばない(
    client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    login_as(client, make_user(db))

    response = client.post(URL, json={"when_text": "あ" * 201})

    assert response.status_code == 422
    assert response.json()["errors"] == {"when_text": ["いつ？は、200文字以下で指定してください。"]}
    assert generator.prompts == [] and count(db) == 0


def test_1000文字を超える生成文は1000文字で切る(
    client: TestClient, db: Session, generator: FakeGenerator
) -> None:
    login_as(client, make_user(db))
    generator.result = "あ" * 1001
    assert client.post(URL, json=INPUT).json()["body"] == "あ" * 1000


def test_回数の確認から記録までは排他され同時の呼び出しで上限を超えない(
    committed_engine: Engine,
) -> None:
    """19回使用済みの会員で、1つ目の予約が確定する前に2つ目を呼ぶ。

    2つ目は1つ目の確定を待ってから数え直すので、上限（20回）を超えて通ることはない。
    """
    settings = get_settings()
    with Session(committed_engine) as setup:
        user = make_user(setup)
        setup.add_all([AiGeneration(user_id=user.id, created_at=NOW) for _ in range(19)])
        setup.commit()
        user_id = user.id
    later = NOW + timedelta(minutes=1)
    outcomes: list[str] = []

    def second_call() -> None:
        with Session(committed_engine) as session:
            try:
                service.generate(
                    session,
                    user_id,
                    AiEpisodeInput(),
                    generator=FakeGenerator(),
                    settings=settings,
                    now=later,
                )
                outcomes.append("ok")
            except AppError as error:
                outcomes.append(str(error.status_code))

    with Session(committed_engine) as first:
        repository.lock_reservations(first)  # 1つ目が確認を始めた状態
        thread = threading.Thread(target=second_call)
        thread.start()
        thread.join(timeout=1.0)
        waited = thread.is_alive()
        repository.record(first, user_id=user_id, now=later)  # 1つ目が20回目を記録して確定
        first.commit()
        thread.join(timeout=30)

    assert waited, "2つ目の呼び出しが、1つ目の確定を待たずに進んだ"
    assert outcomes == ["429"]
    with Session(committed_engine) as check:
        assert check.scalar(select(func.count()).select_from(AiGeneration)) == 20


class ClaudeStub:
    """Claude API 役の最小のHTTPサーバー。受け取ったリクエストを記録する。"""

    def __init__(self, *, body: dict | None = None, status: int = 200, delay: float = 0) -> None:
        self.requests: list[dict] = []
        stub = self
        payload = body or message_body("スタブが返した本文")

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("content-length", "0"))
                stub.requests.append(
                    {
                        "path": self.path,
                        "headers": {k.lower(): v for k, v in self.headers.items()},
                        "json": json.loads(self.rfile.read(length) or b"{}"),
                    }
                )
                time.sleep(delay)
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args: object) -> None:
                return

        self._server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "ClaudeStub":
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()


def message_body(text: str | None, stop_reason: str = "end_turn") -> dict:
    content = [{"type": "text", "text": text}] if text is not None else []
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-opus-5-6",
        "content": content,
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 10, "output_tokens": 20},
    }


def make_generator(stub: ClaudeStub, **overrides: object) -> ClaudeEpisodeGenerator:
    settings = get_settings().model_copy(update=overrides)
    return ClaudeEpisodeGenerator(settings, base_url=stub.url, timeout=5.0, max_retries=0)


def test_Claudeクライアントは指定のモデルと上限と指示文でリクエストし本文を取り出す() -> None:
    with ClaudeStub() as stub:
        text = make_generator(stub, ai_effort="low").generate("清書してください")

    assert text == "スタブが返した本文"
    request = stub.requests[0]
    assert request["path"].startswith("/v1/messages")
    assert request["headers"]["authorization"] == "Bearer test-anthropic-key"
    body = request["json"]
    assert body["model"] == "claude-opus-5-6"
    assert body["max_tokens"] == 3000
    assert body["output_config"] == {"effort": "low"}
    assert body["messages"] == [{"role": "user", "content": "清書してください"}]
    assert "300文字以内" in body["system"]
    assert "thinking" not in body
    assert "temperature" not in body


def test_対応モデルではサーバー側フォールバックを有効にする() -> None:
    with ClaudeStub() as stub:
        make_generator(stub, anthropic_model="claude-opus-5-6").generate("x")

    request = stub.requests[0]
    assert request["json"]["fallbacks"] == "default"
    assert "server-side-fallback-2026-07-01" in request["headers"]["anthropic-beta"]


def test_非対応モデルではフォールバックを付けない() -> None:
    with ClaudeStub() as stub:
        make_generator(stub, anthropic_model="claude-haiku-5-5").generate("x")

    request = stub.requests[0]
    assert request["json"]["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in request["json"]
    assert "server-side-fallback" not in request["headers"].get("anthropic-beta", "")


@pytest.mark.parametrize(
    "body",
    [
        message_body(None, "refusal"),
        message_body("途中まで", "max_tokens"),
        message_body(None),
        message_body("   "),
    ],
    ids=["refusal", "max_tokens", "no-text", "blank-text"],
)
def test_拒否や打ち切りや本文なしは失敗として扱う(body: dict) -> None:
    with ClaudeStub(body=body) as stub, pytest.raises(GenerationFailed):
        make_generator(stub).generate("x")


@pytest.mark.parametrize("status", [400, 401, 429, 500, 529])
def test_APIのエラー応答は失敗として扱う(status: int) -> None:
    error = {"type": "error", "error": {"type": "api_error", "message": "boom"}}
    with ClaudeStub(body=error, status=status) as stub, pytest.raises(GenerationFailed):
        make_generator(stub).generate("x")


def test_応答が時間内に返らなければ失敗として扱う() -> None:
    with ClaudeStub(delay=1.5) as stub:
        settings = get_settings()
        slow = ClaudeEpisodeGenerator(settings, base_url=stub.url, timeout=0.3, max_retries=0)
        with pytest.raises(GenerationFailed):
            slow.generate("x")


def test_接続できなければ失敗として扱う() -> None:
    settings = get_settings()
    unreachable = ClaudeEpisodeGenerator(
        settings, base_url="http://127.0.0.1:9", timeout=1.0, max_retries=0
    )
    with pytest.raises(GenerationFailed):
        unreachable.generate("x")
