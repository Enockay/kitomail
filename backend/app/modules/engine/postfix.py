"""Mail engine adapter for the Postfix + Dovecot + rspamd stack (infra/mailstack, section 10.3).

Postfix and Dovecot read domains, mailboxes and aliases from the `mail` schema of the database
(read-only role). This adapter writes those rows with a separate role that may change them, so the
engine "API" is plain SQL. DKIM keys are files rspamd signs with (see dkim_keys.py).

engine_ref is the mailbox or alias address, lowercased.
Every call runs in its own short transaction and is safe to repeat.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

import psycopg
from psycopg import sql

from app.core.errors import ProviderError, ProviderTransientError

from .base import DkimKey, MailEngine, MailEventDTO, Usage
from .dkim_keys import DkimKeyStore
from .sha512_crypt import dovecot_hash


def _split(address: str) -> tuple[str, str]:
    address = address.strip().lower()
    local, sep, domain = address.rpartition("@")
    if not sep or not local or not domain:
        raise ProviderError(f"Not a mailbox address: {address!r}")
    return local, domain


def libpq_dsn(url: str) -> str:
    """Accept a SQLAlchemy style URL (postgresql+psycopg://) as well as a plain libpq one."""
    for prefix in ("postgresql+psycopg://", "postgresql+psycopg2://", "postgres+psycopg://"):
        if url.startswith(prefix):
            return "postgresql://" + url[len(prefix):]
    return url


class PostfixSqlEngine(MailEngine):
    def __init__(self, dsn: str, dkim: DkimKeyStore, schema: str = "mail", connect_timeout: int = 10) -> None:
        self.dsn, self.dkim, self.connect_timeout = libpq_dsn(dsn), dkim, connect_timeout
        s = sql.Identifier(schema)
        self.t_domains = sql.SQL("{}.domains").format(s)
        self.t_mailboxes = sql.SQL("{}.mailboxes").format(s)
        self.t_aliases = sql.SQL("{}.aliases").format(s)

    @contextmanager
    def _tx(self) -> Iterator[psycopg.Cursor]:
        """One transaction per call. Connection problems are transient (retried), SQL errors are not."""
        try:
            with psycopg.connect(self.dsn, connect_timeout=self.connect_timeout) as conn, conn.cursor() as cur:
                yield cur
        except psycopg.OperationalError as exc:
            raise ProviderTransientError(f"Mail database unreachable: {exc}") from exc
        except psycopg.Error as exc:
            raise ProviderError(f"Mail database rejected the change: {exc.diag.message_primary or exc}") from exc

    def _domain_id(self, cur: psycopg.Cursor, domain: str) -> int:
        cur.execute(sql.SQL("SELECT id FROM {} WHERE domain_name = %s").format(self.t_domains), (domain,))
        row = cur.fetchone()
        if row is None:
            raise ProviderError(f"Domain {domain} does not exist in the mail server")
        return row[0]

    def _update_mailbox(self, engine_ref: str, assignments: sql.Composable, params: tuple) -> None:
        local, domain = _split(engine_ref)
        query = sql.SQL("UPDATE {mb} m SET {set} FROM {d} d "
                        "WHERE m.domain_id = d.id AND d.domain_name = %s AND m.local_part = %s").format(
            mb=self.t_mailboxes, set=assignments, d=self.t_domains)
        with self._tx() as cur:
            cur.execute(query, (*params, domain, local))
            if cur.rowcount == 0:
                raise ProviderError(f"Mailbox {engine_ref} does not exist in the mail server")

    # --- health and domains -------------------------------------------------------------------

    def health(self) -> bool:
        try:
            with self._tx() as cur:
                cur.execute(sql.SQL("SELECT count(*) FROM {}").format(self.t_domains))
            return True
        except (ProviderError, ProviderTransientError):
            return False

    def create_domain(self, name: str) -> None:
        with self._tx() as cur:
            cur.execute(sql.SQL("INSERT INTO {} (domain_name) VALUES (%s) "
                                "ON CONFLICT (domain_name) DO UPDATE SET active = true").format(self.t_domains),
                        (name.strip().lower(),))

    def delete_domain(self, name: str) -> None:
        """Removes the domain with its mailboxes and aliases (ON DELETE CASCADE) and its DKIM keys."""
        name = name.strip().lower()
        with self._tx() as cur:
            cur.execute(sql.SQL("DELETE FROM {} WHERE domain_name = %s").format(self.t_domains), (name,))
        self.dkim.remove_domain(name)

    def generate_dkim(self, domain: str, selector: str) -> DkimKey:
        return self.dkim.ensure(domain, selector)

    # --- mailboxes ----------------------------------------------------------------------------

    def create_mailbox(self, address: str, password: str, quota_mb: int, display_name: str | None) -> str:
        local, domain = _split(address)
        with self._tx() as cur:
            domain_id = self._domain_id(cur, domain)
            # A retry after a lost reply finds the row already there and makes it match again.
            cur.execute(sql.SQL(
                "INSERT INTO {} (domain_id, local_part, password_hash, quota_mb, active) VALUES (%s, %s, %s, %s, true) "
                "ON CONFLICT (domain_id, local_part) DO UPDATE SET password_hash = EXCLUDED.password_hash, "
                "quota_mb = EXCLUDED.quota_mb, active = true").format(self.t_mailboxes),
                (domain_id, local, dovecot_hash(password), quota_mb))
        return f"{local}@{domain}"

    def set_password(self, engine_ref: str, password: str) -> None:
        self._update_mailbox(engine_ref, sql.SQL("password_hash = %s"), (dovecot_hash(password),))

    def set_quota(self, engine_ref: str, quota_mb: int) -> None:
        self._update_mailbox(engine_ref, sql.SQL("quota_mb = %s"), (quota_mb,))

    def set_status(self, engine_ref: str, active: bool) -> None:
        """Inactive mailboxes can neither log in nor receive mail (Postfix rejects the address)."""
        self._update_mailbox(engine_ref, sql.SQL("active = %s"), (active,))

    def delete_mailbox(self, engine_ref: str, purge: bool) -> None:
        """Removes the mailbox row, so logins and deliveries stop. Already gone is not an error.
        The stored mail folder on the mail server is removed by the mail stack's cleanup, not here."""
        local, domain = _split(engine_ref)
        with self._tx() as cur:
            cur.execute(sql.SQL("DELETE FROM {mb} m USING {d} d WHERE m.domain_id = d.id "
                                "AND d.domain_name = %s AND m.local_part = %s").format(
                mb=self.t_mailboxes, d=self.t_domains), (domain, local))

    def read_usage(self, engine_refs: list[str]) -> dict[str, Usage]:
        if not engine_refs:
            return {}
        with self._tx() as cur:
            cur.execute(sql.SQL("SELECT m.local_part || '@' || d.domain_name, m.used_mb FROM {mb} m "
                                "JOIN {d} d ON d.id = m.domain_id "
                                "WHERE m.local_part || '@' || d.domain_name = ANY(%s)").format(
                mb=self.t_mailboxes, d=self.t_domains), ([r.lower() for r in engine_refs],))
            return {address: Usage(used_mb or 0, None) for address, used_mb in cur.fetchall()}

    # --- aliases ------------------------------------------------------------------------------

    def upsert_alias(self, address: str, targets: list[str], keep_copy: bool) -> str:
        local, domain = _split(address)
        destinations = [t.strip().lower() for t in targets if t.strip()]
        if keep_copy:
            destinations.append(f"{local}@{domain}")
        if not destinations:
            raise ProviderError(f"Alias {address} needs at least one destination")
        with self._tx() as cur:
            domain_id = self._domain_id(cur, domain)
            cur.execute(sql.SQL(
                "INSERT INTO {} (domain_id, source_address, destination_address, active) VALUES (%s, %s, %s, true) "
                "ON CONFLICT (domain_id, source_address) DO UPDATE SET "
                "destination_address = EXCLUDED.destination_address, active = true").format(self.t_aliases),
                (domain_id, local, ", ".join(dict.fromkeys(destinations))))
        return f"{local}@{domain}"

    def delete_alias(self, engine_ref: str) -> None:
        local, domain = _split(engine_ref)
        with self._tx() as cur:
            cur.execute(sql.SQL("DELETE FROM {a} a USING {d} d WHERE a.domain_id = d.id "
                                "AND d.domain_name = %s AND a.source_address = %s").format(
                a=self.t_aliases, d=self.t_domains), (domain, local))

    # --- not available on this engine yet -----------------------------------------------------

    def pull_events(self, since: datetime) -> list[MailEventDTO]:
        return []  # delivery events come from Postfix logs; wired up with the deliverability module

    def set_smarthost(self, domain: str, host: str, port: int, username: str, password: str) -> None:
        raise ProviderError("Outbound relay is not configured on this mail server yet")
