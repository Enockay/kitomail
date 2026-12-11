from collections.abc import Callable

from app.core.crypto import decrypt_json

from .base import DnsProvider
from .cpanel import CpanelProvider
from .spaceship import SpaceshipProvider

# One builder per catalog provider (see catalog.py): credentials dict -> adapter.
BUILDERS: dict[str, Callable[[dict[str, str]], DnsProvider]] = {
    "spaceship": lambda c: SpaceshipProvider(c["api_key"], c["api_secret"]),
    "cpanel": lambda c: CpanelProvider(c["host"], c["username"], c["token"]),
}


def provider_for_connection(conn) -> DnsProvider | None:
    """Credentials are decrypted only here, inside worker memory, for the duration of a call.
    Returns None for a revoked or empty connection (the domain then behaves as manual)."""
    if conn is None or conn.status == "revoked" or conn.credentials_enc is None:
        return None
    from app.modules.dns.service import credentials_aad
    creds = decrypt_json(conn.credentials_enc, credentials_aad(conn.id))
    builder = BUILDERS.get(conn.provider)
    if builder is None:
        raise ValueError(f"Unknown DNS provider: {conn.provider}")
    return builder(creds)
