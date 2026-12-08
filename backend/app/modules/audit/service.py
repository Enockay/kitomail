import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from .models import AuditLog


@dataclass(frozen=True)
class Actor:
    type: str                     # user, api_key, system
    id: uuid.UUID | None = None
    account_id: uuid.UUID | None = None
    ip: str | None = None
    user_agent: str | None = None


SYSTEM = Actor(type="system")


async def record(session: AsyncSession, actor: Actor, action: str, target_type: str | None = None,
                 target_id: uuid.UUID | None = None, meta: dict[str, Any] | None = None) -> None:
    session.add(AuditLog(account_id=actor.account_id, actor_type=actor.type, actor_id=actor.id,
                         action=action, target_type=target_type, target_id=target_id,
                         ip=actor.ip, user_agent=actor.user_agent, meta=meta or {}))
