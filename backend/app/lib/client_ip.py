"""回数制限に使う接続元IPの決定。"""

from ipaddress import IPv6Address, IPv6Network, ip_address

from starlette.requests import Request

from app.lib.config import Settings

IPV6_PREFIX_BITS = 64


def resolve_client_ip(*, on_vercel: bool, forwarded_for: str | None, peer: str | None) -> str:
    """Vercel 上でだけ転送ヘッダーを信頼する（それ以外では偽装できるため）。"""
    if on_vercel and forwarded_for:
        first = forwarded_for.split(",")[0].strip()
        if first:
            return _group(first)
    return _group(peer) if peer else "unknown"


def _group(address: str) -> str:
    """IPv6 は1つの回線に大量のアドレスが割り当てられるので、先頭64ビットでまとめて数える。"""
    try:
        parsed = ip_address(address)
    except ValueError:
        return address
    if isinstance(parsed, IPv6Address) and parsed.ipv4_mapped is None:
        return str(IPv6Network((parsed, IPV6_PREFIX_BITS), strict=False))
    return address


def client_ip(request: Request, settings: Settings) -> str:
    return resolve_client_ip(
        on_vercel=settings.on_vercel,
        forwarded_for=request.headers.get("x-forwarded-for"),
        peer=request.client.host if request.client else None,
    )
