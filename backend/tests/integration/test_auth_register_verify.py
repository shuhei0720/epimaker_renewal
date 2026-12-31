"""認証：登録とメール確認（AUTH-01〜03）。"""

import io
import re

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.users.models import Role, User, UserAvatar, UserRole
from tests.support.factories import login_as, logout, make_user
from tests.support.fakes import FixedClock, RecordingMailer

VALID = {
    "name": "新しい会員",
    "email": "new@example.com",
    "password": "password123",
    "password_confirmation": "password123",
}


def register(client: TestClient, **overrides: object):  # noqa: ANN201
    data = {**VALID, **overrides}
    files = data.pop("files", None)
    return client.post("/api/auth/register", data=data, files=files)


def png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), (10, 120, 200)).save(buffer, format="PNG")
    return buffer.getvalue()


def token_from(mail_text: str) -> str:
    found = re.search(r"/verify-email/confirm\?token=([\w.\-]+)", mail_text)
    assert found, mail_text
    return found.group(1)


def test_登録すると会員と一般ロールができログイン状態になる(
    client: TestClient, db: Session
) -> None:
    response = register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["mail_sent"] is True
    assert body["user"]["name"] == "新しい会員"
    assert body["user"]["email"] == "new@example.com"
    assert body["user"]["is_activated"] is False
    assert body["user"]["is_admin"] is False
    user = db.scalars(select(User).where(User.email == "new@example.com")).one()
    assert user.email_verified_at is None
    assert user.password_hash and "password123" not in user.password_hash
    roles = db.scalars(
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id)
    ).all()
    assert roles == ["user"]
    assert client.get("/api/auth/me").json()["user"]["id"] == user.id


def test_登録すると確認メールが1通送られる(client: TestClient, mailer: RecordingMailer) -> None:
    register(client)

    assert len(mailer.sent) == 1
    mail = mailer.sent[0]
    assert mail.to == "new@example.com"
    assert mail.subject == "メールアドレスの確認"
    for phrase in (
        "こんにちは",
        "ご登録ありがとうございます。",
        "新しいメンバーが増えて、とても嬉しいです。",
        "上記ボタンをクリックすると、ご登録が完了します！",
        "よろしくお願い申し上げます",
        "http://testserver/verify-email/confirm?token=",
    ):
        assert phrase in mail.text
    assert "このボタンをクリック" in (mail.html or "")


def test_画像つきで登録するとプロフィール画像が保存される(client: TestClient, db: Session) -> None:
    response = register(client, files={"avatar": ("me.png", png_bytes(), "image/png")})

    assert response.status_code == 201
    user_id = response.json()["user"]["id"]
    assert response.json()["user"]["avatar_url"] == f"/api/users/{user_id}/avatar?v=1"
    assert db.get(UserAvatar, user_id) is not None


def test_画像でないファイルでの登録は422で会員を作らない(client: TestClient, db: Session) -> None:
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    response = register(client, files={"avatar": ("x.svg", svg, "image/svg+xml")})

    assert response.status_code == 422
    assert response.json()["errors"]["avatar"] == [
        "プロフィール画像には画像ファイルを指定してください。"
    ]
    assert db.scalars(select(User).where(User.email == "new@example.com")).first() is None


def test_登録済みのメールアドレスは422(client: TestClient, db: Session) -> None:
    make_user(db, email="new@example.com")
    response = register(client)

    assert response.status_code == 422
    assert response.json()["errors"]["email"] == ["メールアドレスの値は既に存在しています。"]


def test_大文字のメールアドレスは小文字で保存する(client: TestClient, db: Session) -> None:
    response = register(client, email="  New.User@Example.COM ")

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "new.user@example.com"


def test_名前は255文字まで(client: TestClient) -> None:
    assert register(client, name="あ" * 255).status_code == 201
    too_long = register(client, name="あ" * 256, email="other@example.com")
    assert too_long.status_code == 422
    assert too_long.json()["errors"]["name"] == ["名前は、255文字以下で指定してください。"]


def test_名前とメールアドレスは必須(client: TestClient) -> None:
    response = register(client, name="  ", email="")
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert errors["name"] == ["名前は必ず指定してください。"]
    assert errors["email"] == ["メールアドレスは必ず指定してください。"]


def test_不正なメールアドレスは422(client: TestClient) -> None:
    response = register(client, email="not-an-email")
    assert response.json()["errors"]["email"] == [
        "メールアドレスには、有効なメールアドレスを指定してください。"
    ]


def test_パスワードは8文字以上(client: TestClient) -> None:
    assert register(client, password="a" * 8, password_confirmation="a" * 8).status_code == 201
    short = register(client, email="b@example.com", password="a" * 7, password_confirmation="a" * 7)
    assert short.status_code == 422
    assert short.json()["errors"]["password"] == ["パスワードは、8文字以上で指定してください。"]


def test_パスワードの再入力が違えば422(client: TestClient) -> None:
    response = register(client, password_confirmation="different123")
    assert response.status_code == 422
    assert response.json()["errors"]["password"] == [
        "パスワードと確認フィールドが一致していません。"
    ]


def test_73バイト以上のパスワードは422(client: TestClient) -> None:
    long_password = "あ" * 25
    response = register(client, password=long_password, password_confirmation=long_password)
    assert response.status_code == 422
    assert response.json()["errors"]["password"] == [
        "パスワードは、72バイト以下で指定してください。"
    ]


def test_422の応答に入力値を含めない(client: TestClient) -> None:
    response = register(client, password="s3cret-pw", password_confirmation="other-pw-99")
    assert "s3cret-pw" not in response.text
    assert "other-pw-99" not in response.text


def test_同じ接続元からの登録は10回まで(client: TestClient) -> None:
    for index in range(10):
        logout(client)
        assert register(client, email=f"n{index}@example.com").status_code == 201
    logout(client)
    blocked = register(client, email="n10@example.com")
    assert blocked.status_code == 429
    assert blocked.json()["message"] == "しばらく時間をおいて再度お試しください。"


def test_確認メールを送れなくても登録は成功しmail_sentがfalseになる(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    mailer.fail_all = True
    response = register(client)

    assert response.status_code == 201
    assert response.json()["mail_sent"] is False
    assert db.scalars(select(User).where(User.email == "new@example.com")).one()


def test_本人がログイン中に確認リンクを開くと確認済みになる(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)

    response = client.post("/api/auth/verify-email", json={"token": token})

    assert response.status_code == 200
    assert response.json()["user"]["email_verified"] is True
    assert response.json()["user"]["is_activated"] is True
    user = db.scalars(select(User).where(User.email == "new@example.com")).one()
    assert user.email_verified_at is not None


def test_未ログインでは確認を完了できない(client: TestClient, mailer: RecordingMailer) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)
    logout(client)

    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 401


def test_別の会員の確認トークンは拒否する(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)
    other = make_user(db, verified=False)
    login_as(client, other)

    response = client.post("/api/auth/verify-email", json={"token": token})

    assert response.status_code == 422
    db.refresh(other)
    assert other.email_verified_at is None


def test_60分たった確認トークンは拒否する(
    client: TestClient, mailer: RecordingMailer, clock: FixedClock
) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)

    clock.advance(minutes=60)
    response = client.post("/api/auth/verify-email", json={"token": token})

    assert response.status_code == 422
    assert client.get("/api/auth/me").json()["user"]["email_verified"] is False


def test_改ざんした確認トークンは拒否する(client: TestClient, mailer: RecordingMailer) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)

    assert client.post("/api/auth/verify-email", json={"token": token + "x"}).status_code == 422


def test_59分59秒までの確認トークンは使える(
    client: TestClient, mailer: RecordingMailer, clock: FixedClock
) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)
    clock.advance(minutes=59, seconds=59)
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200


def test_発行後にメールアドレスを変えたら確認トークンは無効(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    register(client)
    token = token_from(mailer.sent[0].text)
    user = db.scalars(select(User).where(User.email == "new@example.com")).one()
    user.email = "changed@example.com"
    db.commit()

    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 422


def test_確認メールの再送は1分に6回まで(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    user = make_user(db, verified=False)
    login_as(client, user)

    for _ in range(6):
        assert client.post("/api/auth/verification-notification").status_code == 200
    assert client.post("/api/auth/verification-notification").status_code == 429
    assert len(mailer.to(user.email or "")) == 6


def test_確認メールの再送は1日20回まで(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    user = make_user(db, verified=False)
    login_as(client, user)

    for _ in range(20):
        assert client.post("/api/auth/verification-notification").status_code == 200
        clock.advance(seconds=61)
    assert client.post("/api/auth/verification-notification").status_code == 429


def test_確認済みの会員が再送を求めたら_送らずに確認済みと伝える(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    """別のタブで確認を済ませたあとに押した場合。画面はこの応答で先へ進める。"""
    login_as(client, make_user(db, verified=True))

    response = client.post("/api/auth/verification-notification")

    assert response.status_code == 200
    assert response.json() == {
        "message": "メールアドレスは確認済みです。",
        "already_verified": True,
    }
    assert mailer.sent == []


def test_再送すると確認済みではないと伝える(client: TestClient, db: Session) -> None:
    login_as(client, make_user(db, verified=False))

    response = client.post("/api/auth/verification-notification")

    assert response.json() == {"message": "確認メールを再送しました。", "already_verified": False}


def test_メールアドレスのない会員は再送できない(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    login_as(client, make_user(db, email=None, password=None, verified=False, line_id="line-1"))

    response = client.post("/api/auth/verification-notification")

    assert response.status_code == 422
    assert response.json()["errors"] == {"email": ["メールアドレスが登録されていません。"]}
    assert mailer.sent == []


def test_確認メールの再送に失敗したら502(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    user = make_user(db, verified=False)
    login_as(client, user)
    mailer.fail_all = True

    assert client.post("/api/auth/verification-notification").status_code == 502


def test_未ログインでは確認メールを再送できない(client: TestClient) -> None:
    assert client.post("/api/auth/verification-notification").status_code == 401
