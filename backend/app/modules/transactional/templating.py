"""Email API templates: {{ name }} placeholders filled from the variables sent with each email.

Deliberately small: no loops, conditions or code, so a template can never run anything or read anything it was
not given. Values are HTML-escaped in the html body; the subject and text body take them as they are.

    Hi {{ first_name }},                    required: the email is refused if it is missing
    Hi {{ first_name | there }},            optional: "there" when it is missing or empty
"""

import html as htmlmod
import re

from app.core.errors import AppError

PLACEHOLDER = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]{0,63})\s*(?:\|([^{}]*))?\}\}")
NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,79}$")

Value = str | int | float | bool | None


class MissingVariables(AppError):
    status_code, code = 422, "template_variables_missing"


def required(*texts: str | None) -> list[str]:
    """Variables the texts need that have no fallback, in the order they first appear."""
    out: dict[str, None] = {}
    for t in texts:
        for m in PLACEHOLDER.finditer(t or ""):
            if m.group(2) is None:
                out.setdefault(m.group(1), None)
    return list(out)


def used(*texts: str | None) -> list[str]:
    out: dict[str, None] = {}
    for t in texts:
        for m in PLACEHOLDER.finditer(t or ""):
            out.setdefault(m.group(1), None)
    return list(out)


def _text(v: Value) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def fill(text: str | None, values: dict[str, Value], *, escape: bool, strict: bool = True) -> str | None:
    """Replaces every placeholder. With strict=False a missing required variable is left visible as
    {{ name }} (for previews); otherwise the caller must have checked with missing() first."""
    if text is None:
        return None

    def sub(m: re.Match[str]) -> str:
        name, fallback = m.group(1), m.group(2)
        value = _text(values.get(name))
        if value == "":
            if fallback is not None:
                return fallback.strip()       # written by the template's author: not escaped
            if not strict:
                return m.group(0)
        return htmlmod.escape(value) if escape else value

    return PLACEHOLDER.sub(sub, text)


def missing(values: dict[str, Value], *texts: str | None) -> list[str]:
    return [n for n in required(*texts) if _text(values.get(n)) == ""]


def render(subject: str, html: str | None, text: str | None,
           values: dict[str, Value]) -> tuple[str, str | None, str | None]:
    """Subject, html and text with the variables filled in. Raises MissingVariables when a required one is
    missing or empty."""
    gone = missing(values, subject, html, text)
    if gone:
        raise MissingVariables(f"The template needs these variables: {', '.join(gone)}.", {"missing": gone})
    # Line breaks in a value would let it add headers if it reached the subject unchanged.
    subj = (fill(subject, values, escape=False) or "").replace("\r", " ").replace("\n", " ")
    return subj, fill(html, values, escape=True), fill(text, values, escape=False)
