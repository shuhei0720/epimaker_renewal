"""お問い合わせの API（ゲストも使える）。"""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy.orm import Session

from app.features.contact import service
from app.features.contact.schemas import ContactInput, ContactOut
from app.lib.client_ip import client_ip
from app.lib.clock import get_now
from app.lib.config import Settings, get_settings
from app.lib.db import get_db
from app.lib.mail import Mailer, get_mailer
from app.lib.validation import parse_input

router = APIRouter(prefix="/api/contact", tags=["contact"])

DONE = "メールを送信しました。ご確認ください。"


@router.post("", status_code=201, response_model=ContactOut)
def submit_contact(
    request: Request,
    payload: Annotated[dict[str, Any], Body()],
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    now: datetime = Depends(get_now),
) -> ContactOut:
    data = parse_input(ContactInput, payload)
    mail_sent = service.submit(
        db, data, ip=client_ip(request, settings), mailer=mailer, settings=settings, now=now
    )
    return ContactOut(message=DONE, mail_sent=mail_sent)
