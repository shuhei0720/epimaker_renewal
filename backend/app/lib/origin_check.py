"""CSRF 対策：更新系リクエストの Origin が自サイトと一致することを確かめる。"""

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_request_origin_allowed(method: str, origin: str | None, app_origin: str) -> bool:
    if method.upper() not in UNSAFE_METHODS:
        return True
    return origin is not None and origin == app_origin
