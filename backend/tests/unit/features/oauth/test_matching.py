from app.features.oauth.matching import Action, Decision, Member, Profile, decide


def member(user_id: int, *, verified: bool = True, subject: str | None = None) -> Member:
    return Member(id=user_id, email_verified=verified, provider_subject=subject)


def test_SNS側のIDが一致する会員でログインする() -> None:
    decision = decide(by_subject=member(1, subject="s-1"), by_email=None)
    assert decision == Decision(Action.LOGIN, user_id=1)


def test_IDの一致はメールアドレスの一致より優先される() -> None:
    decision = decide(by_subject=member(1, subject="s-1"), by_email=member(2))
    assert decision == Decision(Action.LOGIN, user_id=1)


def test_確認済みどうしでメールアドレスが一致すれば紐づける() -> None:
    decision = decide(by_subject=None, by_email=member(2))
    assert decision == Decision(Action.LINK, user_id=2)


def test_紐づけ先が同じプロバイダの別IDを持っていたら拒否する() -> None:
    decision = decide(by_subject=None, by_email=member(2, subject="other-subject"))
    assert decision == Decision(Action.REJECT, user_id=None)


def test_相手がメール未確認なら紐づけずアドレスを外して新規作成と判定する() -> None:
    decision = decide(by_subject=None, by_email=member(2, verified=False))
    assert decision == Decision(Action.RELEASE_EMAIL_AND_CREATE, user_id=2)


def test_未確認の相手は別IDを持っていても引き継がない() -> None:
    decision = decide(by_subject=None, by_email=member(2, verified=False, subject="other"))
    assert decision == Decision(Action.RELEASE_EMAIL_AND_CREATE, user_id=2)


def test_どの会員とも一致しなければ新規作成する() -> None:
    assert decide(by_subject=None, by_email=None) == Decision(Action.CREATE, user_id=None)


def test_確認済みと保証されたメールアドレスだけを小文字にして使う() -> None:
    verified = Profile(subject="s", name="n", email=" Taro@Example.com ", email_verified=True)
    assert verified.verified_email == "taro@example.com"


def test_確認済みでないメールアドレスは使わない() -> None:
    unverified = Profile(subject="s", name="n", email="taro@example.com", email_verified=False)
    assert unverified.verified_email is None


def test_メールアドレスが無い空である長すぎる形式が違う場合は使わない() -> None:
    for email in (None, "", "   ", "a" * 250 + "@example.com", "not-an-email", "a@b\r\nc"):
        profile = Profile(subject="s", name="n", email=email, email_verified=True)
        assert profile.verified_email is None, email


def test_表示名は前後の空白を除き255文字に切り空なら既定の名前にする() -> None:
    assert Profile(subject="s", name="  太郎 ", email=None).display_name("Google") == "太郎"
    assert len(Profile(subject="s", name="あ" * 300, email=None).display_name("Google")) == 255
    assert Profile(subject="s", name="  ", email=None).display_name("LINE") == "LINEユーザー"
    assert Profile(subject="s", name=None, email=None).display_name("X") == "Xユーザー"
