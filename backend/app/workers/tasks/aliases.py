"""Alias tasks: write the alias to the mail engine, or take it out. Each re-reads state and is safe to run twice."""

import uuid

from app.core.errors import ProviderError, ProviderTransientError
from app.core.logging import log
from app.core.time import utcnow
from app.db.session import SyncSessionLocal
from app.modules.aliases.models import Alias
from app.modules.engine.models import MailServer
from app.modules.engine.registry import for_server
from app.workers.celery_app import celery

RETRY = dict(bind=True, max_retries=5, autoretry_for=(ProviderTransientError,), retry_backoff=30)


@celery.task(name="app.workers.tasks.aliases.sync", **RETRY)
def sync(self, payload: dict) -> None:
    alias_id = uuid.UUID(payload["alias_id"])
    with SyncSessionLocal() as s:
        alias = s.get(Alias, alias_id)
        server = s.get(MailServer, alias.mail_server_id) if alias else None
        if alias is None or server is None or alias.status != "provisioning":
            return
        engine = for_server(server)
        address, destinations = alias.address, list(alias.destinations)
    try:
        ref = engine.upsert_alias(address, destinations, keep_copy=False)
        error = None
    except ProviderError as exc:
        ref, error = None, f"The mail server refused this alias: {exc}"
        log.warning("alias.error", alias_id=str(alias_id), error=str(exc))
    with SyncSessionLocal.begin() as s:
        row = s.get(Alias, alias_id)
        # Changed again (or deleted) meanwhile: that change has its own task.
        if row is None or row.status != "provisioning" or row.destinations != destinations:
            return
        if error:
            row.status, row.error = "error", error[:500]
        else:
            row.status, row.error, row.engine_ref, row.synced_at = "active", None, ref, utcnow()


@celery.task(name="app.workers.tasks.aliases.remove", **RETRY)
def remove(self, payload: dict) -> None:
    alias_id = uuid.UUID(payload["alias_id"])
    with SyncSessionLocal() as s:
        alias = s.get(Alias, alias_id)
        server = s.get(MailServer, alias.mail_server_id) if alias else None
        if alias is None or server is None or alias.status != "deleting":
            return
        engine = for_server(server)
        ref = alias.engine_ref or alias.address
    try:
        engine.delete_alias(ref)
    except ProviderError as exc:   # gone already, or never written: nothing left to remove
        log.info("alias.remove_skipped", alias_id=str(alias_id), error=str(exc))
    with SyncSessionLocal.begin() as s:
        row = s.get(Alias, alias_id)
        if row is not None and row.status == "deleting":
            s.delete(row)
