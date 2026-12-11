"""Mailbox service (sections 12.4 to 12.6). Passwords go to the engine once and are never stored."""

import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets_store
from app.core.errors import AppError, Conflict, NotFound
from app.core.time import utcnow
from app.modules.audit.service import Actor, record
from app.modules.billing import service as billing
from app.modules.domains import service as domains
from app.modules.outbox.service import publish

from . import events
from .models import Mailbox
from .rules import check_password, check_quota, generate_password, normalize_local_part
from .schemas import MailboxIn, MailboxPatch

RETENTION = timedelta(days=14)
USABLE_DOMAIN_STATES = ("active", "degraded")


def password_key(mailbox_id: uuid.UUID) -> str:
    return f"mbpw:{mailbox_id}"


async def _set_password(mailbox: Mailbox, domain_name: str, password: str | None) -> str | None:
    """Validates or generates, then hands the password to the worker. Returns it only if generated."""
    generated = None
    if password is None:
        password = generated = generate_password()
    else:
        check_password(password, mailbox.local_part, domain_name)
    await secrets_store.put(password_key(mailbox.id), password)
    return generated


async def request_mailbox(db: AsyncSession, account_id: uuid.UUID, data: MailboxIn,
                          actor: Actor) -> tuple[Mailbox, str | None]:
    domain = await domains.get_domain(db, account_id, data.domain_id)
    if domain.status not in USABLE_DOMAIN_STATES:
        raise AppError("Finish setting up this domain before creating mailboxes.", {"domain_status": domain.status})
    local_part = normalize_local_part(data.local_part)

    existing = await db.scalar(select(Mailbox).where(Mailbox.domain_id == domain.id,
                                                     Mailbox.local_part == local_part))
    if existing is not None:
        if existing.status == "deleting":
            raise Conflict("This address was deleted recently. Restore it instead.",
                           {"mailbox_id": str(existing.id)})
        raise Conflict("This address already exists.")
    from app.modules.aliases.models import Alias
    if await db.scalar(select(Alias.id).where(Alias.domain_id == domain.id, Alias.local_part == local_part)):
        raise Conflict(f"{local_part}@{domain.name} is an alias. Delete the alias first, or pick another address.",
                       {"field": "local_part"})

    count = await db.scalar(select(func.count()).select_from(Mailbox).where(
        Mailbox.account_id == account_id, Mailbox.deleted_at.is_(None)))
    await billing.check_limit(db, account_id, "mailboxes", count or 0)

    plan = await billing.account_plan(db, account_id)
    quota = data.quota_mb or plan.storage_mb_per_mailbox
    check_quota(quota, plan.storage_mb_per_mailbox)

    mb = Mailbox(account_id=account_id, domain_id=domain.id, mail_server_id=domain.mail_server_id,
                 local_part=local_part, address=f"{local_part}@{domain.name}", display_name=data.display_name,
                 quota_mb=quota, status="provisioning", desired_state="active", created_by=actor.id)
    db.add(mb)
    await db.flush()
    generated = await _set_password(mb, domain.name, data.password)
    payload = {"mailbox_id": str(mb.id)}
    if data.welcome_copy_to:
        payload["welcome_copy_to"] = str(data.welcome_copy_to)
    await publish(db, events.MAILBOX_REQUESTED, "mailbox", mb.id, payload)
    await record(db, actor, "mailbox.create", "mailbox", mb.id, {"address": mb.address, "quota_mb": quota})
    return mb, generated


async def get(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID,
              include_deleted: bool = False) -> Mailbox:
    q = select(Mailbox).where(Mailbox.id == mailbox_id, Mailbox.account_id == account_id)
    if not include_deleted:
        q = q.where(Mailbox.deleted_at.is_(None))
    mb = await db.scalar(q)
    if mb is None:
        raise NotFound("Mailbox not found.")
    return mb


async def list_mailboxes(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID | None = None,
                         q: str | None = None, after: str | None = None, limit: int = 50,
                         include_deleted: bool = False) -> list[Mailbox]:
    stmt = select(Mailbox).where(Mailbox.account_id == account_id)
    if not include_deleted:
        stmt = stmt.where(Mailbox.deleted_at.is_(None))
    if domain_id:
        stmt = stmt.where(Mailbox.domain_id == domain_id)
    if q:
        stmt = stmt.where(Mailbox.address.contains(q.lower(), autoescape=True))
    if after:
        stmt = stmt.where(Mailbox.address > after)
    return list(await db.scalars(stmt.order_by(Mailbox.address).limit(limit)))


async def reset_password(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, password: str | None,
                         actor: Actor) -> str | None:
    mb = await get(db, account_id, mailbox_id)
    domain = await domains.get_domain(db, account_id, mb.domain_id)
    if mb.status == "deleting":
        raise AppError("Restore this mailbox before changing its password.")
    generated = await _set_password(mb, domain.name, password)
    if mb.engine_ref is None:
        # Creation never reached the engine (for example the first password expired): retry creation.
        mb.status, mb.error = "provisioning", None
        await publish(db, events.MAILBOX_REQUESTED, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
    else:
        await publish(db, events.MAILBOX_PASSWORD_RESET, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
    await record(db, actor, "mailbox.password_reset", "mailbox", mb.id)
    return generated


async def update(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, patch: MailboxPatch,
                 actor: Actor) -> Mailbox:
    mb = await get(db, account_id, mailbox_id)
    if mb.status == "deleting":
        raise AppError("Restore this mailbox before changing it.")
    changes: dict[str, object] = {}
    if patch.display_name is not None and patch.display_name != mb.display_name:
        mb.display_name = changes["display_name"] = patch.display_name
    if patch.quota_mb is not None and patch.quota_mb != mb.quota_mb:
        plan = await billing.account_plan(db, account_id)
        check_quota(patch.quota_mb, plan.storage_mb_per_mailbox)
        if patch.quota_mb < mb.used_mb:
            raise AppError(f"This mailbox already uses {mb.used_mb} MB.", {"field": "quota_mb"})
        mb.quota_mb = changes["quota_mb"] = patch.quota_mb
    if patch.suspended is not None:
        desired = "suspended" if patch.suspended else "active"
        if desired != mb.desired_state:
            mb.desired_state = changes["desired_state"] = desired
            if mb.status in ("active", "suspended"):
                mb.status = desired
    if changes:
        await publish(db, events.MAILBOX_CHANGED, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
        await record(db, actor, "mailbox.update", "mailbox", mb.id, changes)
    return mb


async def delete(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, actor: Actor) -> Mailbox:
    """Login is disabled at once; mail is kept for the retention window, then purged (section 12.6)."""
    mb = await get(db, account_id, mailbox_id)
    now = utcnow()
    mb.status, mb.deleted_at, mb.purge_after = "deleting", now, now + RETENTION
    await publish(db, events.MAILBOX_DELETED, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
    await record(db, actor, "mailbox.delete", "mailbox", mb.id, {"address": mb.address})
    return mb


async def restore(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, actor: Actor) -> Mailbox:
    mb = await get(db, account_id, mailbox_id, include_deleted=True)
    if mb.status != "deleting" or mb.purge_after is None or mb.purge_after <= utcnow():
        raise AppError("This mailbox can no longer be restored.")
    count = await db.scalar(select(func.count()).select_from(Mailbox).where(
        Mailbox.account_id == account_id, Mailbox.deleted_at.is_(None)))
    await billing.check_limit(db, account_id, "mailboxes", count or 0)
    mb.status = mb.desired_state if mb.engine_ref else "error"
    mb.deleted_at = mb.purge_after = None
    await publish(db, events.MAILBOX_RESTORED, "mailbox", mb.id, {"mailbox_id": str(mb.id)})
    await record(db, actor, "mailbox.restore", "mailbox", mb.id)
    return mb


async def usage_totals(db: AsyncSession, account_id: uuid.UUID) -> dict[str, int]:
    row = (await db.execute(select(
        func.count(), func.coalesce(func.sum(Mailbox.used_mb), 0), func.coalesce(func.sum(Mailbox.quota_mb), 0),
        func.count().filter(Mailbox.used_mb >= Mailbox.quota_mb * 0.8),
    ).where(Mailbox.account_id == account_id, Mailbox.deleted_at.is_(None)))).one()
    return {"count": row[0], "used_mb": int(row[1]), "quota_mb": int(row[2]), "near_quota": row[3]}
