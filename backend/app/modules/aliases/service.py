"""Alias service. Rows here are the account's view; the worker writes each change to the mail engine."""

import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, Conflict, NotFound
from app.modules.audit.service import Actor, record
from app.modules.billing import service as billing
from app.modules.domains import service as domains
from app.modules.domains.models import Domain
from app.modules.mailboxes.models import Mailbox
from app.modules.mailboxes.rules import normalize_local_part
from app.modules.outbox.service import publish

from . import events
from .models import Alias
from .schemas import AliasIn, AliasPatch

USABLE_DOMAIN_STATES = ("active", "degraded")
ENGINE_MAX = 255     # mail.aliases.destination_address is VARCHAR(255): every destination, comma separated
_ADDRESS = re.compile(r"^[^@\s,;<>\"']{1,64}@[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$")


async def _destinations(db: AsyncSession, account_id: uuid.UUID, address: str, raw: list[str]) -> list[str]:
    """Lowercased and de-duplicated. Addresses on the account's own domains must be a mailbox or alias that
    exists, or the mail would bounce; other addresses are forwarded as they are."""
    out = list(dict.fromkeys(a.strip().lower() for a in raw if a.strip()))
    if not out:
        raise AppError("Add at least one address for its mail to go to.", {"field": "destinations"})
    for a in out:
        if not _ADDRESS.match(a):
            raise AppError(f"{a} is not a valid email address.", {"field": "destinations"})
        if a == address:
            raise AppError("An alias cannot send its mail to itself.", {"field": "destinations"})
    own = set(await db.scalars(select(Domain.name).where(Domain.account_id == account_id,
                                                         Domain.deleted_at.is_(None))))
    local = [a for a in out if a.rsplit("@", 1)[1] in own]
    if local:
        found = set(await db.scalars(select(Mailbox.address).where(
            Mailbox.account_id == account_id, Mailbox.deleted_at.is_(None), Mailbox.address.in_(local))))
        found |= set(await db.scalars(select(Alias.address).where(
            Alias.account_id == account_id, Alias.status != "deleting", Alias.address.in_(local))))
        missing = [a for a in local if a not in {str(f).lower() for f in found}]
        if missing:
            raise AppError(f"There is no mailbox called {missing[0]}. Create it first, or check the spelling.",
                           {"field": "destinations", "missing": missing})
    if len(", ".join(out)) > ENGINE_MAX:
        raise AppError("Too many addresses for one alias: their total length must stay under 255 characters.",
                       {"field": "destinations"})
    return out


async def get(db: AsyncSession, account_id: uuid.UUID, alias_id: uuid.UUID) -> Alias:
    a = await db.scalar(select(Alias).where(Alias.id == alias_id, Alias.account_id == account_id))
    if a is None:
        raise NotFound("Alias not found.")
    return a


async def list_aliases(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID | None = None,
                       q: str | None = None) -> list[Alias]:
    stmt = select(Alias).where(Alias.account_id == account_id, Alias.status != "deleting")
    if domain_id:
        stmt = stmt.where(Alias.domain_id == domain_id)
    if q:
        stmt = stmt.where(Alias.address.contains(q.lower(), autoescape=True))
    return list(await db.scalars(stmt.order_by(Alias.address).limit(1000)))


async def count(db: AsyncSession, account_id: uuid.UUID) -> int:
    return await db.scalar(select(func.count()).select_from(Alias).where(
        Alias.account_id == account_id, Alias.status != "deleting")) or 0


async def create(db: AsyncSession, account_id: uuid.UUID, data: AliasIn, actor: Actor) -> Alias:
    domain = await domains.get_domain(db, account_id, data.domain_id)
    if domain.status not in USABLE_DOMAIN_STATES:
        raise AppError("Finish setting up this domain before adding aliases.", {"domain_status": domain.status})
    local_part = normalize_local_part(data.local_part)
    address = f"{local_part}@{domain.name}"
    taken = await db.scalar(select(Mailbox).where(Mailbox.domain_id == domain.id, Mailbox.local_part == local_part))
    if taken is not None:
        raise Conflict(f"{address} is a mailbox. Pick another address, or delete the mailbox first."
                       if taken.status != "deleting" else
                       f"{address} was a mailbox deleted recently and can still be restored. Pick another address.",
                       {"field": "local_part"})
    existing = await db.scalar(select(Alias).where(Alias.domain_id == domain.id, Alias.local_part == local_part))
    if existing is not None:
        raise Conflict("This alias already exists." if existing.status != "deleting"
                       else "This alias is still being removed. Try again in a minute.", {"field": "local_part"})
    await billing.check_limit(db, account_id, "aliases", await count(db, account_id))
    destinations = await _destinations(db, account_id, address, data.destinations)

    alias = Alias(account_id=account_id, domain_id=domain.id, mail_server_id=domain.mail_server_id,
                  local_part=local_part, address=address, destinations=destinations,
                  description=data.description or None, status="provisioning", created_by=actor.id)
    db.add(alias)
    await db.flush()
    await publish(db, events.ALIAS_CHANGED, "alias", alias.id, {"alias_id": str(alias.id)})
    await record(db, actor, "alias.create", "alias", alias.id, {"address": address, "destinations": destinations})
    return alias


async def update(db: AsyncSession, account_id: uuid.UUID, alias_id: uuid.UUID, patch: AliasPatch,
                 actor: Actor) -> Alias:
    alias = await get(db, account_id, alias_id)
    if alias.status == "deleting":
        raise AppError("This alias is being removed.")
    changes: dict[str, object] = {}
    if "description" in patch.model_fields_set and (patch.description or None) != alias.description:
        alias.description = changes["description"] = patch.description or None
    if patch.destinations is not None:
        destinations = await _destinations(db, account_id, alias.address, patch.destinations)
        if destinations != alias.destinations:
            alias.destinations = changes["destinations"] = destinations
            alias.status, alias.error = "provisioning", None
            await publish(db, events.ALIAS_CHANGED, "alias", alias.id, {"alias_id": str(alias.id)})
    if changes:
        await record(db, actor, "alias.update", "alias", alias.id, changes)
        await db.flush()
        await db.refresh(alias)   # updated_at is set by the database
    return alias


async def retry(db: AsyncSession, account_id: uuid.UUID, alias_id: uuid.UUID, actor: Actor) -> Alias:
    alias = await get(db, account_id, alias_id)
    if alias.status != "error":
        return alias
    alias.status, alias.error = "provisioning", None
    await publish(db, events.ALIAS_CHANGED, "alias", alias.id, {"alias_id": str(alias.id)})
    await record(db, actor, "alias.retry", "alias", alias.id)
    await db.flush()
    await db.refresh(alias)
    return alias


async def delete(db: AsyncSession, account_id: uuid.UUID, alias_id: uuid.UUID, actor: Actor) -> None:
    alias = await get(db, account_id, alias_id)
    if alias.status == "deleting":
        return
    alias.status = "deleting"
    await publish(db, events.ALIAS_DELETED, "alias", alias.id,
                  {"alias_id": str(alias.id), "engine_ref": alias.engine_ref})
    await record(db, actor, "alias.delete", "alias", alias.id, {"address": alias.address})
