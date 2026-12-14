"""Read the public documentation catalogue only on explicit gallery requests."""
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from .desktop_examples import downloaded_gallery_starter
from .https import https_context

BASE = "https://www.spectrochempy.fr/latest/"
NMR_BASE = "https://nmr.spectrochempy.fr/latest/"
_NMR_PAGE = re.compile(r"examples/gallery/([\w-]+)/(plot_[\w-]+)\.html")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _read(path, *, base=BASE, html=False):
    request = Request(base + path, headers={"User-Agent": "SpectroChemPy-Assistant/0.1", "Accept": "text/html" if html else "application/json,*/*"})
    try:
        with build_opener(_NoRedirect, HTTPSHandler(context=https_context())).open(request, timeout=10) as response:
            data = response.read(2097153)
        if len(data) <= 2097152:
            return data.decode("utf-8") if html else json.loads(data)
    except (OSError, ValueError, RecursionError, HTTPException) as exc:
        raise ValueError("Gallery unavailable. Check your connection or open the documentation.") from exc
    raise ValueError("Gallery download exceeds 2 MiB.")


def _core_catalogue():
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
                or item["id"].startswith("nmr:")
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


class _Links(HTMLParser):
    """Collect Sphinx anchors, including titles with inline markup."""

    def __init__(self):
        super().__init__()
        self.links = {}
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            self.links.setdefault(self.href, " ".join("".join(self.parts).split()))
            self.href = None


def _nmr_links(path):
    parser = _Links()
    try:
        parser.feed(_read(path, base=NMR_BASE, html=True))
        parser.close()
    except AssertionError as exc:
        raise ValueError("Invalid NMR gallery page.") from exc
    return parser.links


def _nmr_catalogue():
    # Until the plugin publishes gallery.json, use only its public Sphinx tree.
    entries = []
    for page, title in _nmr_links("index.html").items():
        match = _NMR_PAGE.fullmatch(page)
        if not match or not title:
            continue
        section, stem = match.groups()
        entries.append(dict(id=f"nmr:{section}/{stem}", title=title[:160], html=page,
                            summary="NMR · Requires spectrochempy-nmr. Check the example for data requirements.",
                            tags=f"NMR · RMN · {section} · {stem.replace('_', ' ')}"))
    if not entries:
        raise ValueError("No NMR examples available.")
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True).encode()).hexdigest()
    return {"revision": digest, "examples": entries}


def _nmr_notebook(page):
    # Accept only the selected example's own download on the fixed docs host.
    stem = _NMR_PAGE.fullmatch(page).group(2)
    pattern = re.compile(r"\.\./\.\./\.\./(_downloads/[a-f0-9]{32}/" + re.escape(stem) + r"\.ipynb)")
    paths = [match[1] for link in _nmr_links(page) if (match := pattern.fullmatch(link))]
    if len(paths) != 1:
        raise ValueError("No unique NMR notebook download. Open the documentation.")
    return _read(paths[0], base=NMR_BASE)


def catalogue():
    # Fetch the two small indexes concurrently. One site may be offline.
    with ThreadPoolExecutor(max_workers=2) as pool:
        requests = [pool.submit(read) for read in (_core_catalogue, _nmr_catalogue)]
        sources = []
        for request in requests:
            try:
                sources.append(request.result())
            except ValueError:
                sources.append({"revision": "", "examples": []})
    core, nmr = sources
    examples = core["examples"] + nmr["examples"]
    if not examples:
        raise ValueError("Gallery unavailable. Check your connection or open the documentation.")
    notice = ""
    if not nmr["examples"]:
        notice = "NMR gallery unavailable. Reopen the gallery to retry."
    elif not core["examples"]:
        notice = "Core gallery unavailable. Reopen the gallery to retry."
    return {"revision": core["revision"] + ":" + nmr["revision"], "examples": examples, "notice": notice}


def download(selection):
    if (not isinstance(selection, dict) or set(selection) != {"revision", "id"}
            or not all(isinstance(value, str) for value in selection.values())):
        raise ValueError("Select an example from the gallery.")
    nmr = selection["id"].startswith("nmr:")
    core_revision, _, nmr_revision = selection["revision"].partition(":")
    doc = _nmr_catalogue() if nmr else _core_catalogue()
    if doc["revision"] == (nmr_revision if nmr else core_revision):
        for item in doc["examples"]:
            if item["id"] == selection["id"]:
                notebook = _nmr_notebook(item["html"]) if nmr else _read(item["notebook"])
                payload = dict(source=(NMR_BASE if nmr else BASE) + item["html"],
                               notebook=notebook, title=item["title"])
                downloaded_gallery_starter(payload)
                return payload
    raise ValueError("Gallery changed. Open the catalogue again.")
