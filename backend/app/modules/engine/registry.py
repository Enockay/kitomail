from functools import lru_cache

from app.config import settings

from .base import MailEngine
from .fake import FakeEngine


@lru_cache
def default_engine() -> MailEngine:
    """Per-server engines (mail_servers table) come later; one engine for now."""
    if settings.engine_kind == "fake":
        return FakeEngine()
    raise NotImplementedError(
        f"Engine '{settings.engine_kind}' adapter is written after the phase 0 spike (section 2)")
