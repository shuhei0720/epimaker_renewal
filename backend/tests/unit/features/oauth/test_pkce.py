import re

from app.features.oauth.pkce import challenge_for, new_verifier


def test_RFC7636の例の値でS256のチャレンジを求める() -> None:
    verifier = "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
    assert challenge_for(verifier) == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM"


def test_検証値は規定の文字と長さで毎回変わる() -> None:
    first, second = new_verifier(), new_verifier()
    assert first != second
    assert re.fullmatch(r"[A-Za-z0-9\-._~]{43,128}", first)
