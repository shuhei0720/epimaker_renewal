"""エピソード：作成・一覧・詳細・更新・削除・公開切り替え（EP-01〜15、D-04・D-05）。"""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.comments.models import Comment
from app.features.episodes.models import Episode, EpisodeLike
from tests.support.environment import NOW
from tests.support.factories import login_as, make_comment, make_episode, make_like, make_user

VALID = {"title": "夏の思い出", "body": "海へ行った話です。"}
FIELDS_200 = [
    "when_text",
    "where_text",
    "who_text",
    "what_text",
    "do_text",
    "why_text",
    "how_text",
    "point",
]
FIELDS_400 = ["beginning", "development", "turn", "conclusion"]
LABELS = {
    "title": "タイトル",
    "when_text": "いつ？",
    "where_text": "どこで？",
    "who_text": "だれが？",
    "what_text": "なにを？",
    "do_text": "どうした？",
    "why_text": "なぜ？",
    "how_text": "どのように？",
    "point": "面白ポイント",
    "beginning": "起",
    "development": "承",
    "turn": "転",
    "conclusion": "結",
    "body": "エピソード",
}


def titles(response) -> list[str]:  # noqa: ANN001
    return [item["title"] for item in response.json()["items"]]


def test_作成すると公開状態で保存され詳細に全項目が出る(client: TestClient, db: Session) -> None:
    user = make_user(db)
    login_as(client, user)
    payload = {
        **VALID,
        **{name: f"{name}の内容" for name in FIELDS_200 + FIELDS_400},
    }

    created = client.post("/api/episodes", json=payload)

    assert created.status_code == 201
    body = created.json()
    assert body["is_public"] is True
    detail = client.get(f"/api/episodes/{body['id']}").json()
    for name in FIELDS_200 + FIELDS_400:
        assert detail[name] == f"{name}の内容"
    assert detail["title"] == "夏の思い出"
    assert detail["body"] == "海へ行った話です。"
    assert detail["author"]["id"] == user.id
    assert detail["author"]["name"] == user.name
    assert detail["author"]["badge_level"] == 1
    assert detail["like_count"] == 0 and detail["liked_by_me"] is False
    assert detail["comment_count"] == 0
    assert detail["can_edit"] and detail["can_delete"]
    assert detail["can_toggle_visibility"] and detail["can_share"]


def test_非公開を指定して作成できる(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    created = client.post("/api/episodes", json={**VALID, "is_public": False})
    assert created.json()["is_public"] is False


def test_前後の空白は除き空の任意欄は未入力として保存する(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    created = client.post(
        "/api/episodes", json={"title": "  題名  ", "body": "\n本文\n ", "when_text": "   "}
    ).json()
    assert created["title"] == "題名"
    assert created["body"] == "本文"
    assert created["when_text"] is None


@pytest.mark.parametrize(
    ("field", "limit"),
    [
        ("title", 200),
        ("body", 1000),
        *[(f, 200) for f in FIELDS_200],
        *[(f, 400) for f in FIELDS_400],
    ],
)
def test_各欄は上限ちょうどまで受け付け1文字超えると422(
    client: TestClient, db: Session, field: str, limit: int
) -> None:
    login_as(client, make_user(db))

    accepted = client.post("/api/episodes", json={**VALID, field: "あ" * limit})
    rejected = client.post("/api/episodes", json={**VALID, field: "あ" * (limit + 1)})

    assert accepted.status_code == 201
    assert rejected.status_code == 422
    assert rejected.json()["errors"] == {
        field: [f"{LABELS[field]}は、{limit}文字以下で指定してください。"]
    }


def test_絵文字と改行は1文字として数える(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    exact = "😀" * 499 + "\n" + "あ" * 500
    assert len(exact) == 1000
    assert client.post("/api/episodes", json={**VALID, "body": exact}).status_code == 201
    assert client.post("/api/episodes", json={**VALID, "body": exact + "a"}).status_code == 422


@pytest.mark.parametrize("field", ["title", "body"])
def test_タイトルと本文は空白だけでは保存できない(
    client: TestClient, db: Session, field: str
) -> None:
    login_as(client, make_user(db))
    response = client.post("/api/episodes", json={**VALID, field: " \n　"})
    assert response.status_code == 422
    assert response.json()["errors"] == {field: [f"{LABELS[field]}は必ず指定してください。"]}
    assert db.scalar(select(func.count()).select_from(Episode)) == 0


def test_みんなの投稿は公開のみを新しい順に10件ずつ返す(client: TestClient, db: Session) -> None:
    author = make_user(db)
    for index in range(12):
        make_episode(
            db, user=author, title=f"公開{index:02d}", created_at=NOW - timedelta(hours=index)
        )
    make_episode(db, user=author, title="非公開", is_public=False, created_at=NOW)
    login_as(client, make_user(db))

    first = client.get("/api/episodes")
    second = client.get("/api/episodes", params={"page": 2})

    assert first.json()["total"] == 12
    assert first.json()["per_page"] == 10
    assert titles(first) == [f"公開{index:02d}" for index in range(10)]
    assert titles(second) == ["公開10", "公開11"]


def test_自分の非公開もみんなの投稿には出ない(client: TestClient, db: Session) -> None:
    me = make_user(db)
    make_episode(db, user=me, title="自分の非公開", is_public=False)
    login_as(client, me)
    assert titles(client.get("/api/episodes")) == []


def test_ページ番号が1未満なら422で最終ページの先は空(client: TestClient, db: Session) -> None:
    author = make_user(db)
    make_episode(db, user=author)
    login_as(client, author)

    assert client.get("/api/episodes", params={"page": 0}).status_code == 422
    beyond = client.get("/api/episodes", params={"page": 5})
    assert beyond.status_code == 200
    assert beyond.json()["items"] == [] and beyond.json()["total"] == 1


def test_極端に大きいページ番号やIDでも500にならない(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))

    huge_page = client.get("/api/episodes", params={"page": 10**18})
    huge_id = client.get(f"/api/episodes/{10**19}")
    huge_comments = client.get(f"/api/episodes/{10**19}/comments")
    huge_user = client.get(f"/api/users/{10**19}")

    assert huge_page.status_code == 422
    assert [huge_id.status_code, huge_comments.status_code, huge_user.status_code] == [422] * 3


def test_カードには作成者といいねとコメント数が付く(client: TestClient, db: Session) -> None:
    author = make_user(db, name="作者さん")
    episode = make_episode(db, user=author, body="あ" * 200)
    viewer = make_user(db)
    make_like(db, episode=episode, user=viewer)
    make_like(db, episode=episode, user=author)
    make_comment(db, episode=episode, user=viewer)
    login_as(client, viewer)

    card = client.get("/api/episodes").json()["items"][0]

    assert card["author"] == {
        "id": author.id,
        "name": "作者さん",
        "avatar_url": None,
        "badge_level": 1,
    }
    assert card["like_count"] == 2
    assert card["liked_by_me"] is True
    assert card["comment_count"] == 1
    assert "email" not in str(card)


def test_削除された会員のエピソードは作成者なしで返る(client: TestClient, db: Session) -> None:
    make_episode(db, user=None, title="持ち主なし")
    login_as(client, make_user(db))

    card = client.get("/api/episodes").json()["items"][0]

    assert card["title"] == "持ち主なし"
    assert card["author"] is None


def test_非公開の詳細は他人に404で作成者と管理者には見える(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    episode = make_episode(db, user=owner, is_public=False)
    url = f"/api/episodes/{episode.id}"

    login_as(client, make_user(db))
    assert client.get(url).status_code == 404
    login_as(client, owner)
    assert client.get(url).status_code == 200
    login_as(client, make_user(db, admin=True))
    assert client.get(url).status_code == 200


def test_存在しないエピソードは404(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    response = client.get("/api/episodes/999999")
    assert response.status_code == 404
    assert response.json()["message"] == "ページが見つかりません。"


def test_他人の公開エピソードでは操作可否がすべて偽(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db))
    detail = client.get(f"/api/episodes/{episode.id}").json()
    assert not any(
        detail[key] for key in ("can_edit", "can_delete", "can_toggle_visibility", "can_share")
    )


def test_管理者は他人のエピソードを削除だけできる(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db))
    login_as(client, make_user(db, admin=True))
    detail = client.get(f"/api/episodes/{episode.id}").json()
    assert detail["can_delete"] is True
    assert not any(detail[key] for key in ("can_edit", "can_toggle_visibility", "can_share"))


def test_作成者は更新でき公開状態は変わらない(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    episode = make_episode(db, user=owner, is_public=False, when_text="昨日")
    login_as(client, owner)

    response = client.patch(
        f"/api/episodes/{episode.id}",
        json={"title": "直した題名", "body": "直した本文", "is_public": True},
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["title"], body["body"]) == ("直した題名", "直した本文")
    assert body["when_text"] is None
    assert body["is_public"] is False


def test_更新でも入力を検証する(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    episode = make_episode(db, user=owner)
    login_as(client, owner)
    response = client.patch(f"/api/episodes/{episode.id}", json={"title": "", "body": "x" * 1001})
    assert response.status_code == 422
    assert set(response.json()["errors"]) == {"title", "body"}


def test_他人のエピソードは更新できない(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    public = make_episode(db, user=owner, title="元の題名")
    private = make_episode(db, user=owner, is_public=False)

    login_as(client, make_user(db))
    assert client.patch(f"/api/episodes/{public.id}", json=VALID).status_code == 403
    assert client.patch(f"/api/episodes/{private.id}", json=VALID).status_code == 404
    login_as(client, make_user(db, admin=True))
    assert client.patch(f"/api/episodes/{public.id}", json=VALID).status_code == 403
    db.refresh(public)
    assert public.title == "元の題名"


def test_作成者が削除するとコメントといいねも消える(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    episode = make_episode(db, user=owner)
    make_comment(db, episode=episode, user=owner)
    make_like(db, episode=episode, user=owner)
    login_as(client, owner)

    response = client.delete(f"/api/episodes/{episode.id}")

    assert response.status_code == 200
    assert response.json() == {"message": "エピソードを削除しました！"}
    assert db.scalar(select(func.count()).select_from(Episode)) == 0
    assert db.scalar(select(func.count()).select_from(Comment)) == 0
    assert db.scalar(select(func.count()).select_from(EpisodeLike)) == 0


def test_管理者は他人のエピソードを削除できる(client: TestClient, db: Session) -> None:
    episode = make_episode(db, user=make_user(db), is_public=False)
    login_as(client, make_user(db, admin=True))
    assert client.delete(f"/api/episodes/{episode.id}").status_code == 200


def test_他人のエピソードは削除できない(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    public = make_episode(db, user=owner)
    private = make_episode(db, user=owner, is_public=False)
    login_as(client, make_user(db))

    assert client.delete(f"/api/episodes/{public.id}").status_code == 403
    assert client.delete(f"/api/episodes/{private.id}").status_code == 404
    assert db.scalar(select(func.count()).select_from(Episode)) == 2


def test_作成者が非公開にすると一覧から消え公開に戻すと出る(
    client: TestClient, db: Session
) -> None:
    owner = make_user(db)
    episode = make_episode(db, user=owner, title="切り替える話")
    url = f"/api/episodes/{episode.id}/visibility"
    login_as(client, owner)

    hidden = client.put(url, json={"is_public": False})
    assert hidden.status_code == 200 and hidden.json()["is_public"] is False
    assert titles(client.get("/api/episodes")) == []

    shown = client.put(url, json={"is_public": True})
    assert shown.json()["is_public"] is True
    assert titles(client.get("/api/episodes")) == ["切り替える話"]


def test_他人は公開状態を切り替えられない(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    public = make_episode(db, user=owner)
    private = make_episode(db, user=owner, is_public=False)

    login_as(client, make_user(db))
    assert (
        client.put(f"/api/episodes/{public.id}/visibility", json={"is_public": False}).status_code
        == 403
    )
    assert (
        client.put(f"/api/episodes/{private.id}/visibility", json={"is_public": True}).status_code
        == 404
    )
    login_as(client, make_user(db, admin=True))
    assert (
        client.put(f"/api/episodes/{public.id}/visibility", json={"is_public": False}).status_code
        == 403
    )
    db.refresh(public)
    db.refresh(private)
    assert public.is_public is True and private.is_public is False


def test_自分の一覧は非公開も含めて新しい順(client: TestClient, db: Session) -> None:
    me = make_user(db)
    make_episode(db, user=me, title="古い公開", created_at=NOW - timedelta(days=2))
    make_episode(db, user=me, title="新しい非公開", is_public=False, created_at=NOW)
    make_episode(db, user=make_user(db), title="他人の話")
    login_as(client, me)

    response = client.get("/api/episodes/mine")

    assert titles(response) == ["新しい非公開", "古い公開"]
    assert response.json()["total"] == 2


def test_コメントした一覧はエピソード単位で自分のコメントが新しい順(
    client: TestClient, db: Session
) -> None:
    me = make_user(db)
    other = make_user(db)
    first = make_episode(db, user=other, title="先にコメント", created_at=NOW)
    second = make_episode(
        db, user=other, title="後からコメント", created_at=NOW - timedelta(days=9)
    )
    make_comment(db, episode=first, user=me, created_at=NOW - timedelta(hours=5))
    make_comment(db, episode=first, user=me, created_at=NOW - timedelta(hours=4))
    make_comment(db, episode=second, user=me, created_at=NOW - timedelta(hours=1))
    make_comment(db, episode=first, user=other, created_at=NOW)
    login_as(client, me)

    response = client.get("/api/episodes/commented")

    assert titles(response) == ["後からコメント", "先にコメント"]
    assert response.json()["total"] == 2


def test_コメントした一覧に他人の非公開は出ない(client: TestClient, db: Session) -> None:
    owner = make_user(db)
    hidden = make_episode(db, user=owner, title="非公開になった話", is_public=False)
    for viewer in (make_user(db), make_user(db, admin=True)):
        make_comment(db, episode=hidden, user=viewer)
        login_as(client, viewer)
        response = client.get("/api/episodes/commented")
        assert titles(response) == []
        assert response.json()["total"] == 0


def test_コメントした一覧に自分の非公開は出る(client: TestClient, db: Session) -> None:
    me = make_user(db)
    mine = make_episode(db, user=me, title="自分の非公開", is_public=False)
    make_comment(db, episode=mine, user=me)
    login_as(client, me)
    assert titles(client.get("/api/episodes/commented")) == ["自分の非公開"]


def test_いいねした一覧はエピソードの新しい順で他人の非公開は出ない(
    client: TestClient, db: Session
) -> None:
    me = make_user(db)
    other = make_user(db)
    old = make_episode(db, user=other, title="古い話", created_at=NOW - timedelta(days=3))
    new = make_episode(db, user=other, title="新しい話", created_at=NOW)
    hidden = make_episode(db, user=other, title="非公開の話", is_public=False)
    for episode in (new, old, hidden):
        make_like(db, episode=episode, user=me)
    login_as(client, me)

    response = client.get("/api/episodes/liked")

    assert titles(response) == ["新しい話", "古い話"]
    assert response.json()["total"] == 2


def test_管理者のいいねした一覧にも他人の非公開は出ない(client: TestClient, db: Session) -> None:
    admin = make_user(db, admin=True)
    hidden = make_episode(db, user=make_user(db), is_public=False)
    make_like(db, episode=hidden, user=admin)
    login_as(client, admin)
    assert titles(client.get("/api/episodes/liked")) == []
