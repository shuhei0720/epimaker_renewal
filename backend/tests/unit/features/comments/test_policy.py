from app.features.comments.policy import can_delete_comment
from app.lib.actor import Actor


def test_コメントを削除できるのは投稿者だけ() -> None:
    assert can_delete_comment(Actor(id=1, is_admin=False), author_id=1) is True
    assert can_delete_comment(Actor(id=2, is_admin=False), author_id=1) is False


def test_管理者でも他人のコメントは削除できない() -> None:
    assert can_delete_comment(Actor(id=3, is_admin=True), author_id=1) is False


def test_投稿者が削除済みのコメントは誰も削除できない() -> None:
    assert can_delete_comment(Actor(id=1, is_admin=True), author_id=None) is False
