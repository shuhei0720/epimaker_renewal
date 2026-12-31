"""ユーザーページ・アカウント編集・プロフィール画像（PF-01〜06、D-09、C-03・C-04）。"""

import io
from datetime import timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.features.users.models import UserAvatar
from tests.support.environment import NOW, ORIGIN
from tests.support.factories import (
    PASSWORD,
    login_as,
    make_comment,
    make_episode,
    make_like,
    make_user,
)
from tests.support.fakes import FixedClock, RecordingMailer


def png_bytes(size: tuple[int, int] = (30, 20)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, (10, 120, 200)).save(buffer, format="PNG")
    return buffer.getvalue()


def titles(response) -> list[str]:  # noqa: ANN001
    return [item["title"] for item in response.json()["items"]]


def patch_profile(client: TestClient, files: dict | None = None, **data: str):  # noqa: ANN201
    return client.patch("/api/profile", data=data, files=files)


def test_ユーザーページのレベルは非公開も含めた本文のバイト数で決まる(
    client: TestClient, db: Session
) -> None:
    author = make_user(db, name="書く人", bio="よろしく")
    make_episode(db, user=author, body="あ" * 100)
    make_episode(db, user=author, body="a" * 200, is_public=False)
    login_as(client, make_user(db))

    body = client.get(f"/api/users/{author.id}").json()

    assert body == {
        "id": author.id,
        "name": "書く人",
        "avatar_url": None,
        "bio": "よろしく",
        "level": 2,
        "current_xp": 0,
        "next_level_xp": 510,
        "badge_level": 1,
        "is_me": False,
    }


def test_ユーザーページにメールアドレスやSNSのIDは含めない(client: TestClient, db: Session) -> None:
    target = make_user(db, email="secret-address@example.com", google_id="g-secret-id")
    login_as(client, make_user(db))

    text = client.get(f"/api/users/{target.id}").text

    assert "secret-address" not in text
    assert "g-secret-id" not in text


def test_自分のユーザーページはis_meが真(client: TestClient, db: Session) -> None:
    me = make_user(db)
    login_as(client, me)
    assert client.get(f"/api/users/{me.id}").json()["is_me"] is True


def test_存在しない会員のユーザーページは404(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    assert client.get("/api/users/999999").status_code == 404
    assert client.get("/api/users/999999/episodes").status_code == 404


def test_他人の投稿タブは公開のみ5件ずつ本人は非公開込み10件ずつ(
    client: TestClient, db: Session
) -> None:
    author = make_user(db)
    for index in range(7):
        make_episode(db, user=author, title=f"公開{index}", created_at=NOW - timedelta(hours=index))
    make_episode(
        db, user=author, title="非公開", is_public=False, created_at=NOW + timedelta(hours=1)
    )
    url = f"/api/users/{author.id}/episodes"

    login_as(client, make_user(db))
    others_view = client.get(url)
    assert others_view.json()["per_page"] == 5
    assert others_view.json()["total"] == 7
    assert titles(others_view) == [f"公開{index}" for index in range(5)]

    login_as(client, author)
    own_view = client.get(url)
    assert own_view.json()["per_page"] == 10
    assert own_view.json()["total"] == 8
    assert titles(own_view)[0] == "非公開"


def test_管理者にも他人の非公開は投稿タブに並べない(client: TestClient, db: Session) -> None:
    author = make_user(db)
    make_episode(db, user=author, title="非公開", is_public=False)
    login_as(client, make_user(db, admin=True))
    assert titles(client.get(f"/api/users/{author.id}/episodes")) == []


def test_いいねとコメントのタブは公開のみをエピソードの新しい順に返す(
    client: TestClient, db: Session
) -> None:
    target = make_user(db)
    other = make_user(db)
    old = make_episode(db, user=other, title="古い話", created_at=NOW - timedelta(days=2))
    new = make_episode(db, user=other, title="新しい話", created_at=NOW)
    own_hidden = make_episode(db, user=target, title="本人の非公開", is_public=False)
    for episode in (old, new, own_hidden):
        make_like(db, episode=episode, user=target)
    make_comment(db, episode=new, user=target, created_at=NOW - timedelta(days=1))
    make_comment(db, episode=old, user=target, created_at=NOW)
    make_comment(db, episode=own_hidden, user=target)

    for viewer in (target, make_user(db), make_user(db, admin=True)):
        login_as(client, viewer)
        assert titles(client.get(f"/api/users/{target.id}/liked-episodes")) == [
            "新しい話",
            "古い話",
        ]
        commented = client.get(f"/api/users/{target.id}/commented-episodes")
        assert titles(commented) == ["新しい話", "古い話"]
        assert commented.json()["total"] == 2


def test_アカウントの名前と自己紹介と画像を更新できる(client: TestClient, db: Session) -> None:
    me = make_user(db, email="me@example.com")
    login_as(client, me)

    response = patch_profile(
        client,
        files={"avatar": ("me.png", png_bytes(), "image/png")},
        name="  新しい名前 ",
        email="me@example.com",
        bio="自己紹介です",
    )

    assert response.status_code == 200
    body = response.json()
    assert body["email_changed"] is False
    assert body["user"]["name"] == "新しい名前"
    assert body["user"]["bio"] == "自己紹介です"
    assert body["user"]["avatar_url"] == f"/api/users/{me.id}/avatar?v=1"
    assert body["user"]["email_verified"] is True


def test_画像を差し替えるとURLの版番号が変わる(client: TestClient, db: Session) -> None:
    me = make_user(db)
    login_as(client, me)
    for expected in (1, 2):
        response = patch_profile(
            client, files={"avatar": ("me.png", png_bytes(), "image/png")}, name="名前"
        )
        assert response.json()["user"]["avatar_url"].endswith(f"?v={expected}")


def test_利用開始前の会員もアカウントを更新できる(client: TestClient, db: Session) -> None:
    me = make_user(db, verified=False)
    login_as(client, me)
    assert client.get("/api/profile").status_code == 200
    assert patch_profile(client, name="直した名前").status_code == 200


def test_自己紹介は1000文字まで(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))
    assert patch_profile(client, name="名前", bio="あ" * 1000).status_code == 200
    rejected = patch_profile(client, name="名前", bio="あ" * 1001)
    assert rejected.status_code == 422
    assert rejected.json()["errors"] == {"bio": ["自己紹介は、1000文字以下で指定してください。"]}


def test_自己紹介の改行は1文字として数える(client: TestClient, db: Session) -> None:
    """ブラウザは改行を CRLF で送る。1000文字ちょうどが、改行のせいで弾かれないこと。"""
    login_as(client, make_user(db))
    bio = "あ" * 500 + "\r\n" + "い" * 499

    response = patch_profile(client, name="名前", bio=bio)

    assert response.status_code == 200
    assert response.json()["user"]["bio"] == "あ" * 500 + "\n" + "い" * 499


def test_NUL文字が混ざっていても保存できる(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db))

    response = patch_profile(client, name="な\x00まえ", bio="自己\x00紹介")

    assert response.status_code == 200
    assert (response.json()["user"]["name"], response.json()["user"]["bio"]) == (
        "なまえ",
        "自己紹介",
    )


def test_登録済みかどうかを_メールアドレス変更で調べ続けることはできない(
    client: TestClient, db: Session, clock: FixedClock
) -> None:
    """登録済みのアドレスを当てた回も、1日の変更回数に数える。"""
    for number in range(6):
        make_user(db, email=f"taken{number}@example.com")
    login_as(client, make_user(db, email="me@example.com"))

    statuses = []
    for number in range(6):
        response = patch_profile(
            client, name="名前", email=f"taken{number}@example.com", current_password=PASSWORD
        )
        statuses.append(response.status_code)
        clock.advance(seconds=61)  # 1分あたりのパスワード試行の制限とは別であることを確かめる

    assert statuses == [422, 422, 422, 422, 422, 429]


def test_メールアドレスを変えられるかどうかを本人の情報に含める(
    client: TestClient, db: Session
) -> None:
    login_as(client, make_user(db))
    assert client.get("/api/profile").json()["can_change_email"] is True

    login_as(client, make_user(db, password=None, google_id="google-9"))
    assert client.get("/api/profile").json()["can_change_email"] is False


def test_自己紹介を空にすると未入力として保存する(client: TestClient, db: Session) -> None:
    me = make_user(db, bio="前の自己紹介")
    login_as(client, me)
    assert patch_profile(client, name="名前", bio="  ").json()["user"]["bio"] is None


def test_現在のパスワードが正しければメールアドレスが変わり未確認に戻る(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    me = make_user(db, email="old@example.com")
    login_as(client, me)
    with TestClient(app, headers={"Origin": ORIGIN}) as other_device:
        login_as(other_device, me)

        response = patch_profile(
            client, name=me.name, email="New@Example.com", current_password=PASSWORD
        )

        assert response.status_code == 200
        body = response.json()
        assert body["email_changed"] is True and body["notice_sent"] is True
        assert body["user"]["email"] == "new@example.com"
        assert body["user"]["email_verified"] is False
        assert client.get("/api/auth/me").json()["user"]["email"] == "new@example.com"
        assert other_device.get("/api/auth/me").json()["user"] is None
    notices = mailer.to("old@example.com")
    assert len(notices) == 1
    assert notices[0].subject == "メールアドレスが変更されました"
    assert mailer.to("new@example.com") == []


def test_通知を送れなくてもメールアドレスの変更は成立しその旨を返す(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    me = make_user(db, email="old@example.com")
    login_as(client, me)
    mailer.fail_all = True

    response = patch_profile(
        client, name=me.name, email="new@example.com", current_password=PASSWORD
    )

    assert response.status_code == 200
    assert response.json()["email_changed"] is True
    assert response.json()["notice_sent"] is False


@pytest.mark.parametrize("current_password", [None, "wrong-password"])
def test_現在のパスワードなしや違いではメールアドレスを変えられない(
    client: TestClient, db: Session, current_password: str | None
) -> None:
    me = make_user(db, email="old@example.com")
    login_as(client, me)
    data = {"name": me.name, "email": "new@example.com"}
    if current_password:
        data["current_password"] = current_password

    response = patch_profile(client, **data)

    assert response.status_code == 422
    assert response.json()["errors"] == {"current_password": ["パスワードが正しくありません。"]}
    db.refresh(me)
    assert me.email == "old@example.com"


def test_メールアドレス変更で現在のパスワードを6回続けて間違えると429(
    client: TestClient, db: Session
) -> None:
    me = make_user(db, email="old@example.com")
    login_as(client, me)
    for _ in range(5):
        attempt = patch_profile(
            client, name="n", email="new@example.com", current_password="bad-pass"
        )
        assert attempt.status_code == 422
    blocked = patch_profile(client, name="n", email="new@example.com", current_password=PASSWORD)
    assert blocked.status_code == 429


def test_使われているメールアドレスには変えられない(client: TestClient, db: Session) -> None:
    make_user(db, email="taken@example.com")
    me = make_user(db, email="me@example.com")
    login_as(client, me)

    response = patch_profile(client, name="n", email="taken@example.com", current_password=PASSWORD)

    assert response.status_code == 422
    assert response.json()["errors"] == {"email": ["メールアドレスの値は既に存在しています。"]}


def test_SNSだけの会員はメールアドレスを変えられないが名前は変えられる(
    client: TestClient, db: Session
) -> None:
    me = make_user(db, email="sns@example.com", password=None, google_id="g-1")
    login_as(client, me)

    rejected = patch_profile(client, name="n", email="other@example.com")
    accepted = patch_profile(client, name="新しい名前", email="sns@example.com")

    assert rejected.status_code == 422
    assert rejected.json()["errors"] == {
        "email": ["SNSログインの会員はメールアドレスを変更できません。"]
    }
    assert accepted.status_code == 200
    assert accepted.json()["user"]["has_password"] is False


def test_メールアドレスの変更は1日5回まで(client: TestClient, db: Session) -> None:
    me = make_user(db, email="start@example.com")
    login_as(client, me)
    for index in range(5):
        changed = patch_profile(
            client, name="n", email=f"change{index}@example.com", current_password=PASSWORD
        )
        assert changed.status_code == 200
    blocked = patch_profile(
        client, name="n", email="one-more@example.com", current_password=PASSWORD
    )
    assert blocked.status_code == 429


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("x.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        ("x.gif", b"GIF89a<html><script>alert(1)</script></html>"),
        ("big.png", png_bytes() + b"\0" * 1_048_576),
    ],
    ids=["svg", "html-as-gif", "over-1mb"],
)
def test_受け付けない画像はアカウント更新で422になり保存されない(
    client: TestClient, db: Session, filename: str, content: bytes
) -> None:
    me = make_user(db)
    login_as(client, me)

    response = patch_profile(client, files={"avatar": (filename, content, "image/png")}, name="n")

    assert response.status_code == 422
    assert response.json()["errors"] == {
        "avatar": ["プロフィール画像には画像ファイルを指定してください。"]
    }
    assert db.get(UserAvatar, me.id) is None


def test_プロフィール画像はWebPとして長期キャッシュつきで配信する(
    client: TestClient, db: Session
) -> None:
    me = make_user(db)
    login_as(client, me)
    patch_profile(
        client, files={"avatar": ("me.png", png_bytes((600, 300)), "image/png")}, name="n"
    )
    client.cookies.clear()

    response = client.get(f"/api/users/{me.id}/avatar", params={"v": 1})

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert response.headers["x-content-type-options"] == "nosniff"
    image = Image.open(io.BytesIO(response.content))
    assert image.format == "WEBP" and image.size == (512, 256)


def test_画像が未設定の会員のアバターは404(client: TestClient, db: Session) -> None:
    me = make_user(db)
    assert client.get(f"/api/users/{me.id}/avatar").status_code == 404
