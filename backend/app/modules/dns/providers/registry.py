from app.core.crypto import decrypt_json

from .base import DnsProvider
from .manual import ManualProvider
from .spaceship import SpaceshipProvider


def provider_for(kind: str, credentials_enc: bytes | None) -> DnsProvider:
    """Credentials are decrypted only here, inside worker memory, for the duration of a call."""
    if kind == "manual" or credentials_enc is None:
        return ManualProvider()
    creds = decrypt_json(credentials_enc)
    if kind == "spaceship":
        return SpaceshipProvider(creds["api_key"], creds["api_secret"])
    raise ValueError(f"Unknown DNS provider: {kind}")
