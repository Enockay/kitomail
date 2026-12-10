"""SHA512-CRYPT ($6$) password hashes, the scheme Dovecot verifies for mailbox logins.

Pure Python implementation of Ulrich Drepper's SHA-crypt specification, because the standard
library's crypt module is deprecated in 3.12 and gone in 3.13. The platform only ever creates
hashes; Dovecot does the checking.
"""

import hashlib
import secrets

_ITOA64 = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_DEFAULT_ROUNDS = 5000
_MIN_ROUNDS, _MAX_ROUNDS = 1000, 999_999_999
_SALT_MAX = 16

# Byte order of the final 64-byte digest in the output encoding (spec step 22).
_ORDER = ((0, 21, 42), (22, 43, 1), (44, 2, 23), (3, 24, 45), (25, 46, 4), (47, 5, 26), (6, 27, 48),
          (28, 49, 7), (50, 8, 29), (9, 30, 51), (31, 52, 10), (53, 11, 32), (12, 33, 54), (34, 55, 13),
          (56, 14, 35), (15, 36, 57), (37, 58, 16), (59, 17, 38), (18, 39, 60), (40, 61, 19), (62, 20, 41))


def _encode(b2: int, b1: int, b0: int, n: int) -> str:
    w = (b2 << 16) | (b1 << 8) | b0
    out = []
    for _ in range(n):
        out.append(_ITOA64[w & 0x3F])
        w >>= 6
    return "".join(out)


def _repeat(block: bytes, length: int) -> bytes:
    """`block` repeated (and cut) to exactly `length` bytes."""
    return (block * (length // len(block) + 1))[:length]


def sha512_crypt(password: str, salt: str | None = None, rounds: int = _DEFAULT_ROUNDS) -> str:
    """Return a "$6$..." hash of `password`. A random 16 character salt is used when none is given."""
    if salt is None:
        salt = "".join(secrets.choice(_ITOA64) for _ in range(_SALT_MAX))
    salt = salt[:_SALT_MAX]
    if "$" in salt or ":" in salt or "\n" in salt:
        raise ValueError("Salt contains a character not allowed in crypt hashes")
    rounds = min(max(rounds, _MIN_ROUNDS), _MAX_ROUNDS)

    p, s = password.encode(), salt.encode()

    b = hashlib.sha512(p + s + p).digest()
    a = hashlib.sha512(p + s)
    a.update(_repeat(b, len(p)))
    n = len(p)
    while n:
        a.update(b if n & 1 else p)
        n >>= 1
    digest = a.digest()

    p_bytes = _repeat(hashlib.sha512(p * len(p)).digest(), len(p)) if p else b""
    s_bytes = _repeat(hashlib.sha512(s * (16 + digest[0])).digest(), len(s)) if s else b""

    for i in range(rounds):
        c = hashlib.sha512()
        c.update(p_bytes if i & 1 else digest)
        if i % 3:
            c.update(s_bytes)
        if i % 7:
            c.update(p_bytes)
        c.update(digest if i & 1 else p_bytes)
        digest = c.digest()

    encoded = "".join(_encode(digest[x], digest[y], digest[z], 4) for x, y, z in _ORDER)
    encoded += _encode(0, 0, digest[63], 2)
    prefix = "$6$" if rounds == _DEFAULT_ROUNDS else f"$6$rounds={rounds}$"
    return f"{prefix}{salt}${encoded}"


def dovecot_hash(password: str) -> str:
    """Hash in the form stored in mail.mailboxes.password_hash, scheme named explicitly."""
    return "{SHA512-CRYPT}" + sha512_crypt(password)
