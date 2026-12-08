import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class SetupOut(BaseModel):
    settings: dict[str, Any]
    detected_platform: str
    profile_available: bool = True


class LinkIn(BaseModel):
    send_to_email: EmailStr | None = None
    expires_days: int = Field(7, ge=1, le=30)
    max_uses: int = Field(20, ge=1, le=100)


class LinkOut(BaseModel):
    id: uuid.UUID
    mailbox_id: uuid.UUID
    expires_at: datetime
    max_uses: int
    used_count: int
    revoked_at: datetime | None
    sent_to_email: str | None
    created_at: datetime


class LinkCreated(LinkOut):
    url: str = Field(description="Shown once. Only a hash of the token is stored.")
