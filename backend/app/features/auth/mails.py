"""認証が送るメールの文面（文言は要件定義の AUTH-02・AUTH-06 で決めている）。"""

from html import escape

from app.lib.mail import OutgoingMail


def _html(lines: list[str], *, button_label: str, url: str, closing: list[str]) -> str:
    paragraphs = "".join(f"<p>{escape(line)}</p>" for line in lines)
    ending = "".join(f"<p>{escape(line)}</p>" for line in closing)
    safe_url = escape(url, quote=True)
    return (
        '<div style="font-family: sans-serif; line-height: 1.7;">'
        f"{paragraphs}"
        f'<p><a href="{safe_url}" style="display:inline-block;padding:10px 18px;'
        f'background:#2d3748;color:#ffffff;text-decoration:none;border-radius:4px;">'
        f"{escape(button_label)}</a></p>"
        f"{ending}"
        f"<p>ボタンを押せない場合は、次のURLをブラウザに貼り付けてください。<br>{safe_url}</p>"
        "</div>"
    )


def verification_mail(*, app_name: str, to: str, url: str) -> OutgoingMail:
    opening = [
        "こんにちは",
        "ご登録ありがとうございます。",
        "新しいメンバーが増えて、とても嬉しいです。",
    ]
    closing = [
        "上記ボタンをクリックすると、ご登録が完了します！",
        "よろしくお願い申し上げます",
        app_name,
    ]
    text = "\n".join([*opening, "", "このボタンをクリック:", url, "", *closing])
    html = _html(opening, button_label="このボタンをクリック", url=url, closing=closing)
    return OutgoingMail(to=to, subject="メールアドレスの確認", text=text, html=html)


def password_reset_mail(*, app_name: str, to: str, url: str) -> OutgoingMail:
    opening = ["こんにちは", "このメールはパスワードのリセットリクエストにより送信されています"]
    closing = [
        "このパスワードリセット用リンクは 60分で有効期限が切れます",
        "パスワードのリセットリクエストをしていない場合には、本メールへの対応は不要です",
        "よろしくお願い申し上げます",
        app_name,
    ]
    text = "\n".join([*opening, "", "パスワードのリセット:", url, "", *closing])
    html = _html(opening, button_label="パスワードのリセット", url=url, closing=closing)
    return OutgoingMail(to=to, subject="パスワードのリセット方法について", text=text, html=html)
