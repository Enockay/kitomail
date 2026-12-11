import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.deps import DB, AccountContext, CurrentAccount, require_role

from . import service
from .schemas import AliasIn, AliasOut, AliasPatch

router = APIRouter(tags=["aliases"])
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]


@router.get("/aliases", response_model=list[AliasOut])
async def list_aliases(ctx: CurrentAccount, db: DB, domain_id: uuid.UUID | None = None,
                       q: Annotated[str | None, Query(max_length=120)] = None) -> list[AliasOut]:
    return [AliasOut.model_validate(a) for a in await service.list_aliases(db, ctx.account_id, domain_id, q)]


@router.post("/aliases", response_model=AliasOut, status_code=status.HTTP_201_CREATED)
async def create_alias(body: AliasIn, request: Request, ctx: Admin, db: DB) -> AliasOut:
    return AliasOut.model_validate(await service.create(db, ctx.account_id, body, ctx.actor(request)))


@router.patch("/aliases/{alias_id}", response_model=AliasOut)
async def update_alias(alias_id: uuid.UUID, body: AliasPatch, request: Request, ctx: Admin, db: DB) -> AliasOut:
    return AliasOut.model_validate(await service.update(db, ctx.account_id, alias_id, body, ctx.actor(request)))


@router.post("/aliases/{alias_id}/retry", response_model=AliasOut)
async def retry_alias(alias_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> AliasOut:
    return AliasOut.model_validate(await service.retry(db, ctx.account_id, alias_id, ctx.actor(request)))


@router.delete("/aliases/{alias_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alias(alias_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> None:
    await service.delete(db, ctx.account_id, alias_id, ctx.actor(request))
