"""Billing jobs: confirm Paystack payments, move unpaid accounts to past_due, and remind owners.

Only Paystack's verify API decides whether a payment succeeded; the webhook and the return page just ask
for a check. Confirming is idempotent: a payment already marked success is left alone.
"""

import uuid
from datetime import UTC, datetime, timedelta

import redis
from sqlalchemy import func, select

from app.config import settings
from app.core.logging import log
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.admin.rules import granted_status
from app.modules.auth.models import User
from app.modules.billing import events
from app.modules.billing.models import Payment, Plan, Subscription
from app.modules.billing.paystack import Paystack, PaystackError
from app.modules.billing.periods import GOOD_STANDING, REMIND_BEFORE, next_period, standing
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.modules.outbox.service import publish_sync
from app.workers.celery_app import celery

FINAL_FAILURES = ("failed", "abandoned", "reversed")


@celery.task(name="app.workers.tasks.billing.confirm_payment", autoretry_for=(PaystackError, OSError),
             retry_backoff=30, max_retries=6)
def confirm_payment(payload: dict) -> None:
    reference = payload["reference"]
    with SyncSessionLocal.begin() as s:
        p = s.scalar(select(Payment).where(Payment.reference == reference).with_for_update())
        if p is None or p.status == "success":
            return
        v = Paystack().verify(reference)
        if v.status in FINAL_FAILURES:
            p.status = "abandoned" if v.status == "abandoned" else "failed"
            p.error = (v.gateway_response or v.status)[:300]
            return
        if v.status != "success":
            return   # still pending at Paystack (for example waiting for the M-Pesa PIN)
        if v.amount_cents != p.amount_cents or v.currency.upper() != p.currency:
            p.status, p.error = "failed", f"Paid {v.amount_cents} {v.currency}, expected {p.amount_cents} {p.currency}."
            log.error("billing.amount_mismatch", reference=reference)
            return

        account = s.get(Account, p.account_id, with_for_update=True)
        if account is None:
            return
        now = datetime.now(UTC)
        if p.kind == "api_emails":
            account.api_credits += p.api_emails or 0
            p.status, p.channel, p.paid_at, p.error = "success", v.channel, now, None
            publish_sync(s, events.PAYMENT_SUCCEEDED, "payment", p.id, {"reference": reference})
            log.info("billing.emails_paid", reference=reference, account_id=str(p.account_id), emails=p.api_emails)
            return
        current_end = s.scalar(select(func.max(Subscription.period_end)).where(Subscription.account_id == account.id))
        start, end = next_period(now, current_end, p.months)
        s.add(Subscription(account_id=account.id, plan_id=p.plan_id, status="active", period_start=start,
                           period_end=end, provider="paystack", provider_sub_ref=reference))
        # Paying reactivates a lapsed account, but a suspension stays until an admin lifts it.
        account.plan_id, account.status = p.plan_id, granted_status(account.status)
        p.status, p.channel, p.paid_at, p.period_end, p.error = "success", v.channel, now, end, None
        publish_sync(s, events.PAYMENT_SUCCEEDED, "payment", p.id, {"reference": reference})
    log.info("billing.paid", reference=reference, account_id=str(p.account_id), until=end.isoformat())


@celery.task(name="app.workers.tasks.billing.sweep")
def sweep() -> None:
    """Hourly: end lapsed trials and subscriptions, send renewal reminders, re-check stuck payments."""
    now = datetime.now(UTC)
    r = redis.Redis.from_url(settings.redis_url)
    with SyncSessionLocal.begin() as s:
        rows = s.execute(
            select(Account, func.max(Subscription.period_end))
            .join(Subscription, Subscription.account_id == Account.id)
            .where(Account.status.in_(GOOD_STANDING)).group_by(Account.id)
        ).all()
        for account, paid_until in rows:
            new = standing(account.status, paid_until, now)
            if new != account.status:
                log.info("billing.lapsed", account_id=str(account.id), was=account.status)
                account.status = new
                publish_sync(s, events.SUBSCRIPTION_ENDED, "account", account.id, {"account_id": str(account.id)})
            elif paid_until and paid_until - now <= REMIND_BEFORE:
                if r.set(f"billing:remind:{account.id}:{paid_until:%Y%m%d}", "1", nx=True, ex=7 * 86400):
                    publish_sync(s, events.RENEWAL_DUE, "account", account.id,
                                 {"account_id": str(account.id), "period_end": paid_until.isoformat()})
        # Webhook missed or the customer closed the tab: ask Paystack about recent pending payments.
        pending = s.scalars(select(Payment.reference).where(
            Payment.status == "pending", Payment.created_at < now - timedelta(minutes=10),
            Payment.created_at > now - timedelta(days=2))).all()
    for ref in pending:
        confirm_payment.delay({"reference": ref})


def _owner(s, account_id: uuid.UUID) -> tuple[str, str | None] | None:
    account = s.get(Account, account_id)
    owner = s.get(User, account.owner_user_id) if account else None
    if owner is None:
        return None
    return (account.billing_email or owner.email), owner.full_name


@celery.task(name="app.workers.tasks.billing.notify", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def notify(payload: dict, kind: str) -> None:
    link = f"{settings.app_origin}/billing"
    with SyncSessionLocal() as s:
        if kind == "receipt":
            row = s.execute(select(Payment, Plan).join(Plan, Plan.id == Payment.plan_id)
                            .where(Payment.reference == payload["reference"])).first()
            if row is None or row[0].status != "success":
                return
            p, plan = row
            who = _owner(s, p.account_id)
            if who is not None and p.kind == "api_emails":
                account = s.get(Account, p.account_id)
                email = templates.api_emails_received(who[1], p.api_emails or 0, p.amount_cents, p.currency,
                                                      account.api_credits if account else 0, p.reference,
                                                      f"{settings.app_origin}/email-api")
                send_template(who[0], email)
                return
            if who is None or p.period_end is None:
                return
            email = templates.payment_received(who[1], plan.name, p.months, p.amount_cents, p.currency,
                                               p.period_end, p.reference, link)
        else:
            who = _owner(s, uuid.UUID(payload["account_id"]))
            if who is None:
                return
            if kind == "reminder":
                email = templates.renewal_reminder(who[1], datetime.fromisoformat(payload["period_end"]), link)
            else:
                email = templates.subscription_ended(who[1], link)
    send_template(who[0], email)


@celery.task(name="app.workers.tasks.billing.send_receipt")
def send_receipt(payload: dict) -> None:
    notify(payload, "receipt")


@celery.task(name="app.workers.tasks.billing.send_reminder")
def send_reminder(payload: dict) -> None:
    notify(payload, "reminder")


@celery.task(name="app.workers.tasks.billing.send_ended")
def send_ended(payload: dict) -> None:
    notify(payload, "ended")
