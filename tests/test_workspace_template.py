import json
from pathlib import Path

import pytest

from scpy_installer import core, workspace_template as templates


@pytest.fixture
def source(tmp_path, monkeypatch):
    root = tmp_path / "source"
    root.mkdir()
    (root / "workspace").mkdir()
    (root / "workspace/unique.ipynb").write_text("unique study")
    (root / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "a" * 32, "root": str(root), "status": "ready", "ai": True, "auto_update_latest": False}))
    data = tmp_path / "data"
    data.mkdir()
    (data / "measurement").write_bytes(b"unique data")
    monkeypatch.setattr(templates, "inspect_extensions", lambda *a, **k: {
        "packages": [{"name": "spectrochempy", "version": "1.4.0"}, {"name": "spectrochempy-nmr", "version": "0.2.0"}],
        "plugins": [{"id": "spectrochempy-nmr", "version": "0.2.0", "source": "PyPI", "path": ""}],
    })
    monkeypatch.setattr(templates, "connector_state", lambda root: {"agents": ["codex"]})
    monkeypatch.setattr(templates.preferences, "read_preferences", lambda root: {"datadir": str(data), "csv_delimiter": ";", "revision": "pref-state"})
    return root


def write_config(root, relative, value):
    p = root / relative
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value))


def test_preview_does_not_expose_credentials_or_modify_source(source):
    write_config(source, templates.AI_FILE, {"api_keys": {"openai": "secret-key"}, "model_provider_id": "provider:model", "custom_models": [{"id": "custom", "name": "Example", "model_id": "openai/example", "params": {"temperature": 0.1, "api_key": "secret", "headers": {"Authorization": "secret"}, "api_base": "https://user:secret@example.com"}}]})
    before = {str(p): p.read_bytes() for p in source.rglob('*') if p.is_file()}
    preview = templates.preview(source)
    plan = templates.inspect_configuration(source)
    assert not preview["errors"]
    assert "secret" not in json.dumps(preview)
    assert "secret" not in json.dumps(plan["ai_settings"])
    assert plan["ai_settings"]["api_keys"] == {}
    assert plan["ai_settings"]["custom_models"][0]["params"] == {"temperature": 0.1}
    assert before == {str(p): p.read_bytes() for p in source.rglob('*') if p.is_file()}


def test_source_change_after_preview_rejected_before_target_creation(source, tmp_path):
    revision = templates.preview(source)["revision"]
    write_config(source, templates.AI_FILE, {"model_provider_id": "changed"})
    target = tmp_path / "target"
    with pytest.raises(ValueError, match="changed"):
        templates.install(target, source, revision)
    assert not target.exists()


def test_target_cannot_overlap_original_workspace(source):
    with pytest.raises(ValueError, match="separate"):
        templates.install(source / "new", source, "irrelevant")


def test_template_reinstalls_settings_without_copying_studies_data_or_auth(source, tmp_path, monkeypatch):
    write_config(source, templates.AI_FILE, {"api_keys": {"provider": "secret"}, "model_provider_id": "model"})
    write_config(source, templates.PERSONA_FILE, {"persona_id": "jupyter-ai-personas::codex::CodexPersona", "name": "Codex"})
    revision = templates.preview(source)["revision"]
    target = tmp_path / "target"
    calls = []

    class Installer:
        def __init__(self, path, **kwargs):
            assert path == target
            assert kwargs["ai"] and kwargs["connectors"] == ["codex"]
        def run(self):
            target.mkdir()
            (target / core.MARKER).write_text(json.dumps({"kind": core.KIND, "id": "b" * 32, "root": str(target), "status": "ready"}))
            return target

    monkeypatch.setattr(templates.core, "Installer", Installer)
    monkeypatch.setattr(templates.scientific_updates, "update_scientific", lambda root, selections, **kwargs: calls.append((root, selections, kwargs["auto_update_latest"])))
    monkeypatch.setattr(templates.scientific_updates, "save_automatic_updates", lambda *args: None)
    monkeypatch.setattr(templates.preferences, "save_preferences", lambda root, values, revision: calls.append((root, values)))
    result = templates.install(target, source, revision)
    assert result == target
    assert calls[0] == (target, {"spectrochempy": {"channel": "stable"}, "spectrochempy-nmr": {"channel": "stable"}}, False)
    assert json.loads((target / templates.AI_FILE).read_text())["api_keys"] == {}
    assert not (target / "workspace/unique.ipynb").exists()
    assert (source / "workspace/unique.ipynb").read_text() == "unique study"
    assert not (target / "connectors/state.json").exists()  # No copied connection/session state.


def test_unknown_plugin_source_is_a_preview_blocker(source, monkeypatch):
    monkeypatch.setattr(templates, "inspect_extensions", lambda *a, **k: {"packages": [{"name": "spectrochempy", "version": "1.4.0"}], "plugins": [{"id": "external", "version": "1.0", "source": "direct", "path": ""}]})
    assert "not reproducible" in templates.preview(source)["errors"][0]


def test_original_exact_core_selection_remains_pinned(source):
    marker = json.loads((source / core.MARKER).read_text())
    marker["spectrochempy_source"] = {"kind": "published", "requirement": "spectrochempy==1.4.0"}
    (source / core.MARKER).write_text(json.dumps(marker))
    plan = templates.inspect_configuration(source)
    assert plan["core"] == {"scp_version": "1.4.0"}
    assert plan["scientific"]["spectrochempy"] == {"channel": "pinned", "version": "1.4.0"}


def test_linked_configuration_file_is_not_followed(source, tmp_path):
    outside = tmp_path / "private.json"
    outside.write_text('{"api_keys":{"provider":"secret"}}')
    p = source / templates.AI_FILE
    p.parent.mkdir(parents=True)
    try:
        p.symlink_to(outside)
    except OSError:
        pytest.skip("Symlinks unavailable")
    with pytest.raises(ValueError, match="regular files"):
        templates.preview(source)


def test_url_credentials_and_auth_queries_are_never_transferred():
    for url in ("https://name:secret@example.com", "https://example.com?token=secret"):
        assert templates._model_fields({"api_base": url, "api_key": "secret", "headers": {"token": "secret"}}) == {}


@pytest.mark.parametrize("metadata", [
    {"kind": "unsupported-vcs", "source": "https://example.invalid/custom-source"},
    {"kind": "development"},
    {"kind": "development", "source": ""},
    {"kind": "development", "source": "."},
    {"kind": "development", "source": "/nonexistent-scpy-source"},
])
def test_unsupported_core_source_blocks_preview_and_install_before_target_creation(source, tmp_path, monkeypatch, metadata):
    marker = json.loads((source / core.MARKER).read_text())
    marker["spectrochempy_source"] = metadata
    (source / core.MARKER).write_text(json.dumps(marker))
    preview = templates.preview(source)
    assert preview["errors"]
    target = tmp_path / "target"
    def unexpected_install(*args, **kwargs):
        pytest.fail("Invalid core source must be rejected before starting an installation")
    monkeypatch.setattr(templates.core, "Installer", unexpected_install)
    with pytest.raises(ValueError, match="source"):
        templates.install(target, source, preview["revision"])
    assert not target.exists()


def test_development_source_requires_actual_spectrochempy_project(source, tmp_path):
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    marker = json.loads((source / core.MARKER).read_text())
    marker["spectrochempy_source"] = {"kind": "development", "source": str(checkout)}
    (source / core.MARKER).write_text(json.dumps(marker))
    assert templates.preview(source)["errors"]
    (checkout / "pyproject.toml").write_text('[project]\nname="another-project"\n')
    assert templates.preview(source)["errors"]
    (checkout / "pyproject.toml").write_text('[project]\nname="spectrochempy"\n')
    plan = templates.inspect_configuration(source)
    assert not plan["errors"]
    assert plan["core"] == {"scp_source": str(checkout)}
