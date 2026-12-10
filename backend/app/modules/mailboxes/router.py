import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, status

from app.core.deps import DB, AccountContext, CurrentAccount, require_role

from . import service
from .schemas import MailboxCreated, MailboxIn, MailboxOut, MailboxPatch, PasswordIn, PasswordOut, SendingOut

router = APIRouter(tags=["mailboxes"])
Admin = Annotated[AccountContext, Depends(require_role("owner", "admin"))]


def _out(mb) -> MailboxOut:
    return MailboxOut.model_validate(mb, from_attributes=True)


@router.get("/mailboxes", response_model=list[MailboxOut])
async def list_mailboxes(ctx: CurrentAccount, db: DB, domain_id: uuid.UUID | None = None,
                         q: Annotated[str | None, Query(max_length=120)] = None,
                         after: str | None = None, limit: Annotated[int, Query(ge=1, le=200)] = 50,
                         include_deleted: bool = False) -> list[MailboxOut]:
    rows = await service.list_mailboxes(db, ctx.account_id, domain_id, q, after, limit, include_deleted)
    return [_out(m) for m in rows]


@router.post("/mailboxes", response_model=MailboxCreated, status_code=status.HTTP_201_CREATED)
async def create_mailbox(body: MailboxIn, request: Request, ctx: Admin, db: DB) -> MailboxCreated:
    mb, generated = await service.request_mailbox(db, ctx.account_id, body, ctx.actor(request))
    return MailboxCreated(**_out(mb).model_dump(), generated_password=generated)


@router.get("/mailboxes/{mailbox_id}", response_model=MailboxOut)
async def get_mailbox(mailbox_id: uuid.UUID, ctx: CurrentAccount, db: DB) -> MailboxOut:
    return _out(await service.get(db, ctx.account_id, mailbox_id, include_deleted=True))


@router.patch("/mailboxes/{mailbox_id}", response_model=MailboxOut)
async def update_mailbox(mailbox_id: uuid.UUID, body: MailboxPatch, request: Request, ctx: Admin,
                         db: DB) -> MailboxOut:
    return _out(await service.update(db, ctx.account_id, mailbox_id, body, ctx.actor(request)))


@router.post("/mailboxes/{mailbox_id}/password", response_model=PasswordOut)
async def set_password(mailbox_id: uuid.UUID, body: PasswordIn, request: Request, ctx: Admin,
                       db: DB) -> PasswordOut:
    generated = await service.reset_password(db, ctx.account_id, mailbox_id, body.password, ctx.actor(request))
    return PasswordOut(generated_password=generated)


@router.delete("/mailboxes/{mailbox_id}", response_model=MailboxOut)
async def delete_mailbox(mailbox_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> MailboxOut:
    return _out(await service.delete(db, ctx.account_id, mailbox_id, ctx.actor(request)))


@router.post("/mailboxes/{mailbox_id}/restore", response_model=MailboxOut)
async def restore_mailbox(mailbox_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> MailboxOut:
    return _out(await service.restore(db, ctx.account_id, mailbox_id, ctx.actor(request)))


@router.get("/mailboxes/{mailbox_id}/sending", response_model=SendingOut)
async def get_sending(mailbox_id: uuid.UUID, ctx: CurrentAccount, db: DB) -> SendingOut:
    from app.modules.abuse import service as abuse
    return await abuse.sending(db, ctx.account_id, mailbox_id)


@router.post("/mailboxes/{mailbox_id}/sending/resume", response_model=SendingOut)
async def resume_sending(mailbox_id: uuid.UUID, request: Request, ctx: Admin, db: DB) -> SendingOut:
    from app.modules.abuse import service as abuse
    return await abuse.resume(db, ctx.account_id, mailbox_id, ctx.actor(request))
