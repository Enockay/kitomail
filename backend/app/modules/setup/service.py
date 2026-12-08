"""Device setup (section 13). Never sees or stores a mailbox password."""

import uuid
from datetime import timedelta

from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core import secrets_store
from app.core.errors import AppError, NotFound
from app.core.security import hash_token, new_token
from app.core.time import utcnow
from app.db.session import set_tenant
from app.modules.audit.service import Actor, record
from app.modules.mailboxes import service as mailboxes
from app.modules.mailboxes.models import Mailbox
from app.modules.outbox.service import publish

from . import events
from .models import DeviceEnrollment, DeviceSetupLink
from .schemas import LinkIn
from .settings_builder import MailSettings, build_settings, detect_platform

BRAND = "KitoMail"
USABLE = ("active", "suspended", "provisioning")


def link_url(raw: str) -> str:
    return f"{settings.app_origin}/setup/{raw}"


def link_secret_key(link_id: uuid.UUID) -> str:
    return f"setuplink:{link_id}"


def build_link(account_id: uuid.UUID, mailbox_id: uuid.UUID, created_by: uuid.UUID | None,
               expires_days: int = 7, max_uses: int = 20,
               sent_to_email: str | None = None) -> tuple[DeviceSetupLink, str]:
    raw = new_token(24)
    link = DeviceSetupLink(account_id=account_id, mailbox_id=mailbox_id, created_by=created_by,
                           token_hash=hash_token(raw), expires_at=utcnow() + timedelta(days=expires_days),
                           max_uses=max_uses, sent_to_email=sent_to_email)
    return link, raw


def settings_for(mb: Mailbox) -> MailSettings:
    return build_settings(mb.address, mb.display_name, settings.mail_hostname)


async def create_link(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID, data: LinkIn,
                      actor: Actor) -> tuple[DeviceSetupLink, str]:
    mb = await mailboxes.get(db, account_id, mailbox_id)
    if mb.status not in USABLE:
        raise AppError("Setup links can only be made for working mailboxes.")
    link, raw = build_link(account_id, mb.id, actor.id, data.expires_days, data.max_uses,
                           str(data.send_to_email) if data.send_to_email else None)
    db.add(link)
    await db.flush()
    if link.sent_to_email:
        # The worker emails the link; it needs the raw token, which is never stored in the database.
        await secrets_store.put(link_secret_key(link.id), raw, ttl=3600)
        await publish(db, events.SETUP_LINK_CREATED, "device_setup_link", link.id,
                      {"link_id": str(link.id), "mailbox_id": str(mb.id)})
    await record(db, actor, "setup_link.create", "mailbox", mb.id, {"sent_to": link.sent_to_email})
    return link, link_url(raw)


async def list_links(db: AsyncSession, account_id: uuid.UUID, mailbox_id: uuid.UUID) -> list[DeviceSetupLink]:
    await mailboxes.get(db, account_id, mailbox_id)
    return list(await db.scalars(select(DeviceSetupLink).where(
        DeviceSetupLink.account_id == account_id, DeviceSetupLink.mailbox_id == mailbox_id)
        .order_by(DeviceSetupLink.created_at.desc())))


async def revoke_link(db: AsyncSession, account_id: uuid.UUID, link_id: uuid.UUID, actor: Actor) -> None:
    link = await db.scalar(select(DeviceSetupLink).where(DeviceSetupLink.id == link_id,
                                                         DeviceSetupLink.account_id == account_id))
    if link is None:
        raise NotFound("Setup link not found.")
    if link.revoked_at is None:
        link.revoked_at = utcnow()
        await record(db, actor, "setup_link.revoke", "mailbox", link.mailbox_id)


async def resolve_link(db: AsyncSession, raw: str, count_use: bool = True) -> tuple[DeviceSetupLink, Mailbox]:
    """Finds the tenant through a narrow SQL function, then scopes the transaction to it (RLS applies)."""
    invalid = NotFound("This setup link is not valid. Ask your administrator for a new one.")
    token_hash = hash_token(raw)
    account_id = await db.scalar(select(func.setup_link_account(token_hash)))
    if account_id is None:
        raise invalid
    await set_tenant(db, account_id)
    link = await db.scalar(select(DeviceSetupLink).where(DeviceSetupLink.token_hash == token_hash)
                           .with_for_update())
    if link is None or link.revoked_at or link.expires_at <= utcnow() or link.used_count >= link.max_uses:
        raise NotFound("This setup link has expired. Ask your administrator for a new one.")
    mb = await db.get(Mailbox, link.mailbox_id)
    if mb is None or mb.deleted_at is not None or mb.status not in USABLE:
        raise invalid
    if count_use:
        link.used_count += 1
    return link, mb


async def record_enrollment(db: AsyncSession, mb: Mailbox, method: str, user_agent: str | None) -> None:
    db.add(DeviceEnrollment(account_id=mb.account_id, mailbox_id=mb.id, platform=detect_platform(user_agent),
                            method=method, user_agent=(user_agent or "")[:400]))


async def domain_is_active(db: AsyncSession, name: str) -> bool:
    return bool(await db.scalar(select(func.platform_domain_active(cast(name.lower(), CITEXT)))))
