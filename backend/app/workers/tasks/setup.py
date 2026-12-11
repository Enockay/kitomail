"""Setup link emails (sections 12.4 step 5, 13.2)."""

import uuid

from app.config import settings
from app.core import secrets_store
from app.core.logging import log
from app.db.session import SyncSessionLocal
from app.modules.accounts.models import Account
from app.modules.auth.models import User
from app.modules.mailboxes.models import Mailbox
from app.modules.notifications import templates
from app.modules.notifications.email import send_template
from app.modules.outbox.service import publish_sync
from app.modules.setup import events
from app.modules.setup.models import DeviceSetupLink
from app.modules.setup.service import build_link, link_secret_key, link_url
from app.workers.celery_app import celery


def _email_link(to: str, address: str, url: str) -> None:
    send_template(to, templates.setup_link(address, url, settings.webmail))


@celery.task(name="app.workers.tasks.setup.first_link", bind=True, autoretry_for=(OSError,), retry_backoff=30,
             max_retries=5)
def first_link(self, payload: dict) -> None:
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
        # The person who will use the mailbox gets their own welcome, in a separate task so a retry of
        # one email never sends the other twice (and only queued on the first try of this one).
        if not self.request.retries:
            publish_sync(s, events.WELCOME_REQUESTED, "mailbox", mb.id, payload)
    _email_link(to, address, link_url(raw))


@celery.task(name="app.workers.tasks.setup.welcome", autoretry_for=(OSError,), retry_backoff=30, max_retries=5)
def welcome(payload: dict) -> None:
    """A welcome with directions, delivered into the new mailbox (and a copy elsewhere, if asked)."""
    with SyncSessionLocal.begin() as s:
        mb = s.get(Mailbox, uuid.UUID(payload["mailbox_id"]))
        if mb is None or mb.deleted_at is not None:
            return
        account = s.get(Account, mb.account_id)
        link, raw = build_link(mb.account_id, mb.id, None, sent_to_email=mb.address)
        s.add(link)
        address, name, organisation = mb.address, mb.display_name, account.name
    email = templates.mailbox_welcome(address, name, organisation, settings.webmail, link_url(raw),
                                      settings.mail_hostname)
    send_template(address, email)
    copy_to = payload.get("welcome_copy_to")
    if copy_to and copy_to.lower() != address.lower():
        try:
            send_template(copy_to, email)
        except OSError as exc:   # the mailbox already has it; do not resend that one on retry
            log.warning("setup.welcome_copy_failed", mailbox_id=payload["mailbox_id"], error=str(exc))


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
