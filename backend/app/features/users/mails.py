"""会員機能が送るメールの文面。"""

from app.lib.mail import OutgoingMail


def email_changed_notice(*, app_name: str, to: str) -> OutgoingMail:
    """変更前のアドレスへ送る通知（本人が変えていない場合に気づけるように）。"""
    text = "\n".join(
        [
            "こんにちは",
            "",
            f"{app_name} に登録されているメールアドレスが変更されました。",
            "この変更に心当たりがない場合は、お問い合わせフォームからご連絡ください。",
            "",
            "よろしくお願い申し上げます",
            app_name,
        ]
    )
    return OutgoingMail(to=to, subject="メールアドレスが変更されました", text=text)
