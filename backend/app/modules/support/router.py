import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request, Response, status

from app.core.deps import DB, CurrentAccount, PlatformAdmin

from . import service
from .schemas import AdminSupportList, SupportIn, SupportOut

router = APIRouter(tags=["support"])


@router.post("/support/requests", response_model=SupportOut, status_code=status.HTTP_201_CREATED)
async def create_request(body: SupportIn, request: Request, ctx: CurrentAccount, db: DB) -> SupportOut:
    req = await service.create(db, ctx.account_id, ctx.user, body, ctx.actor(request))
    return SupportOut(id=req.id, number=req.number, kind=req.kind, topic=req.topic, subject=req.subject,
                      status=req.status, created_at=req.created_at)


@router.get("/admin/support", response_model=AdminSupportList, tags=["admin"])
async def admin_list(ctx: PlatformAdmin, db: DB, status: Literal["open", "closed"] | None = None,
                     kind: Literal["question", "idea"] | None = None,
                     limit: Annotated[int, Query(ge=1, le=500)] = 200) -> AdminSupportList:
    return await service.admin_list(db, status, kind, limit)


@router.post("/admin/support/{request_id}/close", status_code=204, tags=["admin"])
async def close(request_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await service.set_status(db, request_id, "closed", ctx.actor(request))
    return Response(status_code=204)


@router.post("/admin/support/{request_id}/reopen", status_code=204, tags=["admin"])
async def reopen(request_id: uuid.UUID, request: Request, ctx: PlatformAdmin, db: DB) -> Response:
    await service.set_status(db, request_id, "open", ctx.actor(request))
    return Response(status_code=204)


