"""Protect shared packages and validate individual maintenance operations."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scpy_installer import management
from scpy_installer import startup


def test_plugin_update_constrains_other_packages_only(tmp_path):
    (tmp_path / "checks").mkdir()
    commands = []
    mutation_started = []
    runner = SimpleNamespace(run_command=lambda command, env: commands.append([str(part) for part in command]))
    management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "PyPI"}, "update", None, Path("uv"), runner, {}, {"packages": [
        {"name": "my-plugin", "version": "1.0"}, {"name": "spectrochempy", "version": "1.4.0"}, {"name": "numpy", "version": "2.4.0"},
    ]}, lambda: mutation_started.append(len(commands)))
    assert (tmp_path / "checks" / "requirements-before-update.txt").read_text() == "spectrochempy==1.4.0\nnumpy==2.4.0\n"
    assert mutation_started == [1]
    assert "--dry-run" in commands[0]
    assert "--upgrade-package" in commands[1]
    assert commands[1][-1] == "my-plugin"
    assert commands[2][3:5] == ["check", "--python"]


def test_required_plugin_cannot_be_removed(tmp_path):
    runner = SimpleNamespace(run_command=lambda *args: pytest.fail("Must not uninstall"))
    with pytest.raises(ValueError, match="required by: another-plugin"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "dependents": ["another-plugin"]}, "uninstall", None, Path("uv"), runner, {}, {}, lambda: pytest.fail("Must not mutate"))


def test_protected_core_package_cannot_be_managed_as_plugin(tmp_path):
    with pytest.raises(ValueError, match="Core workspace"):
        management._manage_plugin(tmp_path, {"id": "spectrochempy"}, "uninstall", None, None, None, {}, {}, lambda: pytest.fail("Must not mutate"))


def test_wheel_update_requires_explicit_replacement(tmp_path):
    with pytest.raises(ValueError, match="replacement"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "wheel"}, "update", None, None, None, {}, {}, lambda: pytest.fail("Must not mutate"))


def test_replacement_project_must_match_selected_distribution(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nname="other-plugin"\n[project.entry-points."spectrochempy.plugins"]\nx="x:Plugin"\n')
    with pytest.raises(ValueError, match="same distribution"):
        management._manage_plugin(tmp_path, {"id": "my-plugin", "source": "project"}, "update", str(tmp_path), None, None, {}, {}, lambda: pytest.fail("Must not mutate"))






def test_startup_reports_early_exit(tmp_path):
    with pytest.raises(RuntimeError, match="stopped during startup"):
        startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: 1), 0)


def test_startup_timeout_keeps_process_running(tmp_path):
    with pytest.raises(TimeoutError, match="left running"):
        startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: None), 0, timeout=0)


def test_startup_ignores_stale_or_unrelated_server_and_waits_for_status(tmp_path, monkeypatch):
    runtime = tmp_path / "config" / "runtime"
    runtime.mkdir(parents=True)
    (runtime / "jpserver-123.json").write_text(json.dumps({"root_dir": str(tmp_path / "workspace"), "hostname": "127.0.0.1", "port": 8889, "token": "test-only-token"}))
    requests = []

    class Response:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def open_status(request, **kwargs):
        requests.append(request)
        return Response()

    monkeypatch.setattr("scpy_installer.launcher.urllib.request.urlopen", open_status)
    assert startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: None), 0) == "http://127.0.0.1:8889/lab"
    assert requests[0].full_url.endswith("/api/status")


def test_password_startup_uses_public_version_probe_without_disclosing_password(tmp_path,monkeypatch):
    runtime=tmp_path/'config/runtime';runtime.mkdir(parents=True)
    (runtime/'jpserver-1.json').write_text(json.dumps({'root_dir':str(tmp_path/'workspace'),'hostname':'127.0.0.1','port':8890,'token':'','password':True}))
    from io import BytesIO
    class Response(BytesIO):
        status=200
    urls=[]
    def public_version(request,**kwargs):
        urls.append(request.full_url)
        return Response(b'{"version":"2.21.1"}')
    monkeypatch.setattr("scpy_installer.launcher.urllib.request.urlopen", public_version)
    assert startup.wait_for_jupyter(tmp_path,SimpleNamespace(poll=lambda:None),0)=='http://127.0.0.1:8890/lab'
    assert urls==['http://127.0.0.1:8890/api']


def test_controller_waits_for_startup_lock_release_after_server_readiness(tmp_path, monkeypatch):
    from scpy_installer import launcher, recovery, startup

    lock = recovery.take_lock(tmp_path)
    slept = []

    def unlock(delay):
        slept.append(delay)
        recovery.release_lock(lock)

    monkeypatch.setattr(launcher, "wait_for_jupyter", lambda *args, **kwargs: "http://127.0.0.1:8890/lab")
    monkeypatch.setattr(startup.time, "sleep", unlock)
    assert startup.wait_for_jupyter(tmp_path, SimpleNamespace(poll=lambda: None), 0) == "http://127.0.0.1:8890/lab"
    assert slept
    assert not lock.exists()
