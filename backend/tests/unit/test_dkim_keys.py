import base64
import stat

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.errors import ProviderError
from app.modules.engine.dkim_keys import DkimKeyStore


@pytest.fixture
def store(tmp_path):
    return DkimKeyStore(tmp_path, key_bits=1024)  # small keys keep the tests fast


def _public_der_of(path):
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    return key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def test_generates_in_rspamd_layout_with_group_read(store, tmp_path):
    key = store.ensure("Example.COM", "kito1")
    path = tmp_path / "example.com" / "kito1.private"
    assert path.exists()
    assert stat.S_IMODE(path.stat().st_mode) == 0o640
    assert key.selector == "kito1" and key.algo == "rsa-1024"
    assert key.public_txt == "v=DKIM1; k=rsa; p=" + base64.b64encode(_public_der_of(path)).decode()


def test_repeat_calls_return_the_same_key(store):
    assert store.ensure("example.com", "kito1") == store.ensure("example.com", "kito1")
    assert store.ensure("example.com", "kito2") != store.ensure("example.com", "kito1")


def test_loads_an_existing_pkcs1_key(store, tmp_path):
    # Keys made by opendkim-genkey are PKCS#1 ("BEGIN RSA PRIVATE KEY").
    key = rsa.generate_private_key(public_exponent=65537, key_size=1024)  # noqa: S505 - test speed only
    folder = tmp_path / "old.example"
    folder.mkdir()
    (folder / "kito1.private").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
    loaded = store.ensure("old.example", "kito1")
    assert loaded.public_txt.endswith(base64.b64encode(_public_der_of(folder / "kito1.private")).decode())


@pytest.mark.parametrize(("domain", "selector"), [("../etc", "kito1"), ("example.com", "../x"),
                                                  ("exa mple.com", "kito1"), ("example.com", "")])
def test_rejects_names_that_could_escape_the_folder(store, domain, selector):
    with pytest.raises(ProviderError):
        store.ensure(domain, selector)


def test_remove_domain(store, tmp_path):
    store.ensure("example.com", "kito1")
    store.remove_domain("example.com")
    store.remove_domain("example.com")
    assert not (tmp_path / "example.com").exists()
