"""The interface every DNS provider implements (section 10.1)."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class DnsRecordData:
    type: str                  # A, AAAA, CNAME, MX, TXT, SRV, CAA
    host: str                  # relative name: "@", "mail", "kito1._domainkey"
    value: str                 # TXT text, CNAME target, MX exchange, SRV target
    ttl: int = 3600
    priority: int | None = None
    weight: int | None = None
    port: int | None = None


class DnsProvider(ABC):
    name: str

    @abstractmethod
    def verify_access(self, domain: str) -> None: ...          # raises ProviderAuthError

    @abstractmethod
    def list_records(self, domain: str) -> list[DnsRecordData]: ...

    @abstractmethod
    def upsert_records(self, domain: str, records: list[DnsRecordData]) -> None: ...

    @abstractmethod
    def delete_records(self, domain: str, records: list[DnsRecordData]) -> None: ...
