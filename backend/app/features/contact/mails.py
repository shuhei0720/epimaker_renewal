"""お問い合わせのメール文面（旧サイトと同じ文言）。"""

from html import escape

from app.lib.mail import OutgoingMail

SUBJECT = "お問い合わせを受け付けました"
OPENING = "お問い合わせ内容は次のとおりです。"
CLOSING = "担当者よりご連絡いたしますので、今しばらくお待ちください。"
RULE = "ーーーー"


def contact_mails(
    *, app_name: str, admin_to: str, title: str, body: str, email: str
) -> tuple[OutgoingMail, OutgoingMail]:
    """管理者宛て（返信先＝送信者）と、送信者宛ての控えを作る。

    件名は固定にして、入力値はメールのヘッダーに入れない（返信先のアドレスだけは検証済みの値）。
    """
    details = [
        ("件名", title),
        ("お問い合わせ内容", body),
        ("返信先メールアドレス", email),
    ]
    text = "\n".join(
        [OPENING, RULE, *(f"{label}：{value}" for label, value in details), RULE, CLOSING, app_name]
    )
    rows = "".join(
        f'<p style="white-space: pre-wrap;">{escape(label)}：{escape(value)}</p>'
        for label, value in details
    )
    html = (
        '<div style="font-family: sans-serif; line-height: 1.7;">'
        f"<p>{escape(OPENING)}</p>{RULE}{rows}{RULE}<p>{escape(CLOSING)}</p>"
        f"<p>{escape(app_name)}</p>"
        "</div>"
    )
    to_admin = OutgoingMail(to=admin_to, subject=SUBJECT, text=text, html=html, reply_to=email)
    to_sender = OutgoingMail(to=email, subject=SUBJECT, text=text, html=html)
    return to_admin, to_sender
