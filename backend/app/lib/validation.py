"""入力検証：JSON の本文を受け取り、Pydantic のエラーを欄名つきの日本語の文言に変換する。"""

from collections.abc import Mapping
from typing import Annotated, Any

from fastapi import Body
from pydantic import BaseModel, ValidationError

from app.lib.errors import INVALID_INPUT_MESSAGE, AppError

# JSON の本文をそのまま受け取る引数の型。検証は parse_input で行う
JsonBody = Annotated[dict[str, Any], Body()]


def parse_input[T: BaseModel](schema: type[T], data: Mapping[str, Any]) -> T:
    """検証して返す。失敗したら欄ごとの文言を持つ 422 を送出する（入力値は含めない）。"""
    try:
        return schema.model_validate(dict(data))
    except ValidationError as error:
        errors: dict[str, list[str]] = {}
        for detail in error.errors(include_input=False, include_url=False):
            field = str(detail["loc"][0]) if detail["loc"] else "_"
            label = _label(schema, field)
            messages = errors.setdefault(field, [])
            message = _message(label, detail)
            if message not in messages:
                messages.append(message)
        first = next(iter(errors.values()))[0] if errors else INVALID_INPUT_MESSAGE
        raise AppError(422, first, code="validation_error", errors=errors) from None


def _label(schema: type[BaseModel], field: str) -> str:
    info = schema.model_fields.get(field)
    return info.title if info and info.title else field


def _message(label: str, detail: Mapping[str, Any]) -> str:
    kind = detail["type"]
    context = detail.get("ctx") or {}
    if kind in ("missing", "string_type", "none_required"):
        return f"{label}は必ず指定してください。"
    if kind in ("string_too_short", "too_short"):
        minimum = context.get("min_length", 1)
        if minimum <= 1:
            return f"{label}は必ず指定してください。"
        return f"{label}は、{minimum}文字以上で指定してください。"
    if kind in ("string_too_long", "too_long"):
        return f"{label}は、{context.get('max_length')}文字以下で指定してください。"
    if kind == "value_error" and "email" in str(detail.get("msg", "")).lower():
        return f"{label}には、有効なメールアドレスを指定してください。"
    if kind == "value_error":
        custom = context.get("error")
        return str(custom) if custom is not None else f"{label}の値が正しくありません。"
    return f"{label}の値が正しくありません。"
