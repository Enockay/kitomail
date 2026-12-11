"""Bounce receiver: a small SMTP server that only our Postfix talks to (kitomail-bounces:2525, coolify network).

Postfix relays everything for the bounce domain here: delivery notices for API mail, bounces from receiving
servers and spam complaints. Each message is read, matched to the API email it is about, and recorded.
A reply of 250 means it is stored; anything else and Postfix keeps the report and tries again later.

Run: python -m app.modules.transactional.bounce_server
"""

import asyncio
import re
import uuid

from app.config import settings
from app.core.logging import configure_logging, log
from app.db.registry import import_all_models

from . import reports, tracking

MAX_BYTES = 10 * 1024 * 1024
MAX_RECIPIENTS = 100
IDLE_SECONDS = 300
_ADDR = re.compile(r"^(?:MAIL FROM|RCPT TO):\s*<?([^<>\s]*)>?", re.I)


def _address(command: str) -> str:
    m = _ADDR.match(command)
    return m.group(1) if m else ""


class Session:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self.reader, self.writer = reader, writer
        self.reset()

    def reset(self) -> None:
        self.sender: str | None = None
        self.messages: list[uuid.UUID] = []   # API emails this report is about, from signed recipient addresses
        self.recipients = 0

    async def reply(self, line: str) -> None:
        self.writer.write(line.encode() + b"\r\n")
        await self.writer.drain()

    async def read_line(self) -> bytes:
        return await asyncio.wait_for(self.reader.readline(), IDLE_SECONDS)

    async def run(self) -> None:
        await self.reply(f"220 {settings.bounce_domain} KitoMail bounce receiver")
        while True:
            line = await self.read_line()
            if not line:
                return
            text = line.decode("utf-8", "replace").rstrip("\r\n")
            verb = text[:4].upper()
            if verb == "EHLO":
                await self.reply(f"250-{settings.bounce_domain}\r\n250-8BITMIME\r\n250-SMTPUTF8\r\n"
                                 f"250 SIZE {MAX_BYTES}")
            elif verb == "HELO":
                await self.reply(f"250 {settings.bounce_domain}")
            elif verb == "MAIL":
                self.reset()
                self.sender = _address(text)
                await self.reply("250 2.1.0 OK")
            elif verb == "RCPT":
                await self.rcpt(text)
            elif verb == "DATA":
                await self.data()
            elif verb == "RSET":
                self.reset()
                await self.reply("250 2.0.0 OK")
            elif verb == "NOOP":
                await self.reply("250 2.0.0 OK")
            elif verb == "QUIT":
                await self.reply("221 2.0.0 Bye")
                return
            else:
                await self.reply("502 5.5.2 Command not recognised")

    async def rcpt(self, text: str) -> None:
        if self.sender is None:
            await self.reply("503 5.5.1 MAIL first")
            return
        if self.recipients >= MAX_RECIPIENTS:
            await self.reply("452 4.5.3 Too many recipients")
            return
        address = _address(text)
        self.recipients += 1
        message_id = reports.message_for(address)
        if message_id is not None:
            self.messages.append(message_id)
        # Accepted either way: a forged or stale address is dropped quietly rather than bounced back to
        # whoever sent it (Postfix already refuses addresses that cannot be ours).
        await self.reply("250 2.1.5 OK")

    async def data(self) -> None:
        if self.sender is None or not self.recipients:
            await self.reply("503 5.5.1 RCPT first")
            return
        await self.reply("354 End data with <CR><LF>.<CR><LF>")
        chunks: list[bytes] = []
        size = 0
        while True:
            line = await self.read_line()
            if not line:
                return
            if line in (b".\r\n", b".\n"):
                break
            if line.startswith(b"."):
                line = line[1:]
            size += len(line)
            if size <= MAX_BYTES:
                chunks.append(line)
        if size > MAX_BYTES:
            await self.reply("552 5.3.4 Message too big")
        else:
            await self.store(b"".join(chunks))
        self.reset()

    async def store(self, raw: bytes) -> None:
        try:
            count = await asyncio.to_thread(tracking.ingest, raw, list(self.messages))
        except Exception as exc:   # a database hiccup: let Postfix keep it and retry
            log.exception("bounces.store_failed", error=str(exc))
            await self.reply("451 4.3.0 Could not store the report, try again later")
            return
        log.info("bounces.received", sender=self.sender, messages=[str(m) for m in self.messages], reports=count,
                 size=len(raw))
        await self.reply("250 2.0.0 OK")


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        await Session(reader, writer).run()
    except (TimeoutError, ConnectionError, ValueError, asyncio.IncompleteReadError):
        pass
    finally:
        writer.close()


async def main() -> None:
    configure_logging()
    import_all_models()
    # All interfaces of this container: it is reachable only on the Docker networks, never published.
    server = await asyncio.start_server(handle, "0.0.0.0",  # noqa: S104
                                        settings.bounce_listen_port, limit=1024 * 1024)
    log.info("bounces.listening", port=settings.bounce_listen_port, domain=settings.bounce_domain)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
