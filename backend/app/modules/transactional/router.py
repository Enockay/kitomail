"""Dashboard side of the Email API: keys, logs and usage for signed-in owners and admins."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select

from app.core.deps import DB, AccountContext, CurrentAccount, require_role
from app.core.errors import NotFound
from app.modules.accounts.models import Account
from app.modules.billing.service import account_plan

from . import service
from .schemas import ApiKeyCreated, ApiKeyIn, ApiKeyOut, ApiKeyPatch, EmailList, EmailOut, Usage

router = APIRouter(tags=["email-api"])
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]


@router.get("/api-keys", response_model=list[ApiKeyOut])
async def list_keys(ctx: Admin, db: DB) -> list[ApiKeyOut]:
    return [ApiKeyOut.model_validate(k) for k in await service.list_keys(db, ctx.account_id)]


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
async def create_key(body: ApiKeyIn, request: Request, ctx: Admin, db: DB) -> ApiKeyCreated:
    await service.confirm_password(ctx.user, body.password)
    key, raw = await service.create_key(db, ctx.account_id, body.name, body.domain_id, body.allowed_ips,
                                        ctx.actor(request))
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), key=raw)


@router.patch("/api-keys/{key_id}", response_model=ApiKeyOut)
async def update_key(key_id: uuid.UUID, body: ApiKeyPatch, request: Request, ctx: Admin, db: DB) -> ApiKeyOut:
    if body.allowed_ips is not None:
        await service.confirm_password(ctx.user, body.password)
    return ApiKeyOut.model_validate(await service.update_key(db, ctx.account_id, key_id, body.name, body.allowed_ips,
                                                             ctx.actor(request)))


@router.delete("/api-keys/{key_id}", response_model=ApiKeyOut)
async def revoke_key(key_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> ApiKeyOut:
    return ApiKeyOut.model_validate(await service.revoke_key(db, ctx.account_id, key_id, ctx.actor(request)))


@router.get("/api-emails", response_model=EmailList)
async def list_emails(ctx: CurrentAccount, db: DB, status: str | None = None,
                      q: Annotated[str | None, Query(max_length=120)] = None,
                      limit: Annotated[int, Query(ge=1, le=100)] = 50,
                      offset: Annotated[int, Query(ge=0)] = 0) -> EmailList:
    rows, total = await service.list_messages(db, ctx.account_id, status, q, limit, offset)
    return EmailList(items=[EmailOut.model_validate(m) for m in rows], total=total)


@router.get("/api-emails/{message_id}", response_model=EmailOut)
async def get_email(message_id: uuid.UUID, ctx: CurrentAccount, db: DB) -> EmailOut:
    return EmailOut.model_validate(await service.get_message(db, ctx.account_id, message_id))


@router.get("/api-usage", response_model=Usage)
async def get_usage(ctx: CurrentAccount, db: DB) -> Usage:
    account = await db.scalar(select(Account).where(Account.id == ctx.account_id))
    if account is None:
        raise NotFound("Account not found.")
    plan = await account_plan(db, ctx.account_id)
    return Usage(**await service.usage(db, account, plan))
