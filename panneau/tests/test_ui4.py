#!/usr/bin/env python3
"""
test_ui4.py - what the server gives the interface of step 4: its page, its icon, its style sheet, its modules and its
words. It is the one that opens; the one of versions 1.x stays at /?ui=1. The design tokens have one source,
GK600_Tokens.json: no colour and no size is written anywhere else. Every word exists in both languages and is used,
every error has its sentence. Every file is given byte for byte, whatever its ends of lines are (git may turn them into
those of Windows). Nothing of it is given to another website, and asking for it says nothing to the keyboard. On a fake
keyboard: no hardware, no browser, no MSI file.

Usage:  python test_ui4.py
"""

import glob
import http.client
import json
import os
import re
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import page as step4, profiles  # noqa: E402

APP = step4.HERE
OLDER = {"features.js", "form.js"}                   # what the older page uses; the new one shares features.js
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def read(*path):
    with open(os.path.join(*path), encoding="utf-8") as f:
        return f.read()


def raw(*path):
    with open(os.path.join(*path), "rb") as f:
        return f.read()


def ask(path, token=None, **headers):
    c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    h = dict({"Host": "127.0.0.1:%d" % server.port}, **{k.replace("_", "-"): v for k, v in headers.items()})
    if token:
        h["X-Token"] = token
    c.request("GET", path, headers=h)
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, r.getheader("Content-Type"), data, r.getheader("Cache-Control")


kb = fake.FakeKeyboard()
usb, panel, server = fake.new_panel(kb)
modules = {os.path.basename(p): read(p) for p in glob.glob(os.path.join(APP, "web", "*.js"))}
views = {p: read(p) for p in glob.glob(os.path.join(APP, "..", "features", "*", "view4.js"))}
ours = "\n".join([text for name, text in modules.items() if name not in OLDER] + list(views.values()))
css = re.sub(r"/\*.*?\*/", "", read(APP, "web", "panel.css"), flags=re.S)
words = {lang: json.loads(read(APP, lang + ".json")) for lang in step4.LANGS}
news = json.loads(read(APP, "news.json"))

# ---------------------------------------------------------------- two interfaces, one at a time
older = read(P.WEB).replace("__GK600_TOKEN__", server.token).replace("__GK600_VERSION__", P.__version__).encode("utf-8")
status, ctype, data, cache = ask("/")
html = data.decode("utf-8")
check("I1 the new interface is the one that opens, whatever else the address says", status == 200 and ctype == "text/html; charset=utf-8" and 'src="/app/main.js"' in html
      and cache == "no-store" and "__GK600" not in html and all(ask(p)[2] == data for p in ("/index.html", "/?ui=4", "/?ui=", "/?ui=11", "/?other=1")), html[:200])
check("I1 /?ui=1 gives the one of versions 1.x, as it is in its file", ask("/?ui=1")[2] == ask("/index.html?ui=1")[2] == older != data)
check("I1 the way back from there, and the way there when a browser cannot start the new one", '<a class="btn ghost" id="new-ui" href="/"' in older.decode("utf-8") and '<a href="/?ui=1">' in html)
check("I1 one number for the panel and for its release, written in one place", P.__version__ == "2.0.0" and P.RELEASE == "v2.0.0" == news["release"] and "GK600Panel/2.0.0" in P.Handler.server_version
      and older.decode("utf-8").count('version: "2.0.0"') == 1 and not re.search(r"""__version__ = ["']|RELEASE = ["']""", read(P.HERE, "gk600_panel.py")), P.__version__)
start = json.loads(re.search(r'<script type="application/json" id="start">(.*?)</script>', html, re.S).group(1))
check("I1 with the key of the session and the address of the project, as data", start["token"] == server.token and start["repo"] == P.REPO and set(start) == {"token", "repo", "tokens", "words", "news"}, str(set(start)))
check("I1 no code and no style in the page itself: its policy refuses any", "default-src 'none'; script-src 'self'; style-src 'self'" in html
      and not re.search(r"<style|\sstyle=|\son\w+=", html) and len(re.findall(r"<script", html)) == 2)

shared = [json.loads(read(p))["format"] for p in glob.glob(os.path.join(P.THEMES, "*", "theme.json")) + [os.path.join(APP, "..", "..", "community-themes", "index.json")]]
check("I1 what is shared or kept on the PC has a number of its own, that did not move: format 1 for the themes and the gallery, version 1 for the profiles", len(shared) == 7 and set(shared) == {1}
      and profiles.VERSION == 1 and 'FORMAT = "gk600-profile", VERSION = 1;' in modules["packing.js"], str((shared, profiles.VERSION)))

# ---------------------------------------------------------------- one source for the design tokens
tokens = json.loads(read(APP, "GK600_Tokens.json"))
check("I2 the page holds the very object of GK600_Tokens.json", start["tokens"] == tokens and start["words"] == words)
status, ctype, data, _ = ask("/app/tokens.css")
sheet = data.decode("utf-8")
given = dict(re.findall(r"(--[\w-]+): ([^;]+);", sheet.split("@media")[0]))
check("I2 the style sheet gets them as variables", status == 200 and ctype == "text/css; charset=utf-8" and given == step4.variables(tokens)
      and given["--fond"] == tokens["couleur"]["fond"] and given["--accent-survol"] == tokens["couleur"]["accentSurvol"] and given["--space-4"] == "4px"
      and given["--text-titre"] == "700 28px/36px" and given["--radius-key"] == "6px" and given["--gap-focus"] == "2px", str(given)[:200])
names = {group: set(tokens[group]) for group in list(step4.SIZES) + ["dureeMs"]}
check("I2 every size and every duration has its variable, or is used by the modules", all(names[g] == set(step4.SIZES[g]) for g in step4.SIZES)
      and names["dureeMs"] == set(step4.TIMES), str(names))
check("I2 less motion asked in Windows: no transition", re.search(r"prefers-reduced-motion: reduce\) \{ :root \{( --time-[a-z]+: 0ms;){4} \} \}", sheet), sheet[-300:])
real, step4.HERE = step4.HERE, tempfile.mkdtemp(prefix="gk600_app_")
sly = dict(words["fr"], **{"nav.main": "</script><script>alert(1)</script>"})
for name, w in (("fr.json", sly), ("en.json", words["en"]), ("news.json", news)):
    with open(os.path.join(step4.HERE, name), "w", encoding="utf-8") as f:
        json.dump(w, f)
changed = json.loads(json.dumps(tokens))
changed["couleur"]["accent"], changed["surfacePx"]["barre"] = "#00FF00", 80
with open(os.path.join(step4.HERE, "GK600_Tokens.json"), "w", encoding="utf-8") as f:
    json.dump(changed, f)
now, then = ask("/app/tokens.css")[2].decode("utf-8"), ask("/")[2].decode("utf-8")
check("I2 a change in that file, and nowhere else, changes both, without a restart", "--accent: #00FF00;" in now and "--bar: 80px;" in now
      and '"accent": "#00FF00"' in then and '"barre": 80' in then)
with open(os.path.join(step4.HERE, "GK600_Tokens.json"), "w", encoding="utf-8") as f:
    f.write("{ not json")
block = re.search(r'<script type="application/json" id="start">(.*?)</script>', then, re.S).group(1)
check("I2 whatever a word holds, it stays a word", json.loads(block)["words"]["fr"] == sly and len(re.findall("<script", then)) == 2)
wrong = [ask(p)[0::2] for p in ("/", "/app/tokens.css")]
del changed["couleur"]
with open(os.path.join(step4.HERE, "GK600_Tokens.json"), "w", encoding="utf-8") as f:
    json.dump(changed, f)
wrong += [ask(p)[0::2] for p in ("/", "/app/tokens.css")]
check("I2 damaged, or without its colours: said, instead of a page without a style", all(s == 500 and json.loads(d)["error"] == "missing_page" for s, d in wrong), str(wrong))
shutil.rmtree(step4.HERE)
step4.HERE = real

COLOUR = r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\("
literal = re.findall(COLOUR + r"|\d(?:px|rem|pt)\b", css)
check("I3 no colour and no pixel in the style sheet", not literal, str(literal))
literal = [x for x in re.findall(r"""["'`]#[0-9a-fA-F]{3,8}["'`]|\brgba?\(|\d+px\b""", ours)]
check("I3 nor in the modules", not literal, str(literal))
used, own = set(re.findall(r"var\((--[\w-]+)", css)), set(re.findall(r"(--[\w-]+):", css))
drawn = set(re.findall(r'setProperty\("(--[\w-]+)"', ours)) | {"--x", "--y", "--w", "--h"}
check("I3 every variable it uses exists", used <= set(given) | own | drawn, str(used - set(given) - own - drawn))
check("I3 and the colours of the design are all in use", {"--" + step4._dashed(c) for c in tokens["couleur"]} <= used, str({"--" + step4._dashed(c) for c in tokens["couleur"]} - used))

def shine(colour):
    r, g, b = (int(tokens["couleur"][colour][i:i + 2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (r, g, b))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    a, b = sorted((shine(a), shine(b)))
    return (b + 0.05) / (a + 0.05)


TEXT = [(t, on) for t in ("texte", "secondaire", "discret") for on in ("fond", "panneau", "controle")] + [("texte", "survol"), ("accent", "selection"), ("accent", "panneau")] + [
    ("surAccent", on) for on in ("accent", "accentSurvol", "accentPresse")]
weak = ["%s on %s: %.1f" % (a, b, contrast(a, b)) for pairs, least in ((TEXT, 4.5), ([("contour", "panneau"), ("contour", "fond"), ("focus", "fond"), ("accent", "fond")], 3)) for a, b in pairs
        if contrast(a, b) < least]
check("I3 the text can be read on what it is written on (4.5 to 1), and an outline seen (3 to 1)", not weak, str(weak))

# ---------------------------------------------------------------- the words
blanks = {lang: {k: sorted(re.findall(r"\{(\w+)\}", v)) for k, v in w.items()} for lang, w in words.items()}
check("I4 the same words in French and in English, with the same blanks", blanks["fr"] == blanks["en"] and all(v.strip() for w in words.values() for v in w.values()),
      str(set(words["fr"]) ^ set(words["en"])))
codes = set(core.CODES) | set(P.CODES) | {"offline", "forbidden", "not_found"}
missing = {c for c in codes if "e_" + c not in words["en"]}
check("I4 a sentence for every code the panel can answer, and for no other", not missing and {k[2:] for k in words["en"] if k.startswith("e_")} == codes,
      "%s %s" % (missing, {k[2:] for k in words["en"] if k.startswith("e_")} - codes))
literals = set(re.findall(r'"([a-z]\w*(?:\.\w+)*\.?)"', ours + modules["features.js"]))
groups = {k.split(".")[0] for k in words["en"] if "." in k}
unknown = {x for x in literals if "." in x and x.split(".")[0] in groups and not x.endswith(".") and x not in words["en"] and not any(k.startswith(x + ".") for k in words["en"])}
check("I4 no module asks for a word that does not exist", not unknown, str(unknown))
built = {x for x in literals if x.endswith(".")}                 # "part." + id
icon = {"tray." + x for x in re.findall(r'_word\(([^)]*)\)', raw(APP, "background.py").decode("utf-8")) for x in re.findall(r'"(\w+)"', x)}       # the menu beside the clock
unused = {k for k in words["en"] if k not in literals and not any(k.startswith(b) for b in built) and not k.startswith("e_") and not re.search(r"\.(one|many)$", k)}
check("I4 and no word is there for nothing", unused == icon and len(icon) == 6, str(unused ^ icon))
texts = {f.id: f.texts for f in panel.features.folders()}
asked = {f: set(re.findall(r"""(?:\bw: |ctx\.t\(|\bact\()"([\w.]+)\"""", text)) for f, text in views.items()}
bad = {w for f, ws in asked.items() for w in ws if not w.endswith((".", "_")) and w not in texts[os.path.basename(os.path.dirname(f))]["en"] and w not in words["en"]}
check("I4 the views of the features find theirs too", views and not bad, str(bad))

told = re.search(r"const NEWS = \{(.*?),?\s*\};", older.decode("utf-8"), re.S).group(1)
told = json.loads("{%s}" % re.sub(r"^\s*(fr|en): ", r'"\1": ', told, flags=re.M).replace("'", "\u2019"))
check("I4 what the last release brought: the page has it, for that release, and both interfaces tell the same", start["news"] == news and set(news) == {"release", "fr", "en"}
      and news["release"] == P.RELEASE and all(news[lang] == told[lang] and len(news[lang]) == len(news["en"]) > 3 for lang in step4.LANGS), str(told)[:300])

# ---------------------------------------------------------------- the server
given = {name: ask("/app/" + name) for name in sorted(os.listdir(os.path.join(APP, "web")))}
check("I5 the page itself is only given with its data, and the icon at its own address", {n for n, (status, *_) in given.items() if status != 200} == {"index.html", "gk600.ico", "icon.png"}
      and {given[n][0] for n in ("index.html", "gk600.ico", "icon.png")} <= {403, 404}, str({n: g[0] for n, g in given.items() if g[0] != 200}))
kinds = {".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8"}
wrong = [n for n, g in given.items() if g[0] == 200 and (g[1] != kinds[os.path.splitext(n)[1]] or g[2] != raw(APP, "web", n) or g[3] != "no-store")]
check("I5 every module and the style sheet are given as they are in their files, byte for byte", not wrong and set(modules) | {"panel.css"} == {n for n in given if n.endswith((".js", ".css"))}, str(wrong))
check("I5 a feature gives the view of each interface", ask("/features/clock/view4.js")[2] == raw(APP, "..", "features", "clock", "view4.js")
      and ask("/features/clock/view.js")[0] == 200 and ask("/features/settings/view4.js")[0] == 404)
ico, png = ask("/favicon.ico"), ask("/icon.png")
sizes = [struct.unpack_from("<BB", ico[2], 6 + 16 * i) for i in range(struct.unpack_from("<HHH", ico[2])[2])]
check("I5 the icon of the window, as it was drawn: 16, 32, 48, 64 and 256 pixels; the page names both files", ico[:3] == (200, "image/x-icon", raw(APP, "web", "gk600.ico")) and png[:3] == (200, "image/png", raw(APP, "web", "icon.png"))
      and [w or 256 for w, h in sizes if w == h] == [16, 32, 48, 64, 256] and ico[2].endswith(png[2]) and '<link rel="icon" href="/favicon.ico"' in html and '<link rel="icon" href="/icon.png"' in html, "%s %s" % (ico[:2], sizes))
refused = [ask(p)[0] for p in ("/app/../page.py", "/app/%2e%2e/page.py", "/app/GK600_Tokens.json", "/app/fr.json", "/app/none.js", "/app/web/main.js",
                               "/features/clock/feature.py", "/features/clock/view5.js", "/features/../app/view4.js")]
check("I5 nothing else can be asked for that way", not set(refused) - {403, 404}, str(refused))
strange = [ask(p, **h)[0] for p in ("/", "/?ui=1", "/favicon.ico", "/icon.png", "/app/tokens.css", "/app/main.js", "/features/clock/view4.js")
           for h in ({"Origin": "https://example.org"}, {"Host": "example.org"})]
check("I5 another website gets none of it", strange == [403] * 14, str(strange))
check("I5 all of this without a word to the keyboard", not kb.sent, str(kb.sent))

# ---------------------------------------------------------------- what the new interface needs to know
info = {f["id"]: f for f in json.loads(ask("/api/features", server.token)[2])["features"]}
check("I6 /api/features says which view is whose, and how a form puts its settings together", info["clock"]["view4"] == "/features/clock/view4.js"
      and info["clock"]["view"] == "/features/clock/view.js" and info["settings"]["view4"] is None and info["clock"]["sections"] == []
      and [s["settings"] for s in info["settings"]["sections"]] == [["sleep", "debounce"], ["fn_toggle", "no_win", "no_alt_f4", "no_alt_tab"]], str(info["settings"]["sections"]))
folder = os.path.join(tempfile.mkdtemp(prefix="gk600_feature_"), "settings")
shutil.copytree(os.path.join(APP, "..", "features", "settings"), folder, ignore=shutil.ignore_patterns("__pycache__"))
meta = json.loads(read(folder, "feature.json"))
errors = []
for sections in (meta["sections"][:1], meta["sections"] + meta["sections"][:1], [dict(meta["sections"][0], id="none"), meta["sections"][1]]):
    with open(os.path.join(folder, "feature.json"), "w", encoding="utf-8") as f:
        json.dump(dict(meta, sections=sections), f)
    try:
        core.Feature(folder, "gk600.features")
        errors.append("accepted")
    except ValueError as e:
        errors.append(str(e))
check("I6 a setting left out, there twice, or a section without a name: the folder is refused", all(e.startswith("sections:") for e in errors), str(errors))
shutil.rmtree(os.path.dirname(folder))

seen = json.loads(ask("/api/status", server.token)[2])["keyboard"]
state = json.loads(ask("/api/features/settings", server.token)[2])["state"]
check("I6 a feature says which keyboard it is about", state["plug"] == seen["plug"] == panel.link.plug, "%s %s" % (state["plug"], seen))
usb.plug()
panel.session.look()
check("I6 none when it is gone", json.loads(ask("/api/features/settings", server.token)[2])["state"]["plug"] is None)
usb.plug(kb)
panel.session.look()
check("I6 no theme ready: none is announced", json.loads(ask("/api/features/clock", server.token)[2])["state"]["theme"] is None)
made = panel.prepare_theme("studio", "en", boot=False, with_gif=False)
theme = json.loads(ask("/api/features/clock", server.token)[2])["state"]["theme"]
check("I6 a theme ready to be written is announced with the way it was prepared: it can be prepared again the same way", theme == {
    "item": made["id"], "theme": "studio", "name": "Studio", "lang": "en", "boot": False, "gif": False, "keep_home": False, "has": True, "ready": False, "settings": None}, str(theme))
rev = panel.board.state("clock")["rev"]
panel.draft("theme", None)
gone = json.loads(ask("/api/features/clock", server.token)[2])["state"]
check("I6 a theme that is dropped is forgotten: the clock no longer says it is ready, and the page is told", gone["theme"] is None and gone["rev"] != rev
      and not panel.items and not panel.status()["pending"] and ask("/api/preview/" + made["id"], server.token)[0] == 404, "%s %s" % (gone, panel.items))
layout = P.lay.catalog()["layouts"]
check("I6 a short legend for every key, short enough for its picture", all(set(k["short"]) == {"us", "fr"} for keys in layout.values() for k in keys)
      and max(len(k["short"][x]) for keys, x in ((layout["iso"], "fr"), (layout["ansi"], "us")) for k in keys if k["w"] == 1) <= 4)
check("I6 still nothing written to the keyboard", not kb.sent and not kb.faults, str(kb.sent))

server.shutdown()
panel.close()
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
