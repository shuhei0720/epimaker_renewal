"""同時実行でも一意性が保たれ、500 にならないこと。

先に来た処理が確定する前の状態を作り、後から来た処理が待ってから正しく終わることを確かめる。
"""

import threading
from collections.abc import Callable

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.features.auth import service as auth_service
from app.features.auth.schemas import RegisterInput
from app.features.episodes import repository as episodes_repository
from app.features.episodes import service as episodes_service
from app.features.episodes.models import EpisodeLike
from app.features.users import service as users_service
from app.features.users.models import User
from app.lib.actor import Actor
from app.lib.config import get_settings
from app.lib.errors import AppError
from tests.support.environment import NOW
from tests.support.factories import PASSWORD, make_episode, make_user
from tests.support.fakes import RecordingMailer


def run_while_first_is_pending(
    engine: Engine, first: Callable[[Session], None], second: Callable[[Session], object]
) -> tuple[bool, list[object]]:
    """first を確定前で止めたまま second を別スレッドで走らせ、その後 first を確定する。

    戻り値は（second が first の確定を待ったか, second の結果）。
    """
    results: list[object] = []

    def run_second() -> None:
        with Session(engine) as session:
            try:
                results.append(second(session))
            except AppError as error:
                results.append(error)

    with Session(engine) as pending:
        first(pending)
        pending.flush()
        thread = threading.Thread(target=run_second)
        thread.start()
        thread.join(timeout=1.0)
        waited = thread.is_alive()
        pending.commit()
        thread.join(timeout=30)
    return waited, results


def test_同じ会員が同時にいいねしても1件で両方成功する(committed_engine: Engine) -> None:
    with Session(committed_engine) as setup:
        fan = make_user(setup)
        episode = make_episode(setup, user=make_user(setup))
        fan_id, episode_id = fan.id, episode.id

    waited, results = run_while_first_is_pending(
        committed_engine,
        lambda session: episodes_repository.add_like(
            session, episode_id=episode_id, user_id=fan_id
        ),
        lambda session: episodes_service.like(
            session, Actor(id=fan_id, is_admin=False), episode_id
        ),
    )

    assert waited
    assert [(stat.count, stat.liked) for stat in results] == [(1, True)]
    with Session(committed_engine) as check:
        assert check.scalar(select(func.count()).select_from(EpisodeLike)) == 1


def test_同じメールアドレスの同時登録は片方が422になり500にならない(
    committed_engine: Engine,
) -> None:
    settings = get_settings()
    data = RegisterInput(
        name="後から来た人",
        email="same@example.com",
        password=PASSWORD,
        password_confirmation=PASSWORD,
    )

    waited, results = run_while_first_is_pending(
        committed_engine,
        lambda session: users_service.create_user(
            session, name="先に来た人", email="same@example.com", password_hash="x"
        ),
        lambda session: auth_service.register(
            session,
            data,
            None,
            ip="203.0.113.9",
            mailer=RecordingMailer(),
            settings=settings,
            now=NOW,
        ),
    )

    assert waited
    assert len(results) == 1 and isinstance(results[0], AppError)
    assert results[0].status_code == 422
    assert results[0].errors == {"email": ["メールアドレスの値は既に存在しています。"]}
    with Session(committed_engine) as check:
        assert check.scalars(select(User.name)).all() == ["先に来た人"]
