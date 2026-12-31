"""コメント（CM-01・02、D-03）。"""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.comments.models import Comment
from tests.support.clock import NOW
from tests.support.factories import login_as, make_comment, make_episode, make_user


def test_コメントを投稿すると一覧に名前つきで出てカードの件数が増える(
    client: TestClient, db: Session
) -> None:
    episode = make_episode(db, user=make_user(db))
    me = make_user(db, name="コメントする人")
    login_as(client, me)

    created = client.post(f"/api/episodes/{episode.id}/comments", json={"body": "  面白い！ "})

    assert created.status_code == 201
    assert created.json()["body"] == "面白い！"
    assert created.json()["author"] == {"id": me.id, "name": "コメントする人", "avatar_url": None}
    assert created.json()["can_delete"] is True
    listed = client.get(f"/api/episodes/{episode.id}/comments").json()
    assert [item["body"] for item in listed["items"]] == ["面白い！"]
    assert client.get("/api/episodes").json()["items"][0]["comment_count"] == 1


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("", "コメントは必ず指定してください。"),
        (" \n ", "コメントは必ず指定してください。"),
        ("あ" * 1001, "コメントは、1000文字以下で指定してください。"),
    ],
)
def test_コメントは必須で1000文字まで(
    client: TestClient, db: Session, body: str, message: str
) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db))

    response = client.post(f"/api/episodes/{episode.id}/comments", json={"body": body})

    assert response.status_code == 422
    assert response.json()["errors"] == {"body": [message]}
    assert db.scalar(select(func.count()).select_from(Comment)) == 0


def test_1000文字のコメントは投稿できる(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db))
    response = client.post(f"/api/episodes/{episode.id}/comments", json={"body": "あ" * 1000})
    assert response.status_code == 201


def test_コメントは古い順で自分のものだけ削除できると示す(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    me = make_user(db)
    episode = make_episode(db, user=owner)
    make_comment(db, episode=episode, user=me, body="2番目", created_at=NOW - timedelta(minutes=1))
    make_comment(db, episode=episode, user=owner, body="1番目", created_at=NOW - timedelta(hours=1))
    login_as(client, me)

    items = client.get(f"/api/episodes/{episode.id}/comments").json()["items"]

    assert [(item["body"], item["can_delete"]) for item in items] == [
        ("1番目", False),
        ("2番目", True),
    ]


def test_コメントは100件ずつ返す(client: TestClient, db: Session) -> None:
    author = make_user(db)
    episode = make_episode(db, user=author)
    for index in range(101):
        make_comment(db, episode=episode, user=author, created_at=NOW + timedelta(seconds=index))
    login_as(client, author)

    first = client.get(f"/api/episodes/{episode.id}/comments").json()
    second = client.get(f"/api/episodes/{episode.id}/comments", params={"page": 2}).json()

    assert (len(first["items"]), first["total"], first["per_page"]) == (100, 101, 100)
    assert len(second["items"]) == 1


def test_投稿者だけがコメントを削除できる(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    commenter = make_user(db)
    episode = make_episode(db, user=owner)
    comment = make_comment(db, episode=episode, user=commenter)
    url = f"/api/comments/{comment.id}"

    for stranger in (make_user(db), owner, make_user(db, admin=True)):
        login_as(client, stranger)
        assert client.delete(url).status_code == 403
    login_as(client, commenter)
    response = client.delete(url)

    assert response.status_code == 200
    assert response.json() == {"message": "コメントが削除されました"}
    assert db.scalar(select(func.count()).select_from(Comment)) == 0


def test_存在しないコメントの削除は404(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    assert client.delete("/api/comments/999999").status_code == 404


def test_見られないエピソードにはコメントの投稿も一覧取得もできない(
    client: TestClient, db: Session
) -> None:
    owner = make_user(db)
    hidden = make_episode(db, user=owner, is_public=False)
    make_comment(db, episode=hidden, user=owner, body="持ち主のメモ")
    login_as(client, make_user(db))

    assert client.get(f"/api/episodes/{hidden.id}/comments").status_code == 404
    posted = client.post(f"/api/episodes/{hidden.id}/comments", json={"body": "見えている？"})
    assert posted.status_code == 404
    assert db.scalar(select(func.count()).select_from(Comment)) == 1


def test_見られなくなったエピソードの他人のコメントは存在を明かさない(
    client: TestClient, db: Session
) -> None:
    owner = make_user(db)
    hidden = make_episode(db, user=owner, is_public=False)
    comment = make_comment(db, episode=hidden, user=owner)
    login_as(client, make_user(db))
    assert client.delete(f"/api/comments/{comment.id}").status_code == 404


def test_削除された会員のコメントは投稿者なしで返る(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    make_comment(db, episode=episode, user=None, body="残ったコメント")
    login_as(client, make_user(db))

    items = client.get(f"/api/episodes/{episode.id}/comments").json()["items"]

    assert items[0]["body"] == "残ったコメント"
    assert items[0]["author"] is None
    assert items[0]["can_delete"] is False
