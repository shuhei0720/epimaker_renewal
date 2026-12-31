"""E2E 用のデータベースを作り直し、seed-data.json の内容を入れる。

名前が _test で終わるデータベースにしか実行しない（本番・開発のデータを消さないため）。
作った会員・エピソードの番号は .state/seed.json に書き出し、テストから読む。
"""

import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app.features.ai.models import AiGeneration
from app.features.comments.models import Comment
from app.features.episodes.models import Episode, EpisodeLike
from app.features.users.models import ADMIN_ROLE, USER_ROLE, Role, User, UserRole
from app.lib.db import normalize_database_url
from app.lib.migrate import upgrade_to_head
from app.lib.passwords import hash_password

E2E_DIR = Path(__file__).resolve().parent.parent
ALICE_TOTAL_BYTES = 500  # レベル2・「0 / 510 XP」になる経験値


def database_url() -> str:
    url = normalize_database_url(os.environ["DATABASE_URL"])
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        sys.exit(f"E2E 用DBの名前は _test で終える必要があります: {name}")
    return url


def recreate_schema(url: str) -> None:
    engine = create_engine(url, poolclass=NullPool)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    upgrade_to_head(url)


def build_body(spec: dict) -> str:
    body = spec["body"] + spec.get("repeat", "") * spec.get("repeat_times", 0) + spec.get("tail", "")
    target = spec.get("pad_to_bytes")
    if target is not None:
        missing = target - len(body.encode())
        if missing < 0:
            sys.exit(f"{spec['key']}: 本文が {target} バイトを超えています")
        body += "。" * (missing // 3) + "." * (missing % 3)
    return body


def seed(db: Session, data: dict, now: datetime) -> dict:
    password_hash = hash_password(data["password"], rounds=4)
    roles = {role.name: role.id for role in db.scalars(select(Role))}
    users: dict[str, User] = {}
    for spec in data["users"]:
        user = User(
            name=spec["name"],
            email=spec["email"],
            password_hash=password_hash,
            email_verified_at=now if spec.get("verified", True) else None,
            bio=spec.get("bio"),
        )
        db.add(user)
        db.flush()
        for role_name in (USER_ROLE, *([ADMIN_ROLE] if spec.get("admin") else [])):
            db.add(UserRole(user_id=user.id, role_id=roles[role_name]))
        for _ in range(spec.get("ai_generations", 0)):
            db.add(AiGeneration(user_id=user.id, created_at=now - timedelta(hours=1)))
        users[spec["key"]] = user

    episodes: dict[str, Episode] = {}
    for spec in data["episodes"]:
        created_at = now - timedelta(days=spec.get("days_ago", 0), minutes=len(episodes))
        episode = Episode(
            user_id=users[spec["user"]].id,
            title=spec["title"],
            body=build_body(spec),
            is_public=spec.get("is_public", True),
            created_at=created_at,
            updated_at=created_at,
            **spec.get("fields", {}),
        )
        db.add(episode)
        db.flush()
        for liker in spec.get("likes", []):
            db.add(EpisodeLike(episode_id=episode.id, user_id=users[liker].id))
        for index, comment in enumerate(spec.get("comments", [])):
            db.add(
                Comment(
                    episode_id=episode.id,
                    user_id=users[comment["user"]].id,
                    body=comment["body"],
                    created_at=created_at + timedelta(minutes=index + 1),
                )
            )
        bulk = spec.get("comments_bulk")
        if bulk:
            # 「さらに表示」を確かめるための、1ページ（100件）を超えるコメント
            for number in range(1, bulk["count"] + 1):
                db.add(
                    Comment(
                        episode_id=episode.id,
                        user_id=users[bulk["user"]].id,
                        body=f"{bulk['body']}{number}",
                        created_at=created_at + timedelta(minutes=number),
                    )
                )
        episodes[spec["key"]] = episode

    alice_bytes = sum(
        len(episode.body.encode())
        for episode in episodes.values()
        if episode.user_id == users["alice"].id
    )
    if alice_bytes != ALICE_TOTAL_BYTES:
        sys.exit(f"アリスの本文の合計は {ALICE_TOTAL_BYTES} バイトにしてください（今は {alice_bytes}）")
    db.commit()
    return {
        "password": data["password"],
        "users": {
            key: {"id": user.id, "name": user.name, "email": user.email}
            for key, user in users.items()
        },
        "episodes": {
            key: {"id": episode.id, "title": episode.title} for key, episode in episodes.items()
        },
    }


def main() -> None:
    url = database_url()
    recreate_schema(url)
    data = json.loads((E2E_DIR / "seed-data.json").read_text(encoding="utf-8"))
    engine = create_engine(url, poolclass=NullPool)
    with Session(engine) as db:
        result = seed(db, data, datetime.now(UTC))
    engine.dispose()
    state = E2E_DIR / ".state"
    state.mkdir(exist_ok=True)
    (state / "seed.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"seeded: {len(result['users'])} users, {len(result['episodes'])} episodes")


if __name__ == "__main__":
    main()
