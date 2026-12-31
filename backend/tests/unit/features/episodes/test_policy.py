from app.features.episodes.policy import (
    can_delete,
    can_edit,
    can_list,
    can_share,
    can_toggle_visibility,
    can_view,
)
from app.lib.actor import Actor

OWNER = Actor(id=1, is_admin=False)
OTHER = Actor(id=2, is_admin=False)
ADMIN = Actor(id=3, is_admin=True)


def test_公開エピソードは誰でも見られる() -> None:
    for viewer in (OWNER, OTHER, ADMIN):
        assert can_view(viewer, owner_id=1, is_public=True) is True


def test_非公開エピソードは作成者と管理者だけが見られる() -> None:
    assert can_view(OWNER, owner_id=1, is_public=False) is True
    assert can_view(ADMIN, owner_id=1, is_public=False) is True
    assert can_view(OTHER, owner_id=1, is_public=False) is False


def test_作成者が削除済みの非公開エピソードは管理者だけが見られる() -> None:
    assert can_view(OTHER, owner_id=None, is_public=False) is False
    assert can_view(ADMIN, owner_id=None, is_public=False) is True


def test_一覧に並べるのは公開か自分のものだけで管理者も例外ではない() -> None:
    assert can_list(OTHER, owner_id=1, is_public=True) is True
    assert can_list(OWNER, owner_id=1, is_public=False) is True
    assert can_list(OTHER, owner_id=1, is_public=False) is False
    assert can_list(ADMIN, owner_id=1, is_public=False) is False


def test_編集と公開切り替えと共有は作成者だけ() -> None:
    for check in (can_edit, can_toggle_visibility, can_share):
        assert check(OWNER, owner_id=1) is True
        assert check(OTHER, owner_id=1) is False
        assert check(ADMIN, owner_id=1) is False
        assert check(ADMIN, owner_id=None) is False


def test_削除は作成者と管理者() -> None:
    assert can_delete(OWNER, owner_id=1) is True
    assert can_delete(ADMIN, owner_id=1) is True
    assert can_delete(ADMIN, owner_id=None) is True
    assert can_delete(OTHER, owner_id=1) is False
