"""Study context is live, scoped, and never claims selection loads data."""

import asyncio
import json
from types import SimpleNamespace

import pytest

from scpy_installer.active_context import ActiveContextService, study_for_manager
from scpy_installer.assistant_service import StudyService
from scpy_installer.guide_service import GuideService
from scpy_installer.study_files import create_study_files


@pytest.fixture
def context(tmp_path):
    root = tmp_path / "installation"
    workspace = root / "workspace"
    workspace.mkdir(parents=True)
    (root / ".spectrochempy-workspace.json").write_text(
        json.dumps(
            {
                "kind": "spectrochempy-workspace-prototype-v1",
                "id": "a" * 32,
                "root": str(root),
                "status": "ready",
            }
        )
    )
    create_study_files(workspace, "NMR", [], language="fr")
    service = ActiveContextService(GuideService(StudyService(workspace)))
    snapshot = {
        "study": "studies/nmr",
        "guides": [],
        "selected_dataset": {"path": "studies/nmr/data/fid"},
        "dataset_variable": "fid",
        "kernel": {
            "id": "kernel-one",
            "status": "idle",
            "objects": [{"name": "fid", "identity": "123"}],
        },
    }
    snapshot["notebook"] = service.guides.studies.list()["studies"][0]["notebook"]
    for id in ["nmr-open", "nmr-fid1d"]:
        _, guide, _ = service.guides._guide(id)
        snapshot["guides"].append(
            {"id": id, "steps": [{"enabled": True, "text": s} for s in guide["steps"]]}
        )
    return service, snapshot


def test_multiple_guides_and_edits_accompany_selected_dataset(context):
    service, snapshot = context
    snapshot["guides"][1]["steps"][0] = {"enabled": False, "text": "Do not reload the raw FID"}
    result = service.assemble("studies/nmr", snapshot)
    assert [g["id"] for g in result["guides"]] == ["nmr-open", "nmr-fid1d"]
    assert not result["guides"][1]["steps"][0]["enabled"]
    assert result["dataset_variable"] == "fid" and result["kernel"]["id"] == "kernel-one"
    assert result["selected_dataset"]["loaded"] == "not_established_by_selection"
    assert result["language"] == "fr" and result["notebook_verbosity"].startswith("minimal")


def test_changed_kernel_cannot_reuse_remembered_variable(context):
    service, snapshot = context
    snapshot["kernel"] = {"id": "kernel-two", "status": "idle", "objects": []}
    with pytest.raises(ValueError, match="no longer present"):
        service.assemble("studies/nmr", snapshot)


@pytest.mark.parametrize(
    "change", ["wrong-study", "wrong-notebook", "duplicate", "bad-step", "traversal"]
)
def test_mismatched_or_invalid_selection_is_rejected(context, change):
    service, snapshot = context
    if change == "wrong-study":
        snapshot["study"] = "studies/another"
    if change == "wrong-notebook":
        snapshot["notebook"] = "studies/another/a.ipynb"
    if change == "duplicate":
        snapshot["guides"].append(snapshot["guides"][0])
    if change == "bad-step":
        snapshot["guides"][0]["steps"][0]["enabled"] = "true"
    if change == "traversal":
        snapshot["selected_dataset"]["path"] = "../private"
    with pytest.raises(ValueError):
        service.assemble("studies/nmr", snapshot)


def test_chat_path_is_scoped_to_its_study(tmp_path):
    manager = SimpleNamespace(
        root_dir=str(tmp_path), get_chat_dir=lambda: str(tmp_path / "studies/nmr")
    )
    assert study_for_manager(manager) == "studies/nmr"
    manager.get_chat_dir = lambda: str(tmp_path / "other")
    assert study_for_manager(manager) is None


def test_auto_dispatch_does_not_mutate_chat_history(context, monkeypatch):
    pytest.importorskip("jupyter_ai_persona_manager")
    from jupyterlab_chat.models import Message
    from jupyter_server.serverapp import ServerApp
    from scpy_installer.mcp_persona_manager import PersonaManager

    service, snapshot = context

    async def from_browser(study, browser):
        assert study == "studies/nmr" and browser == "originating-tab"
        return service.assemble(study, snapshot)

    monkeypatch.setattr(
        ServerApp,
        "instance",
        lambda: SimpleNamespace(
            web_app=SimpleNamespace(
                settings={"scpy_active_context": SimpleNamespace(from_browser=from_browser)}
            )
        ),
    )
    received = []

    async def on_message(message):
        received.append(message)

    persona = SimpleNamespace(on_message=on_message, send_message=lambda text: pytest.fail(text))
    message = Message(
        body="Transform this FID",
        id="m",
        time=0,
        sender="user",
        metadata={"web_client_id": "originating-tab"},
    )
    asyncio.run(PersonaManager._with_study_context(None, persona, message, "studies/nmr"))
    assert message.body == "Transform this FID"
    assert received[0].id == message.id
    assert "nmr-fid1d" in received[0].body and "kernel-one" in received[0].body


def test_real_mcp_registration_and_call_return_scoped_context(context, monkeypatch):
    pytest.importorskip("fastmcp")
    pytest.importorskip("jupyter_server_mcp")
    from fastmcp import Client
    from jupyter_server.serverapp import ServerApp
    from jupyter_server_mcp.mcp_server import MCPServer
    from scpy_installer.active_context import get_active_study_context

    service, snapshot = context

    async def from_browser(study, browser):
        assert browser == "browser-one"
        return service.assemble(study, snapshot)

    manager = SimpleNamespace(
        root_dir=str(service.guides.studies.workspace),
        get_chat_dir=lambda: str(service.guides.studies.workspace / "studies/nmr"),
        personas={
            "agent": SimpleNamespace(
                processing_message=SimpleNamespace(metadata={"web_client_id": "browser-one"})
            )
        },
    )
    settings = {
        "scpy_active_context": SimpleNamespace(from_browser=from_browser),
        "jupyter-ai": {"persona-managers": {"chat": manager}},
    }
    monkeypatch.setattr(
        ServerApp, "instance", lambda: SimpleNamespace(web_app=SimpleNamespace(settings=settings))
    )
    monkeypatch.setattr(
        "fastmcp.server.dependencies.get_http_headers",
        lambda: {"x-jupyter-chat-id": "chat", "x-jupyterai-persona-id": "agent"},
    )
    server = MCPServer()
    server.register_tool(get_active_study_context)

    async def call():
        async with Client(server.mcp) as client:
            assert "get_active_study_context" in [tool.name for tool in await client.list_tools()]
            response = await client.call_tool("get_active_study_context", {})
            value = json.loads(response.content[0].text)
            assert value["kernel"]["id"] == "kernel-one"
            assert value["guides"][1]["id"] == "nmr-fid1d"

    asyncio.run(call())


def test_browser_context_has_bounded_read_timeout_and_stays_scoped(context, monkeypatch):
    toolkit = pytest.importorskip("jupyterlab_commands_toolkit.tools")
    service, snapshot = context

    async def dispatch(data, timeout):
        assert data == {"name": "scpy-assistant:active-context", "args": {"study": "studies/nmr"}}
        assert timeout == 15
        assert toolkit.target_client_id.get() == "origin-tab"
        return {"success": True, "result": snapshot}

    monkeypatch.setattr(toolkit, "emit_and_wait_for_result", dispatch)
    before = toolkit.target_client_id.get()
    result = asyncio.run(service.from_browser("studies/nmr", "origin-tab"))
    assert result["dataset_variable"] == "fid"
    assert toolkit.target_client_id.get() == before


def saved_request(snapshot, revision=0, sequence=1, writer="11111111-1111-4111-8111-111111111111"):
    return {**snapshot, "revision": revision, "sequence": sequence, "writer": writer}


def test_saved_context_survives_new_service_without_storing_kernel(context):
    service, snapshot = context
    snapshot["guides"][1]["steps"][0] = {"enabled": False, "text": "Reuse raw; do not reread"}
    first = service.save_context("studies/nmr", saved_request(snapshot))
    assert first["revision"] == 1
    restarted = ActiveContextService(service.guides)
    restored = restarted.read_saved("studies/nmr")
    assert restored["guides"][1]["steps"][0] == snapshot["guides"][1]["steps"][0]
    assert restored["selected_dataset"] == snapshot["selected_dataset"]
    assert "kernel" not in restored and "dataset_variable" not in restored
    other = service.guides.studies.create({"title": "Other", "language": "en"})
    assert restarted.read_saved(other["folder"])["guides"] == []


def test_context_out_of_order_requests_and_other_browser_conflict(context):
    from scpy_installer.active_context import ContextConflict

    service, snapshot = context
    latest = saved_request(snapshot, sequence=2)
    latest["selected_dataset"] = {"path": "studies/nmr/data/second"}
    service.save_context("studies/nmr", latest)
    assert (
        service.save_context("studies/nmr", saved_request(snapshot))["selected_dataset"]
        == latest["selected_dataset"]
    )
    second_writer = "22222222-2222-4222-8222-222222222222"
    with pytest.raises(ContextConflict):
        service.save_context("studies/nmr", saved_request(snapshot, writer=second_writer))
    service.save_context("studies/nmr", saved_request(snapshot, revision=1, writer=second_writer))
    with pytest.raises(ContextConflict):
        service.save_context("studies/nmr", saved_request(snapshot, revision=1, sequence=3))


def test_corrupt_or_linked_saved_context_is_never_overwritten(context, tmp_path):
    service, snapshot = context
    path = service.guides._study("studies/nmr") / "assistant-context.local.json"
    path.write_text("unique malformed content")
    with pytest.raises(ValueError):
        service.save_context("studies/nmr", saved_request(snapshot))
    assert path.read_text() == "unique malformed content"
    path.unlink()
    original = tmp_path / "original"
    original.write_text("original measurement")
    path.symlink_to(original)
    with pytest.raises(ValueError, match="inside the study"):
        service.save_context("studies/nmr", saved_request(snapshot))
    assert original.read_text() == "original measurement"


def test_ambiguous_live_datasets_are_context_not_a_forced_selection(context):
    service, snapshot = context
    snapshot["dataset_variable"] = None
    snapshot["kernel"]["objects"].append({"name": "spectrum", "identity": "456"})
    snapshot["kernel"]["matches"] = ["fid", "spectrum"]
    result = service.assemble("studies/nmr", snapshot)
    assert result["dataset_variable"] is None
    assert result["dataset_selection"] == {"status": "ambiguous", "candidates": ["fid", "spectrum"]}


def test_multiple_adaptations_keep_their_distinct_shared_guidance(context):
    service, snapshot = context
    study = "studies/nmr"
    for index, identifier in enumerate(["nmr-open", "nmr-fid1d"]):
        service.guides.adapt(identifier, study)
        _, adapted = service.guides._copy_path(service.guides._study(study), identifier)
        (adapted.parent / "COMMON.md").write_text(f"Unique acquisition calibration {index}")
    _, bundled, bundled_path = service.guides._guide("general-import")
    snapshot["guides"].append(
        {
            "id": "general-import",
            "steps": [{"text": text, "enabled": True} for text in bundled["steps"]],
        }
    )
    result = service.assemble(study, snapshot)
    for index, guide in enumerate(result["guides"][:2]):
        assert guide["adaptation"]["shared_guidance"] == f"Unique acquisition calibration {index}"
        assert guide["adaptation"]["common_path"].endswith(f"/{guide['id']}/COMMON.md")
        assert guide["adaptation"]["guide_path"].endswith(f"/{guide['id']}/guide.md")
    assert result["shared_guidance"] == (service.guides.assets / "COMMON.md").read_text(encoding="utf-8")
    assert result["guides"][2]["adaptation"] is None
    assert result["guides"][2]["guide"] == bundled_path.read_text(encoding="utf-8")
