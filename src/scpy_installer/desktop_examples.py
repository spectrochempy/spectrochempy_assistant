"""Built-in Desktop starter studies. No scientific environment is needed for the preview."""

import json
import math
import uuid
from pathlib import Path

GALLERY = "https://www.spectrochempy.fr/1.4.0/gettingstarted/examples/gallery/auto_examples_core/c_importer/"
TEMPLATES = {
    "ftir": {
        "title": "FTIR import and visualization",
        "url": GALLERY + "plot_read_IR_from_omnic.html",
        "steps": "Choose an OMNIC SPA or SPG file. Read it with `scp.read_omnic()`, check the wavenumber coordinate and plot the spectrum. For a series, use a stacked plot.",
    },
    "uvvis": {
        "title": "UV–Vis import and visualization",
        "url": GALLERY + "plot_read_uvvis_jcamp.html",
        "steps": "Choose a UV–Vis JCAMP-DX file. Read it with `scp.read_jcamp()`, check the wavelength and absorbance units and plot the spectrum.",
    },
}


def demo_spectrum():
    """Return illustrative absorbances, with wavenumbers in inverse centimetres."""
    bands = ((3300, 170, 0.34), (2920, 42, 0.24), (1710, 55, 0.75), (1200, 90, 0.43))
    return [
        (x, round(0.03 + sum(height * math.exp(-0.5 * ((x - center) / width) ** 2)
                            for center, width, height in bands), 6))
        for x in range(4000, 599, -20)
    ]


def demo_jcamp():
    points = demo_spectrum()
    return (
        "##TITLE=Synthetic FTIR demonstration\n##JCAMP-DX=5.01\n"
        "##DATA TYPE=INFRARED SPECTRUM\n##XUNITS=1/CM\n##YUNITS=ABSORBANCE\n"
        "##XFACTOR=1\n##YFACTOR=1\n##FIRSTX=4000\n##LASTX=600\n"
        f"##NPOINTS={len(points)}\n##XYDATA=(X++(Y..Y))\n"
        + "".join(f"{x} {y}\n" for x, y in points)
        + "##END=\n"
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
        if not isinstance(source, str) and not (isinstance(source, list) and all(isinstance(line, str) for line in source)):
            raise ValueError("The gallery notebook contains invalid cell content.")
        imported = {"id": uuid.uuid4().hex[:12], "cell_type": kind, "metadata": {}, "source": source}
        if kind == "code":
            imported.update(execution_count=None, outputs=[])
        elif kind == "markdown" and isinstance(cell.get("attachments"), dict):
            imported["attachments"] = cell["attachments"]
        cells.append(imported)
    return cells


def _gallery_cells(key):
    path = Path(__file__).with_name("assets") / f"gallery-{key}.ipynb"
    return _notebook_cells(json.loads(path.read_text(encoding="utf-8")))


def downloaded_gallery_starter(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("source"), str):
        raise ValueError("Choose a gallery notebook to import.")
    source = payload["source"]
    if not source.startswith("https://www.spectrochempy.fr/") or any(char in source for char in "()<> \r\n"):
        raise ValueError("Choose a notebook from the SpectroChemPy gallery.")
    cells = _notebook_cells(payload.get("notebook"))

    def add_material(_folder, notebook):
        notebook["cells"] = cells
        return (
            f"\n## Gallery example\n\n[Original gallery example]({source})\n\n"
            "Outputs were cleared. Add any required external data before running the notebook.\n"
        )

    return add_material


def study_starter(key, *, import_notebook=False):
    """Supply additional files and notes during the normal study creation transaction."""
    if import_notebook and key not in TEMPLATES:
        raise ValueError("Choose a gallery notebook to import.")
    if key is None:
        return None

    def add_material(folder, notebook):
        if key == "demo":
            (folder / "data" / "demo-ftir.jdx").write_text(demo_jcamp(), encoding="ascii")
            notebook["cells"].append({
                "id": uuid.uuid4().hex[:12], "cell_type": "code", "metadata": {},
                "execution_count": None, "outputs": [],
                "source": "spectrum = scp.read_jcamp('data/demo-ftir.jdx')\nspectrum.plot()\n",
            })
            return "\n## Example data\n\nThis FTIR spectrum is synthetic and included for demonstration.\n"
        template = TEMPLATES[key]
        notes = f"\n## Gallery starter\n\n{template['steps']}\n\n[Original gallery example]({template['url']})\n"
        if import_notebook:
            notebook["cells"] = _gallery_cells(key)
            notes += "\nThe imported notebook contains the original example cells. Outputs were cleared. Add any required external data before running it.\n"
        return notes

    return add_material
