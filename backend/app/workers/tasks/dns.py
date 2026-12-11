"""DNS plan, apply and verify tasks (sections 11.4, 11.5, 12.2, 12.3)."""

import uuid
from typing import Any

from sqlalchemy import select, update

from app.core.errors import ProviderAuthError, ProviderError, ProviderTransientError
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.dns import events
from app.modules.dns.checks import domain_health, evaluate, fqdn, ready_to_activate
from app.modules.dns.models import DnsChangePlan, DnsCheck, DnsConnection, DnsRecord
from app.modules.dns.planner import auto_apply, plan_changes
from app.modules.dns.providers.base import DnsRecordData
from app.modules.dns.providers.registry import provider_for_connection
from app.modules.dns.records import DesiredRecord
from app.modules.dns.verify import authoritative_nameservers, lookup
from app.modules.domains.models import Domain
from app.modules.outbox.service import publish_sync
from app.workers.celery_app import celery
from app.workers.locks import LockBusy, domain_lock

LIVE = ("draft", "approved", "applying")


def _provider(s, domain: Domain):
    if domain.dns_mode != "auto" or domain.dns_connection_id is None:
        return None
    return provider_for_connection(s.get(DnsConnection, domain.dns_connection_id))


def _record_data(r: DnsRecord) -> DnsRecordData:
    return DnsRecordData(r.type, r.host, r.value, r.ttl, r.priority, r.weight, r.port)


@celery.task(name="app.workers.tasks.dns.test_connection", autoretry_for=(ProviderTransientError,),
             retry_backoff=30, max_retries=3)
def test_connection(payload: dict) -> None:
    from app.modules.dns.providers import catalog

    with SyncSessionLocal.begin() as s:
        conn = s.get(DnsConnection, uuid.UUID(payload["connection_id"]))
        if conn is None or conn.status == "revoked" or conn.credentials_enc is None:
            return
        info = catalog.get(conn.provider)
        try:
            provider = provider_for_connection(conn)
        except ProviderError as exc:   # e.g. a cPanel host that does not resolve or is not public
            conn.status, conn.last_error = "invalid", str(exc)
            return
    status, error = "ok", None
    try:
        assert provider is not None
        provider.verify_access(payload["domain"])
    except ProviderAuthError as exc:
        status, error = "invalid", str(exc)
    except ProviderError as exc:
        status, error = "invalid", f"{info.name if info else 'The provider'} could not open {payload['domain']}: {exc}"
    with SyncSessionLocal.begin() as s:
        conn = s.get(DnsConnection, uuid.UUID(payload["connection_id"]))
        if conn:
            conn.status, conn.last_error = status, error
            if status == "ok":
                conn.last_verified_at = utcnow()


@celery.task(name="app.workers.tasks.dns.build_plan", bind=True, max_retries=6,
             autoretry_for=(ProviderTransientError, LockBusy), retry_backoff=30)
def build_plan(self, payload: dict) -> None:
    domain_id = payload["domain_id"]
    with domain_lock(domain_id):
        with SyncSessionLocal.begin() as s:
            domain = s.get(Domain, uuid.UUID(domain_id))
            if domain is None or domain.status in ("pending", "deleting", "suspended", "error"):
                return
            provider = _provider(s, domain)
            name, account_id = domain.name, domain.account_id
            desired = [DesiredRecord(r.purpose, _record_data(r)) for r in
                       s.scalars(select(DnsRecord).where(DnsRecord.domain_id == domain.id, DnsRecord.managed))]

        if provider is None:
            # Manual mode: the records table is the instruction sheet; start polling DNS.
            with SyncSessionLocal.begin() as s:
                publish_sync(s, events.CHECK_REQUESTED, "domain", uuid.UUID(domain_id),
                             {"domain_id": domain_id, "attempt": 0})
            return

        try:
            current = provider.list_records(name)
        except (ProviderError, NotImplementedError) as exc:
            with SyncSessionLocal.begin() as s:
                d = s.get(Domain, uuid.UUID(domain_id))
                d.error = f"Could not read DNS records from the provider: {exc}"[:500]
            return

        items = plan_changes(desired, current)
        repair = bool(payload.get("repair"))
        auto = auto_apply(items, repair)
        with SyncSessionLocal.begin() as s:
            s.execute(update(DnsChangePlan).where(DnsChangePlan.domain_id == uuid.UUID(domain_id),
                                                  DnsChangePlan.status.in_(LIVE))
                      .values(status="cancelled"))
            s.flush()
            if not items:
                publish_sync(s, events.CHECK_REQUESTED, "domain", uuid.UUID(domain_id),
                             {"domain_id": domain_id, "attempt": 0})
                return
            plan = DnsChangePlan(account_id=account_id, domain_id=uuid.UUID(domain_id),
                                 status="approved" if auto else "draft",
                                 items=[i.to_json() for i in items],
                                 approved_at=utcnow() if auto else None)
            s.add(plan)
            s.flush()
            publish_sync(s, events.PLAN_READY, "dns_change_plan", plan.id,
                         {"domain_id": domain_id, "plan_id": str(plan.id), "auto_approved": auto})
            if auto:
                # Additions, or a repair of records only we use: safe to apply without review.
                publish_sync(s, events.PLAN_APPROVED, "dns_change_plan", plan.id, {"plan_id": str(plan.id)})
            elif repair:
                publish_sync(s, events.REVIEW_NEEDED, "dns_change_plan", plan.id,
                             {"domain_id": domain_id, "plan_id": str(plan.id)})


@celery.task(name="app.workers.tasks.dns.apply_plan", bind=True, max_retries=6,
             autoretry_for=(ProviderTransientError, LockBusy), retry_backoff=30)
def apply_plan(self, payload: dict) -> None:
    plan_id = uuid.UUID(payload["plan_id"])
    with SyncSessionLocal.begin() as s:
        plan = s.get(DnsChangePlan, plan_id)
        if plan is None or plan.status not in ("approved", "applying"):
            return
        domain_id = str(plan.domain_id)

    with domain_lock(domain_id):
        with SyncSessionLocal.begin() as s:
            plan = s.get(DnsChangePlan, plan_id)
            domain = s.get(Domain, plan.domain_id)
            plan.status = "applying"
            provider = _provider(s, domain)
            name, items = domain.name, list(plan.items)
        if provider is None:
            _finish(plan_id, "failed", {"error": "No DNS connection for this domain."})
            return

        upserts = [DnsRecordData(**i["record"]) for i in items if i["action"] in ("create", "update")]
        deletes = [DnsRecordData(**i["record"]) for i in items if i["action"] == "delete"]
        # Old values an update replaces. A CNAME cannot sit next to its replacement, so it goes first;
        # anything else is removed after the new value is written, so the name is never left empty.
        replaced = [DnsRecordData(**r) for i in items if i["action"] == "update" for r in i.get("replaces") or []]
        new_values = {(r.type, r.host, r.value) for r in upserts}
        replaced = [r for r in replaced if (r.type, r.host, r.value) not in new_values]
        before = deletes + [r for r in replaced if r.type == "CNAME"]
        after = [r for r in replaced if r.type != "CNAME"]
        try:
            if before:
                provider.delete_records(name, before)
            if upserts:
                provider.upsert_records(name, upserts)
            if after:
                provider.delete_records(name, after)
        except ProviderTransientError:
            raise
        except (ProviderError, NotImplementedError) as exc:
            _finish(plan_id, "failed", {"error": str(exc)[:500]})
            return
        result: dict[str, Any] = {"deleted": len(before) + len(after), "upserted": len(upserts)}
        stuck = _still_there(provider, name, before + after)
        if stuck:
            result["not_removed"] = [f"{r.type} {r.host} {r.value}" for r in stuck]
        _finish(plan_id, "applied", result)


def _still_there(provider, name: str, removed: list[DnsRecordData]) -> list[DnsRecordData]:
    """Some providers answer a delete with success yet keep records they manage themselves.
    Read the zone back so that is reported instead of the plan claiming it worked."""
    if not removed:
        return []
    try:
        current = provider.list_records(name)
    except (ProviderError, NotImplementedError):
        return []
    have = {(c.type, c.host.lower(), c.value.rstrip(".").lower()) for c in current}
    return [r for r in removed if (r.type, r.host.lower(), r.value.rstrip(".").lower()) in have]


def _finish(plan_id: uuid.UUID, status: str, result: dict[str, Any]) -> None:
    with SyncSessionLocal.begin() as s:
        plan = s.get(DnsChangePlan, plan_id)
        plan.status, plan.result = status, result
        domain = s.get(Domain, plan.domain_id)
        if status == "applied":
            plan.applied_at = utcnow()
            s.execute(update(DnsRecord).where(DnsRecord.domain_id == plan.domain_id, DnsRecord.managed)
                      .values(last_applied_at=utcnow()))
            if domain.status == "awaiting_dns":
                domain.status = "verifying"
            if result.get("not_removed"):
                domain.error = ("Your DNS provider kept records it was asked to remove: "
                                + "; ".join(result["not_removed"]))[:500]
            publish_sync(s, events.PLAN_APPLIED, "dns_change_plan", plan.id,
                         {"domain_id": str(plan.domain_id), "plan_id": str(plan.id)})
        else:
            domain.error = f"Applying DNS changes failed: {result.get('error')}"[:500]
            log.warning("dns.apply_failed", plan_id=str(plan_id), **result)


# Poll every 30 s for 10 minutes, then every 5 minutes until 48 hours (section 11.5).
FAST_ATTEMPTS, FAST_DELAY = 20, 30
REPAIR_AT = 3   # about 90 seconds after the records were written
SLOW_ATTEMPTS, SLOW_DELAY = 20 + 574, 300


def next_delay(attempt: int) -> int | None:
    if attempt < FAST_ATTEMPTS:
        return FAST_DELAY
    if attempt < SLOW_ATTEMPTS:
        return SLOW_DELAY
    return None


@celery.task(name="app.workers.tasks.dns.verify_domain", bind=True, max_retries=3,
             autoretry_for=(LockBusy,), retry_backoff=10)
def verify_domain(self, payload: dict) -> None:
    domain_id = payload["domain_id"]
    attempt = int(payload.get("attempt", 0))
    with SyncSessionLocal.begin() as s:
        domain = s.get(Domain, uuid.UUID(domain_id))
        if domain is None or domain.status in ("pending", "deleting", "suspended", "error"):
            return
        name, manual, prev_status, prev_health = domain.name, domain.dns_mode == "manual", domain.status, domain.health
        records = [(r.id, r.purpose, _record_data(r)) for r in
                   s.scalars(select(DnsRecord).where(DnsRecord.domain_id == domain.id, DnsRecord.managed))]
        account_id = domain.account_id

    try:
        ns = authoritative_nameservers(name) or None
    except Exception:  # noqa: BLE001 - fall back to the system resolver
        ns = None

    results: dict[uuid.UUID, tuple[str, str | None]] = {}
    for rid, purpose, rec in records:
        try:
            answers = lookup(fqdn(rec.host, name), rec.type, ns)
            results[rid] = evaluate(purpose, rec, answers)
        except Exception as exc:  # noqa: BLE001 - one timeout should not fail the whole check
            results[rid] = ("unknown", f"lookup error: {exc}"[:200])

    with SyncSessionLocal.begin() as s:
        now = utcnow()
        by_purpose: dict[str, str] = {}
        for rid, purpose, _ in records:
            status, observed = results[rid]
            row = s.get(DnsRecord, rid)
            if row is None:
                continue
            row.observed_status = status if status != "unknown" else row.observed_status
            row.observed_value, row.last_checked_at = observed, now
            by_purpose[purpose] = row.observed_status
            s.add(DnsCheck(account_id=account_id, domain_id=uuid.UUID(domain_id), record_id=rid,
                           resolver="authoritative" if ns else "system", result=status,
                           observed={"value": observed}))
        domain = s.get(Domain, uuid.UUID(domain_id))
        domain.last_dns_check_at = now
        health = domain_health(by_purpose)
        broken = any(st in ("missing", "mismatch") for st in by_purpose.values())

        if prev_status in ("awaiting_dns", "verifying"):
            if ready_to_activate(by_purpose, manual):
                publish_sync(s, events.VERIFIED, "domain", domain.id, {"domain_id": domain_id})
                return
            # Still wrong a few checks after the records were written, or when the owner pressed Check now:
            # rebuild the plan as a repair instead of waiting for the records to fix themselves.
            if not manual and broken and (attempt == REPAIR_AT or payload.get("manual")):
                publish_sync(s, events.PLAN_REQUESTED, "domain", domain.id, {"domain_id": domain_id, "repair": True})
            delay = next_delay(attempt)
            if delay is not None and not payload.get("once"):
                verify_domain.apply_async(args=[{"domain_id": domain_id, "attempt": attempt + 1}],
                                          countdown=delay)
            return

        # Active or degraded domain: drift detection.
        domain.health = health
        if prev_health == "healthy" and health in ("degraded", "broken"):
            domain.status = "degraded"
            publish_sync(s, events.DRIFT_DETECTED, "domain", domain.id,
                         {"domain_id": domain_id, "health": health, "repair": True})
        elif prev_status == "degraded" and health == "healthy":
            domain.status = "active"
        elif payload.get("manual") and broken and not manual:
            # Check now on a domain that is already degraded: try the repair again.
            publish_sync(s, events.PLAN_REQUESTED, "domain", domain.id, {"domain_id": domain_id, "repair": True})


@celery.task(name="app.workers.tasks.dns.check_all_domains")
def check_all_domains() -> int:
    with SyncSessionLocal() as s:
        ids = s.scalars(select(Domain.id).where(Domain.status.in_(("active", "degraded")),
                                                Domain.deleted_at.is_(None))).all()
    for i, did in enumerate(ids):
        verify_domain.apply_async(args=[{"domain_id": str(did), "attempt": 0, "once": True}], countdown=i % 600)
    return len(ids)


@celery.task(name="app.workers.tasks.dns.notify_review", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def notify_review(payload: dict) -> None:
    """A repair needs a change to records the customer shares with other services: ask the owner."""
    from app.config import settings
    from app.modules.accounts.models import Account
    from app.modules.auth.models import User
    from app.modules.notifications import templates
    from app.modules.notifications.email import send_template

    with SyncSessionLocal() as s:
        plan = s.get(DnsChangePlan, uuid.UUID(payload["plan_id"]))
        if plan is None or plan.status != "draft":
            return
        domain = s.get(Domain, plan.domain_id)
        account = s.get(Account, plan.account_id)
        owner = s.get(User, account.owner_user_id) if account else None
        if domain is None or owner is None:
            return
        to, name, full_name = owner.email, domain.name, owner.full_name
        changes = [f"{i['type']} {i['host']}: {i['reason']}" for i in plan.items][:6]
    send_template(to, templates.dns_review(full_name, name, changes, f"{settings.app_origin}/domains/{plan.domain_id}"))
