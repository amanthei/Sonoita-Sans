"""Build the Sonoita font.

    .venv/bin/python build.py                 # fonts/Sonoita-Regular.ttf
    .venv/bin/python build.py --style Bold    # fonts/Sonoita-Bold.ttf
    .venv/bin/python build.py --preset untergrund   # an archived family

The other presets are the archived sibling families (see archive/). They share
the engine, so they still build.
"""

import argparse
import math
import random
import unicodedata
from pathlib import Path as FSPath

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import ttProgram

from sonoita import geom
from sonoita.fit import refit
from sonoita import spacing as optical
from sonoita.geom import Params, outline
from sonoita.glyphs import build_glyphs

# Release metadata. Fill in copyright, designer and licence once they're
# decided: name fields left empty are simply not written.
META = {
    "version": "0.900",
    "vendor": "NONE",  # four-letter vendor ID, registered with Microsoft
    "copyright": "",
    "designer": "",
    "designerURL": "",
    "manufacturer": "",
    "licenseDescription": "",
    "licenseInfoURL": "",
}

PRESETS = {
    # Berlin: 1902 U-Bahn grotesk
    "untergrund": dict(family="Untergrund", bold_W=124, params={}),
    # Sonoita (Tucson): rotulo brush swell, mission-capital proportions, adobe
    # softness. Built as "Presidio" until 2026-12-26.
    "sonoita": dict(family="Sonoita", bold_W=126, params=dict(
        flavor="tucson", seed=1775, flare=0.16, flare_len=2.3, soft=11,
        cond=0.96, round_w=1.12, narrow_w=0.93, seven_bar=True,
        contrast=1.32, pen_angle=24.0, W=92.0, X=455.0, wobble=9.0, bow=5.0)),
    # Los Angeles: show-card casual lean, round pen ends, Craftsman high waists
    "arroyo": dict(family="Arroyo", bold_W=124, params=dict(
        flavor="la", seed=1781, ends="round", slant=8.0, waist=0.07,
        flare=0.08, flare_len=2.0, soft=9, contrast=1.2, pen_angle=14.0,
        cond=0.92, round_w=1.04, narrow_w=0.95, W=90.0, X=500.0,
        wobble=8.0, bow=4.0)),
    # Portland: Reed College broad-pen italic, upright, set by hand
    "burnside": dict(family="Burnside", bold_W=134, params=dict(
        flavor="pdx", seed=1908, pen_angle=35.0, contrast=2.6, W=100.0,
        ends="round", soft=6, sq=0.97, cond=0.84, round_w=0.92, narrow_w=0.92,
        H=670.0, X=440.0, A=790.0, D=-230.0, branch=0.45, branch_angle=30.0,
        bounce=9.0, rock=1.4, wobble=7.0, bow=3.0)),
    # Amsterdam: woodtype posters and old Dutch book type, inked and set tight
    "mokum": dict(family="Mokum", bold_W=132, params=dict(
        flavor="nl", seed=1703, W=106.0, contrast=1.45, pen_angle=6.0,
        H=690.0, X=515.0, A=745.0, D=-215.0, sq=1.12, cond=0.97,
        round_w=1.06, narrow_w=0.97, soft=12, wobble=6.0, bow=3.0,
        bounce=5.0, rock=0.7, flare=0.10, flare_len=2.6, track=0.93,
        dot=1.38, seven_bar=True)),
    # Paris: enamel street plaques and Metro station names, light and fine,
    # with the hand in the accents. Named for rue de la Bucherie.
    "bucherie": dict(family="B\u00fbcherie", bold_W=104, params=dict(
        flavor="fr", seed=1951, W=74.0, contrast=1.15, ends="round",
        H=700.0, X=480.0, A=740.0, D=-215.0, sq=1.12, cond=0.84,
        round_w=0.98, narrow_w=0.95, soft=6, wobble=7.0, bow=3.0,
        track=1.05, dot=1.4, seven_bar=True)),
    # London: Johnston's calm proportions, Albertus's flared, cut stroke ends,
    # chiselled dots. Made to be used at work as well as on a sign.
    "highbury": dict(family="Highbury", bold_W=116, params=dict(
        flavor="ldn", seed=1916, W=84.0, contrast=1.12, flare=0.20, flare_len=2.4, flare_smooth=True,
        soft=4, wobble=3.0, bow=1.0, sq=1.0, cond=1.0, round_w=1.22, narrow_w=0.86,
        H=700.0, X=470.0, A=735.0, D=-205.0, track=1.03, dot=1.25, dot_shape="cut")),
}

KERN = """
languagesystem DFLT dflt;
languagesystem latn dflt;
languagesystem latn NLD;
languagesystem latn FRA;
# Dutch: IJ is one letter (set with lang="nl")
feature locl {
  script latn; language NLD;
  sub i j by ij;
  sub I J by IJ;
  sub I j by IJ;
} locl;
@UC_ROUND = [C G O Q Odieresis Oacute zero];
@LC_ROUND = [a c d e g o q s adieresis odieresis aacute eacute oacute];
@LC_X = [m n p r u v w x y z udieresis uacute ntilde];
@A = [A Adieresis Aacute];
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


MATH = ["plus", "minus", "multiply", "divide", "equal", "less", "greater", "plusminus"]


def _drop_duplicate_points(gl):
    """Rounding to whole units can collapse a tiny curve piece onto one spot,
    leaving repeated points (overlapping zero-length segments). Drop them,
    keeping the on-curve one."""
    if gl.numberOfContours <= 0:
        return
    coords, flags, ends = list(gl.coordinates), list(gl.flags), gl.endPtsOfContours
    out_c, out_f, out_e, start = [], [], [], 0
    for end in ends:
        pts = list(zip(coords[start:end + 1], flags[start:end + 1]))
        start = end + 1
        kept = []
        for p, f in pts:
            if kept and kept[-1][0] == p:
                if f & 1:  # prefer the on-curve point
                    kept[-1] = (p, f)
                continue
            kept.append((p, f))
        while len(kept) > 1 and kept[0][0] == kept[-1][0]:
            p, f = kept.pop()
            if f & 1:
                kept[0] = (p, f)
        if len(kept) < 3:
            continue
        out_c += [p for p, _ in kept]
        out_f += [f for _, f in kept]
        out_e.append(len(out_c) - 1)
    from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
    import array
    gl.coordinates = GlyphCoordinates(out_c)
    gl.flags = array.array("B", out_f)
    gl.endPtsOfContours = out_e
    gl.numberOfContours = len(out_e)
    gl.recalcBounds(None)


def french_fea(G):
    """French typography, on when text is marked French (lang="fr"):
    raised ordinals and titles (17e, 1er, XIXe, Mme), and the thin space
    French sets before ; : ! ? and inside guillemets."""
    letters = " ".join(n for n, g in G.items()
                       if g.uni and chr(g.uni).isalpha() and "." not in n and g.uni < 0x2B0)
    sp = "space uni00A0 uni202F uni2009"
    return f"""
@FR_LET = [{letters}];
@FR_DIG = [zero one two three four five six seven eight nine];
@FR_ROM = [I V X L C D M];
@FR_ROM1 = [I V X];
@FR_SP = [{sp}];
lookup FR_SUP {{
  sub e by e.sups; sub r by r.sups; sub s by s.sups; sub n by n.sups;
  sub d by d.sups; sub m by m.sups; sub l by l.sups; sub g by g.sups;
}} FR_SUP;
# in locl, not calt: browsers turn calt off on letter-spaced text,
# and plaque lettering is often tracked out
feature locl {{
  script latn; language FRA;
  lookup FR_ORDINALS {{
    sub @FR_DIG e' lookup FR_SUP r' lookup FR_SUP s' lookup FR_SUP;
    sub @FR_DIG e' lookup FR_SUP r' lookup FR_SUP;
    sub @FR_DIG r' lookup FR_SUP e' lookup FR_SUP s' lookup FR_SUP;
    sub @FR_DIG r' lookup FR_SUP e' lookup FR_SUP;
    sub @FR_DIG n' lookup FR_SUP d' lookup FR_SUP e' lookup FR_SUP s' lookup FR_SUP;
    sub @FR_DIG n' lookup FR_SUP d' lookup FR_SUP e' lookup FR_SUP;
    sub @FR_DIG n' lookup FR_SUP d' lookup FR_SUP;
    sub @FR_DIG e' lookup FR_SUP s' lookup FR_SUP;
    ignore sub @FR_DIG e' @FR_LET;
    sub @FR_DIG e' lookup FR_SUP;
    ignore sub I e' r' @FR_LET;
    sub I e' lookup FR_SUP r' lookup FR_SUP;
    ignore sub @FR_ROM e' @FR_LET;
    sub @FR_ROM @FR_ROM e' lookup FR_SUP;
    ignore sub @FR_LET @FR_ROM1 e';
    sub @FR_ROM1 e' lookup FR_SUP;
    sub M m' lookup FR_SUP e' lookup FR_SUP s' lookup FR_SUP;
    sub M m' lookup FR_SUP e' lookup FR_SUP;
    sub M l' lookup FR_SUP l' lookup FR_SUP e' lookup FR_SUP s' lookup FR_SUP;
    sub M l' lookup FR_SUP l' lookup FR_SUP e' lookup FR_SUP;
    sub M g' lookup FR_SUP r' lookup FR_SUP;
  }} FR_ORDINALS;
}} locl;
feature kern {{
  script latn; language FRA;
  lookup FR_SPACING {{
    ignore pos @FR_SP [semicolon colon exclam question]';
    ignore pos [exclam question] [exclam question]';
    ignore pos @FR_DIG colon' @FR_DIG;
    ignore pos colon' slash;
    pos [semicolon exclam question]' <110 0 110 0>;
    pos colon' <150 0 150 0>;
    ignore pos @FR_SP [guillemotright guilsinglright]';
    pos [guillemotright guilsinglright]' <130 0 130 0>;
    ignore pos [guillemotleft guilsinglleft]' @FR_SP;
    pos [guillemotleft guilsinglleft]' <0 0 130 0>;
  }} FR_SPACING;
}} kern;
"""


def build(P: Params, style="Regular", outdir="fonts", family="Sonoita", fit=True,
          spacing="optical", spacing_data=None, collect=None):
    """spacing: "optical" (each letter from its shape, see sonoita/spacing.py,
    with spacing.json's settings) or "classic" (the five class values)."""
    FAMILY = family
    G = build_glyphs(P)
    order = [".notdef"] + [n for n in G if n != ".notdef"]
    cmap = {g.uni: n for n, g in G.items() if g.uni is not None}
    glyf, metrics, paths = {}, {}, {}
    for name in order:
        g = G[name]
        if g.advance is not None or not (g.strokes or g.dots):
            glyf[name] = TTGlyphPen(None).glyph()
            metrics[name] = (round((g.advance or 500) * P.track), 0)
            continue
        nfail, nsoft = len(geom.UNION_FAILURES), len(geom.SOFTEN_FAILURES)
        path = outline(g, P)
        if len(geom.UNION_FAILURES) > nfail:
            print(f"  warning: union of {name!r} failed every check, outline may be wrong")
        if len(geom.SOFTEN_FAILURES) > nsoft:
            print(f"  note: {name!r} kept its crisp outline (softening failed its check)")
        if P.bounce or P.rock:
            # hand-set: each letter sits a little high or low and a little
            # rocked, the same way every time (accents follow their base)
            rng = random.Random(geom._seed("bounce:" + getattr(g, "seed_name", name), P))
            dy = rng.uniform(-P.bounce, P.bounce)
            a = math.radians(rng.uniform(-P.rock, P.rock))
            x0, _, x1, _ = path.bounds
            cx, cy = (x0 + x1) / 2, P.X / 2
            ca, sa = math.cos(a), math.sin(a)
            path = path.transform(ca, sa, -sa, ca, cx - ca * cx + sa * cy, cy - sa * cx - ca * cy + dy)
        paths[name] = path

    # side spaces: dx moves each outline into place, adv is its width
    if spacing == "optical":
        placed = optical.solve(G, paths, P, style, data=spacing_data, collect=collect)
    else:
        placed = {}
        for name, path in paths.items():
            g = G[name]
            xmin, _, xmax, _ = path.bounds
            lsb, rsb = P.sb[g.sb[0]] * P.track, P.sb[g.sb[1]] * P.track
            placed[name] = (lsb - xmin, round(xmax - xmin + lsb + rsb))

    t = math.tan(math.radians(P.slant))
    for name, path in paths.items():
        dx, adv = placed[name]
        # lean the spaced letter about mid x-height so it stays centred
        path = path.transform(1, 0, t, 1, dx - t * P.X / 2, 0)
        if fit:  # few smooth curves instead of the engine's dense pieces
            path = refit(path)
        pen = TTGlyphPen(None)
        path.draw(Cu2QuPen(pen, max_err=0.5 if fit else 0.8, reverse_direction=False))
        glyf[name] = pen.glyph()
        metrics[name] = (adv, 0)  # lsb is taken from the real xMin below

    for name in order:
        _drop_duplicate_points(glyf[name])
    # math signs share one width, centred, so sums line up in columns
    math_names = [n for n in MATH if n in glyf and n in metrics]
    if math_names:
        w = max(metrics[n][0] for n in math_names)
        for n in math_names:
            adv, lsb = metrics[n]
            dx = (w - adv) // 2
            if dx and glyf[n].numberOfContours > 0:
                glyf[n].coordinates.translate((dx, 0))
                glyf[n].recalcBounds(None)
            metrics[n] = (w, lsb + dx)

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
    ascii_family = unicodedata.normalize("NFKD", FAMILY).encode("ascii", "ignore").decode()
    ps = f"{ascii_family}-{style}".replace(" ", "")
    bold = style == "Bold"
    ribbi = style in ("Regular", "Bold")
    names = {
        "familyName": FAMILY if ribbi else f"{FAMILY} {style}",
        "styleName": style if ribbi else "Regular",
        "uniqueFontIdentifier": f"{META['version']};{META['vendor']};{ps}",
        "fullName": f"{FAMILY} {style}",
        "psName": ps,
        "version": f"Version {META['version']}",
    }
    if not ribbi:  # only non-standard styles need the typographic names
        names.update(typographicFamily=FAMILY, typographicSubfamily=style)
    for key in ("copyright", "designer", "designerURL", "licenseDescription", "licenseInfoURL", "manufacturer"):
        if META.get(key):
            names[key] = META[key]
    fb.setupNameTable(names, mac=False)
    fb.font["head"].fontRevision = float(META["version"])
    fb.font["head"].macStyle = 1 if bold else 0
    # Windows clips anything outside its win metrics: cover the tallest accent
    gl = fb.font["glyf"]
    ymax = max((getattr(gl[n], "yMax", 0) for n in order), default=asc)
    ymin = min((getattr(gl[n], "yMin", 0) for n in order), default=desc)
    fb.setupOS2(
        sTypoAscender=asc, sTypoDescender=desc, sTypoLineGap=0,
        usWinAscent=max(asc, ymax), usWinDescent=max(-desc, -ymin),
        sxHeight=round(P.X), sCapHeight=round(P.H),
        achVendID=META["vendor"], usWeightClass=700 if bold else 400,
        # BOLD or REGULAR, plus USE_TYPO_METRICS
        fsSelection=(0x20 if bold else 0x40) | 0x80, version=4,
    )
    os2 = fb.font["OS/2"]
    os2.recalcUnicodeRanges(fb.font)
    os2.recalcCodePageRanges(fb.font)
    # unhinted: ask rasterisers for smart dropout control and smoothing
    # at every size (what gftools fix-unhinted writes)
    prep = newTable("prep")
    prep.program = ttProgram.Program()
    prep.program.fromAssembly(["PUSHW[]", "511", "SCANCTRL[]", "PUSHB[]", "4", "SCANTYPE[]"])
    fb.font["prep"] = prep
    gasp = newTable("gasp")
    gasp.gaspRange = {0xFFFF: 0x000F}
    fb.font["gasp"] = gasp
    fb.setupPost(italicAngle=-P.slant)
    addOpenTypeFeaturesFromString(fb.font, KERN + french_fea(G))
    out = FSPath(outdir) / f"{ps}.ttf"
    out.parent.mkdir(exist_ok=True)
    fb.save(str(out))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--style", default="Regular")
    ap.add_argument("--preset", default="sonoita", choices=PRESETS)
    defaults = Params()
    for k in ("W", "contrast", "pen_angle", "sq", "cond", "wobble", "bow", "wjit", "dot", "seed", "track", "X",
              "soft", "flare", "flare_len", "round_w", "narrow_w", "slant", "waist", "ends",
              "branch", "branch_angle", "bounce", "rock", "H", "A", "D", "dot_shape"):
        ap.add_argument(f"--{k}", type=type(getattr(defaults, k)), default=None)
    ap.add_argument("--classic-spacing", action="store_true", help="the five class side spaces, not optical spacing")
    ap.add_argument("--raw", action="store_true", help="skip curve fitting (the engine's dense outlines)")
    ap.add_argument("--picks", help="JSON from picker.html: {family, params, variants}")
    a = ap.parse_args()
    pre = PRESETS[a.preset]
    over = {k: v for k, v in vars(a).items() if k not in ("style", "preset", "picks", "raw", "classic_spacing") and v is not None}
    family, params = pre["family"], pre["params"]
    if a.style == "Bold" and "W" not in over and "bold_W" in pre:
        over["W"] = float(pre["bold_W"])
    if a.picks:
        import json
        pk = json.load(open(a.picks))
        family = pk.get("family", "Mine")
        params = {**pk.get("params", {}), "variants": pk.get("variants", {})}
        if a.style == "Bold" and "W" not in over and "bold_W" in pk:
            over["W"] = float(pk["bold_W"])
    P = Params(**{**params, **over})
    print(build(P, a.style, family=family, fit=not a.raw, spacing="classic" if a.classic_spacing else "optical"))
