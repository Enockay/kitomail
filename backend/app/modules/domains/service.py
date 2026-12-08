import secrets
import uuid

from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.errors import AppError, Conflict, Forbidden, NotFound
from app.modules.audit.service import Actor, record
from app.modules.auth.models import User
from app.modules.billing import service as billing
from app.modules.dns import service as dns
from app.modules.engine import service as engine
from app.modules.outbox.service import publish

from . import events
from .models import Domain
from .schemas import DomainIn
from .validation import normalize_domain


async def add_domain(db: AsyncSession, account_id: uuid.UUID, user: User, data: DomainIn, actor: Actor) -> Domain:
    if user.email_verified_at is None:
        raise Forbidden("Confirm your email address before adding a domain.")
    name = normalize_domain(data.name, settings.platform_domain)

    count = await db.scalar(select(func.count()).select_from(Domain).where(
        Domain.account_id == account_id, Domain.deleted_at.is_(None)))
    await billing.check_limit(db, account_id, "domains", count or 0)

    # Global uniqueness check needs to see other tenants, so it only asks whether the name exists.
    if await db.scalar(select(func.platform_domain_exists(cast(name, CITEXT)))):
        raise Conflict("This domain is already on the platform. If you own it, contact support.")

    if data.dns_connection_id:
        conn = await dns.get_connection(db, account_id, data.dns_connection_id)
        mode, conn_id = "auto", conn.id
    else:
        mode, conn_id = "manual", None

    domain = Domain(account_id=account_id, name=name, status="pending", dns_mode=mode,
                    dns_connection_id=conn_id, verification_token=secrets.token_hex(16),
                    mail_server_id=await engine.pick_server(db))
    db.add(domain)
    await db.flush()
    await publish(db, events.DOMAIN_CREATED, "domain", domain.id, {"domain_id": str(domain.id)})
    await record(db, actor, "domain.create", "domain", domain.id, {"name": name, "dns_mode": mode})
    return domain


async def list_domains(db: AsyncSession, account_id: uuid.UUID) -> list[Domain]:
    rows = await db.scalars(select(Domain).where(Domain.account_id == account_id, Domain.deleted_at.is_(None))
                            .order_by(Domain.name))
    return list(rows)


async def get_domain(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID) -> Domain:
    d = await db.scalar(select(Domain).where(Domain.id == domain_id, Domain.account_id == account_id,
                                             Domain.deleted_at.is_(None)))
    if d is None:
        raise NotFound("Domain not found.")
    return d


async def retry(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID) -> Domain:
    d = await get_domain(db, account_id, domain_id)
    if d.status != "error":
        raise AppError("Only a domain in error can be retried.")
    d.status, d.error = "pending", None
    await publish(db, events.DOMAIN_CREATED, "domain", d.id, {"domain_id": str(d.id)})
    return d
