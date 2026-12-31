"""同時実行でも一意性が保たれ、500 にならないこと。

先に来た処理が確定する前の状態を作り、後から来た処理が待ってから正しく終わることを確かめる。
"""

import threading
from collections.abc import Callable

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.features.auth import service as auth_service
from app.features.auth.schemas import RegisterInput, UpdatePasswordInput
from app.features.comments import service as comments_service
from app.features.comments.schemas import CommentInput
from app.features.episodes import repository as episodes_repository
from app.features.episodes import service as episodes_service
from app.features.episodes.models import Episode, EpisodeLike
from app.features.oauth import service as oauth_service
from app.features.oauth.matching import Profile
from app.features.oauth.providers import PROVIDERS
from app.features.users import profile_update
from app.features.users import service as users_service
from app.features.users.models import User
from app.features.users.schemas import AdminUserInput, ProfileInput
from app.lib.actor import Actor
from app.lib.config import get_settings
from app.lib.errors import AppError
from app.lib.passwords import hash_password, verify_password
from app.lib.signed_tokens import issue_token
from tests.support.clock import NOW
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


def app_session(engine: Engine) -> Session:
    """アプリと同じ設定のセッション（確定しても、読み込み済みの値を読み直さない）。"""
    return Session(engine, expire_on_commit=False)


def _verification_token(user: User) -> str:
    return issue_token(
        get_settings().signing_key,
        auth_service.VERIFY_PURPOSE,
        {"uid": user.id, "email": user.email},
        ttl=auth_service.VERIFY_TTL,
        now=NOW,
    )


def _change_email_in(session: Session, user_id: int, email: str) -> None:
    user = session.get(User, user_id)
    assert user is not None
    profile_update.update_profile(
        session,
        user,
        ProfileInput(name=user.name, email=email, current_password=PASSWORD),
        None,
        mailer=RecordingMailer(),
        settings=get_settings(),
        now=NOW,
    )


def test_確認の途中でメールアドレスが変わったら_新しいアドレスは確認済みにならない(
    committed_engine: Engine,
) -> None:
    """自分のアドレス宛ての確認リンクで、他人のアドレスを確認済みにできないこと。"""
    with Session(committed_engine) as setup:
        member = make_user(setup, email="mine@example.com", verified=False)
        member_id, token = member.id, _verification_token(member)

    with app_session(committed_engine) as verifying, app_session(committed_engine) as changing:
        # 確認の処理が会員を読み込んだあと、確定する前に、別のリクエストがアドレスを変える
        stale = verifying.get(User, member_id)
        assert stale is not None and stale.email == "mine@example.com"
        _change_email_in(changing, member_id, "victim@example.com")

        with pytest.raises(AppError) as raised:
            auth_service.verify_email(verifying, stale, token, settings=get_settings(), now=NOW)

    assert raised.value.status_code == 422
    with Session(committed_engine) as check:
        saved = check.get(User, member_id)
        assert saved is not None
        assert (saved.email, saved.email_verified_at) == ("victim@example.com", None)


def test_メールアドレス変更の途中で確認が済んでも_新しいアドレスは未確認になる(
    committed_engine: Engine,
) -> None:
    with Session(committed_engine) as setup:
        member = make_user(setup, email="mine@example.com", verified=False)
        member_id, token = member.id, _verification_token(member)

    with app_session(committed_engine) as changing, app_session(committed_engine) as verifying:
        # 変更の処理が会員を読み込んだあと、確定する前に、別のリクエストが確認を済ませる
        stale = changing.get(User, member_id)
        assert stale is not None and stale.email_verified_at is None
        fresh = verifying.get(User, member_id)
        assert fresh is not None
        auth_service.verify_email(verifying, fresh, token, settings=get_settings(), now=NOW)

        _change_email_in(changing, member_id, "victim@example.com")

    with Session(committed_engine) as check:
        saved = check.get(User, member_id)
        assert saved is not None
        assert (saved.email, saved.email_verified_at) == ("victim@example.com", None)


def test_管理者によるメールアドレス変更の途中で確認が済んでも_新しいアドレスは未確認になる(
    committed_engine: Engine,
) -> None:
    with Session(committed_engine) as setup:
        admin = make_user(setup, admin=True)
        member = make_user(setup, email="mine@example.com", verified=False)
        admin_id, member_id, token = admin.id, member.id, _verification_token(member)

    with app_session(committed_engine) as changing, app_session(committed_engine) as verifying:
        stale = changing.get(User, member_id)
        assert stale is not None and stale.email_verified_at is None
        fresh = verifying.get(User, member_id)
        assert fresh is not None
        auth_service.verify_email(verifying, fresh, token, settings=get_settings(), now=NOW)

        profile_update.admin_update(
            changing,
            Actor(id=admin_id, is_admin=True),
            member_id,
            AdminUserInput(name="会員", email="victim@example.com"),
            None,
            mailer=RecordingMailer(),
            settings=get_settings(),
        )

    with Session(committed_engine) as check:
        saved = check.get(User, member_id)
        assert saved is not None
        assert (saved.email, saved.email_verified_at) == ("victim@example.com", None)


def test_パスワード変更とログアウトが重なっても_セッションの版は2つ進む(
    committed_engine: Engine,
) -> None:
    """片方の加算が失われると、変更前に発行した Cookie が生き残ってしまう。"""
    with Session(committed_engine) as setup:
        member_id = make_user(setup).id

    with app_session(committed_engine) as changing, app_session(committed_engine) as leaving:
        stale = changing.get(User, member_id)
        assert stale is not None and stale.session_version == 1
        fresh = leaving.get(User, member_id)
        assert fresh is not None
        auth_service.logout(leaving, fresh)

        users_service.set_password(stale, "new-hash")
        changing.commit()

    with Session(committed_engine) as check:
        assert check.scalars(select(User.session_version)).one() == 3


def test_パスワード更新の途中で再設定が済んだら_古いパスワードでの更新は通らない(
    committed_engine: Engine,
) -> None:
    """再設定で締め出したはずの古いパスワードで、新しいパスワードを上書きできないこと。"""
    with Session(committed_engine) as setup:
        member_id = make_user(setup).id

    with app_session(committed_engine) as updating, app_session(committed_engine) as resetting:
        # 更新の処理が会員を読み込んだあと、確定する前に、本人が再設定を終える
        stale = updating.get(User, member_id)
        assert stale is not None
        fresh = resetting.get(User, member_id)
        assert fresh is not None
        users_service.set_password(fresh, hash_password("reset-by-owner-1", rounds=4))
        resetting.commit()

        with pytest.raises(AppError) as raised:
            auth_service.update_password(
                updating,
                stale,
                UpdatePasswordInput(
                    current_password=PASSWORD,
                    password="attacker-choice-1",
                    password_confirmation="attacker-choice-1",
                ),
                settings=get_settings(),
                now=NOW,
            )

    assert raised.value.status_code == 422
    assert "current_password" in raised.value.errors
    with Session(committed_engine) as check:
        saved = check.get(User, member_id)
        assert saved is not None
        assert verify_password("reset-by-owner-1", saved.password_hash)
        assert not verify_password("attacker-choice-1", saved.password_hash)


def test_メールアドレス変更の途中で再設定が済んだら_古いパスワードでの変更は通らない(
    committed_engine: Engine,
) -> None:
    """締め出したはずの古いパスワードでアドレスを書き換えられると、再設定で乗っ取られてしまう。"""
    with Session(committed_engine) as setup:
        member_id = make_user(setup, email="mine@example.com").id

    with app_session(committed_engine) as changing, app_session(committed_engine) as resetting:
        stale = changing.get(User, member_id)
        assert stale is not None
        fresh = resetting.get(User, member_id)
        assert fresh is not None
        users_service.set_password(fresh, hash_password("reset-by-owner-1", rounds=4))
        resetting.commit()

        with pytest.raises(AppError) as raised:
            _change_email_in(changing, member_id, "attacker@example.com")

    assert raised.value.status_code == 422
    assert "current_password" in raised.value.errors
    with Session(committed_engine) as check:
        saved = check.get(User, member_id)
        assert saved is not None
        assert saved.email == "mine@example.com"
        assert saved.email_verified_at is not None


def test_SNSログインの途中でメール確認が済んだら_アドレスを外さず確認済みの会員に紐づける(
    committed_engine: Engine,
) -> None:
    """確認を終えた会員がメールアドレスを失い、同じアドレスの別会員ができてしまわないこと。"""
    with Session(committed_engine) as setup:
        member = make_user(setup, email="mine@example.com", verified=False)
        member_id, token = member.id, _verification_token(member)

    profile = Profile(subject="g-123", name="本人", email="mine@example.com", email_verified=True)
    with app_session(committed_engine) as signing_in, app_session(committed_engine) as verifying:
        # SNSログインの処理が「未確認の会員」を読み込んだあとで、確認リンクの処理が確定する
        stale = signing_in.get(User, member_id)
        assert stale is not None and stale.email_verified_at is None
        owner = verifying.get(User, member_id)
        assert owner is not None
        auth_service.verify_email(verifying, owner, token, settings=get_settings(), now=NOW)

        user = oauth_service.sign_in(
            signing_in, PROVIDERS["google"], profile, settings=get_settings(), now=NOW
        )
        signed_in_id = user.id

    assert signed_in_id == member_id
    with Session(committed_engine) as check:
        members = check.scalars(select(User)).all()
        assert len(members) == 1
        saved = members[0]
        assert saved.email == "mine@example.com"
        assert saved.email_verified_at is not None
        assert saved.google_id == "g-123"


def test_コメントの直前にエピソードが消されたら404(committed_engine: Engine) -> None:
    with Session(committed_engine) as setup:
        owner, reader = make_user(setup), make_user(setup)
        episode = make_episode(setup, user=owner)
        reader_id, episode_id = reader.id, episode.id

    waited, results = run_while_first_is_pending(
        committed_engine,
        lambda session: session.delete(session.get(Episode, episode_id)),
        lambda session: comments_service.create(
            session,
            Actor(id=reader_id, is_admin=False),
            episode_id,
            CommentInput(body="間に合わなかった感想"),
        ),
    )

    assert waited
    assert len(results) == 1 and isinstance(results[0], AppError)
    assert results[0].status_code == 404


def test_いいねの直前にエピソードが消されたら404(committed_engine: Engine) -> None:
    with Session(committed_engine) as setup:
        owner, reader = make_user(setup), make_user(setup)
        episode = make_episode(setup, user=owner)
        reader_id, episode_id = reader.id, episode.id

    waited, results = run_while_first_is_pending(
        committed_engine,
        lambda session: session.delete(session.get(Episode, episode_id)),
        lambda session: episodes_service.like(
            session, Actor(id=reader_id, is_admin=False), episode_id
        ),
    )

    assert waited
    assert len(results) == 1 and isinstance(results[0], AppError)
    assert results[0].status_code == 404
