"""コメントのテーブル定義。"""

from sqlalchemy import BigInteger, ForeignKey, Identity, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.lib.db import Base, CreatedAtMixin


class Comment(CreatedAtMixin, Base):
    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_episode_created", "episode_id", "created_at"),
        Index("ix_comments_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    episode_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    body: Mapped[str] = mapped_column(String(1000), nullable=False)
