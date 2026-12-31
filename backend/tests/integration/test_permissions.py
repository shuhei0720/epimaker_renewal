"""権限の一覧表：全APIを4種類の利用者で呼び、凡例どおりに許可・拒否されることを確かめる。

G=だれでも、U=ログイン必須、V=利用開始済み必須、A=管理者のみ。
"""

import re
from collections.abc import Iterable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.support.factories import login_as, make_user

MATRIX: list[tuple[str, str, str]] = [
    ("GET", "/api/health", "G"),
    ("POST", "/api/auth/register", "G"),
    ("POST", "/api/auth/login", "G"),
    ("POST", "/api/auth/logout", "U"),
    ("GET", "/api/auth/me", "G"),
    ("GET", "/api/auth/providers", "G"),
    ("POST", "/api/auth/verify-email", "U"),
    ("POST", "/api/auth/verification-notification", "U"),
    ("POST", "/api/auth/forgot-password", "G"),
    ("POST", "/api/auth/reset-password", "G"),
    ("PUT", "/api/auth/password", "U"),
    ("GET", "/api/auth/{provider}/redirect", "G"),
    ("GET", "/api/auth/{provider}/callback", "G"),
    ("GET", "/api/episodes", "V"),
    ("GET", "/api/episodes/ranking", "V"),
    ("GET", "/api/episodes/mine", "V"),
    ("GET", "/api/episodes/commented", "V"),
    ("GET", "/api/episodes/liked", "V"),
    ("POST", "/api/episodes", "V"),
    ("GET", "/api/episodes/{episode_id}", "V"),
    ("PATCH", "/api/episodes/{episode_id}", "V"),
    ("DELETE", "/api/episodes/{episode_id}", "V"),
    ("PUT", "/api/episodes/{episode_id}/visibility", "V"),
    ("PUT", "/api/episodes/{episode_id}/like", "V"),
    ("DELETE", "/api/episodes/{episode_id}/like", "V"),
    ("GET", "/api/episodes/{episode_id}/comments", "V"),
    ("POST", "/api/episodes/{episode_id}/comments", "V"),
    ("DELETE", "/api/comments/{comment_id}", "V"),
    ("POST", "/api/ai/episode", "V"),
    ("GET", "/api/users/{user_id}", "U"),
    ("GET", "/api/users/{user_id}/episodes", "U"),
    ("GET", "/api/users/{user_id}/liked-episodes", "U"),
    ("GET", "/api/users/{user_id}/commented-episodes", "U"),
    ("GET", "/api/users/{user_id}/avatar", "G"),
    ("GET", "/api/profile", "U"),
    ("PATCH", "/api/profile", "U"),
    ("GET", "/api/admin/users", "A"),
    ("GET", "/api/admin/users/{user_id}", "A"),
    ("PATCH", "/api/admin/users/{user_id}", "A"),
    ("DELETE", "/api/admin/users/{user_id}", "A"),
    ("PUT", "/api/admin/users/{user_id}/roles/{role_id}", "A"),
    ("DELETE", "/api/admin/users/{user_id}/roles/{role_id}", "A"),
    ("POST", "/api/contact", "G"),
    ("GET", "/sitemap.xml", "G"),
]

# 利用者の種類ごとの期待：(状態コード, エラーコード)。None は「認証・認可では拒否されない」
EXPECTED = {
    "G": {"guest": None, "unactivated": None, "member": None, "admin": None},
    "U": {"guest": (401, "unauthenticated"), "unactivated": None, "member": None, "admin": None},
    "V": {
        "guest": (401, "unauthenticated"),
        "unactivated": (403, "email_unverified"),
        "member": None,
        "admin": None,
    },
    "A": {
        "guest": (401, "unauthenticated"),
        "unactivated": (403, "email_unverified"),
        "member": (403, "forbidden"),
        "admin": None,
    },
}


def concrete(path: str) -> str:
    """実在しないIDを入れる（許可された場合も、何も書き換えずに 404 で終わる）。"""
    path = path.replace("{provider}", "google")
    return re.sub(r"\{[a-z_]+\}", "999999", path)


def api_routes(routes: Iterable[object]) -> Iterator[APIRoute]:
    """取り込んだルーターの中までたどって、APIのルートをすべて取り出す。"""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        included = getattr(route, "original_router", None)
        if included is not None:
            yield from api_routes(included.routes)


def test_一覧表はアプリの全ルートと一致する(app: FastAPI) -> None:
    """APIを足したのにこの表へ書き忘れると失敗する（権限の確認漏れを防ぐ）。"""
    registered = {
        (method, route.path)
        for route in api_routes(app.routes)
        for method in route.methods - {"HEAD", "OPTIONS"}
    }
    assert len(registered) > 40
    assert registered == {(method, path) for method, path, _ in MATRIX}


@pytest.mark.parametrize("who", ["guest", "unactivated", "member", "admin"])
@pytest.mark.parametrize(("method", "path", "level"), MATRIX, ids=lambda value: str(value))
def test_権限の一覧表どおりに許可と拒否が決まる(
    client: TestClient, db: Session, method: str, path: str, level: str, who: str
) -> None:
    if who == "unactivated":
        login_as(client, make_user(db, verified=False))
    elif who == "member":
        login_as(client, make_user(db))
    elif who == "admin":
        login_as(client, make_user(db, admin=True))

    response = client.request(method, concrete(path), follow_redirects=False)

    expected = EXPECTED[level][who]
    if expected is None:
        # 許可されているはず：認証・認可で断られず、処理が落ちてもいない
        assert response.status_code not in (401, 403), response.text
        assert response.status_code < 500, response.text
    else:
        assert (response.status_code, response.json()["code"]) == expected
