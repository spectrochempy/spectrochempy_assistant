"""Built-in Desktop starter studies. No scientific environment is needed for the preview."""

import math
import re
import uuid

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
        elif kind == "markdown" and "attachments" in cell:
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
    (folder / "data" / "demo-ftir.jdx").write_text(demo_jcamp(), encoding="ascii")
    notebook["cells"].append({
        "id": uuid.uuid4().hex[:12], "cell_type": "code", "metadata": {},
        "execution_count": None, "outputs": [],
        "source": "spectrum = scp.read_jcamp('data/demo-ftir.jdx')\nspectrum.plot()\n",
    })
    return "\n## Example data\n\nThis FTIR spectrum is synthetic and included for demonstration.\n"
