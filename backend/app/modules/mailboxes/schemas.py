import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class MailboxIn(BaseModel):
    domain_id: uuid.UUID
    local_part: str = Field(min_length=1, max_length=64)
    display_name: str | None = Field(None, max_length=120)
    quota_mb: int | None = Field(None, ge=1)
    password: str | None = Field(None, max_length=200, description="Leave empty to generate one")


class MailboxPatch(BaseModel):
    display_name: str | None = Field(None, max_length=120)
    quota_mb: int | None = Field(None, ge=1)
    suspended: bool | None = None


class PasswordIn(BaseModel):
    password: str | None = Field(None, max_length=200, description="Leave empty to generate one")


class MailboxOut(BaseModel):
    id: uuid.UUID
    domain_id: uuid.UUID
    address: str
    local_part: str
    display_name: str | None
    status: str
    desired_state: str
    quota_mb: int
    used_mb: int
    last_usage_at: datetime | None
    last_login_at: datetime | None
    error: str | None
    created_at: datetime
    deleted_at: datetime | None
    purge_after: datetime | None


class MailboxCreated(MailboxOut):
    generated_password: str | None = Field(None, description="Shown once. It cannot be retrieved later.")


class PasswordOut(BaseModel):
    generated_password: str | None = None
