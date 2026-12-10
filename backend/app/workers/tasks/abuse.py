"""Abuse notifications: tell the account owner when a mailbox's sending was paused."""

import uuid

from app.config import settings
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.auth.models import User
from app.modules.mailboxes.models import Mailbox
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.workers.celery_app import celery


@celery.task(name="app.workers.tasks.abuse.notify_paused", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def notify_paused(payload: dict) -> None:
    with SyncSessionLocal() as s:
        mb = s.get(Mailbox, uuid.UUID(payload["mailbox_id"]))
        if mb is None or mb.sending_paused_at is None:
            return   # already resumed
        account = s.get(Account, mb.account_id)
        owner = s.get(User, account.owner_user_id) if account else None
        if owner is None:
            return
        to, full_name, address = owner.email, owner.full_name, mb.address
    send_template(to, templates.sending_paused(full_name, address, payload.get("reason", ""),
                                               f"{settings.app_origin}/mailboxes/{payload['mailbox_id']}"))
