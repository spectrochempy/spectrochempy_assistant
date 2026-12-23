import json
from types import SimpleNamespace

import pytest

from scpy_installer.api_lookup import lookup


class Spectrum:
    def process(self, size=None):
        """Process one spectrum.

        Parameters
        ----------
        size : int, optional
            Target length. The default keeps every recorded point.
        """


def test_rejects_private_unknown_and_injected_names():
    for target in ("scp.__class__", "1numpy.fft", "scp.fft; import os", "scp." + "a" * 300):
        with pytest.raises(ValueError, match="dotted name"):
            lookup({}, target)
    with pytest.raises(ValueError, match="member prefix"):
        lookup({}, "scp.fft", prefix="a b")
    with pytest.raises(ValueError, match="parameter name"):
        lookup({}, "scp.fft", parameter="a b")
    with pytest.raises(ValueError, match="not both"):
        lookup({}, "scp.fft", prefix="si", parameter="size")


def test_reads_only_static_members_of_the_live_namespace():
    namespace = {"scp": SimpleNamespace(Spectrum=Spectrum)}
    result = lookup(namespace, "scp.Spectrum.process", parameter="size")
    assert result["source"] == "kernel"
    assert result["public_api_verified"] is False
    assert result["runtime_resolved"] is True
    runtime = [entry for entry in result["entries"] if entry.get("origin") == "kernel_namespace"]
    assert runtime and runtime[0]["symbol"] == "scp.Spectrum.process"
    assert runtime[0]["signatures"] == ["(self, size=None)"]
    assert result["kernel_python"]
    assert "jedi" in result["versions"]
    assert any("not verified" in limit for limit in result["limits"])


def test_live_entry_survives_a_full_static_candidate_list(monkeypatch):
    import scpy_installer.api_lookup as module

    static = [{"symbol": f"scp.Candidate{index}", "origin": "jedi_static"} for index in range(4)]
    monkeypatch.setattr(module, "_static", lambda *args: {"entries": static})
    result = module.lookup({"scp": SimpleNamespace(item=Spectrum())}, "scp.item")
    assert result["runtime_resolved"] is True
    assert result["entries"][0]["origin"] == "kernel_namespace"
    assert len(result["entries"]) == 4


def test_loaded_object_root_uses_runtime_metadata_only():
    namespace = {"dataset": SimpleNamespace(fft=lambda *args, **kwargs: None)}
    result = lookup(namespace, "dataset.fft")
    assert result["status"] == "found"
    assert result["jedi_available"] is False
    assert result["entries"][0]["origin"] == "kernel_namespace"
    assert result["entries"][0]["signatures"] == ["(*args, **kwargs)"]


def test_missing_runtime_member_does_not_trigger_dynamic_attribute_access():
    class Dynamic:
        def __getattr__(self, name):
            raise AssertionError("dynamic attribute access must not run")

    result = lookup({"scp": SimpleNamespace(item=Dynamic())}, "scp.item.missing")
    assert result["runtime_resolved"] is False
    assert "dynamic attribute may exist" in result["runtime_note"]


def test_payload_stays_bounded_and_reports_member_candidates():
    namespace = {"scp": SimpleNamespace(Spectrum=Spectrum)}
    listing = lookup(namespace, "scp.Spectrum", prefix="")
    assert listing["status"] in {"candidates", "unresolved"}
    assert len(listing.get("candidate_members", [])) <= 20
    result = lookup(namespace, "scp.Spectrum.process", parameter="size")
    assert len(json.dumps(result)) < 12000


def test_installed_core_is_resolved_statically_when_available():
    pytest.importorskip("spectrochempy")
    result = lookup({}, "scp.fft", parameter="size")
    assert result["status"] == "found"
    assert result["entries"][0]["origin"] == "jedi_static"
    assert result["entries"][0]["signatures"]
