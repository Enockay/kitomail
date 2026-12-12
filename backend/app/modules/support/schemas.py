import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

TOPICS = {"billing": "Billing and payments", "domains": "Domains and DNS", "mailboxes": "Mailboxes and phones",
          "sending": "Sending and receiving mail", "email_api": "Email API", "account": "My account",
          "other": "Something else"}
Topic = Literal["billing", "domains", "mailboxes", "sending", "email_api", "account", "other"]


class SupportIn(BaseModel):
    kind: Literal["question", "idea"] = "question"
    topic: Topic = "other"
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=10, max_length=5000)
    page: str | None = Field(None, max_length=300)


class SupportOut(BaseModel):
    id: uuid.UUID
    number: str
    kind: str
    topic: str
    subject: str
    status: str
    created_at: datetime


class AdminSupport(SupportOut):
    account_id: uuid.UUID
    account_name: str
    user_email: str
    user_name: str | None
    message: str
    page: str | None
    closed_at: datetime | None


class AdminSupportList(BaseModel):
    items: list[AdminSupport]
    open: int
    total: int
