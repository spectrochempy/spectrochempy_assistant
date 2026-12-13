import asyncio
import hashlib
import json

import pytest

pytest.importorskip("jupyter_server")
from jupyter_server.services.contents.largefilemanager import AsyncLargeFileManager
from nbformat.sign import NotebookNotary
from nbformat.v4 import new_code_cell, new_notebook
from tornado.web import HTTPError

from scpy_installer.notebook_save import ConditionalNotebookSave


@pytest.fixture
def study(tmp_path):
    folder = tmp_path / "studies" / "Trial FTIR"
    folder.mkdir(parents=True)
    path = folder / "test.ipynb"
    record = folder / "study.json"
    record.write_text(json.dumps({"id": "trial", "notebook": path.name}), encoding="utf-8")
    initial = json.dumps(new_notebook(cells=[new_code_cell("initial")]))
    path.write_text(initial, encoding="utf-8")
    manager = AsyncLargeFileManager(root_dir=str(tmp_path), notary=NotebookNotary(db_file=":memory:", data_dir=str(tmp_path)))
    return ConditionalStudySave(path, record, manager, initial)


class ConditionalStudySave:
    def __init__(self, path, record, manager, initial):
        self.path = path
        self.record = record
        self.manager = manager
        self.guard = ConditionalNotebookSave(manager)
        self.initial_hash = hashlib.sha256(initial.encode()).hexdigest()

    def save(self):
        model = {"type": "notebook", "content": new_notebook(cells=[new_code_cell("manual and agent draft")])}
        return asyncio.run(self.guard.save(self.path, model, self.initial_hash, "sha256", "trial"))


def test_native_save_returns_the_digest_of_its_own_write(study):
    result = study.save()
    assert result["hash"] == hashlib.sha256(study.path.read_bytes()).hexdigest()
    assert result["hash_algorithm"] == "sha256"
    assert "manual and agent draft" in study.path.read_text()


@pytest.mark.parametrize("event", ["edit", "delete", "replace_study"])
def test_conflict_detected_at_native_write_boundary(study, monkeypatch, event):
    def peer_change(*_):
        if event == "edit":
            study.path.write_text("external edit", encoding="utf-8")
        elif event == "delete":
            study.path.unlink()
        else:
            study.record.write_text(json.dumps({"id": "replacement", "notebook": study.path.name}), encoding="utf-8")

    monkeypatch.setattr(study.manager, "check_and_sign", peer_change)
    with pytest.raises(HTTPError, match="409"):
        study.save()
    if event == "edit":
        assert study.path.read_text() == "external edit"
    elif event == "delete":
        assert not study.path.exists()
    else:
        assert "manual and agent draft" not in study.path.read_text()


def test_two_requests_with_same_disk_version_cannot_both_save(study):
    async def both():
        def save(source):
            model = {"type": "notebook", "content": new_notebook(cells=[new_code_cell(source)])}
            return study.guard.save(study.path, model, study.initial_hash, "sha256", "trial")

        return await asyncio.gather(save("first draft"), save("second draft"), return_exceptions=True)

    outcomes = asyncio.run(both())
    assert sum(isinstance(item, dict) for item in outcomes) == 1
    error = next(item for item in outcomes if isinstance(item, Exception))
    assert isinstance(error, HTTPError) and error.status_code == 409
