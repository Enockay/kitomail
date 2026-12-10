"""One error shape for the whole API: {code, message, details} (section 14)."""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFound(AppError):
    status_code, code = 404, "not_found"


class Unauthorized(AppError):
    status_code, code = 401, "unauthorized"


class Forbidden(AppError):
    status_code, code = 403, "forbidden"


class EmailNotVerified(Forbidden):
    code = "email_not_verified"


class Conflict(AppError):
    status_code, code = 409, "conflict"


class LimitExceeded(AppError):
    status_code, code = 402, "plan_limit"


class RateLimited(AppError):
    status_code, code = 429, "rate_limited"


# Provider errors are raised inside workers, never returned to HTTP directly.
class ProviderError(Exception):
    """Permanent provider failure (4xx). Do not retry; surface to the user."""


class ProviderAuthError(ProviderError):
    """Credentials rejected by the provider."""


class ProviderTransientError(Exception):
    """Network or 5xx failure. Celery retries with backoff (section 7.5)."""


def _body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"code": code, "message": message, "details": details or {}}


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # errors() can hold the raised exception under "ctx", which is not JSON: keep only plain fields.
        errors = [{"field": ".".join(str(p) for p in e.get("loc", ()) if p != "body"),
                   "message": str(e.get("msg", "")).removeprefix("Value error, "),
                   "type": e.get("type", "")} for e in exc.errors()]
        message = errors[0]["message"] if len(errors) == 1 else "Some fields are not valid."
        return JSONResponse(_body("validation_error", message or "Some fields are not valid.",
                                  {"errors": errors}), status_code=422)
