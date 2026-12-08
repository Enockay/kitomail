"""Domain lifecycle tasks (sections 7.3 and 12.2). Every task is idempotent."""

import uuid

from sqlalchemy import select

from app.config import settings
from app.core.errors import ProviderError, ProviderTransientError
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.dns.models import DnsRecord
from app.modules.dns.records import PlatformDns, build_desired
from app.modules.domains import events as domain_events
from app.modules.domains.models import Domain
from app.modules.engine.models import MailServer
from app.modules.engine.registry import for_server
from app.modules.outbox.service import publish_sync
from app.workers.celery_app import celery
from app.workers.locks import LockBusy, domain_lock

DKIM_SELECTOR = "kito1"


def platform_dns() -> PlatformDns:
    return PlatformDns(settings.platform_domain, settings.mail_hostname)


def sync_desired_records(s, domain: Domain) -> None:
    """Write the desired records for a domain, keeping observed state on unchanged rows."""
    desired = build_desired(verification_token=domain.verification_token,
                            dkim_selector=domain.dkim_selector or DKIM_SELECTOR,
                            dkim_public_txt=domain.dkim_public_key or "", platform=platform_dns())
    existing = {(r.purpose, r.type, r.host): r for r in
                s.scalars(select(DnsRecord).where(DnsRecord.domain_id == domain.id))}
    keep = set()
    for d in desired:
        rec = d.record
        key = (d.purpose, rec.type, rec.host)
        keep.add(key)
        row = existing.get(key)
        if row is None:
            s.add(DnsRecord(account_id=domain.account_id, domain_id=domain.id, purpose=d.purpose,
                            type=rec.type, host=rec.host, value=rec.value, priority=rec.priority,
                            weight=rec.weight, port=rec.port, ttl=rec.ttl))
        elif (row.value, row.priority, row.weight, row.port) != (rec.value, rec.priority, rec.weight, rec.port):
            row.value, row.priority, row.weight, row.port, row.ttl = (rec.value, rec.priority, rec.weight,
                                                                      rec.port, rec.ttl)
            row.observed_status = "unknown"
    for key, row in existing.items():
        if key not in keep and row.managed:
            s.delete(row)


@celery.task(name="app.workers.tasks.domains.prepare_engine", bind=True, max_retries=6,
             autoretry_for=(ProviderTransientError, LockBusy), retry_backoff=30)
def prepare_engine(self, payload: dict) -> None:
    domain_id = payload["domain_id"]
    with domain_lock(domain_id):
        with SyncSessionLocal.begin() as s:
            domain = s.get(Domain, uuid.UUID(domain_id))
            if domain is None or domain.status != "pending":
                return
            engine = for_server(s.get(MailServer, domain.mail_server_id))
            name = domain.name
        # No transaction is held during the engine call (section 9.5).
        try:
            engine.create_domain(name)
            dkim = engine.generate_dkim(name, DKIM_SELECTOR)
        except ProviderError as exc:
            _fail(domain_id, f"Mail server refused the domain: {exc}")
            return
        with SyncSessionLocal.begin() as s:
            domain = s.get(Domain, uuid.UUID(domain_id))
            if domain is None or domain.status != "pending":
                return
            domain.dkim_selector, domain.dkim_algo, domain.dkim_public_key = dkim.selector, dkim.algo, dkim.public_txt
            domain.dkim_rotated_at = utcnow()
            sync_desired_records(s, domain)
            domain.status = "awaiting_dns"
            publish_sync(s, domain_events.DOMAIN_ENGINE_READY, "domain", domain.id, {"domain_id": domain_id})


def _fail(domain_id: str, message: str) -> None:
    log.warning("domain.error", domain_id=domain_id, error=message)
    with SyncSessionLocal.begin() as s:
        domain = s.get(Domain, uuid.UUID(domain_id))
        if domain:
            domain.status, domain.error = "error", message[:500]


@celery.task(name="app.workers.tasks.domains.activate")
def activate(payload: dict) -> None:
    with SyncSessionLocal.begin() as s:
        domain = s.get(Domain, uuid.UUID(payload["domain_id"]))
        if domain is None or domain.status == "active":
            return
        domain.status, domain.health, domain.error = "active", "healthy", None
        domain.activated_at = domain.activated_at or utcnow()
        domain.verified_at = domain.verified_at or utcnow()
        publish_sync(s, domain_events.DOMAIN_ACTIVATED, "domain", domain.id, {"domain_id": str(domain.id)})
