from datetime import timedelta

from app.features.oauth.state_cookie import SavedState, issue_state, read_state
from app.lib.config import Settings
from tests.unit.features.auth.constants import NOW

SETTINGS = Settings(_env_file=None, secret_key="k" * 32)
STATE = SavedState(provider="google", state="st", verifier="ve", nonce="no")


def test_発行した値を読み戻せる() -> None:
    token = issue_state(SETTINGS, STATE, now=NOW)
    assert read_state(SETTINGS, token, now=NOW + timedelta(minutes=9, seconds=59)) == STATE


def test_行き先も読み戻せる() -> None:
    saved = SavedState(
        provider="x", state="st", verifier="ve", nonce="no", next_path="/episode/12?a=1"
    )
    token = issue_state(SETTINGS, saved, now=NOW)
    assert read_state(SETTINGS, token, now=NOW) == saved


def test_行き先を指定しなければ_みんなの投稿になる() -> None:
    assert STATE.next_path == "/episode"


def test_行き先の無い値や_サイトの外を指す値は_みんなの投稿として読む() -> None:
    from app.features.oauth.state_cookie import PURPOSE, TTL
    from app.lib.signed_tokens import issue_token

    claims = {"provider": "google", "state": "st", "verifier": "ve", "nonce": "no"}
    without_next = issue_token(SETTINGS.signing_key, PURPOSE, claims, ttl=TTL, now=NOW)
    outside = issue_token(
        SETTINGS.signing_key, PURPOSE, {**claims, "next_path": "//evil.example/"}, ttl=TTL, now=NOW
    )

    not_text = issue_token(
        SETTINGS.signing_key, PURPOSE, {**claims, "next_path": ["/episode/12"]}, ttl=TTL, now=NOW
    )

    assert read_state(SETTINGS, without_next, now=NOW) == STATE
    assert read_state(SETTINGS, outside, now=NOW) == STATE
    assert read_state(SETTINGS, not_text, now=NOW) == STATE


def test_10分で失効する() -> None:
    token = issue_state(SETTINGS, STATE, now=NOW)
    assert read_state(SETTINGS, token, now=NOW + timedelta(minutes=10, seconds=1)) is None


def test_改ざんされた値や空の値や別の鍵の値は読めない() -> None:
    token = issue_state(SETTINGS, STATE, now=NOW)
    other = Settings(_env_file=None, secret_key="z" * 32)
    assert read_state(SETTINGS, token[:-2] + "xx", now=NOW) is None
    assert read_state(SETTINGS, None, now=NOW) is None
    assert read_state(SETTINGS, "", now=NOW) is None
    assert read_state(other, token, now=NOW) is None


def test_ログイン用のCookieの値をstateとして使えない() -> None:
    from app.features.auth.session import issue_session_token

    session = issue_session_token(SETTINGS, user_id=1, session_version=1, remember=False, now=NOW)
    assert read_state(SETTINGS, session, now=NOW) is None
