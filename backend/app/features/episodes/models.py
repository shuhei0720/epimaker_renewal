"""エピソードといいねのテーブル定義。"""

from sqlalchemy import BigInteger, Boolean, ForeignKey, Identity, Index, String, UniqueConstraint
from sqlalchemy import true as sql_true
from sqlalchemy.orm import Mapped, mapped_column

from app.lib.db import Base, CreatedAtMixin, TimestampMixin


class Episode(TimestampMixin, Base):
    __tablename__ = "episodes"
    __table_args__ = (
        Index("ix_episodes_public_created", "is_public", "created_at"),
        Index("ix_episodes_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    when_text: Mapped[str | None] = mapped_column(String(200))
    where_text: Mapped[str | None] = mapped_column(String(200))
    who_text: Mapped[str | None] = mapped_column(String(200))
    what_text: Mapped[str | None] = mapped_column(String(200))
    do_text: Mapped[str | None] = mapped_column(String(200))
    why_text: Mapped[str | None] = mapped_column(String(200))
    how_text: Mapped[str | None] = mapped_column(String(200))
    point: Mapped[str | None] = mapped_column(String(200))
    beginning: Mapped[str | None] = mapped_column(String(400))
    development: Mapped[str | None] = mapped_column(String(400))
    turn: Mapped[str | None] = mapped_column(String(400))
    conclusion: Mapped[str | None] = mapped_column(String(400))
    body: Mapped[str] = mapped_column(String(1000), nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_true())


class EpisodeLike(CreatedAtMixin, Base):
    __tablename__ = "episode_likes"
    __table_args__ = (
        UniqueConstraint("episode_id", "user_id", name="uq_episode_likes_episode_user"),
        Index("ix_episode_likes_user", "user_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    episode_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("episodes.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL")
    )
