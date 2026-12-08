import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError

from .models import MailServer


async def pick_server(db: AsyncSession) -> uuid.UUID:
    """Placement for new domains. One node for now; later choose by capacity."""
    server_id = await db.scalar(select(MailServer.id).where(MailServer.status == "active")
                                .order_by(MailServer.created_at).limit(1))
    if server_id is None:
        raise AppError("No mail server is available. Ask the platform admin to add one.")
    return server_id
