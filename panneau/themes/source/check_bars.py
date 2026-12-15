"""Checks every menu of a style against the firmware's selection bars (layout.py): under each bar,
nothing of the menu is hidden; just above it, the item it marks ends 1 to 4 pixels higher.

    python3 check_bars.py neon fr      (no output file; exits 1 on a problem)
"""
import importlib
import sys

from PIL import ImageChops

import layout as LY
from labels import effect_labels



def pages(st, lang):
    for titled in (False, True):
        for p in range(5):
            yield "effects %d" % p, LY.BARS["effects"], st.effects(p, titled, effect_labels(lang), lang=lang)
        yield "colours", LY.BARS["colours"], st.colours(titled, lang=lang)
        yield "connect", LY.BARS["connect"], st.connect(titled, lang)
        for p in range(4):
            one = p == 3 and not titled
            yield "config %d" % p, LY.BARS["config_one" if one else "config"], st.config_page(p, titled, lang)
        yield "system", LY.BARS["system"], st.system(titled, lang)
        yield "language", LY.BARS["language"], st.language(titled, lang)


def check(st, lang, thr=60):
    bg = st.background().convert("RGB")
    problems = []
    for name, bars, img in pages(st, lang):
        diff = ImageChops.difference(img.convert("RGB"), bg).convert("L").point(lambda v: 255 if v > thr else 0)
        px = diff.load()
        for k, (x, y, w, h) in enumerate(bars):
            cols = range(x, x + w)
            under = sum(1 for yy in range(y, y + h) for xx in cols if px[xx, yy])
            above = [yy for yy in range(max(20, y - 14), y) if any(px[xx, yy] for xx in cols)]
            gap = y - 1 - max(above) if above else None
            if under > 2 or gap is None or not 1 <= gap <= 4:
                problems.append("%s item %d: %d px under the bar, gap %s" % (name, k + 1, under, gap))
    return problems


if __name__ == "__main__":
    style, lang = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "fr"
    found = check(importlib.import_module(style), lang)
    print("\n".join(found) or "%s %s: every item sits on its selection bar" % (style, lang))
    sys.exit(1 if found else 0)
