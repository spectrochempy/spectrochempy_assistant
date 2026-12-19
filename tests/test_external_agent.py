import json

import pytest

from scpy_installer.external_agent import StudyContext
from scpy_installer.study_files import create_study_files


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path.resolve()
    workspace = root / "workspace"
    workspace.mkdir()
    (root / ".spectrochempy-workspace.json").write_text(json.dumps({
        "kind": "spectrochempy-workspace-prototype-v1",
        "id": "a" * 32, "root": str(root), "status": "ready",
    }))
    create_study_files(workspace, "First study", [])
    create_study_files(workspace, "Second study", [])
    return root


def test_agent_stays_bound_to_original_study(workspace):
    root = workspace / "workspace"
    binding = StudyContext(root, "studies/first-study")
    other = StudyContext(root, "studies/second-study")
    assert binding.snapshot()["kernel_state"] == "not_inspected"
    assert binding.snapshot()["notebook"] == "studies/first-study/first-study.ipynb"
    assert other.snapshot()["study_id"] != binding.identity
    with pytest.raises(ValueError, match="study has changed"):
        StudyContext(root, "studies/second-study", binding.identity)
    record = binding.folder / "study.json"
    data = json.loads(record.read_text())
    record.write_text(json.dumps({**data, "id": "b" * 32}))
    with pytest.raises(ValueError, match="study has changed"):
        binding.snapshot()


def test_external_instructions_stay_with_saved_study(workspace):
    context = StudyContext(workspace / "workspace", "studies/first-study").snapshot()
    assert "Saved context does not establish which objects are loaded" in context["instructions"]
    assert "Use the existing Jupyter notebook tools" not in context["instructions"]


def test_notebook_target_is_available_with_invalid_saved_guides(workspace):
    binding = StudyContext(workspace / "workspace", "studies/first-study")
    (binding.folder / "assistant-context.local.json").write_text("{")
    assert binding.notebook_target()["notebook"] == "studies/first-study/first-study.ipynb"
    with pytest.raises(ValueError):
        binding.snapshot()


def test_workflow_read_retains_order_step_indices_and_study_revision(workspace):
    root = workspace / "workspace"
    first = StudyContext(root, "studies/first-study")
    second = StudyContext(root, "studies/second-study")
    record = first.context.save_context(first.study, {
        "writer": "a" * 36, "sequence": 1, "revision": 0,
        "guides": [
            {"id": "general-pca", "progress": {"step-1": "done"}, "steps": [
                {"text": "Skip this instruction", "enabled": False},
                {"text": "Inspect the PCA scores", "enabled": True},
            ]},
            {"id": "general-pls", "steps": [{"text": "Check sample alignment", "enabled": True}]},
        ],
    })
    reloaded = StudyContext(root, first.study, first.identity).snapshot()
    assert reloaded["context_revision"] == record["revision"]
    assert [item["id"] for item in reloaded["workflow"]] == ["general-pca", "general-pls"]
    assert reloaded["workflow"][0]["progress"] == {"step-1": "done"}
    assert reloaded["workflow"][0]["active_steps"] == [{"index": 1, "text": "Inspect the PCA scores"}]
    assert reloaded["workflow"][0]["steps"][0]["enabled"] is False
    assert reloaded["guides"][0]["steps"] == ["Inspect the PCA scores"]
    assert reloaded["focus"] is None
    assert second.snapshot()["workflow"] == []


def test_read_study_notes_pages_saved_text_and_detects_a_new_revision(workspace):
    binding = StudyContext(workspace / "workspace", "studies/first-study")
    path = binding.guides.studies.workspace / binding.notebook_target()["notes"]
    original = "é" * 8001
    path.write_text(original, encoding="utf-8")
    page = binding.read_notes(0)
    tail = binding.read_notes(page["next_offset"])
    assert page["text"] + tail["text"] == original
    assert page["notes_revision"] == tail["notes_revision"]
    assert tail["next_offset"] is None
    path.write_text("Edited by the researcher", encoding="utf-8")
    assert binding.read_notes(0)["notes_revision"] != page["notes_revision"]
    with pytest.raises(ValueError, match="non-negative"):
        binding.read_notes(-1)


def test_workflow_preview_reorders_and_rejects_stale_revisions_without_writing(workspace):
    study = StudyContext(workspace / "workspace", "studies/first-study")
    pca = {"id": "general-pca", "steps": [{"text": "Researcher edit", "enabled": True}]}
    pls = {"id": "general-pls", "steps": [{"text": "Check components", "enabled": True}]}
    study.context.save_context(study.study, {
        "writer": "a" * 36, "sequence": 1, "revision": 0, "guides": [pca, pls],
    })
    path = study.folder / "assistant-context.local.json"
    original = path.read_bytes()
    proposed = study.preview_workflow(1, [pls, pca])
    assert proposed["status"] == "preview"
    assert [entry["id"] for entry in proposed["after"]] == ["general-pls", "general-pca"]
    assert proposed["after"][1]["steps"] == pca["steps"]
    assert study.preview_workflow(0, [pls])["status"] == "revision_conflict"
    assert path.read_bytes() == original


def test_workflow_preview_enforces_the_panel_save_limit(workspace):
    study = StudyContext(workspace / "workspace", "studies/first-study")
    guide = {"id": "general-pca", "steps": [{"text": "a" * 1950, "enabled": True}] * 32}
    with pytest.raises(ValueError, match="too large to save"):
        study.preview_workflow(0, [guide])
    assert not (study.folder / "assistant-context.local.json").exists()


def test_agent_sees_the_focused_occurrence_and_original_step_index(workspace):
    study = StudyContext(workspace / "workspace", "studies/first-study")
    instance = "734ef55d-c785-433a-90d5-b92dc59fdbda"
    method = {"id": "general-pca", "steps": [
        {"text": "Disabled", "enabled": False}, {"text": "Compare scores", "enabled": True},
    ]}
    study.context.save_context(study.study, {
        "writer": "a" * 36, "sequence": 1, "revision": 0,
        "guides": [method, {**method, "instance": instance, "target": "step-1"}],
    })
    state = study.snapshot()
    assert state["focus"]["instance"] == instance
    assert state["focus"]["label"] == "Compare scores"
    assert state["workflow"][1]["active_steps"][0]["index"] == 1


def test_desktop_mcp_reports_and_refreshes_selection(monkeypatch):
    import asyncio
    from unittest.mock import Mock

    from scpy_installer.connected_agent import serve_connection

    mcp = pytest.importorskip("mcp.server.fastmcp")
    servers = []
    monkeypatch.setattr(mcp.FastMCP, "run", lambda self, transport: servers.append(self))
    assistant = Mock()
    assistant.connect.return_value = {"status": "connected", "workspace_selected": True}
    selected = {"status": "selected", "study_id": "ftir"}
    assistant.request.side_effect = [selected, {"status": "none"}, RuntimeError("older desktop")]
    serve_connection(assistant)
    serve_connection(assistant, desktop=False)

    async def verify():
        desktop, standalone = servers
        for server in servers:
            descriptions = {t.name: t.description for t in await server.list_tools()}
            assert "public SpectroChemPy API" in server.instructions
            assert "scp.Coord.linspace" in descriptions["insert_cell"]
            assert "public SpectroChemPy API" in descriptions["update_cell"]
        tools = {tool.name for tool in await standalone.list_tools()}
        assert "propose_study_workflow" not in tools
        assert "propose_study_workflow" in {tool.name for tool in await desktop.list_tools()}
        assert "get_active_context" not in tools
        assert "get_active_context" in {tool.name for tool in await desktop.list_tools()}

        async def call(name):
            result = await desktop.call_tool(name, {})
            content = result[0] if isinstance(result, tuple) else result
            return json.loads(content[0].text)

        assert (await call("connect_assistant"))["active_context"] == selected
        assert await call("get_active_context") == {"status": "none"}
        assert (await call("connect_assistant"))["active_context"] == {"status": "unavailable"}
        assert all(args.args == ("get_active_context",) for args in assistant.request.call_args_list)

    asyncio.run(verify())


def test_run_history_is_bound_read_only_and_preserves_expressions(workspace):
    from scpy_installer.study_variants import code_variants

    root = workspace / "workspace"
    study = StudyContext(root, "studies/first-study")
    target = study.notebook_target()

    def archive(source):
        payload = {**target, "cell": "~"}
        revision = code_variants(root, dict(payload, action="run_index"))["revision"]
        cell = dict(id="unique", count=1, source=source, outputs=[{"text": "x"*5000, "png": "invalid"}])
        code_variants(root, dict(payload, action="snapshot", revision=revision, cells=[cell]))

    def query(action, **args):
        return study.run_history(dict(action=action, **args))

    assert query("list_notebook_runs")["total"] == 0
    archive("model = scp.Baseline(order=2)")
    archive("model = scp.Baseline(order=k)")
    path = study.folder / "workflow-runs.local.json"
    previous = path.read_bytes()
    keys = [v["run_id"] for v in query("list_notebook_runs")["runs"]]
    compared = query("compare_notebook_runs", run_ids=keys)
    assert compared["changed_or_missing_source_ids"] == ["unique"]
    assert compared["runs"][0]["cells"][0]["written_calls"][0]["arguments"] == ["order=k"]
    assert compared["inputs_verified"] is False
    assert query("list_notebook_runs", scope="linked")["total"] == 0
    item = query("read_notebook_run", run_id=keys[0])
    assert item["png_omitted"] and item["png"] is None
    assert item["next_text_offset"] == 4000
    assert len(query("read_notebook_run", run_id=keys[0], text_offset=4000)["text"]) == 1000
    for invalid in ("../escape", keys[0]+"a", ""):
        with pytest.raises(ValueError):
            query("read_notebook_run", run_id=invalid)
    with pytest.raises(ValueError):
        query("compare_notebook_runs", run_ids=[keys[0], keys[0]])
    other = StudyContext(root, "studies/second-study")
    with pytest.raises(ValueError):
        other.run_history(dict(action="read_notebook_run", run_id=keys[0]))
    assert path.read_bytes() == previous
    archive("%matplotlib inline")
    assert query("read_notebook_run", run_id=keys[1])["source"].endswith("order=2)")
    latest = query("list_notebook_runs")["runs"][0]
    assert query("read_notebook_run", run_id=latest["run_id"])["written_calls"] is None
    deleted = path.with_suffix(".old")
    path.rename(deleted)
    path.symlink_to(deleted)
    with pytest.raises(ValueError):
        query("list_notebook_runs")


def test_full_model_summary_beyond_compare_preview(workspace):
    from scpy_installer.study_variants import code_variants

    root = workspace / "workspace"
    study = StudyContext(root, "studies/first-study")
    payload = {**study.notebook_target(), "cell": "~"}
    cells = [dict(id=str(i), count=i+1, source="model.fit(X, y)", outputs=[]) for i in range(17)]
    cells[-1]["analysis"] = "PLS " + "x"*3000
    revision = code_variants(root, dict(payload, action="run_index"))["revision"]
    code_variants(root, dict(payload, action="snapshot", revision=revision, cells=cells))
    key = study.run_history(dict(action="list_notebook_runs"))["runs"][0]["run_id"]
    item = study.run_history(dict(action="read_notebook_run", run_id=key, cell_index=16))
    assert item["analysis"] == cells[-1]["analysis"]


def test_reviewed_workflow_is_revision_and_identity_bound(workspace):
    from scpy_installer.active_context import ContextConflict

    root = workspace / "workspace"
    first = StudyContext(root, "studies/first-study")
    second = StudyContext(root, "studies/second-study")
    notebook = root / first.notebook_target()["notebook"]
    original = notebook.read_bytes()
    pca = {"id": "general-pca", "steps": [{"text": "Researcher edit", "enabled": True}]}
    pls = {"id": "general-pls", "target": "step-0", "steps": [{"text": "Check components", "enabled": True}]}
    first.context.save_context(first.study, {
        "writer": "a" * 36, "sequence": 1, "revision": 0, "guides": [pca], "excluded_cells": ["x"],
    })
    proposal = first.preview_workflow(1, [pca, pls])
    request = {
        "writer": "b" * 36, "sequence": 1, "revision": 1, "guides": proposal["after"],
        "workflow_proposal": {key: proposal[key] for key in ("study_id", "notebook")},
    }
    with pytest.raises(ContextConflict):
        second.context.save_context(second.study, {**request, "revision": 0})
    saved = first.context.save_context(first.study, request)
    assert saved["manual_workflow"] and saved["excluded_cells"] == ["x"]
    with pytest.raises(ContextConflict):
        first.context.save_context(first.study, {**request, "sequence": 2, "guides": []})
    fresh = StudyContext(root, first.study).snapshot()
    assert [g["id"] for g in fresh["workflow"]] == ["general-pca", "general-pls"]
    assert fresh["workflow"][0]["steps"] == pca["steps"]
    assert fresh["workflow"][1]["target"] == "step-0"
    assert second.snapshot()["workflow"] == []
    assert notebook.read_bytes() == original
