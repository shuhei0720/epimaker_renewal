"""SNSログイン後の行き先（AUTH-08）。サイト内のパスだけを受け付ける。"""

import pytest

from app.features.oauth.next_path import HOME_PATH, safe_next_path


@pytest.mark.parametrize(
    "value",
    [
        "/episode/12",
        "/episode?page=2&sort=likes",
        "/profile",
        "/user/3#comments",
        "/verify-email/abc.def",
        "/episode?q=%E7%8C%AB",
        "/episode?q=猫",
        "/episode?q=100%25&from=/api/x",
        "/episode/v1.2",
        "/apiary",
        "/" + "a" * 511,
        "/" + "猫" * 170,
    ],
)
def test_サイト内のパスはそのまま返す(value: str) -> None:
    assert safe_next_path(value) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "episode/12",
        "https://evil.example/",
        "//evil.example/",
        "/\\evil.example/",
        "/episode\\..\\x",
        "/episode\n/x",
        "/episode\tx",
        "/episode\x7f",
        "javascript:alert(1)",
        "/" + "a" * 512,
        "/" + "猫" * 171,
    ],
)
def test_サイトの外へ出うる値や長すぎる値は_みんなの投稿に置き換える(value: str | None) -> None:
    assert safe_next_path(value) == HOME_PATH


@pytest.mark.parametrize(
    "value",
    [
        "/login",
        "/login?next=/episode/1",
        "/register",
        "/register/",
        "/forgot-password",
        "/reset-password/some-token?email=a%40example.com",
    ],
)
def test_ログイン済みでは開けない画面は_みんなの投稿に置き換える(value: str) -> None:
    assert safe_next_path(value) == HOME_PATH


@pytest.mark.parametrize(
    "value",
    [
        "/api",
        "/api/auth/line/redirect",
        "/API/profile",
        "/api?x=1",
    ],
)
def test_APIのURLは行き先にしない(value: str) -> None:
    """ブラウザが直接開くので、別のSNSの認可を続けて始めさせたり、JSON を見せたりしない。"""
    assert safe_next_path(value) == HOME_PATH


@pytest.mark.parametrize(
    "value",
    [
        "/./api/auth/line/redirect",
        "/episode/../api/profile",
        "/episode/..",
        "/%2e/api/profile",
        "/%2E%2e/api/profile",
        "/%61pi/auth/line/redirect",
        "/episode/%31",
    ],
)
def test_ブラウザやサーバーが別のパスに読み替える書き方は受け付けない(value: str) -> None:
    assert safe_next_path(value) == HOME_PATH


def test_ログイン画面と名前が似ているだけのパスは通す() -> None:
    assert safe_next_path("/login-history") == "/login-history"
