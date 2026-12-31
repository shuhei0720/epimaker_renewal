"""SNSログイン（AUTH-07、D-07・D-08）。各社へのHTTPだけを差し替える。"""

import base64
from collections.abc import Iterator
from urllib.parse import parse_qs, quote, urlsplit

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.features.oauth import service as oauth_service
from app.features.oauth.dependencies import get_oauth_http
from app.features.oauth.pkce import challenge_for
from app.features.users.models import User
from app.lib.config import get_settings
from tests.support.environment import ORIGIN
from tests.support.factories import PASSWORD, login_as, make_user

SESSION_COOKIE = "epimaker_session"
STATE_COOKIE = "epimaker_oauth"
AUTHORIZE_URLS = {
    "google": "https://accounts.google.com/o/oauth2/v2/auth",
    "line": "https://access.line.me/oauth2/v2.1/authorize",
    "x": "https://x.com/i/oauth2/authorize",
}


class FakeProviders:
    """Google・LINE・X のトークン発行とプロフィール取得の代役。"""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.token_status = 200
        self.profile_status = 200
        self.network_down = False
        self.expected_nonce: str | None = None
        self.google = {"sub": "g-100", "name": "グーグル太郎", "email": "taro@example.com"}
        self.google["email_verified"] = True
        self.line = {"sub": "l-100", "name": "ライン花子"}
        self.x = {"id": "x-100", "name": "エックス次郎", "username": "jiro"}

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.network_down:
            raise httpx.ConnectError("unreachable", request=request)
        url = str(request.url).split("?")[0]
        form = parse_qs(request.content.decode())
        if url in (
            "https://oauth2.googleapis.com/token",
            "https://api.line.me/oauth2/v2.1/token",
            "https://api.x.com/2/oauth2/token",
        ):
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={"access_token": "token-1", "id_token": "id-token-1"})
        if self.profile_status != 200:
            return httpx.Response(self.profile_status, json={"error": "nope"})
        if url == "https://openidconnect.googleapis.com/v1/userinfo":
            assert request.headers["authorization"] == "Bearer token-1"
            return httpx.Response(200, json=self.google)
        if url == "https://api.line.me/oauth2/v2.1/verify":
            if form["id_token"] != ["id-token-1"] or form["nonce"] != [self.expected_nonce]:
                return httpx.Response(400, json={"error": "invalid_request"})
            return httpx.Response(200, json=self.line)
        if url == "https://api.x.com/2/users/me":
            assert request.headers["authorization"] == "Bearer token-1"
            return httpx.Response(200, json={"data": self.x})
        return httpx.Response(404, json={})

    def token_request(self) -> tuple[httpx.Request, dict[str, list[str]]]:
        request = next(r for r in self.requests if str(r.url).endswith("/token"))
        return request, parse_qs(request.content.decode())


@pytest.fixture
def providers(app: FastAPI) -> FakeProviders:
    fake = FakeProviders()

    def override() -> Iterator[httpx.Client]:
        with httpx.Client(transport=httpx.MockTransport(fake.handler)) as http:
            yield http

    app.dependency_overrides[get_oauth_http] = override
    return fake


def start(
    client: TestClient, provider: str, next_path: str | None = None
) -> tuple[httpx.Response, dict[str, str]]:
    params = {} if next_path is None else {"next": next_path}
    response = client.get(f"/api/auth/{provider}/redirect", params=params, follow_redirects=False)
    query = parse_qs(urlsplit(response.headers["location"]).query)
    return response, {key: values[0] for key, values in query.items()}


def finish(client: TestClient, provider: str, **params: str) -> httpx.Response:
    return client.get(f"/api/auth/{provider}/callback", params=params, follow_redirects=False)


def sign_in(
    client: TestClient, providers: FakeProviders, provider: str, next_path: str | None = None
) -> httpx.Response:
    """認可画面への移動から戻りまでを通しで行う。"""
    client.cookies.delete(SESSION_COOKIE)
    _, query = start(client, provider, next_path)
    providers.expected_nonce = query.get("nonce")
    return finish(client, provider, code="code-1", state=query["state"])


def me(client: TestClient) -> dict | None:
    return client.get("/api/auth/me").json()["user"]


def users(db: Session) -> list[User]:
    db.expire_all()
    return list(db.scalars(select(User).order_by(User.id)))


def assert_failed(response: httpx.Response, provider: str, client: TestClient) -> None:
    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/login?error={provider}"
    assert SESSION_COOKIE not in response.headers.get("set-cookie", "")
    assert me(client) is None


@pytest.mark.parametrize("provider", ["google", "line", "x"])
def test_認可画面へstateとPKCEつきで移しCookieを付ける(client: TestClient, provider: str) -> None:
    response, query = start(client, provider)

    assert response.status_code == 302
    assert response.headers["location"].startswith(AUTHORIZE_URLS[provider] + "?")
    assert query["response_type"] == "code"
    assert query["client_id"] == f"{provider}-client"
    assert query["redirect_uri"] == f"{ORIGIN}/api/auth/{provider}/callback"
    assert len(query["state"]) >= 32
    assert query["code_challenge_method"] == "S256"
    assert len(query["code_challenge"]) == 43
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{STATE_COOKIE}=")
    assert "httponly" in cookie and "samesite=lax" in cookie and "max-age=600" in cookie
    assert "secret" not in response.headers["location"]


def test_プロバイダごとに必要な範囲だけを求める(client: TestClient) -> None:
    assert start(client, "google")[1]["scope"] == "openid profile email"
    line = start(client, "line")[1]
    assert line["scope"] == "profile openid"
    assert len(line["nonce"]) >= 32
    assert start(client, "x")[1]["scope"] == "tweet.read users.read"


def test_stateは毎回変わる(client: TestClient) -> None:
    assert start(client, "google")[1]["state"] != start(client, "google")[1]["state"]


def test_Googleで初めてログインすると会員ができみんなの投稿へ移る(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    response = sign_in(client, providers, "google")

    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/episode"
    cookies = response.headers.get_list("set-cookie")
    session = next(c for c in cookies if c.startswith(f"{SESSION_COOKIE}="))
    assert "max-age" not in session.lower() and "httponly" in session.lower()
    cleared = next(c for c in cookies if c.startswith(f"{STATE_COOKIE}="))
    assert "max-age=0" in cleared.lower()
    account = me(client)
    assert account is not None
    assert account["name"] == "グーグル太郎"
    assert account["email"] == "taro@example.com"
    assert account["email_verified"] is True
    assert account["is_activated"] is True
    assert account["has_password"] is False
    assert account["is_admin"] is False
    created = users(db)[0]
    assert created.google_id == "g-100" and created.password_hash is None
    assert client.get("/api/episodes").status_code == 200


def test_トークンの取得には認可コードとPKCEの検証値を送る(
    client: TestClient, providers: FakeProviders
) -> None:
    client.cookies.delete(SESSION_COOKIE)
    _, query = start(client, "google")
    finish(client, "google", code="code-1", state=query["state"])

    _, form = providers.token_request()
    assert form["grant_type"] == ["authorization_code"]
    assert form["code"] == ["code-1"]
    assert form["redirect_uri"] == [f"{ORIGIN}/api/auth/google/callback"]
    assert form["client_id"] == ["google-client"]
    assert form["client_secret"] == ["google-secret"]
    assert challenge_for(form["code_verifier"][0]) == query["code_challenge"]


def test_同じSNSのIDで2回目は同じ会員でログインする(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    sign_in(client, providers, "google")
    first = me(client)
    providers.google["name"] = "名前を変えた"
    sign_in(client, providers, "google")

    assert me(client)["id"] == first["id"]
    assert me(client)["name"] == "グーグル太郎"
    assert len(users(db)) == 1


def test_確認済みのメールアドレスが一致する確認済みの会員に紐づく(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    existing = make_user(db, email="taro@example.com")

    response = sign_in(client, providers, "google")

    assert response.headers["location"] == f"{ORIGIN}/episode"
    assert me(client)["id"] == existing.id
    assert me(client)["has_password"] is True
    assert [user.google_id for user in users(db)] == ["g-100"]


def test_相手がメール未確認なら紐づけずアドレスを外して新しい会員を作る(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    squatter = make_user(db, email="taro@example.com", verified=False)

    sign_in(client, providers, "google")

    account = me(client)
    assert account["id"] != squatter.id
    assert account["email"] == "taro@example.com" and account["email_verified"] is True
    old, new = users(db)
    assert (old.id, old.email, old.google_id) == (squatter.id, None, None)
    assert new.google_id == "g-100"


def test_メールアドレスを先回りで押さえても他人の会員は引き継げない(
    app: FastAPI, client: TestClient, db: Session, providers: FakeProviders
) -> None:
    """攻撃の再現：Google連携済みの会員が、被害者のアドレスへ変更して待ち伏せる。"""
    attacker = make_user(db, email="attacker@example.com", google_id="g-100")
    login_as(client, attacker)
    changed = client.patch(
        "/api/profile",
        data={"name": "攻撃者", "email": "victim@example.com", "current_password": PASSWORD},
    )
    assert changed.status_code == 200

    providers.x["confirmed_email"] = "victim@example.com"
    with TestClient(app, headers={"Origin": ORIGIN}) as victim_browser:
        sign_in(victim_browser, providers, "x")
        victim = me(victim_browser)

    assert victim["id"] != attacker.id
    assert victim["email"] == "victim@example.com"
    sign_in(client, providers, "google")
    assert me(client)["id"] == attacker.id
    assert me(client)["email"] is None
    by_id = {user.id: user for user in users(db)}
    assert by_id[victim["id"]].google_id is None
    assert by_id[attacker.id].x_id is None


def test_email_verifiedが偽ならメールアドレスを保存せず紐づけもしない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    existing = make_user(db, email="taro@example.com")
    providers.google["email_verified"] = False

    sign_in(client, providers, "google")

    account = me(client)
    assert account["id"] != existing.id
    assert account["email"] is None
    assert account["is_activated"] is True
    assert len(users(db)) == 2


def test_LINEはメールアドレスを保存せず同じアドレスの会員とも別になる(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    existing = make_user(db, email="hanako@example.com")
    providers.line["email"] = "hanako@example.com"

    response = sign_in(client, providers, "line")

    assert response.headers["location"] == f"{ORIGIN}/episode"
    account = me(client)
    assert account["id"] != existing.id
    assert (account["name"], account["email"]) == ("ライン花子", None)
    assert users(db)[1].line_id == "l-100"


def test_LINEのIDトークンはnonceつきで検証する(
    client: TestClient, providers: FakeProviders
) -> None:
    _, query = start(client, "line")
    providers.expected_nonce = "someone-elses-nonce"

    response = finish(client, "line", code="code-1", state=query["state"])

    assert_failed(response, "line", client)


def test_メールアドレスなしの会員を2人作れる(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    sign_in(client, providers, "line")
    providers.line = {"sub": "l-200", "name": "別の人"}
    sign_in(client, providers, "line")

    assert [(user.line_id, user.email) for user in users(db)] == [("l-100", None), ("l-200", None)]


def test_Xは基本認証でトークンを取り確認済みメールがあれば保存する(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    providers.x["confirmed_email"] = "Jiro@Example.com"

    response = sign_in(client, providers, "x")

    assert response.headers["location"] == f"{ORIGIN}/episode"
    request, form = providers.token_request()
    expected = base64.b64encode(b"x-client:x-secret").decode()
    assert request.headers["authorization"] == f"Basic {expected}"
    assert "client_secret" not in form
    assert challenge_for(form["code_verifier"][0])
    account = me(client)
    assert (account["name"], account["email"]) == ("エックス次郎", "jiro@example.com")
    assert users(db)[0].x_id == "x-100"


def test_Xで確認済みメールが返らなければメールアドレスなしの会員になる(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    sign_in(client, providers, "x")
    assert me(client)["email"] is None
    assert me(client)["is_activated"] is True


def test_紐づけ先が同じプロバイダの別IDを持っていればログインさせない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    make_user(db, email="taro@example.com", google_id="g-someone-else")

    response = sign_in(client, providers, "google")

    assert_failed(response, "google", client)
    assert [user.google_id for user in users(db)] == ["g-someone-else"]


def with_settings(app: FastAPI, **overrides: str) -> None:
    settings = get_settings().model_copy(update=overrides)
    app.dependency_overrides[get_settings] = lambda: settings


def test_確認済みメールが設定と一致すれば最初の管理者になる(
    app: FastAPI, client: TestClient, db: Session, providers: FakeProviders
) -> None:
    with_settings(app, initial_admin_email="taro@example.com")
    sign_in(client, providers, "google")
    assert me(client)["is_admin"] is True


def test_LINEで作った会員は最初の管理者の設定と関係なく管理者にならない(
    app: FastAPI, client: TestClient, db: Session, providers: FakeProviders
) -> None:
    with_settings(app, initial_admin_email="hanako@example.com")
    providers.line["email"] = "hanako@example.com"
    sign_in(client, providers, "line")
    assert me(client)["is_admin"] is False


def test_利用者が拒否した場合はログイン画面へ戻しプロバイダの文言を流さない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    _, query = start(client, "google")

    response = finish(
        client,
        "google",
        error="access_denied",
        error_description="<script>alert(1)</script>",
        state=query["state"],
    )

    assert_failed(response, "google", client)
    assert providers.requests == []
    assert users(db) == []


def test_拒否の印があればcodeが付いていてもトークンを取りに行かない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    _, query = start(client, "google")

    response = finish(client, "google", error="access_denied", code="code-1", state=query["state"])

    assert_failed(response, "google", client)
    assert providers.requests == []


def test_stateが一致しなければ失敗しトークンを取りに行かない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    start(client, "google")

    response = finish(client, "google", code="code-1", state="forged-state")

    assert_failed(response, "google", client)
    assert providers.requests == []


def test_stateのCookieが無ければ失敗する(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    _, query = start(client, "google")
    client.cookies.delete(STATE_COOKIE)

    response = finish(client, "google", code="code-1", state=query["state"])

    assert_failed(response, "google", client)
    assert providers.requests == []


def test_別のプロバイダで始めたstateは使えない(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    _, query = start(client, "google")

    response = finish(client, "line", code="code-1", state=query["state"])

    assert_failed(response, "line", client)
    assert providers.requests == []


def test_stateは1回しか使えない(client: TestClient, db: Session, providers: FakeProviders) -> None:
    _, query = start(client, "google")
    finish(client, "google", code="code-1", state=query["state"])
    client.cookies.delete(SESSION_COOKIE)

    again = finish(client, "google", code="code-1", state=query["state"])

    assert_failed(again, "google", client)


def test_codeが無ければ失敗する(client: TestClient, providers: FakeProviders) -> None:
    _, query = start(client, "google")
    assert_failed(finish(client, "google", state=query["state"]), "google", client)


@pytest.mark.parametrize("provider", ["google", "line", "x"])
def test_トークン交換に失敗したらログイン画面へ戻す(
    client: TestClient, db: Session, providers: FakeProviders, provider: str
) -> None:
    providers.token_status = 400

    assert_failed(sign_in(client, providers, provider), provider, client)
    assert users(db) == []


@pytest.mark.parametrize("provider", ["google", "line", "x"])
def test_プロフィール取得に失敗したらログイン画面へ戻す(
    client: TestClient, db: Session, providers: FakeProviders, provider: str
) -> None:
    providers.profile_status = 500

    assert_failed(sign_in(client, providers, provider), provider, client)
    assert users(db) == []


def test_プロバイダにつながらなければログイン画面へ戻す(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    providers.network_down = True
    assert_failed(sign_in(client, providers, "google"), "google", client)


def test_戻りの処理で想定外の失敗が起きても_ログイン画面へ戻す(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ブラウザが直接開くURLなので、エラーの JSON をそのまま見せない。"""

    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("database is down")

    monkeypatch.setattr(oauth_service, "complete", explode)

    assert_failed(finish(client, "google", code="c", state="s"), "google", client)


def test_プロフィールにIDが無ければ失敗する(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    del providers.google["sub"]
    assert_failed(sign_in(client, providers, "google"), "google", client)
    assert users(db) == []


def test_設定が無いプロバイダは認可画面へ移さずログイン画面へ戻す(
    app: FastAPI, client: TestClient, providers: FakeProviders
) -> None:
    with_settings(app, google_client_id="", google_client_secret="")

    response = client.get("/api/auth/google/redirect", follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/login?error=google"
    assert_failed(finish(client, "google", code="c", state="s"), "google", client)


@pytest.mark.parametrize("path", ["redirect", "callback"])
def test_知らないプロバイダは404(client: TestClient, path: str) -> None:
    response = client.get(f"/api/auth/facebook/{path}", follow_redirects=False)
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_名前が空なら既定の名前で会員を作る(
    client: TestClient, db: Session, providers: FakeProviders
) -> None:
    providers.x = {"id": "x-300", "name": "   "}
    sign_in(client, providers, "x")
    assert me(client)["name"] == "Xユーザー"


@pytest.mark.parametrize("provider", ["google", "line", "x"])
def test_開こうとしていたページを渡すと_ログイン後にそのページへ移る(
    client: TestClient, providers: FakeProviders, provider: str
) -> None:
    """共有されたURLから来た人が、SNSでログインしても目的のページを見失わないこと（AUTH-08）。"""
    response = sign_in(client, providers, provider, "/episode/12")

    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/episode/12"
    assert me(client) is not None


def test_行き先のクエリは_元のままの形で引き継ぐ(
    client: TestClient, providers: FakeProviders
) -> None:
    response = sign_in(client, providers, "google", "/episode?page=2&q=%E7%8C%AB")

    assert response.headers["location"] == f"{ORIGIN}/episode?page=2&q=%E7%8C%AB"


@pytest.mark.parametrize(
    "next_path",
    [
        "https://evil.example/",
        "//evil.example/",
        "/\\evil.example/",
        "/login?error=google",
        "/register",
        "/" + "a" * 2000,
        "/" + "\x7f" * 500,
        "/api/auth/line/redirect",
        "/./api/profile",
    ],
)
def test_サイトの外やログイン画面を指す行き先は_みんなの投稿に置き換える(
    client: TestClient, providers: FakeProviders, next_path: str
) -> None:
    response = sign_in(client, providers, "google", next_path)

    assert response.status_code == 302
    assert response.headers["location"] == f"{ORIGIN}/episode"
    assert me(client) is not None


def test_失敗して戻るときも_行き先を持ち帰る(client: TestClient, providers: FakeProviders) -> None:
    """もう一度ログインし直したときに、開こうとしていたページへ戻れること。"""
    _, query = start(client, "line", "/episode/12?from=share")

    response = finish(client, "line", error="access_denied", state=query["state"])

    assert response.status_code == 302
    assert response.headers["location"] == (
        f"{ORIGIN}/login?error=line&next=%2Fepisode%2F12%3Ffrom%3Dshare"
    )
    assert me(client) is None


def test_設定されていないSNSで失敗するときも_行き先を持ち帰る(
    app: FastAPI, client: TestClient
) -> None:
    with_settings(app, google_client_id="")

    response = client.get(
        "/api/auth/google/redirect", params={"next": "/episode/12"}, follow_redirects=False
    )

    assert response.headers["location"] == f"{ORIGIN}/login?error=google&next=%2Fepisode%2F12"


def test_ほかのSNSで始めた行き先は_失敗して戻るときに引き継がない(
    client: TestClient, providers: FakeProviders
) -> None:
    _, query = start(client, "google", "/episode/12")

    response = finish(client, "line", code="code-1", state=query["state"])

    assert response.headers["location"] == f"{ORIGIN}/login?error=line"


@pytest.mark.parametrize("next_path", ["/" + "a" * 511, "/" + "é" * 255, "/" + "猫" * 170])
def test_いちばん長い行き先でも_Cookieは4KBに収まり_往復できる(
    client: TestClient, providers: FakeProviders, next_path: str
) -> None:
    """Cookie が大きすぎるとブラウザが捨ててしまい、ログインそのものが失敗する。"""
    response, query = start(client, "line", next_path)
    cookie = next(
        c for c in response.headers.get_list("set-cookie") if c.startswith(f"{STATE_COOKIE}=")
    )
    assert len(cookie.encode()) < 4096

    providers.expected_nonce = query.get("nonce")
    finished = finish(client, "line", code="code-1", state=query["state"])
    assert urlsplit(finished.headers["location"]).path == quote(next_path)
    assert me(client) is not None


def test_stateが合わずに戻るときも_行き先を持ち帰る(
    client: TestClient, providers: FakeProviders
) -> None:
    start(client, "google", "/episode/12")

    response = finish(client, "google", code="code-1", state="someone-elses-state")

    assert response.headers["location"] == f"{ORIGIN}/login?error=google&next=%2Fepisode%2F12"
    assert me(client) is None


def test_想定外の失敗で戻るときも_行き先を持ち帰る(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, query = start(client, "google", "/episode/12")

    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("database is down")

    monkeypatch.setattr(oauth_service, "complete", explode)
    response = finish(client, "google", code="code-1", state=query["state"])

    assert response.headers["location"] == f"{ORIGIN}/login?error=google&next=%2Fepisode%2F12"
    assert me(client) is None


ALL_UNSET = {
    "google_client_id": "",
    "google_client_secret": "",
    "line_client_id": "",
    "line_client_secret": "",
    "x_client_id": "",
    "x_client_secret": "",
}


def test_設定済みのSNSだけを_決まった順で返す(app: FastAPI, client: TestClient) -> None:
    """画面は、この一覧にあるSNSのボタンだけを出す（設定の無いSNSは押しても必ず失敗するため）。"""
    assert client.get("/api/auth/providers").json() == {"providers": ["google", "line", "x"]}

    with_settings(app, line_client_id="")
    assert client.get("/api/auth/providers").json() == {"providers": ["google", "x"]}

    # ID とシークレットの両方がそろって初めて「設定済み」
    with_settings(app, google_client_secret="", x_client_id="")
    assert client.get("/api/auth/providers").json() == {"providers": ["line"]}


def test_SNSがどれも設定されていなければ_空の一覧を返す(app: FastAPI, client: TestClient) -> None:
    with_settings(app, **ALL_UNSET)

    response = client.get("/api/auth/providers")

    assert response.status_code == 200
    assert response.json() == {"providers": []}


def test_SNSの一覧に_クライアントIDやシークレットを含めない(client: TestClient) -> None:
    response = client.get("/api/auth/providers")

    assert response.status_code == 200
    for name in ("google", "line", "x"):
        assert f"{name}-client" not in response.text
        assert f"{name}-secret" not in response.text


def test_一覧に無いSNSは_押されても認可画面へ移さない(app: FastAPI, client: TestClient) -> None:
    """一覧（ボタンを出すかどうか）と、実際に始められるかどうかが食い違わないこと。"""
    with_settings(app, x_client_id="", x_client_secret="")
    listed = client.get("/api/auth/providers").json()["providers"]

    for provider in ("google", "line", "x"):
        response = client.get(f"/api/auth/{provider}/redirect", follow_redirects=False)
        starts = response.headers["location"].startswith(AUTHORIZE_URLS[provider])
        assert starts == (provider in listed)
