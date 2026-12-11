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
from .schemas import (
    ApiKeyCreated,
    ApiKeyIn,
    ApiKeyOut,
    ApiKeyPatch,
    EmailDetail,
    EmailList,
    EmailOut,
    EventOut,
    SuppressionIn,
    SuppressionList,
    SuppressionOut,
    TemplateIn,
    TemplateOut,
    TemplatePatch,
    TemplatePreview,
    TemplatePreviewIn,
    Usage,
    WebhookCreated,
    WebhookIn,
    WebhookOut,
    WebhookPatch,
    WebhookTest,
)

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


@router.get("/api-emails/{message_id}", response_model=EmailDetail)
async def get_email(message_id: uuid.UUID, ctx: CurrentAccount, db: DB) -> EmailDetail:
    return await email_detail(db, ctx.account_id, message_id)


@router.post("/api-emails/{message_id}/cancel", response_model=EmailOut)
async def cancel_email(message_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> EmailOut:
    return EmailOut.model_validate(await service.cancel(db, ctx.account_id, message_id, ctx.actor(request)))


async def email_detail(db: DB, account_id: uuid.UUID, message_id: uuid.UUID) -> EmailDetail:
    m = await service.get_message(db, account_id, message_id)
    events = await service.message_events(db, account_id, m.id)
    return EmailDetail(**EmailOut.model_validate(m).model_dump(),
                       events=[EventOut.model_validate(e) for e in events])


@router.get("/api-usage", response_model=Usage)
async def get_usage(ctx: CurrentAccount, db: DB) -> Usage:
    account = await db.scalar(select(Account).where(Account.id == ctx.account_id))
    if account is None:
        raise NotFound("Account not found.")
    plan = await account_plan(db, ctx.account_id)
    return Usage(**await service.usage(db, account, plan))


# ---- Suppression list ----------------------------------------------------------------------------------

@router.get("/api-suppressions", response_model=SuppressionList)
async def list_suppressions(ctx: CurrentAccount, db: DB, q: Annotated[str | None, Query(max_length=120)] = None,
                            reason: str | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 50,
                            offset: Annotated[int, Query(ge=0)] = 0) -> SuppressionList:
    rows, total = await service.list_suppressions(db, ctx.account_id, q, reason, limit, offset)
    return SuppressionList(items=[SuppressionOut.model_validate(r) for r in rows], total=total)


@router.post("/api-suppressions", response_model=SuppressionOut, status_code=status.HTTP_201_CREATED)
async def add_suppression(body: SuppressionIn, request: Request, ctx: Admin, db: DB) -> SuppressionOut:
    return SuppressionOut.model_validate(await service.add_suppression(db, ctx.account_id, body.email,
                                                                       ctx.actor(request)))


@router.delete("/api-suppressions/{email}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_suppression(email: str, request: Request, ctx: Admin, db: DB) -> None:
    await service.remove_suppression(db, ctx.account_id, email, ctx.actor(request))


# ---- Webhooks ------------------------------------------------------------------------------------------

@router.get("/api-webhooks", response_model=list[WebhookOut])
async def list_webhooks(ctx: Admin, db: DB) -> list[WebhookOut]:
    return [WebhookOut.model_validate(h) for h in await service.list_webhooks(db, ctx.account_id)]


@router.post("/api-webhooks", response_model=WebhookCreated, status_code=status.HTTP_201_CREATED)
async def create_webhook(body: WebhookIn, request: Request, ctx: Admin, db: DB) -> WebhookCreated:
    # Webhooks carry recipients and subjects to the URL: as sensitive as a key.
    await service.confirm_password(ctx.user, body.password)
    hook = await service.create_webhook(db, ctx.account_id, body.url, body.events, ctx.actor(request))
    return WebhookCreated(**WebhookOut.model_validate(hook).model_dump(), secret=hook.secret)


@router.patch("/api-webhooks/{hook_id}", response_model=WebhookOut)
async def update_webhook(hook_id: uuid.UUID, body: WebhookPatch, request: Request, ctx: Admin,
                         db: DB) -> WebhookOut:
    if body.url is not None:
        await service.confirm_password(ctx.user, body.password)
    return WebhookOut.model_validate(await service.update_webhook(
        db, ctx.account_id, hook_id, body.url, body.events, body.active, ctx.actor(request)))


@router.delete("/api-webhooks/{hook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(hook_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> None:
    await service.delete_webhook(db, ctx.account_id, hook_id, ctx.actor(request))


@router.post("/api-webhooks/{hook_id}/test", response_model=WebhookTest)
async def test_webhook(hook_id: uuid.UUID, ctx: Admin, db: DB) -> WebhookTest:
    code, error = await service.test_webhook(db, ctx.account_id, hook_id)
    return WebhookTest(ok=error is None, status=code, error=error)


# ---- Templates -----------------------------------------------------------------------------------------

@router.get("/api-templates", response_model=list[TemplateOut])
async def list_templates(ctx: CurrentAccount, db: DB) -> list[TemplateOut]:
    return [service.template_out(t) for t in await service.list_templates(db, ctx.account_id)]


@router.post("/api-templates", response_model=TemplateOut, status_code=status.HTTP_201_CREATED)
async def create_template(body: TemplateIn, request: Request, ctx: Admin, db: DB) -> TemplateOut:
    return service.template_out(await service.create_template(db, ctx.account_id, body, ctx.actor(request)))


@router.patch("/api-templates/{template_id}", response_model=TemplateOut)
async def update_template(template_id: uuid.UUID, body: TemplatePatch, request: Request, ctx: Admin,
                          db: DB) -> TemplateOut:
    return service.template_out(await service.update_template(db, ctx.account_id, str(template_id), body,
                                                              ctx.actor(request)))


@router.delete("/api-templates/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(template_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> None:
    await service.delete_template(db, ctx.account_id, str(template_id), ctx.actor(request))


@router.post("/api-templates/preview", response_model=TemplatePreview)
async def preview_template(body: TemplatePreviewIn, _: CurrentAccount) -> TemplatePreview:
    return service.preview(body)
