from app.core.crypto import decrypt_json

from .base import DnsProvider
from .spaceship import SpaceshipProvider


def provider_for_connection(conn) -> DnsProvider | None:
    """Credentials are decrypted only here, inside worker memory, for the duration of a call.
    Returns None for a revoked or empty connection (the domain then behaves as manual)."""
    if conn is None or conn.status == "revoked" or conn.credentials_enc is None:
        return None
    from app.modules.dns.service import credentials_aad
    creds = decrypt_json(conn.credentials_enc, credentials_aad(conn.id))
    if conn.provider == "spaceship":
        return SpaceshipProvider(creds["api_key"], creds["api_secret"])
    raise ValueError(f"Unknown DNS provider: {conn.provider}")
