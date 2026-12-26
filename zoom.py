"""Big close-ups of chosen characters, rasterised straight from the outlines
(no hinting, 3x supersampled) so what you see is the real shape.

    zoom.py font out.png "aehmn"
"""
import sys

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

SS = 3


class Poly(BasePen):
    def __init__(self, gs):
        super().__init__(gs)
        self.contours, self.cur = [], []

    def _moveTo(self, p):
        self.cur = [p]

    def _lineTo(self, p):
        self.cur.append(p)

    def _curveToOne(self, a, b, c):
        p0 = self.cur[-1]
        n = max(12, int(sum(abs(q[k] - r[k]) for q, r in ((a, p0), (b, a), (c, b)) for k in (0, 1)) / 2))
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append(tuple(u**3 * p0[k] + 3 * u * u * t * a[k] + 3 * u * t * t * b[k] + t**3 * c[k] for k in (0, 1)))

    def _qCurveToOne(self, a, b):
        p0 = self.cur[-1]
        # about one step per 2 units: long curves would show as facets
        n = max(8, int((abs(a[0] - p0[0]) + abs(a[1] - p0[1]) + abs(b[0] - a[0]) + abs(b[1] - a[1])) / 2))
        for i in range(1, n + 1):
            t = i / n
            u = 1 - t
            self.cur.append(tuple(u * u * p0[k] + 2 * u * t * a[k] + t * t * b[k] for k in (0, 1)))

    def _closePath(self):
        self.contours.append(self.cur)
        self.cur = []


def area(c):
    return sum(c[i][0] * c[(i + 1) % len(c)][1] - c[(i + 1) % len(c)][0] * c[i][1] for i in range(len(c))) / 2


def main(font, out, chars, size=520, cell=480, cols=5, row_h=640, base=500):
    f = TTFont(font)
    gs, cmap = f.getGlyphSet(), f.getBestCmap()
    sc = size / f["head"].unitsPerEm * SS
    rows = (len(chars) + cols - 1) // cols
    bg, ink = (243, 236, 220), (20, 32, 78)
    img = Image.new("RGB", (cols * cell * SS, rows * row_h * SS), bg)
    d = ImageDraw.Draw(img)
    for i, ch in enumerate(chars):
        name = cmap.get(ord(ch))
        if not name:
            continue
        pen = Poly(gs)
        gs[name].draw(pen)
        adv = gs[name].width
        ox = ((i % cols) * cell + cell / 2) * SS - adv * sc / 2
        oy = ((i // cols) * row_h + base) * SS
        cs = sorted(pen.contours, key=lambda c: -abs(area(c)))
        for c in cs:  # biggest first; TrueType outer contours are clockwise
            pts = [(ox + x * sc, oy - y * sc) for x, y in c]
            d.polygon(pts, fill=ink if area(c) < 0 else bg)
    img = img.resize((img.width // SS, img.height // SS), Image.LANCZOS)
    img.save(out)
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
