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
         "Dans **Workflow**, dépliez **PCA analysis** pour voir les étapes. "
         "Vérifiez le code et lancez **Run notebook…** sous les méthodes." if french else
         "## Compare two PCA fits\n\nThese 12 FTIR spectra are synthetic. "
         "In **Workflow**, expand **PCA analysis** to see its steps. "
         "Review and run the notebook using **Run notebook…** below the methods."),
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


def _write_nmr_example(data):
    """Synthesize a single Agilent trace locally, without importing the plugin."""
    import struct

    acquisition = data / "phase.fid"
    acquisition.mkdir()
    points, width = 1024, 4000
    parameters = dict(np=2 * points, sw=width, sfrq=400, tn="H1", nt=1, ct=1,
                      ss=0, rg=1, rfl=0, rfp=0, seqfil="synthetic")
    with (acquisition / "procpar").open("x", encoding="ascii", newline="\n") as stream:
        for name, value in parameters.items():
            stream.write(f"{name} 7 1 32767 0 0 2 1 0 1 64\n1 {value}\n0\n")
    with (acquisition / "fid").open("xb") as stream:
        # One block, one trace of interleaved big-endian float32 pairs.
        size = 8 * points
        stream.write(struct.pack(">6i2hi", 1, 1, 2 * points, 4, size, size + 28, 0, 0xc9, 1))
        stream.write(struct.pack(">4hi4f", 0, 0x89, 1, 0, 1, 0, 0, 0, 0))
        for i in range(points):
            t = i / width
            a = math.tau * 500 * t + math.radians(35)
            b = math.tau * 625 * t + math.radians(35)
            decay = math.exp(-t / 0.04)
            stream.write(struct.pack(">ff", decay * (math.cos(a) + 0.55 * math.cos(b)),
                                     decay * (math.sin(a) + 0.55 * math.sin(b))))


def add_nmr_material(folder, notebook):
    """Create the Desktop phase exercise without touching external measurements."""
    data = folder / "data"
    if data.resolve() != folder.resolve() / "data":
        raise ValueError("The NMR example requires a local data folder.")
    _write_nmr_example(data)
    cells = [
        ("markdown", "## From a FID to a spectrum\n\n"
         "This synthetic proton signal contains two resonances at 400 MHz. "
         "Check the cells and choose **Run notebook…**. The NMR plugin is required."),
        ("code", 'fid = scp.nmr.read("data/phase.fid")\nfid'),
        ("code", "experiment = scp.nmr.Experiment(fid)\nexperiment"),
        ("code", "spectrum = experiment.process(apodization=None, phase=None, size=4096)\nspectrum"),
        ("markdown", "## Adjust the phase\n\n"
         "Select the cell below. In **Help & results → Help**, choose **Open phase tool** "
         "for `trial`. Keep PHC1 at zero. Adjust PHC0 until both peaks are symmetric "
         "and positive. Choose **Fine** under **Sensitivity** for finer adjustments. "
         "Choose **Update this call**, then **Run remaining cells…** to refresh the plot."),
        ("code", "reference = spectrum.pk(phc0=0, phc1=0)\ntrial = spectrum.pk(phc0=15, phc1=0)"),
        ("markdown", "## Can you trust the legend?\n\n"
         "One label is deliberately wrong. Open **Help & results → Help** and find "
         "**Check phase label**. Compare the label with the PHC0 you actually used. "
         "Correct it and rerun the plot. Record your choice in **Study notes**."),
        ("code", '_ = scp.plot_multiple(\n    [reference.real, trial.real], labels=["0°", "5°"],\n'
         '    method="pen", legend="best", xlim=(1.8, 1.0), xlabel="Chemical shift (ppm)",\n'
         '    title="Zero-order phase comparison",\n)'),
    ]
    for kind, source in cells:
        cell = dict(id=uuid.uuid4().hex[:12], cell_type=kind, metadata={}, source=source + "\n")
        if kind == "code":
            cell.update(execution_count=None, outputs=[])
        notebook["cells"].append(cell)
    return ("\n## Synthetic 1D NMR experiment\n\n"
            "Record the chosen PHC0, peak symmetry and the corrected legend.\n")
