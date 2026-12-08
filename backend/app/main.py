"""FastAPI app factory and router registration."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.core.errors import install_handlers
from app.core.logging import configure_logging
from app.db.registry import import_all_models
from app.db.session import async_engine


def create_app() -> FastAPI:
    configure_logging(json_logs=settings.is_prod)
    import_all_models()

    if settings.sentry_dsn:
        import sentry_sdk
        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.env, send_default_pii=False)

    app = FastAPI(title="KitoMail API", version="0.1.0",
                  docs_url=None if settings.is_prod else "/api/docs",
                  openapi_url="/api/v1/openapi.json")
    app.add_middleware(CORSMiddleware, allow_origins=[settings.app_origin], allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    install_handlers(app)

    @app.get("/health", tags=["ops"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["ops"])
    async def ready() -> dict[str, str]:
        async with async_engine.connect() as conn:
            await conn.execute(text("select 1"))
        from app.core.rate_limit import get_redis
        await get_redis().ping()
        return {"status": "ready"}

    from app.modules.auth.router import router as auth_router
    from app.modules.dns.router import router as dns_router
    from app.modules.domains.router import router as domains_router
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(domains_router, prefix="/api/v1")
    app.include_router(dns_router, prefix="/api/v1")
    from app.modules.mailboxes.router import router as mailboxes_router
    app.include_router(mailboxes_router, prefix="/api/v1")

    return app


app = create_app()
