import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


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
    mrr_usd_cents: int              # monthly value of active (paying) accounts at their plan's price
    revenue_total_cents: int
    storage_used_mb: int
    domains_by_status: dict[str, int]
    signups_daily: list["DayCount"]       # last 30 days, oldest first, days with none included
    revenue_monthly: list["MonthAmount"]  # last 6 months, oldest first
    plans: list["PlanCount"]
    recent_signups: list["AdminAccountRow"]
    recent_payments: list["AdminPayment"]
    attention: list["Attention"]


class DayCount(BaseModel):
    day: date
    count: int


class MonthAmount(BaseModel):
    month: str          # YYYY-MM
    amount_cents: int
    payments: int


class PlanCount(BaseModel):
    code: str
    name: str
    accounts: int
    price_usd_cents: int


class Attention(BaseModel):
    kind: str           # trial_ending, past_due, payment_failed, domain_error, sending_paused
    account_id: uuid.UUID
    account_name: str
    detail: str
    at: datetime | None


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
    country: str | None = None
    last_login_at: datetime | None = None


class AdminAccountList(BaseModel):
    items: list[AdminAccountRow]
    total: int
    counts: dict[str, int]      # every account by status, ignoring the status filter


class AdminDomain(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    health: str
    dns_mode: str
    error: str | None
    activated_at: datetime | None
    last_dns_check_at: datetime | None
    created_at: datetime


class AdminMailbox(BaseModel):
    id: uuid.UUID
    address: str
    display_name: str | None
    status: str
    desired_state: str
    purge_after: datetime | None      # set while deleted and still restorable
    created_at: datetime
    used_mb: int
    quota_mb: int
    sending_paused_at: datetime | None
    sending_paused_reason: str | None


class AdminMember(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str | None
    phone: str | None
    role: str
    is_active: bool
    email_verified: bool
    two_step: bool
    is_platform_admin: bool
    last_login_at: datetime | None
    created_at: datetime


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
    kind: str = "plan"
    api_emails: int | None = None


class AdminSubscription(BaseModel):
    plan_name: str
    status: str
    provider: str
    period_start: datetime
    period_end: datetime


class AdminProfile(BaseModel):
    slug: str
    billing_email: str | None
    country: str | None
    currency: str
    trial_ends_at: datetime | None
    closed_at: datetime | None
    owner_user_id: uuid.UUID


class AdminLimits(BaseModel):
    max_domains: int
    max_mailboxes: int
    storage_mb_per_mailbox: int
    outbound_per_day_per_mailbox: int


class AdminTotals(BaseModel):
    lifetime_revenue_cents: int
    payments_success: int
    storage_used_mb: int
    storage_quota_mb: int


class AdminNoteOut(BaseModel):
    id: uuid.UUID
    body: str
    author_email: str | None
    created_at: datetime


class AdminAccountDetail(BaseModel):
    account: AdminAccountRow
    profile: AdminProfile
    limits: AdminLimits | None
    totals: AdminTotals
    notes: list[AdminNoteOut]
    members: list[AdminMember]
    domains: list[AdminDomain]
    mailboxes: list[AdminMailbox]
    subscriptions: list[AdminSubscription]
    payments: list[AdminPayment]


class AddTimeIn(BaseModel):
    plan_code: str = Field(max_length=32)
    months: int = Field(0, ge=0, le=24)
    days: int = Field(0, ge=0, le=90)
    amount_usd: float = Field(0, ge=0, le=100_000)   # what the customer paid outside Paystack, if anything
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
    api_emails_per_month: int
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
    api_emails_per_month: int | None = Field(None, ge=0, le=10_000_000)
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


class ApiPausedAccount(BaseModel):
    account_id: uuid.UUID
    account_name: str
    paused_at: datetime
    reason: str | None
    sent_7d: int
    bounced_7d: int
    complained_7d: int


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
    api_emails_per_month: int


class PublicPlans(BaseModel):
    show_prices: bool
    plans: list[PublicPlan]


class CustomerIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    account_name: str = Field(min_length=2, max_length=120)
    country: str | None = Field(None, min_length=2, max_length=2)
    phone: str | None = Field(None, max_length=32)
    plan_code: str = Field("trial", max_length=32)
    send_invite: bool = True

    @field_validator("country")
    @classmethod
    def _upper(cls, v: str | None) -> str | None:
        return v.upper() if v else None


class AccountPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=120)
    billing_email: EmailStr | None = None
    country: str | None = Field(None, max_length=2)        # "" clears it
    owner_full_name: str | None = Field(None, min_length=2, max_length=120)
    owner_email: EmailStr | None = None
    owner_phone: str | None = Field(None, max_length=32)


class CloseIn(BaseModel):
    reason: str = Field(min_length=3, max_length=200)


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class ActiveIn(BaseModel):
    active: bool


class SuspendedIn(BaseModel):
    suspended: bool


class AdminPasswordOut(BaseModel):
    password: str | None


AdminOverview.model_rebuild()


class BackupPart(BaseModel):
    state: str = Field(description="not_set_up, never_run, running, ok, failed, or late (no good backup in 30 hours)")
    detail: str
    at: datetime | None = None              # last update of this part
    started_at: datetime | None = None      # when the run in progress (or the last run) began
    last_ok_at: datetime | None = None
    last_failed_at: datetime | None = None
    snapshot: str | None = None             # local: the date; off-site: the restic snapshot id
    size: str | None = None


class RestorePoint(BaseModel):
    """An off-site restic snapshot."""
    id: str
    time: datetime
    files: int | None = None
    bytes: int | None = None        # size of everything in this restore point
    uploaded: int | None = None     # new data this run sent to B2, compressed and encrypted
    tags: list[str] = []


class LocalCopy(BaseModel):
    """One day's copy in /var/backups/kitomail; files maps db, mail, dkim, webmail to bytes."""
    day: date
    files: dict[str, int]


class BackupRun(BaseModel):
    kind: str                       # local or offsite
    state: str                      # ok or failed
    detail: str
    started_at: datetime | None = None
    finished_at: datetime


class BackupsOut(BaseModel):
    local: BackupPart
    offsite: BackupPart
    schedule: str = "Every night at 02:30 server time"
    restore_points: list[RestorePoint] = []
    local_copies: list[LocalCopy] = []
    history: list[BackupRun] = []
