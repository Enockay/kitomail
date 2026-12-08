import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status

from app.core.deps import DB, AccountContext, CurrentAccount, require_role

from . import service
from .schemas import DomainIn, DomainOut

router = APIRouter(tags=["domains"])
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]


def _out(d) -> DomainOut:
    return DomainOut.model_validate(d, from_attributes=True)


@router.get("/domains", response_model=list[DomainOut])
async def list_domains(ctx: CurrentAccount, db: DB) -> list[DomainOut]:
    return [_out(d) for d in await service.list_domains(db, ctx.account_id)]


@router.post("/domains", response_model=DomainOut, status_code=status.HTTP_201_CREATED)
async def add_domain(body: DomainIn, request: Request, ctx: Admin, db: DB) -> DomainOut:
    return _out(await service.add_domain(db, ctx.account_id, ctx.user, body, ctx.actor(request)))


@router.get("/domains/{domain_id}", response_model=DomainOut)
async def get_domain(domain_id: uuid.UUID, ctx: CurrentAccount, db: DB) -> DomainOut:
    return _out(await service.get_domain(db, ctx.account_id, domain_id))


@router.post("/domains/{domain_id}/retry", response_model=DomainOut)
async def retry_domain(domain_id: uuid.UUID, ctx: Admin, db: DB) -> DomainOut:
    return _out(await service.retry(db, ctx.account_id, domain_id))
