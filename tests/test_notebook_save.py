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
    manager = AsyncLargeFileManager(root_dir=str(tmp_path), delete_to_trash=False,
                                    notary=NotebookNotary(db_file=":memory:", data_dir=str(tmp_path)))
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


def test_contents_upload_cannot_interleave_with_notebook_write(study, monkeypatch):
    from jupyter_server.services.contents import fileio
    import nbformat

    async def both():
        started = asyncio.Event()
        resume = asyncio.Event()
        original = fileio.run_sync

        async def hold_write(function, *args, **kwargs):
            if getattr(function, "func", None) is nbformat.write:
                started.set()
                await resume.wait()
            return await original(function, *args, **kwargs)

        monkeypatch.setattr(fileio, "run_sync", hold_write)
        notebook = {"type": "notebook", "content": new_notebook(cells=[new_code_cell("agent")])}
        peer = json.dumps(new_notebook(cells=[new_code_cell("longer upload " * 128)]))
        relative = study.path.relative_to(study.manager.root_dir).as_posix()
        guarded = asyncio.create_task(study.guard.save(study.path, notebook, study.initial_hash, "sha256", "trial"))
        await asyncio.wait_for(started.wait(), 3)
        upload = asyncio.create_task(study.manager.save({"type": "file", "format": "text", "content": peer}, relative))
        read = asyncio.create_task(study.manager.get(relative, content=True))
        try:
            await asyncio.sleep(.05)
            assert not upload.done()
            assert not read.done()
        finally:
            resume.set()
        result, _, current = await asyncio.gather(guarded, upload, read)
        assert result["hash"] != hashlib.sha256(peer.encode()).hexdigest()
        assert current["content"]["cells"][0]["source"] == "longer upload " * 128
        assert study.path.read_text() == peer

    asyncio.run(both())


def test_continued_upload_blocks_guard_even_when_first_chunk_matches_disk(study):
    async def interrupted_upload():
        relative = study.path.relative_to(study.manager.root_dir).as_posix()
        original = study.path.read_text()
        await study.manager.save({"type": "file", "format": "text", "content": original, "chunk": 1}, relative)
        model = {"type": "notebook", "content": new_notebook()}
        with pytest.raises(HTTPError, match="still in progress"):
            await study.guard.save(study.path, model, study.initial_hash, "sha256", "trial")
        await study.manager.save({"type": "file", "format": "text", "content": "", "chunk": -1}, relative)
        await study.guard.save(study.path, model, study.initial_hash, "sha256", "trial")

    asyncio.run(interrupted_upload())


@pytest.mark.parametrize("operation", ["create", "restore", "copy"])
def test_checkpoints_and_study_copies_wait_for_a_guarded_write(study, monkeypatch, operation):
    from jupyter_server.services.contents import fileio
    import nbformat

    async def both():
        relative = study.path.relative_to(study.manager.root_dir).as_posix()
        before = await study.manager.create_checkpoint(relative)
        (study.path.parents[2] / "copies").mkdir()
        writing = asyncio.Event()
        resume = asyncio.Event()
        original = fileio.run_sync

        async def hold_write(function, *args, **kwargs):
            if getattr(function, "func", None) is nbformat.write:
                writing.set()
                await resume.wait()
            return await original(function, *args, **kwargs)

        monkeypatch.setattr(fileio, "run_sync", hold_write)
        notebook = {"type": "notebook", "content": new_notebook(cells=[new_code_cell("guarded draft")])}
        save = asyncio.create_task(study.guard.save(study.path, notebook, study.initial_hash, "sha256", "trial"))
        await asyncio.wait_for(writing.wait(), 3)
        if operation == "create":
            checkpoint = asyncio.create_task(study.manager.create_checkpoint(relative))
        elif operation == "restore":
            checkpoint = asyncio.create_task(study.manager.restore_checkpoint(before["id"], relative))
        else:
            checkpoint = asyncio.create_task(study.manager.copy("studies/Trial FTIR", "copies"))
        try:
            await asyncio.sleep(.05)
            assert not checkpoint.done()
        finally:
            resume.set()
        _, after = await asyncio.gather(save, checkpoint)
        if operation == "create":
            await study.manager.restore_checkpoint(after["id"], relative)
        if operation == "copy":
            relative = after["path"] + "/" + study.path.name
        final = await study.manager.get(relative, content=True)
        assert final["content"]["cells"][0]["source"] == ("initial" if operation == "restore" else "guarded draft")

    asyncio.run(both())


@pytest.mark.parametrize("retire", ["rename", "delete"])
def test_replacement_does_not_inherit_interrupted_upload(study, retire):
    async def replace():
        relative = study.path.relative_to(study.manager.root_dir).as_posix()
        original = study.path.read_text()
        await study.manager.save({"type": "file", "format": "text", "content": original, "chunk": 1}, relative)
        if retire == "rename":
            await study.manager.rename(relative, relative + ".partial")
        else:
            await study.manager.delete(relative)
        fresh = relative + ".fresh"
        await study.manager.save({"type": "file", "format": "text", "content": original}, fresh)
        await study.manager.rename(fresh, relative)
        model = {"type": "notebook", "content": new_notebook(cells=[new_code_cell("fresh draft")])}
        await study.guard.save(study.path, model, study.initial_hash, "sha256", "trial")
        assert "fresh draft" in study.path.read_text()

    asyncio.run(replace())
