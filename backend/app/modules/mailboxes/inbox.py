"""Inbox reader: lets account owners and admins read a mailbox from the dashboard.

The API signs in to Dovecot over IMAPS as "<address>*<master user>" with the master password, so no mailbox
password is needed. Messages are fetched with BODY.PEEK, so reading here never marks mail as read.
Everything here is blocking (imaplib); the routes run it in a thread.
"""

from __future__ import annotations

import base64
import contextlib
import imaplib
import re
import socket
import ssl
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from typing import Any

from app.config import settings
from app.core.errors import AppError, NotFound

TIMEOUT_SECONDS = 20
MAX_HTML_BYTES = 3_000_000           # bigger HTML bodies are cut
MAX_INLINE_IMAGE_BYTES = 1_500_000   # inline (cid:) images up to this size are shown in the reader
MAX_SEARCH_LENGTH = 120

# How folders are shown, by special-use flag or by Dovecot's usual names.
_SPECIAL = {"\\sent": "Sent", "\\drafts": "Drafts", "\\junk": "Junk", "\\trash": "Trash", "\\archive": "Archive"}
_ORDER = ["Inbox", "Sent", "Drafts", "Archive", "Junk", "Trash"]


class InboxUnavailable(AppError):
    status_code, code = 503, "inbox_unavailable"


def enabled() -> bool:
    return bool(settings.imap_master_password)


# --- Connection ---------------------------------------------------------------------------------------------

@dataclass
class _Session:
    conn: imaplib.IMAP4

    def __enter__(self) -> imaplib.IMAP4:
        return self.conn

    def __exit__(self, *exc: object) -> None:
        _logout(self.conn)


def _logout(conn: imaplib.IMAP4) -> None:
    with contextlib.suppress(Exception):   # closing a broken connection
        conn.logout()


class _IMAP(imaplib.IMAP4_SSL):
    """IMAPS that checks the certificate against the mail hostname, so the API can connect over the internal
    Docker network (e.g. kitomail-dovecot) while Dovecot presents the certificate for mail.<platform domain>."""

    def _create_socket(self, timeout: float | None) -> ssl.SSLSocket:  # type: ignore[override]
        sock = socket.create_connection((self.host, self.port), timeout)
        return self.ssl_context.wrap_socket(sock, server_hostname=settings.mail_hostname)


# Fail2ban bans an address after repeated failed IMAP logins, and inside Docker that address is ours. After a
# few failed master logins in a row (a wrong password, say), stop trying for a while so we never get there.
FAILURE_LIMIT = 3
FAILURE_PAUSE_SECONDS = 600
_failures: list[float] = []


def _paused() -> bool:
    now = time.monotonic()
    _failures[:] = [t for t in _failures if now - t < FAILURE_PAUSE_SECONDS]
    return len(_failures) >= FAILURE_LIMIT


def connect(address: str) -> _Session:
    if not enabled():
        raise InboxUnavailable("Reading mailboxes from the dashboard is not turned on yet.")
    if _paused():
        raise InboxUnavailable("Reading email is paused for a few minutes after the mail server refused us. "
                               "If this keeps happening, ask KitoMail support.")
    host = settings.imap_host or settings.mail_hostname
    try:
        conn = _IMAP(host, settings.imap_port, ssl_context=ssl.create_default_context(), timeout=TIMEOUT_SECONDS)
    except (OSError, imaplib.IMAP4.error) as exc:
        raise InboxUnavailable("Could not reach the mail server. Try again in a minute.") from exc
    try:
        conn.login(f"{address}*{settings.imap_master_user}", settings.imap_master_password)
    except imaplib.IMAP4.error as exc:
        _failures.append(time.monotonic())
        _logout(conn)
        raise InboxUnavailable("The mail server would not open this mailbox. If it was just created, wait a "
                               "minute; otherwise ask KitoMail support.") from exc
    _failures.clear()
    return _Session(conn)


def _check(typ: str, data: list[Any], what: str) -> list[Any]:
    if typ != "OK":
        raise InboxUnavailable(f"The mail server could not {what}.")
    return data


# --- Folder names (IMAP "modified UTF-7", RFC 3501 5.1.3) ----------------------------------------------------

def decode_folder(name: str) -> str:
    def repl(m: re.Match[str]) -> str:
        chunk = m.group(1)
        if not chunk:
            return "&"
        b64 = chunk.replace(",", "/")
        b64 += "=" * (-len(b64) % 4)
        return base64.b64decode(b64).decode("utf-16-be", errors="replace")
    return re.sub(r"&([^-]*)-", repl, name)


def quote(name: str) -> str:
    return '"' + name.replace("\\", "\\\\").replace('"', '\\"') + '"'


_LIST_RE = re.compile(r'^\((?P<flags>[^)]*)\) (?P<sep>"[^"]*"|NIL) (?P<name>.+)$')


def parse_list_line(line: bytes) -> tuple[list[str], str] | None:
    m = _LIST_RE.match(line.decode("utf-8", errors="replace"))
    if not m:
        return None
    name = m.group("name")
    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return m.group("flags").lower().split(), name


def folder_label(raw: str, flags: list[str]) -> str:
    if raw.upper() == "INBOX":
        return "Inbox"
    for f in flags:
        if f in _SPECIAL:
            return _SPECIAL[f]
    return decode_folder(raw)


def folders(address: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with connect(address) as c:
        for line in _check(*c.list(), "list the folders"):
            if not isinstance(line, bytes):
                continue
            parsed = parse_list_line(line)
            if not parsed or "\\noselect" in parsed[0] or "\\nonexistent" in parsed[0]:
                continue
            flags, raw = parsed
            typ, st = c.status(quote(raw), "(MESSAGES UNSEEN)")
            total = unseen = 0
            if typ == "OK" and st and isinstance(st[0], bytes):
                m1 = re.search(rb"MESSAGES (\d+)", st[0])
                m2 = re.search(rb"UNSEEN (\d+)", st[0])
                total, unseen = int(m1.group(1)) if m1 else 0, int(m2.group(1)) if m2 else 0
            out.append({"id": raw, "name": folder_label(raw, flags), "total": total, "unseen": unseen})
    rank = {n: i for i, n in enumerate(_ORDER)}
    out.sort(key=lambda f: (rank.get(f["name"], len(_ORDER)), f["name"].lower()))
    return out


# --- Listing ------------------------------------------------------------------------------------------------

def _select(c: imaplib.IMAP4, folder: str) -> None:
    typ, _ = c.select(quote(folder), readonly=True)
    if typ != "OK":
        raise NotFound("That folder does not exist.")


def _search(c: imaplib.IMAP4, q: str | None) -> list[int]:
    q = re.sub(r'["\\\r\n]', " ", (q or "")).strip()[:MAX_SEARCH_LENGTH]
    if not q:
        typ, data = c.uid("SEARCH", None, "ALL")  # type: ignore[arg-type]
    elif q.isascii():
        typ, data = c.uid("SEARCH", None, "OR", "OR", "FROM", quote(q), "SUBJECT", quote(q),  # type: ignore[arg-type]
                          "TO", quote(q))
    else:
        c.literal = q.encode()  # type: ignore[assignment]
        typ, data = c.uid("SEARCH", "CHARSET", "UTF-8", "TEXT")
    data = _check(typ, data, "search this folder")
    return sorted((int(x) for x in (data[0] or b"").split()), reverse=True)


def _internaldate(meta: bytes) -> datetime | None:
    m = re.search(rb'INTERNALDATE "([^"]+)"', meta)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1).decode().strip(), "%d-%b-%Y %H:%M:%S %z").astimezone(UTC)
    except ValueError:
        return None


def _addresses(msg: EmailMessage, header: str) -> list[dict[str, str]]:
    try:
        h = msg[header]
        if h is None:
            return []
        return [{"name": a.display_name, "email": a.addr_spec} for a in h.addresses]  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001 - broken headers still show something
        raw = str(msg.get(header, "") or "")
        return [{"name": "", "email": raw}] if raw else []


def _subject(msg: EmailMessage) -> str:
    try:
        return str(msg["subject"] or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def split_fetch(data: list[Any]) -> list[dict[str, bytes]]:
    """Group an imaplib FETCH response into one {meta, body} per message."""
    msgs: list[dict[str, bytes]] = []
    cur: dict[str, bytes] | None = None
    for part in data:
        if isinstance(part, tuple):
            head, lit = part[0], part[1]
            if re.match(rb"^\d+ \(", head):
                cur = {"meta": head, "body": b""}
                msgs.append(cur)
            elif cur is not None:
                cur["meta"] += head
            if cur is None:
                continue
            if re.search(rb"BODY\[[^\]]*\](<\d+>)? \{\d+\}$", head):
                cur["body"] = lit
            else:                          # a literal inside BODYSTRUCTURE (an odd file name)
                cur["meta"] += b'""'
        elif isinstance(part, bytes) and cur is not None:
            cur["meta"] += part
    return msgs


def summary(meta: bytes, header: bytes) -> dict[str, Any]:
    msg = BytesParser(policy=policy.default).parsebytes(header, headersonly=True)
    uid = re.search(rb"UID (\d+)", meta)
    size = re.search(rb"RFC822\.SIZE (\d+)", meta)
    flags = re.search(rb"FLAGS \(([^)]*)\)", meta)
    structure = meta.lower()
    return {
        "uid": int(uid.group(1)) if uid else 0,
        "sender": (_addresses(msg, "from") or [{"name": "", "email": ""}])[0],
        "to": _addresses(msg, "to"),
        "subject": _subject(msg),
        "date": _internaldate(meta),
        "size": int(size.group(1)) if size else 0,
        "seen": bool(flags and b"\\seen" in flags.group(1).lower()),
        "flagged": bool(flags and b"\\flagged" in flags.group(1).lower()),
        "has_attachments": b'"attachment"' in structure or b'("application" ' in structure,
    }


def messages(address: str, folder: str, page: int, size: int, q: str | None) -> dict[str, Any]:
    with connect(address) as c:
        _select(c, folder)
        uids = _search(c, q)
        chunk = uids[(page - 1) * size: page * size]
        items: list[dict[str, Any]] = []
        if chunk:
            typ, data = c.uid("FETCH", ",".join(map(str, chunk)),
                              "(UID FLAGS RFC822.SIZE INTERNALDATE BODYSTRUCTURE "
                              "BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
            items = [summary(m["meta"], m["body"]) for m in split_fetch(_check(typ, data, "read the list"))]
            items.sort(key=lambda i: i["uid"], reverse=True)
    return {"total": len(uids), "page": page, "size": size, "items": items}


# --- One message --------------------------------------------------------------------------------------------

def _fetch_raw(c: imaplib.IMAP4, uid: int) -> tuple[bytes, bytes]:
    typ, data = c.uid("FETCH", str(uid), "(UID FLAGS RFC822.SIZE INTERNALDATE BODY.PEEK[])")
    found = split_fetch(_check(typ, data, "read this email"))
    if not found or not found[0]["body"]:
        raise NotFound("That email is no longer in this folder.")
    return found[0]["meta"], found[0]["body"]


def _text(part: Any) -> str:
    try:
        return str(part.get_content())
    except Exception:  # noqa: BLE001 - unknown charsets
        payload = part.get_payload(decode=True) or b""
        return payload.decode("utf-8", errors="replace")


def _parts(msg: EmailMessage) -> list[Any]:
    return [p for p in msg.walk() if not p.is_multipart()]


def parse_message(meta: bytes, raw: bytes) -> dict[str, Any]:
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    out = summary(meta, raw)
    out["cc"] = _addresses(msg, "cc")
    out["reply_to"] = _addresses(msg, "reply-to")
    html_part = msg.get_body(preferencelist=("html",))
    text_part = msg.get_body(preferencelist=("plain",))
    html = _text(html_part) if html_part is not None else None
    text = _text(text_part) if text_part is not None else None
    if html and len(html) > MAX_HTML_BYTES:
        html = html[:MAX_HTML_BYTES]

    attachments: list[dict[str, Any]] = []
    for index, part in enumerate(_parts(msg)):
        if part is html_part or part is text_part:
            continue
        ctype = part.get_content_type()
        payload = part.get_payload(decode=True) or b""
        cid = (part.get("content-id") or "").strip().strip("<>")
        if html and cid and ctype.startswith("image/") and len(payload) <= MAX_INLINE_IMAGE_BYTES \
                and f"cid:{cid}" in html:
            data_uri = f"data:{ctype};base64,{base64.b64encode(payload).decode()}"
            html = html.replace(f"cid:{cid}", data_uri)
            if not part.get_filename():
                continue
        attachments.append({"index": index, "filename": part.get_filename() or f"attachment-{index + 1}",
                            "content_type": ctype, "size": len(payload)})
    out.update({"html": html, "text": text, "attachments": attachments,
                "has_attachments": bool(attachments)})
    return out


def message(address: str, folder: str, uid: int) -> dict[str, Any]:
    with connect(address) as c:
        _select(c, folder)
        meta, raw = _fetch_raw(c, uid)
    return parse_message(meta, raw)


def attachment(address: str, folder: str, uid: int, index: int) -> tuple[str, str, bytes]:
    with connect(address) as c:
        _select(c, folder)
        _, raw = _fetch_raw(c, uid)
    parts = _parts(BytesParser(policy=policy.default).parsebytes(raw))
    if not 0 <= index < len(parts):
        raise NotFound("That attachment is not in this email.")
    part = parts[index]
    return (part.get_filename() or f"attachment-{index + 1}", part.get_content_type(),
            part.get_payload(decode=True) or b"")
