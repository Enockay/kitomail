"""Structured JSON logs with secret redaction (section 16, 'Secrets in logs')."""

import logging
from typing import Any

import structlog

SENSITIVE = ("password", "secret", "token", "key", "authorization", "credentials")


def _redact(_: Any, __: str, event: dict[str, Any]) -> dict[str, Any]:
    for k in list(event):
        if any(s in k.lower() for s in SENSITIVE):
            event[k] = "[redacted]"
    return event


def configure_logging(json_logs: bool = True) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    structlog.configure(processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        _redact,
        structlog.processors.JSONRenderer() if json_logs else structlog.dev.ConsoleRenderer(),
    ])


log = structlog.get_logger()
