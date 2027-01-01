#!/usr/bin/env python3
"""Engrave a photo as ruled lines whose thickness follows its tone.

Runs on your own machine, never in CI, and is the only script that needs Pillow.

    python3 scripts/dotify.py me-cut.png -o assets/portrait.json

Use a PNG with the background removed: the transparent area stays empty and the
tones are measured on the person alone. The output holds the tones only; cards.py
draws them twice, for dark pages (bright areas swell) and light pages (dark areas swell).
"""
import argparse
import json

from PIL import Image, ImageChops, ImageFilter


def tones(img, mask, equalize, detail):
    """Stretch the tones of the subject, then put local contrast back."""
    grey = img.convert("L")
    hist = grey.histogram(mask.point(lambda a: 255 if a > 127 else 0))
    total, run, table = sum(hist) or 1, 0, []
    for level, count in enumerate(hist):
        run += count
        table.append(round(255 * (equalize * run / total + (1 - equalize) * level / 255)))
    flat = grey.point(table)
    blur = flat.filter(ImageFilter.GaussianBlur(img.width / 40))
    edges = ImageChops.subtract(flat, blur, scale=1 / max(detail, 0.01), offset=128)
    return ImageChops.add(flat, edges, scale=1, offset=-128)


def sample(tone, mask, rows, cols):
    """Return one string per ruled line: a digit per sample, 0 dark to 9 bright, a dot where it is empty."""
    t = tone.resize((cols, rows), Image.LANCZOS).load()
    m = mask.resize((cols, rows), Image.LANCZOS).load()
    return ["".join("." if m[c, r] < 110 else str(round(t[c, r] * 9 / 255)) for c in range(cols)) for r in range(rows)]


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("photo")
    p.add_argument("-o", "--out", default="assets/portrait.json")
    p.add_argument("--crop", default="0,0,1,1", help="left,top,right,bottom as fractions of the photo")
    p.add_argument("--rows", type=int, default=92, help="number of ruled lines")
    p.add_argument("--cols", type=int, default=120, help="samples along each line")
    p.add_argument("--equalize", type=float, default=0.6, help="0 keeps the photo's tones, 1 spreads them fully")
    p.add_argument("--detail", type=float, default=0.7, help="local contrast")
    p.add_argument("--gamma-dark", type=float, default=1.25)
    p.add_argument("--gamma-light", type=float, default=1.1)
    a = p.parse_args()
    img = Image.open(a.photo).convert("RGBA")
    l, t, r, b = (float(n) for n in a.crop.split(","))
    img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
    mask = img.getchannel("A")
    tone = tones(img.convert("RGB"), mask, a.equalize, a.detail)
    lines = sample(tone, mask, a.rows, a.cols)
    data = {
        "height": round(img.height / img.width, 4),
        "dark": {"low": 0.10, "high": 0.92, "gamma": a.gamma_dark},
        "light": {"low": 0.08, "high": 0.92, "gamma": a.gamma_light},
        "lines": [line.rstrip(".") for line in lines], "cols": a.cols,
    }
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=1)
        f.write("\n")
    print(f"{a.out}: {a.rows} lines of {a.cols} samples")


if __name__ == "__main__":
    main()
