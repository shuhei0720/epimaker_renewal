"""共通の処理：問い合わせ番号、設定不備の 503、Origin 検査、共通ヘッダー、想定外エラー。"""

import traceback
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.lib.config import Settings
from app.lib.errors import (
    GENERIC_ERROR_MESSAGE,
    INVALID_INPUT_MESSAGE,
    AppError,
    error_body,
    not_found,
)
from app.lib.logging import log_error, log_info, request_id_var
from app.lib.origin_check import is_request_origin_allowed
from app.lib.security_headers import PAGE_SECURITY_HEADERS

API_PREFIXES = ("/api/", "/sitemap.xml")
NOT_ALLOWED_MESSAGE = "この操作は許可されていません。"


def _is_api_path(path: str) -> bool:
    return path == "/api" or path.startswith(API_PREFIXES)


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def _error(request: Request, status: int, message: str, code: str | None) -> JSONResponse:
    body = error_body(message, code=code, request_id=_request_id(request))
    return JSONResponse(body, status_code=status)


def _not_found(request: Request) -> JSONResponse:
    missing = not_found()
    return _error(request, 404, missing.message, missing.code)


def _refusal(request: Request, settings: Settings, problems: list[str]) -> JSONResponse | None:
    """API を動かす前に断る場合の応答。設定の不備を先に、次に Origin を確かめる。"""
    if problems:
        return _error(request, 503, GENERIC_ERROR_MESSAGE, "misconfigured")
    if not is_request_origin_allowed(
        request.method, request.headers.get("origin"), settings.app_origin
    ):
        log_info("request.bad_origin", path=request.url.path)
        return _error(request, 403, NOT_ALLOWED_MESSAGE, "bad_origin")
    return None


async def _run(
    request: Request, call_next: Callable[[Request], Awaitable[Response]], *, is_api: bool
) -> Response:
    """本体を動かす。想定外のエラーは、固定の応答に変える。"""
    try:
        response = await call_next(request)
        if is_api and response.headers.get("content-type", "").startswith("text/html"):
            # API のパスに画面（SPA の index.html）を返さない
            return _not_found(request)
        return response
    except Exception as error:  # noqa: BLE001 - 想定外のエラーを固定の応答に変える
        frames = traceback.format_tb(error.__traceback__)[-6:]
        log_error("request.unhandled", err=error, path=request.url.path, trace=frames)
        return _error(request, 500, GENERIC_ERROR_MESSAGE, "internal_error")


def _add_common_headers(response: Response, request_id: str, *, is_api: bool) -> None:
    response.headers["X-Request-ID"] = request_id
    if is_api:
        response.headers.setdefault("Cache-Control", "no-store")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
    else:
        # FastAPI が画面も配信する場合（ローカル・E2E・FRONTEND_DIST を使うデプロイ）
        for name, value in PAGE_SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)


async def _handle_app_error(request: Request, error: AppError) -> JSONResponse:
    body = error_body(
        error.message, code=error.code, request_id=_request_id(request), errors=error.errors
    )
    return JSONResponse(body, status_code=error.status_code, headers=error.headers)


async def _handle_validation(request: Request, error: RequestValidationError) -> JSONResponse:
    # 入力値を応答に含めないため、詳細は返さない
    return _error(request, 422, INVALID_INPUT_MESSAGE, "validation_error")


async def _handle_http(request: Request, error: StarletteHTTPException) -> JSONResponse:
    if error.status_code == 404:
        return _not_found(request)
    if error.status_code == 405:
        return _error(request, 405, NOT_ALLOWED_MESSAGE, "method_not_allowed")
    return _error(request, error.status_code, GENERIC_ERROR_MESSAGE, "http_error")


def install_request_context(app: FastAPI, settings: Settings, problems: list[str]) -> None:
    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        token = request_id_var.set(request_id)
        is_api = _is_api_path(request.url.path)
        try:
            response: Response | None = _refusal(request, settings, problems) if is_api else None
            if response is None:
                response = await _run(request, call_next, is_api=is_api)
        finally:
            request_id_var.reset(token)
        _add_common_headers(response, request_id, is_api=is_api)
        return response

    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation)
    app.add_exception_handler(StarletteHTTPException, _handle_http)
