"""Render a PNG proof sheet of a built font.

    .venv/bin/python proof.py fonts/Untergrund-Regular.ttf proofs/regular.png
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LINES = [
    (150, "ABCDEFGHIJKLM"),
    (150, "NOPQRSTUVWXYZ"),
    (150, "abcdefghijklm"),
    (150, "nopqrstuvwxyz"),
    (130, "0123456789 ÄÖÜ äöüß"),
    (110, "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"),
    (130, "Kottbusser Tor"),
    (130, "Schönhauser Allee"),
    (100, "Hamburgefonstiv · Möckernbrücke"),
    (60, "Zurückbleiben bitte! Nächster Halt: Warschauer Straße"),
]


def main(font_path, out):
    W = 2400
    pad = 60
    ys = []
    y = pad
    for size, _ in LINES:
        ys.append(y)
        y += int(size * 1.25)
    img = Image.new("RGB", (W, y + pad), (243, 236, 220))  # enamel cream
    d = ImageDraw.Draw(img)
    for (size, text), y in zip(LINES, ys):
        f = ImageFont.truetype(font_path, size)
        d.text((pad, y), text, font=f, fill=(20, 32, 78))  # BVG-ish deep blue
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
