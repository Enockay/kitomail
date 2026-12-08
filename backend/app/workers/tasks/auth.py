"""Platform emails for auth events. Handlers are idempotent enough: a duplicate run sends a second
valid link, which is harmless."""

import uuid

from app.config import settings
from app.db.session import SyncSessionLocal
from app.modules.auth.models import User
from app.modules.auth.tokens import build_one_time_token
from app.modules.notifications.email import send_email
from app.workers.celery_app import celery


def _issue(user_id: str, purpose: str) -> tuple[str, str] | None:
    with SyncSessionLocal.begin() as s:
        user = s.get(User, uuid.UUID(user_id))
        if user is None or not user.is_active:
            return None
        if purpose == "verify_email" and user.email_verified_at is not None:
            return None
        row, raw = build_one_time_token(user.id, purpose)
        s.add(row)
        return user.email, raw


@celery.task(name="app.workers.tasks.auth.send_verification_email", autoretry_for=(OSError,),
             retry_backoff=30, max_retries=5)
def send_verification_email(payload: dict) -> None:
    issued = _issue(payload["user_id"], "verify_email")
    if issued:
        email, raw = issued
        link = f"{settings.app_origin}/verify-email?token={raw}"
        send_email(email, "Confirm your email",
                   f"Welcome to KitoMail.\n\nConfirm your email address:\n{link}\n\n"
                   "The link works for 48 hours.")


@celery.task(name="app.workers.tasks.auth.send_reset_email", autoretry_for=(OSError,),
             retry_backoff=30, max_retries=5)
def send_reset_email(payload: dict) -> None:
    issued = _issue(payload["user_id"], "reset_password")
    if issued:
        email, raw = issued
        link = f"{settings.app_origin}/reset-password?token={raw}"
        send_email(email, "Reset your password",
                   f"Someone asked to reset your KitoMail password.\n\n{link}\n\n"
                   "The link works for 1 hour. If this was not you, ignore this email.")
