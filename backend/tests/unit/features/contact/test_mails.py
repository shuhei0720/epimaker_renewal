import pytest

from app.features.contact.mails import contact_mails
from app.lib.mail import OutgoingMail, build_message

DETAILS = {
    "title": "ログインできません",
    "body": "昨日から<b>ログイン</b>できません。\n助けてください。",
    "email": "sender@example.com",
}


def mails() -> tuple[OutgoingMail, OutgoingMail]:
    return contact_mails(app_name="EpiMaker", admin_to="admin@example.com", **DETAILS)


def test_管理者宛てと送信者宛ての2通を作る() -> None:
    to_admin, to_sender = mails()
    assert to_admin.to == "admin@example.com"
    assert to_sender.to == "sender@example.com"
    assert to_admin.subject == to_sender.subject == "お問い合わせを受け付けました"


def test_本文は旧サイトと同じ文言と入力内容を持つ() -> None:
    for mail in mails():
        for phrase in (
            "お問い合わせ内容は次のとおりです。",
            "ログインできません",
            "昨日から<b>ログイン</b>できません。",
            "sender@example.com",
            "担当者よりご連絡いたしますので、今しばらくお待ちください。",
        ):
            assert phrase in mail.text


def test_HTML版では入力内容をエスケープする() -> None:
    for mail in mails():
        assert mail.html is not None
        assert "<b>ログイン</b>" not in mail.html
        assert "&lt;b&gt;ログイン&lt;/b&gt;" in mail.html


def test_返信先は管理者宛てにだけ付ける() -> None:
    to_admin, to_sender = mails()
    assert to_admin.reply_to == "sender@example.com"
    assert to_sender.reply_to is None


def test_差出人は常にサイトのアドレスで入力したアドレスは返信先にだけ入る() -> None:
    to_admin, _ = mails()
    message = build_message(to_admin, mail_from="noreply@epimaker.example", app_name="EpiMaker")
    assert "noreply@epimaker.example" in message["From"]
    assert "sender@example.com" not in message["From"]
    assert message["Reply-To"] == "sender@example.com"


def test_件名や宛先に改行を入れてもヘッダーを増やせない() -> None:
    to_admin, _ = contact_mails(
        app_name="EpiMaker",
        admin_to="admin@example.com",
        title="件名\r\nBcc: victim@example.com",
        body="本文",
        email="sender@example.com",
    )
    message = build_message(to_admin, mail_from="noreply@epimaker.example", app_name="EpiMaker")
    assert message["Bcc"] is None
    bad = OutgoingMail(to="a@example.com\r\nBcc: v@example.com", subject="s", text="t")
    with pytest.raises(ValueError, match="linefeed or carriage return"):
        build_message(bad, mail_from="noreply@epimaker.example", app_name="EpiMaker")
