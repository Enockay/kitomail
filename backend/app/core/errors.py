"""One error shape for the whole API: {code, message, details} (section 14)."""

import json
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


def _json_hint(raw: str, pos: int, problem: str) -> str:
    """A plain-words guess at the usual mistakes, from the character where parsing stopped."""
    if any(q in raw for q in "“”‘’"):
        return ("The body has curly quotes (“ ”), usually from a word processor or chat app. "
                "Use straight double quotes (\").")
    here = raw[pos:pos + 1]
    before = raw[:pos].rstrip()
    if here == "'" or (problem.startswith("Expecting property name") and raw[pos:].lstrip().startswith("'")):
        return "JSON needs double quotes (\") around names and text, not single quotes (')."
    if here in "}]" and before.endswith(","):
        return "Remove the comma before this closing bracket: JSON does not allow a trailing comma."
    if problem.startswith("Expecting value") and here and here not in "\"[{-0123456789tfn":
        return 'Text values must be in double quotes, for example "from": "Shop <orders@yourdomain.com>".'
    if problem.startswith("Expecting ',' delimiter"):
        return "A comma is missing between two items, or a text value has an unescaped double quote inside it."
    if problem.startswith("Unterminated string"):
        return "A text value is missing its closing double quote."
    if problem.startswith("Invalid control character"):
        return "A text value has a raw line break or tab in it. Write it as \\n or \\t."
    if problem.startswith("Expecting value") and not raw.strip():
        return "The request body is empty. Send the email as JSON."
    return "Check the JSON near that point."


def describe_json_error(raw: bytes) -> tuple[str, dict[str, Any]] | None:
    """Turn a JSON syntax error into a message saying where it is and how to fix it; None if the body parses."""
    text = raw.decode("utf-8", errors="replace")
    try:
        json.loads(text)
        return None
    except json.JSONDecodeError as e:
        line_text = text.splitlines()[e.lineno - 1] if text.splitlines() else ""
        hint = _json_hint(text, e.pos, e.msg)
        message = f"The request body is not valid JSON: {e.msg.lower()} at line {e.lineno}, column {e.colno}. {hint}"
        return message, {"line": e.lineno, "column": e.colno, "near": line_text.strip()[:200],
                         "problem": e.msg, "hint": hint}


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, exc.details), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        if any(e.get("type") == "json_invalid" for e in exc.errors()):
            described = describe_json_error(await request.body())
            if described:
                message, details = described
                return JSONResponse(_body("invalid_json", message, details), status_code=400)
        # errors() can hold the raised exception under "ctx", which is not JSON: keep only plain fields.
        errors = [{"field": ".".join(str(p) for p in e.get("loc", ()) if p != "body"),
                   "message": str(e.get("msg", "")).removeprefix("Value error, "),
                   "type": e.get("type", "")} for e in exc.errors()]
        message = errors[0]["message"] if len(errors) == 1 else "Some fields are not valid."
        return JSONResponse(_body("validation_error", message or "Some fields are not valid.",
                                  {"errors": errors}), status_code=422)
