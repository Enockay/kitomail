from celery import Celery

from app.config import settings
from app.db.registry import import_all_models

import_all_models()

celery = Celery("kito", broker=settings.redis_url, backend=settings.redis_url,
                include=["app.workers.tasks.outbox", "app.workers.tasks.auth",
                         "app.workers.tasks.domains", "app.workers.tasks.dns",
                         "app.workers.tasks.mailboxes", "app.workers.tasks.reconcile",
                         "app.workers.tasks.setup", "app.workers.tasks.abuse",
                         "app.workers.tasks.billing", "app.workers.tasks.transactional",
                         "app.workers.tasks.aliases", "app.workers.tasks.support"])
celery.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=300,
    task_soft_time_limit=270,
    timezone="UTC",
    task_default_queue="bulk",
    task_routes={
        "app.workers.tasks.mailboxes.*": {"queue": "critical"},
        "app.workers.tasks.dns.*": {"queue": "critical"},
        "app.workers.tasks.domains.*": {"queue": "critical"},
        "app.workers.tasks.outbox.*": {"queue": "critical"},
        "app.workers.tasks.auth.*": {"queue": "critical"},
        "app.workers.tasks.billing.confirm_payment": {"queue": "critical"},
    },
)

from app.workers.schedules import BEAT_SCHEDULE  # noqa: E402

celery.conf.beat_schedule = BEAT_SCHEDULE
