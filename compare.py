"""Build a few parameter variants and render them side by side.

    .venv/bin/python compare.py proofs/compare.png
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from build import build
from untergrund.geom import Params

VARIANTS = {
    "Clean": dict(wobble=2, bow=0, wjit=0.01, soft=3, cond=1.0),
    "Naive": dict(wobble=10, bow=6, wjit=0.0, soft=7, cond=0.9),
    "Wild": dict(wobble=18, bow=12, wjit=0.03, soft=10, cond=0.82),
}
TEXT = [(150, "WITTENBERGPLATZ"), (150, "Kottbusser Tor"), (95, "Möckernbrücke · Gleisdreieck 1902")]


def main(out):
    W, pad = 2400, 60
    rows = []
    for name, kw in VARIANTS.items():
        f = build(Params(**kw), name, outdir="fonts/variants")
        rows.append((name, str(f)))
    h = pad + sum(60 + sum(int(s * 1.2) for s, _ in TEXT) + 40 for _ in rows)
    img = Image.new("RGB", (W, h), (243, 236, 220))
    d = ImageDraw.Draw(img)
    label = ImageFont.load_default(size=34)
    y = pad
    for name, path in rows:
        d.text((pad, y), f"{name}  {VARIANTS[name]}", font=label, fill=(160, 60, 40))
        y += 60
        for size, t in TEXT:
            d.text((pad, y), t, font=ImageFont.truetype(path, size), fill=(20, 32, 78))
            y += int(size * 1.2)
        y += 40
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1])
