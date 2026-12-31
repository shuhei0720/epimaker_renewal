"""users・user_avatars・roles・user_roles テーブルへのクエリ。"""

from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.features.users.models import ADMIN_ROLE, Role, User, UserAvatar, UserRole

PROVIDER_COLUMNS = {"google": User.google_id, "line": User.line_id, "x": User.x_id}


def get(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def get_for_update(db: Session, user_id: int) -> User | None:
    """行をロックし、読み込み済みの値も最新に置き換える。

    セッションは確定後も値を読み直さない設定なので、確認してから書くまでの間に
    他のリクエストが変えた値を見落とさないために使う。ロックは次の確定まで続く。
    """
    statement = (
        select(User)
        .where(User.id == user_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return db.scalars(statement).first()


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalars(select(User).where(User.email == email)).first()


def get_by_provider(db: Session, provider: str, subject: str) -> User | None:
    return db.scalars(select(User).where(PROVIDER_COLUMNS[provider] == subject)).first()


def get_many(db: Session, user_ids: Sequence[int]) -> Sequence[User]:
    if not user_ids:
        return []
    return db.scalars(select(User).where(User.id.in_(user_ids))).all()


def list_page(db: Session, *, offset: int, limit: int) -> tuple[Sequence[User], int]:
    total = db.scalar(select(func.count()).select_from(User)) or 0
    users = db.scalars(select(User).order_by(User.id).offset(offset).limit(limit)).all()
    return users, total


def role_names(db: Session, user_id: int) -> list[str]:
    statement = (
        select(Role.name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user_id)
        .order_by(Role.id)
    )
    return list(db.scalars(statement).all())


def all_roles(db: Session) -> Sequence[Role]:
    return db.scalars(select(Role).order_by(Role.id)).all()


def get_role(db: Session, role_id: int) -> Role | None:
    return db.get(Role, role_id)


def get_role_by_name(db: Session, name: str) -> Role | None:
    return db.scalars(select(Role).where(Role.name == name)).first()


def add_role(db: Session, *, user_id: int, role_id: int) -> None:
    statement = insert(UserRole).values(user_id=user_id, role_id=role_id)
    db.execute(statement.on_conflict_do_nothing())


def remove_role(db: Session, *, user_id: int, role_id: int) -> None:
    db.execute(delete(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role_id))


def count_admins(db: Session) -> int:
    statement = (
        select(func.count())
        .select_from(UserRole)
        .join(Role, Role.id == UserRole.role_id)
        .where(Role.name == ADMIN_ROLE)
    )
    return db.scalar(statement) or 0


def save_avatar(db: Session, *, user_id: int, data: bytes) -> None:
    statement = insert(UserAvatar).values(user_id=user_id, data=data)
    db.execute(
        statement.on_conflict_do_update(index_elements=[UserAvatar.user_id], set_={"data": data})
    )


def get_avatar(db: Session, user_id: int) -> bytes | None:
    return db.scalar(select(UserAvatar.data).where(UserAvatar.user_id == user_id))
