"""Three groups of routes:
- /api/v1/mailboxes/{id}/setup...  dashboard users (members and up)
- /api/v1/setup/{token}...         magic link, no login
- /public/... and /internal/...    reached only through Caddy's rewrites for customer hostnames
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.config import settings
from app.core.deps import DB, AccountContext, CurrentAccount, require_role
from app.core.errors import NotFound
from app.core.rate_limit import hit
from app.modules.mailboxes import service as mailboxes

from . import service
from .schemas import LinkCreated, LinkIn, LinkOut, SetupOut
from .settings_builder import (
    detect_platform,
    parse_autodiscover_request,
    render_autoconfig,
    render_autodiscover,
    render_mobileconfig,
)

router = APIRouter(tags=["setup"])
public_router = APIRouter(tags=["public"], include_in_schema=False)
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]

MOBILECONFIG = "application/x-apple-aspen-config"


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _profile(mb) -> Response:
    body = render_mobileconfig(mb.address, mb.display_name, mb.id, settings.mail_hostname, service.BRAND)
    filename = mb.address.replace("@", "_at_") + ".mobileconfig"
    return Response(body, media_type=MOBILECONFIG,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "Cache-Control": "no-store"})


# ---- Dashboard -------------------------------------------------------------------------------

@router.get("/mailboxes/{mailbox_id}/setup", response_model=SetupOut)
async def mailbox_setup(mailbox_id: uuid.UUID, request: Request, ctx: CurrentAccount, db: DB) -> SetupOut:
    mb = await mailboxes.get(db, ctx.account_id, mailbox_id)
    return SetupOut(settings=service.settings_for(mb).to_dict(),
                    detected_platform=detect_platform(request.headers.get("user-agent")))


@router.get("/mailboxes/{mailbox_id}/setup/ios.mobileconfig")
async def mailbox_profile(mailbox_id: uuid.UUID, request: Request, ctx: CurrentAccount, db: DB) -> Response:
    mb = await mailboxes.get(db, ctx.account_id, mailbox_id)
    await service.record_enrollment(db, mb, "profile", request.headers.get("user-agent"))
    return _profile(mb)


@router.get("/mailboxes/{mailbox_id}/setup-links", response_model=list[LinkOut])
async def list_links(mailbox_id: uuid.UUID, ctx: Admin, db: DB) -> list[LinkOut]:
    return [LinkOut.model_validate(x, from_attributes=True)
            for x in await service.list_links(db, ctx.account_id, mailbox_id)]


@router.post("/mailboxes/{mailbox_id}/setup-links", response_model=LinkCreated, status_code=status.HTTP_201_CREATED)
async def create_link(mailbox_id: uuid.UUID, body: LinkIn, request: Request, ctx: Admin, db: DB) -> LinkCreated:
    link, url = await service.create_link(db, ctx.account_id, mailbox_id, body, ctx.actor(request))
    return LinkCreated(**LinkOut.model_validate(link, from_attributes=True).model_dump(), url=url)


@router.delete("/setup-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_link(link_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> None:
    await service.revoke_link(db, ctx.account_id, link_id, ctx.actor(request))


# ---- Magic link (no login) ---------------------------------------------------------------------

@router.get("/setup/{token}", response_model=SetupOut)
async def public_setup(token: str, request: Request, db: DB) -> SetupOut:
    await hit(f"setup:{_ip(request)}", limit=60, window_seconds=600)
    _, mb = await service.resolve_link(db, token)
    ua = request.headers.get("user-agent")
    await service.record_enrollment(db, mb, "manual", ua)
    return SetupOut(settings=service.settings_for(mb).to_dict(), detected_platform=detect_platform(ua))


@router.get("/setup/{token}/ios.mobileconfig")
async def public_profile(token: str, request: Request, db: DB) -> Response:
    await hit(f"setup:{_ip(request)}", limit=60, window_seconds=600)
    _, mb = await service.resolve_link(db, token)
    await service.record_enrollment(db, mb, "profile", request.headers.get("user-agent"))
    return _profile(mb)


# ---- Customer hostnames via Caddy ----------------------------------------------------------------

def _customer_domain(request: Request, prefix: str) -> str | None:
    host = (request.headers.get("host") or "").split(":")[0].lower().rstrip(".")
    return host[len(prefix):] if host.startswith(prefix) else None


@public_router.get("/public/autoconfig/mail/config-v1.1.xml")
@public_router.get("/public/autoconfig/.well-known/autoconfig/mail/config-v1.1.xml")
async def autoconfig(request: Request, db: DB,
                     emailaddress: Annotated[str | None, Query(max_length=254)] = None) -> Response:
    await hit(f"autoconfig:{_ip(request)}", limit=60, window_seconds=600)
    domain = _customer_domain(request, "autoconfig.")
    if emailaddress and "@" in emailaddress:
        domain = domain or emailaddress.rsplit("@", 1)[1].lower()
    if not domain or not await service.domain_is_active(db, domain):
        raise NotFound("Unknown domain.")
    # Per-domain config with %EMAILADDRESS%: answers the same whether or not a mailbox exists.
    return Response(render_autoconfig(domain, settings.mail_hostname, service.BRAND), media_type="application/xml")


@public_router.post("/public/autodiscover/autodiscover/autodiscover.xml")
@public_router.post("/public/autodiscover/Autodiscover/Autodiscover.xml")
async def autodiscover(request: Request, db: DB) -> Response:
    await hit(f"autodiscover:{_ip(request)}", limit=60, window_seconds=600)
    address = parse_autodiscover_request(await request.body())
    host_domain = _customer_domain(request, "autodiscover.")
    if not address or "@" not in address:
        raise NotFound("No email address in the request.")
    domain = address.rsplit("@", 1)[1]
    if (host_domain and host_domain != domain) or not await service.domain_is_active(db, domain):
        raise NotFound("Unknown domain.")
    return Response(render_autodiscover(address, settings.mail_hostname), media_type="application/xml")


TLS_PREFIXES = ("autoconfig.", "autodiscover.", "mta-sts.")


@public_router.get("/internal/tls-ask")
async def tls_ask(db: DB, domain: Annotated[str, Query(max_length=253)]) -> Response:
    """Caddy asks before issuing an on-demand certificate (section 13.5). Only our three
    hostnames of an active customer domain are approved; anything else gets 404."""
    name = domain.lower().rstrip(".")
    prefix = next((p for p in TLS_PREFIXES if name.startswith(p)), None)
    if prefix and await service.domain_is_active(db, name[len(prefix):]):
        return Response(status_code=200)
    return Response(status_code=404)
