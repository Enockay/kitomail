import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from starlette.concurrency import run_in_threadpool

from app.core.deps import DB, AccountContext, CurrentAccount, require_role

from . import inbox, service
from .schemas import (
    InboxFolder,
    InboxMessage,
    InboxPage,
    MailboxCreated,
    MailboxIn,
    MailboxOut,
    MailboxPatch,
    PasswordIn,
    PasswordOut,
    SendingOut,
)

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


# --- Inbox reader: owners and admins read a mailbox's email. Opening an email is recorded in Activity. ---

async def _readable(db, account_id: uuid.UUID, mailbox_id: uuid.UUID):
    from app.core.errors import AppError
    mb = await service.get(db, account_id, mailbox_id)
    if mb.status == "suspended":
        raise AppError("This mailbox is suspended. Unsuspend it to read its email.")
    if mb.status != "active":
        raise AppError("This mailbox is not ready yet.")
    return mb


@router.get("/mailboxes/{mailbox_id}/inbox/folders", response_model=list[InboxFolder])
async def inbox_folders(mailbox_id: uuid.UUID, ctx: Admin, db: DB) -> list[InboxFolder]:
    mb = await _readable(db, ctx.account_id, mailbox_id)
    rows = await run_in_threadpool(inbox.folders, mb.address)
    return [InboxFolder(**r) for r in rows]


@router.get("/mailboxes/{mailbox_id}/inbox/messages", response_model=InboxPage)
async def inbox_messages(mailbox_id: uuid.UUID, ctx: Admin, db: DB,
                         folder: Annotated[str, Query(max_length=200)] = "INBOX",
                         page: Annotated[int, Query(ge=1, le=10_000)] = 1,
                         size: Annotated[int, Query(ge=1, le=100)] = 50,
                         q: Annotated[str | None, Query(max_length=120)] = None) -> InboxPage:
    mb = await _readable(db, ctx.account_id, mailbox_id)
    return InboxPage(**await run_in_threadpool(inbox.messages, mb.address, folder, page, size, q))


@router.get("/mailboxes/{mailbox_id}/inbox/messages/{uid}", response_model=InboxMessage)
async def inbox_message(mailbox_id: uuid.UUID, uid: Annotated[int, Path(ge=1)], request: Request, ctx: Admin, db: DB,
                        folder: Annotated[str, Query(max_length=200)] = "INBOX") -> InboxMessage:
    from app.modules.audit.service import record
    mb = await _readable(db, ctx.account_id, mailbox_id)
    msg = InboxMessage(**await run_in_threadpool(inbox.message, mb.address, folder, uid))
    await record(db, ctx.actor(request), "mailbox.read_email", "mailbox", mb.id,
                 {"address": mb.address, "folder": folder, "uid": uid, "subject": msg.subject[:120]})
    return msg


@router.get("/mailboxes/{mailbox_id}/inbox/messages/{uid}/attachments/{index}")
async def inbox_attachment(mailbox_id: uuid.UUID, uid: Annotated[int, Path(ge=1)],
                           index: Annotated[int, Path(ge=0, le=1000)], request: Request, ctx: Admin, db: DB,
                           folder: Annotated[str, Query(max_length=200)] = "INBOX") -> Response:
    from urllib.parse import quote

    from app.modules.audit.service import record
    mb = await _readable(db, ctx.account_id, mailbox_id)
    filename, ctype, data = await run_in_threadpool(inbox.attachment, mb.address, folder, uid, index)
    await record(db, ctx.actor(request), "mailbox.download_attachment", "mailbox", mb.id,
                 {"address": mb.address, "folder": folder, "uid": uid, "filename": filename[:120]})
    safe = "".join(ch for ch in filename if ch.isascii() and ch.isprintable() and ch not in '"\\') or "attachment"
    return Response(content=data, media_type=ctype if "/" in ctype else "application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename=\"{safe}\"; filename*=UTF-8''{quote(filename)}",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})
