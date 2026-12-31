"""複数の結合テストで使う、API の呼び出しと応答の読み取り。"""

import httpx
from fastapi.testclient import TestClient

from tests.support.factories import PASSWORD


def login(
    client: TestClient, email: str, password: str = PASSWORD, **extra: object
) -> httpx.Response:
    return client.post("/api/auth/login", json={"email": email, "password": password, **extra})


def titles(response: httpx.Response) -> list[str]:
    return [item["title"] for item in response.json()["items"]]
