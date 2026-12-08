"""Everything the platform needs from a mail engine (section 10.3).
Only workers call an engine; the API never does."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass
class DkimKey:
    selector: str
    algo: str            # "rsa-2048"
    public_txt: str      # full TXT value: "v=DKIM1; k=rsa; p=MIIB..."


@dataclass
class Usage:
    used_mb: int
    last_login_at: datetime | None


@dataclass
class MailEventDTO:
    occurred_at: datetime
    direction: str       # in, out
    kind: str            # delivered, bounced, deferred, rejected, complaint, spam
    address: str | None
    message_ref: str | None = None
    remote_host: str | None = None
    smtp_code: str | None = None
    detail: str | None = None


class MailEngine(ABC):
    @abstractmethod
    def health(self) -> bool: ...
    @abstractmethod
    def create_domain(self, name: str) -> None: ...
    @abstractmethod
    def delete_domain(self, name: str) -> None: ...
    @abstractmethod
    def generate_dkim(self, domain: str, selector: str) -> DkimKey: ...
    @abstractmethod
    def create_mailbox(self, address: str, password: str, quota_mb: int, display_name: str | None) -> str: ...
    @abstractmethod
    def set_password(self, engine_ref: str, password: str) -> None: ...
    @abstractmethod
    def set_quota(self, engine_ref: str, quota_mb: int) -> None: ...
    @abstractmethod
    def set_status(self, engine_ref: str, active: bool) -> None: ...
    @abstractmethod
    def delete_mailbox(self, engine_ref: str, purge: bool) -> None: ...
    @abstractmethod
    def upsert_alias(self, address: str, targets: list[str], keep_copy: bool) -> str: ...
    @abstractmethod
    def delete_alias(self, engine_ref: str) -> None: ...
    @abstractmethod
    def read_usage(self, engine_refs: list[str]) -> dict[str, Usage]: ...
    @abstractmethod
    def pull_events(self, since: datetime) -> list[MailEventDTO]: ...
    @abstractmethod
    def set_smarthost(self, domain: str, host: str, port: int, username: str, password: str) -> None: ...
