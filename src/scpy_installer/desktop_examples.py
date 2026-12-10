"""Built-in Desktop starter studies. No scientific environment is needed for the preview."""

import math
import uuid

GALLERY = "https://www.spectrochempy.fr/{version}/gettingstarted/examples/gallery/auto_examples_core/c_importer/"
TEMPLATES = {
    "ftir": {
        "title": "FTIR import and visualization",
        "url": GALLERY.format(version="1.4.0") + "plot_read_IR_from_omnic.html",
        "steps": "Choose an OMNIC SPA or SPG file. Read it with `scp.read_omnic()`, check the wavenumber coordinate and plot the spectrum. For a series, use a stacked plot.",
    },
    "uvvis": {
        "title": "UV–Vis import and visualization",
        "url": GALLERY.format(version="latest") + "plot_read_uvvis_jcamp.html",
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


def study_starter(key):
    """Supply additional files and notes during the normal study creation transaction."""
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
        return f"\n## Gallery starter\n\n{template['steps']}\n\n[Original gallery example]({template['url']})\n"

    return add_material
