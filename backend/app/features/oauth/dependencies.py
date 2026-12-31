"""SNSログインの依存（テストでは各社へのHTTPだけを差し替える）。"""

from collections.abc import Iterator

import httpx

TIMEOUT_SECONDS = 10.0


def get_oauth_http() -> Iterator[httpx.Client]:
    with httpx.Client(timeout=TIMEOUT_SECONDS, follow_redirects=False) as http:
        yield http
