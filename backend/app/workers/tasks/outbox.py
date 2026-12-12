"""Move pending outbox events to their handler tasks (section 7.4).

Handlers must be idempotent: an event can be delivered more than once.
A failed enqueue is retried with backoff; after MAX_ATTEMPTS the event is marked dead and alerts fire.
"""

from datetime import timedelta

from celery import Task
from sqlalchemy import func, select

from app.core.logging import log
from app.db.session import SyncSessionLocal
from app.modules.outbox.models import OutboxEvent
from app.workers.celery_app import celery

# topic -> Celery task name. Filled in as modules are built (event catalogue, section 7.3).
HANDLERS: dict[str, str] = {
    "user.registered": "app.workers.tasks.auth.send_verification_email",
    "user.reset_requested": "app.workers.tasks.auth.send_reset_email",
    "user.invited": "app.workers.tasks.auth.send_invite_email",
    "domain.created": "app.workers.tasks.domains.prepare_engine",
    "domain.engine_ready": "app.workers.tasks.dns.build_plan",
    "dns.plan_requested": "app.workers.tasks.dns.build_plan",
    "dns.connection_test_requested": "app.workers.tasks.dns.test_connection",
    "dns.plan_approved": "app.workers.tasks.dns.apply_plan",
    "dns.plan_applied": "app.workers.tasks.dns.verify_domain",
    "dns.check_requested": "app.workers.tasks.dns.verify_domain",
    "dns.drift_detected": "app.workers.tasks.dns.build_plan",
    "dns.review_needed": "app.workers.tasks.dns.notify_review",
    "dns.verified": "app.workers.tasks.domains.activate",
    "mailbox.requested": "app.workers.tasks.mailboxes.provision",
    "mailbox.password_reset": "app.workers.tasks.mailboxes.set_password",
    "mailbox.changed": "app.workers.tasks.mailboxes.apply_changes",
    "mailbox.restored": "app.workers.tasks.mailboxes.apply_changes",
    "mailbox.deleted": "app.workers.tasks.mailboxes.disable",
    "mailbox.provisioned": "app.workers.tasks.setup.first_link",
    "alias.changed": "app.workers.tasks.aliases.sync",
    "support.created": "app.workers.tasks.support.notify",
    "alias.deleted": "app.workers.tasks.aliases.remove",
    "setup.link_created": "app.workers.tasks.setup.send_link",
    "setup.welcome_requested": "app.workers.tasks.setup.welcome",
    "api_email.queued": "app.workers.tasks.transactional.deliver",
    "api_key.alert": "app.workers.tasks.transactional.key_alert",
    "api_email.webhook": "app.workers.tasks.transactional.webhook_fanout",
    "api_email.paused": "app.workers.tasks.transactional.paused_notice",
    "mailbox.sending_paused": "app.workers.tasks.abuse.notify_paused",
    "billing.payment_started": "app.workers.tasks.billing.confirm_payment",
    "billing.payment_succeeded": "app.workers.tasks.billing.send_receipt",
    "billing.renewal_due": "app.workers.tasks.billing.send_reminder",
    "billing.subscription_ended": "app.workers.tasks.billing.send_ended",
}

MAX_ATTEMPTS = 8


@celery.task(name="app.workers.tasks.outbox.dispatch_outbox", bind=True)
def dispatch_outbox(self: Task, batch: int = 100) -> int:
    sent = 0
    with SyncSessionLocal.begin() as s:
        rows = s.execute(
            select(OutboxEvent)
            .where(OutboxEvent.status == "pending", OutboxEvent.available_at <= func.now())
            .order_by(OutboxEvent.id).limit(batch).with_for_update(skip_locked=True)
        ).scalars().all()
        for ev in rows:
            handler = HANDLERS.get(ev.topic)
            if handler is None:
                # No consumer yet (e.g. notifications only). Mark done so it does not block the queue.
                ev.status, ev.processed_at = "done", func.now()
                continue
            try:
                celery.send_task(handler, args=[ev.payload])
                ev.status, ev.processed_at = "done", func.now()
                sent += 1
            except Exception as exc:  # broker down: back off
                ev.attempts += 1
                ev.last_error = str(exc)[:500]
                if ev.attempts >= MAX_ATTEMPTS:
                    ev.status = "dead"
                    log.error("outbox.dead", event_id=ev.id, topic=ev.topic)
                else:
                    ev.available_at = func.now() + timedelta(seconds=30 * 2 ** ev.attempts)
    return sent
