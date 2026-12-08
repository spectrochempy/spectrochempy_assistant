"""Documentation colours, logo and headline for the native installer."""

import math
from pathlib import Path


def window_icon(window):
    import tkinter as tk

    window.assistant_icon = tk.PhotoImage(master=window, file=str(Path(__file__).parent / "assets/scpy.png"))
    window.iconphoto(True, window.assistant_icon)


def hero(parent, fonts):
    import tkinter as tk

    canvas = tk.Canvas(parent, height=128, highlightthickness=0, borderwidth=0)
    logo = tk.PhotoImage(master=canvas, file=str(Path(__file__).parent / "assets" / "scpy.png"))
    canvas.logo = logo.subsample(2, 2)
    canvas.brand = fonts["title"].copy()
    canvas.brand.configure(size=32)
    canvas.tagline = fonts["body"].copy()
    canvas.tagline.configure(size=15)
    canvas.eyebrow = fonts["body"].copy()
    canvas.eyebrow.configure(size=9)

    def draw(event):
        width = event.width
        canvas.delete("all")
        start, end = (248, 251, 253), (227, 238, 244)
        for index in range(64):
            shade = "#" + "".join(f"{round(a + (b - a) * index / 63):02x}" for a, b in zip(start, end, strict=True))
            canvas.create_rectangle(index * width / 64, 0, (index + 1) * width / 64 + 1, 128, fill=shade, outline=shade)
        for offset, colour in ((0, "#c2dfe9"), (20, "#d8e8ed")):
            points = []
            for index in range(100):
                x = width * 0.68 + index * width * 0.0032
                y = 90 + offset - 54 * math.exp(-((index - 32) / 8) ** 2) - 25 * math.exp(-((index - 69) / 15) ** 2)
                points.extend((x, y))
            canvas.create_line(*points, fill=colour, width=3, smooth=True)
        canvas.brand.configure(size=32)
        while canvas.brand.measure("SpectroChemPy Assistant") > width - 148 and canvas.brand.cget("size") > 20:
            canvas.brand.configure(size=canvas.brand.cget("size") - 1)
        canvas.create_image(24, 24, image=canvas.logo, anchor="nw")
        canvas.create_text(124, 5, text="SpectroChemPy Assistant", anchor="nw", font=canvas.brand, fill="#16334b")
        canvas.create_text(126, 61, text="Turn spectra into understanding.", anchor="nw", font=canvas.tagline, fill="#2279ac")
        canvas.create_text(127, 98, text="Open-source scientific Python for spectroscopic data", anchor="nw", font=canvas.eyebrow, fill="#547087")
        canvas.create_rectangle(0, 125, width, 128, fill="#3486ba", outline="")

    canvas.bind("<Configure>", draw)
    canvas.full_logo = logo
    return canvas
