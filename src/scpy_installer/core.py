"""Install an isolated workspace; never replace an existing directory's contents."""

import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import uuid
from contextlib import suppress
from datetime import UTC
from datetime import datetime
from pathlib import Path

from scpy_installer.launcher import CONTROLLER_STARTUP
from scpy_installer.launcher import python_path
from scpy_installer.launcher import workspace_environment
from scpy_installer.private_git import remove_private_git
from scpy_installer.save_bridge import ensure_save_bridge
from scpy_installer.versions import build_development
from scpy_installer.versions import download_github
from scpy_installer.versions import validate_selection
from scpy_installer.windows_shell import batch_script

MARKER = ".spectrochempy-workspace.json"
KIND = "spectrochempy-workspace-prototype-v1"
ASSETS = Path(__file__).parent / "assets"
RUNTIME_INSTALL_OPTIONS = ["--only-binary", ":all:"]


def default_root():
    return Path.home() / "SpectroChemPy-Workspace"


def clean_environment():
    env = dict(os.environ)
    for name in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
        env.pop(name, None)
    if getattr(sys, "frozen", False):
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        else:
            env.pop("LD_LIBRARY_PATH", None)
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.SetDllDirectoryW(None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    return env


def uv_binary():
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "bin" / ("uv.exe" if sys.platform == "win32" else "uv")
    found = shutil.which("uv")
    if found:
        return Path(found)
    raise RuntimeError("uv is missing. Install the build profile or use the standalone installer.")


def validate_destination(value):
    raw = Path(value).expanduser().absolute()
    if any(char in str(raw) for char in ("\n", "\r", "\x00")):
        raise ValueError("The path contains an unsupported character.")
    if raw.is_symlink():
        raise ValueError("Choose a real directory, not a symbolic link.")
    root = raw.resolve()
    if root == Path(root.anchor) or root == Path.home().resolve():
        raise ValueError("Choose a new subdirectory dedicated to SpectroChemPy.")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise ValueError("This folder is not empty. Choose a new folder; nothing will be overwritten.")
    return root


def desktop_exec(arguments):
    result = []
    for argument in arguments:
        text = str(argument).replace("%", "%%")
        for char in ("\\", '"', "`", "$"):
            text = text.replace(char, "\\" + char)
        result.append('"' + text.replace("\\", "\\\\") + '"')
    return " ".join(result)


def linux_menu_path(installation_id):
    data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return data / "applications" / f"spectrochempy-workspace-{installation_id}.desktop"


def write_launchers(root, installation_id, menu_shortcut):
    command = [str(python_path(root)), str(root / "start.py")]
    if sys.platform == "win32":
        (root / "Launch SpectroChemPy Assistant.cmd").write_text(
            batch_script(command), encoding="utf-8", newline=""
        )
    elif sys.platform == "darwin":
        path = root / "Launch SpectroChemPy Assistant.command"
        path.write_text("#!/bin/sh\nexec " + shlex.join(command) + "\n", encoding="utf-8")
        path.chmod(0o755)
    else:
        icon = root / "bin/scpy.png"
        if icon.parent.is_symlink() or icon.is_symlink():
            raise ValueError("The launcher icon must remain in the managed workspace")
        icon.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ASSETS / "scpy.png", icon)
        icon_value = str(icon).replace("\\", "\\\\")
        content = (
            "[Desktop Entry]\nType=Application\nName=SpectroChemPy Assistant\n"
            "Comment=SpectroChemPy notebooks and optional AI assistance\n"
            f"Exec={desktop_exec(command)}\n"
            f"Icon={icon_value}\nStartupWMClass=Spectrochempyassistant\n"
            "Terminal=false\nCategories=Science;\n"
        )
        path = root / "Launch SpectroChemPy Assistant.desktop"
        path.write_text(content, encoding="utf-8")
        path.chmod(0o755)
        script = root / "Launch SpectroChemPy Assistant.sh"
        script.write_text("#!/bin/sh\nexec " + shlex.join(command) + "\n", encoding="utf-8")
        script.chmod(0o755)
        if menu_shortcut:
            menu = linux_menu_path(installation_id)
            menu.parent.mkdir(parents=True, exist_ok=True)
            with menu.open("x", encoding="utf-8") as handle:
                handle.write(content)


def welcome_notebook():
    notebook = json.loads((ASSETS / "Welcome.ipynb").read_text(encoding="utf-8"))
    notebook["metadata"] = {
        "kernelspec": {"name": "spectrochempy", "language": "python", "display_name": "SpectroChemPy"},
        "language_info": {"name": "python"},
    }
    for cell in notebook["cells"]:
        cell.setdefault("metadata", {}).pop("execution", None)
        if cell["cell_type"] == "code":
            cell.update({"execution_count": None, "outputs": []})
    return notebook


def write_workspace_templates(root):
    workspace = root / "workspace"
    targets = [workspace / name for name in ("AGENTS.md", "Welcome.ipynb", "skills")]
    if any(path.exists() or path.is_symlink() for path in targets):
        raise ValueError("Workspace templates already exist; existing guidance and notebooks will not be overwritten")
    (workspace / "data").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / "AGENTS.md", workspace / "AGENTS.md")
    shutil.copytree(ASSETS / "skills", workspace / "skills")
    (workspace / "Welcome.ipynb").write_text(
        json.dumps(welcome_notebook(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


class CommandRunner:
    def __init__(self, root, emit=print, log=None):
        self.root = Path(root)
        self.emit = emit
        self.log = log

    def run_command(self, command, env, *, capture=False):
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        with subprocess.Popen(
            [str(part) for part in command], env=env, cwd=self.root,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=flags,
        ) as process:
            lines = []
            try:
                for line in process.stdout:
                    if self.log:
                        self.log.write(line)
                        self.log.flush()
                    if capture:
                        lines.append(line)
                    else:
                        self.emit(line.rstrip())
                if process.wait():
                    raise RuntimeError(
                        f"A setup step failed. See {self.log.name if self.log else 'the installation log'}; "
                        "the folder is kept for diagnosis."
                    )
            except BaseException:
                # The caller can restore the environment as soon as we
                # return. Close the output pipe and reap our child first.
                with suppress(OSError):
                    process.stdout.close()
                while process.poll() is None:
                    try:
                        process.wait()
                    except KeyboardInterrupt:
                        continue
                raise
        return "".join(lines)

class Installer(CommandRunner):
    def __init__(self, root, *, shortcut=True, emit=print, uv=None, scp_version=None, scp_source=None, scp_github=None, scp_channel=None):
        super().__init__(validate_destination(root), emit=emit)
        self.shortcut = shortcut
        self.uv = Path(uv) if uv else uv_binary()
        self.scp_source = validate_selection(scp_version, scp_source, scp_github)
        if scp_channel not in {None, "rc", "latest"}:
            raise ValueError("Choose a supported scientific channel")
        if scp_channel == "rc" and any((scp_version, scp_source, scp_github)):
            raise ValueError("Choose RC tracking or an explicit source/version")
        if scp_channel == "latest" and (scp_version or scp_source or scp_github not in {None, "master"}):
            raise ValueError("Latest follows official master, not another source/version")
        self.scp_channel = scp_channel
        self.scp_github = "master" if scp_channel == "latest" else scp_github
        self.scp_version = scp_version
        self.identity = uuid.uuid4().hex

    def run(self):
        self.root = validate_destination(self.root)
        if self.scp_channel == "rc":
            from scpy_installer.scientific_updates import published_version
            self.scp_version = published_version("spectrochempy", "rc")
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        manifest = {
            "kind": KIND, "id": self.identity, "root": str(self.root),
            "menu_shortcut": self.shortcut, "status": "installing",
            "created_utc": datetime.now(UTC).isoformat(),
        }
        marker = self.root / MARKER
        with marker.open("x", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=2)
        (self.root / "logs").mkdir()
        try:
            with (self.root / "logs" / "installation.log").open("w", encoding="utf-8") as log:
                self.log = log
                self._install(manifest)
            manifest["status"] = "ready"
        except Exception as exc:
            manifest["status"] = "failed"
            manifest["error"] = str(exc)
            raise
        finally:
            self.log = None
            marker.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        self.emit("Installation complete. Your SpectroChemPy workspace is ready.")
        return self.root

    def _install(self, manifest):
        profile = json.loads((ASSETS / "profile.json").read_text(encoding="utf-8"))
        manifest["profile"] = profile
        env = clean_environment()
        env["UV_PYTHON_INSTALL_DIR"] = str(self.root / "python")
        env["UV_PYTHON_BIN_DIR"] = str(self.root / "bin")
        env["UV_CACHE_DIR"] = str(self.root / "cache")
        self.emit("1/5 - Preparing private Python (Internet download)...")
        self.run_command(
            [self.uv, "--no-config", "python", "install", profile["python"], "--no-bin", "--no-registry"], env
        )
        self.run_command(
            [self.uv, "--no-config", "venv", "--managed-python", "--python", profile["python"], self.root / "env"], env
        )
        self.emit("2/5 - Installing SpectroChemPy and JupyterLab...")
        base = list(profile["base"])
        github = None
        if self.scp_github:
            self.emit(f"Downloading development sources from GitHub ({self.scp_github})...")
            self.scp_source, github = download_github(self.root, self.scp_github, self, env)
        if self.scp_source:
            self.emit("Building SpectroChemPy from development sources...")
            wheel, source = build_development(self.root, self.scp_source, self.uv, python_path(self.root), self, env)
            if github:
                if source.get("git_revision") != github["resolved_revision"]:
                    raise RuntimeError("The source revision changed before the development build")
                source.update({"kind": "github", **github})
                (self.root / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
            base[0] = str(wheel)
        else:
            if self.scp_version:
                base[0] = f"spectrochempy=={self.scp_version}"
            source = {"kind": "published", "requirement": base[0]}
            (self.root / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
        profile["base"] = base
        manifest["spectrochempy_source"] = source
        if self.scp_channel:
            manifest["scientific_channels"] = {"spectrochempy": {
                "channel": self.scp_channel,
                "version": source.get("version") or self.scp_version,
                **({"revision": source["resolved_revision"]} if source.get("resolved_revision") else {}),
            }}
            manifest["auto_update_latest"] = True
        self.run_command(
            [self.uv, "--no-config", "pip", "install", *RUNTIME_INSTALL_OPTIONS,
             "--python", python_path(self.root), *base], env
        )
        self.run_command([self.uv, "--no-config", "pip", "check", "--python", python_path(self.root)], env)
        ensure_save_bridge(self.root, uv=self.uv, runner=self, env=env)
        self.emit("3/5 - Preparing the kernel and workspace...")
        write_workspace_templates(self.root)
        for directory in ("jupyter", "spectrochempy", "matplotlib"):
            (self.root / "config" / directory).mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ASSETS / "jupyter_server_config.py", self.root / "config" / "jupyter" / "jupyter_server_config.py")
        package = Path(__file__).parent
        shutil.copyfile(package / "launcher.py", self.root / "start.py")
        shutil.copyfile(package / "validation.py", self.root / "check.py")
        runtime_env = workspace_environment(self.root, base=env)
        runtime_env.update({key: env[key] for key in ("TMPDIR", "TEMP", "TMP") if key in env})
        self.run_command(
            [python_path(self.root), "-m", "ipykernel", "install", "--prefix", self.root / "env",
             "--name", "spectrochempy", "--display-name", "SpectroChemPy"], runtime_env
        )
        self.emit("4/5 - Checking a notebook in a fresh kernel...")
        self.run_command([python_path(self.root), self.root / "check.py"], runtime_env)
        frozen = self.run_command(
            [self.uv, "--no-config", "pip", "freeze", "--python", python_path(self.root)], env, capture=True
        )
        (self.root / "requirements-installed.txt").write_text(frozen, encoding="utf-8")
        self.emit("5/5 - Creating launchers...")
        write_launchers(self.root, self.identity, self.shortcut)



class DesktopCompatibilityError(ValueError):
    """An actionable Desktop compatibility issue safe to display in Home."""


LEGACY_LAUNCHERS = {
    "7fea006c51e7453ca3a1e3c324622161743c54a032076174d350e2197e290233": "start.py.before-recovery-lock",
    "24dbb141bb2307a797da55320f56bdc627a9e24287717b18ad8b4b73428fcc30": "start.py.before-desktop",
    "bac1cc716553c4afd481a1cdf57fda142de66aa8be20bc3231d9ddaff8da16b8": "start.py.before-chat-removal",
    "cdfed7604b395a1d27611f753710ddcb48f7c05793d9a02f7c4be922061e39ed": "start.py.before-desktop",
}


def launcher_upgrade(original, current):
    normalized = original.replace(b"\r\n", b"\n")
    legacy = current.replace(b"\r\n", b"\n").replace(
        b'    parser.add_argument("--desktop", action="store_true")\n', b''
    ).replace(b'        if args.desktop:\n            command.append("--LabApp.expose_app_in_browser=True")\n', b'')
    if normalized == legacy:
        return "start.py.before-desktop"
    return LEGACY_LAUNCHERS.get(hashlib.sha256(normalized).hexdigest())


def ensure_desktop_launcher(root):
    """Upgrade known bundled launchers, retaining the original bytes."""
    from scpy_installer.recovery_fs import native_path

    root = native_path(Path(root).resolve())
    launcher = root / "start.py"
    if launcher.is_symlink() or not launcher.is_file():
        raise DesktopCompatibilityError("The workspace launcher is missing or linked. Open Manage software to repair it.")
    original = launcher.read_bytes()
    current = Path(__file__).with_name("launcher.py").read_bytes()
    normalized = original.replace(b"\r\n", b"\n")
    bundled = current.replace(b"\r\n", b"\n")
    if normalized == bundled:
        return
    backup_name = launcher_upgrade(original, current)
    if not backup_name:
        raise DesktopCompatibilityError("This workspace has a different or customized launcher. It was left unchanged. Open Manage software to update its Desktop compatibility.")
    backup = root / backup_name
    if backup.exists() or backup.is_symlink():
        if backup.is_symlink() or backup.read_bytes() != original:
            raise DesktopCompatibilityError("A different launcher backup already exists. Both files were left unchanged; check the launcher backup before retrying.")
    else:
        with backup.open("xb") as handle:
            handle.write(original)
        shutil.copymode(launcher, backup)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=root, prefix=".desktop-launcher-", delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(current)
        shutil.copymode(launcher, temporary)
        if launcher.is_symlink() or launcher.read_bytes() != original:
            raise DesktopCompatibilityError("The workspace launcher changed while Desktop was preparing it. It was left unchanged; retry after checking start.py.")
        os.replace(temporary, launcher)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

def launch(root, *, no_browser=False, port=None, desktop=False):
    root = Path(root).resolve()
    from scpy_installer.recovery import open_operation_log, release_lock, take_lock

    lock = take_lock(root)
    primary = None
    try:
        launcher = root / "start.py"
        if desktop or (
            not launcher.is_symlink()
            and launcher.is_file()
            and hashlib.sha256(launcher.read_bytes().replace(b"\r\n", b"\n")).hexdigest() in LEGACY_LAUNCHERS
        ):
            ensure_desktop_launcher(root)
        ensure_save_bridge(root)
        env = clean_environment()
        env[CONTROLLER_STARTUP] = "1"
        with open_operation_log(root, "jupyter.log") as log:
            return subprocess.Popen(
                [str(python_path(root)), str(launcher), *(["--no-browser"] if no_browser else []), *(["--port", str(port)] if port is not None else []), *(["--desktop"] if desktop else [])],
                env=env, cwd=root / "workspace", stdout=log, stderr=log,
            )
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_lock(lock, primary)


def read_installation(root):
    root = Path(root).expanduser().resolve()
    from scpy_installer import recovery_fs as fs

    try:
        manifest = json.loads(fs.call("read the installation record", fs.read_bytes, root / MARKER).decode("utf-8"))
    except fs.FilesystemError as exc:
        if not isinstance(exc.__cause__, FileNotFoundError):
            raise
        raise ValueError(
            f"No SpectroChemPy installation was found in:\n{root}\n\n"
            "Choose the installed workspace folder, not the folder containing "
            "the setup executable. No files have been removed."
        ) from None
    except ValueError:
        raise ValueError(
            f"Cannot read the installation record in:\n{root}\n\n"
            "No files have been removed."
        ) from None
    if not isinstance(manifest, dict) or manifest.get("kind") != KIND or manifest.get("root") != str(root):
        raise ValueError("This folder is not a recognized installation.")
    try:
        uuid.UUID(manifest["id"])
    except (KeyError, ValueError, TypeError, AttributeError):
        raise ValueError("The installation record is invalid. No files have been removed.") from None
    return root, manifest


def uninstall(root):
    from scpy_installer.recovery import release_lock, take_lock

    root, manifest = read_installation(root)
    lock = take_lock(root)
    primary = None
    try:
        return _uninstall(root, manifest)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        release_lock(lock, primary)


def _uninstall(root, manifest):
    if manifest.get("status") == "uninstalled":
        raise ValueError("The software has already been removed. Your workspace is still preserved.")
    identity = uuid.UUID(manifest["id"]).hex
    if sys.platform not in ("win32", "darwin") and manifest.get("menu_shortcut"):
        linux_menu_path(identity).unlink(missing_ok=True)
    remove_private_git(root)
    for name in ("env", "python", "bin", "cache", "config", "connectors", "local-ai"):
        path = root / name
        if path.is_symlink():
            path.unlink()
        elif path.exists():
            shutil.rmtree(path)
    for name in (
        "Launch SpectroChemPy Assistant.desktop", "Launch SpectroChemPy Assistant.sh",
        "Launch SpectroChemPy Assistant.command", "Launch SpectroChemPy Assistant.cmd",
        "start.py", "check.py", "Launch SpectroChemPy.desktop", "Launch SpectroChemPy.sh",
        "Launch SpectroChemPy.command", "Launch SpectroChemPy.cmd", "Lancer SpectroChemPy.desktop", "Lancer SpectroChemPy.sh",
        "Lancer SpectroChemPy.command", "Lancer SpectroChemPy.cmd",
    ):
        (root / name).unlink(missing_ok=True)
    manifest["status"] = "uninstalled"
    (root / MARKER).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return root / "workspace"
