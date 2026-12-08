"""Periodic jobs (section 15). Add entries as each task is built."""

BEAT_SCHEDULE = {
    "dispatch-outbox": {"task": "app.workers.tasks.outbox.dispatch_outbox", "schedule": 2.0},
    "check-all-domains": {"task": "app.workers.tasks.dns.check_all_domains", "schedule": 6 * 3600.0},
}
