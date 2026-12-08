from functools import lru_cache

from .base import MailEngine
from .fake import FakeEngine
from .models import MailServer


@lru_cache
def _fake() -> FakeEngine:
    return FakeEngine()


def for_server(server: MailServer) -> MailEngine:
    if server.engine_kind == "fake":
        return _fake()
    raise NotImplementedError(
        f"Engine '{server.engine_kind}' adapter is written after the phase 0 spike (section 2)")
