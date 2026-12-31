"""構造化ログの共通関数。ログは必ずここを通す（docs/rules/logging.md）。"""

import json
import logging
import sys
from contextvars import ContextVar
from typing import Any

request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_logger = logging.getLogger("epimaker")
if not _logger.handlers:
    _handler = logging.StreamHandler(sys.stdout)
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def _describe_error(error: BaseException) -> dict[str, Any]:
    """例外は型と状態コードだけを残す（メッセージには入力値や宛先が混ざりうる）。"""
    described: dict[str, Any] = {"type": type(error).__name__}
    status = getattr(error, "status_code", None)
    if isinstance(status, int):
        described["status"] = status
    return described


def _emit(level: int, name: str, fields: dict[str, Any], error: BaseException | None) -> None:
    record: dict[str, Any] = {"level": logging.getLevelName(level).lower(), "name": name}
    request_id = request_id_var.get()
    if request_id:
        record["requestId"] = request_id
    record.update(fields)
    if error is not None:
        record["err"] = _describe_error(error)
    _logger.log(level, json.dumps(record, ensure_ascii=False, default=str))


def log_info(name: str, **fields: Any) -> None:
    _emit(logging.INFO, name, fields, None)


def log_warn(name: str, **fields: Any) -> None:
    _emit(logging.WARNING, name, fields, None)


def log_error(name: str, *, err: BaseException | None = None, **fields: Any) -> None:
    _emit(logging.ERROR, name, fields, err)
