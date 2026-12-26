"""Build the candidate fonts and data for picker.html.

Two kinds of question:
  * letters: one structural choice (which a, which Q tail, which dots), drawn in
    one shared voice (the Berlin defaults) so only the shape differs
  * voice: one group of parameters (weight, contrast, proportions...) taken from
    each city and applied to that same base, judged on words and paragraphs

Every candidate carries the patch that produces it, so the picks compile into a
font: picker.html exports {params, variants}, and `build.py --picks` builds it.

    .venv/bin/python make_picker.py
"""

import hashlib
import itertools
import json
import shutil
from dataclasses import asdict
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from build import PRESETS, build
from sonoita.geom import Params

OUT = Path("picker")
FONTS = OUT / "fonts"
CITY = {"untergrund": "Berlin", "presidio": "Tucson", "arroyo": "Los Angeles", "burnside": "Portland",
        "mokum": "Amsterdam", "bucherie": "Paris", "highbury": "London"}
P0 = asdict(Params())
WEDGE_KEYS = ["b", "d", "h", "k", "l", "i", "j", "m", "n", "p", "r", "u", "ij"]


def city_params(preset):
    return {**P0, **PRESETS[preset]["params"]}


# ------------------------------------------------------------ letter questions
# class_of(city params) -> (label, patch). Cities that land in the same class
# share a candidate.
def var(key, flavors, yes, no):
    def f(cp):
        on = cp["flavor"] in flavors
        return (yes if on else no), ({"variants": {key: cp["flavor"]}} if on else {})
    return f


def wedges(cp):
    if cp["flavor"] == "nl":
        return "Entry wedges", {"variants": {k: "nl" for k in WEDGE_KEYS}}
    return "Plain stems", {}


def param(label_fn, keys):
    def f(cp):
        vals = {k: cp[k] for k in keys}
        same = all(vals[k] == P0[k] for k in keys)
        return label_fn(vals), ({} if same else {"params": vals})
    return f


LETTERS = [
    dict(id="a", title="The a", glyph="a", words=["Amsterdam", "Pasadena", "banana bread", "Haarlemmerstraat"],
         cls=var("a", ("la", "pdx"), "Single storey", "Double storey")),
    dict(id="e", title="The e", glyph="e", words=["Leytonstone", "coffee", "the free press", "Excellence"],
         cls=var("e", ("la",), "Climbing bar", "Level bar")),
    dict(id="f", title="The f", glyph="f", words=["Highbury Fields", "fifty fifth", "after effects", "coffee"],
         cls=var("f", ("pdx",), "Descending f", "Standing f")),
    dict(id="y", title="The y", glyph="y", words=["Highbury", "yesterday", "every day", "Leytonstone"],
         cls=var("y", ("pdx",), "Italic y", "Straight y")),
    dict(id="Q", title="The Q", glyph="Q", words=["QUARTER", "Quartz", "Q3 REVIEW", "Queen Square"],
         cls=var("Q", ("tucson", "la", "pdx", "nl", "ldn"), "Brush tail", "Straight tail")),
    dict(id="one", title="The 1", glyph="1", words=["1902", "11:11", "E11", "£1.10"],
         cls=var("one", ("fr",), "French 1", "Flagged 1")),
    dict(id="seven", title="The 7", glyph="7", words=["1977", "7 days", "Line 7", "0,77 €"],
         cls=param(lambda v: "Crossed 7" if v["seven_bar"] else "Plain 7", ["seven_bar"])),
    dict(id="dots", title="Dots", glyph="i!", words=["Mind the gap!", "Highbury Fields?", "i.e. 3:15", "jij en ik"],
         cls=param(lambda v: {"round": "Round dots", "cut": "Cut dots", "square": "Square dots"}[v["dot_shape"]],
                   ["dot_shape"])),
    dict(id="marks", title="Accents", glyph="é", lang="fr", words=["Café crème", "À bientôt", "Ça va ?", "« Élève »"],
         cls=var("marks", ("fr",), "Pen-stroke accents", "Ruled accents")),
    dict(id="wedges", title="Stem tops", glyph="n", words=["bibliotheek", "Mokum", "hand in hand", "plum jam"],
         cls=wedges),
    dict(id="arches", title="Arches", glyph="n", words=["Hammond", "minimum", "morning", "burnham"],
         cls=param(lambda v: "Deep arches" if v["branch"] else "Short arches", ["branch", "branch_angle"])),
    dict(id="waists", title="Crossbars", glyph="E", words=["HERBERT", "FEEDBACK", "BEHEMOTH", "HABERDASHER"],
         cls=param(lambda v: "High crossbars" if v["waist"] else "Middle crossbars", ["waist"])),
]

# ------------------------------------------------------------ voice questions
VOICE = [
    dict(id="weight", title="Weight", keys=["W"], label=lambda v: f"Stem {v['W']:g}"),
    dict(id="pen", title="Contrast and pen", zoom="oen", keys=["contrast", "pen_angle"],
         label=lambda v: f"Contrast {v['contrast']:g}, pen {v['pen_angle']:g}°"),
    dict(id="prop", title="Proportions", keys=["X", "H", "A", "D", "cond", "round_w", "narrow_w", "sq"],
         label=lambda v: f"x-height {v['X']:g}, width {v['cond']:g}"),
    dict(id="hand", title="The hand", zoom="Rag", keys=["wobble", "bow", "bounce", "rock"],
         label=lambda v: f"Wobble {v['wobble']:g}, bounce {v['bounce']:g}"),
    dict(id="ink", title="Ink and dots", zoom="kai!", keys=["soft", "dot"], label=lambda v: f"Ink {v['soft']:g}, dots {v['dot']:g}"),
    dict(id="ends", title="Stroke ends", zoom="rtsc", keys=["ends", "flare", "flare_len", "flare_smooth"],
         label=lambda v: f"{v['ends'].capitalize()} ends" + (f", flare {v['flare']:g}" if v["flare"] else "")),
    dict(id="slant", title="Slant", keys=["slant"], label=lambda v: "Leaning" if v["slant"] else "Upright"),
    dict(id="track", title="Spacing", keys=["track"], label=lambda v: f"Spacing {v['track']:g}"),
]


def font_for(patch):
    """Build (or reuse) the font for Berlin defaults + patch. Returns its file name."""
    params = {**P0, **patch.get("params", {})}
    params["variants"] = patch.get("variants", {})
    key = hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:10]
    out = FONTS / f"{key}.ttf"
    if not out.exists():
        tmp = Path("/tmp/ugpicker")
        path = build(Params(**params), "Regular", outdir=str(tmp), family=f"Pick{key}")
        shutil.move(str(path), out)
        print("built", out.name, json.dumps(patch)[:90])
    return out.name


def candidates(classify, by_label=False):
    """Group cities by what they'd give this question. Letters group by label,
    since e.g. the LA and Portland a are drawn by the same code."""
    groups = {}
    for preset, city in CITY.items():
        label, patch = classify(city_params(preset))
        k = label if by_label else json.dumps(patch, sort_keys=True)
        g = groups.setdefault(k, dict(label=label, patch=patch, cities=[]))
        g["cities"].append(city)
    for g in groups.values():
        g["font"] = font_for(g["patch"])
    return list(groups.values())


# ------------------------------------------------------------ look-alikes
# Some cities differ by a hair (contrast 1.14 vs 1.15). Asking someone to choose
# between two identical pictures wastes a pick, so candidates that render alike
# are merged into one choice.
SAME = 0.08  # ink that differs, as a share of the ink drawn
SAME_W = 0.015  # difference in set width


def look(font, text, size=120):
    """Each character on its own, centred on its ink, slightly blurred: what's
    left to compare is shape and weight, not a letter sitting a hair higher."""
    f = ImageFont.truetype(str(FONTS / font), size)
    cells = []
    for ch in text:
        im = Image.new("L", (size * 3, size * 3), 0)
        ImageDraw.Draw(im).text((size, size * 0.8), ch, font=f, fill=255)
        px = im.load()
        tot = sx = sy = 0
        for y in range(0, im.height, 2):
            for x in range(0, im.width, 2):
                v = px[x, y]
                if v:
                    tot += v; sx += v * x; sy += v * y
        if tot:
            im = ImageChops.offset(im, round(im.width / 2 - sx / tot), round(im.height / 2 - sy / tot))
        cells.append(im.filter(ImageFilter.GaussianBlur(1.5)))
    return cells, f.getlength(text)


def distance(a, b):
    (ca, wa), (cb, wb) = a, b
    mass = lambda im: sum(v * i for i, v in enumerate(im.histogram())) / 255
    ink = sum(mass(im) for im in ca)
    px = sum(mass(ImageChops.difference(x, y)) for x, y in zip(ca, cb))
    return px / ink, abs(wa - wb) / wa


def merge_lookalikes(cands, text):
    """Complete-linkage clustering, closest pair first: a group only forms if
    every pair in it looks alike."""
    looks = [look(c["font"], text) for c in cands]
    dist = {}
    for i, j in itertools.combinations(range(len(cands)), 2):
        g, w = distance(looks[i], looks[j])
        dist[i, j] = dist[j, i] = g if w < SAME_W else 9.0
    groups = [[i] for i in range(len(cands))]
    while True:
        best = None
        for a, b in itertools.combinations(range(len(groups)), 2):
            d = max(dist[i, j] for i in groups[a] for j in groups[b])
            if d < SAME and (best is None or d < best[0]):
                best = (d, a, b)
        if best is None:
            break
        _, a, b = best
        groups[a] += groups.pop(b)
    out = []
    for g in groups:
        # the member closest to all the others stands for the group
        rep = min(g, key=lambda i: max([dist[i, j] for j in g if j != i] or [0]))
        c = dict(cands[rep])
        c["cities"] = [city for city in CITY.values() if any(city in cands[i]["cities"] for i in g)]
        if len(g) > 1:
            print(f"  merged {[cands[i]['label'] for i in g]} -> {c['label']}")
        out.append(c)
    return out


def main():
    FONTS.mkdir(parents=True, exist_ok=True)
    items = []
    for it in LETTERS:
        # letter questions are deliberate either/or shapes, so they're never merged
        cands = candidates(it["cls"], by_label=True)
        if len(cands) < 2:
            continue
        items.append(dict(kind="letter", id=it["id"], title=it["title"], glyph=it["glyph"],
                          words=it["words"], lang=it.get("lang", "en"), cands=cands))
    for it in VOICE:
        def cls(cp, it=it):
            vals = {k: cp[k] for k in it["keys"]}
            return it["label"](vals), ({} if all(vals[k] == P0[k] for k in it["keys"]) else {"params": vals})
        cands = merge_lookalikes(candidates(cls), "Hamburgefonstiv")
        if len(cands) >= 2:
            items.append(dict(kind="voice", id=it["id"], title=it["title"], zoom=it.get("zoom"), cands=cands))
    used = {c["font"] for i in items for c in i["cands"]}
    for f in FONTS.glob("*.ttf"):
        if f.name not in used:
            f.unlink()
    bold = {CITY[p]: PRESETS[p]["params"].get("W", P0["W"]) for p in CITY}
    version = hashlib.sha1(json.dumps(items, sort_keys=True, default=str).encode()).hexdigest()[:8]
    data = dict(version=version, base=P0, items=items, cityW=bold)
    (OUT / "data.js").write_text("window.PICKER = " + json.dumps(data, indent=1, default=str) + ";\n")
    n = sum(len(i["cands"]) for i in items)
    print(f"{len(items)} questions, {n} candidates, {len(list(FONTS.glob('*.ttf')))} fonts")


if __name__ == "__main__":
    main()
