from fastapi import Response

from app.features.auth.session import COOKIE_NAME, end_session, start_session
from app.features.users.models import User
from app.lib.config import Settings
from tests.support.clock import NOW


def settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, secret_key="k" * 32, **overrides)


def member() -> User:
    return User(id=1, session_version=1)


def cookie(response: Response) -> str:
    return response.headers["set-cookie"].lower()


def test_本番ではCookieにSecureを付ける() -> None:
    response = Response()
    start_session(response, settings(vercel_env="production"), member(), remember=False, now=NOW)
    assert "secure" in cookie(response)
    assert "httponly" in cookie(response)
    assert "samesite=lax" in cookie(response)


def test_開発環境ではSecureを付けない() -> None:
    response = Response()
    # 環境を明示する（未設定は本番扱いなので、実行時の環境変数に結果を左右させない）
    start_session(response, settings(app_env="development"), member(), remember=False, now=NOW)
    assert "secure" not in cookie(response)


def test_ログアウトではCookieを空にして即時に失効させる() -> None:
    response = Response()
    end_session(response, settings())
    header = cookie(response)
    assert header.startswith(f'{COOKIE_NAME}=""') or header.startswith(f"{COOKIE_NAME}=;")
    assert "max-age=0" in header
