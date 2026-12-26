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
    contrast: float = 1.14  # thin strokes = W / contrast
    pen_angle: float = 0.0  # tilt of the pen's thin axis (0 = upright grotesk, ~25 = brush/chisel stress)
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
    flare: float = 0.0  # brush swell at free stroke ends (fraction of width)
    flare_len: float = 1.5  # how far back the swell starts (x W)
    flare_smooth: bool = False  # swell melts tangentially into the stem (no kink where it starts)
    round_w: float = 1.0  # width of round capitals (O C G D Q)
    narrow_w: float = 1.0  # width of narrow capitals (E F L S B P)
    seven_bar: bool = False  # continental crossed 7
    ends: str = "butt"  # free stroke ends: "butt" (cut) | "round" (show-card pen, neon tube)
    slant: float = 0.0  # forward lean in degrees (sign painter's casual)
    waist: float = 0.0  # raises crossbars and waists by this fraction of H (Craftsman)
    branch: float = 0.0  # arches spring from the stem this far down (x X); 0 = short grotesk crotch
    branch_angle: float = 58.0  # angle the branch leaves the stem, off vertical
    bounce: float = 0.0  # per-letter baseline bob in units (hand-set type, rubber stamps)
    rock: float = 0.0  # per-letter rotation in degrees
    dot_shape: str = "round"  # "round" | "square" (a brick) | "cut" (chiselled, London)
    flavor: str = "berlin"  # letterform family: "berlin" | "tucson" | "la" | "pdx" | "nl" | "fr" | "ldn"
    # per-letter structure: {"a": "la", "marks": "fr", ...} overrides flavor for that letter
    variants: dict = field(default_factory=dict)
    # spacing
    track: float = 1.0
    sb: dict = field(default_factory=lambda: {
        "S": 58,  # straight stem
        "R": 40,  # round
        "D": 14,  # diagonal / open
        "T": 22,  # arm (T, F, L)
        "N": 30,  # in-between
        "Hk": -95,  # a descending hook that tucks under its neighbour (italic f)
    })

    @property
    def hw(self):  # half thickness of a vertical stroke
        t = math.radians(self.pen_angle)
        return self.W / 2 * math.sqrt(math.cos(t) ** 2 + (math.sin(t) / self.contrast) ** 2)

    @property
    def hh(self):  # half thickness of a horizontal stroke
        t = math.radians(self.pen_angle)
        return self.W / 2 * math.sqrt(math.sin(t) ** 2 + (math.cos(t) / self.contrast) ** 2)

    def pen(self, inverse=False):
        """2x2 matrix that turns the oval pen into a circle (or back).
        The pen's thin axis is tilted by pen_angle, like a held brush or chisel."""
        t = math.radians(self.pen_angle)
        k = 1 / self.contrast if inverse else self.contrast
        c, sn = math.cos(t), math.sin(t)
        return (c * c + k * sn * sn, c * sn * (1 - k), c * sn * (1 - k), sn * sn + k * c * c)


class Stroke:
    def __init__(self, w=1.0, cap="butt", join="miter", clip=None, wobble=True, flare=True, clipx=None):
        self.cmds = []
        self.clipx = clipx  # (left, right): vertical cut, e.g. an arm trimmed on a stem's centre line
        self.flare = flare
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
    """Stem ends that sit on a guide line get extended a little and trimmed flat
    on it, so bowing / wobble / pen tilt can't slant the cut. Works for any stroke
    whose first or last segment is a straight line."""
    cm = st.cmds
    if st.clip is not None or len(cm) < 2 or cm[-1][0] == "Z":
        return cm, st.clip, {}
    cm = list(cm)
    lo = hi = None
    ext = {}
    ends = []
    if cm[0][0] == "M" and cm[1][0] == "L":
        ends.append((0, cm[0][1], cm[1][1]))
    if cm[-1][0] == "L":
        prev = cm[-2][-1]
        ends.append((-1, cm[-1][1], prev))
    for i, p, q in ends:
        dx, dy = p[0] - q[0], p[1] - q[1]
        if abs(dy) < 0.25 * abs(dx):
            continue
        gl = next((gy for gy in guides if abs(p[1] - gy) < 0.5), None)
        if gl is None:
            continue
        L = math.hypot(dx, dy)
        cm[i] = (cm[i][0], (p[0] + dx / L * reach, p[1] + dy / L * reach))
        ext[i] = p
        if dy < 0:
            lo = gl if lo is None else min(lo, gl)
        else:
            hi = gl if hi is None else max(hi, gl)
    if lo is None and hi is None:
        return st.cmds, None, {}
    return cm, (lo, hi), ext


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


def _cut(cx, cy, h, k=0.28):
    """A dot cut with a chisel: upright sides, top and bottom sloping down to
    the right, like the end of a flared stroke."""
    p = Path()
    p.moveTo(cx - h, cy - h + k * h)
    p.lineTo(cx - h, cy + h + k * h)
    p.lineTo(cx + h, cy + h - k * h)
    p.lineTo(cx + h, cy - h - k * h)
    p.close()
    return p


def _square(cx, cy, h):
    p = Path()
    p.moveTo(cx - h, cy - h)
    p.lineTo(cx - h, cy + h)
    p.lineTo(cx + h, cy + h)
    p.lineTo(cx + h, cy - h)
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
    m00, m01, m10, m11 = P.pen()
    i00, i01, i10, i11 = P.pen(inverse=True)
    fw = lambda q: (m00 * q[0] + m01 * q[1], m10 * q[0] + m11 * q[1])  # into round-pen space
    inv = lambda q: (i00 * q[0] + i01 * q[1], i10 * q[0] + i11 * q[1])  # back out
    inv_args = (i00, i10, i01, i11, 0, 0)
    jg = 1 + rng.uniform(-P.wjit, P.wjit)  # per-glyph, never per-stroke
    parts = []
    stroke_ends = []
    for st in g.strokes:
        f = wob if st.wobble else (lambda x, y: (x, y))
        cmds, clip, ext = _guide_clip(st, wob.guides)
        sk = Path()
        cur = None
        segs = []  # round-pen-space segments, for flaring the ends later
        for c in cmds:
            if c[0] == "M":
                cur = f(*c[1])
                sk.moveTo(*fw(cur))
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
                    q = (fw((a[0] + nx * off, a[1] + ny * off)), fw((b[0] + nx * off, b[1] + ny * off)), fw(p1))
                    sk.cubicTo(*q[0], *q[1], *q[2])
                    segs.append((fw(cur),) + q)
                else:
                    sk.lineTo(*fw(p1))
                    segs.append((fw(cur), fw(p1)))
                cur = p1
            elif c[0] == "C":
                c1, c2, p1 = fw(f(*c[1])), fw(f(*c[2])), f(*c[3])
                sk.cubicTo(*c1, *c2, *fw(p1))
                segs.append((fw(cur), c1, c2, fw(p1)))
                cur = p1
            elif c[0] == "Z":
                sk.close()
                segs = None  # closed: no ends to flare
        width = P.W * st.w * jg
        sk.stroke(width, CAPS[st.cap], JOINS[st.join], 4.0)
        sk.convertConicsToQuads()  # round caps / joins come out as conics
        sk = sk.transform(*inv_args)
        sk = pathops.simplify(sk, clockwise=True)
        if clip:
            sk = pathops.op(sk, _band(*clip), pathops.PathOp.INTERSECTION, clockwise=True)
        if st.clipx:
            sk = pathops.op(sk, _band(*st.clipx).transform(0, 1, 1, 0, 0, 0), pathops.PathOp.INTERSECTION, clockwise=True)
        wants_flare = st.flare and P.flare > 0
        wants_round = P.ends == "round" and st.cap == "butt"
        if segs and (wants_flare or wants_round):
            anchors = {i: fw(f(*ext[i])) for i in ext}
            stroke_ends.append((len(parts), segs, width, clip, anchors, wants_flare, wants_round))
        parts.append(sk)
    nstrokes = len(parts)
    flares = []
    for idx, segs, width, clip, anchors, wants_flare, wants_round in stroke_ends:
        others = [parts[j] for j in range(nstrokes) if j != idx]
        for end in (0, -1):
            fl = None
            if wants_flare:
                fl = _flare(segs, end, width, anchors.get(end), P, inv, inv_args, others, parts[idx])
            if fl is None and wants_round and end not in anchors:
                # free end on no guide line: the round pen's own tip
                tip = segs[0][0] if end == 0 else segs[-1][-1]
                if not _junction(segs, end, width, None, inv, others, parts[idx]):
                    fl = pathops.simplify(_circle(*tip, width / 2).transform(*inv_args), clockwise=True)
            if fl is not None:
                if clip:
                    fl = pathops.op(fl, _band(*clip), pathops.PathOp.INTERSECTION, clockwise=True)
                flares.append(fl)
    parts += flares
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
        if P.dot_shape == "square":
            shape = _square(x, y, r * 0.9)
        elif P.dot_shape == "cut":
            shape = _cut(x, y, r * 0.86)
        else:
            shape = _circle(x, y, r)
        parts.append(pathops.simplify(shape, clockwise=True))  # same winding as strokes, or overlaps cancel
    out = _union(parts)
    if P.soft > 0:
        out = _safe_soften(out, P.soft)
    return out


def _net_area(path):
    return sum(c.area if c.clockwise else -c.area for c in path.contours)


def _safe_soften(path, r):
    """Soften, but only accept a result that is the same shape: no counter lost
    and nearly the same ink. Skia can silently fill an open counter
    (seen on a bold n), so retry with a slightly different radius or a tiny
    nudge, and fall back to the crisp outline rather than ship a blob."""
    a0 = _net_area(path)

    def holes(pth):  # real counters only, not slivers
        return sum(1 for c in pth.contours if not c.clockwise and c.area > 0.004 * a0)

    n0 = holes(path)
    for rr, nd in ((r, 0), (r * 1.04, 0), (r * 0.96, 0), (r, 0.013), (r * 1.08, 0.021)):
        src = path if nd == 0 else path.transform(1, 0, 0, 1, nd, nd * 0.7)
        try:
            res = soften(src, rr)
        except pathops.PathOpsError:
            continue
        if holes(res) >= n0 and abs(_net_area(res) - a0) < 0.03 * a0:
            return res if nd == 0 else res.transform(1, 0, 0, 1, -nd, -nd * 0.7)
    SOFTEN_FAILURES.append(r)
    return path


SOFTEN_FAILURES = []


def _union(parts):
    """Union of all pieces. Skia occasionally rejects, or silently mangles,
    configurations with near-coincident edges (e.g. two bowls meeting on one
    bar). Each candidate is checked against the pieces on a point grid; on a
    mismatch the pieces are nudged by hundredths of a unit (invisible, but
    numerically different) and merged again."""
    parts = [p for p in parts if p.bounds != (0, 0, 0, 0)]
    if not parts:
        return Path()
    probes = _probes(parts)

    def ok(res):
        for pt, inside in probes:
            if res.contains(pt) != inside:
                return False
        return True

    best = None
    for k, nudge in enumerate((0.0, 0.01, -0.013, 0.021, 0.037, -0.041)):
        # every piece gets its own x AND y offset, so edges that pieces share
        # exactly (stem and bowl both clipped flat on the baseline) separate
        moved = [p if nudge == 0 else
                 p.transform(1, 0, 0, 1, nudge * ((i * 7) % 11 + 1) / 6,
                             nudge * ((i * 5) % 13 + 1) / 7)
                 for i, p in enumerate(parts)]
        out = Path()
        for p in moved:
            out.addPath(p)
        try:
            res = pathops.simplify(out, clockwise=True)
            if ok(res):
                return res
            best = best or res
        except pathops.PathOpsError:
            pass
        order = moved if k % 2 == 0 else moved[::-1]
        acc = order[0]
        try:
            for p in order[1:]:
                acc = pathops.op(acc, p, pathops.PathOp.UNION, clockwise=True)
            if ok(acc):
                return acc
            best = best or acc
        except pathops.PathOpsError:
            pass
    UNION_FAILURES.append(len(parts))
    return best if best is not None else out


UNION_FAILURES = []  # build.py reports these; should stay empty


def _probes(parts, n=48):
    """Grid points (avoiding exact edges) with their expected inside-ness."""
    xs0, ys0, xs1, ys1 = zip(*(p.bounds for p in parts))
    x0, y0, x1, y1 = min(xs0), min(ys0), max(xs1), max(ys1)
    pts = []
    for i in range(n):
        for j in range(n):
            pt = (x0 + (x1 - x0) * (i + 0.5137) / n, y0 + (y1 - y0) * (j + 0.4871) / n)
            pts.append((pt, any(p.contains(pt) for p in parts)))
    return pts


def _flatten(segs):
    pts = [segs[0][0]]
    for sg in segs:
        if len(sg) == 2:
            pts.append(sg[1])
        else:
            p0, c1, c2, p1 = sg
            for k in range(1, 17):
                t = k / 16
                u = 1 - t
                pts.append((u ** 3 * p0[0] + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t ** 3 * p1[0],
                            u ** 3 * p0[1] + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t ** 3 * p1[1]))
    return pts


def _end_dir(segs, end):
    """Tip of one end of a stroke and the unit direction pointing out of it."""
    pts = _flatten(segs)
    if end == 0:
        pts = pts[::-1]
    tip = pts[-1]
    k = len(pts) - 2
    while k > 0 and math.dist(pts[k], tip) < 1:
        k -= 1
    ux, uy = tip[0] - pts[k][0], tip[1] - pts[k][1]
    ul = math.hypot(ux, uy) or 1
    return tip, ux / ul, uy / ul


def _junction(segs, end, width, anchor, inv, others, own=None):
    """Is this end tucked inside another stroke, or buried in its own stroke
    (the bar of an e ending inside its bowl)? Then it is not a free terminal."""
    tip, ux, uy = _end_dir(segs, end)
    A = anchor or tip
    hw = width / 2
    if own is not None and anchor is None:
        if own.contains(inv((tip[0] + ux * 0.8 * hw, tip[1] + uy * 0.8 * hw))):
            return True
    if any(o.contains(inv(A)) for o in others):
        return True
    for side in (-1, 1):
        t = inv((A[0] - ux * 0.7 * hw - uy * side * 0.6 * hw, A[1] - uy * 0.7 * hw + ux * side * 0.6 * hw))
        if any(o.contains(t) for o in others):
            return True
    return False


def _flare(segs, end, width, anchor, P, inv, inv_args, others, own=None):
    """Brush swell at one end of an open stroke: a true variable-width outline
    following the stroke's own centre line (in round-pen space), widest at the
    end and easing back to the normal width. None if the end is a junction."""
    pts = _flatten(segs)
    if end == 0:
        pts = pts[::-1]
    tip = pts[-1]
    A = anchor or tip
    ext_len = math.dist(tip, A) if anchor else 0.0
    k = len(pts) - 2
    while k > 0 and math.dist(pts[k], tip) < 1:
        k -= 1
    ux, uy = tip[0] - pts[k][0], tip[1] - pts[k][1]
    ul = math.hypot(ux, uy) or 1
    ux, uy = ux / ul, uy / ul
    hw = width / 2
    if _junction(segs, end, width, anchor, inv, others, own):
        return None
    Lf = P.flare_len * P.W
    # smooth: stop just short of the full length, where the swell is already
    # tangent to the stem edge, so the outline never turns a corner
    need = ext_len + Lf * (0.96 if P.flare_smooth else 1.0)
    # centre line from the tip backwards, resampled every ~3 units
    tail = [(tip, 0.0)]
    acc = 0.0
    for i in range(len(pts) - 2, -1, -1):
        d = math.dist(pts[i], pts[i + 1])
        if d < 1e-6:
            continue
        stop = acc + d >= need
        seg_end = acc + d if not stop else need
        n = max(1, int((seg_end - acc) / 3))
        for j in range(1, n + 1):
            dd = acc + (seg_end - acc) * j / n
            tail.append((lerp(pts[i + 1], pts[i], (dd - acc) / d), dd))
        if stop:
            break
        acc += d
    if tail[-1][1] < 0.6 * need:
        return None  # stroke too short to swell
    left, right = [], []
    for idx, (p, dd) in enumerate(tail):
        pa = tail[max(idx - 1, 0)][0]
        pb = tail[min(idx + 1, len(tail) - 1)][0]
        tx, ty = pa[0] - pb[0], pa[1] - pb[1]
        tl = math.hypot(tx, ty) or 1
        nx, ny = -ty / tl, tx / tl
        da = dd - ext_len
        t = min(1.0, max(0.0, da / Lf))
        # swell eases in from 3% *inside* the stroke edge, so the two edges never
        # run exactly together (coincident edges leave hairline slits)
        if P.flare_smooth:
            r = hw * (1 + P.flare * (1 - t) ** 2)  # always just outside the edge
        else:
            r = hw * (1 + P.flare * (1 - t) ** 2 - 0.03 * t)
        left.append((p[0] + nx * r, p[1] + ny * r))
        right.append((p[0] - nx * r, p[1] - ny * r))
    ring = left[1:] + right[::-1]
    if P.ends == "round":
        # round the swollen tip too: half a circle from the right edge, out past
        # the tip, back to the left edge (still in round-pen space)
        r0 = hw * (1 + P.flare)
        nx, ny = -uy, ux
        n = 24
        for k in range(1, n):
            phi = math.pi * (1 - k / n)
            ring.append((tip[0] + r0 * (nx * math.cos(phi) + ux * math.sin(phi)),
                         tip[1] + r0 * (ny * math.cos(phi) + uy * math.sin(phi))))
    poly = Path()
    poly.moveTo(*left[0])
    for q in ring:
        poly.lineTo(*q)
    poly.close()
    return pathops.simplify(poly.transform(*inv_args), clockwise=True)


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
