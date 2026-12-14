"""Frozen Desktop should verify HTTPS even without the builder's OpenSSL files."""

import ssl
import sys

import pytest

from scpy_installer.https import https_context


@pytest.mark.parametrize("override", [None, "SSL_CERT_FILE", "SSL_CERT_DIR"])
def test_frozen_trust(monkeypatch, override, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    if override:
        monkeypatch.setenv(override, str(tmp_path / "custom"))
    monkeypatch.setattr(ssl, "create_default_context", lambda: ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    context = https_context()
    assert context.check_hostname
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert bool(context.get_ca_certs()) == (override is None)
