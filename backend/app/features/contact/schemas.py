"""お問い合わせの入力と応答の形。"""

from typing import Annotated

from pydantic import BaseModel, Field

from app.features.users.schemas import EmailField
from app.lib.text import TrimmedStr


class ContactInput(BaseModel):
    title: Annotated[TrimmedStr, Field(title="件名", min_length=1, max_length=255)]
    body: Annotated[TrimmedStr, Field(title="本文", min_length=1, max_length=1000)]
    email: EmailField


class ContactOut(BaseModel):
    message: str
    mail_sent: bool
