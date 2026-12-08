"""DNS lookups for verification and drift detection (section 11.5). Uses dnspython."""

import dns.resolver

PUBLIC_RESOLVERS = ["1.1.1.1", "8.8.8.8"]


def lookup(name: str, rtype: str, nameservers: list[str] | None = None) -> list[str]:
    r = dns.resolver.Resolver(configure=nameservers is None)
    if nameservers:
        r.nameservers = nameservers
    r.lifetime = 5
    try:
        answers = r.resolve(name, rtype)
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return []
    if rtype == "TXT":
        # Join multi-string TXT records (long DKIM keys are split into 255 byte chunks).
        return [b"".join(a.strings).decode() for a in answers]
    return [a.to_text() for a in answers]


def authoritative_nameservers(domain: str) -> list[str]:
    ips: list[str] = []
    for ns in lookup(domain, "NS"):
        ips += lookup(ns.rstrip("."), "A")
    return ips
