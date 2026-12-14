import pytest

from scpy_installer import gallery_catalog as gallery


def test_catalogue_pins_selection_and_rejects_external_paths(monkeypatch):
    example = dict(id="analysis/test", title="Example", methods=["FutureFit"],
                   html="gallery/plot.html", notebook="_downloads/" + "a"*32 + "/plot.ipynb")
    doc = dict(schema_version=1, source_revision="a"*40, examples=[example])
    notebook = dict(nbformat=4, cells=[dict(cell_type="code", source="print(1)", outputs=[])])
    paths = []

    def read(path):
        paths.append(path)
        return {"gallery.json": doc, example["notebook"]: notebook}[path]

    monkeypatch.setattr(gallery, "_read", read)
    data = gallery.catalogue()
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
