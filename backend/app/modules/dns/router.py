import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.deps import DB, AccountContext, require_role
from app.modules.domains import service as domains

from . import service
from .providers import catalog
from .schemas import (
    ApproveIn,
    ConnectionIn,
    ConnectionOut,
    ConnectionTestIn,
    DetectOut,
    PlanOut,
    ProviderFieldOut,
    ProviderOut,
    RecordOut,
)

router = APIRouter(tags=["dns"])
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]


def _conn_out(c) -> ConnectionOut:
    return ConnectionOut(id=c.id, provider=c.provider, label=c.label, status=c.status,
                         last_verified_at=c.last_verified_at, last_error=c.last_error, created_at=c.created_at)


def _plan_out(p) -> PlanOut:
    return PlanOut(id=p.id, domain_id=p.domain_id, status=p.status, items=p.items,
                   has_destructive=any(i.get("destructive") for i in p.items),
                   has_conflicts=any(i["action"] == "conflict" for i in p.items),
                   created_at=p.created_at, approved_at=p.approved_at, applied_at=p.applied_at, result=p.result)


@router.get("/dns-providers", response_model=list[ProviderOut])
async def providers(ctx: Admin) -> list[ProviderOut]:
    """What can be connected, and which credentials each provider needs."""
    return [ProviderOut(code=p.code, name=p.name, summary=p.summary, steps=list(p.steps),
                        who=p.who, note=p.note, docs_url=p.docs_url,
                        fields=[ProviderFieldOut(key=f.key, label=f.label, secret=f.secret,
                                                 placeholder=f.placeholder, help=f.help) for f in p.fields])
            for p in catalog.CATALOG.values()]


@router.get("/dns-providers/detect", response_model=DetectOut)
async def detect(ctx: Admin, domain: str = Query(min_length=3, max_length=253)) -> DetectOut:
    """Where a domain's DNS is hosted, from its nameservers, to suggest the right connection."""
    from starlette.concurrency import run_in_threadpool

    from .verify import lookup

    name = domain.strip().lower().rstrip(".")
    try:
        ns = sorted(n.rstrip(".").lower() for n in await run_in_threadpool(lookup, name, "NS"))
    except Exception:  # noqa: BLE001  timeouts and odd answers just mean "unknown"
        ns = []
    return DetectOut(nameservers=ns, provider=catalog.guess_from_nameservers(ns), dns_host=catalog.dns_host_name(ns))


@router.get("/dns-connections", response_model=list[ConnectionOut])
async def list_connections(ctx: Admin, db: DB) -> list[ConnectionOut]:
    return [_conn_out(c) for c in await service.list_connections(db, ctx.account_id)]


@router.post("/dns-connections", response_model=ConnectionOut, status_code=status.HTTP_201_CREATED)
async def create_connection(body: ConnectionIn, request: Request, ctx: Admin, db: DB) -> ConnectionOut:
    return _conn_out(await service.connect_provider(db, ctx.account_id, body, ctx.actor(request)))


@router.post("/dns-connections/{conn_id}/test", response_model=ConnectionOut)
async def test_connection(conn_id: uuid.UUID, body: ConnectionTestIn, ctx: Admin, db: DB) -> ConnectionOut:
    return _conn_out(await service.request_connection_test(db, ctx.account_id, conn_id, body.domain))


@router.delete("/dns-connections/{conn_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_connection(conn_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> None:
    await service.delete_connection(db, ctx.account_id, conn_id, ctx.actor(request))


@router.get("/domains/{domain_id}/dns", response_model=list[RecordOut])
async def domain_records(domain_id: uuid.UUID, ctx: Admin, db: DB) -> list[RecordOut]:
    await domains.get_domain(db, ctx.account_id, domain_id)
    return [RecordOut.model_validate(r, from_attributes=True)
            for r in await service.list_records(db, ctx.account_id, domain_id)]


@router.post("/domains/{domain_id}/dns/plan", status_code=status.HTTP_202_ACCEPTED)
async def build_plan(domain_id: uuid.UUID, ctx: Admin, db: DB) -> dict[str, str]:
    await domains.get_domain(db, ctx.account_id, domain_id)
    await service.request_plan(db, domain_id)
    return {"status": "building"}


@router.get("/domains/{domain_id}/dns/plans/latest", response_model=PlanOut | None)
async def latest_plan(domain_id: uuid.UUID, ctx: Admin, db: DB) -> PlanOut | None:
    p = await service.latest_plan(db, ctx.account_id, domain_id)
    return _plan_out(p) if p else None


@router.get("/domains/{domain_id}/dns/plans/{plan_id}", response_model=PlanOut)
async def get_plan(domain_id: uuid.UUID, plan_id: uuid.UUID, ctx: Admin, db: DB) -> PlanOut:
    return _plan_out(await service.get_plan(db, ctx.account_id, domain_id, plan_id))


@router.post("/domains/{domain_id}/dns/plans/{plan_id}/approve", response_model=PlanOut)
async def approve_plan(domain_id: uuid.UUID, plan_id: uuid.UUID, body: ApproveIn, request: Request,
                       ctx: Admin, db: DB) -> PlanOut:
    return _plan_out(await service.approve_plan(db, ctx.account_id, domain_id, plan_id,
                                                body.confirm_destructive, ctx.actor(request)))


@router.post("/domains/{domain_id}/dns/check", status_code=status.HTTP_202_ACCEPTED)
async def check_now(domain_id: uuid.UUID, ctx: Admin, db: DB) -> dict[str, str]:
    await domains.get_domain(db, ctx.account_id, domain_id)
    await service.request_check(db, domain_id)
    return {"status": "checking"}
