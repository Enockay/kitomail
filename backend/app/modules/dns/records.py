"""Build the desired DNS records for a customer domain (section 11.1 and 11.2)."""

from dataclasses import dataclass

from .providers.base import DnsRecordData


@dataclass(frozen=True)
class PlatformDns:
    domain: str          # P, e.g. kitomail.com
    mail_hostname: str   # mail.P


@dataclass(frozen=True)
class DesiredRecord:
    purpose: str
    record: DnsRecordData


def build_desired(*, verification_token: str, dkim_selector: str, dkim_public_txt: str,
                  platform: PlatformDns, relay_records: list[DesiredRecord] | None = None,
                  spf_extra_includes: tuple[str, ...] = ()) -> list[DesiredRecord]:
    P = platform.domain
    mail = platform.mail_hostname
    spf = " ".join(["v=spf1", f"include:_spf.{P}", *(f"include:{i}" for i in spf_extra_includes), "~all"])
    recs = [
        DesiredRecord("verify", DnsRecordData("TXT", "_kitomail", f"kitomail-verify={verification_token}", 300)),
        DesiredRecord("mx", DnsRecordData("MX", "@", mail, 3600, priority=10)),
        DesiredRecord("spf", DnsRecordData("TXT", "@", spf)),
        DesiredRecord("dkim", DnsRecordData("TXT", f"{dkim_selector}._domainkey", dkim_public_txt)),
        DesiredRecord("dmarc", DnsRecordData("TXT", "_dmarc", f"v=DMARC1; p=none; rua=mailto:dmarc@{P}; fo=1")),
        DesiredRecord("autoconfig", DnsRecordData("CNAME", "autoconfig", f"autoconfig.{P}")),
        DesiredRecord("autodiscover", DnsRecordData("CNAME", "autodiscover", f"autodiscover.{P}")),
        DesiredRecord("srv_imaps", DnsRecordData("SRV", "_imaps._tcp", mail, priority=0, weight=1, port=993)),
        DesiredRecord("srv_submission",
                      DnsRecordData("SRV", "_submissions._tcp", mail, priority=0, weight=1, port=465)),
    ]
    return recs + list(relay_records or [])
