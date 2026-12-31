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


def test_ログイン画面と名前が似ているだけのパスは通す() -> None:
    assert safe_next_path("/login-history") == "/login-history"
