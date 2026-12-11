import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


class AdminOverview(BaseModel):
    accounts_total: int
    accounts_by_status: dict[str, int]
    signups_last_7_days: int
    domains_active: int
    mailboxes_total: int
    revenue_this_month_cents: int
    revenue_last_month_cents: int
    payments_pending: int
    mailboxes_paused: int
    trials_ending_soon: int         # within 3 days


class AdminAccountRow(BaseModel):
    id: uuid.UUID
    name: str
    owner_email: str
    owner_name: str | None
    status: str
    plan_code: str | None
    plan_name: str | None
    paid_until: datetime | None
    domains: int
    mailboxes: int
    created_at: datetime


class AdminAccountList(BaseModel):
    items: list[AdminAccountRow]
    total: int


class AdminDomain(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    health: str
    created_at: datetime


class AdminMailbox(BaseModel):
    id: uuid.UUID
    address: str
    status: str
    used_mb: int
    quota_mb: int
    sending_paused_at: datetime | None
    sending_paused_reason: str | None


class AdminMember(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    last_login_at: datetime | None


class AdminPayment(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    account_name: str
    reference: str
    plan_name: str
    months: int
    amount_cents: int
    currency: str
    provider: str
    status: str
    channel: str | None
    paid_at: datetime | None
    period_end: datetime | None
    error: str | None
    created_at: datetime


class AdminSubscription(BaseModel):
    plan_name: str
    status: str
    provider: str
    period_start: datetime
    period_end: datetime


class AdminAccountDetail(BaseModel):
    account: AdminAccountRow
    members: list[AdminMember]
    domains: list[AdminDomain]
    mailboxes: list[AdminMailbox]
    subscriptions: list[AdminSubscription]
    payments: list[AdminPayment]


class AddTimeIn(BaseModel):
    plan_code: str = Field(max_length=32)
    months: int = Field(0, ge=0, le=24)
    days: int = Field(0, ge=0, le=90)
    amount_kes: float = Field(0, ge=0, le=10_000_000)   # what the customer paid outside Paystack, if anything
    channel: str = Field("bank", pattern="^(bank|cash|mpesa_direct|complimentary)$")
    note: str | None = Field(None, max_length=200)

    @model_validator(mode="after")
    def _some_time(self) -> "AddTimeIn":
        if self.months == 0 and self.days == 0:
            raise ValueError("Add at least one month or one day.")
        return self


class ChangePlanIn(BaseModel):
    plan_code: str = Field(max_length=32)


class SuspendIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class AdminPlan(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    price_kes_cents: int
    price_usd_cents: int
    max_domains: int
    max_mailboxes: int
    max_aliases: int
    storage_mb_per_mailbox: int
    outbound_per_day_per_mailbox: int
    is_active: bool
    sort_order: int
    accounts: int


class PlansOut(BaseModel):
    show_prices: bool
    plans: list[AdminPlan]


class PlanPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=64)
    price_kes: float | None = Field(None, ge=0, le=10_000_000)
    price_usd: float | None = Field(None, ge=0, le=100_000)
    max_domains: int | None = Field(None, ge=1, le=10_000)
    max_mailboxes: int | None = Field(None, ge=1, le=100_000)
    storage_mb_per_mailbox: int | None = Field(None, ge=100, le=1_000_000)
    outbound_per_day_per_mailbox: int | None = Field(None, ge=10, le=100_000)
    is_active: bool | None = None


class ShowPricesIn(BaseModel):
    show_prices: bool


class PausedMailbox(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    account_name: str
    address: str
    paused_at: datetime
    reason: str | None


class AdminActivity(BaseModel):
    id: int
    created_at: datetime
    actor_email: str | None
    account_id: uuid.UUID | None
    account_name: str | None
    action: str
    meta: dict[str, Any]


class PublicPlan(BaseModel):
    code: str
    name: str
    price_kes_cents: int | None   # None while prices are hidden
    price_usd_cents: int | None
    max_domains: int
    max_mailboxes: int
    storage_mb_per_mailbox: int


class PublicPlans(BaseModel):
    show_prices: bool
    plans: list[PublicPlan]
