"""Support requests from the dashboard. Saved, then a worker emails the support inbox (reply goes straight to the
customer) and sends the customer a copy with its reference."""

import uuid
from dataclasses import replace

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound, RateLimited
from app.core.rate_limit import get_redis
from app.core.time import utcnow
from app.modules.accounts.models import Account
from app.modules.audit.service import Actor, record
from app.modules.auth.models import User
from app.modules.outbox.service import publish

from . import events
from .models import SupportRequest
from .schemas import AdminSupport, AdminSupportList, SupportIn

PER_HOUR = 6


async def create(db: AsyncSession, account_id: uuid.UUID, user: User, body: SupportIn, actor: Actor) -> SupportRequest:
    r = get_redis()
    bucket = f"rl:support:{user.id}"
    count = await r.incr(bucket)
    if count == 1:
        await r.expire(bucket, 3600)
    if count > PER_HOUR:
        raise RateLimited("You've sent several messages this hour. We'll answer those first; for anything urgent, "
                          "email support directly.")
    req = SupportRequest(account_id=account_id, user_id=user.id, user_email=user.email, user_name=user.full_name,
                         kind=body.kind, topic=body.topic, subject=body.subject.strip(), message=body.message.strip(),
                         page=body.page)
    db.add(req)
    await db.flush()
    await publish(db, events.SUPPORT_CREATED, "support_request", req.id, {"request_id": str(req.id)})
    await record(db, actor, f"support.{body.kind}", "support_request", req.id, {"subject": req.subject})
    return req


def _admin(req: SupportRequest, account_name: str) -> AdminSupport:
    return AdminSupport(id=req.id, number=req.number, kind=req.kind, topic=req.topic, subject=req.subject,
                        status=req.status, created_at=req.created_at, account_id=req.account_id,
                        account_name=account_name, user_email=req.user_email, user_name=req.user_name,
                        message=req.message, page=req.page, closed_at=req.closed_at)


async def admin_list(db: AsyncSession, status: str | None, kind: str | None, limit: int) -> AdminSupportList:
    cond = []
    if status:
        cond.append(SupportRequest.status == status)
    if kind:
        cond.append(SupportRequest.kind == kind)
    rows = (await db.execute(select(SupportRequest, Account.name).join(Account, Account.id == SupportRequest.account_id)
                             .where(*cond).order_by(SupportRequest.created_at.desc()).limit(limit))).all()
    open_count = await db.scalar(select(func.count()).select_from(SupportRequest)
                                 .where(SupportRequest.status == "open")) or 0
    total = await db.scalar(select(func.count()).select_from(SupportRequest).where(*cond)) or 0
    return AdminSupportList(items=[_admin(r, n) for r, n in rows], open=int(open_count), total=int(total))


async def set_status(db: AsyncSession, request_id: uuid.UUID, status: str, actor: Actor) -> None:
    req = await db.get(SupportRequest, request_id)
    if req is None:
        raise NotFound("Support request not found.")
    if req.status == status:
        return
    req.status = status
    req.closed_at, req.closed_by = (utcnow(), actor.id) if status == "closed" else (None, None)
    action = "admin.support_close" if status == "closed" else "admin.support_reopen"
    await record(db, replace(actor, account_id=req.account_id), action, "support_request", req.id,
                 {"number": req.number, "subject": req.subject})
