"""PostfixSqlEngine against a real PostgreSQL with the mail stack's own schema.

Runs when MAILSTACK_TEST_DSN points at a database the test may create schemas in, e.g.
    MAILSTACK_TEST_DSN=postgresql://postgres:pw@localhost:5432/postgres pytest tests/integration
Each test gets a fresh schema, dropped afterwards.
"""

import os
import uuid
from pathlib import Path

import pytest

psycopg = pytest.importorskip("psycopg")

from app.core.errors import ProviderError  # noqa: E402
from app.modules.engine.dkim_keys import DkimKeyStore  # noqa: E402
from app.modules.engine.postfix import PostfixSqlEngine  # noqa: E402
from app.modules.engine.sha512_crypt import sha512_crypt  # noqa: E402

DSN = os.environ.get("MAILSTACK_TEST_DSN")
SCHEMA_SQL = Path(__file__).resolve().parents[3] / "infra" / "mailstack" / "postgres" / "schema.sql"

pytestmark = pytest.mark.skipif(not DSN, reason="MAILSTACK_TEST_DSN not set")


@pytest.fixture
def engine(tmp_path):
    schema = f"mail_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
        conn.execute(f'SET search_path TO "{schema}"')
        conn.execute(SCHEMA_SQL.read_text())
    yield PostfixSqlEngine(DSN, DkimKeyStore(tmp_path, key_bits=1024), schema=schema)
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA "{schema}" CASCADE')


def _rows(engine, query):
    """Read with the same SQL Postfix and Dovecot use (schema.sql + postfix/pgsql/*.cf)."""
    with psycopg.connect(engine.dsn) as conn:
        schema = engine.t_domains.as_string(conn).split(".")[0].strip('"')
        conn.execute(f'SET search_path TO "{schema}"')
        return conn.execute(query).fetchall()


def test_domain_and_mailbox_as_postfix_and_dovecot_see_them(engine):
    engine.create_domain("Example.com")
    engine.create_domain("example.com")
    ref = engine.create_mailbox("Jane@Example.com", "s3cret-pass", 2048, "Jane")
    assert ref == "jane@example.com"

    assert _rows(engine, "SELECT 1 FROM domains WHERE domain_name='example.com' AND active = true") == [(1,)]
    (stored,) = _rows(engine, "SELECT m.password_hash FROM mailboxes m JOIN domains d ON m.domain_id = d.id "
                              "WHERE d.domain_name = 'example.com' AND m.local_part = 'jane' AND m.active")[0]
    scheme, _, crypt_hash = stored.partition("}")
    assert scheme == "{SHA512-CRYPT"
    salt = crypt_hash.split("$")[2]
    assert sha512_crypt("s3cret-pass", salt) == crypt_hash


def test_mailbox_changes_and_idempotent_create(engine):
    engine.create_domain("example.com")
    ref = engine.create_mailbox("jane@example.com", "pw-one-long", 1024, None)
    assert engine.create_mailbox("jane@example.com", "pw-two-long", 1024, None) == ref

    engine.set_quota(ref, 4096)
    engine.set_status(ref, active=False)
    old = _rows(engine, "SELECT password_hash FROM mailboxes")[0][0]
    engine.set_password(ref, "another-password")
    quota, active, new = _rows(engine, "SELECT quota_mb, active, password_hash FROM mailboxes")[0]
    assert (quota, active) == (4096, False) and new != old

    assert engine.read_usage([ref, "ghost@example.com"]) == {ref: engine.read_usage([ref])[ref]}
    engine.delete_mailbox(ref, purge=True)
    engine.delete_mailbox(ref, purge=True)
    assert _rows(engine, "SELECT count(*) FROM mailboxes") == [(0,)]
    with pytest.raises(ProviderError):
        engine.set_quota(ref, 1)


def test_mailbox_needs_its_domain(engine):
    with pytest.raises(ProviderError):
        engine.create_mailbox("a@nowhere.example", "password1", 1, None)


def test_alias_matches_postfix_lookup(engine):
    engine.create_domain("example.com")
    ref = engine.upsert_alias("Sales@example.com", ["jane@example.com", "Boss@Other.org"], keep_copy=False)
    engine.upsert_alias("sales@example.com", ["jane@example.com", "boss@other.org"], keep_copy=True)
    # The exact query from infra/mailstack/postfix/pgsql/virtual-alias-maps.cf.template, %d and %u filled in.
    assert _rows(engine, "SELECT a.destination_address FROM aliases a JOIN domains d ON a.domain_id = d.id "
                         "WHERE d.domain_name = 'example.com' AND a.source_address = 'sales' AND a.active = true") \
        == [("jane@example.com, boss@other.org, sales@example.com",)]
    engine.delete_alias(ref)
    assert _rows(engine, "SELECT count(*) FROM aliases") == [(0,)]


def test_delete_domain_cascades_and_removes_dkim(engine, tmp_path):
    engine.create_domain("example.com")
    engine.generate_dkim("example.com", "kito1")
    engine.create_mailbox("jane@example.com", "password1", 1, None)
    engine.upsert_alias("info@example.com", ["jane@example.com"], keep_copy=False)
    engine.delete_domain("example.com")
    assert _rows(engine, "SELECT (SELECT count(*) FROM domains), (SELECT count(*) FROM mailboxes), "
                         "(SELECT count(*) FROM aliases)") == [(0, 0, 0)]
    assert not (tmp_path / "example.com").exists()


def test_health(engine):
    assert engine.health() is True
    broken = PostfixSqlEngine("postgresql://nobody:x@127.0.0.1:1/none", engine.dkim, connect_timeout=1)
    assert broken.health() is False
