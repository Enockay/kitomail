"""Outbound limits as the dashboard sees them: current use, and resuming a paused mailbox."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.rate_limit import get_redis
from app.modules.audit.service import Actor, record
from app.modules.billing import service as billing
from app.modules.mailboxes import service as mailboxes
from app.modules.mailboxes.schemas import SendingOut
from app.modules.outbox.service import publish

from . import events
from .limits import hourly_limit, paused_key, window_keys


async def sending(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID) -> SendingOut:
    mb = await mailboxes.get(db, account_id, mailbox_id, include_deleted=True)
    plan = await billing.account_plan(db, account_id)
    hour_key, day_key = window_keys(mb.id, datetime.now(UTC))
    hour, day = await get_redis().mget(hour_key, day_key)
    return SendingOut(sent_this_hour=int(hour or 0), sent_today=int(day or 0),
                      hourly_limit=hourly_limit(plan.outbound_per_day_per_mailbox),
                      daily_limit=plan.outbound_per_day_per_mailbox,
                      paused_at=mb.sending_paused_at, paused_reason=mb.sending_paused_reason)


async def resume(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, actor: Actor) -> SendingOut:
    mb = await mailboxes.get(db, account_id, mailbox_id)
    if mb.sending_paused_at is None:
        raise AppError("Sending is not paused for this mailbox.")
    reason = mb.sending_paused_reason
    mb.sending_paused_at = mb.sending_paused_reason = None
    hour_key, _ = window_keys(mb.id, datetime.now(UTC))
    # Clear this hour's count too, or the next message would pause the mailbox again at once.
    await get_redis().delete(paused_key(mb.id), hour_key)
    await publish(db, events.SENDING_RESUMED, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
    await record(db, actor, "mailbox.sending_resume", "mailbox", mb.id, {"reason": reason})
    await db.flush()
    return await sending(db, account_id, mailbox_id)
