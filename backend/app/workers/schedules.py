"""Periodic jobs (section 15). Add entries as each task is built."""

BEAT_SCHEDULE = {
    "dispatch-outbox": {"task": "app.workers.tasks.outbox.dispatch_outbox", "schedule": 2.0},
    "check-all-domains": {"task": "app.workers.tasks.dns.check_all_domains", "schedule": 6 * 3600.0},
    "sync-usage": {"task": "app.workers.tasks.mailboxes.sync_usage", "schedule": 15 * 60.0},
    "purge-deleted-mailboxes": {"task": "app.workers.tasks.mailboxes.purge_deleted", "schedule": 24 * 3600.0},
    "billing-sweep": {"task": "app.workers.tasks.billing.sweep", "schedule": 3600.0},
    "dispatch-scheduled-api-email": {"task": "app.workers.tasks.transactional.dispatch_scheduled",
                                     "schedule": 20.0},
    "reconcile-stuck": {"task": "app.workers.tasks.reconcile.reconcile_stuck", "schedule": 10 * 60.0},
}
