"""DNS service for the API process. It records intent and publishes events; workers talk to providers."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import encrypt_json
from app.core.errors import AppError, Conflict, NotFound, ProviderError
from app.core.time import utcnow
from app.modules.audit.service import Actor, record
from app.modules.outbox.service import publish

from . import events
from .models import DnsChangePlan, DnsConnection, DnsRecord
from .schemas import ConnectionIn


def credentials_aad(connection_id: uuid.UUID) -> bytes:
    """Binds ciphertext to its row, so it cannot be copied onto another connection."""
    return f"dns_connection:{connection_id}".encode()


def clean_credentials(data: ConnectionIn) -> dict[str, str]:
    """Exactly the fields the provider needs, trimmed and checked. Unknown fields are dropped."""
    from .providers import catalog
    from .providers.netsafe import normalize_host

    info = catalog.get(data.provider)
    if info is None:
        raise AppError("That DNS provider is not supported yet.", {"field": "provider"})
    given = dict(data.credentials)
    if data.provider == "spaceship":
        given.setdefault("api_key", data.api_key or "")
        given.setdefault("api_secret", data.api_secret or "")
    out: dict[str, str] = {}
    for f in info.fields:
        v = (given.get(f.key) or "").strip()
        if not (f.min_len <= len(v) <= f.max_len):
            label = f.label if f.label[1:2].isupper() else f.label[:1].lower() + f.label[1:]   # keep "API token"
            raise AppError(f"Enter the {label}.", {"field": f.key})
        out[f.key] = v
    if "host" in out:
        try:
            out["host"] = normalize_host(out["host"])
        except ProviderError as exc:
            raise AppError(str(exc), {"field": "host"}) from exc
    return out


async def connect_provider(db: AsyncSession, account_id: uuid.UUID, data: ConnectionIn, actor: Actor) -> DnsConnection:
    creds = clean_credentials(data)
    conn = DnsConnection(account_id=account_id, provider=data.provider, label=data.label,
                         status="pending", created_by=actor.id)
    db.add(conn)
    await db.flush()
    conn.credentials_enc = encrypt_json(creds, credentials_aad(conn.id))
    await record(db, actor, "dns_connection.create", "dns_connection", conn.id, {"provider": data.provider})
    return conn


async def list_connections(db: AsyncSession, account_id: uuid.UUID) -> list[DnsConnection]:
    rows = await db.scalars(select(DnsConnection).where(DnsConnection.account_id == account_id,
                                                        DnsConnection.status != "revoked")
                            .order_by(DnsConnection.created_at))
    return list(rows)


async def get_connection(db: AsyncSession, account_id: uuid.UUID, conn_id: uuid.UUID) -> DnsConnection:
    conn = await db.scalar(select(DnsConnection).where(DnsConnection.id == conn_id,
                                                       DnsConnection.account_id == account_id))
    if conn is None or conn.status == "revoked":
        raise NotFound("DNS connection not found.")
    return conn


async def request_connection_test(db: AsyncSession, account_id: uuid.UUID, conn_id: uuid.UUID,
                                  domain: str) -> DnsConnection:
    conn = await get_connection(db, account_id, conn_id)
    conn.status, conn.last_error = "pending", None
    await publish(db, events.CONNECTION_TEST_REQUESTED, "dns_connection", conn.id,
                  {"connection_id": str(conn.id), "domain": domain})
    return conn


async def delete_connection(db: AsyncSession, account_id: uuid.UUID, conn_id: uuid.UUID, actor: Actor) -> None:
    """Disconnecting deletes the ciphertext (section 16). Domains using it fall back to manual mode."""
    conn = await get_connection(db, account_id, conn_id)
    conn.credentials_enc, conn.status = None, "revoked"
    await record(db, actor, "dns_connection.delete", "dns_connection", conn.id)


async def list_records(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID) -> list[DnsRecord]:
    rows = await db.scalars(select(DnsRecord).where(DnsRecord.account_id == account_id,
                                                    DnsRecord.domain_id == domain_id)
                            .order_by(DnsRecord.purpose))
    return list(rows)


async def get_plan(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID,
                   plan_id: uuid.UUID) -> DnsChangePlan:
    plan = await db.scalar(select(DnsChangePlan).where(DnsChangePlan.id == plan_id,
                                                       DnsChangePlan.domain_id == domain_id,
                                                       DnsChangePlan.account_id == account_id))
    if plan is None:
        raise NotFound("Change plan not found.")
    return plan


async def latest_plan(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID) -> DnsChangePlan | None:
    return await db.scalar(select(DnsChangePlan).where(DnsChangePlan.domain_id == domain_id,
                                                       DnsChangePlan.account_id == account_id)
                           .order_by(DnsChangePlan.created_at.desc()).limit(1))


async def approve_plan(db: AsyncSession, account_id: uuid.UUID, domain_id: uuid.UUID, plan_id: uuid.UUID,
                       confirm_destructive: bool, actor: Actor) -> DnsChangePlan:
    plan = await get_plan(db, account_id, domain_id, plan_id)
    if plan.status != "draft":
        raise Conflict(f"This plan is already {plan.status}.")
    if any(i["action"] == "conflict" for i in plan.items):
        raise AppError("Resolve the conflicts in this plan before applying it.")
    if any(i.get("destructive") for i in plan.items) and not confirm_destructive:
        raise AppError("This plan removes existing records. Confirm that you understand mail will move.",
                       {"needs": "confirm_destructive"})
    plan.status, plan.approved_by, plan.approved_at = "approved", actor.id, utcnow()
    await publish(db, events.PLAN_APPROVED, "dns_change_plan", plan.id, {"plan_id": str(plan.id)})
    await record(db, actor, "dns.plan_approve", "dns_change_plan", plan.id)
    return plan


async def request_plan(db: AsyncSession, domain_id: uuid.UUID) -> None:
    await publish(db, events.PLAN_REQUESTED, "domain", domain_id, {"domain_id": str(domain_id)})


async def request_check(db: AsyncSession, domain_id: uuid.UUID) -> None:
    await publish(db, events.CHECK_REQUESTED, "domain", domain_id,
                  {"domain_id": str(domain_id), "attempt": 0, "once": True, "manual": True})
