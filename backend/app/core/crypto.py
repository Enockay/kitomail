"""AES-GCM encryption for provider credentials stored at rest (section 16).

Ciphertext layout: version byte (1) | nonce (12) | ciphertext+tag.
The version byte allows rotating CREDENTIALS_KEY later.
"""

import base64
import json
import os
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import settings

_VERSION = 1


def _key() -> bytes:
    key = base64.b64decode(settings.credentials_key)
    if len(key) != 32:
        raise RuntimeError("CREDENTIALS_KEY must be base64 of exactly 32 bytes")
    return key


def encrypt(plaintext: bytes, aad: bytes = b"") -> bytes:
    nonce = os.urandom(12)
    return bytes([_VERSION]) + nonce + AESGCM(_key()).encrypt(nonce, plaintext, aad or None)


def decrypt(blob: bytes, aad: bytes = b"") -> bytes:
    if not blob or blob[0] != _VERSION:
        raise ValueError("Unknown ciphertext version")
    nonce, ct = blob[1:13], blob[13:]
    return AESGCM(_key()).decrypt(nonce, ct, aad or None)


def encrypt_json(data: dict[str, Any], aad: bytes = b"") -> bytes:
    return encrypt(json.dumps(data).encode(), aad)


def decrypt_json(blob: bytes, aad: bytes = b"") -> dict[str, Any]:
    return json.loads(decrypt(blob, aad))
