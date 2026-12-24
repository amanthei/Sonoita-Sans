"""Skeleton → outline engine.

Each glyph is drawn as centre-line "skeleton" strokes (lines, elliptical arcs,
cubics). At build time every stroke is:

  1. nudged by a smooth per-glyph wobble field (hand-made feel)
  2. optionally bowed (straight lines get a faint curve, like a sign painter's)
  3. stroked with an elliptical "pen" (horizontals a touch thinner)
  4. optionally clipped (flat cuts on baseline / cap height)
  5. unioned into one clean outline
"""

import hashlib
import math
import random
from dataclasses import dataclass, field

import pathops
from pathops import LineCap, LineJoin, Path

CAPS = {"butt": LineCap.BUTT_CAP, "round": LineCap.ROUND_CAP, "square": LineCap.SQUARE_CAP}
JOINS = {"miter": LineJoin.MITER_JOIN, "round": LineJoin.ROUND_JOIN, "bevel": LineJoin.BEVEL_JOIN}


@dataclass
class Params:
    # vertical metrics
    upm: int = 1000
    H: float = 700  # cap height
    X: float = 470  # x-height (lowish, old-fashioned)
    A: float = 735  # ascender (pokes above caps)
    D: float = -205  # descender
    o: float = 12  # overshoot for rounds
    # pen
    W: float = 88  # stem weight
    contrast: float = 1.14  # horizontals = W / contrast
    sq: float = 1.10  # squareness of rounds (1 = true ellipse)
    cond: float = 0.9  # horizontal condensing of letter widths
    wgrow: float = 0.2  # heavier weights get wider (keeps counters open)
    # character
    wobble: float = 10.0  # amplitude of the hand-drawn wobble field (units)
    bow: float = 6.0  # how much straight lines bow (units per 500 of length)
    wjit: float = 0.0  # per-glyph weight jitter (fraction); >0 nudges bars off guides
    dot: float = 1.32  # dot diameter relative to W
    soft: float = 7.0  # ink-spread: radius that rounds off sharp corners
    seed: int = 1902  # year the Berlin U-Bahn opened
    # spacing
    track: float = 1.0
    sb: dict = field(default_factory=lambda: {
        "S": 58,  # straight stem
        "R": 40,  # round
        "D": 14,  # diagonal / open
        "T": 22,  # arm (T, F, L)
        "N": 30,  # in-between
    })

    @property
    def hw(self):  # half vertical stroke
        return self.W / 2

    @property
    def hh(self):  # half horizontal stroke
        return self.W / (2 * self.contrast)


class Stroke:
    def __init__(self, w=1.0, cap="butt", join="miter", clip=None, wobble=True):
        self.cmds = []
        self.w = w
        self.cap = cap
        self.join = join
        self.clip = clip
        self.wobble = wobble

    def _last(self):
        for c in reversed(self.cmds):
            if c[0] != "Z":
                return c[-1]
        return None

    def M(self, x, y):
        self.cmds.append(("M", (x, y)))
        return self

    def L(self, x, y):
        if not self.cmds:
            return self.M(x, y)
        self.cmds.append(("L", (x, y)))
        return self

    def C(self, c1, c2, p):
        self.cmds.append(("C", tuple(c1), tuple(c2), tuple(p)))
        return self

    def Z(self):
        self.cmds.append(("Z",))
        return self

    def A(self, cx, cy, rx, ry, a0, a1, sq=1.0):
        """Elliptical arc by parametric angle (degrees), any direction."""
        span = a1 - a0
        n = max(1, math.ceil(abs(span) / 90 - 1e-9))
        def P(t):
            return (cx + rx * math.cos(t), cy + ry * math.sin(t))
        def Dv(t):
            return (-rx * math.sin(t), ry * math.cos(t))
        start = P(math.radians(a0))
        last = self._last()
        if last is None:
            self.M(*start)
        elif math.dist(last, start) > 0.5:
            self.L(*start)
        for i in range(n):
            t0 = math.radians(a0 + span * i / n)
            t1 = math.radians(a0 + span * (i + 1) / n)
            k = 4 / 3 * math.tan((t1 - t0) / 4) * sq
            p0, p1 = P(t0), P(t1)
            d0, d1 = Dv(t0), Dv(t1)
            self.C((p0[0] + k * d0[0], p0[1] + k * d0[1]),
                   (p1[0] - k * d1[0], p1[1] - k * d1[1]), p1)
        return self


class Glyph:
    def __init__(self, name, uni, sb=("S", "S"), advance=None):
        self.name = name
        self.uni = uni
        self.sb = sb
        self.advance = advance  # fixed advance (e.g. space)
        self.strokes = []
        self.dots = []
        self.fills = []  # closed outlines filled as-is (no pen), e.g. comma

    def s(self, **kw):
        st = Stroke(**kw)
        self.strokes.append(st)
        return st

    def line(self, *pts, **kw):
        st = self.s(**kw)
        st.M(*pts[0])
        for p in pts[1:]:
            st.L(*p)
        return st

    def arc(self, cx, cy, rx, ry, a0, a1, sq=1.0, **kw):
        return self.s(**kw).A(cx, cy, rx, ry, a0, a1, sq)

    def ellipse(self, cx, cy, rx, ry, sq=1.0, **kw):
        return self.s(**kw).A(cx, cy, rx, ry, 90, 450, sq).Z()

    def dot(self, cx, cy, scale=1.0):
        self.dots.append((cx, cy, scale))

    def fill(self):
        st = Stroke()
        self.fills.append(st)
        return st


def ext(p, q, a=80, b=None):
    """Extend segment p→q by a before p and b after q (for clipping)."""
    b = a if b is None else b
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy) or 1
    ux, uy = dx / L, dy / L
    return (p[0] - ux * a, p[1] - uy * a), (q[0] + ux * b, q[1] + uy * b)


def x_at(p, q, y):
    """x on line p→q at height y."""
    if q[1] == p[1]:
        return p[0]
    return p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1])


def lerp(p, q, t):
    return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)


# ---------------------------------------------------------------- rendering

class Wobble:
    def __init__(self, rng, P):
        self.A = P.wobble
        self.P = P
        self.terms = []
        for axis in (0, 1):
            ts = []
            for wgt in (0.65, 0.35):
                lam = rng.uniform(650, 1400)
                ang = rng.uniform(0, math.tau)
                ts.append((wgt, math.cos(ang) * math.tau / lam,
                           math.sin(ang) * math.tau / lam, rng.uniform(0, math.tau)))
            self.terms.append(ts)
        self.guides = [0, P.X, P.H, P.A, P.D]

    def __call__(self, x, y):
        if not self.A:
            return x, y
        dx = sum(w * math.sin(fx * x + fy * y + ph) for w, fx, fy, ph in self.terms[0])
        dy = sum(w * math.sin(fx * x + fy * y + ph) for w, fx, fy, ph in self.terms[1])
        # letters still sit on the painter's guide lines: damp vertical
        # wobble near baseline / x-height / cap height
        d = min(abs(y - g) for g in self.guides)
        # bars hug their guide (skeleton sits hh inside it): keep those exact
        damp = max(0.0, min(1.0, (d - self.P.hh - 3) / (self.P.hh + self.P.o + 10)))
        return x + dx * self.A, y + dy * self.A * 0.6 * damp


def _guide_clip(st, guides, reach=40):
    """Stems that end on a guide line get extended a little and trimmed flat on it,
    so bowing / wobble can't tilt their cut and leave a step at a corner."""
    if st.clip is not None or any(c[0] not in "ML" for c in st.cmds) or len(st.cmds) < 2:
        return st.cmds, st.clip
    pts = [c[1] for c in st.cmds]
    lo = hi = None
    new = list(pts)
    for i, j in ((0, 1), (-1, -2)):
        p, q = pts[i], pts[j]
        dx, dy = p[0] - q[0], p[1] - q[1]
        if abs(dy) < 0.25 * abs(dx):
            continue
        gl = next((gy for gy in guides if abs(p[1] - gy) < 0.5), None)
        if gl is None:
            continue
        L = math.hypot(dx, dy)
        new[i] = (p[0] + dx / L * reach, p[1] + dy / L * reach)
        if dy < 0:
            lo = gl
        else:
            hi = gl
    if lo is None and hi is None:
        return st.cmds, None
    cmds = [("M", new[0])] + [("L", p) for p in new[1:]]
    return cmds, (lo, hi)


def _seed(name, P):
    h = hashlib.md5(f"{name}:{P.seed}".encode()).hexdigest()
    return int(h[:12], 16)


def _circle(cx, cy, r):
    k = 0.5523 * r
    p = Path()
    p.moveTo(cx + r, cy)
    p.cubicTo(cx + r, cy + k, cx + k, cy + r, cx, cy + r)
    p.cubicTo(cx - k, cy + r, cx - r, cy + k, cx - r, cy)
    p.cubicTo(cx - r, cy - k, cx - k, cy - r, cx, cy - r)
    p.cubicTo(cx + k, cy - r, cx + r, cy - k, cx + r, cy)
    p.close()
    return p


def _band(lo, hi):
    lo = -1e4 if lo is None else lo
    hi = 1e4 if hi is None else hi
    p = Path()
    p.moveTo(-1e4, lo)
    p.lineTo(1e4, lo)
    p.lineTo(1e4, hi)
    p.lineTo(-1e4, hi)
    p.close()
    return p


def outline(g: Glyph, P: Params) -> Path:
    rng = random.Random(_seed(getattr(g, "seed_name", g.name), P))
    wob = Wobble(rng, P)
    s = P.contrast
    jg = 1 + rng.uniform(-P.wjit, P.wjit)  # per-glyph, never per-stroke
    parts = []
    for st in g.strokes:
        f = wob if st.wobble else (lambda x, y: (x, y))
        cmds, clip = _guide_clip(st, wob.guides)
        sk = Path()
        cur = None
        for c in cmds:
            if c[0] == "M":
                cur = f(*c[1])
                sk.moveTo(cur[0], cur[1] * s)
            elif c[0] == "L":
                p1 = f(*c[1])
                L = math.dist(cur, p1)
                off = P.bow * min(L / 500, 1.2) * rng.choice((-1, 1)) * rng.uniform(0.5, 1.0)
                # bars and arms stay straight: a bowed bar wanders off its guide line
                flat = abs(p1[1] - cur[1]) < 0.25 * abs(p1[0] - cur[0])
                if off and L > 60 and not flat:
                    nx, ny = -(p1[1] - cur[1]) / L, (p1[0] - cur[0]) / L
                    a = lerp(cur, p1, 1 / 3)
                    b = lerp(cur, p1, 2 / 3)
                    sk.cubicTo(a[0] + nx * off, (a[1] + ny * off) * s,
                               b[0] + nx * off, (b[1] + ny * off) * s,
                               p1[0], p1[1] * s)
                else:
                    sk.lineTo(p1[0], p1[1] * s)
                cur = p1
            elif c[0] == "C":
                c1, c2, p1 = f(*c[1]), f(*c[2]), f(*c[3])
                sk.cubicTo(c1[0], c1[1] * s, c2[0], c2[1] * s, p1[0], p1[1] * s)
                cur = p1
            elif c[0] == "Z":
                sk.close()
        width = P.W * st.w * jg
        sk.stroke(width, CAPS[st.cap], JOINS[st.join], 4.0)
        sk = sk.transform(1, 0, 0, 1 / s, 0, 0)
        sk = pathops.simplify(sk, clockwise=True)
        if clip:
            sk = pathops.op(sk, _band(*clip), pathops.PathOp.INTERSECTION, clockwise=True)
        parts.append(sk)
    for st in g.fills:
        fp = Path()
        for c in st.cmds:
            if c[0] == "M":
                fp.moveTo(*wob(*c[1]))
            elif c[0] == "L":
                fp.lineTo(*wob(*c[1]))
            elif c[0] == "C":
                (a, b), (c_, d), (e, f_) = wob(*c[1]), wob(*c[2]), wob(*c[3])
                fp.cubicTo(a, b, c_, d, e, f_)
            elif c[0] == "Z":
                fp.close()
        parts.append(pathops.simplify(fp, clockwise=True))
    for cx, cy, sc in g.dots:
        x, y = wob(cx, cy)
        r = P.W * P.dot * sc / 2 * jg
        parts.append(pathops.simplify(_circle(x, y, r), clockwise=True))  # same winding as strokes, or overlaps cancel
    out = Path()
    for p in parts:
        out.addPath(p)
    out = pathops.simplify(out, clockwise=True)
    if P.soft > 0:
        out = soften(out, P.soft)
    return out


def _ring(path, r):
    ring = Path()
    path.draw(ring.getPen())
    ring.stroke(2 * r, LineCap.ROUND_CAP, LineJoin.ROUND_JOIN, 4.0)
    ring.convertConicsToQuads()
    return pathops.simplify(ring, clockwise=True)


def soften(path, r):
    """Morphological opening + closing: rounds convex and concave corners,
    like ink spreading on enamel or a worn letterpress block."""
    PO = pathops.PathOp
    # opening: erode then dilate -> rounds outside corners
    er = pathops.op(path, _ring(path, r), PO.DIFFERENCE, clockwise=True)
    op_ = pathops.op(er, _ring(er, r), PO.UNION, clockwise=True)
    # closing (smaller): dilate then erode -> fills crotches a touch
    rc = r * 0.6
    di = pathops.op(op_, _ring(op_, rc), PO.UNION, clockwise=True)
    return pathops.op(di, _ring(di, rc), PO.DIFFERENCE, clockwise=True)
