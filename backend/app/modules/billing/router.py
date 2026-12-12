"""Billing: plan and payment status, Paystack checkout, and Paystack's webhook."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.core.deps import DB, AccountContext, CurrentAccount, require_role
from app.core.errors import Unauthorized
from app.core.logging import log
from app.modules.accounts.models import Account
from app.modules.outbox.service import publish

from . import events, service
from .paystack import signature_ok
from .schemas import BillingOut, BuyEmailsIn, CheckoutIn, CheckoutOut, PaymentOut

router = APIRouter(tags=["billing"])
Payer = Annotated[AccountContext, Depends(require_role("owner", "billing"))]


@router.get("/billing", response_model=BillingOut)
async def get_billing(ctx: CurrentAccount, db: DB) -> BillingOut:
    return await service.summary(db, ctx.account_id)


@router.post("/billing/checkout", response_model=CheckoutOut)
async def checkout(body: CheckoutIn, request: Request, ctx: Payer, db: DB) -> CheckoutOut:
    account = await db.get(Account, ctx.account_id)
    email = (account.billing_email if account and account.billing_email else None) or ctx.user.email
    reference, url = await service.checkout(db, ctx.account_id, email, body.plan_code, body.months, ctx.actor(request))
    return CheckoutOut(reference=reference, checkout_url=url)


@router.post("/billing/api-emails/checkout", response_model=CheckoutOut)
async def buy_emails(body: BuyEmailsIn, request: Request, ctx: Payer, db: DB) -> CheckoutOut:
    """Pay for more Email API emails: the amount in US dollars decides how many, at the current price."""
    account = await db.get(Account, ctx.account_id)
    email = (account.billing_email if account and account.billing_email else None) or ctx.user.email
    reference, url = await service.buy_emails(db, ctx.account_id, email, body.amount_usd, ctx.actor(request))
    return CheckoutOut(reference=reference, checkout_url=url)


@router.get("/billing/payments/{reference}", response_model=PaymentOut)
async def get_payment(reference: str, ctx: CurrentAccount, db: DB) -> PaymentOut:
    return await service.get_payment(db, ctx.account_id, reference)


@router.post("/billing/payments/{reference}/check", response_model=PaymentOut)
async def check_payment(reference: str, ctx: CurrentAccount, db: DB) -> PaymentOut:
    """The customer is back from Paystack: ask the worker to verify now instead of waiting for the webhook."""
    payment = await service.get_payment(db, ctx.account_id, reference)
    if payment.status == "pending":
        await publish(db, events.PAYMENT_STARTED, "payment", payment.id, {"reference": reference})
    return payment


@router.post("/billing/paystack/webhook", include_in_schema=False)
async def paystack_webhook(request: Request, db: DB) -> JSONResponse:
    body = await request.body()
    if not signature_ok(body, request.headers.get("x-paystack-signature")):
        raise Unauthorized("Bad signature.")
    try:
        event = json.loads(body)
    except ValueError:
        return JSONResponse({"ok": True})
    reference = (event.get("data") or {}).get("reference")
    log.info("paystack.webhook", paystack_event=event.get("event"), reference=reference)
    if event.get("event") == "charge.success" and isinstance(reference, str) and reference.startswith("km_"):
        # The worker verifies with Paystack's API before anything changes; the webhook body is not trusted.
        await publish(db, events.PAYMENT_STARTED, "payment", None, {"reference": reference})
    return JSONResponse({"ok": True})
