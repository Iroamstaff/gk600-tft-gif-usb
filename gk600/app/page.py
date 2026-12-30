# SPDX-License-Identifier: MIT
"""page.py - what the panel's server gives the browser for its page.

    GK600_Tokens.json    colours, sizes and durations of the design system. The only copy: this file gives them to
                         the style sheet as CSS variables, and to the modules as data. Nothing repeats a value
    fr.json, en.json     the words of the interface. Each feature has its own, in its folder
    news.json            the number of this version, and what it brought, in the same languages
    web/                 the page, its style sheet, its modules and its icon, sent as they are: no build step

Everything is read again at each request: a change in one of these files shows when the page is loaded again."""

import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
LANGS = ("fr", "en")
TYPES = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
ICON = os.path.join(WEB, "gk600.ico")                # five sizes, each one drawn for itself. The shortcut has it too: see windows.py
ICONS = {"/favicon.ico": (ICON, "image/x-icon"), "/icon.png": (os.path.join(WEB, "icon.png"), "image/png")}

# group of the design tokens -> {its name there: the variable of the style sheet}, in pixels or in milliseconds.
# The colours keep their own names. A number the modules use themselves (a width where the page changes) has None.
SIZES = {
    "rayonPx": {"touche": "radius-key", "champ": "radius-field", "groupe": "radius-group"},
    "ciblePx": {"commande": "target-command", "action": "target-action", "toucheMin": "target-key"},
    "contourPx": {"selection": "stroke-selection", "focus": "stroke-focus", "ecartFocus": "gap-focus"},
    "surfacePx": {"barre": "bar", "inspecteur": "inspector", "largeurMax": "max-width", "seuilDoubleColonne": None,
                  "seuilCompact": None},
}
TIMES = {"survol": "time-hover", "selection": "time-selection", "inspecteur": "time-inspector",
         "progressionMax": "time-progress", "confirmation": None, "mouvementReduit": None}


def _json(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def tokens():
    return _json("GK600_Tokens.json")


def words(lang):
    """Of the interface, for one language: {name: text}."""
    return _json(lang + ".json")


def release():
    """The version of the panel, as the tag of its release on GitHub: "v2.0.0". Written once, in news.json."""
    return _json("news.json")["release"]


def _dashed(name):
    return re.sub("[A-Z]", lambda m: "-" + m.group().lower(), name)


def variables(t):
    """The design tokens as CSS variables: {"--fond": "#101216", "--space-4": "4px", "--text-titre": "700 28px/36px"...}"""
    out = {"--" + _dashed(name): colour for name, colour in t["couleur"].items()}
    for name, fonts in t["police"].items():
        out["--font-" + name] = ", ".join('"%s"' % f if " " in f else f for f in fonts)
    for name, (size, line, weight) in t["textePx"].items():
        out["--text-" + name] = "%d %dpx/%dpx" % (weight, size, line)
    for n in t["espacementPx"]:
        out["--space-%d" % n] = "%dpx" % n
    for group, names in SIZES.items():
        for name, value in t[group].items():
            if names.get(name):
                out["--" + names[name]] = "%dpx" % value
    for name, value in t["dureeMs"].items():
        if TIMES.get(name):
            out["--" + TIMES[name]] = "%dms" % value
    out["--ease"] = "cubic-bezier(%s)" % ", ".join("%g" % x for x in t["courbe"])
    out["--tft-width"], out["--tft-height"] = ("%dpx" % n for n in t["tft"]["tramePx"])
    return out


def style():
    """tokens.css. The style sheet of the page comes after it, and only uses these names."""
    t = tokens()
    still = "%dms" % t["dureeMs"]["mouvementReduit"]
    everything = "".join("  %s: %s;\n" % v for v in variables(t).items())
    calm = "".join(" --%s: %s;" % (name, still) for name in TIMES.values() if name)
    return (":root {\n%s}\n@media (prefers-reduced-motion: reduce) { :root {%s } }\n" % (everything, calm)).encode("utf-8")


def static(name):
    """(bytes, content type) of a file of web/, or None. The server only asks for plain names, without a folder."""
    ctype = TYPES.get(os.path.splitext(name)[1])
    if name == "tokens.css":
        return style(), ctype
    try:
        with open(os.path.join(WEB, name), "rb") as f:
            return (f.read(), ctype) if ctype else None
    except OSError:
        return None


def icon(path):
    """(bytes, content type) of the icon of the window, which is also the one of the taskbar, or None."""
    name, ctype = ICONS[path]
    try:
        with open(name, "rb") as f:
            return f.read(), ctype
    except OSError:
        return None


def page(token, repo):
    """The page, with what its modules start from: the key of this session, the design tokens, the words, and where the project
    is (repo). A design token that is missing is an error here already: better than a page without its style sheet."""
    style()
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
        html = f.read()
    start = {"token": token, "repo": repo, "tokens": tokens(), "words": {x: words(x) for x in LANGS}, "news": _json("news.json")}
    data = json.dumps(start, ensure_ascii=False).replace("<", "\\u003c")         # nothing in it can end the block
    return html.replace("__GK600_START__", data).encode("utf-8")
