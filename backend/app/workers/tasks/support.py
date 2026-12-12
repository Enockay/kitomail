"""Support requests: tell the support inbox (reply goes to the customer) and send the customer their copy."""

import uuid

from sqlalchemy import select

from app.config import settings
from app.core.logging import log
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.billing.models import Plan
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.modules.support.models import SupportRequest
from app.modules.support.schemas import TOPICS
from app.workers.celery_app import celery


@celery.task(name="app.workers.tasks.support.notify", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def notify(payload: dict) -> None:
    with SyncSessionLocal() as s:
        req = s.get(SupportRequest, uuid.UUID(payload["request_id"]))
        if req is None:
            return
        account = s.get(Account, req.account_id)
        plan = s.scalar(select(Plan).where(Plan.id == account.plan_id)) if account and account.plan_id else None
        who = f"{req.user_name} <{req.user_email}>" if req.user_name else req.user_email
        topic = TOPICS.get(req.topic, req.topic)
        inbox = templates.support_inbox(req.number, req.kind, topic, req.subject, req.message, who,
                                        account.name if account else "?", plan.name if plan else "No plan",
                                        req.page, f"{settings.app_origin}/admin/support")
        copy = templates.support_received(req.user_name, req.number, req.kind, req.subject, req.message,
                                          settings.app_origin)
        customer, number = req.user_email, req.number
    send_template(settings.support_email, inbox, reply_to=customer)
    send_template(customer, copy, reply_to=settings.support_email)
    log.info("support.sent", number=number)
