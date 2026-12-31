"""メール送信（SMTP）。送信の境界はここだけに置く。"""

import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from typing import Protocol

from fastapi import Depends

from app.lib.config import Settings, get_settings
from app.lib.logging import log_error

SMTP_TIMEOUT_SECONDS = 10


class MailError(Exception):
    """メールを送れなかった（未設定・接続失敗・拒否）。"""


@dataclass(frozen=True)
class OutgoingMail:
    to: str
    subject: str
    text: str
    html: str | None = None
    reply_to: str | None = None


class Mailer(Protocol):
    def send(self, mail: OutgoingMail) -> None: ...


def build_message(mail: OutgoingMail, *, mail_from: str, app_name: str) -> EmailMessage:
    """宛先などに改行が混ざっていれば EmailMessage が ValueError を出す（ヘッダー注入を防ぐ）。"""
    message = EmailMessage()
    message["From"] = formataddr((app_name, mail_from))
    message["To"] = mail.to
    message["Subject"] = mail.subject
    if mail.reply_to:
        message["Reply-To"] = mail.reply_to
    message.set_content(mail.text)
    if mail.html is not None:
        message.add_alternative(mail.html, subtype="html")
    return message


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, mail: OutgoingMail) -> None:
        settings = self._settings
        if not settings.mail_configured:
            error = MailError("mail is not configured")
            log_error("mail.not_configured", err=error)
            raise error
        try:
            message = build_message(mail, mail_from=settings.mail_from, app_name=settings.app_name)
            with self._connect() as smtp:
                if settings.smtp_username:
                    smtp.login(settings.smtp_username, settings.smtp_password)
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException, ValueError) as error:
            log_error("mail.send_failed", err=error)
            raise MailError("mail could not be sent") from error

    def _connect(self) -> smtplib.SMTP:
        settings = self._settings
        if settings.smtp_security == "ssl":
            return smtplib.SMTP_SSL(
                settings.smtp_host,
                settings.smtp_port,
                timeout=SMTP_TIMEOUT_SECONDS,
                context=ssl.create_default_context(),
            )
        smtp = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=SMTP_TIMEOUT_SECONDS)
        if settings.smtp_security == "starttls":
            smtp.starttls(context=ssl.create_default_context())
        return smtp


def get_mailer(settings: Settings = Depends(get_settings)) -> Mailer:
    return SmtpMailer(settings)
