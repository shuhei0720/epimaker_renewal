"""認証：パスワードの再設定と更新（AUTH-06、PF-06、C-01、C-02、C-21）。"""

import re

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.auth.models import PasswordResetToken
from tests.support.environment import ORIGIN
from tests.support.factories import PASSWORD, login_as, make_user
from tests.support.fakes import FixedClock, RecordingMailer

SENT = "パスワードリセットメールを送信しました。"
INVALID = "このリセットURLは無効です。"
NEW_PASSWORD = "new-password-456"


def forgot(client: TestClient, email: str):  # noqa: ANN201
    return client.post("/api/auth/forgot-password", json={"email": email})


def reset(client: TestClient, token: str, email: str, password: str = NEW_PASSWORD):  # noqa: ANN201
    return client.post(
        "/api/auth/reset-password",
        json={
            "token": token,
            "email": email,
            "password": password,
            "password_confirmation": password,
        },
    )


def token_from(mail_text: str) -> str:
    found = re.search(r"/reset-password/([\w\-]+)\?email=", mail_text)
    assert found, mail_text
    return found.group(1)


def login(client: TestClient, email: str, password: str):  # noqa: ANN201
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_会員がいれば再設定メールを1通送る(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    make_user(db, email="a@example.com")

    response = forgot(client, "a@example.com")

    assert response.status_code == 200
    assert response.json() == {"message": SENT}
    assert len(mailer.sent) == 1
    mail = mailer.sent[0]
    assert mail.to == "a@example.com"
    assert mail.subject == "パスワードのリセット方法について"
    for phrase in (
        "こんにちは",
        "このメールはパスワードのリセットリクエストにより送信されています",
        "このパスワードリセット用リンクは 60分で有効期限が切れます",
        "パスワードのリセットリクエストをしていない場合には、本メールへの対応は不要です",
        "よろしくお願い申し上げます",
        "http://testserver/reset-password/",
        "?email=a%40example.com",
    ):
        assert phrase in mail.text
    assert "パスワードのリセット" in (mail.html or "")


def test_会員がいなくても同じ応答でメールは送らない(
    client: TestClient, mailer: RecordingMailer
) -> None:
    response = forgot(client, "nobody@example.com")

    assert response.status_code == 200
    assert response.json() == {"message": SENT}
    assert mailer.sent == []


def test_送信に失敗しても同じ応答を返す(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    make_user(db, email="a@example.com")
    mailer.fail_all = True

    response = forgot(client, "a@example.com")

    assert response.status_code == 200
    assert response.json() == {"message": SENT}


def test_トークンはハッシュだけを保存する(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    make_user(db, email="a@example.com")
    forgot(client, "a@example.com")

    token = token_from(mailer.sent[0].text)
    stored = db.scalars(select(PasswordResetToken)).one()
    assert stored.token_hash != token
    assert token not in stored.token_hash


def test_1分以内の2回目は会員の有無によらず429(client: TestClient, db: Session) -> None:
    make_user(db, email="a@example.com")

    assert forgot(client, "a@example.com").status_code == 200
    assert forgot(client, "a@example.com").status_code == 429
    assert forgot(client, "nobody@example.com").status_code == 200
    assert forgot(client, "nobody@example.com").status_code == 429


def test_別の接続元から何度送っても本人の接続元からの1回目は送れる(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    with TestClient(app, headers={"Origin": ORIGIN}, client=("198.51.100.7", 4000)) as attacker:
        for _ in range(5):
            forgot(attacker, "a@example.com")
            clock.advance(seconds=61)

    assert forgot(client, "a@example.com").status_code == 200
    assert len(mailer.to("a@example.com")) >= 2


def test_接続元の上限で断った分は_相手のアドレスの枠を減らさない(
    app: FastAPI, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    """他人のアドレスを連打するだけで、本人の再設定を1日止められないこと。"""
    make_user(db, email="a@example.com")
    with TestClient(app, headers={"Origin": ORIGIN}, client=("198.51.100.7", 4000)) as attacker:
        # 接続元の1時間の枠（10回）を、別々のアドレスで使い切る
        for number in range(10):
            assert forgot(attacker, f"other{number}@example.com").status_code == 200
        # そのあとで相手のアドレスへ送り続けても、接続元の上限で断られる
        statuses = []
        for _ in range(25):
            clock.advance(seconds=61)  # 「1分に1回」には当たらない間隔で送る
            statuses.append(forgot(attacker, "a@example.com").status_code)
    assert set(statuses) == {429}
    assert mailer.to("a@example.com") == []

    # 断られた25回は数えられていないので、アドレスの枠（20回/日）はまるごと残っている
    for number in range(20):
        source = (f"203.0.113.{number + 1}", 4000)
        with TestClient(app, headers={"Origin": ORIGIN}, client=source) as sender:
            assert forgot(sender, "a@example.com").status_code == 200
    assert len(mailer.to("a@example.com")) == 20


def test_1つの接続元が何時間かけても_相手のアドレスの枠を使い切れない(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    """接続元の1時間の枠は戻るので、同じアドレスへは1日あたりの回数でも止める。"""
    make_user(db, email="a@example.com")
    with TestClient(app, headers={"Origin": ORIGIN}, client=("198.51.100.7", 4000)) as attacker:
        statuses = []
        for _ in range(40):
            statuses.append(forgot(attacker, "a@example.com").status_code)
            clock.advance(seconds=600)  # 10分おきに、6時間半かけて送り続ける
    assert statuses[:5] == [200] * 5
    assert set(statuses[5:]) == {429}
    assert len(mailer.to("a@example.com")) == 5

    assert forgot(client, "a@example.com").status_code == 200
    assert len(mailer.to("a@example.com")) == 6


def test_接続元の上限で断られた分は_同じ接続元の本人の1日の枠も減らさない(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    """会社や携帯回線の共有IPが混んでいただけの利用者を、1通も送らないまま24時間締め出さないこと。"""
    make_user(db, email="a@example.com")
    # 同じ接続元のほかの人たちが、1時間の枠（10回）を使い切っている
    for number in range(10):
        assert forgot(client, f"other{number}@example.com").status_code == 200
    for _ in range(5):
        clock.advance(seconds=61)
        assert forgot(client, "a@example.com").status_code == 429
    assert mailer.to("a@example.com") == []

    clock.advance(seconds=60 * 60)
    assert forgot(client, "a@example.com").status_code == 200
    assert len(mailer.to("a@example.com")) == 1


def test_同じ接続元から同じアドレスへの1日の上限は_別のアドレスには及ばない(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    make_user(db, email="b@example.com")
    for _ in range(6):
        forgot(client, "a@example.com")
        clock.advance(seconds=600)

    assert forgot(client, "b@example.com").status_code == 200
    assert len(mailer.to("b@example.com")) == 1


def test_同じ接続元から同じアドレスへは_24時間たてばまた送れる(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    for _ in range(5):
        assert forgot(client, "a@example.com").status_code == 200
        clock.advance(seconds=600)
    assert forgot(client, "a@example.com").status_code == 429

    clock.advance(seconds=24 * 60 * 60)
    assert forgot(client, "a@example.com").status_code == 200
    assert len(mailer.to("a@example.com")) == 6


def test_アドレスあたりの上限を超えたら_同じ応答のままメールだけ送らない(
    app: FastAPI, db: Session, mailer: RecordingMailer
) -> None:
    """上限に達したことを応答で知らせない（登録の有無の手がかりにも、締め出しの合図にもしない）。"""
    make_user(db, email="a@example.com")
    responses = []
    for number in range(21):
        source = (f"198.51.100.{number + 1}", 4000)
        with TestClient(app, headers={"Origin": ORIGIN}, client=source) as sender:
            responses.append(forgot(sender, "a@example.com"))

    assert [response.status_code for response in responses] == [200] * 21
    assert responses[-1].json() == {"message": SENT}
    assert len(mailer.to("a@example.com")) == 20


def test_正しいトークンでパスワードが変わり古いセッションは無効になる(
    app: FastAPI, client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    user = make_user(db, email="a@example.com")
    with TestClient(app, headers={"Origin": ORIGIN}) as old_device:
        login_as(old_device, user)
        forgot(client, "a@example.com")

        response = reset(client, token_from(mailer.sent[0].text), "a@example.com")

        assert response.status_code == 200
        assert response.json() == {"message": "パスワードをリセットしました。"}
        assert old_device.get("/api/auth/me").json()["user"] is None
    assert login(client, "a@example.com", NEW_PASSWORD).status_code == 200
    assert login(client, "a@example.com", PASSWORD).status_code == 422


def test_トークンは2回使えない(client: TestClient, db: Session, mailer: RecordingMailer) -> None:
    make_user(db, email="a@example.com")
    forgot(client, "a@example.com")
    token = token_from(mailer.sent[0].text)
    assert reset(client, token, "a@example.com").status_code == 200

    again = reset(client, token, "a@example.com", "another-pass-789")

    assert again.status_code == 422
    assert again.json()["errors"] == {"email": [INVALID]}


def test_60分たったトークンは無効で59分59秒なら有効(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    make_user(db, email="b@example.com")
    forgot(client, "a@example.com")
    clock.advance(seconds=1)
    forgot(client, "b@example.com")
    token_b = token_from(mailer.to("b@example.com")[0].text)
    token_a = token_from(mailer.to("a@example.com")[0].text)

    clock.advance(minutes=59, seconds=59)
    assert reset(client, token_b, "b@example.com").status_code == 200
    assert reset(client, token_a, "a@example.com").status_code == 422


def test_再発行すると古いトークンは無効になる(
    client: TestClient, db: Session, mailer: RecordingMailer, clock: FixedClock
) -> None:
    make_user(db, email="a@example.com")
    forgot(client, "a@example.com")
    clock.advance(seconds=61)
    forgot(client, "a@example.com")
    old_token = token_from(mailer.sent[0].text)
    new_token = token_from(mailer.sent[1].text)

    assert reset(client, old_token, "a@example.com").status_code == 422
    assert reset(client, new_token, "a@example.com").status_code == 200


def test_別人のメールアドレスではトークンを使えない(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    make_user(db, email="a@example.com")
    make_user(db, email="b@example.com")
    forgot(client, "a@example.com")

    response = reset(client, token_from(mailer.sent[0].text), "b@example.com")

    assert response.status_code == 422
    assert response.json()["errors"] == {"email": [INVALID]}
    assert login(client, "b@example.com", PASSWORD).status_code == 200


def test_再設定でも新しいパスワードの決まりを守らせる(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    make_user(db, email="a@example.com")
    forgot(client, "a@example.com")
    token = token_from(mailer.sent[0].text)

    assert reset(client, token, "a@example.com", "short").status_code == 422
    assert reset(client, token, "a@example.com").status_code == 200


def test_メール未確認の会員が再設定するとSNS連携がすべて外れる(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    user = make_user(db, email="a@example.com", verified=False, google_id="g-1", x_id="x-1")
    forgot(client, "a@example.com")

    assert reset(client, token_from(mailer.sent[0].text), "a@example.com").status_code == 200

    db.refresh(user)
    assert (user.google_id, user.line_id, user.x_id) == (None, None, None)


def test_メール確認済みの会員が再設定してもSNS連携は残る(
    client: TestClient, db: Session, mailer: RecordingMailer
) -> None:
    user = make_user(db, email="a@example.com", verified=True, google_id="g-1")
    forgot(client, "a@example.com")

    assert reset(client, token_from(mailer.sent[0].text), "a@example.com").status_code == 200

    db.refresh(user)
    assert user.google_id == "g-1"


def update_password(client: TestClient, current: str, new: str = NEW_PASSWORD):  # noqa: ANN201
    return client.put(
        "/api/auth/password",
        json={"current_password": current, "password": new, "password_confirmation": new},
    )


def test_パスワードを更新すると新しいパスワードでログインでき別端末はログアウトになる(
    app: FastAPI, client: TestClient, db: Session
) -> None:
    user = make_user(db, email="a@example.com")
    login_as(client, user)
    with TestClient(app, headers={"Origin": ORIGIN}) as other_device:
        login_as(other_device, user)

        response = update_password(client, PASSWORD)

        assert response.status_code == 200
        assert client.get("/api/auth/me").json()["user"]["id"] == user.id
        assert other_device.get("/api/auth/me").json()["user"] is None
        assert login(other_device, "a@example.com", NEW_PASSWORD).status_code == 200
        assert login(other_device, "a@example.com", PASSWORD).status_code == 422


def test_現在のパスワードが違えば422(client: TestClient, db: Session) -> None:
    user = make_user(db, email="a@example.com")
    login_as(client, user)

    response = update_password(client, "wrong-password")

    assert response.status_code == 422
    assert response.json()["errors"] == {"current_password": ["パスワードが正しくありません。"]}
    assert login(client, "a@example.com", PASSWORD).status_code == 200


def test_現在のパスワードを6回続けて間違えると429(client: TestClient, db: Session) -> None:
    user = make_user(db)
    login_as(client, user)

    for _ in range(5):
        assert update_password(client, "wrong-password").status_code == 422
    assert update_password(client, PASSWORD).status_code == 429


def test_SNSだけの会員はパスワードを更新できない(client: TestClient, db: Session) -> None:
    user = make_user(db, password=None, google_id="g-1")
    login_as(client, user)

    assert update_password(client, "anything-123").status_code == 403


def test_未ログインではパスワードを更新できない(client: TestClient) -> None:
    assert update_password(client, PASSWORD).status_code == 401
