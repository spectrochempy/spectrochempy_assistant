"""HTTPS trust for Desktop controller requests, isolated from workspace processes."""

import os
import ssl
import sys


def https_context():
    context = ssl.create_default_context()
    # Frozen Python may look for OpenSSL's CA file on the build machine.
    # Preserve explicit trust overrides and any platform roots already loaded.
    if getattr(sys, "frozen", False) and not ({"SSL_CERT_FILE", "SSL_CERT_DIR"} & os.environ.keys()):
        import certifi

        context.load_verify_locations(cafile=certifi.where())
    return context
