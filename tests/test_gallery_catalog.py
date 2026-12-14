import pytest

from scpy_installer import gallery_catalog as gallery


def test_catalogue_pins_selection_and_rejects_external_paths(monkeypatch):
    example = dict(id="analysis/test", title="Example", methods=["FutureFit"],
                   html="gallery/plot.html", notebook="_downloads/" + "a"*32 + "/plot.ipynb")
    doc = dict(schema_version=1, source_revision="a"*40, examples=[example])
    notebook = dict(nbformat=4, cells=[dict(cell_type="code", source="print(1)", outputs=[])])
    paths = []

    def read(path, *, base=gallery.BASE, html=False):
        if base == gallery.NMR_BASE:
            raise ValueError("NMR unavailable")
        paths.append(path)
        return {"gallery.json": doc, example["notebook"]: notebook}[path]

    monkeypatch.setattr(gallery, "_read", read)
    data = gallery.catalogue()
    assert "NMR gallery unavailable" in data["notice"]
    assert "FutureFit" in data["examples"][0]["tags"]
    choice = dict(revision=data["revision"], id=example["id"])
    assert gallery.download(choice)["notebook"] == notebook
    assert paths[-1] == example["notebook"]
    with pytest.raises(ValueError):
        gallery.download(dict(choice, revision="b"*40))
    for bad in ["https://example.org/a.ipynb", "_downloads/../other", "//bad", "file:///private"]:
        example["notebook"] = bad
        with pytest.raises(ValueError):
            gallery.download(choice)
        assert paths[-1] == "gallery.json"


PAGE = "examples/gallery/importer/plot_bruker.html"
PATH = "_downloads/" + "f" * 32 + "/plot_bruker.ipynb"
INDEX = f'<a href="{PAGE}">Read <em>Bruker</em> &amp; TopSpin</a>'
LINK = f'<a href="../../../{PATH}">Download</a>'


def nmr_site(monkeypatch, *, core=True):
    pages = {
        "index.html": INDEX,
        PAGE: LINK,
        PATH: dict(nbformat=4, cells=[dict(cell_type="code", source="raw", outputs=[])]),
    }
    requests = []

    def read(path, *, base=gallery.BASE, html=False):
        requests.append((base, path))
        if base == gallery.NMR_BASE:
            assert html == path.endswith(".html")
            return pages[path]
        assert base == gallery.BASE and path == "gallery.json"
        if not core:
            raise ValueError("Core unavailable")
        example = dict(id="importer/plot_bruker", title="Core", html="gallery/plot.html", notebook=PATH)
        return dict(schema_version=1, source_revision="a"*40, examples=[example])

    monkeypatch.setattr(gallery, "_read", read)
    return pages, requests


@pytest.mark.parametrize("core", [False, True])
def test_nmr_gallery_is_searchable_and_only_fetches_selected_notebook(monkeypatch, core):
    pages, requests = nmr_site(monkeypatch, core=core)
    pages["index.html"] += INDEX + '<a href="https://other.invalid/plot_other.html">Other</a>'
    doc = gallery.catalogue()
    assert bool(doc["notice"]) == (not core)
    assert len(doc["examples"]) == 1 + int(core)
    item = doc["examples"][-1]
    assert item["title"] == "Read Bruker & TopSpin"
    assert item["id"] == "nmr:importer/plot_bruker"
    assert all(term in item["tags"] for term in ("NMR", "RMN", "importer"))
    assert len(requests) == 2
    requests.clear()
    choice = dict(revision=doc["revision"], id=item["id"])
    payload = gallery.download(choice)
    assert payload["source"] == gallery.NMR_BASE + PAGE
    assert payload["notebook"] == pages[PATH]
    assert requests == [(gallery.NMR_BASE, x) for x in ("index.html", PAGE, PATH)]
    pages["index.html"] = INDEX.replace("Read", "Load")
    with pytest.raises(ValueError, match="changed"):
        gallery.download(choice)
    assert requests[-1][1] == "index.html"


@pytest.mark.parametrize("bad", [
    "https://other.invalid/" + PATH, "//other.invalid/" + PATH, "../../../../" + PATH,
    "../../../" + PATH.replace("bruker", "other"), "../../../" + PATH + "?url=bad",
])
def test_nmr_download_rejects_unrelated_or_external_links(monkeypatch, bad):
    pages, requests = nmr_site(monkeypatch)
    pages[PAGE] = f'<a href="{bad}">Download</a>'
    doc = gallery.catalogue()
    with pytest.raises(ValueError, match="unique NMR"):
        gallery.download(dict(id=doc["examples"][-1]["id"], revision=doc["revision"]))
    assert requests[-1] == (gallery.NMR_BASE, PAGE)


def test_no_catalogue_available(monkeypatch):
    pages, _ = nmr_site(monkeypatch, core=False)
    pages["index.html"] = "<html></html>"
    with pytest.raises(ValueError, match="Gallery unavailable"):
        gallery.catalogue()
