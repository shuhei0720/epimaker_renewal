"""回数制限に使う接続元IPの決定。"""

from starlette.requests import Request

from app.lib.config import Settings


def resolve_client_ip(*, on_vercel: bool, forwarded_for: str | None, peer: str | None) -> str:
    """Vercel 上でだけ転送ヘッダーを信頼する（それ以外では偽装できるため）。"""
    if on_vercel and forwarded_for:
        first = forwarded_for.split(",")[0].strip()
        if first:
            return first
    return peer or "unknown"


def client_ip(request: Request, settings: Settings) -> str:
    return resolve_client_ip(
        on_vercel=settings.on_vercel,
        forwarded_for=request.headers.get("x-forwarded-for"),
        peer=request.client.host if request.client else None,
    )
