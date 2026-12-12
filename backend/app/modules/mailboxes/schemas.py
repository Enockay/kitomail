import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class MailboxIn(BaseModel):
    domain_id: uuid.UUID
    local_part: str = Field(min_length=1, max_length=64)
    display_name: str | None = Field(None, max_length=120)
    quota_mb: int | None = Field(None, ge=1)
    password: str | None = Field(None, max_length=200, description="Leave empty to generate one")
    welcome_copy_to: EmailStr | None = Field(
        None, description="The welcome email always goes to the new mailbox; also send a copy here (e.g. the "
                          "person's own address)")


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
    sending_paused_at: datetime | None = None
    sending_paused_reason: str | None = None


class SendingOut(BaseModel):
    """Outbound use right now. Windows are calendar hours and days in UTC."""
    sent_this_hour: int
    sent_today: int
    hourly_limit: int
    daily_limit: int
    paused_at: datetime | None
    paused_reason: str | None


class MailboxCreated(MailboxOut):
    generated_password: str | None = Field(None, description="Shown once. It cannot be retrieved later.")


class PasswordOut(BaseModel):
    generated_password: str | None = None


# --- Inbox reader ---

class InboxFolder(BaseModel):
    id: str = Field(description="Folder name on the mail server; pass it back as folder.")
    name: str
    total: int
    unseen: int


class InboxAddress(BaseModel):
    name: str
    email: str


class InboxItem(BaseModel):
    uid: int
    sender: InboxAddress
    to: list[InboxAddress]
    subject: str
    date: datetime | None = Field(description="When the email arrived in this mailbox.")
    size: int
    seen: bool = Field(description="Whether the mailbox user has read it. Reading here does not change this.")
    flagged: bool
    has_attachments: bool


class InboxPage(BaseModel):
    enabled: bool = True
    total: int
    page: int
    size: int
    items: list[InboxItem]


class InboxAttachment(BaseModel):
    index: int
    filename: str
    content_type: str
    size: int


class InboxMessage(InboxItem):
    cc: list[InboxAddress]
    reply_to: list[InboxAddress]
    html: str | None
    text: str | None
    attachments: list[InboxAttachment]
