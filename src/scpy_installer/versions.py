"""Select a published release or build a reproducible development wheel."""

import hashlib
import json
import re
import subprocess
import tomllib
import zipfile
from email.parser import Parser
from pathlib import Path

from scpy_installer.private_git import ensure_git

GITHUB_REPOSITORY = "https://github.com/spectrochempy/spectrochempy.git"


def validate_github_ref(value):
    if not value or len(value) > 200 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", value) or any(part in value for part in ("..", "//")) or value.endswith(("/", ".")):
        raise ValueError("Enter a GitHub branch, tag or full commit hash, for example master")
    return value


def validate_selection(version=None, source=None, github_ref=None):
    if sum(bool(value) for value in (version, source, github_ref)) > 1:
        raise ValueError("Choose a published version or development sources, not both")
    if version and not re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+|\.dev\d+)?", version):
        raise ValueError("Enter an exact release such as 1.5.0 or 1.5.0rc1")
    if github_ref:
        validate_github_ref(github_ref)
    if source:
        path = Path(source).expanduser().resolve()
        project = path / "pyproject.toml"
        if not project.is_file() or tomllib.loads(project.read_text(encoding="utf-8")).get("project", {}).get("name", "").lower() != "spectrochempy":
            raise ValueError("Choose a SpectroChemPy source folder containing its pyproject.toml")
        return path
    return None


def download_github(root, ref, runner, env):
    ref = validate_github_ref(ref)
    git = ensure_git(root, env, runner)
    directory = root / "cache" / "github-source"
    directory.parent.mkdir(parents=True, exist_ok=True)
    git_env = dict(env)
    git_env["GIT_TERMINAL_PROMPT"] = "0"
    runner.run_command([git, "init", "--quiet", directory], git_env)
    runner.run_command([git, "-C", directory, "remote", "add", "origin", GITHUB_REPOSITORY], git_env)
    runner.run_command([git, "-C", directory, "fetch", "--filter=blob:none", "--tags", "--no-recurse-submodules", "origin", ref], git_env)
    revision = runner.run_command([git, "-C", directory, "rev-parse", "--verify", "FETCH_HEAD^{commit}"], git_env, capture=True).strip()
    if not re.fullmatch(r"[0-9a-f]{40,64}", revision):
        raise RuntimeError("GitHub download did not resolve to a full commit hash")
    runner.run_command([git, "-C", directory, "checkout", "--detach", revision], git_env)
    validate_selection(source=directory)
    return directory, {"repository": GITHUB_REPOSITORY, "requested_ref": ref, "resolved_revision": revision}


def build_development(root, source, uv, python, runner, env):
    source = validate_selection(source=source)
    record = {"kind": "development", "source": str(source)}
    git = ensure_git(root, env, runner)
    if git:
        def read_git(arguments):
            result = subprocess.run([git, "-C", str(source), *arguments], capture_output=True, text=True, env=env, check=False)
            return result.stdout.strip() if result.returncode == 0 else None

        record["git_revision"] = read_git(["rev-parse", "HEAD"])
        status = read_git(["status", "--porcelain"])
        record["dirty"] = bool(status) if status is not None else None
    wheels = root / "checks" / "source-wheels"
    wheels.mkdir(parents=True)
    runner.run_command([uv, "--no-config", "build", "--wheel", "--python", python, "--out-dir", wheels, source], env)
    built = list(wheels.glob("*.whl"))
    if len(built) != 1:
        raise RuntimeError("Expected exactly one SpectroChemPy development wheel")
    wheel = built[0]
    with zipfile.ZipFile(wheel) as archive:
        metadata = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        if len(metadata) != 1:
            raise RuntimeError("Invalid development wheel metadata")
        info = Parser().parsestr(archive.read(metadata[0]).decode("utf-8"))
        if info["Name"].lower() != "spectrochempy":
            raise RuntimeError("Development wheel is not SpectroChemPy")
    private_git = root / "tools" / "git" / "INSTALL.json"
    if private_git.is_file() and Path(git).resolve().is_relative_to((root / "tools" / "git").resolve()):
        record["private_git"] = json.loads(private_git.read_text(encoding="utf-8"))
    record.update({"version": info["Version"], "wheel": str(wheel.relative_to(root)), "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest()})
    (root / "SOURCE.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return wheel, record
