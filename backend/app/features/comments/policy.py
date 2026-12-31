"""コメントに関する認可の判定。"""

from app.lib.actor import Actor


def can_delete_comment(actor: Actor, *, author_id: int | None) -> bool:
    """削除できるのは投稿者本人だけ（管理者・エピソードの作成者でも不可）。"""
    return author_id is not None and actor.id == author_id
