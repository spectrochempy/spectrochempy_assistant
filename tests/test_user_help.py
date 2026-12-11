"""The offline help must match its maintained documentation source."""

import hashlib
from pathlib import Path
import pytest

from scpy_installer.core import ASSETS


@pytest.mark.parametrize("document,asset", [("usage.md", "assistant-help.html"), ("whatsnew.md", "assistant-whatsnew.html")])
def test_included_help_matches_documentation_and_has_no_runtime_script(document, asset):
    source = Path(__file__).resolve().parents[1] / "docs" / document
    digest = hashlib.sha256(source.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
    html = (ASSETS / asset).read_text(encoding="utf-8")
    assert f'name="scpy-help-source-sha256" content="{digest}"' in html
    assert "<script" not in html.lower()
    assert "default-src 'none'" in html
