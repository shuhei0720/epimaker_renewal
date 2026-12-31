"""認証：ログイン・ログアウト・セッション（AUTH-04・05、C-02）。"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.features.auth.session import COOKIE_NAME
from tests.support.environment import ORIGIN
from tests.support.factories import PASSWORD, login_as, make_user
from tests.support.fakes import FixedClock

FAILED = "ログイン情報が存在しません。"


def login(client: TestClient, email: str, password: str = PASSWORD, **extra: object):  # noqa: ANN201
    return client.post("/api/auth/login", json={"email": email, "password": password, **extra})


def session_cookie_header(response) -> str:  # noqa: ANN001
    headers = [h for h in response.headers.get_list("set-cookie") if h.startswith(COOKIE_NAME)]
    assert len(headers) == 1, headers
    return headers[0]


def test_正しいメールアドレスとパスワードでログインできる(client: TestClient, db: Session) -> None:
    user = make_user(db, email="a@example.com")

    response = login(client, "a@example.com")

    assert response.status_code == 200
    assert response.json()["user"]["id"] == user.id
    assert client.get("/api/auth/me").json()["user"]["id"] == user.id


def test_メールアドレスの大文字小文字と前後の空白は区別しない(
    client: TestClient, db: Session
) -> None:
    make_user(db, email="a@example.com")
    assert login(client, "  A@Example.com ").status_code == 200


def test_セッションCookieはHttpOnlyでSameSiteはLax(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    header = session_cookie_header(login(client, "a@example.com")).lower()

    assert "httponly" in header
    assert "samesite=lax" in header
    assert "path=/" in header
    assert "secure" not in header


def test_記憶ありのCookieは30日残る(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    header = session_cookie_header(login(client, "a@example.com", remember=True)).lower()
    assert f"max-age={30 * 24 * 60 * 60}" in header


def test_記憶なしのCookieはブラウザを閉じるまで(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    header = session_cookie_header(login(client, "a@example.com")).lower()
    assert "max-age" not in header
    assert "expires" not in header


def test_記憶なしのログインは24時間で切れる(
    client: TestClient, db: Session, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    login(client, "a@example.com")

    clock.advance(hours=23, minutes=59)
    assert client.get("/api/auth/me").json()["user"] is not None
    clock.advance(minutes=1)
    assert client.get("/api/auth/me").json()["user"] is None


def test_記憶ありのログインは30日続く(client: TestClient, db: Session, clock: FixedClock) -> None:
    make_user(db, email="a@example.com")
    login(client, "a@example.com", remember=True)

    clock.advance(days=29, hours=23)
    assert client.get("/api/auth/me").json()["user"] is not None
    clock.advance(hours=1)
    assert client.get("/api/auth/me").json()["user"] is None


def test_パスワード違いと未登録とSNSだけの会員は同じ失敗応答(
    client: TestClient, db: Session
) -> None:
    make_user(db, email="a@example.com")
    make_user(db, email="sns@example.com", password=None, google_id="g-1")

    responses = [
        login(client, "a@example.com", "wrong-password"),
        login(client, "nobody@example.com"),
        login(client, "sns@example.com", "anything-123"),
    ]

    for response in responses:
        assert response.status_code == 422
        assert response.json()["errors"] == {"email": [FAILED]}
        assert response.json()["message"] == FAILED
    assert client.get("/api/auth/me").json()["user"] is None


def test_5回失敗すると6回目は正しいパスワードでも429(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")

    for _ in range(5):
        assert login(client, "a@example.com", "wrong-password").status_code == 422
    blocked = login(client, "a@example.com")

    assert blocked.status_code == 429
    message = blocked.json()["message"]
    assert message.startswith("ログイン試行の規定数に達しました。")
    assert message.endswith("秒後に再度お試しください。")
    seconds = int(message.removeprefix("ログイン試行の規定数に達しました。").split("秒")[0])
    assert 1 <= seconds <= 60
    assert client.get("/api/auth/me").json()["user"] is None


def test_制限は別のメールアドレスには及ばない(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    make_user(db, email="b@example.com")
    for _ in range(6):
        login(client, "a@example.com", "wrong-password")

    assert login(client, "b@example.com").status_code == 200


def test_制限は別の接続元には及ばない(app: FastAPI, client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    for _ in range(6):
        login(client, "a@example.com", "wrong-password")

    with TestClient(app, headers={"Origin": ORIGIN}, client=("198.51.100.7", 4000)) as elsewhere:
        assert login(elsewhere, "a@example.com").status_code == 200


def test_1分たてば再び試せる(client: TestClient, db: Session, clock: FixedClock) -> None:
    make_user(db, email="a@example.com")
    for _ in range(6):
        login(client, "a@example.com", "wrong-password")

    clock.advance(seconds=61)
    assert login(client, "a@example.com").status_code == 200


def test_5回目までに成功すると失敗回数はリセットされる(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")
    for _ in range(4):
        login(client, "a@example.com", "wrong-password")
    assert login(client, "a@example.com").status_code == 200

    for _ in range(4):
        assert login(client, "a@example.com", "wrong-password").status_code == 422
    assert login(client, "a@example.com").status_code == 200


def test_meは未ログインならnullを返す(client: TestClient) -> None:
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    assert response.json() == {"user": None}


def test_meは会員の状態を返しパスワードやSNSのIDは返さない(client: TestClient, db: Session) -> None:
    user = make_user(db, email="a@example.com", admin=True, google_id="g-77", bio="自己紹介")
    login_as(client, user)

    body = client.get("/api/auth/me").json()["user"]

    assert body == {
        "id": user.id,
        "name": user.name,
        "email": "a@example.com",
        "avatar_url": None,
        "bio": "自己紹介",
        "is_admin": True,
        "is_activated": True,
        "email_verified": True,
        "has_password": True,
        "can_change_email": True,
    }


def test_ログアウトするとCookieが消え他の端末もログアウトになる(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    user = make_user(db)
    login_as(client, user)
    with TestClient(app, headers={"Origin": ORIGIN}) as other_device:
        login_as(other_device, user)

        response = client.post("/api/auth/logout")

        assert response.status_code == 200
        assert 'epimaker_session="";' in session_cookie_header(response) or (
            "epimaker_session=;" in session_cookie_header(response)
        )
        assert other_device.get("/api/auth/me").json()["user"] is None
        assert other_device.get("/api/profile").status_code == 401


def test_削除された会員のCookieは無効(client: TestClient, db: Session) -> None:
    user = make_user(db)
    login_as(client, user)
    db.delete(user)
    db.commit()

    assert client.get("/api/auth/me").json()["user"] is None
    assert client.get("/api/profile").status_code == 401


def test_改ざんしたCookieは無効(client: TestClient, db: Session) -> None:
    user = make_user(db)
    login_as(client, user)
    client.cookies.set(COOKIE_NAME, (client.cookies.get(COOKIE_NAME) or "") + "x")

    assert client.get("/api/auth/me").json()["user"] is None
