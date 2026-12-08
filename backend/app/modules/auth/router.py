from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response, status

from app.config import settings
from app.core.deps import DB, CurrentUser
from app.core.rate_limit import hit
from app.modules.accounts import service as accounts

from . import service
from .schemas import AccountBrief, ForgotPasswordIn, LoginIn, MeOut, RegisterIn, ResetPasswordIn, TokenIn, TokenOut

router = APIRouter(tags=["auth"])

REFRESH_COOKIE = "km_refresh"
REFRESH_PATH = "/api/v1/auth"


def _client(request: Request) -> service.ClientInfo:
    return service.ClientInfo(request.client.host if request.client else None,
                              request.headers.get("user-agent"))


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _respond(response: Response, s: service.Session) -> TokenOut:
    response.set_cookie(REFRESH_COOKIE, s.refresh_token, httponly=True, secure=settings.is_prod,
                        samesite="strict", path=REFRESH_PATH,
                        max_age=settings.refresh_token_days * 86400)
    return TokenOut(access_token=s.access_token, expires_in=settings.access_token_minutes * 60,
                    account_id=s.account_id)


@router.post("/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterIn, request: Request, response: Response, db: DB) -> TokenOut:
    await hit(f"register:{_ip(request)}", limit=10, window_seconds=3600)
    return _respond(response, await service.register(db, body, _client(request)))


@router.post("/auth/login", response_model=TokenOut)
async def login(body: LoginIn, request: Request, response: Response, db: DB) -> TokenOut:
    await hit(f"login:ip:{_ip(request)}", limit=30, window_seconds=900)
    await hit(f"login:email:{body.email.lower()}", limit=10, window_seconds=900)
    return _respond(response, await service.login(db, body.email, body.password, _client(request)))


@router.post("/auth/refresh", response_model=TokenOut)
async def refresh(request: Request, response: Response, db: DB,
                  km_refresh: Annotated[str | None, Cookie()] = None) -> TokenOut:
    return _respond(response, await service.refresh(db, km_refresh, _client(request)))


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, db: DB, km_refresh: Annotated[str | None, Cookie()] = None) -> None:
    await service.logout(db, km_refresh)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH)


@router.post("/auth/verify-email", status_code=status.HTTP_204_NO_CONTENT)
async def verify_email(body: TokenIn, db: DB) -> None:
    await service.verify_email(db, body.token)


@router.post("/auth/resend-verification", status_code=status.HTTP_204_NO_CONTENT)
async def resend_verification(user: CurrentUser, db: DB) -> None:
    await hit(f"resend:{user.id}", limit=3, window_seconds=3600)
    await service.resend_verification(db, user)


@router.post("/auth/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
async def forgot_password(body: ForgotPasswordIn, request: Request, db: DB) -> None:
    await hit(f"forgot:{_ip(request)}", limit=5, window_seconds=3600)
    await service.request_reset(db, body.email)


@router.post("/auth/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(body: ResetPasswordIn, request: Request, db: DB) -> None:
    await service.reset_password(db, body.token, body.password, _client(request))


@router.get("/me", response_model=MeOut)
async def me(user: CurrentUser, db: DB) -> MeOut:
    rows = await accounts.list_memberships(db, user.id)
    return MeOut(id=user.id, email=user.email, full_name=user.full_name,
                 email_verified=user.email_verified_at is not None,
                 is_platform_admin=user.is_platform_admin, totp_enabled=user.totp_enabled,
                 created_at=user.created_at,
                 accounts=[AccountBrief(id=a.id, name=a.name, slug=a.slug, role=r, status=a.status)
                           for a, r in rows])
