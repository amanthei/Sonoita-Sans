"""Rebuild both weights with the current spacing.json and write the data the
spacing tool (spacing.html) runs on.

    .venv/bin/python make_spacing.py                      # rebuild + refresh the tool
    .venv/bin/python make_spacing.py ~/Downloads/spacing.json   # take the tool's save first

The tool sets text in the real fonts and moves each letter by the
difference between its spacing in the font and the spacing you're trying,
so after saving, run this to bake your settings in and start from them.
"""

import json
import shutil
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

import build
from sonoita import spacing as sp
from sonoita.geom import Params

ROOT = Path(__file__).resolve().parent


def main(src=None):
    if src:
        data = json.loads(Path(src).expanduser().read_text())
        sp.FILE.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        print("spacing.json <-", src)
    data = sp.load()
    pre = build.PRESETS["sonoita"]
    out = {"styles": {}, "ref0": sp.REF0}
    for style in ("Regular", "Bold"):
        params = dict(pre["params"])
        if style == "Bold":
            params["W"] = float(pre["bold_W"])
        P = Params(**params)
        col = {}
        path = build.build(P, style, family=pre["family"], collect=col)
        print(path)
        f = TTFont(path)
        cmap = f.getBestCmap()
        glyf, hmtx = f["glyf"], f["hmtx"]
        glyphs = {}
        for uni, name in cmap.items():
            if name not in col:
                continue
            g = dict(col[name])
            adv, _ = hmtx[name]
            gl = glyf[name]
            x0, x1 = getattr(gl, "xMin", 0), getattr(gl, "xMax", 0)
            g.update(c=chr(uni), curL=x0, curR=adv - x1)
            for k in ("L", "R"):
                if k in g:
                    g[k] = [None if d is None else round(d, 1) for d in g[k]]
            glyphs[name] = g
        params_used = col.get("__params__", {})
        out["styles"][style] = {
            "font": f"fonts/{Path(path).name}",
            "before": f"archive/fonts/Presidio-{style}.ttf",
            "params": params_used,
            "defaults": sp.DEFAULTS,
            "glyphs": glyphs,
        }
    (ROOT / "spacing").mkdir(exist_ok=True)
    js = "window.SPACING = " + json.dumps(out, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "spacing" / "data.js").write_text(js)
    print("spacing/data.js", f"{len(js) // 1024} KB")


if __name__ == "__main__":
    main(*sys.argv[1:2])
