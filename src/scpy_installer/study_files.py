"""Shared study file creation for the installer and the Jupyter server extension."""

import json
import os
import re
import shutil
import subprocess
import unicodedata
import uuid
from datetime import UTC
from datetime import datetime
from pathlib import Path

KIND = "spectrochempy-study-v1"


def study_slug(title):
    value = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    value = re.sub(r"[^a-z0-9_-]+", "-", value).strip("-_")[:64]
    reserved = {"con", "prn", "aux", "nul", *[f"{stem}{i}" for stem in ("com", "lpt") for i in range(1, 10)]}
    if not value or value in reserved:
        raise ValueError("Choose a study title containing letters or numbers, other than a reserved Windows name")
    return value


def link_directory(link, target, *, system=None):
    system = system or os.name
    if system == "nt":
        if str(target).startswith("\\\\"):
            raise ValueError("Windows junctions need a local data folder. Uncheck the file-browser link for network data.")
        # Pass paths through environment expansion, rather than interpolating
        # metacharacters into cmd source. Delayed expansion is explicitly off.
        env = dict(os.environ, SCP_STUDY_LINK=str(link), SCP_STUDY_TARGET=str(target))
        command = subprocess.list2cmdline([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/v:off", "/c"])
        command += ' mklink /J "%SCP_STUDY_LINK%" "%SCP_STUDY_TARGET%"'
        subprocess.run(command, env=env, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return "junction"
    link.symlink_to(target, target_is_directory=True)
    return "symlink"


def _remove_link(path):
    if path.is_symlink():
        path.unlink()
    elif path.exists() and os.name == "nt":
        # Never recurse through a Windows directory junction to its target.
        path.rmdir()


def study_documents(folder, record=None):
    """Resolve metadata-named documents, retaining legacy study compatibility."""
    folder = Path(folder)
    record = record if record is not None else json.loads((folder / "study.json").read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("kind") != KIND:
        raise ValueError("Study metadata is not recognized")
    names = {"notebook": record.get("notebook"), "notes": record.get("notes", "STUDY.md")}
    for key, suffix in (("notebook", "ipynb"), ("notes", "md")):
        name = names[key]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\." + suffix, name):
            raise ValueError("Study document names must stay inside the study folder")
    for name in ("study.json", *names.values()):
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Study document is missing or linked outside its folder")
    return names


def _notebook(title, language, notes):
    fr = language == "fr"
    overview = ("Cette étude commence sans traitement scientifique. Le contexte et l’historique détaillé sont dans [STUDY.md](STUDY.md).\n\nLes données brutes restent à leur emplacement d’origine. Vérifier le fichier à lire et la méthode avant toute analyse."
                if fr else "This study starts without scientific processing. Context and detailed history are in [STUDY.md](STUDY.md).\n\nRaw data stay at their original location. Check the input file and method before starting an analysis.")
    overview = overview.replace("STUDY.md", notes)
    code = ('import json\nimport spectrochempy as scp\n\nwith open("config.local.json", encoding="utf-8") as handle:\n'
            '    local = json.load(handle)\n\ndata_dir = local["data_dir"]\nprint(f"SpectroChemPy {scp.__version__}")\n')
    next_step = ("## Prochaine étape\n\nChoisir un fichier dans `data/` (ou dans le dossier externe indiqué par `data_dir`). Vérifier son format et les unités. Exemple à adapter, sans modifier le fichier brut :\n\n"
                 if fr else "## Next step\n\nChoose a file in `data/` (or in the external folder referenced by `data_dir`). Check its format and units. Adapt this example without changing the raw file:\n\n")
    next_step += '```python\nraw = scp.read("your-spectrum.spa", directory=data_dir)\nraw\n```\n'
    next_step += ("\nConserver `raw`, traiter une copie, puis comparer les résultats. Enregistrer les exports dans `results/`."
                  if fr else "\nKeep `raw`, process a copy, and compare the results. Save exports in `results/`.")
    def cell(kind, source):
        value = {"id": uuid.uuid4().hex[:12], "cell_type": kind, "metadata": {}, "source": source}
        if kind == "code":
            value.update(execution_count=None, outputs=[])
        return value
    return {"nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"name": "spectrochempy", "display_name": "SpectroChemPy", "language": "python"}, "language_info": {"name": "python"}},
            "cells": [cell("markdown", f"# {title}\n\n{overview}"), cell("code", code), cell("markdown", next_step)]}


def _context(title, language, created):
    if language == "fr":
        return f"""# {title}

## Objectif et contexte

À préciser : question scientifique, échantillons, acquisition, résultat attendu.

## Données et reproductibilité

- `config.local.json` définit l’emplacement des données sur cette machine.
- `data/` est un dossier local ou un lien ; les données liées ne sont pas copiées.
- Sur une autre machine, adapter `data_dir` dans `config.local.json` au dossier
  accessible (chemin absolu possible), ou recréer le lien `data/`.
- Ne pas modifier les fichiers bruts. Noter ici les fichiers réellement utilisés,
  leur provenance et leurs empreintes si nécessaires ; ne pas parcourir tout le dépôt de données sans besoin.
- `environment.txt` relève les versions à la création, sans constituer un verrou
  complet. Les plugins privés nécessitent leurs sources ou roues d’origine.
- Le notebook contient la méthode, les paramètres et les résultats nécessaires
  à la compréhension scientifique. Les exports vont dans `results/`.

## Décisions et limites

À compléter : hypothèses, choix de traitement, paramètres justifiés et limites.

## Historique de construction

- {created} : création de la structure d’étude. Aucune analyse réalisée.

Ajouter des entrées datées résumant changements importants, essais abandonnés,
raisons des choix et vérifications. Ne pas recopier toute la conversation ni
inclure de clé, jeton ou identifiant. Garder l’explication scientifique essentielle
et les paramètres reproductibles dans le notebook.
"""
    return f"""# {title}

## Purpose and context

To complete: scientific question, samples, acquisition, expected outcome.

## Data and reproducibility

- `config.local.json` maps the data location on this machine.
- `data/` is a local folder or a link; linked measurements are not copied.
- On another machine, map `data_dir` in `config.local.json` to an accessible
  directory (an absolute path is supported), or recreate the `data/` link.
- Keep raw files unchanged. Record the files actually used, provenance and
  hashes where needed; do not scan the entire data repository without a reason.
- `environment.txt` records versions at creation, rather than a complete lock.
  Private plugins still need their original sources or wheels.
- Keep the method, parameters and results needed for scientific understanding
  in the notebook. Write exports to `results/`.

## Decisions and limitations

To complete: assumptions, processing choices, justified parameters, limitations.

## Construction history

- {created}: study scaffold created. No analysis performed.

Append dated summaries of important changes, discarded experiments, reasons for
choices and validation. Do not copy entire conversations or include credentials
or tokens. Keep essential scientific explanations and reproducible parameters
in the notebook.
"""


def create_study_files(workspace, title, packages, *, language="en", data_dir=None, link_data=True, linker=None):
    workspace = Path(workspace)
    studies = workspace / "studies"
    if workspace.is_symlink() or studies.is_symlink() or not studies.resolve().is_relative_to(workspace.resolve()):
        raise ValueError("Studies must stay in this workspace")
    linker = linker or link_directory
    title = title.strip()
    if not title or len(title) > 160 or any(ord(char) < 32 for char in title):
        raise ValueError("Enter a study title of 1 to 160 printable characters")
    if language not in {"en", "fr"}:
        raise ValueError("Choose English or French for the study documents")
    folder = studies / study_slug(title)
    target = Path(data_dir).expanduser().resolve(strict=True) if data_dir else None
    if target and (not target.is_dir() or folder.resolve().is_relative_to(target)):
        raise ValueError("Choose a data directory that does not contain this study")
    studies.mkdir(exist_ok=True)
    # mkdir is exclusive: never reuse or overwrite an existing study.
    try:
        folder.mkdir()
    except FileExistsError:
        raise ValueError("A study with this folder name already exists. Choose another title; nothing was overwritten.") from None
    linked = False
    try:
        if target and link_data:
            try:
                kind = linker(folder / "data", target)
                linked = True
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("Could not link the data folder. Retry without the file-browser link; files will still be read from their original location.") from exc
        elif target:
            kind = "external-path"
        else:
            kind = "local"
            (folder / "data").mkdir()
        created = datetime.now(UTC).isoformat()
        notebook_name = folder.name + ".ipynb"
        notes_name = folder.name + "-study.md"
        metadata = {"kind": KIND, "id": uuid.uuid4().hex, "title": title, "language": language,
                    "created": created, "notebook": notebook_name, "notes": notes_name, "data_mode": kind}
        local = {"data_dir": "data" if kind != "external-path" else str(target), "data_target": str(target) if target else None}
        (folder / "results").mkdir()
        (folder / "study.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        config = folder / "config.local.json"
        config.write_text(json.dumps(local, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        config.chmod(0o600)
        (folder / notebook_name).write_text(json.dumps(_notebook(title, language, notes_name), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (folder / notes_name).write_text(_context(title, language, created), encoding="utf-8")
        (folder / "environment.txt").write_text("# Version snapshot, not a complete portable lock.\n" + "".join(f"{item['name']}=={item['version']}\n" for item in sorted(packages, key=lambda item: item["name"].lower())), encoding="utf-8")
        (folder / ".gitignore").write_text("config.local.json\ndata\n.ipynb_checkpoints/\n", encoding="utf-8")
        (folder / "AGENTS.md").write_text(
            f"# Study context\n\nRead {notes_name} and config.local.json before working. Follow the parent workspace\n../../AGENTS.md and ../../skills/spectrochempy-notebooks/SKILL.md.\nKeep raw measurements unchanged; data/ can reference external originals.\nNever delete, move or recursively clean data/. It is not disposable study output.\nUse the selected language for notebook explanations. Keep essential methods,\nparameters and conclusions in the notebook; append meaningful dated changes,\ndecisions and validation to {notes_name} without transcripts or credentials.\nA linked path does not grant extra MCP/agent permissions. Respect the client's\nallowed roots; request access to the exact data folder when needed.\n", encoding="utf-8")
    except BaseException:
        if linked:
            _remove_link(folder / "data")
        shutil.rmtree(folder)
        raise
    return folder
