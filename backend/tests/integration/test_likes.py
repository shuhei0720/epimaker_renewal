"""いいねとランキング（LIKE-01、EP-12、D-06）。"""

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.support.clock import NOW
from tests.support.factories import login_as, make_episode, make_like, make_user


def test_いいねは付け外しとも何度呼んでも同じ結果(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db))
    url = f"/api/episodes/{episode.id}/like"

    assert client.put(url).json() == {"like_count": 1, "liked_by_me": True}
    assert client.put(url).json() == {"like_count": 1, "liked_by_me": True}
    assert client.delete(url).json() == {"like_count": 0, "liked_by_me": False}
    assert client.delete(url).json() == {"like_count": 0, "liked_by_me": False}


def test_他人の非公開エピソードにはいいねできない(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db), is_public=False)
    login_as(client, make_user(db))
    assert client.put(f"/api/episodes/{episode.id}/like").status_code == 404
    assert client.delete(f"/api/episodes/{episode.id}/like").status_code == 404


def test_いいねのURLへのGETでは何も変わらない(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db))

    response = client.get(f"/api/episodes/{episode.id}/like")

    assert response.status_code == 405
    assert client.get(f"/api/episodes/{episode.id}").json()["like_count"] == 0


def test_ランキングはいいね数の多い順で同数は新しい順(client: TestClient, db: Session) -> None:
    author = make_user(db)
    fans = [make_user(db) for _ in range(3)]
    two = make_episode(db, user=author, title="2いいね", created_at=NOW - timedelta(days=5))
    three = make_episode(db, user=author, title="3いいね", created_at=NOW - timedelta(days=9))
    zero_old = make_episode(
        db, user=author, title="0いいね古い", created_at=NOW - timedelta(days=2)
    )
    zero_new = make_episode(db, user=author, title="0いいね新しい", created_at=NOW)
    hidden = make_episode(db, user=author, title="非公開", is_public=False)
    for fan in fans:
        make_like(db, episode=three, user=fan)
        make_like(db, episode=hidden, user=fan)
    for fan in fans[:2]:
        make_like(db, episode=two, user=fan)
    login_as(client, fans[0])

    items = client.get("/api/episodes/ranking").json()["items"]

    assert [(item["rank"], item["title"]) for item in items] == [
        (1, "3いいね"),
        (2, "2いいね"),
        (3, "0いいね新しい"),
        (4, "0いいね古い"),
    ]
    assert zero_old.id and zero_new.id


def test_ランキングの順位は2ページ目で11位から続く(client: TestClient, db: Session) -> None:
    author = make_user(db)
    for index in range(12):
        make_episode(db, user=author, created_at=NOW - timedelta(hours=index))
    login_as(client, author)

    second = client.get("/api/episodes/ranking", params={"page": 2}).json()

    assert [item["rank"] for item in second["items"]] == [11, 12]
    assert second["total"] == 12


def test_会員が削除されてもその人のいいねは数に残る(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    fan = make_user(db)
    make_like(db, episode=episode, user=fan)
    db.delete(fan)
    db.commit()
    login_as(client, make_user(db))

    assert client.get(f"/api/episodes/{episode.id}").json()["like_count"] == 1
