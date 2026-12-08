import uuid

import pytest
from cryptography.exceptions import InvalidTag

from app.core import crypto, security
from app.core.errors import Unauthorized
from app.core.ids import uuid7


def test_password_hash_roundtrip():
    h = security.hash_password("correct horse battery staple")
    assert h.startswith("$argon2id$")
    assert security.verify_password(h, "correct horse battery staple")
    assert not security.verify_password(h, "wrong")


def test_access_token_roundtrip():
    uid, acc = uuid.uuid4(), uuid.uuid4()
    claims = security.decode_access_token(security.create_access_token(uid, acc))
    assert claims["sub"] == str(uid) and claims["acc"] == str(acc)


def test_tampered_token_rejected():
    tok = security.create_access_token(uuid.uuid4(), None)
    with pytest.raises(Unauthorized):
        security.decode_access_token(tok[:-2] + "xx")


def test_api_key_hash_only():
    full, prefix, h = security.new_api_key()
    assert full.startswith(prefix) and security.hash_token(full) == h and full not in h


def test_encrypt_roundtrip_and_tamper():
    blob = crypto.encrypt_json({"api_key": "k", "api_secret": "s"}, aad=b"conn-1")
    assert crypto.decrypt_json(blob, aad=b"conn-1") == {"api_key": "k", "api_secret": "s"}
    with pytest.raises(InvalidTag):
        crypto.decrypt_json(blob, aad=b"conn-2")


def test_uuid7_is_version_7_and_time_ordered():
    a, b = uuid7(), uuid7()
    assert a.version == 7 and a.variant == uuid.RFC_4122
    assert a.int >> 80 <= b.int >> 80
