"""Register (or update) the mail node new domains are placed on.

Run once per environment after migrations:
    python -m scripts.register_mail_server --name mail1 --kind postfix
Hostname and IP default to MAIL_HOSTNAME and its DNS answer. Running it again updates the row.
"""

import argparse
import ipaddress
import socket

from sqlalchemy import select

from app.config import settings
from app.db.registry import import_all_models
from app.db.session import SyncSessionLocal
from app.modules.engine.models import MailServer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="mail1")
    parser.add_argument("--kind", default=settings.engine_kind, choices=["fake", "postfix"])
    parser.add_argument("--hostname", default=settings.mail_hostname)
    parser.add_argument("--ip", default=None, help="public IPv4; looked up from the hostname when omitted")
    args = parser.parse_args()

    ip = args.ip
    if ip is None:
        try:
            ip = socket.gethostbyname(args.hostname)
        except OSError:
            ip = None
        # Inside Docker the hostname can resolve to the mail container's private address.
        if ip and ipaddress.ip_address(ip).is_private:
            print(f"{args.hostname} resolves to private {ip} here; pass --ip with the public address.")
            ip = None

    import_all_models()
    with SyncSessionLocal.begin() as s:
        server = s.scalar(select(MailServer).where(MailServer.name == args.name))
        if server is None:
            server = MailServer(name=args.name)
            s.add(server)
        server.hostname, server.engine_kind, server.public_ip, server.status = args.hostname, args.kind, ip, "active"
    print(f"mail server {args.name}: {args.kind} at {args.hostname} ({ip or 'IP unknown'})")


if __name__ == "__main__":
    main()
