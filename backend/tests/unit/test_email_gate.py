"""Account routes refuse users who have not confirmed their email, before any database lookup."""

import asyncio
from types import SimpleNamespace

import pytest

from app.core.deps import current_account
from app.core.errors import EmailNotVerified


def test_unverified_user_cannot_open_an_account():
    user = SimpleNamespace(id="u1", email_verified_at=None)
    request = SimpleNamespace(state=SimpleNamespace(claims={"acc": "00000000-0000-0000-0000-000000000001"}))
    with pytest.raises(EmailNotVerified) as exc:
        asyncio.run(current_account(request, db=None, user=user, x_account_id=None))  # type: ignore[arg-type]
    assert exc.value.status_code == 403 and exc.value.code == "email_not_verified"
