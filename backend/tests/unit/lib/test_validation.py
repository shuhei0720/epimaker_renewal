from typing import Annotated

import pytest
from pydantic import BaseModel, EmailStr, Field

from app.lib.errors import AppError
from app.lib.text import TrimmedStr, optional_text
from app.lib.validation import parse_input


class Sample(BaseModel):
    title: Annotated[str, Field(title="タイトル", min_length=1, max_length=5)]
    email: Annotated[EmailStr, Field(title="メールアドレス", max_length=255)]
    password: Annotated[str, Field(title="パスワード", min_length=8)] = "x" * 8


def errors_of(data: dict[str, object]) -> dict[str, list[str]]:
    with pytest.raises(AppError) as caught:
        parse_input(Sample, data)
    assert caught.value.status_code == 422
    return caught.value.errors or {}


def test_正しい入力はモデルとして返す() -> None:
    parsed = parse_input(Sample, {"title": "abc", "email": "a@example.com"})
    assert parsed.title == "abc"


def test_必須欠けは必ず指定の文言になる() -> None:
    assert errors_of({"email": "a@example.com"}) == {"title": ["タイトルは必ず指定してください。"]}


def test_空文字も必ず指定の文言になる() -> None:
    errors = errors_of({"title": "", "email": "a@example.com"})
    assert errors == {"title": ["タイトルは必ず指定してください。"]}


def test_長すぎる入力は文字数の文言になる() -> None:
    errors = errors_of({"title": "abcdef", "email": "a@example.com"})
    assert errors == {"title": ["タイトルは、5文字以下で指定してください。"]}


def test_短すぎる入力は文字数の文言になる() -> None:
    errors = errors_of({"title": "a", "email": "a@example.com", "password": "short"})
    assert errors == {"password": ["パスワードは、8文字以上で指定してください。"]}


def test_不正なメールアドレスは専用の文言になる() -> None:
    errors = errors_of({"title": "a", "email": "not-an-email"})
    assert errors == {"email": ["メールアドレスには、有効なメールアドレスを指定してください。"]}


def test_エラーに入力値を含めない() -> None:
    with pytest.raises(AppError) as caught:
        parse_input(Sample, {"title": "secret-value-x", "email": "a@example.com"})
    assert "secret-value-x" not in str(caught.value.errors)
    assert "secret-value-x" not in caught.value.message


class Trimmed(BaseModel):
    name: Annotated[TrimmedStr, Field(title="名前", min_length=1, max_length=3)]
    note: optional_text("メモ", max_length=3) = None


def trimmed_errors(data: dict[str, object]) -> dict[str, list[str]]:
    with pytest.raises(AppError) as caught:
        parse_input(Trimmed, data)
    return caught.value.errors or {}


def test_空白を除いてから長さを数える() -> None:
    assert parse_input(Trimmed, {"name": "  abc  "}).name == "abc"


def test_空白を除く型でも長すぎれば文字数の文言になる() -> None:
    assert trimmed_errors({"name": "abcd"}) == {"name": ["名前は、3文字以下で指定してください。"]}
    assert trimmed_errors({"name": "a", "note": "abcd"}) == {
        "note": ["メモは、3文字以下で指定してください。"]
    }


def test_空白だけの必須欄は必ず指定の文言になる() -> None:
    assert trimmed_errors({"name": "   "}) == {"name": ["名前は必ず指定してください。"]}


def test_絵文字や日本語や改行は1文字として数える() -> None:
    assert parse_input(Trimmed, {"name": "あ😀\n"[:3] + "", "note": "a\nb"}).note == "a\nb"
    assert parse_input(Trimmed, {"name": "あ😀い"}).name == "あ😀い"


def test_上限つきの任意欄は空白だけなら未入力になる() -> None:
    assert parse_input(Trimmed, {"name": "a", "note": "   "}).note is None
    assert parse_input(Trimmed, {"name": "a", "note": None}).note is None
    assert parse_input(Trimmed, {"name": "a", "note": " ab "}).note == "ab"
