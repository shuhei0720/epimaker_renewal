"""回数制限の共通処理：数えて、上限を超えていたら 429 で断る（CM0-04）。"""

from datetime import datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.lib import rate_limit
from app.lib.errors import AppError
from tests.support.clock import NOW


def enforce(db: Session, *, limit: int, now: datetime = NOW) -> None:
    rate_limit.enforce(
        db, action="test:action", subject="対象", limit=limit, window=timedelta(minutes=1), now=now
    )


def test_上限ちょうどまでは通し_超えたら429と規定の文言で断る(db: Session) -> None:
    for _ in range(3):
        enforce(db, limit=3)

    with pytest.raises(AppError) as caught:
        enforce(db, limit=3)

    assert caught.value.status_code == 429
    assert caught.value.code == "rate_limited"
    assert caught.value.message == "しばらく時間をおいて再度お試しください。"


def test_断るときは期間の残り秒数をRetry_Afterで知らせる(db: Session) -> None:
    enforce(db, limit=1)

    with pytest.raises(AppError) as caught:
        enforce(db, limit=1, now=NOW + timedelta(seconds=20))

    assert caught.value.headers == {"Retry-After": "40"}


def test_期間が明ける直前までは断り_明けたら再び通す(db: Session) -> None:
    enforce(db, limit=1)

    with pytest.raises(AppError):
        enforce(db, limit=1, now=NOW + timedelta(seconds=59))
    enforce(db, limit=1, now=NOW + timedelta(seconds=60))
