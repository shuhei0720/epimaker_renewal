"""パスワード再設定トークンのテーブル定義。"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.lib.db import Base, CreatedAtMixin


class PasswordResetToken(CreatedAtMixin, Base):
    __tablename__ = "password_reset_tokens"

    email: Mapped[str] = mapped_column(String(255), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
