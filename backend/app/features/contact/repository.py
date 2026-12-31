"""contacts テーブルへのクエリ。"""

from sqlalchemy.orm import Session

from app.features.contact.models import Contact


def add(db: Session, *, title: str, body: str, email: str) -> Contact:
    contact = Contact(title=title, body=body, email=email)
    db.add(contact)
    db.flush()
    return contact
