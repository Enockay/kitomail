"""Platform admin API under /admin. Every route needs a platform admin (see core.deps.platform_admin)."""

import uuid
from dataclasses import replace

from fastapi import APIRouter, Query, Request, Response

from app.core.deps import DB, PlatformAdmin

from . import schemas as s
from . import service

router = APIRouter(prefix="/admin", tags=["admin"])
public_router = APIRouter(tags=["plans"])


def _on(ctx: PlatformAdmin, request: Request, account_id: uuid.UUID):
    return replace(ctx.actor(request), account_id=account_id)


@router.get("/overview", response_model=s.AdminOverview)
async def overview(ctx: PlatformAdmin, db: DB) -> s.AdminOverview:
    return await service.overview(db)


@router.get("/accounts", response_model=s.AdminAccountList)
async def accounts(ctx: PlatformAdmin, db: DB, q: str | None = Query(None, max_length=120),
                   status: str | None = Query(None, max_length=16),
                   limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)) -> s.AdminAccountList:
    return await service.list_accounts(db, q, status, limit, offset)


@router.get("/accounts/{account_id}", response_model=s.AdminAccountDetail)
async def account(account_id: uuid.UUID, ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.account_detail(db, account_id)


@router.post("/accounts", response_model=s.AdminAccountDetail, status_code=201)
async def create_customer(body: s.CustomerIn, request: Request, ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.create_customer(db, body, ctx.actor(request))


@router.patch("/accounts/{account_id}", response_model=s.AdminAccountDetail)
async def update_customer(account_id: uuid.UUID, body: s.AccountPatch, request: Request, ctx: PlatformAdmin,
                          db: DB) -> s.AdminAccountDetail:
    return await service.update_account(db, account_id, body, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/close", response_model=s.AdminAccountDetail)
async def close(account_id: uuid.UUID, body: s.CloseIn, request: Request, ctx: PlatformAdmin,
                db: DB) -> s.AdminAccountDetail:
    return await service.close_account(db, account_id, body.reason, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/reopen", response_model=s.AdminAccountDetail)
async def reopen(account_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.reopen_account(db, account_id, _on(ctx, request, account_id))


@router.get("/accounts/{account_id}/activity", response_model=list[s.AdminActivity])
async def account_activity(account_id: uuid.UUID, ctx: PlatformAdmin, db: DB,
                           limit: int = Query(200, ge=1, le=500)) -> list[s.AdminActivity]:
    return await service.account_activity(db, account_id, limit)


@router.post("/accounts/{account_id}/notes", response_model=s.AdminAccountDetail)
async def add_note(account_id: uuid.UUID, body: s.NoteIn, request: Request, ctx: PlatformAdmin,
                   db: DB) -> s.AdminAccountDetail:
    return await service.add_note(db, account_id, body.body, _on(ctx, request, account_id))


@router.delete("/accounts/{account_id}/notes/{note_id}", response_model=s.AdminAccountDetail)
async def delete_note(account_id: uuid.UUID, note_id: uuid.UUID, ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.delete_note(db, account_id, note_id)


@router.post("/accounts/{account_id}/members/{user_id}/login-link", status_code=204)
async def login_link(account_id: uuid.UUID, user_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                     db: DB) -> Response:
    await service.send_login_link(db, account_id, user_id, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.post("/accounts/{account_id}/members/{user_id}/sign-out", status_code=204)
async def sign_out(account_id: uuid.UUID, user_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                   db: DB) -> Response:
    await service.sign_out_everywhere(db, account_id, user_id, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.put("/accounts/{account_id}/members/{user_id}/active", response_model=s.AdminAccountDetail)
async def member_active(account_id: uuid.UUID, user_id: uuid.UUID, body: s.ActiveIn, request: Request,
                        ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.set_member_active(db, account_id, user_id, body.active, _on(ctx, request, account_id))


@router.put("/accounts/{account_id}/mailboxes/{mailbox_id}/suspended", response_model=s.AdminAccountDetail)
async def mailbox_suspend(account_id: uuid.UUID, mailbox_id: uuid.UUID, body: s.SuspendedIn, request: Request,
                          ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.mailbox_suspend(db, account_id, mailbox_id, body.suspended, _on(ctx, request, account_id))


@router.delete("/accounts/{account_id}/mailboxes/{mailbox_id}", response_model=s.AdminAccountDetail)
async def mailbox_delete(account_id: uuid.UUID, mailbox_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                         db: DB) -> s.AdminAccountDetail:
    return await service.mailbox_delete(db, account_id, mailbox_id, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/mailboxes/{mailbox_id}/restore", response_model=s.AdminAccountDetail)
async def mailbox_restore(account_id: uuid.UUID, mailbox_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                          db: DB) -> s.AdminAccountDetail:
    return await service.mailbox_restore(db, account_id, mailbox_id, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/mailboxes/{mailbox_id}/password", response_model=s.AdminPasswordOut)
async def mailbox_password(account_id: uuid.UUID, mailbox_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                           db: DB) -> s.AdminPasswordOut:
    return await service.mailbox_password(db, account_id, mailbox_id, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/domains/{domain_id}/retry", response_model=s.AdminAccountDetail)
async def domain_retry(account_id: uuid.UUID, domain_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                       db: DB) -> s.AdminAccountDetail:
    return await service.domain_retry(db, account_id, domain_id, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/domains/{domain_id}/check", status_code=202)
async def domain_check(account_id: uuid.UUID, domain_id: uuid.UUID, request: Request, ctx: PlatformAdmin,
                       db: DB) -> Response:
    await service.domain_check(db, account_id, domain_id, _on(ctx, request, account_id))
    return Response(status_code=202)


@router.post("/accounts/{account_id}/add-time", response_model=s.AdminAccountDetail)
async def add_time(account_id: uuid.UUID, body: s.AddTimeIn, request: Request, ctx: PlatformAdmin,
                   db: DB) -> s.AdminAccountDetail:
    return await service.add_time(db, account_id, body, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/plan", response_model=s.AdminAccountDetail)
async def change_plan(account_id: uuid.UUID, body: s.ChangePlanIn, request: Request, ctx: PlatformAdmin,
                      db: DB) -> s.AdminAccountDetail:
    return await service.change_plan(db, account_id, body.plan_code, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/suspend", response_model=s.AdminAccountDetail)
async def suspend(account_id: uuid.UUID, body: s.SuspendIn, request: Request, ctx: PlatformAdmin,
                  db: DB) -> s.AdminAccountDetail:
    return await service.suspend(db, account_id, body.reason, _on(ctx, request, account_id))


@router.post("/accounts/{account_id}/restore", response_model=s.AdminAccountDetail)
async def restore(account_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> s.AdminAccountDetail:
    return await service.restore(db, account_id, _on(ctx, request, account_id))


@router.get("/plans", response_model=s.PlansOut)
async def plans(ctx: PlatformAdmin, db: DB) -> s.PlansOut:
    return await service.plans(db)


@router.patch("/plans/{code}", response_model=s.PlansOut)
async def update_plan(code: str, body: s.PlanPatch, request: Request, ctx: PlatformAdmin, db: DB) -> s.PlansOut:
    return await service.update_plan(db, code, body, ctx.actor(request))


@router.put("/settings/show-prices", response_model=s.PlansOut)
async def show_prices(body: s.ShowPricesIn, request: Request, ctx: PlatformAdmin, db: DB) -> s.PlansOut:
    return await service.set_show_prices(db, body.show_prices, ctx.actor(request))


@router.get("/payments", response_model=list[s.AdminPayment])
async def payments(ctx: PlatformAdmin, db: DB, status: str | None = Query(None, max_length=16),
                   limit: int = Query(100, ge=1, le=500)) -> list[s.AdminPayment]:
    return await service.payments(db, status, limit)


@router.post("/payments/{reference}/check", status_code=202)
async def recheck(reference: str, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await service.recheck_payment(db, reference, ctx.actor(request))
    return Response(status_code=202)


@router.get("/sending/paused", response_model=list[s.PausedMailbox])
async def paused(ctx: PlatformAdmin, db: DB) -> list[s.PausedMailbox]:
    return await service.paused_mailboxes(db)


@router.post("/sending/{mailbox_id}/resume", status_code=204)
async def resume(mailbox_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await service.resume_mailbox(db, mailbox_id, ctx.actor(request))
    return Response(status_code=204)


@router.get("/sending/api-paused", response_model=list[s.ApiPausedAccount])
async def api_paused(ctx: PlatformAdmin, db: DB) -> list[s.ApiPausedAccount]:
    return await service.api_paused_accounts(db)


@router.post("/sending/api/{account_id}/resume", status_code=204)
async def resume_api(account_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await service.resume_api(db, account_id, _on(ctx, request, account_id))
    return Response(status_code=204)


@router.get("/activity", response_model=list[s.AdminActivity])
async def activity(ctx: PlatformAdmin, db: DB, limit: int = Query(100, ge=1, le=500)) -> list[s.AdminActivity]:
    return await service.activity(db, limit)


@public_router.get("/plans", response_model=s.PublicPlans)
async def public_plans(db: DB) -> s.PublicPlans:
    """Plans for the website. Prices are null until an admin chooses to show them."""
    return await service.public_plans(db)


@router.get("/backups", response_model=s.BackupsOut)
async def backups(ctx: PlatformAdmin, db: DB) -> s.BackupsOut:
    return await service.backups(db)
