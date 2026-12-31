"""password_reset_tokens テーブルへのクエリ。"""

from datetime import datetime

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.features.auth.models import PasswordResetToken


def save_reset_token(db: Session, *, email: str, token_hash: str, now: datetime) -> None:
    """同じアドレスの古いトークンは上書きする（再発行で古いものを無効にする）。"""
    statement = insert(PasswordResetToken).values(
        email=email, token_hash=token_hash, created_at=now
    )
    db.execute(
        statement.on_conflict_do_update(
            index_elements=[PasswordResetToken.email],
            set_={"token_hash": token_hash, "created_at": now},
        )
    )


def get_reset_token(db: Session, email: str) -> PasswordResetToken | None:
    return db.get(PasswordResetToken, email)


def delete_reset_token(db: Session, email: str) -> None:
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.email == email))


def purge_reset_tokens(db: Session, *, older_than: datetime) -> None:
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.created_at < older_than))
