"""Curve fitting for release outlines.

The engine's outlines are made of many short pieces. Brush flares are
polylines sampled every few units, and Skia approximates stroked and softened
curves with strings of small quadratics. That's fine on screen, but it makes
heavy files, integer staircases once points are rounded, and outlines no one
could edit by hand.

`refit()` redraws the sampled polylines with as few cubic Béziers as fit
within `tol` font units (Schneider's algorithm, Graphics Gems 1990), and
keeps Skia's own curves, long edges and every real corner exactly. Then every
curve gets an on-curve point at its horizontal and vertical extremes, the way
type tools and hinting expect.
"""

import math

from fontTools.misc.bezierTools import splitCubicAtT
from pathops import Path

CORNER = math.radians(25)  # a turn sharper than this between pieces is a corner
TOL = 0.4  # max distance from the original outline, in font units


def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _add(a, b): return (a[0] + b[0], a[1] + b[1])
def _mul(a, k): return (a[0] * k, a[1] * k)
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]
def _len(a): return math.hypot(a[0], a[1])


def _unit(a):
    n = _len(a)
    return (a[0] / n, a[1] / n) if n > 1e-12 else (0.0, 0.0)


def _bez(c, t):
    u = 1 - t
    return (u ** 3 * c[0][0] + 3 * u * u * t * c[1][0] + 3 * u * t * t * c[2][0] + t ** 3 * c[3][0],
            u ** 3 * c[0][1] + 3 * u * u * t * c[1][1] + 3 * u * t * t * c[2][1] + t ** 3 * c[3][1])


def _d1(c, t):
    u = 1 - t
    return tuple(3 * u * u * (c[1][k] - c[0][k]) + 6 * u * t * (c[2][k] - c[1][k]) + 3 * t * t * (c[3][k] - c[2][k])
                 for k in (0, 1))


def _d2(c, t):
    u = 1 - t
    return tuple(6 * u * (c[2][k] - 2 * c[1][k] + c[0][k]) + 6 * t * (c[3][k] - 2 * c[2][k] + c[1][k])
                 for k in (0, 1))


# ---------------------------------------------------------------- read path

def _contours(path):
    """Contours as lists of pieces: 2 points for a line, 4 for a cubic."""
    out, segs, p0, start = [], [], None, None
    for verb, pts in path.segments:
        if verb == "moveTo":
            segs, p0, start = [], pts[0], pts[0]
        elif verb == "lineTo":
            segs.append((p0, pts[0]))
            p0 = pts[0]
        elif verb == "qCurveTo" and pts[-1] is None:
            # a closed loop of off-curve points only (a round dot): its
            # on-curve points are all implied, halfway between neighbours
            offs = list(pts[:-1])
            m = len(offs)
            start = p0 = _mul(_add(offs[-1], offs[0]), 0.5)
            segs = []
            for i, q in enumerate(offs):
                p1 = _mul(_add(q, offs[(i + 1) % m]), 0.5)
                segs.append((p0, _add(p0, _mul(_sub(q, p0), 2 / 3)), _add(p1, _mul(_sub(q, p1), 2 / 3)), p1))
                p0 = p1
        elif verb == "qCurveTo":
            # TrueType style: implied on-curve points between off-curves
            offs, end = list(pts[:-1]), pts[-1]
            for i, q in enumerate(offs):
                p1 = end if i == len(offs) - 1 else _mul(_add(q, offs[i + 1]), 0.5)
                segs.append((p0, _add(p0, _mul(_sub(q, p0), 2 / 3)), _add(p1, _mul(_sub(q, p1), 2 / 3)), p1))
                p0 = p1
        elif verb == "curveTo":
            segs.append((p0,) + tuple(pts))
            p0 = pts[-1]
        elif verb in ("closePath", "endPath"):
            if p0 is not None and _len(_sub(p0, start)) > 1e-6:
                segs.append((p0, start))
            segs = [s for s in segs if _len(_sub(s[-1], s[0])) > 1e-6 or len(s) == 4 and _seglen(s) > 1e-6]
            if segs:
                out.append(segs)
            p0 = None
    return out


def _seglen(s):
    if len(s) == 2:
        return _len(_sub(s[1], s[0]))
    pts = [_bez(s, i / 8) for i in range(9)]
    return sum(_len(_sub(pts[i + 1], pts[i])) for i in range(8))


def _t_out(s):
    """Unit direction leaving the start of a piece."""
    for q in s[1:]:
        if _len(_sub(q, s[0])) > 1e-6:
            return _unit(_sub(q, s[0]))
    return (0.0, 0.0)


def _t_in(s):
    """Unit direction arriving at the end of a piece."""
    for q in reversed(s[:-1]):
        if _len(_sub(s[-1], q)) > 1e-6:
            return _unit(_sub(s[-1], q))
    return (0.0, 0.0)


def _merge_tiny(segs, eps=0.3):
    """Skia leaves slivers a fraction of a unit long whose direction means
    nothing. Fold them into their neighbour so they can't fake a corner."""
    if len(segs) < 3:
        return segs
    out = []
    for s in segs:
        if _seglen(s) < eps and out:
            prev = out.pop()
            out.append(prev[:-1] + (s[-1],))
        else:
            out.append(s)
    if len(out) > 1 and _seglen(out[0]) < eps:
        first = out.pop(0)
        out[-1] = out[-1][:-1] + (first[-1],)
    return out


# ---------------------------------------------------------------- fitting

def _sample(run):
    """Points along a run of pieces, about 1.5 units apart, with every
    original junction kept."""
    pts = [run[0][0]]
    for s in run:
        n = max(1, math.ceil(_seglen(s) / 1.5))
        for i in range(1, n + 1):
            t = i / n
            pts.append(_add(s[0], _mul(_sub(s[1], s[0]), t)) if len(s) == 2 else _bez(s, t))
    return pts


def _chord(pts):
    d = [0.0]
    for i in range(1, len(pts)):
        d.append(d[-1] + _len(_sub(pts[i], pts[i - 1])))
    return [x / d[-1] for x in d] if d[-1] else [i / (len(pts) - 1) for i in range(len(pts))]


def _generate(pts, u, tl, tr):
    p0, p3 = pts[0], pts[-1]
    c00 = c01 = c11 = x0 = x1 = 0.0
    for p, t in zip(pts, u):
        b0, b1, b2, b3 = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        a1, a2 = _mul(tl, b1), _mul(tr, b2)
        c00 += _dot(a1, a1)
        c01 += _dot(a1, a2)
        c11 += _dot(a2, a2)
        tmp = _sub(p, _add(_mul(p0, b0 + b1), _mul(p3, b2 + b3)))
        x0 += _dot(a1, tmp)
        x1 += _dot(a2, tmp)
    det = c00 * c11 - c01 * c01
    seg = _len(_sub(p3, p0))
    al = ar = 0.0
    if abs(det) > 1e-12:
        al = (x0 * c11 - x1 * c01) / det
        ar = (c00 * x1 - c01 * x0) / det
    # Wu/Barsky heuristic: tiny or negative handles, or handles far longer
    # than the run (loops), fall back to a third of the chord
    if al < 1e-3 * seg or ar < 1e-3 * seg or al > 2 * seg or ar > 2 * seg:
        al = ar = seg / 3
    return (p0, _add(p0, _mul(tl, al)), _add(p3, _mul(tr, ar)), p3)


def _max_err(pts, c, u):
    worst, at = 0.0, len(pts) // 2
    for i in range(1, len(pts) - 1):
        d = _len(_sub(_bez(c, u[i]), pts[i]))
        if d > worst:
            worst, at = d, i
    return worst, at


def _true_err(pts, c):
    """Distance from each sample to the curve itself (not to its paired
    parameter), so a good fit isn't rejected for parametrisation alone."""
    curve = [_bez(c, i / 64) for i in range(65)]
    worst = 0.0
    for p in pts[1:-1]:
        d = min(_len(_sub(p, q)) for q in curve)
        worst = max(worst, d)
    return worst


def _reparam(c, pts, u):
    out = []
    for p, t in zip(pts, u):
        q, q1, q2 = _bez(c, t), _d1(c, t), _d2(c, t)
        diff = _sub(q, p)
        den = _dot(q1, q1) + _dot(diff, q2)
        out.append(min(1.0, max(0.0, t - _dot(diff, q1) / den)) if abs(den) > 1e-12 else t)
    return out


def _is_line(pts, tol):
    a, b = pts[0], pts[-1]
    d = _sub(b, a)
    L = _len(d)
    if L < 1e-9:
        return False
    n = (-d[1] / L, d[0] / L)
    return all(abs(_dot(_sub(p, a), n)) <= tol for p in pts)


def _fit(pts, tl, tr, tol, depth=0):
    if len(pts) == 2 or _is_line(pts, tol * 0.5):
        return [(pts[0], pts[-1])]
    u = _chord(pts)
    c = _generate(pts, u, tl, tr)
    err, split = _max_err(pts, c, u)
    if err <= tol:
        return [c]
    if err <= tol * 8:
        for _ in range(12):
            u = _reparam(c, pts, u)
            c = _generate(pts, u, tl, tr)
            err, split = _max_err(pts, c, u)
            if err <= tol:
                return [c]
        if _true_err(pts, c) <= tol:
            return [c]
    if depth > 24 or len(pts) < 4:
        return [c]
    split = min(max(split, 1), len(pts) - 2)
    tc = _unit(_sub(pts[split - 1], pts[split + 1]))
    if tc == (0.0, 0.0):
        tc = _unit(_sub(pts[split - 1], pts[split]))
    return (_fit(pts[:split + 1], tl, tc, tol, depth + 1)
            + _fit(pts[split:], _mul(tc, -1), tr, tol, depth + 1))


def _extrema(c):
    """Split a cubic at its interior horizontal and vertical extremes."""
    ts = []
    for k in (0, 1):
        a = -c[0][k] + 3 * c[1][k] - 3 * c[2][k] + c[3][k]
        b = 2 * (c[0][k] - 2 * c[1][k] + c[2][k])
        cc = c[1][k] - c[0][k]
        roots = []
        if abs(a) > 1e-9:
            disc = b * b - 4 * a * cc
            if disc >= 0:
                r = math.sqrt(disc)
                roots = [(-b + r) / (2 * a), (-b - r) / (2 * a)]
        elif abs(b) > 1e-9:
            roots = [-cc / b]
        ts += [t for t in roots if 0.02 < t < 0.98]
    ts = sorted(set(round(t, 4) for t in ts))
    # drop near-duplicates (an x and a y extreme almost together)
    keep = []
    for t in ts:
        if not keep or t - keep[-1] > 0.02:
            keep.append(t)
    if not keep:
        return [c]
    return [tuple(p) for p in splitCubicAtT(*c, *keep)]


# ---------------------------------------------------------------- refit

DENSE = 15.0  # straight pieces shorter than this, in a row, are a sampled curve
DENSE_C = 6.0  # and curve fragments shorter than this (Skia's ripples) join them


def refit(path, tol=TOL):
    """Redraw the engine's sampled polylines as a few smooth curves.

    Curves Skia already made are kept exactly, and so are long straight
    edges and every real corner. Only runs of three or more short pieces
    (brush flares, sampled swells, Skia's tiny fragments) are refitted, with tangents taken
    from the curves on either side so the joins stay smooth."""
    out = Path()
    for segs in _contours(path):
        segs = _merge_tiny(segs)
        n = len(segs)
        if n < 2:
            _emit(out, [q for s in segs for q in (_extrema(s) if len(s) == 4 else [s])])
            continue
        # junction j sits between piece j-1 (arriving) and piece j (leaving)
        corner = []
        for j in range(n):
            a, b = _t_in(segs[j - 1]), _t_out(segs[j])
            corner.append(math.acos(max(-1.0, min(1.0, _dot(a, b)))) > CORNER)
        dense = [_seglen(s) < (DENSE if len(s) == 2 else DENSE_C) for s in segs]

        def tangent(j, leaving):
            j %= n
            if corner[j]:
                return _t_out(segs[j]) if leaving else _mul(_t_in(segs[j - 1]), -1)
            if not dense[j - 1]:
                t = _t_in(segs[j - 1])  # a curve or long edge arrives: follow it
            elif not dense[j]:
                t = _t_out(segs[j])
            else:
                t = _unit(_add(_t_in(segs[j - 1]), _t_out(segs[j])))
            return t if leaving else _mul(t, -1)

        brk = [corner[j] or not (dense[j - 1] and dense[j]) for j in range(n)]
        if not any(brk):
            # a smooth loop made only of short pieces: start it at its
            # leftmost and rightmost junctions
            xs = [s[0][0] for s in segs]
            brk[xs.index(min(xs))] = brk[xs.index(max(xs))] = True
        k = brk.index(True)
        order = list(range(k, n)) + list(range(k))
        groups = []
        for j in order:
            if brk[j] or not groups:
                groups.append([j])
            else:
                groups[-1].append(j)
        pieces = []
        for g in groups:
            run = [segs[j] for j in g]
            if len(run) >= 3 and all(dense[j] for j in g):
                pts = _sample(run)
                for c in _fit(pts, tangent(g[0], True), tangent(g[-1] + 1, False), tol):
                    pieces += _extrema(c) if len(c) == 4 else [c]
            else:
                for sg in run:
                    pieces += _extrema(sg) if len(sg) == 4 else [sg]
        _emit(out, pieces)
    return out


def _emit(out, pieces):
    if not pieces:
        return
    out.moveTo(*pieces[0][0])
    for p in pieces:
        if len(p) == 2:
            out.lineTo(*p[1])
        else:
            out.cubicTo(*p[1], *p[2], *p[3])
    out.close()
