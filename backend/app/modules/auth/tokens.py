"""Single-use tokens for email verification and password reset. Only the hash is stored."""

import uuid
from datetime import timedelta

from app.core.security import hash_token, new_token
from app.core.time import utcnow

from .models import OneTimeToken

TTL = {"verify_email": timedelta(days=2), "reset_password": timedelta(hours=1),
       "invite": timedelta(days=7)}   # set-password link for a customer an admin created


def build_one_time_token(user_id: uuid.UUID, purpose: str) -> tuple[OneTimeToken, str]:
    raw = new_token()
    row = OneTimeToken(user_id=user_id, purpose=purpose, token_hash=hash_token(raw),
                       expires_at=utcnow() + TTL[purpose])
    return row, raw
