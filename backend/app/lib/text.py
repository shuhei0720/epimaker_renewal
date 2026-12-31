"""入力文字列の正規化（前後の空白の除去、空→未入力）。"""

from typing import Annotated, Any

from pydantic import BeforeValidator, Field


def strip_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


def blank_to_none(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


TrimmedStr = Annotated[str, BeforeValidator(strip_text)]


def optional_text(title: str, *, max_length: int) -> Any:
    """任意の文字列欄の型。空白だけなら未入力（None）にし、入力があれば長さを確かめる。"""
    return Annotated[
        Annotated[str, Field(max_length=max_length)] | None,
        BeforeValidator(blank_to_none),
        Field(title=title),
    ]
