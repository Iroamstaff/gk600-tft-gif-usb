#!/usr/bin/env python3
"""
test_profiles.py - the profiles (gk600/app/profiles.py) and the automatic backup: what the bytes of a block mean in a file, what is refused before
anything is written, the list and what it says of the keyboard without a word to it, their way to the keyboard, block after block, and what is
left when one of them fails. Through the panel's own server, as both interfaces use it. What they show is in ui_test_profiles.py, for the older
one, and ui_test_profiles4.py. On a fake keyboard (fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_profiles.py
"""

import http.client
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
from gk600.app import profiles as F  # noqa: E402
from gk600.core import keymap  # noqa: E402
from gk600.features.colours import feature as colours  # noqa: E402
from gk600.features.lighting import feature as lighting  # noqa: E402
from gk600.features.macros import feature as macros  # noqa: E402
from gk600.features.settings import feature as settings  # noqa: E402
from gk600.hw import blocks  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. deaf: the blocks it cannot give back."""
    refuses, deaf = None, ()

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if fake.READ[p[1]].name in self.deaf else super()._read(p, n, r)


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, token=True):
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=None if body is None else json.dumps(body).encode(),
                  headers=dict({"Host": "127.0.0.1:%d" % self.port, "Content-Type": "application/json"}, **({"X-Token": self.token} if token else {})))
        r = k.getresponse()
        got = r.read()
        k.close()
        return r.status, json.loads(got)

    def ask(self, verb, **body):
        """What the panel answers, or the code of its refusal."""
        status, got = self.req("POST", "/api/profiles/" + verb, body)
        return got if status == 200 else got["error"]

    def list(self):
        return self.req("GET", "/api/profiles")[1]["profiles"]

    def get(self, pid):
        return next((p for p in self.list() if p["id"] == pid), None)

    def read(self, *names, keep=True):
        for name in names:
            self.req("POST", "/api/features/%s/read" % name, {"keep": keep})

    def draft(self, name, data):
        return self.req("POST", "/api/features/%s/draft" % name, {"data": data})[1]["state"]

    def state(self, name):
        return self.req("GET", "/api/features/" + name)[1]["state"]


def tap(code, ms=20):
    return [{"t": "down", "code": code}, {"t": "delay", "ms": ms}, {"t": "up", "code": code}, {"t": "delay", "ms": 10}]


def files(panel):
    return sorted(os.listdir(panel.shelf.folder)) if os.path.isdir(panel.shelf.folder) else []


def put(panel, name, content):
    """A file that somebody else wrote there."""
    os.makedirs(panel.shelf.folder, exist_ok=True)
    with open(os.path.join(panel.shelf.folder, name), "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content))


def written(kb, since):
    return [s for s in kb.sent[since:] if s[3:5] in ("11", "13", "15", "17", "23", "27")]


KEYS, FNS = {"6": {"type": "key", "mods": 10, "code": 22}, "9": {"type": "macro", "index": 0, "mode": 1, "count": 3}}, {"7": {"type": "media", "code": 0xE2}}
MACROS = [{"name": "Coller", "steps": tap(25)}, None, {"name": "Copier", "steps": tap(6)}]
COLOURS = {"colours": {"39": "#ff8547", "40": "#000000"}, "brightness": 4}
EFFECT = {"effect": 7, "color": "#1020f0", "multicolour": False, "brightness": 2, "speed": 4, "direction": 3}
SETTINGS = {"no_win": True, "no_alt_f4": False, "no_alt_tab": False, "fn_toggle": False, "sleep": 3, "debounce": 1}
WHOLE = {"format": "gk600-profile", "version": 1, "name": "Jeu du soir", "macros": MACROS, "keys": KEYS, "fnkeys": FNS, "colours": COLOURS, "lighting": EFFECT, "settings": SETTINGS}
HEAD = {k: WHOLE[k] for k in ("format", "version", "name")}

# ---------------------------------------------------------------- P1 the words of a file
raw = {"keys": keymap.pack({6: KEYS["6"]}), "fnkeys": bytes(576), "colours": colours.pack(COLOURS["colours"]), "lighting": lighting.build(EFFECT), "macros": macros.pack(MACROS), "settings": settings.build(SETTINGS)}
said = {block: F.words(block, data) for block, data in raw.items()}
check("P1 a block, the way a file says it: the actions, the colours and the macros without any wrapping, the other two as they are", said == {"keys": {"6": KEYS["6"]}, "fnkeys": {}, "colours": COLOURS["colours"], "lighting": EFFECT,
      "macros": [{"name": "Macro 1", "steps": MACROS[0]["steps"]}, None, {"name": "Macro 3", "steps": MACROS[2]["steps"]}], "settings": SETTINGS}, str(said))
check("P1 a block that never got anything, or that is damaged: nothing, and no error", [F.words("colours", b"\xff" * 576), F.words("lighting", bytes(64)), F.words("lighting", b"\xff" * 64), F.words("settings", b"\xff" * 64), F.words("macros", b"\xff" * 512), F.words("macros", bytes(512))]
      == [{}, {"effect": None}, {"effect": None}, None, [], []])
check("P1 the mode that shows the colours, and an effect that is off", [F.words("lighting", lighting.build(s)) for s in ({"effect": "custom", "brightness": 4}, {"effect": 0})]
      == [{"effect": "custom", "brightness": 4}, {"effect": 0, "color": "#000000", "multicolour": False, "brightness": 5, "speed": 3, "direction": 0}])
check("P1 the older scripts say the same, and nothing for a block that cannot be read", all(cfg.parse(block, data) == said[block] for block, data in raw.items()) and cfg.parse("keys", None) is None)

# ---------------------------------------------------------------- P2 kept on this PC
kb = Keyboard()
usb, panel, server = fake.new_panel(kb)
c = Client(server)
panel.status()
now = time.strftime("%Y-%m-%d")
check("P2 nothing was ever kept, there is not even a folder: an empty list, and nobody to ask for", not os.path.isdir(panel.shelf.folder) and c.list() == [] and c.ask("get", id="nobody") == "bad_request")
one, two = c.ask("save", profile=WHOLE)["id"], c.ask("save", profile=WHOLE)["id"]
got = c.ask("get", id=one)["profile"]
check("P2 each time another file, even with the same name", one != two and files(panel) == sorted([one + ".json", two + ".json"]) and re.fullmatch(r"jeu-du-soir-[0-9a-f]{6}", one), "%s %s" % (one, files(panel)))
check("P2 everything is in it, as it was given, with the day it was kept", {k: v for k, v in got.items() if k != "saved"} == WHOLE and re.fullmatch(now + r" \d\d:\d\d", got["saved"]), str(got)[:300])
said = c.get(one)
check("P2 the list says its name, its day and its blocks, in the order they are written", said == {"id": one, "name": "Jeu du soir", "saved": got["saved"], "backup": False, "parts": list(blocks.ORDER), "holds": dict.fromkeys(blocks.ORDER)}, str(said))
named = [c.ask("get", id=c.ask("save", profile=dict(WHOLE, name=n))["id"])["profile"]["name"] for n in ("x" * 80, "  Bureau \n", "", None, 5, "Été · 100 %", "Soir \ud83d")]
check("P2 a name of 60 letters at most, and one for a profile that has none", named == ["x" * 60, "Bureau", "Profil", "Profil", "5", "Été · 100 %", "Soir"], str(named))
odd = c.ask("save", profile=dict(HEAD, backup=True, raw={"keys": "00"}, theirs=[1, 2], saved="2020-01-01 00:00", keys={}))["id"]
got = c.ask("get", id=odd)["profile"]
check("P2 a backup that comes from somewhere else is the user's own profile: it is not one of the panel's any more; the rest stays in it", "backup" not in got and not c.get(odd)["backup"] and got["raw"] == {"keys": "00"} and got["theirs"] == [1, 2] and got["saved"][:10] == now, str(got))
bare = c.ask("save", profile={"format": "gk600-profile", "settings": SETTINGS})["id"]
check("P2 written by hand without a version: it is format 1, and the file says so", c.ask("get", id=bare)["profile"]["version"] == 1)
replace, tries = os.replace, []


def looked_at(times):
    """Windows: somebody else has the file open, for a moment."""
    def call(a, b):
        tries.append(b)
        if len(tries) <= times:
            raise PermissionError(13, "in use")
        replace(a, b)
    tries.clear()
    os.replace = call


looked_at(2)
twice = c.ask("save", profile=WHOLE)
looked_at(9)
never = c.ask("save", profile=WHOLE)
os.replace = replace
for f in files(panel):
    if f.endswith(".tmp"):
        os.remove(os.path.join(panel.shelf.folder, f))
check("P2 a file that an antivirus looks at for a moment is written all the same; one that cannot be written is said not to be", twice["ok"] and c.get(twice["id"]) and never == "internal", "%s %s" % (twice, never))
check("P2 nothing was said to the keyboard", not kb.sent)

# ---------------------------------------------------------------- P3 refused
n = files(panel)
bad = {"nothing": None, "a list": [], "another file": {"name": "theme"}, "another format": dict(WHOLE, format="gk600-theme"), "a later version": dict(WHOLE, version=2), "no block at all": HEAD,
       "nothing but a blank table of colours": dict(HEAD, colours={"colours": {}, "brightness": 5}), "a key that does not exist": dict(WHOLE, keys={"57": {"type": "key", "code": 0x99}}), "the Fn key": dict(WHOLE, fnkeys={"96": {"type": "disabled"}}),
       "a colour": dict(WHOLE, colours={"colours": {"39": "red"}}), "colours without a table": dict(WHOLE, colours=[1]), "an effect": dict(WHOLE, lighting={"effect": 99}), "a step": dict(WHOLE, macros=[{"steps": [{"t": "jump"}]}]),
       "macros by name": dict(WHOLE, macros={"a": 1}), "settings": dict(WHOLE, settings=[1]), "a sleep time": dict(WHOLE, settings={"sleep": 9})}
said = {what: (c.ask("save", profile=p), c.ask("apply", profile=p)) for what, p in bad.items() if p is not None}
check("P3 not a profile, not this format, without a block, or with one that makes no sense: neither kept nor sent", all(codes == ("bad_request", "bad_request") for codes in said.values()), str({k: v for k, v in said.items() if v != ("bad_request",) * 2}))
check("P3 nothing given at all", c.ask("save") == c.ask("apply") == c.ask("get") == c.ask("delete") == "bad_request")
many = [dict(WHOLE, macros=[{"steps": tap(4)}] * 101), dict(WHOLE, macros=[{"steps": tap(4) * 200}])]
check("P3 more macros than there are slots, or than there is room: said as such", {(c.ask("save", profile=p), c.ask("apply", profile=p)) for p in many} == {("too_long", "too_long")})
check("P3 and no file, and not a word to the keyboard", files(panel) == n and not kb.sent, "%s %s" % (files(panel), kb.sent))
out = [c.ask(verb, id=pid) for verb in ("get", "delete", "apply") for pid in ("../state", "..\\state", "", "x" * 81, "nobody", one + ".json", 5, None)]
check("P3 an id never leads out of the folder", set(out) == {"bad_request"}, str(out))
check("P3 the key of the session is asked for", {c.req("GET", "/api/profiles", token=False)[0]} | {c.req("POST", "/api/profiles/" + v, {"id": one}, token=False)[0] for v in ("get", "save", "delete", "apply")} == {403} and one + ".json" in files(panel))

# ---------------------------------------------------------------- P4 the list
for f in files(panel):
    c.ask("delete", id=f[:-5])
check("P4 deleted: the files are gone, and there is nothing to delete twice", not files(panel) and not c.list() and c.ask("delete", id=one) == "bad_request")
check("P4 the log says what was kept, and what was deleted", any("profile saved: Jeu du soir" in x for x in panel.lines) and any("profile deleted: " + one in x for x in panel.lines), str(panel.lines[-4:]))
for name, saved in (("a", "2026-12-20 14:05"), ("b", "2026-12-24 18:36"), ("c", "2026-12-23 09:12"), ("d", "2026-12-24 18:36")):
    put(panel, name + ".json", dict(HEAD, name=name.upper(), saved=saved, keys={}))
    os.utime(os.path.join(panel.shelf.folder, name + ".json"), (10 ** 9 + ord(name), 10 ** 9 + ord(name)))
for name, content in (("none.json", dict(HEAD, name="", keys={})), ("number.json", dict(HEAD, name=7, saved=2026, settings=SETTINGS)), ("cut.json", '{"format": "gk600-pro'), ("list.json", "[]"), ("theme.json", {"name": "x"}), ("next.json", dict(WHOLE, version=2)), ("notes.txt", "x"), ("e.json.tmp", dict(HEAD, name="E", keys={}))):
    put(panel, name, content)
said = c.list()
check("P4 the newest first; within the same minute, the last one that was written", [p["id"] for p in said if p["id"] in "abcd"] == ["d", "b", "c", "a"], str([p["id"] for p in said]))
check("P4 a file that is damaged, that is not a profile of this panel or that was never finished does not hide the others", {p["id"] for p in said} == {"a", "b", "c", "d", "none", "number"} and c.ask("get", id="list") == c.ask("get", id="next") == c.ask("apply", id="cut") == "bad_request")
check("P4 without a name, its file gives it one", [(p["name"], p["saved"]) for p in said if p["id"] in ("none", "number")] == [("7", "2026"), ("none", "")], str(said))
seen, real = [], panel.shelf._read
panel.shelf._read = lambda path: (seen.append(os.path.basename(path)), real(path))[1]
c.list()
again = [f for f in seen if f[:-5] in {p["id"] for p in said}]
put(panel, "a.json", dict(HEAD, name="Autre", saved="2026-12-20 14:05", settings=SETTINGS))
changed = c.get("a")
check("P4 a file is read once, and once more when it has changed", not again and "a.json" in seen and changed["name"] == "Autre" and changed["parts"] == ["settings"], "%s %s" % (again, changed))
panel.shelf._read = real
put(panel, "gk600-Jeu du soir (1).json", dict(HEAD, keys=KEYS))
pid = "gk600-Jeu du soir (1)"
check("P4 a file that the user copied there himself can be used too, whatever its name", c.get(pid)["parts"] == ["keys"] and c.ask("get", id=pid)["profile"]["keys"] == KEYS and c.ask("delete", id=pid)["ok"] and not c.get(pid))
check("P4 what can be in a profile, in the order it is written", c.req("GET", "/api/profiles")[1]["blocks"] == ["macros", "keys", "fnkeys", "colours", "lighting", "settings"])
for f in files(panel):
    os.remove(os.path.join(panel.shelf.folder, f))

# ---------------------------------------------------------------- P5 what the keyboard has of them
kb.blocks.update(keys=keymap.pack(KEYS), macros=macros.pack(MACROS), settings=settings.build(SETTINGS)[:20] + b"\xb2" + settings.build(SETTINGS)[21:])
ids = {"whole": c.ask("save", profile=WHOLE)["id"], "effect": c.ask("save", profile=dict(HEAD, colours=COLOURS, lighting=EFFECT))["id"], "shown": c.ask("save", profile=dict(HEAD, colours=COLOURS))["id"], "other": c.ask("save", profile=dict(HEAD, macros=MACROS[:1], keys={}))["id"]}


def holds(name):
    return c.get(ids[name])["holds"]


n = len(kb.sent)
check("P5 nobody has read this keyboard yet: nobody knows", set(holds("whole").values()) == {None} and len(kb.sent) == n)
c.read("keys")
check("P5 one block is known: it is said for that one", holds("whole") == dict(dict.fromkeys(blocks.ORDER), keys=True) and holds("other") == {"macros": None, "keys": False}, str(holds("whole")))
c.read(*blocks.ORDER)
n = len(kb.sent)
check("P5 every block, one by one. The names of the macros do not count, nor what the panel does not know in the settings", holds("whole") == {"macros": True, "keys": True, "fnkeys": False, "colours": False, "lighting": False, "settings": True}, str(holds("whole")))
check("P5 the list says it without a word to the keyboard", len(kb.sent) == n)
put(panel, "partly.json", dict(HEAD, macros=MACROS, keys={"57": {"type": "key", "code": 0x99}}, settings=SETTINGS))
said = c.get("partly")
check("P5 one block of a file makes no sense: nobody knows for that one, and the others are still compared", said["parts"] == ["macros", "keys", "settings"] and said["holds"] == {"macros": True, "keys": None, "settings": True}, str(said))
os.remove(os.path.join(panel.shelf.folder, "partly.json"))
c.ask("apply", profile=dict(HEAD, colours=COLOURS))
check("P5 colours alone are there when they are shown, with their brightness", holds("shown") == {"colours": True} and holds("effect") == {"colours": True, "lighting": False}, "%s %s" % (holds("shown"), holds("effect")))
c.ask("apply", profile=dict(HEAD, lighting=EFFECT))
check("P5 with an effect after them, they only have to be in the keyboard", holds("effect") == {"colours": True, "lighting": True} and holds("shown") == {"colours": False}, "%s %s" % (holds("shown"), holds("effect")))
kb.refuses = "keys"
c.ask("apply", profile=dict(HEAD, keys={}))
check("P5 after a write that was not confirmed, nobody knows any more, until it is read again", holds("whole")["keys"] is None and (c.read("keys"), holds("whole")["keys"])[1] in (True, False), str(holds("whole")))
usb.plug()
panel.status()
gone = holds("whole")
other = Keyboard(vid=0x0DB0, pid=0xEA47, version=0x0122)
usb.plug(other)
panel.status()
check("P5 the keyboard leaves, another one comes: nothing is known of it", set(gone.values()) == set(holds("whole").values()) == {None}, "%s %s" % (gone, holds("whole")))
server.shutdown()
panel.close()

# ---------------------------------------------------------------- P6 to the keyboard
kb = Keyboard(settings=settings.build({"sleep": 1})[:20] + b"\xb2" + settings.build({"sleep": 1})[21:])
usb, panel, server = fake.new_panel(kb)
c = Client(server)
plug = panel.status()["keyboard"]["plug"]
pid = c.ask("save", profile=WHOLE)["id"]
c.read(*blocks.ORDER)
c.draft("keys", {"actions": {"8": {"type": "disabled"}}})
c.draft("settings", dict(SETTINGS, sleep=0))
n = len(kb.sent)
got = c.ask("apply", id=pid, plug=plug)
check("P6 in the order of MSI's software, each block once, and its mode after the colours", got == {"ok": True, "parts": list(blocks.ORDER)} and [s[:5] for s in written(kb, n)] == ["04 15", "04 11", "04 27", "04 23", "04 13", "04 13", "04 17"], "%s %s" % (got, written(kb, n)))
check("P6 the keyboard has all of it, and its own byte that nobody knows", [F.words(b, kb.blocks[b]) for b in ("keys", "fnkeys", "colours", "lighting", "settings")] == [KEYS, FNS, COLOURS["colours"], EFFECT, SETTINGS] and kb.blocks["settings"][20] == 0xB2
      and [m and m["steps"] for m in F.words("macros", kb.blocks["macros"])] == [m and m["steps"] for m in MACROS], str({b: F.words(b, kb.blocks[b]) for b in blocks.ORDER})[:400])
check("P6 the log says which profile it was, and its blocks", any("profile applied: Jeu du soir (%s)" % ", ".join(blocks.ORDER) in x for x in panel.lines), str(panel.lines[-2:]))
check("P6 what waited in these blocks does not any more, and the list says that the keyboard has it", not panel.status()["pending"] and set(c.get(pid)["holds"].values()) == {True}, "%s %s" % (panel.status()["pending"], c.get(pid)["holds"]))
check("P6 the names of its macros are known on this PC", [m and m["name"] for m in c.state("macros")["data"]["macros"]] == ["Coller", None, "Copier"])

c.draft("lighting", dict(EFFECT, speed=1))
c.draft("fnkeys", {"actions": {}})
c.ask("apply", profile=dict(HEAD, colours=COLOURS))
check("P6 the blocks that are not in it stay as they are, and so does what waits there; only an effect that waited is over once the colours are shown", panel.status()["pending"] == ["fnkeys"] and F.words("fnkeys", kb.blocks["fnkeys"]) == FNS and F.words("lighting", kb.blocks["lighting"]) == {"effect": "custom", "brightness": 4}, str(panel.status()["pending"]))
c.draft("fnkeys", None)

# ---- one of them fails
kb.refuses, before = "colours", dict(kb.blocks)
new = dict(WHOLE, macros=MACROS[:1], keys={}, fnkeys={}, colours={"colours": {"5": "#00ff00"}, "brightness": 1}, settings=dict(SETTINGS, sleep=1))
c.ask("save", profile=new)
pid2 = next(p["id"] for p in c.list() if p["holds"] != {b: True for b in blocks.ORDER})
c.draft("settings", dict(SETTINGS, debounce=5))
c.draft("colours", {"colours": {"6": "#0000ff"}, "brightness": 2})
n = len(kb.sent)
got = c.ask("apply", id=pid2, plug=plug)
held = c.get(pid2)["holds"]
check("P7 the fourth one is not confirmed: the ones after it are not sent", got in ("check_failed", "write_failed") and [s[:5] for s in written(kb, n)][:4] == ["04 15", "04 11", "04 27", "04 23"] and "04 17" not in {s[:5] for s in written(kb, n)} and kb.blocks["settings"] == before["settings"], "%s %s" % (got, written(kb, n)))
check("P7 the first three are there, the one that failed is in doubt, the last ones are not what is in the profile", held == {"macros": True, "keys": True, "fnkeys": True, "colours": None, "lighting": False, "settings": False}, str(held))
check("P7 what waited in them still does, and the error is said there", set(panel.status()["pending"]) == {"colours", "settings"} and c.state("colours")["error"] == got, str((panel.status()["pending"], c.state("colours")["error"])))
c.read(*blocks.ORDER)
held = c.get(pid2)["holds"]
check("P7 read again, with what waits: now it is known, block by block, and nothing was lost", held["colours"] is False and [held[b] for b in ("macros", "keys", "fnkeys")] == [True] * 3 and set(panel.status()["pending"]) == {"colours", "settings"} and c.state("settings")["data"]["debounce"] == 5, str(held))
check("P7 once more: all of it is there", c.ask("apply", id=pid2, plug=plug)["parts"] == list(blocks.ORDER) and set(c.get(pid2)["holds"].values()) == {True} and not panel.status()["pending"])

# ---- another keyboard
other = Keyboard()
usb.plug(other)
got = c.ask("apply", id=pid, plug=plug)
check("P8 the keyboard was changed since the user agreed: refused, and the new one gets nothing", got == "risk_changed" and not written(other, 0), "%s %s" % (got, other.sent))
plug, done = panel.status()["keyboard"]["plug"], panel.board.sent
panel.board.sent = lambda name, data: (done(name, data), usb.plug(kb) if name == "keys" else None)
n = len(kb.sent)
got = c.ask("apply", id=pid, plug=plug)
panel.board.sent = done
check("P8 changed on the way: the first blocks went to the one he agreed to, and nothing to the other", got == "risk_changed" and [s[:5] for s in written(other, 0)] == ["04 15", "04 11"] and not written(kb, n), "%s %s %s" % (got, written(other, 0), written(kb, n)))
usb.plug()
check("P8 no keyboard at all", c.ask("apply", id=pid) == "no_keyboard" and c.ask("apply", id=pid, plug=plug) == "risk_changed")
server.shutdown()
panel.close()

# ---------------------------------------------------------------- P9 the backup the panel makes by itself
kb = Keyboard(keys=keymap.pack(KEYS), colours=colours.pack(COLOURS["colours"]), lighting=lighting.build({"effect": "custom", "brightness": 2}))
usb, panel, server = fake.new_panel(kb)
c = Client(server)
panel.status()
check("P9 nothing before the first read", not files(panel) and panel.backup is None)
c.read("keys")
first = c.list()
check("P9 a block that is read for the first time makes one", len(first) == 1 and first[0]["backup"] and first[0]["parts"] == ["keys"] and re.fullmatch(r"backup-\d{8}-\d{6}", first[0]["id"]), str(first))
c.read("colours", "macros")
c.ask("apply", profile=dict(HEAD, keys={}, lighting=EFFECT))
c.read("keys", "settings")
own = c.ask("get", id=first[0]["id"])["profile"]
check("P9 the next blocks join it: it is what this keyboard held, whatever is sent to it meanwhile", len(c.list()) == 1 and own["keys"] == KEYS and own["colours"] == {"colours": COLOURS["colours"], "brightness": 2} and own["lighting"] == {"effect": "custom", "brightness": 2} and own["settings"]["sleep"] == 2 and own["macros"] == [] and "fnkeys" not in own, str(own)[:400])
check("P9 with the bytes themselves", own["raw"]["keys"] == keymap.pack(KEYS).hex() and set(own["raw"]) == {"keys", "colours", "lighting", "macros", "settings"} and list(own)[:6] == ["format", "version", "backup", "saved", "name", "raw"] and own["name"] == "Keyboard backup " + own["saved"])
usb.plug()
panel.status()
kb.restart()
usb.plug(kb)
panel.status()
c.read("keys", "colours", "settings")
check("P9 the same keyboard, switched off and on: nothing new, no other file", len(c.list()) == 1, str(c.list()))
second = Keyboard(keys=keymap.pack(FNS))
usb.plug(second)
panel.status()
c.read("colours", "keys")
said = c.list()
check("P9 another keyboard has its own", len(said) == 2 and {json.dumps(c.ask("get", id=p["id"])["profile"].get("keys")) for p in said} == {json.dumps(KEYS), json.dumps(FNS)}, str(said))
check("P9 it can be put back like any other", c.ask("apply", id=first[0]["id"])["parts"] == ["macros", "keys", "colours", "lighting", "settings"] and second.blocks["keys"] == keymap.pack(KEYS))
c.ask("delete", id=first[0]["id"])
check("P9 and deleted", [p["id"] for p in c.list()] == [p["id"] for p in said if p["id"] != first[0]["id"]])
there = {p["id"] for p in c.list()}
third = Keyboard(colours=colours.pack({"41": "#102030"}), lighting=lighting.build(dict(EFFECT, effect=3)))
usb.plug(third)
panel.status()
c.read("colours")
own = c.ask("get", id=next(p["id"] for p in c.list() if p["id"] not in there))["profile"]
check("P9 colours that are not shown: they are in it, as bright as they can be, and the effect as it is", own["colours"] == {"colours": {"41": "#102030"}, "brightness": 5} and own["lighting"] == dict(EFFECT, effect=3), str(own)[:300])
n, os.replace = len(c.list()), lambda a, b: (_ for _ in ()).throw(OSError(28, "no space left"))
c.read("settings", "keys")
os.replace = replace
check("P9 it cannot be written: the keyboard is read all the same, and the log says so", c.state("settings")["held"]["sleep"] == 2 and not c.state("keys")["unread"] and any("could not save the backup" in x for x in panel.lines) and len(c.list()) == n, str(panel.lines[-2:]))
check("the fake keyboards never got anything they did not expect", not kb.faults and not second.faults and not third.faults, str((kb.faults[:3], second.faults[:3], third.faults[:3])))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
