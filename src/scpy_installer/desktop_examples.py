"""Built-in Desktop starter studies. No scientific environment is needed for the preview."""

import json
import math
import re
import uuid

def demo_spectrum(index=0):
    """Return illustrative absorbances, with wavenumbers in inverse centimetres."""
    # Three independent amplitude patterns. The first trace matches the Home preview.
    angle = math.tau * index / 12
    bands = ((3300, 170, 0.34 + 0.12 * math.sin(angle)),
             (2920, 42, 0.24), (1710, 55, 0.55 + 0.20 * math.cos(angle)),
             (1200, 90, 0.43 + 0.05 * math.sin(2 * angle)))
    return [
        (x, round(0.03 + sum(height * math.exp(-0.5 * ((x - center) / width) ** 2)
                            for center, width, height in bands), 6))
        for x in range(4000, 599, -20)
    ]


def demo_jcamp():
    header = "##TITLE=Synthetic FTIR series\n##JCAMP-DX=5.01\n##DATA TYPE=LINK\n##BLOCKS=12\n"
    return header + "".join(_block(i) for i in range(12)) + "##END=\n"


def _block(index):
    points = demo_spectrum(index)
    return (
        f"##TITLE=Synthetic FTIR {index + 1}\n##JCAMP-DX=5.01\n"
        f"##LONGDATE=2026/01/01\n##TIME=12:{index:02d}:00\n##DATA TYPE=INFRARED SPECTRUM\n##XUNITS=1/CM\n##YUNITS=ABSORBANCE\n"
        "##XFACTOR=1\n##YFACTOR=1\n##FIRSTX=4000\n##LASTX=600\n"
        f"##NPOINTS={len(points)}\n##XYDATA=(X++(Y..Y))\n"
        + "".join(f"{x} {y}\n" for x, y in points)
        + "##END=\n"
    )


def _multiline_text(value):
    return isinstance(value, str) or (
        isinstance(value, list) and all(isinstance(line, str) for line in value)
    )


def _notebook_cells(original):
    if not isinstance(original, dict) or original.get("nbformat") != 4 or not isinstance(original.get("cells"), list):
        raise ValueError("This example is not a supported Jupyter notebook.")
    cells = []
    for cell in original["cells"]:
        if not isinstance(cell, dict) or cell.get("cell_type") not in {"code", "markdown", "raw"}:
            raise ValueError("The gallery notebook contains an unsupported cell.")
        kind = cell["cell_type"]
        source = cell.get("source")
        if not _multiline_text(source):
            raise ValueError("The gallery notebook contains invalid cell content.")
        imported = {"id": uuid.uuid4().hex[:12], "cell_type": kind, "metadata": {}, "source": source}
        if kind == "code":
            imported.update(execution_count=None, outputs=[])
        elif "attachments" in cell:
            attachments = cell["attachments"]
            if not isinstance(attachments, dict) or any(
                not isinstance(bundle, dict) or any(
                    not re.fullmatch(r"application/(?:.*\+)?json", mimetype) and not _multiline_text(value)
                    for mimetype, value in bundle.items()
                )
                for bundle in attachments.values()
            ):
                raise ValueError("The gallery notebook contains invalid attachments.")
            imported["attachments"] = attachments
        cells.append(imported)
    return cells


def downloaded_gallery_starter(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("source"), str):
        raise ValueError("Choose a gallery notebook to import.")
    source = payload["source"]
    docs_prefixes = ("https://www.spectrochempy.fr/", "https://nmr.spectrochempy.fr/")
    if not source.startswith(docs_prefixes) or any(char in source for char in "()<> \r\n"):
        raise ValueError("Choose a notebook from the SpectroChemPy gallery.")
    cells = _notebook_cells(payload.get("notebook"))

    def add_material(_folder, notebook):
        notebook["cells"] = cells
        return (
            f"\n## Gallery example\n\n[Original gallery example]({source})\n\n"
            "Outputs were cleared. Add any required external data before running the notebook.\n"
        )

    return add_material


def add_demo_material(folder, notebook):
    """Populate an editable copy of the bundled synthetic FTIR demo."""
    data = folder / "data"
    if data.resolve() != folder.resolve() / "data":
        raise ValueError("The FTIR example requires a local data folder.")
    with (data / "demo-ftir.jdx").open("x", encoding="ascii") as stream:
        stream.write(demo_jcamp())
    french = json.loads((folder / "study.json").read_text(encoding="utf-8"))["language"] == "fr"
    cells = [
        ("markdown", "## Comparer deux ACP\n\nCes 12 spectres FTIR sont simulés. "
         "Dans **Workflow**, choisissez **Review workflow** puis **Add workflow**. "
         "Vérifiez le code et lancez **Run notebook…** au-dessus des onglets." if french else
         "## Compare two PCA fits\n\nThese 12 FTIR spectra are synthetic. "
         "In **Workflow**, choose **Review workflow** then **Add workflow**. "
         "Review and run the notebook using **Run notebook…** above the tabs."),
        ("code", "spectra = scp.read_jcamp('data/demo-ftir.jdx')\nspectra"),
        ("code", "_ = spectra.plot()"),
        ("markdown", "## Quelle part de variance explique la troisième composante ?\n\n"
         "Après le premier calcul, remplacez `2` par `3` ci-dessous et confirmez "
         "**Run remaining cells…**. Dans **Workflow**, ouvrez **Fit 1** puis "
         "**Compare PCA runs…** et comparez les graphiques de variance." if french else
         "## How much variance does the third component explain?\n\n"
         "Start with two components. After the first run, change `2` to `3` below, "
         "choose **Run remaining cells…** and confirm. Open **Fit 1** in **Workflow** "
         "and choose **Compare PCA runs…**. Compare the scree plots."),
        ("code", "pca = scp.PCA(n_components=2)\n_ = pca.fit(spectra)\npca.result"),
        ("code", "_ = pca.plot_scree()"),
        ("code", "_ = pca.plot_score()"),
    ]
    for kind, source in cells:
        cell = dict(id=uuid.uuid4().hex[:12], cell_type=kind, metadata={}, source=source + "\n")
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        notebook["cells"].append(cell)
    if french:
        return ("\n## Données de démonstration\n\nLes spectres et les heures d’acquisition sont simulés. "
                "Notez la variance apportée par la troisième composante et justifiez votre choix.\n")
    return ("\n## Example data\n\nThe FTIR series and acquisition times are synthetic. "
            "Record how much variance the third component adds and whether you would keep it.\n")
