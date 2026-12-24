"""Big close-ups of chosen characters.  zoom.py font out.png "aehmn"""
import sys
from PIL import Image, ImageDraw, ImageFont
font, out, chars = sys.argv[1:4]
SIZE, CELL, COLS = 520, 480, 5
f = ImageFont.truetype(font, SIZE)
rows = (len(chars) + COLS - 1) // COLS
img = Image.new("RGB", (COLS * CELL, rows * 640), (243, 236, 220))
d = ImageDraw.Draw(img)
for i, ch in enumerate(chars):
    x, y = (i % COLS) * CELL, (i // COLS) * 640
    d.text((x + CELL / 2, y + 500), ch, font=f, fill=(20, 32, 78), anchor="ms")
img.save(out); print(out)
