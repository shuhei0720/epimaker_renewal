"""AI生成の実行記録のテーブル定義（回数の上限に使う。入力文・生成文は保存しない）。"""

from sqlalchemy import BigInteger, ForeignKey, Identity, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.lib.db import Base, CreatedAtMixin


class AiGeneration(CreatedAtMixin, Base):
    __tablename__ = "ai_generations"
    __table_args__ = (
        Index("ix_ai_generations_user_created", "user_id", "created_at"),
        Index("ix_ai_generations_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
