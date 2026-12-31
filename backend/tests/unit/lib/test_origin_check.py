import pytest

from app.lib.origin_check import is_request_origin_allowed

APP = "https://epimaker.example"


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_更新系は同じオリジンなら通す(method: str) -> None:
    assert is_request_origin_allowed(method, APP, APP) is True


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_更新系は別オリジンを拒否する(method: str) -> None:
    assert is_request_origin_allowed(method, "https://evil.example", APP) is False


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_更新系はOriginが無ければ拒否する(method: str) -> None:
    assert is_request_origin_allowed(method, None, APP) is False


def test_スキームやポートが違えば別オリジンとして拒否する() -> None:
    assert is_request_origin_allowed("POST", "http://epimaker.example", APP) is False
    assert is_request_origin_allowed("POST", "https://epimaker.example:8443", APP) is False


@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS"])
def test_読み取りは検査しない(method: str) -> None:
    assert is_request_origin_allowed(method, None, APP) is True
    assert is_request_origin_allowed(method, "https://evil.example", APP) is True
