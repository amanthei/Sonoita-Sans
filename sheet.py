"""Every glyph, big, one per cell, for close inspection.

    .venv/bin/python sheet.py fonts/Untergrund-Regular.ttf proofs/sheet
"""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

COLS, CELL, SIZE, PER = 8, 300, 230, 32


def main(font_path, prefix):
    chars = sorted(chr(u) for u in TTFont(font_path).getBestCmap() if u > 32)
    f = ImageFont.truetype(font_path, SIZE)
    for page in range(0, len(chars), PER):
        cs = chars[page:page + PER]
        rows = (len(cs) + COLS - 1) // COLS
        img = Image.new("RGB", (COLS * CELL, rows * CELL), (243, 236, 220))
        d = ImageDraw.Draw(img)
        for i, ch in enumerate(cs):
            x, y = (i % COLS) * CELL, (i // COLS) * CELL
            d.rectangle([x, y, x + CELL - 1, y + CELL - 1], outline=(215, 205, 185))
            d.line([x, y + 225, x + CELL, y + 225], fill=(225, 190, 170))  # baseline
            d.text((x + CELL / 2, y + 225), ch, font=f, fill=(20, 32, 78), anchor="ms")
        out = f"{prefix}-{page // PER + 1}.png"
        img.save(out)
        print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
