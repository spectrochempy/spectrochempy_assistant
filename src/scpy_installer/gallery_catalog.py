"""Read the public documentation catalogue only on explicit gallery requests."""
import json
import re
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from .https import https_context
from .desktop_examples import downloaded_gallery_starter

BASE = "https://www.spectrochempy.fr/latest/"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read(path):
    request = Request(BASE + path, headers={"User-Agent": "SpectroChemPy-Assistant/0.1", "Accept": "application/json,*/*"})
    try:
        with build_opener(_NoRedirect, HTTPSHandler(context=https_context())).open(request, timeout=10) as response:
            data = response.read(2097153)
        if len(data) <= 2097152:
            return json.loads(data)
    except (OSError, ValueError, RecursionError, HTTPException) as exc:
        raise ValueError("Gallery unavailable. Check your connection or open the documentation.") from exc
    raise ValueError("Gallery download exceeds 2 MiB.")


def catalogue():
    doc = _read("gallery.json")
    if (not isinstance(doc, dict) or doc.get("schema_version") != 1
            or not isinstance(doc.get("examples"), list)
            or not re.fullmatch("[0-9a-f]{40}", str(doc.get("source_revision")))):
        raise ValueError("Unsupported gallery catalogue.")
    entries = []
    for item in doc["examples"]:
        if not isinstance(item, dict) or not item.get("notebook"):
            continue
        if (not all(isinstance(item.get(k), str) for k in ("id", "title", "notebook", "html"))
                or not re.fullmatch(r"_downloads/[a-f0-9]{32}/[\w.-]+\.ipynb", item["notebook"])
                or not re.fullmatch(r"(?:[\w-]+/)+[\w.-]+\.html", item["html"])):
            continue
        tags = [item["id"], item.get("section"), item.get("plugin")]
        for field in ("methods", "requires", "datasets"):
            if isinstance(item.get(field), list):
                tags.extend(item[field])
        entries.append(dict(id=item["id"], title=item["title"][:160], summary=str(item.get("summary") or "")[:600],
                            tags=" · ".join(t for t in tags if isinstance(t, str))[:800],
                            notebook=item["notebook"], html=item["html"]))
    if not entries or len(entries) != len({e["id"] for e in entries}):
        raise ValueError("No unique gallery examples available.")
    return {"revision": doc["source_revision"], "examples": entries}


def download(selection):
    if not isinstance(selection, dict) or set(selection) != {"revision", "id"}:
        raise ValueError("Select an example from the gallery.")
    doc = catalogue()
    if doc["revision"] == selection["revision"]:
        for item in doc["examples"]:
            if item["id"] == selection["id"]:
                payload = dict(source=BASE + item["html"], notebook=_read(item["notebook"]), title=item["title"])
                downloaded_gallery_starter(payload)
                return payload
    raise ValueError("Gallery changed. Open the catalogue again.")
