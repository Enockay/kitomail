"""Transactional outbox (section 7.4).

publish() adds the event to the caller's session, so it commits with the state change.
The dispatcher in workers/tasks/outbox.py moves pending events to Celery.
"""

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from .models import OutboxEvent


def _event(topic: str, aggregate_type: str, aggregate_id: uuid.UUID | None,
           payload: dict[str, Any]) -> OutboxEvent:
    return OutboxEvent(topic=topic, aggregate_type=aggregate_type, aggregate_id=aggregate_id,
                       payload=payload, status="pending")


async def publish(session: AsyncSession, topic: str, aggregate_type: str,
                  aggregate_id: uuid.UUID | None, payload: dict[str, Any]) -> None:
    session.add(_event(topic, aggregate_type, aggregate_id, payload))


def publish_sync(session: Session, topic: str, aggregate_type: str,
                 aggregate_id: uuid.UUID | None, payload: dict[str, Any]) -> None:
    session.add(_event(topic, aggregate_type, aggregate_id, payload))
