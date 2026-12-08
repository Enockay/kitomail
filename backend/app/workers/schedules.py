"""Periodic jobs (section 15). Add entries as each task is built."""

BEAT_SCHEDULE = {
    "dispatch-outbox": {"task": "app.workers.tasks.outbox.dispatch_outbox", "schedule": 2.0},
}
