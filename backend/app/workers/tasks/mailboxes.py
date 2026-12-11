"""Mailbox tasks (sections 12.4 to 12.6, 15). Each one re-reads state and is safe to run twice."""

import uuid
from collections import defaultdict

from sqlalchemy import select

from app.core import secrets_store
from app.core.errors import ProviderError, ProviderTransientError
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.engine.models import MailServer
from app.modules.engine.registry import for_server
from app.modules.mailboxes import events
from app.modules.mailboxes.models import Mailbox
from app.modules.mailboxes.service import password_key
from app.modules.outbox.service import publish_sync
from app.workers.celery_app import celery

RETRY = dict(bind=True, max_retries=5, autoretry_for=(ProviderTransientError,), retry_backoff=30)


def _load(mailbox_id: str):
    with SyncSessionLocal() as s:
        mb = s.get(Mailbox, uuid.UUID(mailbox_id))
        if mb is None:
            return None, None
        server = s.get(MailServer, mb.mail_server_id)
        s.expunge_all()
        return mb, for_server(server)


def _mark_error(mailbox_id: str, message: str) -> None:
    log.warning("mailbox.error", mailbox_id=mailbox_id, error=message)
    with SyncSessionLocal.begin() as s:
        mb = s.get(Mailbox, uuid.UUID(mailbox_id))
        if mb:
            mb.status, mb.error = "error", message[:500]
            publish_sync(s, events.MAILBOX_FAILED, "mailbox", mb.id, {"mailbox_id": mailbox_id, "error": message})


@celery.task(name="app.workers.tasks.mailboxes.provision", **RETRY)
def provision(self, payload: dict) -> None:
    mailbox_id = payload["mailbox_id"]
    mb, engine = _load(mailbox_id)
    if mb is None or mb.status != "provisioning":
        return
    key = password_key(mb.id)
    password = secrets_store.peek(key)  # keep it until the engine call succeeds, so retries work
    if password is None:
        _mark_error(mailbox_id, "The initial password expired before the mailbox was created. "
                                "Set a new password to finish creating it.")
        return
    try:
        ref = engine.create_mailbox(mb.address, password, mb.quota_mb, mb.display_name)
        if mb.desired_state == "suspended":
            engine.set_status(ref, active=False)
    except ProviderError as exc:
        _mark_error(mailbox_id, f"The mail server refused this mailbox: {exc}")
        secrets_store.delete(key)
        return
    secrets_store.delete(key)
    with SyncSessionLocal.begin() as s:
        row = s.get(Mailbox, mb.id)
        if row is None or row.status != "provisioning":
            return
        row.engine_ref, row.status, row.error = ref, row.desired_state, None
        provisioned = {"mailbox_id": mailbox_id}
        if payload.get("welcome_copy_to"):
            provisioned["welcome_copy_to"] = payload["welcome_copy_to"]
        publish_sync(s, events.MAILBOX_PROVISIONED, "mailbox", row.id, provisioned)


@celery.task(name="app.workers.tasks.mailboxes.set_password", **RETRY)
def set_password(self, payload: dict) -> None:
    """Transient errors raise before the key is deleted, so the Celery retry uses the same password."""
    mb, engine = _load(payload["mailbox_id"])
    if mb is None or mb.engine_ref is None:
        return
    key = password_key(mb.id)
    password = secrets_store.peek(key)
    if password is None:
        return  # already applied, or expired: the user sets it again
    try:
        engine.set_password(mb.engine_ref, password)
    except ProviderError as exc:
        secrets_store.delete(key)
        with SyncSessionLocal.begin() as s:
            row = s.get(Mailbox, mb.id)
            if row:
                row.error = f"The mail server refused the new password: {exc}"[:500]
        return
    secrets_store.delete(key)
    with SyncSessionLocal.begin() as s:
        row = s.get(Mailbox, mb.id)
        if row and row.error and "password" in row.error:
            row.error = None


@celery.task(name="app.workers.tasks.mailboxes.apply_changes", **RETRY)
def apply_changes(self, payload: dict) -> None:
    """Pushes quota and active/suspended state. Reads the row, so stale events converge on the latest state."""
    mb, engine = _load(payload["mailbox_id"])
    if mb is None or mb.engine_ref is None or mb.status == "deleting":
        return
    try:
        engine.set_quota(mb.engine_ref, mb.quota_mb)
        engine.set_status(mb.engine_ref, active=mb.desired_state == "active")
    except ProviderError as exc:
        _mark_error(payload["mailbox_id"], f"The mail server refused the change: {exc}")


@celery.task(name="app.workers.tasks.mailboxes.disable", **RETRY)
def disable(self, payload: dict) -> None:
    mb, engine = _load(payload["mailbox_id"])
    if mb is None or mb.engine_ref is None or mb.status != "deleting":
        return
    engine.set_status(mb.engine_ref, active=False)


@celery.task(name="app.workers.tasks.mailboxes.purge_deleted")
def purge_deleted(batch: int = 200) -> int:
    """Daily: remove mailboxes whose retention window has passed. The audit log keeps the history."""
    with SyncSessionLocal() as s:
        ids = s.scalars(select(Mailbox.id).where(Mailbox.status == "deleting", Mailbox.purge_after <= utcnow())
                        .limit(batch)).all()
    done = 0
    for mid in ids:
        mb, engine = _load(str(mid))
        if mb is None:
            continue
        try:
            if mb.engine_ref:
                engine.delete_mailbox(mb.engine_ref, purge=True)
        except (ProviderError, ProviderTransientError) as exc:
            log.warning("mailbox.purge_failed", mailbox_id=str(mid), error=str(exc))
            continue
        with SyncSessionLocal.begin() as s:
            row = s.get(Mailbox, mid)
            if row and row.status == "deleting" and row.purge_after and row.purge_after <= utcnow():
                s.delete(row)
                done += 1
    return done


@celery.task(name="app.workers.tasks.mailboxes.sync_usage")
def sync_usage() -> int:
    with SyncSessionLocal() as s:
        rows = s.execute(select(Mailbox.id, Mailbox.engine_ref, Mailbox.mail_server_id).where(
            Mailbox.engine_ref.is_not(None), Mailbox.deleted_at.is_(None))).all()
        servers = {sv.id: sv for sv in s.scalars(select(MailServer))}
        s.expunge_all()
    by_server: dict[uuid.UUID, list[tuple[uuid.UUID, str]]] = defaultdict(list)
    for mid, ref, sid in rows:
        by_server[sid].append((mid, ref))
    updated = 0
    for sid, items in by_server.items():
        engine = for_server(servers[sid])
        for i in range(0, len(items), 500):
            chunk = items[i:i + 500]
            usage = engine.read_usage([ref for _, ref in chunk])
            with SyncSessionLocal.begin() as s:
                for mid, ref in chunk:
                    u = usage.get(ref)
                    row = s.get(Mailbox, mid)
                    if u is None or row is None:
                        continue
                    row.used_mb, row.last_usage_at = u.used_mb, utcnow()
                    if u.last_login_at:
                        row.last_login_at = u.last_login_at
                    updated += 1
    return updated
