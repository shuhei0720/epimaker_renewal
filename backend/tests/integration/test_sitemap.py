"""サイトマップ（UI-06、D-11）。"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.support.factories import make_episode, make_user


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
