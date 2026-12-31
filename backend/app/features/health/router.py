"""外形監視用の API。設定とDB接続の状態を真偽値だけで返す。"""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.lib.db import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict[str, bool]:
    db.execute(select(1))
    return {"ok": True, "database": True}
