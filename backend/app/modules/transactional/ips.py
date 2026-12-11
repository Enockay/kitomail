"""IP allowlists for API keys: which addresses may use a key, and who is calling."""

import ipaddress

from starlette.requests import Request

MAX_ENTRIES = 20
# Broadest ranges a key may allow. Wider would let half the internet in.
MIN_PREFIX = {4: 16, 6: 32}
# Where our own nginx can reach the API from (Docker networks). Not ipaddress.is_private, which also covers
# documentation and other reserved ranges.
PROXY_NETWORKS = [ipaddress.ip_network(n) for n in
                  ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "::1/128", "fc00::/7")]


def normalise(entries: list[str]) -> list[str]:
    """'1.2.3.4', ' 10.0.0.0/24 ', '2001:db8::/48' -> canonical networks. Raises ValueError with a readable message."""
    out: list[str] = []
    for raw in entries:
        text = raw.strip()
        if not text:
            continue
        try:
            net = ipaddress.ip_network(text, strict=False)
        except ValueError:
            raise ValueError(f"{text} is not an IP address or range, like 203.0.113.7 or 203.0.113.0/24.") from None
        if net.prefixlen < MIN_PREFIX[net.version]:
            raise ValueError(f"{text} is too wide. Use ranges of /{MIN_PREFIX[net.version]} or narrower "
                             f"for IPv{net.version}.")
        if str(net) not in out:
            out.append(str(net))
    if not out:
        raise ValueError("Add at least one IP address that may use this key.")
    if len(out) > MAX_ENTRIES:
        raise ValueError(f"At most {MAX_ENTRIES} addresses or ranges per key.")
    return out


def allowed(ip: str | None, networks: list[str]) -> bool:
    if not ip:
        return False
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return any(addr in ipaddress.ip_network(n) for n in networks)


def client_ip(request: Request) -> str | None:
    """The caller's address. Our nginx (api.kitomailer.com) resolves it from the proxy chain and passes it as
    X-Real-IP; that header is believed only when the request really came from inside our private network."""
    peer = request.client.host if request.client else None
    try:
        internal = peer is not None and any(ipaddress.ip_address(peer) in n for n in PROXY_NETWORKS)
    except ValueError:
        internal = False
    forwarded = request.headers.get("x-real-ip")
    return forwarded.strip() if internal and forwarded else peer
