import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class ConnectionIn(BaseModel):
    """credentials holds the fields the provider's catalog entry lists (GET /dns-providers)."""
    provider: str = Field(min_length=2, max_length=16)
    label: str = Field(min_length=1, max_length=80)
    credentials: dict[str, str] = Field(default_factory=dict)
    # Older clients sent Spaceship's two fields at the top level.
    api_key: str | None = Field(None, max_length=400)
    api_secret: str | None = Field(None, max_length=400)


class ProviderFieldOut(BaseModel):
    key: str
    label: str
    secret: bool
    placeholder: str
    help: str | None


class ProviderOut(BaseModel):
    code: str
    name: str
    summary: str
    fields: list[ProviderFieldOut]
    steps: list[str]
    who: str
    note: str | None
    docs_url: str | None


class DetectOut(BaseModel):
    nameservers: list[str]
    provider: str | None        # catalog code whose nameservers match, if any
    dns_host: str | None = None  # the company running the DNS by name ("GoDaddy"), even one we cannot connect to


class ConnectionTestIn(BaseModel):
    domain: str = Field(min_length=3, max_length=253)


class ConnectionOut(BaseModel):
    """Never includes credentials."""
    id: uuid.UUID
    provider: str
    label: str
    status: str
    last_verified_at: datetime | None
    last_error: str | None
    created_at: datetime


class RecordOut(BaseModel):
    id: uuid.UUID
    purpose: str
    type: str
    host: str
    value: str
    priority: int | None
    weight: int | None
    port: int | None
    ttl: int
    observed_status: str
    observed_value: str | None
    last_checked_at: datetime | None


class PlanOut(BaseModel):
    id: uuid.UUID
    domain_id: uuid.UUID
    status: str
    items: list[dict[str, Any]]
    has_destructive: bool
    has_conflicts: bool
    created_at: datetime
    approved_at: datetime | None
    applied_at: datetime | None
    result: dict[str, Any] | None


class ApproveIn(BaseModel):
    confirm_destructive: bool = False
