"""外部との境界（メール・時刻）の差し替え。"""

from datetime import datetime, timedelta

from app.lib.mail import MailError, OutgoingMail


class RecordingMailer:
    """送信されたメールを記録する。fail_to に入れた宛先への送信は失敗させる。"""

    def __init__(self) -> None:
        self.sent: list[OutgoingMail] = []
        self.fail_to: set[str] = set()
        self.fail_all = False

    def send(self, mail: OutgoingMail) -> None:
        if self.fail_all or mail.to in self.fail_to:
            raise MailError("simulated failure")
        self.sent.append(mail)

    def to(self, address: str) -> list[OutgoingMail]:
        return [mail for mail in self.sent if mail.to == address]


class FixedClock:
    """現在時刻を固定し、テストから進められるようにする。"""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now = self.now + timedelta(**delta)
