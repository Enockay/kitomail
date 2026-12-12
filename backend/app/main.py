"""FastAPI app factory and router registration."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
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
    @app.get("/api/v1/health", tags=["ops"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["ops"])
    @app.get("/api/v1/ready", tags=["ops"])
    async def ready() -> JSONResponse:
        from app.core.rate_limit import get_redis
        checks: dict[str, str] = {}
        try:
            async with async_engine.connect() as conn:
                await conn.execute(text("select 1"))
            checks["database"] = "ok"
        except Exception:  # noqa: BLE001 - report, do not crash
            checks["database"] = "down"
        try:
            await get_redis().ping()
            checks["redis"] = "ok"
        except Exception:  # noqa: BLE001
            checks["redis"] = "down"
        ok = all(v == "ok" for v in checks.values())
        return JSONResponse({"status": "ready" if ok else "not_ready", **checks}, status_code=200 if ok else 503)

    from app.modules.auth.router import router as auth_router
    from app.modules.dns.router import router as dns_router
    from app.modules.domains.router import router as domains_router
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(domains_router, prefix="/api/v1")
    app.include_router(dns_router, prefix="/api/v1")
    from app.modules.mailboxes.router import router as mailboxes_router
    app.include_router(mailboxes_router, prefix="/api/v1")
    from app.modules.aliases.router import router as aliases_router
    app.include_router(aliases_router, prefix="/api/v1")
    from app.modules.support.router import router as support_router
    app.include_router(support_router, prefix="/api/v1")
    from app.modules.setup.router import public_router as setup_public_router
    from app.modules.setup.router import router as setup_router
    app.include_router(setup_router, prefix="/api/v1")
    app.include_router(setup_public_router)
    from app.api.overview import router as overview_router
    from app.modules.audit.router import router as audit_router
    app.include_router(overview_router, prefix="/api/v1")
    app.include_router(audit_router, prefix="/api/v1")
    from app.modules.billing.router import router as billing_router
    app.include_router(billing_router, prefix="/api/v1")
    from app.modules.admin.router import public_router as plans_router
    from app.modules.admin.router import router as admin_router
    app.include_router(admin_router, prefix="/api/v1")
    from app.modules.admin.email_api import router as admin_email_api_router
    app.include_router(admin_email_api_router, prefix="/api/v1")
    app.include_router(plans_router, prefix="/api/v1")
    from app.modules.transactional.public_api import create_public_app
    from app.modules.transactional.router import router as email_api_router
    app.include_router(email_api_router, prefix="/api/v1")
    # The public Email API, documented on its own (https://api.kitomailer.com/v1/openapi.json).
    app.mount("/v1", create_public_app())

    return app


app = create_app()
