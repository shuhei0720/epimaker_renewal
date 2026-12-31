from app.lib.text import blank_to_none, strip_text


def test_前後の空白を除く() -> None:
    assert strip_text("  こんにちは \n") == "こんにちは"


def test_全角空白も除く() -> None:
    assert strip_text("　題名　") == "題名"


def test_途中の空白と改行は保つ() -> None:
    assert strip_text(" 一行目\n 二行目 ") == "一行目\n 二行目"


def test_空白だけは未入力になる() -> None:
    assert blank_to_none("  \n　") is None


def test_未入力はそのまま未入力() -> None:
    assert blank_to_none(None) is None


def test_中身があれば前後の空白を除いて返す() -> None:
    assert blank_to_none(" a ") == "a"


def test_文字列以外は変えない() -> None:
    assert strip_text(123) == 123
