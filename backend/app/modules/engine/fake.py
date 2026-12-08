"""In-memory engine for unit tests, local development and CI. All calls are idempotent."""

import base64
import os
from datetime import datetime

from app.core.errors import ProviderError

from .base import DkimKey, MailEngine, MailEventDTO, Usage


class FakeEngine(MailEngine):
    def __init__(self) -> None:
        self.domains: set[str] = set()
        self.dkim: dict[tuple[str, str], DkimKey] = {}
        self.mailboxes: dict[str, dict] = {}   # engine_ref -> data
        self.aliases: dict[str, dict] = {}

    def health(self) -> bool:
        return True

    def create_domain(self, name: str) -> None:
        self.domains.add(name.lower())

    def delete_domain(self, name: str) -> None:
        self.domains.discard(name.lower())

    def generate_dkim(self, domain: str, selector: str) -> DkimKey:
        key = (domain.lower(), selector)
        if key not in self.dkim:
            fake_pub = base64.b64encode(os.urandom(270)).decode()
            self.dkim[key] = DkimKey(selector, "rsa-2048", f"v=DKIM1; k=rsa; p={fake_pub}")
        return self.dkim[key]

    def create_mailbox(self, address: str, password: str, quota_mb: int, display_name: str | None) -> str:
        address = address.lower()
        if address.split("@", 1)[1] not in self.domains:
            raise ProviderError(f"Domain for {address} does not exist in the engine")
        ref = f"fake:{address}"
        self.mailboxes.setdefault(ref, {"address": address, "quota_mb": quota_mb, "active": True,
                                        "display_name": display_name, "used_mb": 0})
        return ref

    def _mb(self, ref: str) -> dict:
        if ref not in self.mailboxes:
            raise ProviderError(f"Unknown mailbox {ref}")
        return self.mailboxes[ref]

    def set_password(self, engine_ref: str, password: str) -> None:
        self._mb(engine_ref)  # the fake never keeps passwords

    def set_quota(self, engine_ref: str, quota_mb: int) -> None:
        self._mb(engine_ref)["quota_mb"] = quota_mb

    def set_status(self, engine_ref: str, active: bool) -> None:
        self._mb(engine_ref)["active"] = active

    def delete_mailbox(self, engine_ref: str, purge: bool) -> None:
        self.mailboxes.pop(engine_ref, None)

    def upsert_alias(self, address: str, targets: list[str], keep_copy: bool) -> str:
        ref = f"fake-alias:{address.lower()}"
        self.aliases[ref] = {"targets": targets, "keep_copy": keep_copy}
        return ref

    def delete_alias(self, engine_ref: str) -> None:
        self.aliases.pop(engine_ref, None)

    def read_usage(self, engine_refs: list[str]) -> dict[str, Usage]:
        return {r: Usage(self.mailboxes[r]["used_mb"], None) for r in engine_refs if r in self.mailboxes}

    def pull_events(self, since: datetime) -> list[MailEventDTO]:
        return []

    def set_smarthost(self, domain: str, host: str, port: int, username: str, password: str) -> None:
        return None
