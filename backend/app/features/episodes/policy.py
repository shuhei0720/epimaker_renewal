"""エピソードに関する認可の判定（副作用のない関数だけを置く）。"""

from app.lib.actor import Actor


def _is_owner(actor: Actor, owner_id: int | None) -> bool:
    return owner_id is not None and actor.id == owner_id


def can_view(actor: Actor, *, owner_id: int | None, is_public: bool) -> bool:
    """非公開を開けるのは作成者本人と管理者だけ。"""
    return is_public or _is_owner(actor, owner_id) or actor.is_admin


def can_list(actor: Actor, *, owner_id: int | None, is_public: bool) -> bool:
    """一覧に並べてよいか。管理者にも他人の非公開は並べない。"""
    return is_public or _is_owner(actor, owner_id)


def can_edit(actor: Actor, *, owner_id: int | None) -> bool:
    return _is_owner(actor, owner_id)


def can_toggle_visibility(actor: Actor, *, owner_id: int | None) -> bool:
    return _is_owner(actor, owner_id)


def can_share(actor: Actor, *, owner_id: int | None) -> bool:
    return _is_owner(actor, owner_id)


def can_delete(actor: Actor, *, owner_id: int | None) -> bool:
    return _is_owner(actor, owner_id) or actor.is_admin
