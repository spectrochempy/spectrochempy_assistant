"""Independent projects keep the same study engine without managed environments."""

import json
import os
import subprocess
import sys
import zipfile
from types import SimpleNamespace

import pytest

from scpy_installer.assistant_service import StudyService
from scpy_installer.save_bridge import make_wheel
from scpy_installer.standalone import MARKER, initialize_project, main


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://elsewhere.test"}])
def test_notebook_relay_rejects_missing_or_foreign_origin(headers):
    import asyncio

    from tornado.web import HTTPError

    from scpy_installer.jupyter_notebook_agent import NotebookRelaySocket

    request = SimpleNamespace(headers=headers, protocol="http", host="localhost:8888",
                              remote_ip="127.0.0.1")
    socket = SimpleNamespace(request=request, current_user=object(), settings={"allow_origin": "*"})
    with pytest.raises(HTTPError) as error:
        asyncio.run(NotebookRelaySocket.get(socket))
    assert error.value.status_code == 403


def test_project_supports_studies_guides_and_external_data_without_installer(tmp_path):
    workspace = initialize_project(tmp_path / "My project")
    service = StudyService(workspace)
    assert service.list()["studies"] == []
    assert not (workspace.parent / ".spectrochempy-workspace.json").exists()
    assert not (workspace.parent / "env").exists()
    assert (workspace / "skills/spectrochempy-notebooks/SKILL.md").is_file()
    assert (workspace / "AGENTS.md").is_file()
    originals = tmp_path / "measurements"
    originals.mkdir()
    (originals / "unique.dat").write_bytes(b"original")
    item = service.create({"title": "Independent", "data_dir": str(originals), "link_data": False})
    assert service.list()["studies"] == [item]
    assert (originals / "unique.dat").read_bytes() == b"original"
    assert list(originals.iterdir()) == [originals / "unique.dat"]
    assert "../../skills/" in (workspace / item["folder"] / "AGENTS.md").read_text()
    from scpy_installer.guide_service import GuideService
    assert GuideService(service).list()


def test_existing_project_and_instructions_are_never_overwritten(tmp_path):
    root = tmp_path / "existing"
    workspace = initialize_project(root)
    instructions = workspace / "AGENTS.md"
    instructions.write_text("User instructions")
    with pytest.raises(ValueError, match="never overwritten"):
        initialize_project(root)
    assert instructions.read_text() == "User instructions"


def test_symlink_and_invalid_marker_cannot_adopt_another_directory(tmp_path):
    workspace = initialize_project(tmp_path / "project")
    root = workspace.parent
    original = root / MARKER
    saved = tmp_path / "marker.json"
    original.rename(saved)
    original.symlink_to(saved)
    with pytest.raises(ValueError, match="symbolic link"):
        StudyService(workspace).list()
    original.unlink()
    values = json.loads(saved.read_text())
    values["root"] = str(tmp_path / "different")
    original.write_text(json.dumps(values))
    with pytest.raises(ValueError, match="not running"):
        StudyService(workspace).list()


def test_cancel_does_not_create_project(tmp_path, monkeypatch):
    target = tmp_path / "cancelled"
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert main(["init", str(target)]) == 0
    assert not target.exists()


def test_confirmed_cli_initializes_project(tmp_path):
    target = tmp_path / "new"
    assert main(["init", str(target), "--yes"]) == 0
    assert StudyService(target / "workspace").list()["studies"] == []


def test_standalone_project_is_not_accepted_as_an_application_installation(tmp_path):
    from scpy_installer.core import read_installation

    target = tmp_path / "independent"
    initialize_project(target)
    with pytest.raises(ValueError):
        read_installation(target)


def test_incomplete_project_is_not_adopted_and_original_files_survive(tmp_path, monkeypatch):
    from scpy_installer import standalone

    monkeypatch.setattr(standalone, "project_assets", lambda: tmp_path / "missing-assets")
    target = tmp_path / "partial"
    with pytest.raises(OSError):
        initialize_project(target)
    assert not (target / MARKER).exists()
    with pytest.raises(ValueError, match="configured SpectroChemPy workspace"):
        StudyService(target / "workspace").list()
    with pytest.raises(ValueError, match="never overwritten"):
        initialize_project(target)


def test_independent_wheel_has_dependencies_cli_resources_and_no_configurator(tmp_path):
    wheel = make_wheel(tmp_path, standalone=True)
    assert wheel.name.startswith("spectrochempy_assistant_lab-")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        metadata = archive.read(next(n for n in names if n.endswith("/METADATA"))).decode()
        assert "Requires-Dist: spectrochempy" in metadata
        assert "Requires-Dist: jupyterlab>=4.6,<4.7" in metadata
        assert 'Requires-Dist: mcp>=1.30,<2; extra == "mcp"' in metadata
        assert "scpy_installer_save_bridge/jupyter_notebook_agent.py" in names
        assert "scpy_installer_save_bridge/standalone_agent.py" in names
        assert "Provides-Extra: ai" not in metadata
        assert "jupyter-ai" not in metadata
        assert any(n.endswith("/entry_points.txt") for n in names)
        assert "scpy_installer_save_bridge/project_assets/AGENTS.md" in names
        assert "scpy_installer_save_bridge/project_assets/skills/spectrochempy-notebooks/SKILL.md" in names
        assert not any(n.startswith("scpy_installer/") for n in names)
        assert any("jupyter_server_config.d/" in n for n in names)
        assert any("labextensions/" in n and "remoteEntry" in n for n in names)


def test_installed_wheel_prepares_project_and_study_outside_checkout(tmp_path):
    wheel = make_wheel(tmp_path, standalone=True)
    environment = tmp_path / "python"
    subprocess.run([sys.executable, "-m", "venv", "--system-site-packages", str(environment)], check=True)
    scripts = environment / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONNOUSERSITE"] = "1"
    subprocess.run([str(python), "-m", "pip", "install", "--no-index", "--no-deps", "--no-cache-dir", str(wheel)],
                   check=True, cwd=tmp_path, env=env, capture_output=True)
    command = scripts / ("spectrochempy-assistant-project.exe" if os.name == "nt" else "spectrochempy-assistant-project")
    project = tmp_path / "project"
    subprocess.run([str(command), "init", str(project), "--yes"], check=True, cwd=tmp_path, env=env, capture_output=True)
    result = subprocess.run([str(python), "-I", "-c", """
import json, sys
from pathlib import Path
from scpy_installer_save_bridge.assistant_service import StudyService
from scpy_installer_save_bridge.external_agent import StudyContext
service = StudyService(Path(sys.argv[1]) / 'workspace')
item = service.create({'title': 'Installed wheel'})
assert service.list()['studies'] == [item]
assert StudyContext(service.workspace, item['folder']).snapshot(include_project=True)['project']['status'] == 'no_project'
assert 'scpy_installer' not in sys.modules
print(json.dumps(item))
""", str(project)], check=True, cwd=tmp_path, env=env, capture_output=True, text=True)
    assert json.loads(result.stdout)["folder"] == "studies/installed-wheel"
    assert (project / "workspace/skills/spectrochempy-notebooks/SKILL.md").is_file()


def test_standalone_mcp_scopes_handle_and_denies_writes_by_default(tmp_path):
    import asyncio

    from scpy_installer.jupyter_notebook_agent import NotebookRelay
    from scpy_installer.standalone_agent import SavedProjectConnection, ProjectAgent, project_directory, relay_proof, write_record

    workspace = initialize_project(tmp_path / "project")
    service = StudyService(workspace)
    service.create({"title": "First"})
    service.create({"title": "Second"})
    config = project_directory(workspace.parent)
    record = config / "mcp-access.json"
    relay = ProjectAgent(workspace.parent, config, NotebookRelay(workspace, lambda: {}))
    generation, port, challenge, body = "generation", 1234, "challenge", b"{}"
    def proof(token):
        return "Bearer " + relay_proof(token, "request", generation, port, challenge, body)
    assert relay.authenticate(proof("first"), generation, port, challenge, body) is None
    write_record(record, {"token": "first"})
    grant = relay.authenticate(proof("first"), generation, port, challenge, body)
    def dispatch(request, grant):
        return asyncio.run(relay.dispatch(request, grant))
    first = dispatch({"action": "open_study", "study": "First"}, grant)
    second = dispatch({"action": "open_study", "study": "Second"}, grant)
    assert first["study_handle"] != second["study_handle"]
    relay.handles.update({str(index): relay.handles[first["study_handle"]] for index in range(510)})
    before = tuple(relay.handles)
    capabilities = dispatch({"action": "get_agent_capabilities", "study_id": first["study_id"]}, grant)
    assert capabilities["document"] == "unshared"
    assert tuple(relay.handles) == before
    with pytest.raises(ValueError, match="either a study ID or a study handle"):
        dispatch({"action": "get_agent_capabilities", "study_id": first["study_id"],
                  "handle": second["study_handle"]}, grant)
    request = {"action": "get_study_context", "handle": first["study_handle"]}
    assert (dispatch(request, grant))["study"] == "studies/first"
    with pytest.raises(ValueError, match="explicit edit permission"):
        dispatch({**request, "action": "save_notebook"}, grant)
    with pytest.raises(ValueError, match="explicit execute permission"):
        dispatch({**request, "action": "execute_cell"}, grant)
    assert (dispatch({**request, "action": "read_open_notebook"}, grant))["status"] == "notebook_unbound"
    write_record(record, {"token": "second", "edit": True})
    assert relay.authenticate(proof("first"), generation, port, challenge, body) is None
    renewed = relay.authenticate(proof("second"), generation, port, challenge, body)
    with pytest.raises(ValueError, match="handle expired"):
        dispatch(request, renewed)
    saved = SavedProjectConnection(config)
    assert saved.connect()["mode"] == "saved"
    item = saved.request("open_study", study="First")
    assert saved.request("get_study_context", handle=item["study_handle"])["study"] == "studies/first"
    assert saved.request("get_agent_capabilities", handle=item["study_handle"])["live_notebook"] is False
    record.unlink()
    with pytest.raises(RuntimeError, match="Enable local MCP"):
        saved.request("get_study_context", handle=item["study_handle"])


def test_saved_project_evidence_over_mcp_is_scoped_and_read_only(tmp_path):
    import asyncio

    mcp = pytest.importorskip("mcp")
    from mcp.client.stdio import stdio_client

    from scpy_installer.standalone_agent import run_mcp_command
    from scpy_installer.study_decisions import project_token, save_decision

    root = tmp_path / "project"
    workspace = initialize_project(root)
    service = StudyService(workspace)
    for title in ("PCA", "Empty"):
        service.create({"title": title})
    metadata = workspace / "studies/pca/study.json"
    study = json.loads(metadata.read_text())
    trial_ids = ["1" * 32, "2" * 32]
    long_output = "v002_" + "x" * 251
    datasets = {"v001_PC1": {"fingerprint": "a" * 64}, long_output: {"fingerprint": "b" * 64}}
    project = {
        "datasets": datasets,
        "trials": [
            {"id": identifier, "sha256": "c" * 64, "inputs": {}, "outputs": {key: info["fingerprint"]},
             "path": str(tmp_path / "private.pscp"), "label": "Private trial label"}
            for identifier, (key, info) in zip(trial_ids, datasets.items(), strict=True)
        ],
    }
    metadata.write_text(json.dumps({**study, "project": project}))
    decision_values = {
        "study": "studies/pca", "study_id": study["id"], "trials": trial_ids,
        "labels": {"option_1": "One PC", "option_2": "Two PCs"}, "option_id": "option_2",
        "label": "PCA comparison", "status": "provisional", "author": "Private researcher",
        "scope": "Synthetic test", "justification": str(tmp_path / "private-notes.txt"),
    }
    initial = save_decision(workspace, {**decision_values, "token": project_token(project)})
    decision_id = initial["decisions"][-1]["id"]
    run_mcp_command(root, "enable")
    parameters = mcp.StdioServerParameters(
        command=sys.executable,
        args=["-c", "import sys; from scpy_installer.standalone import main; raise SystemExit(main(sys.argv[1:]))",
              "mcp", "serve", str(root), "--saved-only"],
        env={"PYTHONPATH": os.environ.get("PYTHONPATH", "")},
    )

    async def call(client, tool, **arguments):
        response = await client.call_tool(tool, arguments)
        assert not response.isError, response.content
        return response.structuredContent or json.loads(response.content[0].text)

    def files():
        return {p.relative_to(workspace): p.read_bytes() for p in workspace.rglob("*") if p.is_file()}

    async def scenario():
        with (tmp_path / "stdio.log").open("w") as log:
            async with (
                stdio_client(parameters, errlog=log) as first_io,
                stdio_client(parameters, errlog=log) as second_io,
                mcp.ClientSession(*first_io) as first,
                mcp.ClientSession(*second_io) as second,
            ):
                await first.initialize()
                await second.initialize()
                pca = (await call(first, "open_study", study="PCA"))["study_handle"]
                empty = (await call(second, "open_study", study="Empty"))["study_handle"]
                before = files()
                cross_client = await second.call_tool("read_study_project", {"study_handle": pca, "kind": "trial"})
                assert cross_client.isError
                assert "project" not in await call(first, "get_study_context", study_handle=pca)
                summary = (await call(first, "get_study_context", study_handle=pca, include_project=True))["project"]
                assert summary["trials"]["total"] == 2 and summary["decisions"]["total"] == 1
                assert summary["project_revision"] == initial["project_token"]
                decision = await call(first, "read_study_project", study_handle=pca, kind="decision",
                                      record_id=decision_id, project_revision=summary["project_revision"])
                assert decision["record"]["selected_option"] == "option_2"
                assert decision["record"]["evidence"]["option_2"]["outputs"] == {long_output: "b" * 64}
                assert decision["record"]["evidence"]["option_2"]["trial_id"] == trial_ids[1]
                assert "Private" not in json.dumps(decision) and str(tmp_path) not in json.dumps(decision)
                trial = await call(first, "read_study_project", study_handle=pca, kind="trial",
                                   record_id=trial_ids[1], project_revision=summary["project_revision"])
                assert trial["record"]["archive_sha256"] == "c" * 64
                assert trial["record"]["outputs"] == {long_output: "b" * 64}
                assert "path" not in trial["record"] and "label" not in trial["record"]
                absent = await call(second, "read_study_project", study_handle=empty, kind="trial")
                assert absent["status"] == "no_project"
                scoped = (await call(first, "bind_study", study_id=study["id"]))["study_handle"]
                forbidden = await first.call_tool("get_study_context", {"study_handle": scoped, "include_project": True})
                assert forbidden.isError and files() == before
                updated = save_decision(workspace, {**decision_values, "token": initial["project_token"],
                                                   "decision_id": decision_id, "revision": 1, "status": "confirmed"})
                revised_files = files()
                stale = await call(first, "read_study_project", study_handle=pca, kind="decision",
                                   record_id=decision_id, project_revision=summary["project_revision"])
                assert stale["status"] == "revision_conflict" and "record" not in stale
                latest = await call(first, "read_study_project", study_handle=pca, kind="decision",
                                    record_id=decision_id, project_revision=updated["project_token"])
                assert latest["record"]["revision"] == 2 and latest["record"]["status"] == "confirmed"
                run_mcp_command(root, "revoke")
                revoked = await first.call_tool("read_study_project", {"study_handle": pca, "kind": "trial"})
                assert revoked.isError and files() == revised_files

    asyncio.run(scenario())


def test_project_capabilities_match_opaque_study_ids_without_trimming(tmp_path):
    from scpy_installer.jupyter_notebook_agent import NotebookRelay
    from scpy_installer.standalone_agent import ProjectAgent

    workspace = initialize_project(tmp_path / "project")
    service = StudyService(workspace)
    opaque_id = " synthetic-id "
    for title, study_id in (("Shared", opaque_id), ("Unshared", opaque_id.strip())):
        study = service.create({"title": title})
        metadata_path = workspace / study["folder"] / "study.json"
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        metadata["id"] = study_id
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        if title == "Shared":
            shared_notebook = study["notebook"]

    grant = {"token": "test-local-grant"}
    relay = NotebookRelay(workspace, lambda: grant)
    relay.browsers[object()] = (opaque_id, shared_notebook, grant["token"])
    agent = ProjectAgent(workspace.parent, workspace.parent / "config", relay)
    request = {"action": "get_agent_capabilities"}
    assert agent.dispatch_saved({**request, "study_id": opaque_id}, grant)["document"] == "shared"
    assert agent.dispatch_saved({**request, "study_id": opaque_id.strip()}, grant)["document"] == "unshared"
    assert not agent.handles
    bound = agent.dispatch_saved({"action": "bind_study", "study_id": opaque_id}, grant)
    assert bound["study_id"] == opaque_id
    assert agent.dispatch_saved({"action": "bind_study", "study_id": opaque_id}, grant) == bound
    with pytest.raises(ValueError, match="only permits scientific reading"):
        agent.dispatch_saved({"action": "propose_study_note", "handle": bound["study_handle"]}, grant)
    legacy = agent.dispatch_saved({"action": "open_study", "study": opaque_id, "selector": "id"}, grant)
    assert legacy["study_id"] == opaque_id.strip()


def test_scoped_live_study_reads_cell_source_without_outputs(tmp_path):
    import asyncio
    from types import SimpleNamespace

    from scpy_installer.standalone_agent import ProjectAgent

    workspace = initialize_project(tmp_path / "project")
    study = StudyService(workspace).create({"title": "Synthetic PCA"})

    async def read(_binding, _notebook, request, _grant):
        if request["action"] == "read_open_notebook":
            return {"cells": [{"index": 0, "type": "code", "outputs": ["private output"]}]}
        return {"text": "source" if request.get("output") is None else "private output"}

    agent = ProjectAgent(workspace.parent, workspace.parent / "config", SimpleNamespace(request=read))
    scoped = agent.dispatch_saved({"action": "bind_study", "study_id": study["study_id"]}, {})["study_handle"]
    legacy = agent.dispatch_saved({"action": "open_study", "study": study["study_id"], "selector": "id"}, {})["study_handle"]

    async def scenario():
        preview = {"action": "read_open_notebook"}
        cell = {"action": "read_notebook_cell", "cell": 0, "text_offset": 0}
        assert (await agent.dispatch({**preview, "handle": scoped}, {}))["cells"] == [{"index": 0, "type": "code"}]
        assert (await agent.dispatch({**preview, "handle": legacy}, {}))["cells"][0]["outputs"] == ["private output"]
        assert (await agent.dispatch({**cell, "handle": scoped}, {}))["text"] == "source"
        assert (await agent.dispatch({**cell, "handle": legacy, "output": 0}, {}))["text"] == "private output"
        with pytest.raises(ValueError, match="only permits reading cell source"):
            await agent.dispatch({**cell, "handle": scoped, "output": 0}, {})

    asyncio.run(scenario())


def test_scoped_context_reports_note_changes_during_live_round_trip(tmp_path):
    import asyncio
    from types import SimpleNamespace

    from scpy_installer.standalone_agent import ProjectAgent, project_directory, write_record

    workspace = initialize_project(tmp_path / "project")
    study = StudyService(workspace).create({"title": "Synthetic PCA"})
    notes = workspace / study["notes"]
    config = project_directory(workspace.parent)
    write_record(config / "mcp-access.json", {"token": "synthetic-project-token"})

    async def read(_binding, _notebook, _request, _grant):
        notes.write_text("Updated during live read", encoding="utf-8")
        return {"status": "open", "revision": "live-revision"}

    relay = SimpleNamespace(request=read, shared_status=lambda *_: "shared")
    agent = ProjectAgent(workspace.parent, config, relay)
    grant = agent.current_grant()
    scoped = agent.dispatch_saved({"action": "bind_study", "study_id": study["study_id"]}, grant)["study_handle"]
    initial = agent.dispatch_saved({"action": "read_study_notes", "handle": scoped}, grant)
    result = asyncio.run(agent.dispatch({"action": "get_study_context", "handle": scoped,
                                         "include_notes_revision": True, "include_live_revision": True}, grant))
    updated = agent.dispatch_saved({"action": "read_study_notes", "handle": scoped}, grant)
    assert result["live_revision"] == "live-revision"
    assert result["live_status"] == "open"
    assert result["scope_changed"] is True
    assert result["notes_revision"] == initial["notes_revision"] != updated["notes_revision"]
    assert "Updated during live read" not in str(result)


def test_saved_snapshot_rejects_notes_changed_after_their_revision_was_read(tmp_path, monkeypatch):
    from scpy_installer.external_agent import StudyContext

    workspace = initialize_project(tmp_path / "project")
    study = StudyService(workspace).create({"title": "Synthetic PCA"})
    notes = workspace / study["notes"]
    binding = StudyContext(workspace, study["folder"])
    read = binding.read_notes

    def update_notes(offset):
        page = read(offset)
        notes.write_text("Updated after reading the notes", encoding="utf-8")
        return page

    monkeypatch.setattr(binding, "read_notes", update_notes)
    with pytest.raises(ValueError, match="study changed"):
        binding.snapshot(include_notes_revision=True)


def test_saved_snapshot_omits_notes_above_the_mcp_limit(tmp_path):
    import asyncio
    from types import SimpleNamespace

    from scpy_agent.policy import StudyPolicy
    from scpy_installer.external_agent import StudyContext

    workspace = initialize_project(tmp_path / "project")
    study = StudyService(workspace).create({"title": "Synthetic PCA"})
    notes = workspace / study["notes"]
    notes.write_bytes(b"X" * (1024 * 1024 + 1))
    binding = StudyContext(workspace, study["folder"])
    snapshot = binding.snapshot(include_notes_revision=True)
    assert snapshot["notes_omitted"] is True
    assert snapshot["notes_revision"] == "oversized"
    assert "text" not in snapshot
    with pytest.raises(ValueError, match="1 MiB MCP limit"):
        binding.read_notes(0)

    async def direct_call_tool(name, arguments):
        assert name == "get_study_context"
        assert arguments["include_notes_revision"] is True
        return {**binding.snapshot(include_notes_revision=True), "study_handle": "test-handle"}

    bound = {**snapshot, "study_handle": "test-handle"}
    policy = StudyPolicy(SimpleNamespace(direct_call_tool=direct_call_tool), bound, notes=True)
    assert asyncio.run(policy.study_notes()) == {"omitted": "The saved notes exceed the local MCP read limit."}
    assert not policy.sources


def test_live_project_response_rechecks_grant_after_dispatch(tmp_path):
    import asyncio
    from types import SimpleNamespace

    from tornado.web import HTTPError

    from scpy_installer.standalone_agent import (
        LocalAgentHandler,
        ProjectAgent,
        project_directory,
        write_record,
    )

    workspace = initialize_project(tmp_path / "project")
    config = project_directory(workspace.parent)
    record = config / "mcp-access.json"
    write_record(record, {"token": "synthetic-project-token"})
    project = ProjectAgent(workspace.parent, config)
    grant = project.current_grant()

    async def rotate_during_dispatch(_request, _grant):
        write_record(record, {"token": "replacement-project-token"})
        return {"result": "saved study evidence"}

    handler = SimpleNamespace(
        challenge=lambda: "test-challenge", generation="test-generation", port=1234,
        request=SimpleNamespace(headers={}, body=b'{"action":"get_study_context"}'),
        relay=SimpleNamespace(authenticate=lambda *_: grant, dispatch=rotate_during_dispatch,
                              current_grant=project.current_grant),
        finish=lambda *_: pytest.fail("A revoked grant must not receive the reply"),
    )
    with pytest.raises(HTTPError) as denied:
        asyncio.run(LocalAgentHandler.post(handler))
    assert denied.value.status_code == 403


def test_relay_refuses_ambiguous_live_document_and_reports_detachment(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from scpy_installer.jupyter_notebook_agent import NotebookRelay

    relay = NotebookRelay(tmp_path, lambda: {"token": "generation"})
    binding = SimpleNamespace(identity="study-id")
    notebook = "studies/first/first.ipynb"
    grant = {"token": "generation"}
    target = (binding.identity, notebook, grant["token"])
    relay.browsers.update({object(): target, object(): target})
    assert relay.shared_status(binding, notebook, grant) == "ambiguous"
    assert asyncio.run(relay.request(binding, notebook, {}, grant))["status"] == "notebook_ambiguous"
    relay.browsers.clear()
    assert relay.shared_status(binding, notebook, grant) == "unshared"
    assert asyncio.run(relay.request(binding, notebook, {}, grant))["status"] == "notebook_unbound"


def test_contents_attestation_keeps_study_identity_outside_notebook(tmp_path):
    from types import SimpleNamespace
    from scpy_installer.jupyter_notebook_agent import attest_notebook_loads

    workspace = initialize_project(tmp_path / "project")
    item = StudyService(workspace).create({"title": "Original"})
    record = workspace / item["folder"] / "study.json"
    initial = json.loads(record.read_text())
    notebook = {"metadata": {}}
    replace = False

    def get(path):
        if replace:
            record.write_text(json.dumps({**initial, "id": "different-study"}))
        return {"type": "notebook", "content": notebook, "path": path.strip("/")}

    manager = SimpleNamespace(get=get)
    attest_notebook_loads(manager, workspace)
    assert manager.get("/" + item["notebook"])["scpy_study_id"] == initial["id"]
    assert notebook == {"metadata": {}}
    replace = True
    assert "scpy_study_id" not in manager.get(item["notebook"])


def test_standalone_exact_id_wins_over_another_study_folder_alias(tmp_path):
    from scpy_installer.external_agent import StudyContext
    from scpy_installer.standalone_agent import ProjectAgent

    workspace = initialize_project(tmp_path / "project")
    service = StudyService(workspace)
    first = service.create({"title": "First"})
    identity = StudyContext(workspace, first["folder"]).identity
    service.create({"title": identity})
    relay = ProjectAgent(workspace.parent, workspace.parent / "config")
    item = relay.dispatch_saved({"action": "open_study", "study": identity, "selector": "id"}, {})
    assert item["study"] == first["folder"]
    (workspace / first["folder"]).rename(tmp_path / "archived-first")
    with pytest.raises(ValueError, match="exact study ID"):
        relay.dispatch_saved({"action": "open_study", "study": identity, "selector": "id"}, {})


def test_standalone_note_proposal_preserves_existing_notes(tmp_path):
    from scpy_installer.external_agent import StudyContext
    from scpy_installer.standalone_agent import ProjectAgent

    workspace = initialize_project(tmp_path / "project")
    study = StudyService(workspace).create({"title": "First"})
    context = StudyContext(workspace, study["folder"])
    relay = ProjectAgent(workspace.parent, workspace.parent / "config")
    item = relay.dispatch_saved({"action": "open_study", "study": context.identity, "selector": "id"}, {})
    notes = context.read_notes(0)
    request = {"action": "propose_study_note", "handle": item["study_handle"],
               "expected_notes_revision": notes["notes_revision"], "text": "Inspect the baseline.",
               "reference_kind": "step", "reference": "PCA"}
    proposal = relay.dispatch_saved(request, {})
    assert proposal["study"] == study["folder"]
    assert "Agent suggestion" in proposal["entry"] and "Reference (step): PCA" in proposal["entry"]
    assert context.read_notes(0) == notes
    assert relay.dispatch_saved({**request, "expected_notes_revision": "stale"}, {})["status"] == "revision_conflict"


@pytest.mark.parametrize("action,right", [("insert_cell", "edit"), ("update_cell", "edit"), ("execute_cell", "execute")])
def test_browser_precommit_checks_unchanged_grant_and_unique_share(tmp_path, action, right):
    from types import SimpleNamespace
    from scpy_installer.jupyter_notebook_agent import NotebookRelay, NotebookRelaySocket

    grant = {"token": "initial", right: True}
    relay = NotebookRelay(tmp_path, lambda: grant)
    notebook = "studies/first/first.ipynb"
    binding = SimpleNamespace(identity="first", notebook_target=lambda: {"notebook": notebook})
    answers = []

    class Peer:
        settings = {"scpy_notebook_relay": relay}
        write_message = staticmethod(answers.append)

    peer = Peer()
    target = (binding.identity, notebook, "initial")
    relay.browsers[peer] = target
    future = SimpleNamespace(done=lambda: False)
    relay.pending["call"] = (peer, future, "initial", action, binding, notebook)
    authorize = json.dumps({"id": "call", "authorize": True})
    NotebookRelaySocket.on_message(peer, authorize)
    duplicate = object()
    relay.browsers[duplicate] = target
    NotebookRelaySocket.on_message(peer, authorize)
    relay.browsers.pop(duplicate)
    grant["token"] = "renewed"
    NotebookRelaySocket.on_message(peer, authorize)
    assert [item["allow"] for item in answers] == [True, False, False]


@pytest.mark.parametrize("peer_behavior", ["wrong-proof", "close-after-proof", "wrong-reply"])
def test_standalone_mcp_authenticates_the_listener_and_reply(tmp_path, peer_behavior):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread

    from scpy_installer.standalone_agent import ProjectConnection, relay_proof, write_record

    requests = []
    token = "local-test-grant"
    generation = "test-generation"

    class DifferentListener(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def send_json(self, body, **headers):
            payload = json.dumps(body).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            requests.append("GET")
            challenge = self.headers["X-Scpy-Challenge"]
            expected = relay_proof(token, "peer", generation, self.server.server_port, challenge)
            if peer_behavior == "close-after-proof":
                self.close_connection = True
                self.send_json({"proof": expected}, Connection="close")
            else:
                self.send_json({"proof": expected if peer_behavior == "wrong-reply" else "unrelated"})

        def do_POST(self):
            requests.append("POST")
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_json({"result": {"status": "fabricated"}})

    with ThreadingHTTPServer(("127.0.0.1", 0), DifferentListener) as endpoint:
        worker = Thread(target=endpoint.serve_forever)
        worker.start()
        try:
            write_record(tmp_path / "mcp-access.json", {"token": token})
            write_record(tmp_path / "mcp-endpoint.json", {"port": endpoint.server_port, "generation": generation})
            client = ProjectConnection(tmp_path)
            with pytest.raises(RuntimeError, match="Start local JupyterLab"):
                client.request("update_cell", source="The notebook source is private.")
            assert requests == (["GET", "POST"] if peer_behavior == "wrong-reply" else ["GET"])
            (tmp_path / "mcp-access.json").unlink()
            requests.clear()
            with pytest.raises(RuntimeError, match="disabled or was revoked"):
                client.request("update_cell", source="The notebook source is private.")
            assert requests == []
        finally:
            endpoint.shutdown()
            worker.join()
