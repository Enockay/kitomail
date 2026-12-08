"""Fake mail engine for unit tests, local development and CI. All calls are idempotent.

State lives in a small key-value store: a dict in unit tests, Redis in the dev stack so every worker
process (and restarts) see the same domains and mailboxes.
"""

import base64
import json
import os
from collections.abc import MutableMapping
from datetime import datetime

from app.core.errors import ProviderError

from .base import DkimKey, MailEngine, MailEventDTO, Usage


class RedisStore(MutableMapping):
    """Minimal dict-like view over one Redis hash, values stored as JSON."""

    def __init__(self, client, key: str = "fake_engine"):
        self.r, self.key = client, key

    def __getitem__(self, k):
        v = self.r.hget(self.key, k)
        if v is None:
            raise KeyError(k)
        return json.loads(v)

    def __setitem__(self, k, v):
        self.r.hset(self.key, k, json.dumps(v))

    def __delitem__(self, k):
        self.r.hdel(self.key, k)

    def __iter__(self):
        return (k.decode() if isinstance(k, bytes) else k for k in self.r.hkeys(self.key))

    def __len__(self):
        return self.r.hlen(self.key)


class FakeEngine(MailEngine):
    def __init__(self, store: MutableMapping | None = None) -> None:
        self.s: MutableMapping = store if store is not None else {}

    # keys: "domain:<name>", "dkim:<domain>:<selector>", "mb:<ref>", "alias:<ref>"
    def _mb(self, ref: str) -> dict:
        try:
            return self.s[f"mb:{ref}"]
        except KeyError:
            raise ProviderError(f"Unknown mailbox {ref}") from None

    def health(self) -> bool:
        return True

    def create_domain(self, name: str) -> None:
        self.s[f"domain:{name.lower()}"] = True

    def delete_domain(self, name: str) -> None:
        self.s.pop(f"domain:{name.lower()}", None)

    def generate_dkim(self, domain: str, selector: str) -> DkimKey:
        key = f"dkim:{domain.lower()}:{selector}"
        if key not in self.s:
            fake_pub = base64.b64encode(os.urandom(270)).decode()
            self.s[key] = {"selector": selector, "algo": "rsa-2048", "public_txt": f"v=DKIM1; k=rsa; p={fake_pub}"}
        return DkimKey(**self.s[key])

    def create_mailbox(self, address: str, password: str, quota_mb: int, display_name: str | None) -> str:
        address = address.lower()
        if f"domain:{address.split('@', 1)[1]}" not in self.s:
            raise ProviderError(f"Domain for {address} does not exist in the engine")
        ref = f"fake:{address}"
        if f"mb:{ref}" not in self.s:
            self.s[f"mb:{ref}"] = {"address": address, "quota_mb": quota_mb, "active": True,
                                   "display_name": display_name, "used_mb": 0}
        return ref

    def set_password(self, engine_ref: str, password: str) -> None:
        self._mb(engine_ref)  # the fake never keeps passwords

    def set_quota(self, engine_ref: str, quota_mb: int) -> None:
        mb = self._mb(engine_ref)
        mb["quota_mb"] = quota_mb
        self.s[f"mb:{engine_ref}"] = mb

    def set_status(self, engine_ref: str, active: bool) -> None:
        mb = self._mb(engine_ref)
        mb["active"] = active
        self.s[f"mb:{engine_ref}"] = mb

    def delete_mailbox(self, engine_ref: str, purge: bool) -> None:
        self.s.pop(f"mb:{engine_ref}", None)

    def upsert_alias(self, address: str, targets: list[str], keep_copy: bool) -> str:
        ref = f"fake-alias:{address.lower()}"
        self.s[f"alias:{ref}"] = {"targets": targets, "keep_copy": keep_copy}
        return ref

    def delete_alias(self, engine_ref: str) -> None:
        self.s.pop(f"alias:{engine_ref}", None)

    def read_usage(self, engine_refs: list[str]) -> dict[str, Usage]:
        out = {}
        for r in engine_refs:
            if f"mb:{r}" in self.s:
                out[r] = Usage(self.s[f"mb:{r}"]["used_mb"], None)
        return out

    def pull_events(self, since: datetime) -> list[MailEventDTO]:
        return []

    def set_smarthost(self, domain: str, host: str, port: int, username: str, password: str) -> None:
        return None
