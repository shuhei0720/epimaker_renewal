from datetime import UTC, datetime, timedelta

from app.lib.signed_tokens import issue_token, read_token

KEY = "k" * 32
NOW = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)


def issue(**claims: object) -> str:
    return issue_token(KEY, "verify_email", claims, ttl=timedelta(minutes=60), now=NOW)


def test_発行した内容を読み取れる() -> None:
    token = issue(uid=7, email="a@example.com")
    claims = read_token(KEY, "verify_email", token, now=NOW)
    assert claims is not None
    assert claims["uid"] == 7
    assert claims["email"] == "a@example.com"


def test_発行から59分59秒は有効() -> None:
    later = NOW + timedelta(minutes=59, seconds=59)
    assert read_token(KEY, "verify_email", issue(uid=1), now=later) is not None


def test_発行から60分ちょうどは無効() -> None:
    later = NOW + timedelta(minutes=60)
    assert read_token(KEY, "verify_email", issue(uid=1), now=later) is None


def test_改ざんされたトークンは無効() -> None:
    token = issue(uid=1)
    head, payload, signature = token.split(".")
    tampered = ".".join([head, payload[:-2] + ("AA" if payload[-2:] != "AA" else "BB"), signature])
    assert read_token(KEY, "verify_email", tampered, now=NOW) is None


def test_用途の違うトークンは無効() -> None:
    assert read_token(KEY, "session", issue(uid=1), now=NOW) is None


def test_別の鍵で署名したトークンは無効() -> None:
    assert read_token("x" * 32, "verify_email", issue(uid=1), now=NOW) is None


def test_トークンでない文字列は無効() -> None:
    assert read_token(KEY, "verify_email", "not-a-token", now=NOW) is None
    assert read_token(KEY, "verify_email", "", now=NOW) is None
