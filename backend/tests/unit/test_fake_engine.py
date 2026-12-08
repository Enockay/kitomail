import pytest

from app.core.errors import ProviderError
from app.modules.engine.fake import FakeEngine


def test_mailbox_lifecycle_is_idempotent():
    e = FakeEngine()
    e.create_domain("Example.com")
    ref1 = e.create_mailbox("Jane@example.com", "pw", 1024, "Jane")
    ref2 = e.create_mailbox("jane@example.com", "pw", 1024, "Jane")
    assert ref1 == ref2
    e.set_quota(ref1, 2048)
    assert e.read_usage([ref1])[ref1].used_mb == 0
    e.delete_mailbox(ref1, purge=True)
    e.delete_mailbox(ref1, purge=True)


def test_mailbox_needs_domain():
    with pytest.raises(ProviderError):
        FakeEngine().create_mailbox("a@nowhere.com", "pw", 1, None)


def test_dkim_stable_per_selector():
    e = FakeEngine()
    assert e.generate_dkim("x.com", "kito1") == e.generate_dkim("x.com", "kito1")
    assert e.generate_dkim("x.com", "kito1").public_txt.startswith("v=DKIM1; k=rsa; p=")
