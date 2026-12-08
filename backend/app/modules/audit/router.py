import uuid
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select

from app.core.deps import DB, AccountContext, require_role

from .models import AuditLog

router = APIRouter(tags=["audit"])


class AuditOut(BaseModel):
    id: int
    actor_type: str
    actor_id: uuid.UUID | None
    action: str
    target_type: str | None
    target_id: uuid.UUID | None
    meta: dict[str, Any]
    created_at: datetime


@router.get("/audit", response_model=list[AuditOut])
async def list_audit(ctx: Annotated[AccountContext, Depends(require_role("owner", "admin"))], db: DB,
                     limit: Annotated[int, Query(ge=1, le=200)] = 50,
                     before: Annotated[int | None, Query(description="Cursor: the last id you saw")] = None
                     ) -> list[AuditOut]:
    q = select(AuditLog).where(AuditLog.account_id == ctx.account_id)
    if before:
        q = q.where(AuditLog.id < before)
    rows = await db.scalars(q.order_by(AuditLog.id.desc()).limit(limit))
    return [AuditOut.model_validate(r, from_attributes=True) for r in rows]
