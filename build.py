"""Build the Untergrund font.

    .venv/bin/python build.py                 # fonts/Untergrund-Regular.ttf
    .venv/bin/python build.py --W 120 --style Bold
    .venv/bin/python build.py --wobble 0 --bow 0 --style Clean
"""

import argparse
from pathlib import Path as FSPath

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen

from untergrund.geom import Params, outline
from untergrund.glyphs import build_glyphs

FAMILY = "Untergrund"

KERN = """
@UC_ROUND = [C G O Q Odieresis zero];
@LC_ROUND = [a c d e g o q s adieresis odieresis];
@LC_X = [m n p r u v w x y z udieresis];
@A = [A Adieresis];
feature kern {
  pos T @LC_ROUND -75;  pos T @LC_X -55;  pos T @A -55;  pos @A T -55;
  pos T period -80;  pos T comma -80;  pos T hyphen -60;
  pos V @LC_ROUND -50;  pos V @A -50;  pos @A V -50;  pos V period -70;  pos V comma -70;
  pos W @LC_ROUND -30;  pos W @A -30;  pos @A W -30;
  pos Y @LC_ROUND -70;  pos Y @A -55;  pos @A Y -55;  pos Y period -80;  pos Y comma -80;
  pos L T -75;  pos L V -55;  pos L Y -70;  pos L W -35;  pos L quotesingle -70;  pos L quotedbl -70;
  pos P @A -45;  pos P period -90;  pos P comma -90;
  pos F @A -40;  pos F period -70;  pos F comma -70;
  pos @A @UC_ROUND -15;  pos @UC_ROUND @A -15;
  pos @A quotesingle -55;  pos @A quotedbl -55;
  pos r period -60;  pos r comma -60;  pos v period -45;  pos y period -45;  pos w period -30;
  pos f f -15;  pos f quotesingle 30;  pos f quotedbl 30;
  pos K @UC_ROUND -25;  pos R T -20;  pos R V -20;  pos R Y -25;
} kern;
"""


def build(P: Params, style="Regular", outdir="fonts"):
    G = build_glyphs(P)
    order = [".notdef"] + [n for n in G if n != ".notdef"]
    cmap = {g.uni: n for n, g in G.items() if g.uni is not None}
    glyf, metrics = {}, {}
    for name in order:
        g = G[name]
        pen = TTGlyphPen(None)
        if g.advance is not None or not (g.strokes or g.dots):
            glyf[name] = pen.glyph()
            metrics[name] = (round((g.advance or 500) * P.track), 0)
            continue
        path = outline(g, P)
        xmin, _, xmax, _ = path.bounds
        lsb = P.sb[g.sb[0]] * P.track
        rsb = P.sb[g.sb[1]] * P.track
        path = path.transform(1, 0, 0, 1, lsb - xmin, 0)
        path.draw(Cu2QuPen(pen, max_err=0.8, reverse_direction=False))
        glyf[name] = pen.glyph()
        metrics[name] = (round(xmax - xmin + lsb + rsb), round(lsb))

    fb = FontBuilder(P.upm, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyf)
    for name in order:  # hmtx lsb must equal real xMin
        gl = fb.font["glyf"][name]
        adv, _ = metrics[name]
        metrics[name] = (adv, getattr(gl, "xMin", 0))
    fb.setupHorizontalMetrics(metrics)
    asc, desc = 960, -260
    fb.setupHorizontalHeader(ascent=asc, descent=desc, lineGap=0)
    ps = f"{FAMILY}-{style}".replace(" ", "")
    fb.setupNameTable({
        "familyName": FAMILY,
        "styleName": style if style in ("Regular", "Bold") else "Regular",
        "typographicFamily": FAMILY,
        "typographicSubfamily": style,
        "uniqueFontIdentifier": f"{ps};0.1",
        "fullName": f"{FAMILY} {style}",
        "psName": ps,
        "version": "Version 0.1",
    })
    fb.setupOS2(
        sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=0,
        usWinAscent=asc, usWinDescent=-desc,
        sxHeight=round(P.X), sCapHeight=round(P.H),
        achVendID="UGRD", usWeightClass=700 if style == "Bold" else 400,
        fsSelection=0x40 | 0x80, version=4,
    )
    fb.setupPost()
    addOpenTypeFeaturesFromString(fb.font, KERN)
    out = FSPath(outdir) / f"{ps}.ttf"
    out.parent.mkdir(exist_ok=True)
    fb.save(str(out))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="Regular")
    defaults = Params()
    for k in ("W", "contrast", "sq", "cond", "wobble", "bow", "wjit", "dot", "seed", "track", "X"):
        ap.add_argument(f"--{k}", type=type(getattr(defaults, k)), default=getattr(defaults, k))
    a = ap.parse_args()
    P = Params(**{k: v for k, v in vars(a).items() if k != "style"})
    print(build(P, a.style))
