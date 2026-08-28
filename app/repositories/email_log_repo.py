from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import EmailType
from app.domain.models import EmailLog


def already_sent(db: Session, event_id: str, email_type: EmailType) -> bool:
    stmt = select(EmailLog).where(
        EmailLog.event_id == event_id, EmailLog.type == email_type
    )
    return db.scalar(stmt) is not None


def record(
    db: Session,
    customer_id: int,
    email_type: EmailType,
    to: str,
    provider_message_id: str | None,
    event_id: str | None,
) -> None:
    db.add(
        EmailLog(
            customer_id=customer_id,
            type=email_type,
            to=to,
            provider_message_id=provider_message_id,
            event_id=event_id,
        )
    )
