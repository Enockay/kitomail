"""Async engine for the API (asyncpg, kito_app role), sync engine for workers (psycopg, kito_worker role)."""

import uuid
from collections.abc import AsyncIterator

from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

async_engine = create_async_engine(settings.database_url, pool_size=5, max_overflow=5,
                                   pool_pre_ping=True, pool_recycle=1800)
AsyncSessionLocal = async_sessionmaker(async_engine, expire_on_commit=False)

sync_engine = create_engine(settings.database_url_sync, pool_size=4, max_overflow=4,
                            pool_pre_ping=True, pool_recycle=1800)
SyncSessionLocal = sessionmaker(sync_engine, expire_on_commit=False)


async def get_db() -> AsyncIterator[AsyncSession]:
    """One transaction per request. Commits on success, rolls back on any error.
    Services never commit; this dependency does (section 9.5)."""
    async with AsyncSessionLocal() as session:
        async with session.begin():
            yield session


async def set_tenant(session: AsyncSession, account_id: uuid.UUID) -> None:
    """Scope the current transaction to one account so row level security applies."""
    await session.execute(text("select set_config('app.account_id', :a, true)"), {"a": str(account_id)})


def set_tenant_sync(session: Session, account_id: uuid.UUID) -> None:
    session.execute(text("select set_config('app.account_id', :a, true)"), {"a": str(account_id)})
