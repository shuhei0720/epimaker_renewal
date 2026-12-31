"""お問い合わせの手続き：回数制限 → 保存 → メール送信。"""

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.features.contact import repository
from app.features.contact.mails import contact_mails
from app.features.contact.schemas import ContactInput
from app.lib import rate_limit
from app.lib.config import Settings
from app.lib.errors import AppError, rate_limited
from app.lib.logging import log_info
from app.lib.mail import Mailer, MailError

MAIL_FAILED = (
    "お問い合わせを受け付けましたが、メールを送信できませんでした。時間をおいて再度お試しください。"
)
# (種類, 上限, 期間)。接続元 → 送信者アドレス → サイト全体の順に数える
PER_IP = ("contact.ip", 5, timedelta(hours=1))
PER_ADDRESS = ("contact.address", 3, timedelta(days=1))
SITE_WIDE = ("contact.site", 100, timedelta(days=1))


def submit(
    db: Session,
    data: ContactInput,
    *,
    ip: str,
    mailer: Mailer,
    settings: Settings,
    now: datetime,
) -> bool:
    """保存してメールを送る。送信者宛ての控えを送れたかどうかを返す。

    送信者宛ての控えは第三者のアドレスにも送れてしまうので、接続元・宛先・全体の3つで回数を抑える。
    """
    limits = ((PER_IP, ip), (PER_ADDRESS, data.email), (SITE_WIDE, "all"))
    for (action, limit, window), subject in limits:
        result = rate_limit.hit(
            db, action=action, subject=subject, limit=limit, window=window, now=now
        )
        if not result.allowed:
            raise rate_limited(retry_after=result.retry_after)

    contact = repository.add(db, title=data.title, body=data.body, email=data.email)
    contact_id = contact.id
    db.commit()  # メールの成否にかかわらず、受け付けた内容は残す
    log_info("contact.saved", contact_id=contact_id)

    to_admin, to_sender = contact_mails(
        app_name=settings.app_name,
        admin_to=settings.contact_to_email,
        title=data.title,
        body=data.body,
        email=data.email,
    )
    try:
        mailer.send(to_admin)
    except MailError:
        # 担当者に届いていないので、成功とは伝えない（失敗の記録は送信側が残す）
        raise AppError(502, MAIL_FAILED, code="mail_failed") from None
    try:
        mailer.send(to_sender)
    except MailError:
        return False  # 応答の mail_sent で利用者に伝える
    return True
