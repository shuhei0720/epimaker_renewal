"""API のエラー応答を1つの形にそろえる。"""

from typing import Any

GENERIC_ERROR_MESSAGE = "エラーが発生しました。時間をおいて再度お試しください。"
INVALID_INPUT_MESSAGE = "入力内容に誤りがあります。"
RATE_LIMITED_MESSAGE = "しばらく時間をおいて再度お試しください。"


class AppError(Exception):
    """利用者に返すエラー。message はそのまま画面に出る文言。"""

    def __init__(
        self,
        status_code: int,
        message: str,
        *,
        code: str | None = None,
        errors: dict[str, list[str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.code = code
        self.errors = errors
        self.headers = headers


def field_error(field: str, message: str) -> AppError:
    return AppError(422, message, code="validation_error", errors={field: [message]})


def unauthenticated() -> AppError:
    return AppError(401, "ログインが必要です。", code="unauthenticated")


def not_activated() -> AppError:
    return AppError(403, "メールアドレスの確認が必要です。", code="email_unverified")


def forbidden() -> AppError:
    return AppError(403, "このページを表示する権限がありません。", code="forbidden")


def not_found() -> AppError:
    return AppError(404, "ページが見つかりません。", code="not_found")


def rate_limited(
    message: str = RATE_LIMITED_MESSAGE, *, retry_after: int | None = None
) -> AppError:
    headers = {"Retry-After": str(retry_after)} if retry_after is not None else None
    return AppError(429, message, code="rate_limited", headers=headers)


def error_body(
    message: str,
    *,
    code: str | None,
    request_id: str | None,
    errors: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    return {"message": message, "code": code, "errors": errors or {}, "request_id": request_id}
