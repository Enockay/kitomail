import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class DomainIn(BaseModel):
    name: str = Field(min_length=3, max_length=253)
    dns_connection_id: uuid.UUID | None = None   # None means manual mode


class DomainOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    health: str
    dns_mode: str
    dns_connection_id: uuid.UUID | None
    verification_token: str
    dkim_selector: str | None
    dkim_rotated_at: datetime | None
    relay_enabled: bool
    error: str | None
    last_dns_check_at: datetime | None
    activated_at: datetime | None
    created_at: datetime
