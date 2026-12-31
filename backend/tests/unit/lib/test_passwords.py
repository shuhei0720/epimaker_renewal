import bcrypt

from app.lib.passwords import hash_password, is_acceptable_length, verify_password


def test_正しいパスワードで照合に成功する() -> None:
    hashed = hash_password("correct horse", rounds=4)
    assert verify_password("correct horse", hashed) is True


def test_違うパスワードでは照合に失敗する() -> None:
    hashed = hash_password("correct horse", rounds=4)
    assert verify_password("wrong horse", hashed) is False


def test_ハッシュは平文を含まない() -> None:
    assert "correct horse" not in hash_password("correct horse", rounds=4)


def test_旧サイト形式のハッシュも照合できる() -> None:
    modern = bcrypt.hashpw(b"old-password", bcrypt.gensalt(4)).decode()
    laravel_style = "$2y$" + modern[4:]
    assert verify_password("old-password", laravel_style) is True
    assert verify_password("other", laravel_style) is False


def test_ハッシュが無い会員は常に照合に失敗する() -> None:
    assert verify_password("anything", None) is False


def test_壊れたハッシュは例外にせず照合失敗にする() -> None:
    assert verify_password("anything", "not-a-hash") is False


def test_72バイトは受け付け73バイトは受け付けない() -> None:
    assert is_acceptable_length("a" * 72) is True
    assert is_acceptable_length("a" * 73) is False


def test_日本語は1文字3バイトで数える() -> None:
    assert is_acceptable_length("あ" * 24) is True
    assert is_acceptable_length("あ" * 25) is False


def test_73バイト以上のパスワードは照合せず失敗にする() -> None:
    hashed = hash_password("a" * 72, rounds=4)
    assert verify_password("a" * 73, hashed) is False
