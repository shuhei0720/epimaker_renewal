"""お問い合わせとサイトマップ（CT-01・02、UI-06、D-11）。"""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.contact.models import Contact
from tests.support.environment import ORIGIN
from tests.support.factories import make_episode, make_user
from tests.support.fakes import FixedClock, RecordingMailer

VALID = {"title": "質問です", "body": "使い方を教えてください。", "email": "sender@example.com"}
ADMIN_INBOX = "admin-inbox@epimaker.test"
DONE = "メールを送信しました。ご確認ください。"


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Contact)) or 0


def test_お問い合わせを保存し管理者と送信者の両方にメールを送る(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    response = client.post("/api/contact", json=VALID)

    assert response.status_code == 201
    assert response.json() == {"message": DONE, "mail_sent": True}
    saved = db.scalars(select(Contact)).one()
    assert (saved.title, saved.body, saved.email) == (
        "質問です",
        "使い方を教えてください。",
        "sender@example.com",
    )
    to_admin = mailer.to(ADMIN_INBOX)
    to_sender = mailer.to("sender@example.com")
    assert len(to_admin) == 1 and len(to_sender) == 1
    assert to_admin[0].subject == "お問い合わせを受け付けました"
    assert to_admin[0].reply_to == "sender@example.com"
    assert "使い方を教えてください。" in to_sender[0].text


def test_各欄は上限ちょうどまで受け付ける(client: TestClient, db: Session) -> None:
    # メールアドレスとして成り立つ最長（全体254文字、@ の前は64文字）
    longest_address = "a" * 64 + "@" + ".".join(["b" * 63, "c" * 63, "d" * 57]) + ".com"
    assert len(longest_address) == 254
    payload = {"title": "あ" * 255, "body": "あ" * 1000, "email": longest_address}
    assert client.post("/api/contact", json=payload).status_code == 201


def test_上限を超えた欄と必須欠けは422で保存しない(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    cases = [
        ({**VALID, "title": "あ" * 256}, {"title": ["件名は、255文字以下で指定してください。"]}),
        ({**VALID, "body": "あ" * 1001}, {"body": ["本文は、1000文字以下で指定してください。"]}),
        ({**VALID, "title": " "}, {"title": ["件名は必ず指定してください。"]}),
        ({**VALID, "body": ""}, {"body": ["本文は必ず指定してください。"]}),
        ({**VALID, "email": ""}, {"email": ["メールアドレスは必ず指定してください。"]}),
        (
            {**VALID, "email": "not-an-email"},
            {"email": ["メールアドレスには、有効なメールアドレスを指定してください。"]},
        ),
        (
            {**VALID, "email": "a@example.com\r\nBcc: victim@example.com"},
            {"email": ["メールアドレスには、有効なメールアドレスを指定してください。"]},
        ),
        (
            {**VALID, "email": "a@example.com, b@example.com"},
            {"email": ["メールアドレスには、有効なメールアドレスを指定してください。"]},
        ),
    ]
    for payload, errors in cases:
        response = client.post("/api/contact", json=payload)
        assert response.status_code == 422, payload
        assert response.json()["errors"] == errors
    assert count(db) == 0
    assert mailer.sent == []


def test_同じ接続元からは1時間に5回まで(client: TestClient, db: Session) -> None:
    for index in range(5):
        payload = {**VALID, "email": f"sender{index}@example.com"}
        assert client.post("/api/contact", json=payload).status_code == 201
    blocked = client.post("/api/contact", json={**VALID, "email": "sender9@example.com"})
    assert blocked.status_code == 429
    assert blocked.json()["message"] == "しばらく時間をおいて再度お試しください。"
    assert count(db) == 5


def test_同じ送信者アドレス宛ては1日に3回まで(
    app: FastAPI, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    statuses = []
    for index in range(4):
        address = (f"198.51.100.{index + 1}", 4000)
        with TestClient(app, headers={"Origin": ORIGIN}, client=address) as someone:
            statuses.append(someone.post("/api/contact", json=VALID).status_code)
        clock.advance(hours=2)
    assert statuses == [201, 201, 201, 429]
    assert len(mailer.to("sender@example.com")) == 3


def test_管理者宛ての送信に失敗したら502だが保存は残る(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    mailer.fail_to = {ADMIN_INBOX}

    response = client.post("/api/contact", json=VALID)

    assert response.status_code == 502
    assert count(db) == 1


def test_送信者宛てだけ失敗したら201でmail_sentがfalse(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    mailer.fail_to = {"sender@example.com"}

    response = client.post("/api/contact", json=VALID)

    assert response.status_code == 201
    assert response.json()["mail_sent"] is False
    assert len(mailer.to(ADMIN_INBOX)) == 1
    assert count(db) == 1


def test_サイトマップはトップと公開エピソードを含み非公開を含まない(
    client: TestClient, db: Session
) -> None:
    author = make_user(db)
    public = make_episode(db, user=author)
    hidden = make_episode(db, user=author, is_public=False)

    response = client.get("/sitemap.xml")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/xml")
    assert "<loc>http://testserver/</loc>" in response.text
    assert f"<loc>http://testserver/episode/show/{public.id}</loc>" in response.text
    assert f"/episode/show/{hidden.id}<" not in response.text
    assert "<changefreq>weekly</changefreq>" in response.text


def test_サイトマップは上限を超えた分を新しい順に切り捨てて警告を記録する(
    client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.features.episodes import service as episodes_service

    monkeypatch.setattr(episodes_service, "SITEMAP_LIMIT", 2)
    author = make_user(db)
    oldest = make_episode(db, user=author)
    newer = make_episode(db, user=author)
    newest = make_episode(db, user=author)

    with caplog.at_level("WARNING"):
        response = client.get("/sitemap.xml")

    assert response.status_code == 200
    assert f"/episode/show/{newest.id}<" in response.text
    assert f"/episode/show/{newer.id}<" in response.text
    assert f"/episode/show/{oldest.id}<" not in response.text
    assert any('"name": "sitemap.truncated"' in record.getMessage() for record in caplog.records)


def test_サイトマップは上限ちょうどなら警告を記録しない(
    client: TestClient,
    db: Session,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.features.episodes import service as episodes_service

    monkeypatch.setattr(episodes_service, "SITEMAP_LIMIT", 2)
    author = make_user(db)
    first = make_episode(db, user=author)
    second = make_episode(db, user=author)

    with caplog.at_level("WARNING"):
        response = client.get("/sitemap.xml")

    assert f"/episode/show/{first.id}<" in response.text
    assert f"/episode/show/{second.id}<" in response.text
    assert not any("sitemap.truncated" in record.getMessage() for record in caplog.records)
