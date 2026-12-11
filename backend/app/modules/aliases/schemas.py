import uuid
from datetime import datetime

from pydantic import BaseModel, Field

MAX_DESTINATIONS = 10


class AliasIn(BaseModel):
    domain_id: uuid.UUID
    local_part: str = Field(min_length=1, max_length=64, description="The part before @, e.g. sales")
    destinations: list[str] = Field(min_length=1, max_length=MAX_DESTINATIONS,
                                    description="Where its mail goes: your mailboxes or other addresses")
    description: str | None = Field(None, max_length=200)


class AliasPatch(BaseModel):
    destinations: list[str] | None = Field(None, min_length=1, max_length=MAX_DESTINATIONS)
    description: str | None = Field(None, max_length=200)


class AliasOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    domain_id: uuid.UUID
    local_part: str
    address: str
    destinations: list[str]
    description: str | None
    status: str
    error: str | None
    created_at: datetime
    updated_at: datetime
