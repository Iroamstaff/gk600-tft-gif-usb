#!/usr/bin/env python3
"""
test_core.py - the core of the panel (gk600/core) and the way features plug into it: who may use what, who opens
the keyboard, what is said about a change that was not sent yet, how a long write is counted, what a keyboard is
asked when it arrives. Above all: reading the state of the panel never sends anything to the keyboard, and a write
is only a success once the keyboard accepted its end. The last part adds two features to a copy of the panel, one
folder each and nothing else. On a fake keyboard (fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_core.py
"""

import ast
import datetime
import glob
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_panel as P  # noqa: E402
from gk600 import core, features, hw  # noqa: E402
from gk600.core import schema  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
DEMO = os.path.join(HERE, "demo")
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def raises(fn, *args, **kw):
    """The code of what fn raises, or None."""
    try:
        fn(*args, **kw)
        return None
    except Exception as e:
        return core.code_of(e)


def until(what, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.01)
    return False


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, token=True, **headers):
        h = {"Host": "127.0.0.1:%d" % self.port, "Content-Type": "application/json"}
        if token:
            h["X-Token"] = self.token
        h.update(headers)
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        data = r.read()
        k.close()
        return r.status, (json.loads(data) if "json" in (r.getheader("Content-Type") or "") else data)

    def status(self):
        return self.req("GET", "/api/status")[1]


# ---------------------------------------------------------------- C1 who may use what
def modules(tree, name):
    """Absolute names of everything a file of the gk600 package imports."""
    package = name[:-3].split("/")[:-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield a.name
        elif isinstance(node, ast.ImportFrom):
            base = package[:len(package) - node.level + 1] if node.level else []
            yield ".".join(base + ([node.module] if node.module else []))
            if not node.module or node.module in ("core", "features", "hw"):
                for a in node.names:
                    yield ".".join(base + ([node.module] if node.module else []) + [a.name])


trees = {}
for folder in ("gk600", "panneau", "restauration", "community-themes"):
    for path in glob.glob(os.path.join(REPO, folder, "**", "*.py"), recursive=True):
        name = os.path.relpath(path, REPO).replace(os.sep, "/")
        if "/tests/" not in name and "/runtime/" not in name and not os.path.basename(name).startswith("test_"):
            trees[name] = ast.parse(open(path, encoding="utf-8").read())
STDLIB = {"collections", "contextlib", "ctypes", "datetime", "hashlib", "importlib", "inspect", "io", "itertools", "json", "os", "re",
          "secrets", "shutil", "struct", "subprocess", "tempfile", "threading", "time", "traceback", "zipfile"}      # nothing that goes on the network
LAYERS = {"gk600/hw/": ("gk600.hw",), "gk600/core/": ("gk600.hw", "gk600.core"), "gk600/features/": ("gk600.hw", "gk600.core")}
bad = []
for name, tree in trees.items():
    layer = next((k for k in LAYERS if name.startswith(k)), None)
    if not layer:
        continue
    own = ".".join(name.split("/")[:3]) if layer == "gk600/features/" and name.count("/") > 2 else None      # its own folder
    for m in modules(tree, name):
        if m.startswith("gk600"):
            fine = any(m == p or m.startswith(p + ".") for p in LAYERS[layer] + ((own,) if own else ())) or m == "gk600"
        else:
            fine = m.split(".")[0] in STDLIB or m == "hid" or (m.split(".")[0] == "PIL" and (layer == "gk600/features/" or name == "gk600/core/pictures.py"))
        if not fine:
            bad.append("%s: %s" % (name, m))
check("C1 one way only: features use core and hw, core uses hw, no feature uses another one", trees and not bad, str(bad))
opens = re.compile(r"^(open|select|select_keyboard|HidTransport|enumerate_keyboards|handshake|send_pages|write_block|read_block|raw_write|gif_write)$")
bad = []
for name, tree in trees.items():
    if name.startswith("gk600/hw/") or name in ("gk600/core/session.py", "gk600/core/copies.py") or not name.startswith(("gk600/", "panneau/")):
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and opens.match(node.func.attr):
            owner = ast.unparse(node.func.value)
            if owner not in ("os", "Image", "socket", "z", "webbrowser") and not (
                    name.startswith("panneau/gk600_") and name != "panneau/gk600_panel.py"):
                bad.append("%s line %d: %s.%s" % (name, node.lineno, owner, node.func.attr))
check("C1 in the panel, only the core's session opens the keyboard or writes to it", not bad, str(bad))
bad = [name for name in trees if name.startswith("gk600/core/") and re.search(r"features[./][a-z]", open(os.path.join(REPO, name), encoding="utf-8").read())
       and name != "gk600/core/registry.py"]
check("C1 the core never names a feature", not bad, str(bad))

# ---------------------------------------------------------------- C2 every error has a code, and the page a sentence for it
OURS = {"HwError", "RestoreError", "CoreError"}
found, without = {}, []
for name, tree in trees.items():
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        cls = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
        if cls in OURS:
            codes = {c.value for a in node.args[1:2] for c in ast.walk(a) if isinstance(c, ast.Constant) and isinstance(c.value, str)}
            if not codes:
                without.append("%s line %d" % (name, node.lineno))
            for c in codes:
                found.setdefault(c, name)
        elif cls == "ThemeError":
            found.setdefault("theme_file", name)
            for a in node.args[1:2]:
                found.setdefault(a.value, name)
check("C2 every error raised anywhere has a code", found and not without, str(without))
known = dict(core.CODES, **P.CODES)
unknown = {c: n for c, n in found.items() if c not in known and not any("e_" + c in f.texts["en"] for f in core.Registry(features).folders())}
check("C2 every code is described where it belongs", not unknown, str(unknown))
page = open(P.WEB, encoding="utf-8").read()
words = [page[page.index("fr: {"):page.index("\n  en: {")], page[page.index("\n  en: {"):page.index("\n};")]]
missing = [(lang, c) for lang, part in zip(("fr", "en"), words) for c in sorted(set(known) - set(P.windows.CODES)) if not re.search(r"\be_%s: " % c, part)]
check("C2 the older page has a sentence for each that it can get, in French and in English (the new one: test_ui4.py)", not missing, str(missing))
check("C2 no decision is taken from the words of an error", core.code_of(core.CoreError("busy: too long", "lost")) == "lost"
      and core.code_of(ValueError("macros too long")) == "bad_request" and core.code_of(core.TooLong("x")) == "too_long"
      and core.code_of(hw.HwError("clock: x")) == "failed" and raises(cfg.build_macros, [{}] * 101) == "too_long")

# ---------------------------------------------------------------- C3 the settings of a feature
S = {"a": {"type": "bool", "default": True}, "b": {"type": "choice", "values": [False, True, "x"], "default": "x"},
     "c": {"type": "number", "min": 2, "max": 9, "offer": [2, 5], "default": 5}}
schema.check(S)
check("C3 what the page sends is completed and checked", schema.clean(S, {"c": 9}) == {"a": True, "b": "x", "c": 9}
      and schema.clean(S, {"b": False, "a": False}) == {"a": False, "b": False, "c": 5})
bad = [d for d in ({"a": 1}, {"a": "true"}, {"b": 0}, {"b": "y"}, {"c": 1}, {"c": 10}, {"c": True}, {"c": 2.5}, {"c": "5"}, {"d": 1}, [], None, "x")
       if raises(schema.clean, S, d) != "bad_request"]
check("C3 another type, another value, an unknown name: refused", not bad, str(bad))
bad = [d for d in ({"type": "text", "default": ""}, {"type": "bool"}, {"type": "choice", "default": 1}, {"type": "number", "default": 1},
                   {"type": "choice", "values": [1, 2], "default": 3}, {"type": "number", "min": 1, "max": 5, "offer": [6], "default": 2}, {})
       if raises(schema.check, {"x": d}) is None]
check("C3 a description that makes no sense is refused", not bad, str(bad))
L = {"ink": {"type": "colour", "offer": ["#FF8547"], "default": "#ff0000"}, "map": {"type": "table", "of": {"type": "colour"}, "default": {}}}
schema.check(L)
check("C3 a colour, and one for each key that has one: always written the same way", schema.clean(L, {"ink": "#4FB9DE", "map": {"142": "#FF8547", "1": "#000000"}}) == {"ink": "#4fb9de", "map": {"142": "#ff8547", "1": "#000000"}}
      and schema.clean(L, {}) == {"ink": "#ff0000", "map": {}} and schema.clean({"map": {"type": "table", "of": S["c"], "default": {}}}, {"map": {"7": 9}}) == {"map": {"7": 9}})
bad = [d for d in ({"ink": "red"}, {"ink": "#ff85"}, {"ink": "#ff8547\n"}, {"ink": 5}, {"map": []}, {"map": {"0": "#000000"}}, {"map": {"143": "#000000"}}, {"map": {"07": "#000000"}},
                   {"map": {"x": "#000000"}}, {"map": {"7\n": "#000000"}}, {"map": {"7": "red"}}, {"map": {"7": None}}) if raises(schema.clean, L, d) != "bad_request"]
check("C3 what is not a colour, or not a key of the keyboard: refused", not bad, str(bad))
bad = [d for d in ({"type": "colour"}, {"type": "colour", "offer": ["red"], "default": "#ff0000"}, {"type": "table", "default": {}}, {"type": "table", "of": "colour", "default": {}},
                   {"type": "table", "of": {"type": "colour", "offer": ["red"]}, "default": {}}, {"type": "table", "of": L["map"], "default": {}}, {"type": "table", "of": {"type": "colour"}})
       if raises(schema.check, {"x": d}) is None]
check("C3 nor a table of nothing, or of tables", not bad, str(bad))
got = [schema.number("4", 1, 5, "x"), schema.rgb("#FF8547"), schema.rgb(" ff8547 "), schema.rgb([255, "133", 71])]
bad = [v for v in ("12", "#ff854", "#ff85477", "#ff854g", [1, 2], [1, 2, 256], None, 5) if raises(schema.rgb, v) != "bad_request"] + [v for v in (0, 6, "x", None) if raises(schema.number, v, 1, 5, "x") != "bad_request"]
check("C3 a profile written by hand is read with more patience, not with less care", got == [4] + [(255, 133, 71)] * 3 and not bad, "%s %s" % (got, bad))

# ---------------------------------------------------------------- C4 the features found
lines = []
real = core.Registry(features, lines.append)
check("C4 the features of the repository are all in order", not real.errors and {"settings", "clock"} <= {f.id for f in real} and not lines, str(real.errors))
broken = tempfile.mkdtemp(prefix="gk600_features_")
base = json.load(open(os.path.join(DEMO, "gamemode", "feature.json"), encoding="utf-8"))
SCREEN = dict(block=None, needs=["screen.write"])
PLACED = dict(SCREEN, kind="media", region="home", settings={}, accepts=["image/png"])        # a file that goes in the write of the screen
LIVE = dict(block=None, kind="live", needs=["fw.audio"], settings={"enabled": {"type": "bool", "default": False}})       # follows the PC, in RAM
WRONG = {"w_json": "{", "w_id": dict(base), "w_kind": dict(base, id="w_kind", kind="magic"), "w_block": dict(base, id="w_block", block="nothing"),
         "w_both": dict(base, id="w_both", region="clock"), "w_layer": dict(base, id="w_layer", kind="layer", block=None, region="attic"),
         "w_needs": dict(base, id="w_needs", needs=["coffee"]), "w_settings": dict(base, id="w_settings", settings={"on": {"type": "bool"}}),
         "w_acts": dict(base, id="w_acts", actions=["go"]), "w_words": dict(base, id="w_words"), "w_code": dict(base, id="w_code"),
         "w_group": dict(base, id="w_group", group="kitchen"), "w_live": dict(base, id="w_live", kind="live", block=None),
         "w_nolive": dict(base, id="w_nolive", needs=["blocks", "fw.audio"]),                             # only a live feature may ask for that
         "w_starts": dict(base, **dict(LIVE, id="w_starts", settings={"enabled": {"type": "bool", "default": True}})),      # by itself
         "w_never": dict(base, **dict(LIVE, id="w_never", settings={})), "w_blind": dict(base, **dict(LIVE, id="w_blind")),
         "w_talks": dict(base, **dict(LIVE, id="w_talks")), "w_button": dict(base, **dict(LIVE, id="w_button", actions=["go"])),
         "w_second": dict(base, **dict(LIVE, id="w_second")),                                             # there is one for the band already
         "w_often": dict(base, id="w_often", greet_every_s=5), "w_shows": dict(base, id="w_shows", pictures=["day"]),
         "w_held": dict(base, id="w_held", kind="layer", region="free", **SCREEN),
         "w_media": dict(base, id="w_media", kind="media", block=None),                                  # it has settings
         "w_file": dict(base, id="w_file", kind="media", block=None, settings={}, accepts=["image/png"]),   # nothing prepares the file
         "w_option": dict(base, id="w_option", options={"fill": {"type": "bool", "default": False}}),
         "w_asset": dict(base, id="w_asset", kind="layer", region="free", asset="clock", **SCREEN),
         "w_attic": dict(base, **dict(PLACED, id="w_attic", region="attic")), "w_gif": dict(base, **dict(PLACED, id="w_gif", region="gif")),      # 04 72 has its own
         "w_empty": dict(base, **dict(PLACED, id="w_empty", accepts=[])), "w_alone": dict(base, **dict(PLACED, id="w_alone", needs=[])),
         "w_blocks": dict(base, id="w_blocks", block=["settings", "nothing"]), "w_twice": dict(base, id="w_twice", block=["settings", "settings"]), "w_none": dict(base, id="w_none", block=[]),
         "w_colour": dict(base, id="w_colour", settings={"on": {"type": "colour", "default": "#ff0000"}}),       # no form can show it
         "w_own": dict(base, id="w_own", settings={"on": {"type": "own", "default": []}}),                       # nobody says what is right in it
         "w_inside": dict(base, id="w_inside", settings={"on": {"type": "table", "of": {"type": "own"}, "default": {}}}),
         "two": dict(base, id="two", group="light", block=["settings", "lighting"]),
         "fine": dict(base, id="fine"), "placed": dict(base, **dict(PLACED, id="placed"))}
REASON = {"w_own": "check()", "w_inside": "or own", "w_blocks": "block", "w_twice": "block", "w_none": "block", "w_colour": "view4.js", "w_group": "group", "w_both": "region", "w_layer": "region", "w_attic": "region", "w_gif": "region", "w_block": "block", "w_alone": "screen.write", "w_empty": "accepts",
          "w_live": "fw.audio", "w_nolive": "fw.audio", "w_starts": "enabled", "w_never": "enabled", "w_blind": "follow, Show", "w_talks": "greet()", "w_button": "actions", "w_second": "already a live feature",
          "w_needs": "needs", "w_held": "held()", "w_asset": "verify_asset()", "w_file": "prepare()", "w_shows": "picture()", "w_acts": "act()"}
for name, meta in WRONG.items():
    shutil.copytree(os.path.join(DEMO, "gamemode"), os.path.join(broken, name))
    with open(os.path.join(broken, name, "feature.json"), "w", encoding="utf-8") as f:
        f.write(meta if isinstance(meta, str) else json.dumps(meta))
with open(os.path.join(broken, "w_words", "en.json"), "w", encoding="utf-8") as f:
    f.write('{"title": "x"}')
open(os.path.join(broken, "w_own", "view4.js"), "w").close()                       # it has a view: that is not what is missing
for name, code in [("w_code", "import nothing_of_the_kind"), ("w_held", "layer = greet = lambda *a: None"), ("w_asset", "layer = lambda *a: None")] + [
        (n, "prepare = lambda *a: None") for n in ("w_attic", "w_gif", "w_empty", "w_alone", "placed")] + [
        (n, "follow = Show = act = lambda *a: None") for n in ("w_talks", "w_button", "w_second")] + [("w_talks", "greet = act")]:
    with open(os.path.join(broken, name, "feature.py"), "a", encoding="utf-8") as f:
        f.write("\n" + code + "\n")
os.makedirs(os.path.join(broken, "not_a_feature"))
features.__path__.append(broken)
lines = []
mixed = core.Registry(features, lines.append)
features.__path__.remove(broken)
GOOD = {"fine", "placed", "two"}
check("C4 one that is not well made is left out, with the reason in the log; the others work", set(mixed.errors) == set(WRONG) - GOOD
      and "fine" in mixed and "settings" in mixed and len(lines) == len(mixed.errors) and "not_a_feature" not in mixed,
      str(set(WRONG) - GOOD ^ set(mixed.errors)))
check("C4 a feature made of two blocks: its own first, then the one that goes with it", mixed["two"].reads() == ("settings", "lighting") and mixed["fine"].reads() == ("settings",) and mixed["placed"].reads() == ())
bad = {n: str(mixed.errors.get(n)) for n, word in REASON.items() if word not in str(mixed.errors.get(n))}
check("C4 ... for the reason it is left out for", not bad, str(bad))
check("C4 a file of the user may go in the write of the screen: the page is told where", (mixed["placed"].region, mixed["placed"].info()["region"], mixed["placed"].info()["needs"]) == ("home", "home", ["screen.write"]))
check("C4 two features cannot have the same name", raises(mixed.add, mixed["fine"]) == "bad_request")

ASKED = ["04 CC", "04 CC", "04 18"]            # what a keyboard with a clock is asked first: whether it can do more (test_ff13.py)


def errand_of(panel, name="clock"):
    return next(e for e in panel.session._errands if e.name == name)


# ---------------------------------------------------------------- C5 reading the state of the panel sends nothing
kb = fake.FakeKeyboard(clock=True)
kb.set_time(datetime.datetime.now() - datetime.timedelta(hours=3))
usb, panel, server = fake.new_panel(kb)
panel.fetch = lambda url, limit: (_ for _ in ()).throw(OSError("no network in this test"))
c = Client(server)
source = open(os.path.join(REPO, "panneau", "gk600_panel.py"), encoding="utf-8").read()
get = source[source.index("def do_GET"):source.index("def _feature(")]
routes = set(re.findall(r'path (?:==|in|\.startswith)\(? ?"(/[^"]*)"', get)) | set(re.findall(r'\("(/)", "(/index\.html)"\)', get)[0])
c.status()
panel.prepare_theme("studio", "fr", clock={"idle_s": 60})
item = next(iter(panel.items))
ends = {"/api/theme/preview/": "neon", "/api/theme/export/": "neon", "/api/community/preview/": "x", "/api/preview/": item}
paths = [r + ends.get(r, "") for r in sorted(routes)] + ["/api/features/%s%s" % (f.id, x) for f in panel.features for x in ("", "/picture?view=day")]
paths += ["/app/features.js", "/app/form.js", "/features/clock/view.js"]
got = {p: c.req("GET", p)[0] for p in paths for _ in range(3)}
check("C5 the %d addresses that can be read, three times each, on a keyboard whose clock is wrong: not one byte sent" % len(paths),
      len(paths) > 30 and not kb.sent, "%s %s" % (len(paths), kb.sent))
check("C5 they all answered", not {p: s for p, s in got.items() if s not in (200, 204) and "picture" not in p and "community" not in p}, str(got))
panel.session.catch_up()
check("C5 the clock is set by the session, once the keyboard has arrived", kb.sent == ASKED + ["04 CB", "04 18", "04 28 x1", "04 02", "04 CB"]
      and abs(kb.time_off.total_seconds()) < 3, str(kb.sent))
st = [c.req("GET", p, token=False)[0] for p in ("/app/features.js", "/features/clock/view.js", "/features/settings/view.js", "/features/nothing/view.js",
                                               "/app/../server.py", "/app/..%2f..%2fcore%2fboard.py", "/features/clock/feature.py", "/api/features")]
check("C5 modules can be loaded without the token, and nothing else", st == [200, 200, 404, 404, 403, 403, 403, 403], str(st))
st = [c.req("GET", p, token=False, **h)[0] for p in ("/app/form.js", "/features/clock/view.js") for h in ({"Host": "example.org"}, {"Origin": "http://example.org"})]
check("C5 ... but not by another website", st == [403] * 4, str(st))
server.shutdown()
panel.close()


# ---------------------------------------------------------------- C6 the session's own thread
def panel_with(kb, **kw):
    """A panel whose thread runs, with no page and no request at all."""
    usb, panel, server = fake.new_panel(kb, thread=True, **kw)
    return usb, panel, server


def leave(panel, server):
    server.shutdown()
    panel.close()


kb = fake.FakeKeyboard(clock=True)
usb, panel, server = panel_with(kb)
check("C6 a keyboard is on the cable when the panel starts: its clock is set, without any request", until(lambda: "04 28 x1" in kb.sent and panel.board.live("clock")), str(kb.sent))
time.sleep(0.2)
check("C6 once, then it is left alone", kb.sent.count("04 28 x1") == 1 and kb.sent.count("04 CB") == 2, str(kb.sent))
turns = []
for silence in (1.0, 11.0, 12.1):
    panel.link.seen_at = time.monotonic() - silence
    nap = panel.session._turn()
    turns.append((round(silence + nap if time.monotonic() - panel.link.seen_at > 0.5 else nap, 1), panel.link.plug))
check("C6 the window is minimised, the page asks nothing any more: somebody still looks before the keyboard counts as a new one",
      [t[1] for t in turns] == [1, 1, 1] and all(t[0] <= 12.1 for t in turns) and hw.Link.SILENCE_S - core.Session.LOOK_S >= 2 and kb.sent.count("04 CB") == 2, str(turns))
twin = fake.FakeKeyboard(clock=True)
usb.plug(twin)
panel.session.wake()
panel.session.look()
check("C6 an identical one takes its place: that one is asked too", until(lambda: "04 28 x1" in twin.sent) and kb.sent.count("04 28 x1") == 1, str(twin.sent))
until(lambda: panel.board.live("clock"))
errand = errand_of(panel)
check("C6 asked again an hour later, not before", 3500 < errand.at - time.monotonic() <= 3600, str(errand.at - time.monotonic()))
n = len(twin.sent)
errand.at = time.monotonic()
panel.session.wake()
until(lambda: len(twin.sent) > n)
check("C6 an hour later the time is right: one question, nothing is set again", twin.sent[n:] == ["04 CB"], str(twin.sent[n:]))
leave(panel, server)


class Slow(fake.FakeKeyboard):
    """Does not answer 04 CB the first times: it is still starting. Its pages take a moment."""
    silent, page_s, on_page = 0, 0.0, None

    def _op_cb(self, p, n, r):
        if self.silent:
            self.silent -= 1
            return False
        return super()._op_cb(p, n, r)

    def write_page(self, page):
        time.sleep(self.page_s)
        super().write_page(page)

    def read_ack(self, timeout):
        if self.on_page:
            self.on_page()
        return super().read_ack(timeout)


kb = Slow(clock=True)
kb.silent = len(core.Session.AGAIN_S)
usb, panel, server = fake.new_panel(kb)
panel.session.AGAIN_S = tuple(s / 60 for s in core.Session.AGAIN_S)
panel.start()
check("C6 no answer yet, it may still be starting: asked again a little later, for 20 s at least, and set then",
      until(lambda: "04 28 x1" in kb.sent) and sum(core.Session.AGAIN_S) >= 20, str(kb.sent))
leave(panel, server)

kb = Slow(clock=True)
kb.page_s = 0.001
usb, panel, server = panel_with(kb)
until(lambda: panel.board.live("clock"))
panel.accept_risk("RISQUE", P.device_key(kb.info))
got = panel.prepare_theme("neon", "fr", with_gif=False, clock={"idle_s": 60})
n = len(kb.sent)
panel.start_job("theme", got["id"])
refused = raises(panel.config_read, ["keys"])
until(lambda: not panel.job.active, 30)
until(lambda: panel.board.live("clock"))
sent = kb.sent[n:]
check("C6 the restart in the middle of a write is an arrival too: the clock waits for the end of the write", panel.job.state == "done"
      and [s for s in sent if s not in ("04 18", "04 02")] == ["04 38 x%d" % got["info"]["pages"], "04 CC", "04 CC", "04 CB"] and sent[-1] == "04 CB" and not kb.faults, str(sent))
check("C6 ... and any other exchange is refused meanwhile", refused == "busy", str(refused))
leave(panel, server)

kb = fake.FakeKeyboard(clock=True)                         # as in the log of a real one: unplugged, listed by USB for
usb, panel, server = fake.new_panel(kb)                     # one more look, then not any more, then back 2 s later
panel.session.START_S = core.Session.START_S
clock = lambda: panel.board.state("clock")["status"]
panel.session.look()
panel.session.catch_up()
first, n = list(kb.sent), len(kb.sent)
usb.plug(kb)
naps = [(panel.session.look(), panel.session.catch_up())[1]]
usb.plug()
naps += [(panel.session.look(), panel.session.catch_up())[1]]
usb.plug(kb)
naps += [(panel.session.look(), panel.session.catch_up())[1]]
check("C6 the one that was there first is asked at once; one that has just come has 2 s to start, and a ghost is never asked",
      "04 CB" in first and len(kb.sent) == n and panel.link.plug == 3 and clock() == "reading" and 1.5 < naps[0] <= 2.0
      and naps[1] == core.Session.LOOK_S and 1.5 < naps[2] <= 2.0, "%s %s %s" % (naps, clock(), kb.sent[n:]))
errand_of(panel).at = time.monotonic()
panel.session.catch_up()
check("C6 ... then it is asked", kb.sent[n:] == ["04 CB"] and clock() == "saved", str(kb.sent[n:]))
check("C6 ... and the log says what the clock answered", any(re.search(r"clock: the keyboard is \d\.\d s (late|early), clock chip: yes, pictures: none written", x) for x in panel.lines),
      str(panel.lines[-4:]))
leave(panel, server)

kb = fake.FakeKeyboard(vid=0x1234, pid=0x5678, clock=True)
usb, panel, server = panel_with(kb)
time.sleep(0.3)
check("C6 an untested keyboard is not asked anything", panel.link.keyboard and not kb.sent, str(kb.sent))
leave(panel, server)

usb, panel, server = fake.new_panel(kb)
asked = []
panel.session.on_arrival("anything", lambda t: asked.append(t) or True)
panel.status()
panel.session.catch_up()
before, code = list(asked), raises(panel.config_read, ["keys"])
panel.accept_risk("RISK", P.device_key(kb.info))
panel.session.catch_up()
check("C6 ... not even by a feature for every keyboard, nor by the page, before the user accepts the risk", not before and code == "risk_needed"
      and len(asked) == 1, "%s %s %s" % (before, code, asked))
leave(panel, server)

kb = fake.FakeKeyboard(clock=True)
usb, panel, server = fake.new_panel(kb)
panel.status()
panel.accept_risk("RISQUE", P.device_key(kb.info))
got = panel.prepare_theme("neon", "fr", with_gif=False, boot=False)
panel.session.wait = lambda task, seconds: panel.session.catch_up()          # the thread looks at the worst moments
panel.start_job("theme", got["id"])
until(lambda: not panel.job.active, 30)
during = list(kb.sent)
panel.session.catch_up()
check("C6 never while the user is asked to switch the keyboard off and on: only once the write is over", panel.job.state == "done"
      and "04 CB" not in during and "04 CB" in kb.sent, "%s %s" % (during, kb.sent))
answered = panel.board.live("clock")
usb.plug()
panel.status()
check("C6 what a keyboard answered is forgotten as soon as it leaves", answered and panel.board.live("clock") is None
      and panel.feature_state("clock")["live"] is None)
usb.plug(kb)
panel.status()
panel.session.catch_up()
errand_of(panel).at = time.monotonic()             # an hour later
number, other, panel.session.START_S = panel.link.plug, fake.FakeKeyboard(pid=0x54EB, clock=True), core.Session.START_S
usb.plugged = [other]                                       # nobody noticed yet: no look, no news from the watch
panel.session.catch_up()
check("C6 it was changed in between and nobody knew: the new one is left alone for 2 s too", not other.sent and panel.link.plug == number + 1, str(other.sent))
panel.session.START_S = 0.0
usb.plug(kb)
panel.status()
panel.session.catch_up()
no_clock = raises(panel.board.act, "clock", "day")          # the keyboard says no: nothing went wrong
rest = [panel.session.retry_after - time.monotonic()]
kb.get_feature = lambda: (_ for _ in ()).throw(hw.HwError("GET_FEATURE failed", "lost"))
lost = raises(panel.config_read, ["keys"])
rest.append(panel.session.retry_after - time.monotonic())
check("C6 after a failed exchange, the keyboard is left alone for 2.5 s; not after a simple refusal", (no_clock, lost) == ("clock", "lost")
      and rest[0] <= 0 and 2.0 < rest[1] <= 2.5, "%s %s %s" % (no_clock, lost, rest))
leave(panel, server)

kb = fake.FakeKeyboard(clock=True)
usb, panel, server = panel_with(kb)
until(lambda: panel.board.live("clock"))
stop, codes = threading.Event(), []


def reader():
    while not stop.is_set():
        codes.append(raises(panel.config_read, ["settings"]))


workers = [threading.Thread(target=reader) for _ in range(3)]
for w in workers:
    w.start()
for _ in range(30):
    errand = errand_of(panel)
    errand.at = time.monotonic()
    panel.session.wake()
    panel.status()
    time.sleep(0.005)
stop.set()
for w in workers:
    w.join()
check("C6 one exchange at a time, whoever asks (%d of them)" % len(codes), len(codes) > 20 and not any(codes) and not kb.faults, "%s %s" % (set(codes), kb.faults[:3]))
panel.session.catch_up = lambda: 1 / 0
panel.session.wake()
time.sleep(0.1)
check("C6 a bug in what it does is written in the log, the panel goes on", any("ZeroDivisionError" in line for line in panel.lines) and panel.status()["keyboard"])
leave(panel, server)

one, two = fake.FakeKeyboard(clock=True), fake.FakeKeyboard(version=0x0104)
usb, panel, server = fake.new_panel(one)
panel.status()
usb.plug(two)
panel.status()
late = hw.Event("plugged", 1, one.info, None)              # two threads noticed two arrivals, and the older news comes last
panel.session._changed(late)
panel._keyboard_changed(late)
check("C6 old news does not take the place of the last keyboard", errand_of(panel).plug == 2 and errand_of(panel).at is None
      and panel.state.data["keyboard"] == P.device_key(two.info), str(panel.state.data.get("keyboard")))
leave(panel, server)

# ---------------------------------------------------------------- C7 how far a long write is
kb = Slow()
usb, panel, server = fake.new_panel(kb)
c = Client(server)
seen = []


def note():
    j = panel.job.snapshot()
    seen.append((j["step"], j["done"], j["total"], j["state"], j["phase"], [s["state"] for s in j["steps"]]))


kb.on_page = note
got = panel.prepare_theme("neon", "fr")
waiting = c.status()["features"]["theme"]
panel.start_job("theme", got["id"])
until(lambda: not panel.job.active, 30)
j = panel.job.snapshot()
gif_pages, screen_pages = got["info"]["gif_pages"], got["info"]["screen_pages"]
counted = {step: list(dict.fromkeys(s[1:3] for s in seen if s[0] == step)) for step in ("gif", "screen")}
check("C7 each step counts its own pages, one by one, from zero", counted == {"gif": [(i, gif_pages) for i in range(gif_pages)],
      "screen": [(i, screen_pages) for i in range(screen_pages)]}, str({k: v[:3] for k, v in counted.items()}))
check("C7 the steps are done one after the other", {tuple(s[5]) for s in seen} == {("running", "waiting", "waiting", "waiting"), ("done", "done", "done", "running")}
      and [(s["id"], s["state"]) for s in j["steps"]] == [("gif", "done"), ("restart", "done"), ("check", "done"), ("screen", "done")], str(j["steps"]))
check("C7 nothing says success before the end", all(s[3] == "running" and s[4] in ("gif", "write") for s in seen) and (j["state"], j["phase"]) == ("done", "done"))
check("C7 what was chosen was waiting, and is not any more", waiting["status"] == "pending" and c.status()["features"]["theme"]["status"] == "saved", str(waiting))


class NoEnd(Slow):
    """Acknowledges every page, then refuses the end of the transfer."""
    refuses = "screen"
    at_the_end = None

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses:
            self.at_the_end()
            self.job = self.opened = None
            return False
        return super()._op_02(p, n, r)


for refuses, step in (("screen", "screen"), ("GIF", "gif")):
    kb = NoEnd()
    kb.refuses, last = refuses, []
    kb.at_the_end = lambda: last.append(panel.job.snapshot())
    usb.plug(kb)
    c.status()
    got = panel.prepare_theme("neon", "fr", boot=False)
    panel.start_job("theme", got["id"])
    until(lambda: not panel.job.active, 30)
    j, s = panel.job.snapshot(), c.status()["features"]["theme"]
    end = last[0]
    check("C7 every page of the %s acknowledged, then its end refused: not a success" % step.replace("gif", "GIF"), end["done"] == end["total"] > 0
          and end["state"] == next(x for x in end["steps"] if x["id"] == step)["state"] == "running"
          and (j["state"], j["phase"], j["error"]) == ("error", "error", "write_failed")
          and next(x for x in j["steps"] if x["id"] == step)["state"] == "failed", "%s %s" % (end, j))
    check("C7 ... and it is still waiting, with the reason", (s["status"], s["pending"], s["error"]) == ("failed", True, "write_failed")
          and panel.state.theme() and panel.state.theme()["name"] == "Néon", str(s))
kb = Slow()
usb.plug(kb)
panel.session.wait, usb.restarts = (lambda task, s: task.wait(0.01)), False
got = panel.prepare_theme("neon", "fr", boot=False, with_gif=False)
panel.start_job("theme", got["id"])
until(lambda: panel.job.phase == "cycle_off")
busy = raises(panel.start_job, "repair")
c.req("POST", "/api/job/cancel", {})
until(lambda: not panel.job.active)
j, s = panel.job.snapshot(), c.status()["features"]["theme"]
check("C7 cancelled before any page: nothing written, nothing failed, still waiting", j["state"] == "cancelled" and j["error"] is None and not kb.sent
      and (s["status"], s["error"]) == ("pending", None), "%s %s" % (j, s))
check("C7 one long write at a time", busy == "busy")
frieren = fake.FakeKeyboard(pid=0x54EB)
cable = iter([()])
panel.session.wait = lambda task, seconds: usb.plug(*next(cable, (frieren,)))          # off, then on: it is another one
panel.start_job("theme", got["id"])
until(lambda: not panel.job.active)
j = panel.job.snapshot()
check("C7 a Frieren Edition comes back instead of it after the restart: its screen is left alone", (j["state"], j["error"]) == ("error", "frieren")
      and set(frieren.sent) == {"04 18"} and [s["state"] for s in j["steps"]] == ["done", "failed", "waiting"], "%s %s" % (j, frieren.sent))
task = core.Task("x", ["restart", ("screen", 3)])
with task.step("restart"):
    asked = task.ask_cancel()
check("C7 a cancel accepted at the last moment is kept: the pages never start", asked and raises(lambda: task.step("screen").__enter__()) == "failed"
      and task["screen"].state == "waiting" and task.current.name == "restart")
task = core.Task("x", [("screen", 3)])
with task.step("screen"):
    check("C7 once pages are on their way, a cancel is refused", not task.ask_cancel() and not task.cancel.is_set())
task.run(lambda t: 1 / 0, lambda m: None)
check("C7 a bug during a write: said as such, never a success", (task.state, task.error) == ("error", "internal") and "ZeroDivisionError" in task.detail)
server.shutdown()
panel.close()

one, two = Slow(), Slow(version=0x0104)
usb, panel, server = fake.new_panel(one)
panel.status()
got, plug = panel.prepare_theme("neon", "fr"), panel.link.plug
usb.plugged = [two]                                        # swapped, and nothing has noticed yet: neither the page nor the watch on the cable
check("C7 agreed for one keyboard, another took its place: the panel looks before it writes, and refuses", raises(lambda: panel.start_job("theme", got["id"], plug=plug)) == "risk_changed"
      and not one.sent and not two.sent and not panel.session.busy and panel.board.state("theme")["pending"], str((one.sent, two.sent)))
panel.start_job("theme", got["id"], plug=panel.link.plug)
until(lambda: not panel.job.active, 30)
check("C7 agreed again, for the one that is there: written to it", panel.job.snapshot()["state"] == "done" and not one.sent and any(x.startswith("04 38") for x in two.sent), str(panel.job.snapshot()))
leave(panel, server)

# ---------------------------------------------------------------- C8 what is waiting, for every part of the panel
kb = fake.FakeKeyboard()
usb, panel, server = fake.new_panel(kb)
c = Client(server)


def draft(name, data):
    st, r = c.req("POST", "/api/features/%s/draft" % name, {"data": data})
    return r["state"] if st == 200 else r["error"]


def standing(name):
    return c.status()["features"][name]


ALL = {"settings", "clock", "keys", "fnkeys", "colours", "lighting", "macros", "gif", "theme", "home", "boot", "audio"}
s = c.status()
check("C8 the status says where every part stands", set(s["features"]) == ALL and s["pending"] == [] and all(
    set(x) == {"status", "pending", "changes", "error", "locked", "rev"} for x in s["features"].values()), str(s["features"]))
check("C8 none is known before it was read", {k: x["status"] for k, x in s["features"].items()} == dict({k: "unread" for k in ALL}, clock="absent", audio="absent"), str(s["features"]))
panel.config_read(list(cfg.ORDER))
parts = {k: standing(k)["status"] for k in cfg.ORDER}
check("C8 read: they show what the keyboard holds", set(parts.values()) == {"saved"}, str(parts))
KEYS = {"41": {"type": "media", "code": 0xE9}, "42": {"type": "disabled"}}
EFFECT = {"effect": 7, "color": "#1020f0", "multicolour": False, "brightness": 2, "speed": 4, "direction": 3}
MACRO = [{"name": "ok", "steps": [{"t": "down", "code": 18}, {"t": "delay", "ms": 30}, {"t": "up", "code": 18}]}]
n = len(kb.sent)
got = {"keys": draft("keys", {"actions": KEYS})["changes"], "fnkeys": draft("fnkeys", {"actions": {"6": KEYS["42"]}})["changes"],
       "colours": draft("colours", {"colours": {"41": "#ff0000", "42": "#000000"}, "brightness": 3})["changes"],
       "macros": draft("macros", {"macros": MACRO})["changes"], "lighting": draft("lighting", EFFECT)["pending"]}
check("C8 changes are counted: keys, colours (black was asked for: it counts), macros", got == {"keys": 2, "fnkeys": 1, "colours": 2, "macros": 1, "lighting": True}, str(got))
check("C8 the whole list of what is waiting, for one mark on the page", set(c.status()["pending"]) == {"keys", "fnkeys", "colours", "macros", "lighting"} and len(kb.sent) == n)
s = draft("macros", {"macros": MACRO * 101})
check("C8 more macros than the keyboard can hold: known before anything is sent", (s["status"], s["pending"], s["changes"], s["error"]) == ("pending", True, None, "too_long"), str(s))
draft("macros", None)
panel.config_write("keys", {"actions": KEYS})
check("C8 sent: not waiting any more, the others still are", standing("keys")["status"] == "saved" and set(c.status()["pending"]) == {"fnkeys", "colours", "lighting"})
draft("keys", {"actions": dict(KEYS, **{"43": {"type": "disabled"}})})
usb.plug(kb)
s = c.status()["features"]
check("C8 the keyboard was switched off and on: changes stay, what it held must be read again", s["keys"]["pending"] and s["keys"]["changes"] is None
      and s["macros"]["status"] == "unread" and s["keys"]["rev"] != standing("macros")["rev"] is not None, str(s["keys"]))
panel.board.read(["keys"], keep=True)
check("C8 read again: one key is waiting", standing("keys")["changes"] == 1)
kb.on_read = lambda: draft("keys", {"actions": {"50": {"type": "disabled"}}})        # the user is quick
kb.get_feature, plain = (lambda: (kb.on_read and (kb.on_read(), setattr(kb, "on_read", None)), plain())[1]), kb.get_feature
panel.board.read(["keys"])
check("C8 a change made while the keyboard was being read is not lost", standing("keys")["pending"] and panel.board.wanted("keys")["actions"].keys() == {"50"},
      str(panel.board.wanted("keys")))
bad = [draft("keys", [1]), draft("keys", "x"), c.req("POST", "/api/features/nothing/draft", {"data": {}})[0], c.req("POST", "/api/features/keys/dance", {})[0]]
check("C8 nonsense is refused", bad == ["bad_request", "bad_request", 404, 404], str(bad))

stream = gif.build_stream([(bytes(gif.FRAME_SIZE), 100)] * 2)
path = os.path.join(tempfile.mkdtemp(prefix="gk600_core_"), "a.png")
from PIL import Image  # noqa: E402
Image.new("RGB", (160, 96), (200, 40, 40)).save(path)
with open(path, "rb") as f:
    one = panel.add_file("gif", "a.png", f.read())
before = standing("gif")
panel.start_job("gif", one["id"])
until(lambda: not panel.job.active)
after = standing("gif")
check("C8 a file chosen is waiting until it is written", (before["status"], after["status"]) == ("pending", "saved"), "%s %s %s" % (before, after, panel.job.detail))
kb = NoEnd()
kb.refuses, kb.at_the_end = "GIF", lambda: None
usb.plug(kb)
c.status()
panel.start_job("gif", one["id"])
until(lambda: not panel.job.active)
after = standing("gif")
check("C8 the same one written again, and it goes wrong: it is waiting again", (after["status"], after["pending"], after["error"]) == ("failed", True, "write_failed"), str(after))
usb.plug(fake.FakeKeyboard())
settings = panel.features["settings"]
settings.needs = {"blocks", "fw.clock"}
check("C8 a keyboard that cannot do what a feature needs: absent", standing("settings")["status"] == "absent")
settings.needs = {"blocks"}
check("C8 the keyboard's own locks: none here", {x["locked"] for x in c.status()["features"].values()} == {None})
sk80 = fake.FakeKeyboard(vid=0x05AC, pid=0x024F)
usb.plug(sk80)
locks = {k: x["locked"] for k, x in c.status()["features"].items()}
check("C8 a keyboard with artwork of its own: what writes its screen is locked, and says how", locks == dict(
    {k: None for k in ALL}, theme="replace", home="replace", boot="replace"), str(locks))
usb.plug(fake.FakeKeyboard(vid=0x1234, pid=0x5678))
was = {k: x["rev"] for k, x in c.status()["features"].items()}
locks = {k: x["locked"] for k, x in c.status()["features"].items()}
check("C8 an untested one: everything is", locks == dict({k: "risk" for k in ALL}, theme="replace", home="replace", boot="replace", clock=None, audio=None), str(locks))

panel.accept_risk("REPLACE", c.status()["keyboard"]["key"])
now = c.status()["features"]
check("C8 the user accepts: open, and `rev` tells the page to look again", {x["locked"] for x in now.values()} == {None}
      and all(now[k]["rev"] != was[k] for k in ALL - {"clock", "audio"}), str(now["theme"]))

# ---------------------------------------------------------------- C9 what the panel remembers belongs to one keyboard
A, B = fake.FakeKeyboard(version=0x0120), fake.FakeKeyboard(version=0x0104)
usb.plug(A)
c.status()
panel.start_job("theme", panel.prepare_theme("neon", "fr", with_gif=False, boot=False)["id"])
until(lambda: not panel.job.active, 20)
first = c.status()["theme"]
usb.plug(B)
updated = c.status()["theme"]
panel.start_job("theme", panel.prepare_theme("sakura", "en", with_gif=False, boot=False)["id"])
until(lambda: not panel.job.active, 20)
second = c.status()["theme"]
usb.plug(A)
back = c.status()["theme"]
check("C9 two keyboards, two themes: each one gets its own back", (first["id"], second["id"], back["id"]) == ("neon", "sakura", "neon"), str((first, second, back)))
check("C9 the same model with another firmware starts from there: it was probably just updated", updated["id"] == "neon", str(updated))
usb.plug(sk80)
check("C9 another model starts from nothing", c.status()["theme"] is None and not c.status()["home"]["active"])
usb.plug(A)
c.status()
panel.state.save()
data = json.load(open(panel.state.path, encoding="utf-8"))
check("C9 the file still reads as an older panel expects: the keyboard used last at the top", data["theme"]["id"] == "neon"
      and data["keyboard"] == P.device_key(A.info) and set(data["keyboards"]) == {P.device_key(B.info), P.device_key(sk80.info), "1234:5678:0120"},
      str(list(data.get("keyboards", {}))))
server.shutdown()
panel.close()
folder = tempfile.mkdtemp(prefix="gk600_store_")
with open(os.path.join(folder, "state.json"), "w", encoding="utf-8") as f:
    json.dump({"theme": {"id": "neon", "active": True}, "home": {"name": "h", "active": True}, "seen_release": "v1.1.3", "update": {"enabled": False}}, f)
with open(os.path.join(folder, core.store.PICTURE), "wb") as f:
    f.write(b"A" * 20)
store = core.Store(folder)
store.use("0DB0:EA47:0120")
kept = store.theme() and store.home_picture(20) == b"A" * 20
store.use("0DB0:54EB:0117")
other = (store.theme(), store.home_picture(20), store.data["update"], store.data["seen_release"])
store.data["home"] = {"name": "f", "active": True}
with open(store.file(core.store.PICTURE), "wb") as f:
    f.write(b"B" * 20)
store.use("0DB0:EA47:0120")
again = store.home_picture(20)
store = core.Store(folder)
store.use("0DB0:54EB:0117")
check("C9 a file of an older version: for the keyboard on the cable; its home picture follows it", kept and other == (None, None, {"enabled": False}, "v1.1.3")
      and again == b"A" * 20 and store.home_picture(20) == b"B" * 20, str((kept, other, again)))
with open(os.path.join(folder, "state.json"), "w", encoding="utf-8") as f:
    f.write("[1, 2")
check("C9 a damaged file: an empty state, no crash", core.Store(folder).data == {})

# ---------------------------------------------------------------- C10 one image out of several layers
M = hw.memmap
backup = bytes(range(256)) * (M.GIF.start // 256)
L = core.Layer


def assembled(*layers, ref=backup):
    return core.assemble(ref, layers)


home, clock = b"\x11" * M.HOME.size, b"\x22" * 5000
one = assembled(L("home", home))
check("C10 one layer: the backup up to the end of its last page, with the layer in its place", len(one) == 0x180000 and one[M.HOME.start:M.HOME.end] == home
      and one[:M.HOME.start] == backup[:M.HOME.start] and one[M.HOME.end:] == backup[M.HOME.end:0x180000])
check("C10 the order in which they come does not matter", assembled(L("clock", clock), L("home", home)) == assembled(L("home", home), L("clock", clock))
      and len(assembled(L("clock", clock), L("home", home))) == M.CLOCK.start + 8192)
check("C10 an empty layer puts the backup back over what was there, one page of it", assembled(L("home", home), L("clock", None)) ==
      one + backup[0x180000:M.CLOCK.start + 4096])
boot = b"\x33" * 8192
check("C10 without a backup of the boot animation, one can still be written", len(assembled(L("boot", boot), ref=backup[:M.BOOT.start])) == M.BOOT.start + 8192)
bad = [raises(assembled, *ls, **kw) for ls, kw in (((L("home", home), L("home", home)), {}), ((L("home", home + b"x"),), {}), ((L("attic", b"x"),), {}),
       ((L("gif", b"x"),), {}), ((), {}), ((L("clock", clock),), {"ref": backup[:0x100000]}), ((L("home", b""),), {}))]
check("C10 two layers in one place, too large, elsewhere, over the GIF, none, no backup, empty: refused",
      bad == ["check_failed", "check_failed", "bad_request", "bad_request", "check_failed", "no_reference", "check_failed"], str(bad))
stack = [L("clock", None, "nobody"), L("home", home, {"from": "file"}), L("menus", b"\x44" * M.MENUS.size, "theme")]
check("C10 where each region of a write comes from; the backup, where no layer gives anything; nothing is said of what it does not go over",
      core.origins(assembled(*stack), stack) == {"menus": "theme", "home": {"from": "file"}, "free": core.BACKUP, "clock": core.BACKUP}
      and core.origins(one, [L("home", home)]) == {"menus": core.BACKUP, "home": None, "free": core.BACKUP}, str(core.origins(assembled(*stack), stack)))
check("C10 who gives a layer changes nothing to the bytes", assembled(L("home", home, "me")) == one)


memory, tones = bytearray(M.BOOT.start), {}
for n, (at, w, h) in enumerate([(0, 160, 96), (M.HOME.start, 160, 65), (M.EFFECTS, 160, 96)] + [(at, i.w, i.h) for i in M.ICONS.values() for at in i.at]):
    dot = (0x0841 * n + 0x1111).to_bytes(2, "little")
    memory[at:at + w * h * 2] = dot * (w * h)
    tones[at] = core.pictures.image(dot, 1, 1).getpixel((0, 0))
home_screen, i = core.picture(bytes(memory), "home"), M.ICONS
where = {(5, 5): M.HOME.start, (80, 64): M.HOME.start, (5, 65): 0, (159, 95): 0, (131, 10): i["charge"].at[0], (155, 22): i["charge"].at[0], (156, 22): M.HOME.start, (26, 71): i["usb"].at[1],
         (89, 90): i["usb"].at[1], (4, 71): i["WIN"].at[0], (92, 71): i["lock"].at[0], (113, 90): i["A"].at[0], (155, 90): i["1"].at[0]}
bad = {p: (home_screen.getpixel(p), tones[a]) for p, a in where.items() if home_screen.getpixel(p) != tones[a]}
check("C10 the home screen, drawn the way the firmware does: the background, the picture over it, the icons of a keyboard on its cable over both", len(set(tones.values())) == len(tones)
      and home_screen.size == (160, 96) and not bad, str(bad))
check("C10 a page of the menus; and nothing, when the bytes do not go that far", core.picture(bytes(memory), "menus").getpixel((80, 48)) == tones[M.EFFECTS]
      and [core.picture(bytes(memory[:end]), v) for end, v in ((M.EFFECTS, "menus"), (M.HOME.start, "home"), (M.BOOT.start, "boot"))] == [None] * 3)

# ---------------------------------------------------------------- C11 the example of the README
text = open(os.path.join(REPO, "gk600", "core", "README.md"), encoding="utf-8").read()
example = re.search(r"```python\n(.*?)```", text, re.S).group(1)
kb, said = fake.FakeKeyboard(), []
cable = fake.FakeUsb(kb)
real_backend, hw.UsbBackend = hw.UsbBackend, lambda: cable
try:
    exec(example, {"print": lambda *a: said.append(" ".join(map(str, a)))})
finally:
    hw.UsbBackend = real_backend
check("C11 the example of the README does what it says", kb.blocks["settings"][6] == 3 and any("'status': 'pending', 'pending': True, 'changes': 1" in x for x in said)
      and not kb.faults, str(said[-3:]))

# ---------------------------------------------------------------- C12 a feature is a folder, and nothing else
copy = tempfile.mkdtemp(prefix="gk600_demo_")
skip = shutil.ignore_patterns("__pycache__", "*.log", "state", "runtime", "*.bin", "source")
for folder in ("gk600", "panneau", "restauration"):
    shutil.copytree(os.path.join(REPO, folder), os.path.join(copy, folder), ignore=skip)
for demo in ("gamemode", "badge"):
    shutil.copytree(os.path.join(DEMO, demo), os.path.join(copy, "gk600", "features", demo))
script = r'''
import json, os, sys, time
sys.path.insert(0, os.path.join(sys.argv[1], "panneau", "tests"))
import fake_keyboard as fake
import gk600_config as cfg
from gk600 import hw
out = {}
kb = fake.FakeKeyboard(settings=cfg.build_settings({"sleep": 3}))
usb, panel, server = fake.new_panel(kb)
out["errors"] = panel.features.errors
out["found"] = [f.id for f in panel.features.folders()]
panel.status()
board = panel.board
board.read(["gamemode"])
out["read"] = board.full("gamemode")["data"]
board.draft("gamemode", {"on": True, "response": 3})
out["waiting"] = board.state("gamemode")["changes"], panel.status()["pending"]
board.send("gamemode")
out["block"] = kb.blocks["settings"][:9].hex()
out["both"] = board.full("settings")["held"]                        # two features on the same block: both see it
board.draft("badge", {"on": True, "colour": "blue"})
out["layer"] = board.state("badge")["changes"]


def write():
    got = panel.prepare_theme("neon", "fr", with_gif=False, boot=False, layers=panel.wanted_layers())
    panel.start_job("theme", got["id"])
    while panel.job.active:
        time.sleep(0.01)
    free = hw.memmap.REGIONS["free"].start
    return panel.job.state, len(got["layers"]), kb.flash[free:free + 8].hex(), board.state("badge")["status"], board.wanted("badge")["on"]


out["written"] = write()
board.draft("badge", {"on": False, "colour": "blue"})
out["off"] = board.state("badge")["changes"]
out["removed"] = write()
out["faults"] = kb.faults
print(json.dumps(out))
server.shutdown()
panel.close()
'''
r = subprocess.run([sys.executable, "-I", "-c", script, copy], capture_output=True, text=True, timeout=300)
got = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"stderr": r.stderr[-1500:]}
check("C12 two folders dropped in gk600/features of a copy: found, nothing else was changed", got.get("errors") == {}
      and got.get("found") == ["gamemode", "settings", "keys", "fnkeys", "colours", "lighting", "macros", "gif", "theme", "home", "boot", "clock", "audio", "badge"], str(got)[:1500])
check("C12 a block feature: read, changed, counted, sent, the other bytes kept", got.get("read") == {"on": False, "response": 2}
      and got.get("waiting") == [2, ["gamemode"]] and got.get("block") == "000101010100030003", str(got)[:1500])
check("C12 another feature on the same block sees it at once", (got.get("both") or {}).get("no_win") is True and got["both"]["sleep"] == 3, str(got.get("both")))
check("C12 a layer feature: waiting, then written with the theme, in the same 04 38", got.get("layer") == 1
      and got.get("written") == ["done", 1, b"BADG\x1f\x00\x1f\x00".hex(), "saved", True], str(got)[:1500])
backup = fake.REFERENCE[hw.memmap.REGIONS["free"].start:][:8].hex()
check("C12 taken away with the next one", got.get("off") == 1 and got.get("removed") == ["done", 0, backup, "saved", False] and got.get("faults") == [], str(got)[:1500])

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
