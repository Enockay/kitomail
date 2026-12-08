import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ConnectionIn(BaseModel):
    provider: Literal["spaceship"]
    label: str = Field(min_length=1, max_length=80)
    api_key: str = Field(min_length=8, max_length=400)
    api_secret: str = Field(min_length=8, max_length=400)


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
