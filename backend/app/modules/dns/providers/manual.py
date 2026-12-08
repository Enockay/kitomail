"""Manual mode: no API calls. The user copies records; verification uses DNS lookups (dns/verify.py)."""

from app.core.errors import ProviderError

from .base import DnsProvider, DnsRecordData


class ManualProvider(DnsProvider):
    name = "manual"

    def verify_access(self, domain: str) -> None:
        return None

    def list_records(self, domain: str) -> list[DnsRecordData]:
        # Live state for manual domains is observed with lookups, not listed from a provider.
        return []

    def upsert_records(self, domain: str, records: list[DnsRecordData]) -> None:
        raise ProviderError("Manual mode cannot write records. The user adds them at their DNS host.")

    def delete_records(self, domain: str, records: list[DnsRecordData]) -> None:
        raise ProviderError("Manual mode cannot delete records.")
