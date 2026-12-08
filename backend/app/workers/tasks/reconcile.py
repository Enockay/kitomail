"""State is the source of truth, not the queue (section 7.1, rule 3).
Every 10 minutes, rows stuck in a transient state for over 15 minutes get their event re-published."""

from datetime import timedelta

from sqlalchemy import select

from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.dns.models import DnsChangePlan
from app.modules.domains.models import Domain
from app.modules.mailboxes.models import Mailbox
from app.modules.outbox.service import publish_sync
from app.workers.celery_app import celery

STUCK_AFTER = timedelta(minutes=15)


@celery.task(name="app.workers.tasks.reconcile.reconcile_stuck")
def reconcile_stuck() -> dict[str, int]:
    cutoff = utcnow() - STUCK_AFTER
    counts = {"domains": 0, "mailboxes": 0, "plans": 0}
    with SyncSessionLocal.begin() as s:
        for d in s.scalars(select(Domain).where(Domain.status == "pending", Domain.updated_at < cutoff)):
            publish_sync(s, "domain.created", "domain", d.id, {"domain_id": str(d.id)})
            d.updated_at = utcnow()
            counts["domains"] += 1
        for m in s.scalars(select(Mailbox).where(Mailbox.status == "provisioning", Mailbox.updated_at < cutoff)):
            publish_sync(s, "mailbox.requested", "mailbox", m.id, {"mailbox_id": str(m.id)})
            m.updated_at = utcnow()
            counts["mailboxes"] += 1
        for p in s.scalars(select(DnsChangePlan).where(DnsChangePlan.status.in_(("approved", "applying")),
                                                       DnsChangePlan.approved_at < cutoff)):
            publish_sync(s, "dns.plan_approved", "dns_change_plan", p.id, {"plan_id": str(p.id)})
            p.approved_at = utcnow()
            counts["plans"] += 1
    return counts
