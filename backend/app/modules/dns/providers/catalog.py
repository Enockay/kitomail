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
    steps: tuple[str, ...]                      # where to find the credentials; **text** is shown in bold
    who: str = ""                               # "Choose this if ...": who this option is for
    note: str | None = None                     # one reassuring line under the steps
    ns_hints: tuple[str, ...] = field(default=())  # nameserver suffixes that suggest this provider
    docs_url: str | None = None


CATALOG: dict[str, ProviderInfo] = {
    "spaceship": ProviderInfo(
        code="spaceship", name="Spaceship",
        summary="We add the records for you and keep them correct.",
        who="Your domain was bought at Spaceship and still uses Spaceship's nameservers.",
        fields=(
            CredentialField("api_key", "API key", placeholder="Paste the API key from Spaceship", min_len=8,
                            help="Shown in API Manager after you create the key."),
            CredentialField("api_secret", "API secret", secret=True, placeholder="Paste the API secret", min_len=8,
                            help="Shown only once, right after you create the key."),
        ),
        steps=("Sign in at **spaceship.com** and open **API Manager** (use the Help link below to go straight there).",
               "Click **New API key** and give it a name like KitoMail.",
               "Tick only **DNS records: read** and **DNS records: write**, then save.",
               "Copy the **API key** and the **API secret** and paste them below. The secret is shown only once."),
        note="The key can only change DNS records. It cannot renew, move or delete your domain.",
        ns_hints=("spaceship.net",),
        docs_url="https://www.spaceship.com/application/api-manager/",
    ),
    "cpanel": ProviderInfo(
        code="cpanel", name="cPanel",
        summary="For domains on web hosting with cPanel: hosting.com, Truehost, HostPinnacle, HostGator and others.",
        who="Your domain is with a web hosting company and you manage it in cPanel.",
        fields=(
            CredentialField("host", "cPanel server address", placeholder="server123.hosting.com", min_len=4,
                            max_len=253,
                            help="In cPanel, under General Information: Server Name. Or copy it from the browser's "
                                 "address bar while in cPanel, without https:// and :2083."),
            CredentialField("username", "cPanel username", placeholder="yourcpaneluser", min_len=1, max_len=64,
                            help="In cPanel, under General Information: Current User."),
            CredentialField("token", "API token", secret=True, placeholder="Paste the API token",
                            min_len=20, max_len=200, help="cPanel shows it only once, right after you create it."),
        ),
        steps=("Sign in to your hosting company's website and open **cPanel** for the plan that has this domain.",
               "In cPanel, search for **API Tokens** (it is under **Security**, then **Manage API Tokens**).",
               "Click **Create**, name it **kitomail**, choose **The API Token will not expire**, then **Create**.",
               "Copy the token straight away, it is shown only once. Paste it below with your **cPanel username** "
               "and **server address** (both are in the **General Information** box on the cPanel home page)."),
        note="You do not need to buy anything. cPanel is the control panel that came with your web hosting. "
             "If you cannot find Manage API Tokens, ask your host to turn on API tokens, or add the records yourself.",
        ns_hints=("hosting.com", "a2hosting.com", "truehost.cloud", "truehost.co.ke", "hostpinnacle.co.ke",
                  "hostgator.com", "bluehost.com", "namecheaphosting.com", "web-hosting.com"),
        docs_url="https://docs.cpanel.net/cpanel/security/manage-api-tokens-in-cpanel/",
    ),
}


# Who runs a domain's DNS, from its nameservers: (match, company name). A match ending in "." is a substring
# (for numbered names like ns-12.awsdns-34.com); otherwise the nameserver must equal it or end with "." + it.
# Shown to customers as "Your DNS is at GoDaddy", including companies we cannot connect to yet.
DNS_HOSTS: tuple[tuple[str, str], ...] = (
    ("spaceship.net", "Spaceship"),
    ("domaincontrol.com", "GoDaddy"),
    ("cloudflare.com", "Cloudflare"),
    ("registrar-servers.com", "Namecheap"),
    ("namecheaphosting.com", "Namecheap hosting (cPanel)"),
    ("web-hosting.com", "Namecheap hosting (cPanel)"),
    ("stableserver.net", "hosting.com"),        # hosting.com's own DNS (my.hosting.com), not cPanel: no API
    ("hosting.com", "hosting.com (cPanel)"),
    ("a2hosting.com", "hosting.com (cPanel)"),
    ("truehost.cloud", "Truehost (cPanel)"),
    ("truehost.co.ke", "Truehost (cPanel)"),
    ("hostpinnacle.co.ke", "HostPinnacle (cPanel)"),
    ("hostgator.com", "HostGator (cPanel)"),
    ("bluehost.com", "Bluehost (cPanel)"),
    ("dns-parking.com", "Hostinger"),
    ("hostinger.com", "Hostinger"),
    ("awsdns-", "Amazon Route 53"),
    ("azure-dns.", "Microsoft Azure DNS"),
    ("bdm.microsoftonline.com", "Microsoft 365"),
    ("googledomains.com", "Google Domains (now Squarespace)"),
    ("google.com", "Google Cloud DNS"),
    ("squarespacedns.com", "Squarespace"),
    ("wixdns.net", "Wix"),
    ("vercel-dns.com", "Vercel"),
    ("nsone.net", "NS1 (often Netlify)"),
    ("digitalocean.com", "DigitalOcean"),
    ("linode.com", "Linode (Akamai)"),
    ("hetzner.com", "Hetzner"),
    ("contabo.net", "Contabo"),
    ("ovh.net", "OVHcloud"),
    ("ui-dns.", "IONOS"),
    ("gandi.net", "Gandi"),
    ("porkbun.com", "Porkbun"),
    ("dynadot.com", "Dynadot"),
    ("name.com", "Name.com"),
    ("hover.com", "Hover"),
    ("worldnic.com", "Network Solutions"),
    ("siteground.net", "SiteGround"),
    ("dnsmadeeasy.com", "DNS Made Easy"),
    ("ultradns.", "UltraDNS"),
    ("zoho.com", "Zoho"),
)


def dns_host_name(nameservers: list[str]) -> str | None:
    """The company that runs this domain's DNS, by name, if we know its nameservers."""
    names = [n.lower().rstrip(".") for n in nameservers]
    for match, name in DNS_HOSTS:
        if match.endswith((".", "-")):
            if any(match in n for n in names):
                return name
        elif any(n == match or n.endswith("." + match) for n in names):
            return name
    return None


def get(code: str) -> ProviderInfo | None:
    return CATALOG.get(code)


def guess_from_nameservers(nameservers: list[str]) -> str | None:
    """The catalog provider whose nameserver suffix matches, if any."""
    names = [n.lower().rstrip(".") for n in nameservers]
    for info in CATALOG.values():
        if any(n == h or n.endswith("." + h) for n in names for h in info.ns_hints):
            return info.code
    return None
