"""Pure functions: mailbox settings, device detection, and rendered config files (sections 13.1, 13.4)."""

import re
import uuid
from dataclasses import asdict, dataclass

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

_env = Environment(loader=PackageLoader("app.modules.setup", "templates"),
                   autoescape=select_autoescape(enabled_extensions=("j2",), default=True),
                   undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)


@dataclass(frozen=True)
class ServerSetting:
    hostname: str
    port: int
    security: str          # "SSL/TLS" or "STARTTLS"


@dataclass(frozen=True)
class MailSettings:
    address: str
    display_name: str | None
    account_type: str
    username: str
    incoming: ServerSetting
    outgoing: ServerSetting
    outgoing_alternative: ServerSetting
    outgoing_auth: str

    def to_dict(self) -> dict:
        return asdict(self)


def build_settings(address: str, display_name: str | None, mail_host: str) -> MailSettings:
    return MailSettings(
        address=address, display_name=display_name, account_type="IMAP", username=address,
        incoming=ServerSetting(mail_host, 993, "SSL/TLS"),
        outgoing=ServerSetting(mail_host, 465, "SSL/TLS"),
        outgoing_alternative=ServerSetting(mail_host, 587, "STARTTLS"),
        outgoing_auth="Required, same username and password",
    )


def detect_platform(user_agent: str | None) -> str:
    ua = (user_agent or "").lower()
    if re.search(r"iphone|ipad|ipod", ua):
        return "ios"
    if "android" in ua:
        return "android"
    if "macintosh" in ua or "mac os x" in ua:
        # iPadOS reports itself as a Mac; the page offers both tabs anyway.
        return "macos"
    if "windows" in ua:
        return "windows"
    if "linux" in ua or "x11" in ua:
        return "linux"
    return "other"


def render_autoconfig(domain: str, mail_host: str, brand: str) -> str:
    return _env.get_template("autoconfig.xml.j2").render(domain=domain, mail_host=mail_host, brand=brand)


def render_autodiscover(address: str, mail_host: str) -> str:
    return _env.get_template("autodiscover.xml.j2").render(address=address, mail_host=mail_host)


def render_mobileconfig(address: str, display_name: str | None, mailbox_id: uuid.UUID, mail_host: str,
                        brand: str) -> str:
    # Stable UUIDs per mailbox so reinstalling replaces the profile instead of adding a second one.
    profile_uuid = uuid.uuid5(uuid.NAMESPACE_URL, f"kitomail:profile:{mailbox_id}")
    account_uuid = uuid.uuid5(uuid.NAMESPACE_URL, f"kitomail:account:{mailbox_id}")
    return _env.get_template("mobileconfig.j2").render(
        address=address, display_name=display_name or address, mailbox_id=mailbox_id, mail_host=mail_host,
        brand=brand, profile_uuid=str(profile_uuid).upper(), account_uuid=str(account_uuid).upper())


_EMAIL_TAG = re.compile(
    r"<EMailAddress>\s*([A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,63})\s*</EMailAddress>",
    re.IGNORECASE)


def parse_autodiscover_request(body: bytes) -> str | None:
    """Outlook posts a small XML request. Extract the address with a bounded regex instead of an XML
    parser, so entity tricks in an unauthenticated request cannot do anything."""
    if len(body) > 10_000:
        return None
    m = _EMAIL_TAG.search(body.decode("utf-8", errors="ignore"))
    return m.group(1).lower() if m else None
