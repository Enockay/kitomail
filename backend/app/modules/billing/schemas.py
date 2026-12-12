import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class BillingPlanOut(BaseModel):
    code: str
    name: str
    price_kes_cents: int
    price_usd_cents: int
    max_domains: int
    max_mailboxes: int
    max_aliases: int
    storage_mb_per_mailbox: int
    outbound_per_day_per_mailbox: int
    api_emails_per_month: int = 0


class PaymentOut(BaseModel):
    id: uuid.UUID
    reference: str
    plan_code: str
    plan_name: str
    months: int
    amount_cents: int
    currency: str
    status: str
    channel: str | None
    paid_at: datetime | None
    period_end: datetime | None
    error: str | None
    created_at: datetime
    kind: str = Field("plan", description="plan, or api_emails for Email API emails")
    api_emails: int | None = None


class BillingOut(BaseModel):
    account_status: str          # trial, active, past_due ...
    plan: BillingPlanOut
    paid_until: datetime | None  # end of the trial or of the last paid period
    payments_enabled: bool
    plans: list[BillingPlanOut]         # what can be bought
    payments: list[PaymentOut]


class CheckoutIn(BaseModel):
    plan_code: str = Field(max_length=32)
    months: int = Field(1, ge=1, le=12)


class BuyEmailsIn(BaseModel):
    amount_usd: float = Field(gt=0, le=1_000_000, description="US dollars to spend, up to two decimals.")


class CheckoutOut(BaseModel):
    reference: str
    checkout_url: str
