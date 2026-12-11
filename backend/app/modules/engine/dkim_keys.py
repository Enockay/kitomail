"""DKIM private keys as files, in the layout rspamd signs with: <root>/<domain>/<selector>.private.

The platform worker and rspamd share the folder. Files are written readable by the worker's group
(gid 1000), which rspamd also runs with, so neither side needs root. Private keys never leave this
folder; only the public half goes to the database and DNS.
"""

import base64
import os
import re
import shutil
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.errors import ProviderError

from .base import DkimKey

_DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$")
_SELECTOR_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")


class DkimKeyStore:
    def __init__(self, root: Path, file_mode: int = 0o640, dir_mode: int = 0o750, key_bits: int = 2048) -> None:
        self.root, self.file_mode, self.dir_mode, self.key_bits = Path(root), file_mode, dir_mode, key_bits

    def _path(self, domain: str, selector: str) -> Path:
        domain, selector = domain.lower(), selector.lower()
        if not _DOMAIN_RE.match(domain) or not _SELECTOR_RE.match(selector):
            raise ProviderError(f"Invalid DKIM domain or selector: {domain!r} {selector!r}")
        return self.root / domain / f"{selector}.private"

    def ensure(self, domain: str, selector: str) -> DkimKey:
        """Return the key for domain and selector, generating it on first use. Repeat calls return the same key."""
        path = self._path(domain, selector)
        if path.exists():
            key = serialization.load_pem_private_key(path.read_bytes(), password=None)
            if not isinstance(key, rsa.RSAPrivateKey):
                raise ProviderError(f"DKIM key {path.name} for {domain} is not an RSA key")
        else:
            key = rsa.generate_private_key(public_exponent=65537, key_size=self.key_bits)
            self._write(path, key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                serialization.NoEncryption()))
        public_der = key.public_key().public_bytes(serialization.Encoding.DER,
                                                   serialization.PublicFormat.SubjectPublicKeyInfo)
        return DkimKey(selector=selector.lower(), algo=f"rsa-{key.key_size}",
                       public_txt=f"v=DKIM1; k=rsa; p={base64.b64encode(public_der).decode()}")

    def read(self, domain: str, selector: str) -> bytes | None:
        """The private key (PEM) to sign with, or None if this domain has none yet."""
        try:
            return self._path(domain, selector).read_bytes()
        except (OSError, ProviderError):
            return None

    def remove_domain(self, domain: str) -> None:
        folder = self._path(domain, "x").parent
        shutil.rmtree(folder, ignore_errors=True)

    def _write(self, path: Path, data: bytes) -> None:
        try:
            path.parent.mkdir(mode=self.dir_mode, parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, self.file_mode)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.chmod(tmp, self.file_mode)  # the umask may have narrowed the mode
            os.replace(tmp, path)          # atomic: rspamd never reads a half-written key
        except OSError as exc:
            raise ProviderError(f"Could not store the DKIM key for {path.parent.name}: {exc.strerror}") from exc
