"""Webhooks: signed POSTs to a customer's HTTPS endpoint when something happens to their API email.

Every request carries
    KitoMail-Signature: t=<unix time>,v1=<hex HMAC-SHA256 of "<t>.<raw body>" with the endpoint's secret>
so the receiver can check it came from us and is fresh.

Endpoints are customer input, so a request may only go to a public address: the host is resolved, every
address checked, and the connection made to the checked address itself (no DNS rebinding, no redirects).
"""

import hashlib
import hmac
import ipaddress
import json
import socket
import time
from urllib.parse import urlsplit

import httpx

from app.core.security import new_token

TIMEOUT = httpx.Timeout(10.0, connect=5.0)
USER_AGENT = "KitoMail-Webhooks/1.0 (+https://kitomailer.com/docs)"


class UnsafeUrl(ValueError):
    pass


def new_secret() -> str:
    return "whsec_" + new_token(24)


def sign(secret: str, body: bytes, at: int | None = None) -> str:
    t = int(time.time()) if at is None else at
    mac = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={t},v1={mac}"


def check_url(url: str) -> str:
    """Shape only (no DNS): https, a host name or public IP, no credentials. Returns the URL trimmed."""
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise UnsafeUrl("Use an https:// address.")
    if not parts.hostname or parts.username or parts.password:
        raise UnsafeUrl("Use a plain https:// address with a host name.")
    try:
        _ = parts.port
    except ValueError:
        raise UnsafeUrl("The port in that address is not valid.") from None
    host = parts.hostname
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise UnsafeUrl("The address must be reachable from the internet.")
    try:
        literal: ipaddress.IPv4Address | ipaddress.IPv6Address | None = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None and not literal.is_global:
        raise UnsafeUrl("The address must be reachable from the internet.")
    if literal is None and "." not in host:
        raise UnsafeUrl("Use a full host name, like hooks.example.com.")
    return url


def public_address(host: str, port: int) -> str:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeUrl(f"{host} could not be found.") from exc
    addresses = [str(info[4][0]) for info in infos]
    if not addresses or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
        raise UnsafeUrl(f"{host} does not point to a public internet address.")
    return addresses[0]


def post(url: str, secret: str, payload: dict) -> int:
    """Sends one event. Returns the HTTP status; raises UnsafeUrl or httpx.HTTPError."""
    check_url(url)
    parts = urlsplit(url)
    host, port = parts.hostname or "", parts.port or 443
    ip = public_address(host, port)
    literal = f"[{ip}]" if ":" in ip else ip
    target = f"https://{literal}:{port}{parts.path or '/'}" + (f"?{parts.query}" if parts.query else "")
    body = json.dumps(payload, separators=(",", ":"), default=str).encode()
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT,
               "Host": parts.netloc.rsplit("@", 1)[-1], "KitoMail-Event-Id": str(payload.get("id", "")),
               "KitoMail-Signature": sign(secret, body)}
    with httpx.Client(timeout=TIMEOUT, follow_redirects=False) as client:
        # Connect to the address we checked; TLS still verifies the certificate against the real host name.
        r = client.post(target, content=body, headers=headers, extensions={"sni_hostname": host})
    return r.status_code
