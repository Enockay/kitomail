"""Setup link emails (sections 12.4 step 5, 13.2)."""

import uuid

from app.core import secrets_store
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.auth.models import User
from app.modules.mailboxes.models import Mailbox
from app.modules.notifications.email import send_email
from app.modules.setup.models import DeviceSetupLink
from app.modules.setup.service import build_link, link_secret_key, link_url
from app.workers.celery_app import celery


def _email_link(to: str, address: str, url: str) -> None:
    send_email(to, f"Set up {address} on your phone or computer",
               f"The mailbox {address} is ready.\n\nOpen this link on the device you want to use; it shows the "
               f"settings and, on iPhone and Mac, offers a one-tap profile:\n{url}\n\n"
               "You will type the mailbox password in your mail app. The link expires in 7 days.")


@celery.task(name="app.workers.tasks.setup.first_link", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def first_link(payload: dict) -> None:
    """On mailbox.provisioned: create the first setup link and send it to the account owner."""
    with SyncSessionLocal.begin() as s:
        mb = s.get(Mailbox, uuid.UUID(payload["mailbox_id"]))
        if mb is None or mb.deleted_at is not None:
            return
        account = s.get(Account, mb.account_id)
        owner = s.get(User, account.owner_user_id)
        link, raw = build_link(mb.account_id, mb.id, None, sent_to_email=owner.email)
        s.add(link)
        to, address = owner.email, mb.address
    _email_link(to, address, link_url(raw))


@celery.task(name="app.workers.tasks.setup.send_link", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def send_link(payload: dict) -> None:
    key = link_secret_key(uuid.UUID(payload["link_id"]))
    raw = secrets_store.peek(key)
    if raw is None:
        return
    with SyncSessionLocal() as s:
        link = s.get(DeviceSetupLink, uuid.UUID(payload["link_id"]))
        mb = s.get(Mailbox, link.mailbox_id) if link else None
        if link is None or mb is None or link.revoked_at or not link.sent_to_email:
            secrets_store.delete(key)
            return
        to, address = link.sent_to_email, mb.address
    _email_link(to, address, link_url(raw))
    secrets_store.delete(key)
