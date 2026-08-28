from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import ProcessedEvent


def already_processed(db: Session, event_id: str) -> bool:
    return db.get(ProcessedEvent, event_id) is not None


def mark_processed(db: Session, event_id: str, event_type: str) -> None:
    db.add(ProcessedEvent(stripe_event_id=event_id, type=event_type))
