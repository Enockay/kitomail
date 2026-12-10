import re
import warnings

import pytest

from app.modules.engine.sha512_crypt import dovecot_hash, sha512_crypt

# Test vectors from the SHA-crypt specification (Drepper).
SPEC_VECTORS = [
    ("Hello world!", "saltstring", 5000,
     "$6$saltstring$svn8UoSVapNtMuq1ukKS4tPQd8iKwSMHWjl/O817G3uBnIFNjnQJuesI68u4OTLiBFdcbYEdFCoEOfaS35inz1"),
    ("Hello world!", "saltstringsaltstring", 10000,
     "$6$rounds=10000$saltstringsaltst$OW1/O6BYHV6BcXZu8QVeXbDWra3Oeqh0sbHbbMCVNSnCM/UrjmM0Dp8vOuZeHBy/YTBmSK6H9qs/y3RnOaw5v."),
]


@pytest.mark.parametrize(("password", "salt", "rounds", "expected"), SPEC_VECTORS)
def test_spec_vectors(password, salt, rounds, expected):
    assert sha512_crypt(password, salt, rounds) == expected


def test_random_salt_shape_and_uniqueness():
    a, b = sha512_crypt("secret"), sha512_crypt("secret")
    assert re.fullmatch(r"\$6\$[./0-9A-Za-z]{16}\$[./0-9A-Za-z]{86}", a)
    assert a != b


@pytest.mark.parametrize("password", ["", "x", "pässwörd ünïcode", "a" * 64, "b" * 65, "c" * 200])
def test_matches_system_crypt_when_available(password):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        crypt = pytest.importorskip("crypt")  # removed from the standard library in 3.13
    salt = "abcdefgh12345678"
    assert sha512_crypt(password, salt) == crypt.crypt(password, f"$6${salt}")


def test_dovecot_hash_names_the_scheme():
    assert dovecot_hash("pw").startswith("{SHA512-CRYPT}$6$")


def test_rejects_salt_with_separator():
    with pytest.raises(ValueError):
        sha512_crypt("pw", "bad$salt")
