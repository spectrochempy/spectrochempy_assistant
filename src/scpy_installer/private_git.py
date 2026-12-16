"""Download a verified GitHub Desktop Git runtime without changing the host."""

import hashlib
import json
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request
from contextlib import suppress
from pathlib import Path

from scpy_installer.https import https_context

PROFILE = json.loads((Path(__file__).parent / "assets" / "private-git.json").read_text(encoding="utf-8"))
KIND = "spectrochempy-private-git-v1"


def platform_key(system=None, machine=None):
    system = system or platform.system()
    machine = (machine or platform.machine()).lower()
    architecture = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(machine)
    key = f"{system}-{architecture}"
    if key not in PROFILE["archives"]:
        raise ValueError(f"Private Git is not available for {system} {machine}")
    return key


def system_git(env):
    git = shutil.which("git", path=env.get("PATH"))
    if git and platform.system() == "Darwin" and Path(git) == Path("/usr/bin/git"):
        try:
            result = subprocess.run(["/usr/bin/xcode-select", "-p"], env=env, capture_output=True, timeout=5, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if result.returncode:
            return None
        # A selected Xcode can still fail loading its libraries. Prefer the
        # standalone tools over the launcher, including for Git invoked by builds.
        tools = "/Library/Developer/CommandLineTools/usr/bin"
        standalone = os.path.join(tools, "git")
        candidates = [standalone, git] if not env.get("DEVELOPER_DIR") else [git, standalone]
        for candidate in candidates:
            try:
                probe = subprocess.run([candidate, "--version"], env=env, capture_output=True,
                                       timeout=5, check=False)
            except (OSError, subprocess.TimeoutExpired):
                continue
            if probe.returncode == 0:
                if candidate == standalone:
                    env["PATH"] = tools + os.pathsep + env.get("PATH", os.defpath)
                return candidate
        return None
    return git


def _digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _download(url, path):
    if not url.startswith("https://github.com/desktop/dugite-native/releases/download/"):
        raise ValueError("Private Git must come from the GitHub Desktop release endpoint")
    request = urllib.request.Request(url, headers={"User-Agent": "SpectroChemPy-Workspace-Setup/0.1"})  # noqa: S310
    with (
        urllib.request.urlopen(request, context=https_context(), timeout=120) as response,  # noqa: S310
        path.open("wb") as handle,
    ):
        shutil.copyfileobj(response, handle)


def private_environment(root, directory, env, *, system=None, machine=None):
    system = system or platform.system()
    key = platform_key(system, machine)
    if system == "Windows":
        prefix = directory / ("ucrt64" if key.endswith("-x64") else "clangarm64")
        binary = directory / "cmd" / "git.exe"
        paths = [binary.parent, prefix / "bin", prefix / "usr" / "bin"]
        ca = prefix / "etc" / "ssl" / "certs" / "ca-bundle.crt"
    else:
        prefix = directory
        binary = directory / "bin" / "git"
        paths = [binary.parent]
        ca = directory / "ssl" / "cacert.pem"
        env["GIT_TEMPLATE_DIR"] = str(directory / "share" / "git-core" / "templates")
    env["PATH"] = os.pathsep.join([str(path) for path in paths] + [env.get("PATH", "")])
    env["GIT_EXEC_PATH"] = str(prefix / "libexec" / "git-core")
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    config = root / "config" / "git" / "config"
    config.parent.mkdir(parents=True, exist_ok=True)
    if not config.exists():
        config.write_text("", encoding="utf-8")
    env["GIT_CONFIG_GLOBAL"] = str(config)
    if ca.is_file():
        env.setdefault("GIT_SSL_CAINFO", str(ca))
    if system == "Linux":
        env["PREFIX"] = str(directory)
    return binary


def ensure_git(root, env, runner):
    found = system_git(env)
    if found:
        return found
    directory = root / "tools" / "git"
    marker = directory / "INSTALL.json"
    key = platform_key()
    asset = PROFILE["archives"][key]
    if directory.is_symlink():
        raise ValueError("The private Git folder must not be a symbolic link")
    if directory.exists():
        if not marker.is_file():
            raise ValueError("The private Git folder is not managed by this installer")
        installed = json.loads(marker.read_text(encoding="utf-8"))
        if installed.get("kind") != KIND or installed.get("sha256") != asset["sha256"]:
            raise ValueError("Unrecognized private Git installation")
    else:
        runner.emit(f"Git is not installed. Downloading private Git {PROFILE['release']}...")
        directory.parent.mkdir(parents=True, exist_ok=True)
        cache = root / "cache" / "private-git"
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache / asset["url"].rsplit("/", 1)[-1]
        if not archive.is_file() or _digest(archive) != asset["sha256"]:
            _download(asset["url"], archive)
        if _digest(archive) != asset["sha256"]:
            raise RuntimeError("Private Git archive checksum mismatch; it has not been executed")
        with tempfile.TemporaryDirectory(prefix="git-extract-", dir=directory.parent) as temporary:
            extracted = Path(temporary) / "git"
            extracted.mkdir()
            with tarfile.open(archive, "r:gz") as handle:
                handle.extractall(extracted, filter="data")  # noqa: S202 — safe data filter is explicit
            state = {"kind": KIND, "release": PROFILE["release"], "platform": key, **asset}
            (extracted / "INSTALL.json").write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
            extracted.replace(directory)
    binary = private_environment(root, directory, env)
    if not binary.is_file() or not binary.resolve().is_relative_to(directory.resolve()):
        raise RuntimeError("Private Git executable is missing or invalid")
    version = runner.run_command([binary, "--version"], env, capture=True).strip()
    runner.emit(f"Using private {version}. System settings are unchanged.")
    return str(binary)


def remove_private_git(root):
    directory = root / "tools" / "git"
    marker = directory / "INSTALL.json"
    if directory.is_symlink() or not marker.is_file():
        return
    try:
        owned = json.loads(marker.read_text(encoding="utf-8")).get("kind") == KIND
    except (OSError, ValueError):
        return
    if owned:
        shutil.rmtree(directory)
        with suppress(OSError):
            directory.parent.rmdir()
