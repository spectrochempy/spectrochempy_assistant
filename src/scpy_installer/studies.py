"""Study integration with the installed workspace and Jupyter launcher."""

import json
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote
from urllib.parse import urlencode

from scpy_installer.core import read_installation
from scpy_installer.management import inspect_extensions
from scpy_installer.study_files import study_documents
from scpy_installer.study_files import create_study_files
from scpy_installer.study_files import link_directory
from scpy_installer.study_files import study_slug

__all__ = ["create_study", "link_directory", "list_studies", "open_study", "read_study", "study_slug"]


def _study_root(root):
    root, manifest = read_installation(root)
    if manifest.get("status") != "ready":
        raise ValueError("Choose a ready workspace")
    directory = root / "workspace" / "studies"
    if (root / "workspace").is_symlink() or directory.is_symlink() or not directory.resolve().is_relative_to(root):
        raise ValueError("Studies must stay in this workspace")
    return root, directory


def create_study(root, title, *, language="en", data_dir=None, link_data=True, starter=None):
    root, _ = _study_root(root)
    packages = inspect_extensions(root, emit=lambda line: None)["packages"]
    return create_study_files(root / "workspace", title, packages, language=language,
                              data_dir=data_dir, link_data=link_data, linker=link_directory, starter=starter)


def read_study(root, folder):
    _, studies = _study_root(root)
    folder = Path(folder).expanduser().resolve(strict=True)
    if folder.parent != studies.resolve():
        raise ValueError("Choose a study directly inside this workspace's studies folder")
    study_documents(folder)
    return folder


def list_studies(root, *, include_identity=False):
    """List recognized studies without following data links or editing files."""
    _, directory = _study_root(root)
    choices = []
    skipped = 0
    for candidate in sorted(directory.glob("*")):
        if not candidate.is_dir():
            continue
        try:
            if candidate.is_symlink():
                raise ValueError("Linked study folder")
            folder = read_study(root, candidate)
            metadata = json.loads((folder / "study.json").read_text(encoding="utf-8"))
            title = metadata.get("title")
            choice = {"folder": folder, "title": title if isinstance(title, str) and title.strip() else folder.name}
            if include_identity:
                docs = study_documents(folder, metadata)
                choice.update(study_id=metadata.get("id"), notebook=f"studies/{folder.name}/{docs['notebook']}")
            choices.append(choice)
        except (OSError, ValueError):
            skipped += 1
    return {"studies": choices, "skipped": skipped}


def open_study(root, folder, *, no_browser=False, emit=print):
    from scpy_installer.core import launch
    from scpy_installer.restart import running_servers
    from scpy_installer.startup import wait_for_jupyter

    root, _ = read_installation(root)
    folder = read_study(root, folder)
    servers = running_servers(root)
    if not servers:
        emit("Starting JupyterLab for the study...")
        started = time.time()
        process = launch(root, no_browser=True)
        wait_for_jupyter(root, process, started)
        servers = running_servers(root)
    if not servers:
        raise RuntimeError("JupyterLab started but its local connection could not be found")
    server = servers[0]
    path = (folder / study_documents(folder)["notebook"]).relative_to(root / "workspace").as_posix()
    url = f"http://127.0.0.1:{server['port']}/lab/tree/" + quote(path, safe="/")
    if not no_browser:
        webbrowser.open(url + "?" + urlencode({"token": server["token"]}))
    return url  # Never return or log the authentication token.
