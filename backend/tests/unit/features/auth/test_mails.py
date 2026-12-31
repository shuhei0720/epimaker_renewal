from app.features.auth.mails import password_reset_mail, verification_mail
from app.features.users.mails import email_changed_notice


def test_確認メールは旧サイトと同じ件名と文言とリンクを持つ() -> None:
    mail = verification_mail(
        app_name="EpiMaker", to="a@example.com", url="https://x.example/verify?token=abc"
    )
    assert mail.to == "a@example.com"
    assert mail.subject == "メールアドレスの確認"
    for phrase in (
        "こんにちは",
        "ご登録ありがとうございます。",
        "新しいメンバーが増えて、とても嬉しいです。",
        "上記ボタンをクリックすると、ご登録が完了します！",
        "よろしくお願い申し上げます",
        "EpiMaker",
        "https://x.example/verify?token=abc",
    ):
        assert phrase in mail.text
        assert phrase.replace("&", "&amp;") in (mail.html or "") or "?" in phrase
    assert "このボタンをクリック" in (mail.html or "")
    assert 'href="https://x.example/verify?token=abc"' in (mail.html or "")


def test_再設定メールは旧サイトと同じ件名と文言とリンクを持つ() -> None:
    mail = password_reset_mail(
        app_name="EpiMaker", to="a@example.com", url="https://x.example/reset-password/tok"
    )
    assert mail.subject == "パスワードのリセット方法について"
    for phrase in (
        "こんにちは",
        "このメールはパスワードのリセットリクエストにより送信されています",
        "このパスワードリセット用リンクは 60分で有効期限が切れます",
        "パスワードのリセットリクエストをしていない場合には、本メールへの対応は不要です",
        "よろしくお願い申し上げます",
        "https://x.example/reset-password/tok",
    ):
        assert phrase in mail.text
    assert ">パスワードのリセット</a>" in (mail.html or "")


def test_HTMLに入れる値はエスケープする() -> None:
    mail = verification_mail(
        app_name="<b>Evil</b>", to="a@example.com", url='https://x.example/?a=1&b="2"'
    )
    html = mail.html or ""
    assert "<b>Evil</b>" not in html
    assert "&lt;b&gt;Evil&lt;/b&gt;" in html
    assert 'b="2"' not in html


def test_変更通知は変更前のアドレス宛てで新しいアドレスを書かない() -> None:
    mail = email_changed_notice(app_name="EpiMaker", to="old@example.com")
    assert mail.to == "old@example.com"
    assert mail.subject == "メールアドレスが変更されました"
    assert "メールアドレスが変更されました" in mail.text
