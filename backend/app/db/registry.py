"""Import every module's models so Base.metadata is complete (Alembic autogenerate, tests)."""

import importlib

MODEL_MODULES = [
    "app.modules.auth.models",
    "app.modules.accounts.models",
    "app.modules.billing.models",
    "app.modules.engine.models",
    "app.modules.dns.models",
    "app.modules.domains.models",
    "app.modules.mailboxes.models",
    "app.modules.aliases.models",
    "app.modules.support.models",
    "app.modules.setup.models",
    "app.modules.audit.models",
    "app.modules.outbox.models",
    "app.modules.admin.models",
    "app.modules.transactional.models",
]


def import_all_models() -> None:
    for name in MODEL_MODULES:
        importlib.import_module(name)
