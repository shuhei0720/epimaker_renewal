"""入力文字列の正規化（改行をそろえる、前後の空白の除去、空→未入力）。"""

from typing import Annotated, Any

from pydantic import BeforeValidator, Field


def normalize_text(value: str) -> str:
    """長さを数える前にそろえる。

    - 改行は LF にする（ブラウザはフォーム送信時に CRLF にするので、そのままだと改行が2文字になる）
    - NUL 文字は取り除く（PostgreSQL の文字列は NUL を持てない）
    """
    return value.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n").strip()


def strip_text(value: object) -> object:
    return normalize_text(value) if isinstance(value, str) else value


def blank_to_none(value: object) -> object:
    if isinstance(value, str):
        return normalize_text(value) or None
    return value


TrimmedStr = Annotated[str, BeforeValidator(strip_text)]


def optional_text(title: str, *, max_length: int) -> Any:
    """任意の文字列欄の型。空白だけなら未入力（None）にし、入力があれば長さを確かめる。"""
    return Annotated[
        Annotated[str, Field(max_length=max_length)] | None,
        BeforeValidator(blank_to_none),
        Field(title=title),
    ]
