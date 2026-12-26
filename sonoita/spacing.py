"""Optical spacing.

Every letter gets its side spaces from its own shape, not from a handful of
classes. For each side, measure how far the outline sits back from the
letter's outermost point at every height in its zone (x-height for
lowercase, cap height for capitals and figures). A flat stem sits right at
its edge and gets the full stem space. A round side, an open counter or a
diagonal leaves light in the gap already, so it needs less:

    side = stem space * (1 + capitals extra, for capitals and figures)
           - roundness * mean(min(depth, depth limit * zone height))

The depth limit keeps very open sides (T, L, r, c) from collapsing to
nothing, and makes a brush flare poking out a few units count for little. Accented letters take their base letter's spacing exactly, and
punctuation and symbols keep their class values, scaled with the stem space. Both can be nudged by hand:
`spacing.json` stores the four numbers per style plus any per-letter
adjustments, and `spacing.html` is the tool that writes it.
"""

import json
import math
import unicodedata
from pathlib import Path as FSPath

STEP = 5  # sample every 5 units up the zone

# Fitted on Sonoita Regular to the hand-set class values (n H l 58, o O 40,
# A V v 14, T 22), so the overall colour starts where it was and each letter
# then gets its own value.
DEFAULTS = {"ref": 65.0, "k": 0.98, "cap": 0.08, "caps": 0.0}
REF0 = 65.0  # punctuation and symbols scale their class values by ref / REF0

FILE = FSPath(__file__).resolve().parent.parent / "spacing.json"


def load(path=FILE):
    try:
        data = json.loads(FSPath(path).read_text())
    except FileNotFoundError:
        data = {}
    return data


def style_settings(data, style):
    s = data.get(style, {})
    return {**DEFAULTS, **s.get("params", {})}, s.get("adjust", {})


# ---------------------------------------------------------------- geometry

def _polys(path):
    """Outline as closed polygons, curves sampled every couple of units."""
    out, cur = [], []
    p0 = start = None
    for verb, pts in path.segments:
        if verb == "moveTo":
            cur, p0, start = [pts[0]], pts[0], pts[0]
        elif verb == "lineTo":
            cur.append(pts[0])
            p0 = pts[0]
        elif verb in ("qCurveTo", "curveTo"):
            if pts[-1] is None:  # all-off-curve loop (a round dot)
                offs = list(pts[:-1])
                m = len(offs)
                mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                start = p0 = mid(offs[-1], offs[0])
                cur = [p0]
                for i, q in enumerate(offs):
                    p1 = mid(q, offs[(i + 1) % m])
                    cur += _quad(p0, q, p1)
                    p0 = p1
                continue
            if verb == "curveTo":
                c1, c2, p1 = pts
                n = max(4, int((math.dist(p0, c1) + math.dist(c1, c2) + math.dist(c2, p1)) / 2))
                for i in range(1, n + 1):
                    t = i / n
                    u = 1 - t
                    cur.append((u ** 3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p1[0],
                                u ** 3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p1[1]))
                p0 = p1
            else:
                offs, end = list(pts[:-1]), pts[-1]
                for i, q in enumerate(offs):
                    p1 = end if i == len(offs) - 1 else ((q[0] + offs[i + 1][0]) / 2, (q[1] + offs[i + 1][1]) / 2)
                    cur += _quad(p0, q, p1)
                    p0 = p1
        elif verb in ("closePath", "endPath"):
            if cur:
                out.append(cur)
            cur = []
    return out


def _quad(p0, q, p1):
    n = max(4, int((math.dist(p0, q) + math.dist(q, p1)) / 2))
    pts = []
    for i in range(1, n + 1):
        t = i / n
        u = 1 - t
        pts.append((u * u * p0[0] + 2 * u * t * q[0] + t * t * p1[0], u * u * p0[1] + 2 * u * t * q[1] + t * t * p1[1]))
    return pts


def profile(path, lo, hi):
    """Depth of the outline behind its outermost point, left and right, at
    every STEP up the zone [lo, hi]. None where there is no ink at that
    height."""
    polys = _polys(path)
    xmin, _, xmax, _ = path.bounds
    ys = [lo + STEP / 2 + i * STEP for i in range(int((hi - lo) / STEP))]
    L, R = [], []
    for y in ys:
        xs = []
        for poly in polys:
            for i in range(len(poly)):
                (x0, y0), (x1, y1) = poly[i - 1], poly[i]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        if xs:
            L.append(round(min(xs) - xmin, 1))
            R.append(round(xmax - max(xs), 1))
        else:
            L.append(None)
            R.append(None)
    return L, R


def auto_side(depths, zone, upper, p):
    """Stem space minus the mean light behind the side's furthest point,
    each sample's depth limited to `cap` of the zone (HT Letterspacer's
    idea). None (no ink at that height) counts as fully open."""
    if not depths:
        return p["ref"]
    cap = p["cap"] * zone
    mean = sum(cap if d is None else min(d, cap) for d in depths) / len(depths)
    return p["ref"] * (1 + (p["caps"] if upper else 0)) - p["k"] * mean


# ---------------------------------------------------------------- per glyph

def mode(name, g, cmap):
    """'auto', ('inherit', base) or 'class' for one glyph."""
    if g.uni is None or "." in name:
        return "class"
    ch = chr(g.uni)
    d = unicodedata.normalize("NFD", ch)
    if len(d) > 1 and d[0] != ch and ord(d[0]) in cmap:
        return ("inherit", cmap[ord(d[0])])
    cat = unicodedata.category(ch)
    if cat in ("Lu", "Ll", "Nd"):
        return "auto"
    return "class"


def zone(g, P):
    """(lo, hi, upper) measuring zone for an auto-spaced glyph."""
    cat = unicodedata.category(chr(g.uni))
    if cat == "Ll":
        return 0.0, P.X, False
    return 0.0, P.H, True


def solve(G, paths, P, style, data=None, collect=None):
    """Side spaces for every outlined glyph: name -> (dx, advance), where dx
    moves the outline into place. `collect` gets what the spacing tool needs."""
    params, adjust = style_settings(load() if data is None else data, style)
    cmap = {g.uni: n for n, g in G.items() if g.uni is not None}
    sides, modes = {}, {}
    for name, path in paths.items():
        g = G[name]
        m = mode(name, g, cmap)
        if isinstance(m, tuple) and m[1] not in paths:
            m = "class"
        modes[name] = m
        if m == "auto":
            lo, hi, up = zone(g, P)
            L, R = profile(path, lo, hi)
            base = (auto_side(L, hi - lo, up, params), auto_side(R, hi - lo, up, params))
            if collect is not None:
                collect[name] = dict(mode="auto", L=L, R=R, zh=hi - lo, uc=up)
        elif m == "class":
            k = params["ref"] / REF0  # tighter or looser overall carries them along
            base = (P.sb[g.sb[0]] * P.track * k, P.sb[g.sb[1]] * P.track * k)
            if collect is not None:
                collect[name] = dict(mode="class", classL=base[0] / k, classR=base[1] / k)
        else:
            continue
        a = adjust.get(name, [0, 0])
        sides[name] = (round(base[0] + a[0]), round(base[1] + a[1]))
        if collect is not None:
            collect[name]["adj"] = list(a)
            collect[name]["side"] = list(sides[name])  # what the tool compares against
    out = {}
    for name, path in paths.items():
        xmin, _, xmax, _ = path.bounds
        if name in sides:
            lsb, rsb = sides[name]
            out[name] = (lsb - xmin, round(xmax - xmin) + lsb + rsb)
    for name, path in paths.items():
        m = modes[name]
        if not isinstance(m, tuple):
            continue
        base = m[1]
        bdx, badv = out[base]
        xmin, _, xmax, _ = path.bounds
        # same place and width as the base letter. A mark wider than the
        # letter (ï) widens the advance instead of hanging into its neighbours.
        dx, adv = bdx, badv
        over_l = -(xmin + dx)
        if over_l > 0:
            dx += over_l
            adv += over_l
        over_r = (xmax + dx) - adv
        if over_r > 0:
            adv += over_r
        out[name] = (dx, round(adv))
        if collect is not None:
            collect[name] = dict(mode="inherit", base=base)
    if collect is not None:
        collect["__params__"] = params
    return out
