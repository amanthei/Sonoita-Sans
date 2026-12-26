"""Sonoita letterforms (and the archived sibling families).

Every glyph is a set of centre-line skeletons. Coordinates are font units
(UPM 1000). Stems are centred on their x, horizontal arms sit `hh` inside
their guide line so the *ink* lands exactly on baseline / x-height / caps.

Period quirks baked in:
  * low, crossbar A and high-waisted E, F, H, B
  * splayed M, crossed W/w, descending J, spurred G, straight-tailed Q
  * flat-topped 3, long-flagged 1, tailed l and t
  * oversized round dots against flat-cut strokes
"""

import math

from .geom import Glyph, Stroke, ext, lerp, x_at


def build_glyphs(P):
    H, X, A, D, o = P.H, P.X, P.A, P.D, P.o
    hw, hh = P.hw, P.hh
    sq = P.sq
    c = P.cond * (1 + P.wgrow * (P.W - 88) / 88)
    cr = c * P.round_w  # round capitals (Roman proportions widen these)
    cn = c * P.narrow_w  # narrow capitals
    CLIP_C = (0, H)  # flat cuts on baseline & cap height
    CLIP_X = (0, X)
    yt, yb = H - hh, hh  # cap-height / baseline arm skeletons
    xt = X - hh

    # strokes that grow out of a stem start this far inside it, so their
    # outer edge never has to line up exactly with the stem's edge
    J = 0.5 * hw
    wst = P.waist * H  # Craftsman: crossbars and waists ride high
    def V(key):
        """Which city's structure this letter (or group of marks) takes."""
        return P.variants.get(key, P.flavor)

    MK = V("marks") == "fr"  # accents, cedilla and guillemets drawn as pen strokes

    def wedge(g, x, top, key=None):
        """Amsterdam: the slanted entry stroke of old Dutch book type, a small
        wedge on the top left of a lowercase stem (x = stem centre)."""
        if V(key or g.name) != "nl":
            return
        s_, d_ = 0.55 * P.W, 1.15 * P.W
        x0 = x - 0.4 * hw
        # from the stem's own top-left corner, so no corner pokes past the slope
        g.fill().M(x0, top).L(x - hw, top).L(x - hw - s_, top - 0.24 * d_).L(x0, top - d_).Z()

    K = 0.552 * sq

    # how far below the bowl top a branch leaves the stem: a short grotesk
    # crotch by default, or deep down the stem like a broad-pen italic
    RISE = P.branch * X if P.branch else 0.62 * P.W
    TH = math.radians(P.branch_angle)  # branch angle off vertical

    def from_stem(st, sx, cx, top):
        """Start inside the stem and climb out at ~35 degrees into the bowl top (cx, top)."""
        m = 1 if cx > sx else -1
        dx = abs(cx - sx)
        ya = top - RISE
        L1 = 0.5 * RISE / math.cos(TH)
        st.M(sx, ya)
        st.C((sx + m * L1 * math.sin(TH), ya + L1 * math.cos(TH)), (cx - m * 0.45 * dx, top), (cx, top))

    def into_stem(st, sx, cx, bot):
        """From the bowl bottom (cx, bot), mirror of from_stem back into the stem."""
        m = 1 if cx > sx else -1
        dx = abs(cx - sx)
        yb = bot + RISE
        L1 = 0.5 * RISE / math.cos(TH)
        st.C((cx - m * 0.45 * dx, bot), (sx + m * L1 * math.sin(TH), yb - L1 * math.cos(TH)), (sx, yb))

    def stem_bowl(g, sx, cx, rf, top, bot):
        """A bowl that grows out of a stem (b d g p q): crotches, not overlaps."""
        m = 1 if cx > sx else -1
        cy, ry = (top + bot) / 2, (top - bot) / 2
        st = g.s()
        from_stem(st, sx, cx, top)
        st.A(cx, cy, rf, ry, 90, 90 - m * 180, sq)
        into_stem(st, sx, cx, bot)

    def ry_round(top, bot=0.0):
        return (top - bot) / 2 + o - hh

    G = {}

    def glyph(name, uni, sb=("S", "S"), advance=None):
        g = Glyph(name, uni, sb, advance)
        G[name] = g
        return g

    def diag(g, p, q, clip, a=90, b=None, **kw):
        p2, q2 = ext(p, q, a, a if b is None else b)
        return g.line(p2, q2, clip=clip, **kw)

    def dot_r(scale=1.0):
        return P.W * P.dot * scale / 2

    # ------------------------------------------------------------ CAPITALS

    g = glyph("A", 0x41, ("D", "D"))
    w = 450 * c
    L0, L1 = (0, 0), (w / 2 - 20, H)
    R0, R1 = (w / 2 + 20, H), (w, 0)
    diag(g, L0, L1, CLIP_C)
    diag(g, R0, R1, CLIP_C)
    yb_ = 0.27 * H
    g.line((x_at(L0, L1, yb_), yb_), (x_at(R0, R1, yb_), yb_))

    def B_shape(g, x1, ru, x2, rl, ym):
        g.line((0, 0), (0, H))
        g.s().M(0, yt).L(x1, yt).A(x1, (yt + ym) / 2, ru, (yt - ym) / 2, 90, -90, sq).L(0, ym)
        g.s().M(0, ym).L(x2, ym).A(x2, (ym + yb) / 2, rl, (ym - yb) / 2, 90, -90, sq).L(0, yb)

    g = glyph("B", 0x42, ("S", "R"))
    B_shape(g, 170 * cn, 125 * cn, 180 * cn, 152 * cn, 0.545 * H + wst)

    g = glyph("C", 0x43, ("R", "N"))
    rx = 215 * cr
    g.arc(rx, H / 2, rx, ry_round(H), 48, 312, sq)

    g = glyph("D", 0x44, ("S", "R"))
    x1, rx = 140 * cr, 235 * cr
    g.line((0, 0), (0, H))
    g.s().M(0, yt).L(x1, yt).A(x1, H / 2, rx, (yt - yb) / 2, 90, -90, sq).L(0, yb)

    g = glyph("E", 0x45, ("S", "T"))
    g.line((0, 0), (0, H))
    g.line((0, yt), (300 * cn, yt))
    g.line((0, 0.56 * H + wst), (262 * cn, 0.56 * H + wst))
    g.line((0, yb), (315 * cn, yb))

    g = glyph("F", 0x46, ("S", "T"))
    g.line((0, 0), (0, H))
    g.line((0, yt), (300 * cn, yt))
    g.line((0, 0.53 * H + wst), (252 * cn, 0.53 * H + wst))

    g = glyph("G", 0x47, ("R", "S"))
    rx = 222 * cr
    # bowl runs straight on into the spur: one stroke, so its edge is continuous
    g.arc(rx, H / 2, rx, ry_round(H), 46, 345, sq)
    # crossbar turns the corner into the spur: one stroke, crisp corner
    g.line((rx, H / 2 - hh), (2 * rx, H / 2 - hh), (2 * rx, -90), clip=(0, None))

    g = glyph("H", 0x48)
    w = 360 * c
    g.line((0, 0), (0, H))
    g.line((w, 0), (w, H))
    g.line((0, 0.565 * H + wst), (w, 0.565 * H + wst))

    g = glyph("I", 0x49)
    g.line((0, 0), (0, H))

    g = glyph("J", 0x4A, ("D", "S"))
    rj = 112 * c
    bot = D + 18 + hh
    g.s().M(0, H).L(0, 40).A(-rj, 40, rj, 40 - bot, 0, -168, sq)

    g = glyph("K", 0x4B, ("S", "D"))
    p, q = (318 * c, H), (0, 0.33 * H)
    # the arm runs past the stem's centre line and is cut there, vertically,
    # so its end sits deep inside the stem however the stem bows
    diag(g, p, q, CLIP_C, a=90, b=hw, clipx=(0, None))
    diag(g, lerp(q, p, 0.40), (345 * c, 0), CLIP_C, a=0, b=90)
    g.line((0, 0), (0, H))

    g = glyph("L", 0x4C, ("S", "T"))
    g.line((0, 0), (0, H))
    g.line((0, yb), (292 * cn, yb))

    g = glyph("M", 0x4D, ("N", "N"))
    w, sp = 478 * c, 30 * c
    diag(g, (0, 0), (sp, H), CLIP_C)
    diag(g, (w, 0), (w - sp, H), CLIP_C)
    a0, a1 = ext((sp, H), (w / 2, 0.15 * H), 90, 0)
    b0, b1 = ext((w / 2, 0.15 * H), (w - sp, H), 0, 90)
    g.line(a0, (w / 2, 0.15 * H), b1, clip=CLIP_C)

    g = glyph("N", 0x4E)
    w = 365 * c
    g.line((0, 0), (0, H))
    g.line((w, 0), (w, H))
    diag(g, (0, H), (w, 0), CLIP_C)

    g = glyph("O", 0x4F, ("R", "R"))
    rx = 232 * cr
    g.ellipse(rx, H / 2, rx, ry_round(H), sq)

    g = glyph("P", 0x50, ("S", "R"))
    x1, rp, ym = 160 * cn, 150 * cn, 0.43 * H + wst
    g.line((0, 0), (0, H))
    g.s().M(0, yt).L(x1, yt).A(x1, (yt + ym) / 2, rp, (yt - ym) / 2, 90, -90, sq).L(0, ym)

    g = glyph("Q", 0x51, ("R", "D"))
    rx = 232 * cr
    g.ellipse(rx, H / 2, rx, ry_round(H), sq)
    if V("Q") in ("tucson", "la", "pdx", "nl", "ldn"):
        # long brush tail, like the Q in carved Spanish colonial capitals
        g.s(w=0.9).M(rx * 0.72, 0.06 * H).C((rx * 1.1, -30), (2 * rx - 40 * cr, -66), (2 * rx + 92 * cr, -44))
    else:
        g.line((rx - 30 * c, 0.17 * H), (2 * rx + 95 * c, -55), w=0.92)

    g = glyph("R", 0x52, ("S", "D"))
    x1, rp, ym = 160 * c, 152 * c, 0.48 * H + wst
    g.line((0, 0), (0, H))
    g.s().M(0, yt).L(x1, yt).A(x1, (yt + ym) / 2, rp, (yt - ym) / 2, 90, -90, sq).L(0, ym)
    diag(g, (x1 - 5 * c, ym), (352 * c, 0), CLIP_C, a=0, b=90)

    def S_shape(g, top, cx, rxu, rxl, ymf, a_top=28, a_bot=-152, **kw):
        yT, yB = top + o - hh, hh - o
        ym = ymf * top
        cyu, ryu = (yT + ym) / 2, (yT - ym) / 2
        cyl, ryl = (ym + yB) / 2, (ym - yB) / 2
        st = g.s(**kw)
        st.A(cx + (rxl - rxu) * 0.25, cyu, rxu, ryu, a_top, 270, sq)
        st.A(cx + (rxl - rxu) * 0.25, cyl, rxl, ryl, 90, a_bot, sq)
        return cx

    g = glyph("S", 0x53, ("R", "R"))
    S_shape(g, H, 200 * cn, 172 * cn, 196 * cn, 0.535)

    g = glyph("T", 0x54, ("T", "T"))
    w = 390 * c
    g.line((0, yt), (w, yt))
    g.line((w / 2, 0), (w / 2, yt))

    g = glyph("U", 0x55)
    rx, ry = 182 * c, 215
    cy = ry + hh - o
    g.s().M(0, H).L(0, cy).A(rx, cy, rx, ry, 180, 360, sq).L(2 * rx, H)

    g = glyph("V", 0x56, ("D", "D"))
    w = 440 * c
    diag(g, (0, H), (w / 2 - 16, 0), CLIP_C)
    diag(g, (w / 2 + 16, 0), (w, H), CLIP_C)

    g = glyph("W", 0x57, ("D", "D"))
    s = c
    for (p, q), wt in ((((0, H), (150 * s, 0)), 1.0), (((166 * s, 0), (392 * s, H)), 0.84),
                       (((196 * s, H), (422 * s, 0)), 0.84), (((438 * s, 0), (588 * s, H)), 1.0)):
        diag(g, p, q, CLIP_C, w=wt)

    g = glyph("X", 0x58, ("D", "D"))
    w = 405 * c
    diag(g, (18 * c, H), (w, 0), CLIP_C)
    diag(g, (0, 0), (w - 18 * c, H), CLIP_C)

    g = glyph("Y", 0x59, ("D", "D"))
    w, yj = 425 * c, 0.43 * H
    diag(g, (0, H), (w / 2, yj), CLIP_C, a=90, b=8)
    diag(g, (w, H), (w / 2, yj), CLIP_C, a=90, b=8)
    g.line((w / 2, yj), (w / 2, 0))

    g = glyph("Z", 0x5A, ("N", "N"))
    g.line((12 * c, yt), (365 * c, yt), (0, yb), (378 * c, yb))

    # ------------------------------------------------------------ lowercase

    ryx = ry_round(X)

    g = glyph("a", 0x61, ("R", "S"))
    a_cx = 158 * c  # where the acute sits
    A1 = V("a") in ("la", "pdx")
    if A1:
        # casual show-card a / chancery italic a: one bowl on a stem, like the menu boards
        r = 372 * c
        g.line((r, 0), (r, X))
        stem_bowl(g, r, 182 * c, 186 * c, X + o - hh, hh - o)
        a_cx = 186 * c
    r, ra, rya = 272 * c, 132 * c, 122
    cyt = X + o - hh - rya
    ybw = 0.56 * X
    bx, brx = 118 * c, 114 * c
    bb = hh - o
    if not A1:
        g.s().M(r, 0).L(r, cyt).A(r - ra, cyt, ra, rya, 0, 158, sq)
        st = g.s().M(r, ybw).L(bx, ybw).A(bx, (ybw + bb) / 2, brx, (ybw - bb) / 2, 90, 270, sq)
        into_stem(st, r, bx, bb)

    def bowl(g, cx, rx, stem=None):
        if stem == "L":
            cx, rx = cx + J / 2, rx - J / 2
        elif stem == "R":
            cx, rx = cx - J / 2, rx - J / 2
        g.ellipse(cx, X / 2, rx, ryx, sq)

    g = glyph("b", 0x62, ("S", "R"))
    g.line((0, 0), (0, A))
    stem_bowl(g, 0, 205 * c, 200 * c, X + o - hh, hh - o)

    g = glyph("c", 0x63, ("R", "N"))
    rx = 190 * c
    g.arc(rx, X / 2, rx, ryx, 46, 314, sq)

    g = glyph("d", 0x64, ("R", "S"))
    g.line((400 * c, 0), (400 * c, A))
    stem_bowl(g, 400 * c, 195 * c, 200 * c, X + o - hh, hh - o)

    g = glyph("e", 0x65, ("R", "N"))
    rx = 200 * c
    if V("e") == "la":
        # casual e: the bar climbs into the bowl instead of running level
        te = 9
        Ee = (rx + rx * math.cos(math.radians(te)), X / 2 + ryx * math.sin(math.radians(te)))
        g.line((J, X / 2 - 22), Ee).A(rx, X / 2, rx, ryx, te, 322, sq)  # starts buried in the bowl
    else:
        g.line((0, X / 2), (2 * rx, X / 2)).A(rx, X / 2, rx, ryx, 0, 322, sq)

    FP = V("f") == "pdx"
    g = glyph("f", 0x66, ("Hk", "D") if FP else ("D", "D"))
    rf, ryf = 108 * c, 112
    cyf = A + o - hh - ryf
    if FP:
        # chancery f: the stem drops through the baseline and hooks back left
        ryb = 104
        by = D + 18 + hh + ryb
        g.s().A(-rf, by, rf, ryb, 200, 360, sq).L(0, cyf).A(rf, cyf, rf, ryf, 180, 42, sq)
    else:
        g.s().M(0, 0).L(0, cyf).A(rf, cyf, rf, ryf, 180, 42, sq)
    g.line((-78 * c, xt), (175 * c, xt), flare=V("f") != "nl")

    g = glyph("g", 0x67, ("R", "S"))
    r = 392 * c
    stem_bowl(g, r, 192 * c, 196 * c, X + o - hh, hh - o)
    bot = D + 8 + hh
    g.s().M(r, X).L(r, 0).A(r - 192 * c, 0, 192 * c, -bot, 0, -158, sq)

    def arch(g, x0, rx, top=X, a_end=0, down=True):
        ry = 158
        cy = top + o - hh - ry
        st = g.s()
        from_stem(st, x0, x0 + rx, cy + ry)
        st.A(x0 + rx, cy, rx, ry, 90, a_end, sq)
        if down:
            st.L(x0 + 2 * rx, 0)
        return st

    g = glyph("h", 0x68)
    g.line((0, 0), (0, A))
    arch(g, 0, 180 * c)

    g = glyph("i", 0x69)
    g.line((0, 0), (0, X))
    g.dot(0, X + 95 + dot_r())

    g = glyph("j", 0x6A, ("D", "S"))
    rj = 108 * c
    bot = D + 18 + hh
    g.s().M(0, X).L(0, 20).A(-rj, 20, rj, 20 - bot, 0, -165, sq)
    g.dot(0, X + 95 + dot_r())

    g = glyph("k", 0x6B, ("S", "D"))
    p, q = (288 * c, X), (0, 0.30 * X)
    diag(g, p, q, CLIP_X, a=90, b=hw, clipx=(0, None))
    diag(g, lerp(q, p, 0.42), (305 * c, 0), CLIP_X, a=0, b=90)
    g.line((0, 0), (0, A))

    g = glyph("l", 0x6C, ("S", "N"))
    rl = 98 * c
    ty = 118
    g.s().M(0, A).L(0, ty).A(rl, ty, rl, ty - hh + o, 180, 305, sq)

    g = glyph("m", 0x6D)
    rx = 142 * c
    g.line((0, 0), (0, X))
    arch(g, 0, rx)
    arch(g, 2 * rx, rx)

    g = glyph("n", 0x6E)
    g.line((0, 0), (0, X))
    arch(g, 0, 180 * c)

    g = glyph("o", 0x6F, ("R", "R"))
    bowl(g, 202 * c, 202 * c)

    g = glyph("p", 0x70, ("S", "R"))
    g.line((0, D), (0, X))
    stem_bowl(g, 0, 205 * c, 200 * c, X + o - hh, hh - o)

    g = glyph("q", 0x71, ("R", "S"))
    g.line((400 * c, D), (400 * c, X))
    stem_bowl(g, 400 * c, 195 * c, 200 * c, X + o - hh, hh - o)

    g = glyph("r", 0x72, ("S", "D"))
    g.line((0, 0), (0, X))
    arch(g, 0, 150 * c, a_end=52, down=False)

    g = glyph("s", 0x73, ("R", "R"))
    S_shape(g, X, 168 * c, 146 * c, 164 * c, 0.53)

    g = glyph("t", 0x74, ("D", "N"))
    rt, ty = 98 * c, 108
    g.s().M(0, X + 128).L(0, ty).A(rt, ty, rt, ty - hh + o, 180, 306, sq)
    g.line((-82 * c, xt), (172 * c, xt), flare=V("t") != "nl")

    g = glyph("u", 0x75)
    rx, ry = 180 * c, 158
    cy = ry + hh - o
    st = g.s().M(0, X).L(0, cy).A(rx, cy, rx, ry, 180, 270, sq)
    into_stem(st, 2 * rx, rx, cy - ry)
    g.line((2 * rx, X), (2 * rx, 0))

    g = glyph("v", 0x76, ("D", "D"))
    w = 382 * c
    diag(g, (0, X), (w / 2 - 13, 0), CLIP_X)
    diag(g, (w / 2 + 13, 0), (w, X), CLIP_X)

    g = glyph("w", 0x77, ("D", "D"))
    for (p, q), wt in ((((0, X), (122 * c, 0)), 1.0), (((136 * c, 0), (318 * c, X)), 0.84),
                       (((168 * c, X), (350 * c, 0)), 0.84), (((364 * c, 0), (486 * c, X)), 1.0)):
        diag(g, p, q, CLIP_X, w=wt)

    g = glyph("x", 0x78, ("D", "D"))
    w = 362 * c
    diag(g, (14 * c, X), (w, 0), CLIP_X)
    diag(g, (0, 0), (w - 14 * c, X), CLIP_X)

    if V("y") == "pdx":
        # italic y: a u whose right stem runs on into a descender hook
        g = glyph("y", 0x79, ("S", "S"))
        rx, ry = 170 * c, 158
        cy = ry + hh - o
        st = g.s().M(0, X).L(0, cy).A(rx, cy, rx, ry, 180, 270, sq)
        into_stem(st, 2 * rx, rx, cy - ry)
        rj = 132 * c
        bot = D + 18 + hh
        # an open hook that stops well clear of the bowl above it
        g.s().M(2 * rx, X).L(2 * rx, 20).A(2 * rx - rj, 20, rj, 20 - bot, 0, -138, sq)
    else:
        g = glyph("y", 0x79, ("D", "D"))
        w = 385 * c
        rp, rq = (w, X), (w * 0.27, D + 8)
        diag(g, rp, rq, (D + 8, X))
        diag(g, (0, X), (x_at(rp, rq, 6), 6), CLIP_X, a=90, b=0)

    g = glyph("z", 0x7A, ("N", "N"))
    g.line((10 * c, xt), (330 * c, xt), (0, hh), (345 * c, hh))

    # Amsterdam: entry wedges on the lowercase, before accents copy them
    for name, spots in {
        "b": [(0, A)], "d": [(400 * c, A)], "h": [(0, A)], "k": [(0, A)], "l": [(0, A)],
        "i": [(0, X)], "j": [(0, X)], "m": [(0, X)], "n": [(0, X)], "p": [(0, X)],
        "r": [(0, X)], "u": [(0, X), (360 * c, X)],
    }.items():
        for x, top in spots:
            wedge(G[name], x, top)

    # ------------------------------------------------------------ figures

    g = glyph("zero", 0x30, ("R", "R"))
    g.ellipse(192 * c, H / 2, 192 * c, ry_round(H), sq)

    g = glyph("one", 0x31, ("N", "S"))
    sx = 165 * c
    if V("one") == "fr":
        # the French hand: a long upstroke, nearly half the figure
        g.line((-12 * c, H - 330), (sx, H), (sx, -10), clip=CLIP_C)
    else:
        g.line((0, H - 185), (sx, H), (sx, -10), clip=CLIP_C)

    g = glyph("two", 0x32, ("N", "N"))
    cx, rx, cyt = 192 * c, 182 * c, 0.70 * H
    ryt = H + o - hh - cyt
    te = math.radians(-34)
    E = (cx + rx * math.cos(te), cyt + ryt * math.sin(te))
    T = (rx * math.sin(te), -ryt * math.cos(te))  # direction of travel at E
    Tl = math.hypot(*T)
    T = (T[0] / Tl, T[1] / Tl)
    B = (52 * c, 0)
    u = (E[0] - B[0], E[1] - B[1])
    ul = math.hypot(*u)
    u = (u[0] / ul, u[1] / ul)
    st = g.s(clip=(0, None)).A(cx, cyt, rx, ryt, 166, -34, sq)
    st.C((E[0] + T[0] * ul * 0.30, E[1] + T[1] * ul * 0.30),
         (B[0] + u[0] * ul * 0.45, B[1] + u[1] * ul * 0.45), B)
    st.L(B[0] - u[0] * 80, B[1] - u[1] * 80)
    g.line((B[0] + u[0] * hh / u[1], yb), (392 * c, yb))

    g = glyph("three", 0x33, ("N", "R"))
    cx, rx = 192 * c, 194 * c
    top = 0.585 * H
    cyl, ryl = (top + hh - o) / 2, (top - (hh - o)) / 2
    t0 = math.radians(102)
    st = g.s().M(22 * c, yt).L(340 * c, yt).L(cx + rx * math.cos(t0), cyl + ryl * math.sin(t0))
    st.A(cx, cyl, rx, ryl, 102, -146, sq)

    g = glyph("four", 0x34, ("D", "N"))
    sx, yc = 275 * c, 0.275 * H
    a0, _ = ext((sx, H), (0, yc), 90, 0)
    g.line(a0, (0, yc), (410 * c, yc), clip=CLIP_C)
    g.line((sx, 0), (sx, H))

    g = glyph("five", 0x35, ("N", "R"))
    cx, rx = 195 * c, 196 * c
    top = 0.60 * H
    cyl, ryl = (top + hh - o) / 2, (top - (hh - o)) / 2
    t0 = math.radians(148)
    sx0 = cx + rx * math.cos(t0)
    g.s().M(352 * c, yt).L(sx0 + 18 * c, yt).A(cx, cyl, rx, ryl, 148, -146, sq)

    g = glyph("six", 0x36, ("R", "N"))
    cx, rx = 196 * c, 196 * c
    top = 0.60 * H
    cyl, ryl = (top + hh - o) / 2, (top - (hh - o)) / 2
    g.ellipse(cx, cyl, rx, ryl, sq)
    g.arc(cx, cyl, rx, H + o - hh - cyl, 180, 62, sq)

    g = glyph("seven", 0x37, ("N", "D"))
    p, q = (382 * c, yt), (128 * c, 0)
    _, q2 = ext(p, q, 0, 90)
    g.line((0, yt), p, q2, clip=(0, None))
    if P.seven_bar:
        # crossed 7: handwritten in Berlin and in Sonora alike
        yb7 = 0.42 * H
        xd = x_at(p, q, yb7)
        g.line((xd - 105 * c, yb7), (xd + 100 * c, yb7), w=0.9)

    g = glyph("eight", 0x38, ("R", "R"))
    cx = 196 * c
    ym = 0.555 * H
    yT, yB = H + o - hh, hh - o
    g.ellipse(cx, (yT + ym) / 2, 166 * c, (yT - ym) / 2, sq)
    g.ellipse(cx, (ym + yB) / 2, 196 * c, (ym - yB) / 2, sq)

    g = glyph("nine", 0x39, ("N", "R"))
    cx, rx = 196 * c, 196 * c
    bot = 0.40 * H
    yT = H + o - hh
    cyu, ryu = (yT + bot) / 2, (yT - bot) / 2
    g.ellipse(cx, cyu, rx, ryu, sq)
    g.arc(cx, cyu, rx, cyu - (hh - o), 0, -118, sq)

    # ------------------------------------------------------------ punctuation

    glyph("space", 0x20, advance=235)

    dr = dot_r()

    g = glyph("period", 0x2E, ("N", "N"))
    g.dot(0, dr)

    def comma(g, y0=0):
        """One teardrop: the dot flows into a tapering tail, no seam."""
        r = dr
        if P.dot_shape != "round":  # square or cut dot: a straight tail
            g.dot(0, y0 + r)
            g.line((0.35 * r, y0 + 0.8 * r), (-0.45 * r, y0 - 1.5 * r), w=0.62)
            return
        g.dot(0, y0 + r)
        tip = (-0.78 * r, y0 - 2.2 * r)
        t = math.radians(-108)  # the tail's inner edge meets the underside of the dot
        Pj = (r * math.cos(t), y0 + r + r * math.sin(t))
        st = g.fill().M(r, y0 + r)
        st.C((r, y0 + 0.15 * r), (0.62 * r, y0 - 1.15 * r), tip)
        st.C((tip[0] + 0.5 * r, tip[1] + 0.45 * r), (Pj[0] + 0.08 * r, Pj[1] - 0.45 * r), Pj)
        st.Z()

    g = glyph("comma", 0x2C, ("N", "N"))
    comma(g)

    g = glyph("colon", 0x3A, ("N", "N"))
    g.dot(0, dr)
    g.dot(0, X - dr)

    g = glyph("semicolon", 0x3B, ("N", "N"))
    comma(g)
    g.dot(0, X - dr)

    g = glyph("exclam", 0x21, ("S", "S"))
    g.line((0, H), (0, 0.29 * H))
    g.dot(0, dr)

    g = glyph("question", 0x3F, ("N", "N"))
    cx, rx, cy = 165 * c, 165 * c, 0.72 * H
    ryq = H + o - hh - cy
    te = math.radians(-62)
    E = (cx + rx * math.cos(te), cy + ryq * math.sin(te))
    T = (rx * math.sin(te), -ryq * math.cos(te))
    Tl = math.hypot(*T)
    sx, sy = 150 * c, 0.40 * H
    d = math.dist(E, (sx, sy))
    st = g.s().A(cx, cy, rx, ryq, 168, -62, sq)
    st.C((E[0] + T[0] / Tl * d * 0.4, E[1] + T[1] / Tl * d * 0.4), (sx, sy + d * 0.45), (sx, sy))
    st.L(sx, 0.29 * H)
    g.dot(150 * c, dr)

    g = glyph("quotesingle", 0x27, ("S", "S"))
    g.line((0, H), (0, H - 215))

    g = glyph("quotedbl", 0x22, ("S", "S"))
    g.line((0, H), (0, H - 215))
    g.line((150, H), (150, H - 215))

    g = glyph("grave", 0x60, ("N", "N"))
    g.line((0, X + 225), (95, X + 115), w=0.8)

    g = glyph("periodcentered", 0xB7, ("N", "N"))
    g.dot(0, 0.5 * X + 20)

    g = glyph("hyphen", 0x2D, ("N", "N"))
    g.line((0, 0.5 * X), (195 * c, 0.5 * X))

    g = glyph("underscore", 0x5F, ("D", "D"))
    g.line((0, D + 50), (430, D + 50))

    my = (A + D) / 2
    g = glyph("parenleft", 0x28, ("R", "N"))
    g.arc(150, my, 150, (A - D) / 2 - hh, 118, 242, 1.0)

    g = glyph("parenright", 0x29, ("N", "R"))
    g.arc(-150, my, 150, (A - D) / 2 - hh, 62, -62, 1.0)

    g = glyph("bracketleft", 0x5B, ("S", "D"))
    g.line((150, A - hh), (0, A - hh), (0, D + hh), (150, D + hh))

    g = glyph("bracketright", 0x5D, ("D", "S"))
    g.line((-150, A - hh), (0, A - hh), (0, D + hh), (-150, D + hh))

    def brace(g, m):
        st = g.s()
        st.M(m * 175, A - hh).L(m * 120, A - hh)
        st.C((m * 78, A - hh), (m * 72, A - 70), (m * 72, A - 120))
        st.L(m * 72, my + 80)
        st.C((m * 72, my + 25), (m * 42, my), (0, my))
        st.C((m * 42, my), (m * 72, my - 25), (m * 72, my - 80))
        st.L(m * 72, D + 120)
        st.C((m * 72, D + 70), (m * 78, D + hh), (m * 120, D + hh))
        st.L(m * 175, D + hh)

    brace(glyph("braceleft", 0x7B, ("N", "D")), 1)
    brace(glyph("braceright", 0x7D, ("D", "N")), -1)

    g = glyph("slash", 0x2F, ("D", "D"))
    diag(g, (0, D), (300, A), (D, A))

    g = glyph("backslash", 0x5C, ("D", "D"))
    diag(g, (300, D), (0, A), (D, A))

    g = glyph("bar", 0x7C)
    g.line((0, D), (0, A))

    m = 0.5 * X + 20  # maths axis
    g = glyph("plus", 0x2B, ("N", "N"))
    g.line((0, m), (360, m))
    g.line((180, m - 180), (180, m + 180))

    g = glyph("equal", 0x3D, ("N", "N"))
    g.line((0, m + 85), (360, m + 85))
    g.line((0, m - 85), (360, m - 85))

    g = glyph("less", 0x3C, ("N", "N"))
    g.line((330, m + 175), (0, m), (330, m - 175))

    g = glyph("greater", 0x3E, ("N", "N"))
    g.line((0, m + 175), (330, m), (0, m - 175))

    g = glyph("asciicircum", 0x5E, ("D", "D"))
    a0, _ = ext((0, H - 270), (175, H), 0, 0)
    g.line((0, H - 270), (175, H + 60), (350, H - 270), clip=(None, H))

    g = glyph("asciitilde", 0x7E, ("N", "N"))
    st = g.s().M(0, m - 25)
    st.C((60, m + 70), (130, m + 60), (185, m))
    st.C((240, m - 60), (310, m - 70), (370, m + 25))

    g = glyph("asterisk", 0x2A, ("N", "N"))
    cx, cy, R = 150, H - 160, 140
    for k in range(5):
        t = math.radians(90 + 72 * k)
        g.line((cx, cy), (cx + R * math.cos(t), cy + R * math.sin(t)), w=0.78)

    g = glyph("numbersign", 0x23, ("N", "N"))
    diag(g, (95, 0), (165, H), CLIP_C, w=0.85)
    diag(g, (255, 0), (325, H), CLIP_C, w=0.85)
    g.line((0, 0.34 * H), (410, 0.34 * H), w=0.85)
    g.line((10, 0.66 * H), (420, 0.66 * H), w=0.85)

    g = glyph("dollar", 0x24, ("R", "R"))
    cx = S_shape(g, H, 200 * cn, 172 * cn, 196 * cn, 0.535)
    g.line((cx + 6 * c, -95), (cx + 6 * c, H + 95), w=0.75)

    g = glyph("percent", 0x25, ("R", "R"))
    sr = 0.25 * H - hh * 0.85
    g.ellipse(95, 0.75 * H, 95, sr, sq, w=0.85)
    g.ellipse(395, 0.25 * H, 95, sr, sq, w=0.85)
    diag(g, (60, 0), (430, H), CLIP_C, w=0.85)

    g = glyph("ampersand", 0x26, ("R", "D"))
    lcx, lrx = 186, 116
    ltop, lbot = H + o - hh, 0.55 * H
    lcy, lry = (ltop + lbot) / 2, (ltop - lbot) / 2

    def on_loop(deg):
        t = math.radians(deg)
        return (lcx + lrx * math.cos(t), lcy + lry * math.sin(t))

    g.ellipse(lcx, lcy, lrx, lry, sq)
    # leg: from the loop's lower left, straight down to the right on the baseline
    L0 = on_loop(232)
    ux, uy = 462 - L0[0], 0 - L0[1]
    un = math.hypot(ux, uy)
    push = 0.3 * P.W  # start the leg inside the ring so its cut end can't nick the counter
    diag(g, (L0[0] + ux / un * push, L0[1] + uy / un * push), (462, 0), (0, None), a=0, b=90)
    # bowl: from the loop's lower right, swing down-left, round the bottom, up into the arm
    bcx, brx = 195, 188
    btop, bbot = 0.56 * H, hh - o
    bcy, bry = (btop + bbot) / 2, (btop - bbot) / 2
    P1 = on_loop(-52)
    t2 = math.radians(150)
    P2 = (bcx + brx * math.cos(t2), bcy + bry * math.sin(t2))
    T2 = (-brx * math.sin(t2), bry * math.cos(t2))
    st = g.s().M(*P1)
    st.C((P1[0] - 30, P1[1] - 70), (P2[0] - T2[0] * 0.35, P2[1] - T2[1] * 0.35), P2)
    st.A(bcx, bcy, brx, bry, 150, 380, sq)  # arm fuses with the leg, a short spur up and right

    g = glyph("at", 0x40, ("R", "R"))
    cy = 0.36 * H
    ocx, orx, ory = 292, 268, 0.52 * H
    g.ellipse(292, cy, 108, 140, sq, w=0.82)
    st = g.s(w=0.82).M(400, cy + 140).L(400, cy - 70)
    st.A(480, cy - 70, 80, 72, 180, 360, 1.0).L(560, cy)
    st.A(ocx, cy, orx + 0, ory, 0, 322, sq)

    # ------------------------------------------------------------ German extras

    def umlaut(base, name, uni, cx, y, gap):
        b = G[base]
        g = glyph(name, uni, b.sb)
        g.strokes = list(b.strokes)
        g.dots = list(b.dots)
        g.fills = list(b.fills)
        g.seed_name = base  # same wobble as the base letter
        g.dot(cx - gap, y, 0.82)
        g.dot(cx + gap, y, 0.82)

    cap_dot = H + (52 if MK else 75) + dot_r(0.82)
    lc_dot = X + 95 + dot_r(0.82)
    umlaut("A", "Adieresis", 0xC4, 225 * c, cap_dot, 100)
    umlaut("O", "Odieresis", 0xD6, 232 * cr, cap_dot, 105)
    umlaut("U", "Udieresis", 0xDC, 182 * c, cap_dot, 100)
    umlaut("a", "adieresis", 0xE4, a_cx, lc_dot, 88)
    umlaut("o", "odieresis", 0xF6, 202 * c, lc_dot, 92)
    umlaut("u", "udieresis", 0xFC, 180 * c, lc_dot, 90)

    g = glyph("germandbls", 0xDF, ("S", "R"))
    rt, ryt = 128 * c, 150
    cyt = A + o - hh - ryt
    ym = 0.70 * X
    lcx, lrx = 136 * c, 150 * c
    st = g.s().M(0, 0).L(0, cyt).A(rt, cyt, rt, ryt, 180, -52, sq).L(112 * c, ym)
    st.L(lcx, ym).A(lcx, (ym + hh - o) / 2, lrx, (ym - (hh - o)) / 2, 90, -94, sq)

    # ------------------------------------------------------------ Dutch
    umlaut("e", "edieresis", 0xEB, 200 * c, lc_dot, 90)
    umlaut("E", "Edieresis", 0xCB, 150 * cn, cap_dot, 100)
    g = glyph("idieresis", 0xEF)
    g.seed_name = "i"
    g.line((0, 0), (0, X))
    wedge(g, 0, X, "i")
    g.dot(-80, lc_dot, 0.82)
    g.dot(80, lc_dot, 0.82)

    # the Dutch IJ is one letter: the j's tail sweeps back under the i
    def ij_pair(name, uni, top, stem_bot, dot):
        g = glyph(name, uni, ("D", "S"))
        dx = 150 + 2 * hw
        g.line((0, 0), (0, top))  # plain i: the j's tail sweeps under it
        # wide enough that the tail finishes past the i's stem, underneath it
        rj = (dx + hw + 20) / 1.866
        bot = D + 18 + hh
        g.s().M(dx, top).L(dx, stem_bot).A(dx - rj, stem_bot, rj, stem_bot - bot, 0, -150, sq)
        if dot:
            wedge(g, 0, X, "ij")
            wedge(g, dx, X, "ij")
            g.dot(0, X + 95 + dot_r())
            g.dot(dx, X + 95 + dot_r())
    ij_pair("ij", 0x133, X, 20, True)
    ij_pair("IJ", 0x132, H, 40, False)

    # ------------------------------------------------------------ Spanish

    def xf(base, name, uni, a, dx, dy, ay=None, wmul=1.0, sb=None):
        """Copy a glyph through x' = a*x + dx, y' = ay*y + dy (a, ay may be negative)."""
        ay = a if ay is None else ay
        b = G[base]
        g = glyph(name, uni, sb or (b.sb if a > 0 else (b.sb[1], b.sb[0])))
        T = lambda q: (a * q[0] + dx, ay * q[1] + dy)
        for st in b.strokes:
            clip = None
            if st.clip is not None:
                lo, hi = (None if v is None else ay * v + dy for v in st.clip)
                clip = (lo, hi) if ay > 0 else (hi, lo)
            ns = Stroke(w=st.w * wmul, cap=st.cap, join=st.join, clip=clip, wobble=st.wobble, flare=st.flare)
            ns.cmds = [(cm[0],) + tuple(T(q) for q in cm[1:]) for cm in st.cmds]
            g.strokes.append(ns)
        g.dots = [T((x, y)) + (sc * abs(a),) for x, y, sc in b.dots]
        for fs in b.fills:
            nf = Stroke()
            nf.cmds = [(cm[0],) + tuple(T(q) for q in cm[1:]) for cm in fs.cmds]
            g.fills.append(nf)
        return g

    def accented(base, name, uni, mark):
        b = G[base]
        g = glyph(name, uni, b.sb)
        g.strokes, g.dots, g.fills = list(b.strokes), list(b.dots), list(b.fills)
        g.seed_name = base
        mark(g)

    def taper(g, p0, p1, w0, w1, bend=0.0, wm=None):
        """A pen mark from p0 to p1: w0 wide at the start, wm at the middle
        (where the pen presses), w1 at the end, bowed `bend` units to its
        left. Laid down as a dense chain of round dabs, like ink from a nib,
        so the width changes smoothly and both ends come out round."""
        (x0, y0), (x1, y1) = p0, p1
        wm = (w0 + w1) / 2 if wm is None else wm
        L = math.hypot(x1 - x0, y1 - y0)
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        q = ((x0 + x1) / 2 + 2 * nx * bend, (y0 + y1) / 2 + 2 * ny * bend)
        wq = 2 * wm - (w0 + w1) / 2
        n = max(12, int(L / 4))
        for k in range(n + 1):
            t = k / n
            u = 1 - t
            x = u * u * x0 + 2 * u * t * q[0] + t * t * x1
            y = u * u * y0 + 2 * u * t * q[1] + t * t * y1
            w = u * u * w0 + 2 * u * t * wq + t * t * w1
            g.dot(x, y, w / (P.W * P.dot))

    # Bucherie: the letters are the street plaque, the marks are the hand
    def acute(cx, y, cap=False):
        if MK:
            if cap:
                return lambda g: taper(g, (cx - 48, y), (cx + 58, y + 80), 0.72 * P.W, 0.55 * P.W, 5, 0.86 * P.W)
            return lambda g: taper(g, (cx - 38, y), (cx + 46, y + 120), 0.72 * P.W, 0.55 * P.W, 7, 0.86 * P.W)
        return lambda g: g.line((cx - 48, y), (cx + 52, y + 128), w=0.78)

    def grave(cx, y, cap=False):
        if MK:
            if cap:
                return lambda g: taper(g, (cx - 58, y + 80), (cx + 48, y), 0.55 * P.W, 0.72 * P.W, 5, 0.86 * P.W)
            return lambda g: taper(g, (cx - 46, y + 120), (cx + 38, y), 0.55 * P.W, 0.72 * P.W, 7, 0.86 * P.W)
        return lambda g: g.line((cx + 48, y), (cx - 52, y + 128), w=0.78)

    def circ(cx, y, cap=False):
        h, wd = (74, 96) if cap else (108, 86)
        if MK:
            def mark(g):
                taper(g, (cx - wd, y), (cx, y + h), 0.7 * P.W, 0.6 * P.W, -4, 0.82 * P.W)
                taper(g, (cx, y + h), (cx + wd, y), 0.6 * P.W, 0.7 * P.W, -4, 0.82 * P.W)
            return mark
        return lambda g: g.line((cx - wd, y), (cx, y + h), (cx + wd, y), w=0.78)

    def cedilla(cx):
        # hangs from the bowl: down, then a small hook back to the left
        def mark(g):
            st = g.s(w=0.8, join="round" if MK else "miter").M(cx + 4, 34).L(cx, -36)
            st.C((cx + 30, -34), (cx + 80, -60), (cx + 62, -110)).C((cx + 48, -140), (cx, -152), (cx - 52, -150))
        return mark

    def tilde(cx, y):
        def mark(g):
            st = g.s(w=0.72).M(cx - 112, y - 8)
            st.C((cx - 72, y + 62), (cx - 24, y + 54), (cx + 2, y + 20))
            st.C((cx + 28, y - 14), (cx + 76, y - 26), (cx + 112, y + 44))
        return mark

    ca, la = H + (48 if MK else 72), X + 98
    for base, uni, cx in (("A", 0xC1, 225 * c), ("E", 0xC9, 150 * cn), ("I", 0xCD, 0),
                          ("O", 0xD3, 232 * cr), ("U", 0xDA, 182 * c)):
        accented(base, base + "acute", uni, acute(cx, ca, cap=True))
    for base, uni, cx in (("a", 0xE1, a_cx), ("e", 0xE9, 200 * c), ("o", 0xF3, 202 * c), ("u", 0xFA, 180 * c)):
        accented(base, base + "acute", uni, acute(cx, la))
    # è (crème, café-crème) is the acute mirrored
    accented("e", "egrave", 0xE8, grave(200 * c, la))
    accented("N", "Ntilde", 0xD1, tilde(182 * c, H + 120))
    accented("n", "ntilde", 0xF1, tilde(180 * c, X + 125))
    g = glyph("iacute", 0xED)
    g.seed_name = "i"
    g.line((0, 0), (0, X))
    wedge(g, 0, X, "i")
    acute(-4, la)(g)

    # turned ¡ ¿ hang from the x-height down to the descender
    xf("exclam", "exclamdown", 0xA1, -1, 0, X + 8)
    xf("question", "questiondown", 0xBF, -1, 300 * c, X + 8)

    gm = 0.5 * X + 10

    def chevron(g, x, d, k=1.0):
        """One guillemet stroke pair pointing left (d=-1) or right (d=1)."""
        tip, back = (x + (125 if d > 0 else 0), gm), x + (0 if d > 0 else 125)
        if MK:  # two quick pen strokes meeting at the point
            taper(g, (back, gm + 112), tip, 0.62 * P.W, 0.8 * P.W, -3 * d, 0.82 * P.W)
            taper(g, tip, (back, gm - 112), 0.8 * P.W, 0.62 * P.W, -3 * d, 0.82 * P.W)
        else:
            g.line((back, gm + 120), tip, (back, gm - 120), w=0.8)

    pitch = 150 + 1.2 * max(0.0, P.W - 92)  # heavier strokes need more room between the pair
    g = glyph("guillemotleft", 0xAB, ("N", "N"))
    for k in range(2):
        chevron(g, k * pitch, -1)
    g = glyph("guillemotright", 0xBB, ("N", "N"))
    for k in range(2):
        chevron(g, k * pitch, 1)

    # small letters (ordinals, superiors, ™ ©) keep their counters open in the Bold
    # by thinning a little more as the weight goes up
    SMALL = min(1.0, 92 / P.W) ** 0.5

    # ordinals 1ª 2º: small raised letters over a rule
    for base, name, uni, wd in (("a", "ordfeminine", 0xAA, 300), ("o", "ordmasculine", 0xBA, 404)):
        g = xf(base, name, uni, 0.56, 0, H - 0.56 * X - 6, wmul=0.74 * SMALL)
        g.line((0, H - 0.56 * X - 88), (wd * 0.56 * c, H - 0.56 * X - 88), w=0.62)

    # curly quotes: the apostrophe of 't Smalle and 's-Hertogenbosch
    g = glyph("quoteright", 0x2019, ("N", "N"))
    comma(g, y0=H - 2 * dr)
    xf("quoteright", "quoteleft", 0x2018, -1, 0, 2 * H - 4.2 * dr)


    # ------------------------------------------------------------ French
    # (every family gets the French set. Bucherie draws its marks by hand.)
    for base, name, uni, mk, cx in (
            ("a", "agrave", 0xE0, grave, a_cx), ("a", "acircumflex", 0xE2, circ, a_cx),
            ("e", "ecircumflex", 0xEA, circ, 200 * c), ("o", "ocircumflex", 0xF4, circ, 202 * c),
            ("u", "ugrave", 0xF9, grave, 180 * c), ("u", "ucircumflex", 0xFB, circ, 180 * c)):
        accented(base, name, uni, mk(cx, la))
    g = glyph("icircumflex", 0xEE)
    g.seed_name = "i"
    g.line((0, 0), (0, X))
    wedge(g, 0, X, "i")
    circ(0, la)(g)
    accented("c", "ccedilla", 0xE7, cedilla(190 * c))
    umlaut("y", "ydieresis", 0xFF, 170 * c if V("y") == "pdx" else 192 * c, lc_dot, 88)
    for base, name, uni, mk, cx in (
            ("A", "Agrave", 0xC0, grave, 225 * c), ("A", "Acircumflex", 0xC2, circ, 225 * c),
            ("E", "Egrave", 0xC8, grave, 150 * cn), ("E", "Ecircumflex", 0xCA, circ, 150 * cn),
            ("I", "Icircumflex", 0xCE, circ, 0), ("O", "Ocircumflex", 0xD4, circ, 232 * cr),
            ("U", "Ugrave", 0xD9, grave, 182 * c), ("U", "Ucircumflex", 0xDB, circ, 182 * c)):
        accented(base, name, uni, mk(cx, ca, cap=True))
    umlaut("I", "Idieresis", 0xCF, 0, cap_dot, 88)
    umlaut("Y", "Ydieresis", 0x178, 212 * c, cap_dot, 100)
    accented("C", "Ccedilla", 0xC7, cedilla(215 * cr))

    # OE and AE: the round half flows into the E's arms
    g = glyph("OE", 0x152, ("R", "T"))
    rx = 205 * cr
    xs = rx + 40 * cr
    g.s().M(xs + 250 * cn, yt).L(rx, yt).A(rx, H / 2, rx, (yt - yb) / 2, 90, 270, sq).L(xs + 270 * cn, yb)
    g.line((xs, 0), (xs, H))
    g.line((xs, 0.56 * H + wst), (xs + 225 * cn, 0.56 * H + wst))

    g = glyph("AE", 0xC6, ("D", "T"))
    xs = 300 * c
    diag(g, (0, 0), (xs - 30 * c, H), CLIP_C)
    g.line((xs - 30 * c, yt), (xs + 270 * cn, yt))
    g.line((xs, 0), (xs, H))
    yb_ = 0.27 * H
    g.line((x_at((0, 0), (xs - 30 * c, H), yb_), yb_), (xs, yb_))
    g.line((xs, 0.56 * H + wst), (xs + 225 * cn, 0.56 * H + wst))
    g.line((xs, yb), (xs + 285 * cn, yb))

    # oe: an open o whose ends land on the e's round left side
    def e_tail(g, xe, re):
        g.line((xe - re + J, X / 2), (xe + re, X / 2)).A(xe, X / 2, re, ryx, 0, 322, sq)
    g = glyph("oe", 0x153, ("R", "N"))
    ro, re = 168 * c, 186 * c
    xe = ro + ro * math.cos(math.radians(45)) + re * math.cos(math.radians(45))
    g.arc(ro, X / 2, ro, ryx, 45, 315, sq)
    e_tail(g, xe, re)

    # ae: the a's stem becomes the e's left side
    g = glyph("ae", 0xE6, ("R", "N"))
    r, ra, rya = 272 * c, 132 * c, 122
    cyt = X + o - hh - rya
    ybw, bx, brx, bb = 0.56 * X, 118 * c, 114 * c, hh - o
    re = 180 * c
    xe = r + re
    g.s().M(r, X / 2 - 8).L(r, cyt).A(r - ra, cyt, ra, rya, 0, 158, sq)
    e_tail(g, xe, re)
    yj = bb + RISE
    xj = xe - re * math.sqrt(max(0.0, 1 - ((X / 2 - yj) / ryx) ** 2))
    st = g.s().M(r, ybw).L(bx, ybw).A(bx, (ybw + bb) / 2, brx, (ybw - bb) / 2, 90, 270, sq)
    into_stem(st, xj, bx, bb)

    # small raised letters for French ordinals and titles: 17e 1er XIXe Mme Mlle
    for base, uni in (("e", 0x1D49), ("r", 0x2B3), ("s", 0x2E2), ("n", 0x207F), ("d", 0x1D48),
                      ("m", 0x1D50), ("l", 0x2E1), ("g", 0x1D4D)):
        sg = xf(base, base + ".sups", uni, 0.6, 0, H - 0.6 * X - 4, wmul=0.82 * SMALL, sb=("D", "D"))
        sg.seed_name = base

    g = glyph("guilsinglleft", 0x2039, ("N", "N"))
    chevron(g, 0, -1)
    g = glyph("guilsinglright", 0x203A, ("N", "N"))
    chevron(g, 0, 1)

    g = glyph("ellipsis", 0x2026, ("N", "N"))
    for k in range(3):
        g.dot(k * (2 * dr + 72), dr)
    g = glyph("endash", 0x2013, ("N", "N"))
    g.line((0, 0.5 * X), (330 * c, 0.5 * X))
    g = glyph("emdash", 0x2014, ("D", "D"))
    g.line((0, 0.5 * X), (720 * c, 0.5 * X))
    g = glyph("degree", 0xB0, ("N", "N"))
    g.ellipse(72, H - 72, 72, 72, 1.0, w=0.72)
    g = glyph("Euro", 0x20AC, ("N", "N"))
    rx = 205 * cr
    g.arc(rx + 40, H / 2, rx, ry_round(H), 48, 312, sq)
    g.line((-10, 0.58 * H), (rx + 150, 0.58 * H), w=0.8)
    g.line((-10, 0.42 * H), (rx + 130, 0.42 * H), w=0.8)

    # the spaces French needs: no-break, and the narrow one before ; : ! ?
    glyph("uni00A0", 0xA0, advance=235)
    glyph("uni202F", 0x202F, advance=110)
    glyph("uni2009", 0x2009, advance=120)

    # ------------------------------------------------------------ symbols
    # (every family: the work kit. pound, cent, maths, marks)
    m_ = 0.5 * X + 20  # the maths axis of + and =
    g = glyph("sterling", 0xA3, ("N", "N"))
    rs, rys = 120 * c, 118
    sx_ = 120 * c
    cys = H + o - hh - rys
    # a stem with an f's hook on top, settling onto a flat base
    st = g.s().M(sx_ + rs + rs * math.cos(math.radians(40)), cys + rys * math.sin(math.radians(40)))
    st.A(sx_ + rs, cys, rs, rys, 40, 180, sq).L(sx_, 150).C((sx_, 80), (sx_ - 30, hh + 10), (30 * c, hh))
    g.line((-10 * c, hh), (380 * c, hh))
    g.line((-20 * c, 0.47 * H), (250 * c, 0.47 * H))

    g = glyph("cent", 0xA2, ("R", "N"))
    rx = 180 * c
    g.arc(rx, X / 2, rx, ryx, 46, 314, sq)
    g.line((rx + 10, -70), (rx + 10, X + 70), w=0.75)

    g = glyph("multiply", 0xD7, ("N", "N"))
    g.line((40, m_ - 140), (320, m_ + 140))
    g.line((40, m_ + 140), (320, m_ - 140))
    g = glyph("divide", 0xF7, ("N", "N"))
    g.line((0, m_), (360, m_))
    g.dot(180, m_ + 150, 0.9)
    g.dot(180, m_ - 150, 0.9)
    g = glyph("plusminus", 0xB1, ("N", "N"))
    g.line((0, m_ + 60), (360, m_ + 60))
    g.line((180, m_ - 110), (180, m_ + 230))
    g.line((0, m_ - 190), (360, m_ - 190))

    # copyright, registered, trademark: small letters in or above a ring
    def ringed(name, uni, base):
        b = G[base]
        bw = max((q[0] for st in b.strokes for cm in st.cmds for q in cm[1:]), default=300)
        R, k = 0.5 * H + 25, 0.52
        g = xf(base, name, uni, k, R - k * bw / 2, (1 - k) * H / 2, wmul=0.72 * SMALL, sb=("R", "R"))
        # geometry shrinks by k but strokes only by 0.72, so bars set in by hh
        # stand proud of stems ending on H or 0: move those stem ends out to meet them
        top, bot, e = k * H + (1 - k) * H / 2, (1 - k) * H / 2, (0.72 - k) * hh
        for st in g.strokes:
            st.flare = False  # flare lengths don't scale, so they'd spur at this size
            st.cmds = [(cm[0],) + tuple((x, y + e if abs(y - top) < 1 else y - e if abs(y - bot) < 1 else y)
                                        for x, y in cm[1:]) for cm in st.cmds]
        g.ellipse(R, 0.5 * H, R, R, 1.0, w=0.62)
        return g
    ringed("copyright", 0xA9, "C")
    ringed("registered", 0xAE, "R")
    g = glyph("trademark", 0x2122, ("N", "N"))
    tw = 0.45
    for base, dx in (("T", 0), ("M", 210 * c + 0.6 * max(0.0, P.W - 92))):  # the Bold T bar needs room
        b = G[base]
        for st in b.strokes:
            dy_ = H - tw * H
            clip = None if st.clip is None else tuple(None if v is None else tw * v + dy_ for v in st.clip)
            ns = Stroke(w=st.w * 0.62 * SMALL, cap=st.cap, join=st.join, clip=clip, wobble=st.wobble, flare=st.flare)
            ns.cmds = [(cm[0],) + tuple((tw * q[0] + dx, tw * q[1] + H - tw * H) for q in cm[1:]) for cm in st.cmds]
            g.strokes.append(ns)

    g = glyph(".notdef", None)
    g.line((0, 0), (380, 0), (380, H), (0, H), (0, 0), w=0.5).Z()

    return G
