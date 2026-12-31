"""管理：ユーザー一覧・編集・削除・ロール・最初の管理者（AD-01〜06、C-09）。"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.features.comments.models import Comment
from app.features.episodes.models import Episode
from app.features.users.models import User, UserAvatar
from app.lib.config import get_settings
from tests.support.environment import ORIGIN
from tests.support.factories import PASSWORD, login_as, make_comment, make_episode, make_user
from tests.support.fakes import RecordingMailer


def role_id(client: TestClient, user_id: int, name: str) -> int:
    roles = client.get(f"/api/admin/users/{user_id}").json()["roles"]
    return next(role["id"] for role in roles if role["name"] == name)


def assigned(client: TestClient, user_id: int) -> dict[str, bool]:
    roles = client.get(f"/api/admin/users/{user_id}").json()["roles"]
    return {role["name"]: role["assigned"] for role in roles}


def test_ユーザー一覧は50件ずつ返す(client: TestClient, db: Session) -> None:
    admin = make_user(db, admin=True, name="管理者", email="admin@example.com")
    for _ in range(51):
        make_user(db)
    login_as(client, admin)

    first = client.get("/api/admin/users").json()
    second = client.get("/api/admin/users", params={"page": 2}).json()

    assert (len(first["items"]), first["per_page"], first["total"]) == (50, 50, 52)
    assert len(second["items"]) == 2
    assert first["items"][0] == {
        "id": admin.id,
        "name": "管理者",
        "email": "admin@example.com",
        "avatar_url": None,
    }


def test_管理者は会員の名前と自己紹介を更新できる(client: TestClient, db: Session) -> None:
    target = make_user(db)
    login_as(client, make_user(db, admin=True))

    response = client.patch(
        f"/api/admin/users/{target.id}", data={"name": "直した名前", "bio": "管理者が直した"}
    )

    assert response.status_code == 200
    assert response.json()["user"]["name"] == "直した名前"
    assert response.json()["user"]["bio"] == "管理者が直した"
    assert response.json()["email_changed"] is False


def test_管理者がメールアドレスを変えると未確認に戻り会員はログアウトになる(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    target = make_user(db, email="before@example.com")
    login_as(client, make_user(db, admin=True))
    with TestClient(app, headers={"Origin": ORIGIN}) as target_device:
        login_as(target_device, target)

        response = client.patch(
            f"/api/admin/users/{target.id}", data={"name": "n", "email": "after@example.com"}
        )

        assert response.status_code == 200
        assert response.json()["email_changed"] is True
        assert target_device.get("/api/auth/me").json()["user"] is None
    db.refresh(target)
    assert target.email == "after@example.com"
    assert target.email_verified_at is None
    assert len(mailer.to("before@example.com")) == 1


def test_管理者の更新でも重複するメールアドレスは422(client: TestClient, db: Session) -> None:
    make_user(db, email="taken@example.com")
    target = make_user(db)
    login_as(client, make_user(db, admin=True))

    response = client.patch(
        f"/api/admin/users/{target.id}", data={"name": "n", "email": "taken@example.com"}
    )

    assert response.status_code == 422
    assert response.json()["errors"] == {"email": ["メールアドレスの値は既に存在しています。"]}


def test_SNSだけの会員のメールアドレスは管理者も変えられない(
    client: TestClient, db: Session
) -> None:
    target = make_user(db, email="sns@example.com", password=None, line_id="l-1")
    login_as(client, make_user(db, admin=True))

    view = client.get(f"/api/admin/users/{target.id}").json()
    response = client.patch(
        f"/api/admin/users/{target.id}", data={"name": "n", "email": "other@example.com"}
    )

    assert view["can_change_email"] is False
    assert response.status_code == 422
    assert response.json()["errors"] == {
        "email": ["SNSログインの会員はメールアドレスを変更できません。"]
    }


def test_管理者の画像更新でも画像でないファイルは422(client: TestClient, db: Session) -> None:
    target = make_user(db)
    login_as(client, make_user(db, admin=True))
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

    response = client.patch(
        f"/api/admin/users/{target.id}",
        data={"name": "n"},
        files={"avatar": ("x.svg", svg, "image/svg+xml")},
    )

    assert response.status_code == 422
    assert db.get(UserAvatar, target.id) is None


def test_ロールの付与と削除は何度呼んでも同じ結果(client: TestClient, db: Session) -> None:
    target = make_user(db)
    login_as(client, make_user(db, admin=True))
    admin_role = role_id(client, target.id, "admin")
    url = f"/api/admin/users/{target.id}/roles/{admin_role}"

    assert assigned(client, target.id) == {"admin": False, "user": True}
    assert client.put(url).status_code == 200
    assert client.put(url).status_code == 200
    assert assigned(client, target.id) == {"admin": True, "user": True}
    assert client.delete(url).status_code == 200
    assert client.delete(url).status_code == 200
    assert assigned(client, target.id) == {"admin": False, "user": True}


def test_ロールを付けた会員はすぐに管理者として扱われる(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    target = make_user(db)
    login_as(client, make_user(db, admin=True))
    with TestClient(app, headers={"Origin": ORIGIN}) as target_device:
        login_as(target_device, target)
        assert target_device.get("/api/admin/users").status_code == 403

        client.put(f"/api/admin/users/{target.id}/roles/{role_id(client, target.id, 'admin')}")

        assert target_device.get("/api/admin/users").status_code == 200


def test_存在しない会員やロールへの操作は404(client: TestClient, db: Session) -> None:
    target = make_user(db)
    login_as(client, make_user(db, admin=True))
    assert client.get("/api/admin/users/999999").status_code == 404
    assert client.put(f"/api/admin/users/{target.id}/roles/999").status_code == 404
    assert client.put("/api/admin/users/999999/roles/1").status_code == 404
    assert client.delete("/api/admin/users/999999").status_code == 404


def test_管理者は自分自身を削除できない(client: TestClient, db: Session) -> None:
    admin = make_user(db, admin=True)
    login_as(client, admin)

    response = client.delete(f"/api/admin/users/{admin.id}")

    assert response.status_code == 422
    assert db.get(User, admin.id) is not None


def test_管理者は自分の管理者ロールを外せない(client: TestClient, db: Session) -> None:
    admin = make_user(db, admin=True)
    login_as(client, admin)
    admin_role = role_id(client, admin.id, "admin")

    response = client.delete(f"/api/admin/users/{admin.id}/roles/{admin_role}")

    assert response.status_code == 422
    assert assigned(client, admin.id)["admin"] is True


def test_会員を削除してもエピソードとコメントは残り作成者なしになる(
    client: TestClient, db: Session
) -> None:
    target = make_user(db)
    episode = make_episode(db, user=target, title="残る話")
    make_comment(db, episode=episode, user=target, body="残るコメント")
    login_as(client, make_user(db, admin=True))

    response = client.delete(f"/api/admin/users/{target.id}")

    assert response.status_code == 200
    assert response.json() == {"message": "ユーザーを削除しました"}
    assert db.get(User, target.id) is None
    assert db.scalar(select(func.count()).select_from(Episode)) == 1
    assert db.scalar(select(func.count()).select_from(Comment)) == 1
    detail = client.get(f"/api/episodes/{episode.id}").json()
    assert detail["title"] == "残る話" and detail["author"] is None
    comments = client.get(f"/api/episodes/{episode.id}/comments").json()["items"]
    assert comments[0]["author"] is None


def login(client: TestClient, email: str):  # noqa: ANN201
    return client.post("/api/auth/login", json={"email": email, "password": PASSWORD})


def with_initial_admin(app: FastAPI, email: str) -> None:
    settings = get_settings().model_copy(update={"initial_admin_email": email})
    app.dependency_overrides[get_settings] = lambda: settings


def test_設定されたアドレスの確認済み会員は管理者がいなければログインで管理者になる(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    with_initial_admin(app, "Owner@Example.com")
    make_user(db, email="owner@example.com")

    assert login(client, "owner@example.com").json()["user"]["is_admin"] is True


def test_メール未確認なら最初の管理者にならない(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    with_initial_admin(app, "owner@example.com")
    make_user(db, email="owner@example.com", verified=False)

    assert login(client, "owner@example.com").json()["user"]["is_admin"] is False


def test_管理者がすでにいれば最初の管理者の設定は効かない(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    with_initial_admin(app, "owner@example.com")
    make_user(db, admin=True)
    make_user(db, email="owner@example.com")

    assert login(client, "owner@example.com").json()["user"]["is_admin"] is False


def test_設定が空なら誰も最初の管理者にならない(client: TestClient, db: Session) -> None:
    make_user(db, email="owner@example.com")
    make_user(db, email=None, password=None, line_id="l-1")

    assert login(client, "owner@example.com").json()["user"]["is_admin"] is False


def test_メール確認の完了時にも最初の管理者になる(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    with_initial_admin(app, "owner@example.com")
    user = make_user(db, email="owner@example.com", verified=False)
    login_as(client, user)
    client.post("/api/auth/verification-notification")
    token = mailer.sent[0].text.split("token=")[1].split()[0]

    response = client.post("/api/auth/verify-email", json={"token": token})

    assert response.json()["user"]["is_admin"] is True
