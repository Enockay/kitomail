"""Customer-supplied server addresses (cPanel, Plesk ...) are untrusted: the worker must never be pointed at
our own network. Addresses are normalised, and every IP they resolve to must be a public one."""

import ipaddress
import re
import socket

from app.core.errors import ProviderError

_HOSTNAME = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


def normalize_host(raw: str) -> str:
    """'https://Server12.Hosting.com:2083/cpanel' -> 'server12.hosting.com'. Raises ProviderError if unusable."""
    h = raw.strip().lower()
    h = re.sub(r"^[a-z]+://", "", h)
    h = h.split("/", 1)[0].split("?", 1)[0]
    h = h.rsplit("@", 1)[-1]
    if h.startswith("["):
        raise ProviderError("Use the server's name, not an IPv6 address.")
    h = h.split(":", 1)[0].rstrip(".")
    try:
        ipaddress.ip_address(h)
        is_ip = True
    except ValueError:
        is_ip = False
    if not is_ip and not _HOSTNAME.match(h):
        raise ProviderError(f"'{raw.strip()[:80]}' is not a server address. Use something like server123.hosting.com.")
    return h


def ensure_public(host: str, port: int) -> None:
    """Every address the name resolves to must be globally routable (no private, loopback or link-local)."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ProviderError(f"The server {host} could not be found. Check the address.") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global or ip.is_multicast:
            raise ProviderError(f"The server {host} is not a public address.")
