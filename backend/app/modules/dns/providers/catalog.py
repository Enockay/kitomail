"""Every DNS provider the platform can connect to, described once.

Adding a provider: write an adapter (a DnsProvider subclass) in this package, add a ProviderInfo here, and
register its builder in registry.py. The API, the add-domain wizard and the nameserver detection all read
this catalog, so no other code changes.
"""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class CredentialField:
    key: str
    label: str
    secret: bool = False
    placeholder: str = ""
    help: str | None = None
    min_len: int = 1
    max_len: int = 400


@dataclass(frozen=True)
class ProviderInfo:
    code: str
    name: str
    summary: str
    fields: tuple[CredentialField, ...]
    steps: tuple[str, ...]                      # where to find the credentials, in the provider's own words
    ns_hints: tuple[str, ...] = field(default=())  # nameserver suffixes that suggest this provider
    docs_url: str | None = None


CATALOG: dict[str, ProviderInfo] = {
    "spaceship": ProviderInfo(
        code="spaceship", name="Spaceship",
        summary="We add the records for you and keep them correct.",
        fields=(
            CredentialField("api_key", "API key", placeholder="Paste the API key from Spaceship", min_len=8),
            CredentialField("api_secret", "API secret", secret=True, placeholder="Paste the API secret", min_len=8),
        ),
        steps=("In Spaceship, open API Manager.",
               "Create a key with the DNS records read and write permissions only.",
               "Paste the key and the secret here."),
        ns_hints=("spaceship.net",),
        docs_url="https://www.spaceship.com/application/api-manager/",
    ),
    "cpanel": ProviderInfo(
        code="cpanel", name="cPanel (hosting.com and other hosts)",
        summary="For domains whose DNS is in a cPanel Zone Editor, such as hosting.com, Truehost or HostPinnacle.",
        fields=(
            CredentialField("host", "cPanel address", placeholder="server123.hosting.com",
                            help="The address you open cPanel at, without https:// or :2083.", min_len=4, max_len=253),
            CredentialField("username", "cPanel username", placeholder="yourcpaneluser", min_len=1, max_len=64),
            CredentialField("token", "API token", secret=True, placeholder="Paste the API token",
                            min_len=20, max_len=200),
        ),
        steps=("Sign in to cPanel for the hosting account that holds the domain.",
               "Open Security, then Manage API Tokens, and create a token. Give it a name like KitoMail.",
               "Copy the token straight away (cPanel shows it once), and paste it here with your cPanel "
               "username and the server address."),
        ns_hints=("hosting.com", "a2hosting.com", "truehost.cloud", "truehost.co.ke", "hostpinnacle.co.ke",
                  "hostgator.com", "bluehost.com", "namecheaphosting.com", "web-hosting.com"),
        docs_url="https://docs.cpanel.net/cpanel/security/manage-api-tokens-in-cpanel/",
    ),
}


def get(code: str) -> ProviderInfo | None:
    return CATALOG.get(code)


def guess_from_nameservers(nameservers: list[str]) -> str | None:
    """The catalog provider whose nameserver suffix matches, if any."""
    names = [n.lower().rstrip(".") for n in nameservers]
    for info in CATALOG.values():
        if any(n == h or n.endswith("." + h) for n in names for h in info.ns_hints):
            return info.code
    return None
