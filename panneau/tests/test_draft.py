#!/usr/bin/env python3
"""
test_draft.py - the draft of the screen (gk600/app/draft.py): a theme, the user's own home picture and boot animation and the
standby clock in one 04 38 and one restart, whoever gives them. What is checked each time: the bytes, against the older
scripts that make them one by one; where the panel says that each part comes from, against these bytes; and that everything
that was in a write is over at the same moment, or failed at the same moment, and nothing else is.
On a fake keyboard (fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_draft.py
"""

import datetime
import http.client
import io
import json
import os
import random
import shutil
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import draft as drafts  # noqa: E402
from gk600.features.clock import resource  # noqa: E402
from gk600.hw import memmap as M  # noqa: E402

REF = fake.REFERENCE
SCREEN = ("theme", "home", "boot", "clock")
results = []
work = tempfile.mkdtemp(prefix="gk600_draft_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, raw=None, **headers):
        h = dict({"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token, "Content-Type": "application/json"}, **headers)
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=raw if raw is not None else None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        got = r.read()
        k.close()
        return r.status, json.loads(got) if r.getheader("Content-Type", "").startswith("application/json") else got

    def file(self, kind, name, fill=0):
        with open(os.path.join(work, name), "rb") as f:
            return self.req("POST", "/api/file?kind=%s&fill=%d" % (kind, fill), raw=f.read(), **{"X-File-Name": name})[1]

    def screen(self, **wish):
        return self.req("POST", "/api/screen", wish)[1]

    def state(self, name):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def draft(self):
        """(what the page knows of the draft, what the panel holds)"""
        ready = self.state("theme")["prepared"]
        return ready, panel.items[ready["item"]] if ready else None

    def status(self):
        return self.req("GET", "/api/status")[1]

    def send(self):
        """What is ready, to the keyboard that is there. Returns the job once it is over."""
        got = self.req("POST", "/api/job", {"kind": "theme", "id": self.draft()[0]["item"], "plug": self.status()["keyboard"]["plug"]})[1]
        return ended() if got["ok"] else got


def ended():
    for _ in range(2000):
        if not panel.job.active:
            break
        time.sleep(0.005)
    panel.session.catch_up()                               # the clock is asked again, as the session's thread does
    return panel.job.snapshot()


def picture(name, colour, size=(160, 65)):
    Image.new("RGB", size, colour).save(os.path.join(work, name))


def animation(name, n, ms=50, base=0):
    ims = [Image.new("RGB", (160, 96), ((base + i * 8) % 256, (i * 56) % 256, 90)) for i in range(n)]
    ims[0].save(os.path.join(work, name), save_all=True, append_images=ims[1:], duration=ms, loop=0)


def new(clock=True, version=0x0120):
    kb = fake.FakeKeyboard(clock=clock, version=version)
    if clock:
        kb.set_time(datetime.datetime.now())
    return kb


def plugged(kb):
    usb.plug(kb)
    c.status()
    panel.session.catch_up()
    if kb.clock_fw:                                        # V1.17 is not validated: the user typed the word
        panel.accept_risk("RISQUE", c.status()["keyboard"]["key"])


def area(data, name):
    r = M.REGIONS[name]
    return bytes(data[r.start:r.end])


def theme_boot(theme):
    """The boot animation of a theme, made by the older script."""
    return ba.build_boot_area(ba.plan(ba.load_animation(theme.file("boot")))[0])


def screens(kb):
    return [s for s in kb.sent if s.startswith(("04 38", "04 72"))]


picture("moi.png", (20, 90, 160))
picture("autre.png", (160, 30, 90))
animation("onde.gif", 20)
animation("longue.gif", 200, 40, 100)
CLOCK = {"on": True, "idle_s": 120, "off_s": 900, "night_on": 21, "night_off": 7}
usb, panel, server = fake.new_panel(new())
c = Client(server)
plugged(usb.plugged[0])
kb = usb.plugged[0]

# ---------------------------------------------------------------- D1 everything in one write
c.file("home", "moi.png")
c.file("boot", "longue.gif")
c.req("POST", "/api/features/clock/draft", {"data": CLOCK})
quiet = len(kb.sent)
c.screen(theme="studio", lang="fr", home="file", boot="file")
ready, item = c.draft()
studio = th.find("studio")
mine, moves = (next(i for i in panel.items.values() if i["kind"] == k)["layer"] for k in ("home", "boot"))
clock = studio.clock("fr", **{k: v for k, v in CLOCK.items() if k != "on"})
expected = ba.build_payload(th.compose(REF, studio, "fr", mine, clock), moves)
check("D1 a theme, his picture, his animation and the clock: the bytes the older scripts make, put together", item["payload"] == expected, str(ready["parts"]))
check("D1 the page is told where each of them comes from", ready["parts"] == {"theme": {"from": "theme", "name": "Studio"}, "home": {"from": "file", "name": "moi.png"}, "clock": {"from": "theme", "name": "Studio"},
                                                                            "boot": {"from": "file", "name": "longue.gif"}}, str(ready["parts"]))
check("D1 and what is in it: four changes, 72 slots out of 72, 957 pages, 2.3 min", ready["included"] == ["theme", "home", "boot", "clock"] and (ready["info"]["boot"]["slots"], ready["info"]["boot"]["max"]) == (72, 72)
      and (ready["info"]["pages"], ready["info"]["minutes"]) == (957, 2.3), str(ready["info"]))
check("D1 all of them wait, nothing went to the keyboard", c.status()["pending"] == ["theme", "home", "boot", "clock"] and len(kb.sent) == quiet, str(c.status()["pending"]))
check("D1 the battery is drawn over his picture, in the style of the theme", item["payload"][M.ICONS["charge"].at[0]:][:650] != th.compose(REF, studio, "fr")[M.ICONS["charge"].at[0]:][:650])

looks, stop = [], threading.Event()


def watch():
    """What a page would see, asked as often as possible."""
    while not stop.is_set():
        st = panel.board.states()
        looks.append(tuple((st[n]["status"], st[n]["pending"]) for n in SCREEN))


watcher = threading.Thread(target=watch)
watcher.start()
kb.sent.clear()
job = c.send()
stop.set()
watcher.join()
check("D1 sent: one 04 38, one restart, no GIF", job["state"] == "done" and screens(kb) == ["04 38 x957"] and [s["id"] for s in job["steps"]] == ["restart", "check", "screen"] and job["parts"] == ["theme", "home", "boot", "clock"], str(screens(kb)))
check("D1 it is all on the keyboard, and nothing after it", bytes(kb.flash[:len(expected)]) == expected and not kb.faults, str(kb.faults))
s = c.status()
check("D1 nothing waits any more: no change, no orange dot anywhere", s["pending"] == [] and {n: (s["features"][n]["status"], s["features"][n]["pending"]) for n in SCREEN} == {n: ("saved", False) for n in SCREEN}, str({n: s["features"][n] for n in SCREEN}))
mixed = {x for x in looks if len({p for _, p in x}) > 1 or 0 < sum(s == "sending" for s, _ in x) < 4}
check("D1 at the same moment, whoever looks (%d looks): never one that is over while another one is not" % len(looks), len(looks) > 50 and not mixed and any(all(p for _, p in x) for x in looks), str(list(mixed)[:3]))
d = panel.state.data
check("D1 the panel remembers all of it for this keyboard", (d["theme"]["id"], d["theme"]["lang"], d["theme"]["clock"]) == ("studio", "fr", {k: v for k, v in CLOCK.items() if k != "on"}) and d["home"]["name"] == "moi.png" and d["home"]["active"]
      and d["boot"]["name"] == "longue.gif" and panel.drafts.own_picture() == mine, str(d))

# ---------------------------------------------------------------- D2 the end does not come: all of them failed, and all can be sent again
c.file("home", "autre.png")
c.file("boot", "onde.gif")
c.screen(theme="neon", lang="en", home="file", boot="file")
close = kb._op_02
kb._op_02 = lambda p, n, r: setattr(kb, "opened", None) or setattr(kb, "job", None) or False if kb.job and kb.job["what"] == "screen" else close(p, n, r)
job = c.send()
s = c.status()["features"]
check("D2 the keyboard does not confirm the end: everything that was in it failed, with the same reason", job["state"] == "error" and {n: (s[n]["status"], s[n]["pending"], s[n]["error"]) for n in SCREEN[:3]} == {n: ("failed", True, job["error"]) for n in SCREEN[:3]}, str((job, s)))
check("D2 the panel does not believe that it is there", panel.state.data["theme"]["id"] == "studio" and panel.state.data["home"]["name"] == "moi.png")
kb._op_02 = close
kb.restart()
kb.faults.clear()
job = c.send()
check("D2 sent again, as it is: over, together", job["state"] == "done" and c.status()["pending"] == [] and bytes(kb.flash[:len(c.draft()[1]["payload"])]) == c.draft()[1]["payload"], str((job, c.status()["pending"])))
kb._op_02 = lambda p, n, r: setattr(kb, "opened", None) or setattr(kb, "job", None) or False if kb.job and kb.job["what"] == "screen" else close(p, n, r)
job = c.send()
s = c.status()["features"]
check("D2 the same one once more, and that one goes wrong: all of it waits again", job["state"] == "error" and {(s[n]["status"], s[n]["pending"]) for n in SCREEN[:3]} == {("failed", True)}, str((job["state"], {n: s[n]["status"] for n in SCREEN})))
kb._op_02 = close
kb.restart()
kb.faults.clear()
check("D2 until it is there", c.send()["state"] == "done" and c.status()["pending"] == [])

# ---------------------------------------------------------------- D3 back to the theme's, and to the file again
c.file("home", "moi.png")
c.file("boot", "onde.gif")
c.screen(theme="studio", lang="fr", home="file", boot="file")
c.screen(theme="studio", lang="fr", home="theme", boot="file")
ready, item = c.draft()
s = c.state("home")
check("D3 the picture of the theme after all: his own does not wait any more, it is still ready", ready["parts"]["home"] == {"from": "theme", "name": "Studio"} and area(item["payload"], "home") == studio.home_picture()
      and not s["pending"] and s["prepared"]["name"] == "moi.png" and (s["source"], s["sources"]) == ("theme", ["theme", "file", "kept"]) and c.status()["pending"] == ["theme", "boot"], str((ready["parts"], s["source"], c.status()["pending"])))
c.screen(theme="studio", lang="fr", home="file", boot="theme")
ready, item = c.draft()
check("D3 and the other way round, for both", ready["parts"]["home"]["from"] == "file" and area(item["payload"], "home") == mine and ready["parts"]["boot"] == {"from": "theme", "name": "Studio"}
      and item["payload"][M.BOOT.start:][:len(theme_boot(studio))] == theme_boot(studio) and c.status()["pending"] == ["theme", "home"], str(ready["parts"]))
c.screen(theme="studio", lang="fr", home="kept", boot="kept")
ready, item = c.draft()
check("D3 the picture he has on the keyboard, under another theme; the write stops before the boot animation", ready["parts"]["home"] == {"from": "kept", "name": "autre.png"} and area(item["payload"], "home") == area(kb.flash, "home")
      and ready["parts"]["boot"]["from"] is None and len(item["payload"]) <= M.BOOT.start and ready["options"]["keep_home"] is True, str(ready["parts"]))

c.screen(theme="studio", lang="fr", home="file", boot="kept")
c.screen(home="file")
check("D3 no theme after all: it does not wait any more, his picture does", c.draft()[0]["theme"] is None and c.status()["pending"] == ["home"], str(c.status()["pending"]))

# ---------------------------------------------------------------- D4 something is taken out of the draft
c.screen(theme="studio", lang="fr", home="file", boot="file")
was = c.draft()[0]["item"]
c.req("POST", "/api/features/home/draft", {"data": None})
ready, item = c.draft()
check("D4 his picture is dropped: the draft is made again without it, at once", ready["item"] != was and was not in panel.items and ready["parts"]["home"]["from"] == "theme" and ready["included"] == ["theme", "boot", "clock"]
      and c.state("home")["prepared"] is None and c.status()["pending"] == ["theme", "boot"], str((ready["parts"], c.status()["pending"])))
c.req("POST", "/api/features/theme/draft", {"data": None})
ready, item = c.draft()
check("D4 the theme is dropped: his animation stays in it, with the menus the keyboard has", ready["theme"] is None and ready["parts"]["theme"] == {"from": "kept", "name": "Néon" if panel.state.data["theme"]["lang"] == "fr" else "Neon"}
      and ready["included"] == ["boot"] and c.status()["pending"] == ["boot"] and item["payload"][:M.CLOCK.start] == bytes(kb.flash[:M.CLOCK.start]), str(ready["parts"]))
c.req("POST", "/api/features/boot/draft", {"data": None})
check("D4 and then nothing is left of it", c.draft() == (None, None) and c.status()["pending"] == [] and not panel.items, str(c.status()["pending"]))
got = [c.req("POST", "/api/features/%s/draft" % n, {"data": {"item": "0123", "name": "moi.png"}})[1].get("error") for n in ("theme", "home", "boot")]
check("D4 the page cannot say by itself that something is ready", got == ["bad_request"] * 3 and c.status()["pending"] == [], str((got, c.status()["pending"])))
check("D4 a draft of nothing is not one", c.screen(home="kept", boot="kept")["id"] is None and c.screen(theme="nobody")["error"] == "bad_request" and c.screen(home="mine")["error"] == "bad_request"
      and c.screen(home="file")["error"] == "file_again")

# ---------------------------------------------------------------- D5 the clock alone: the theme of the keyboard draws it again
s = c.state("clock")
check("D5 no draft: the clock can still be set, with the theme the keyboard has", s["known"]["has"] is True and s["theme"] is None and s["draft"] is None, str(s["known"]))
c.req("POST", "/api/features/clock/draft", {"data": dict(CLOCK, idle_s=300)})
c.screen()
ready, item = c.draft()
before = bytes(kb.flash)
check("D5 its settings alone: the menus and the picture are written again as they are, nothing more is announced", ready["included"] == ["clock"] and ready["parts"]["home"] == {"from": "kept", "name": "autre.png"} and ready["parts"]["boot"]["from"] is None
      and item["payload"][:M.CLOCK.start] == before[:M.CLOCK.start] and resource.Clock(item["payload"][M.CLOCK.start:]).idle_s == 300, str(ready["parts"]))
kb.sent.clear()
job = c.send()
check("D5 sent: the clock is set, the rest of the screen is as it was", job["state"] == "done" and c.status()["pending"] == [] and bytes(kb.flash[:M.CLOCK.start]) == before[:M.CLOCK.start] and bytes(kb.flash[M.BOOT.start:]) == before[M.BOOT.start:]
      and c.state("clock")["held"]["idle_s"] == 300 and panel.state.data["theme"]["clock"]["idle_s"] == 300 and panel.state.data["theme"]["id"] == "neon", str((job, c.state("clock")["held"])))
c.file("home", "moi.png")
c.screen(home="file")
check("D5 a picture alone does not go as far as the clock: it is not touched, and not announced", c.draft()[0]["parts"]["clock"]["from"] is None and len(c.draft()[1]["payload"]) == 384 * 4096)
c.file("boot", "onde.gif")
c.screen(home="file", boot="file")
ready, item = c.draft()
check("D5 with a boot animation the write goes over it: it is written again, the way it is", ready["parts"]["clock"] == {"from": "kept", "name": "Neon"} and area(item["payload"], "clock") == area(kb.flash, "clock") and "clock" not in ready["included"], str(ready["parts"]))
art = bytearray(area(kb.flash, "clock"))
art[:] = resource.with_options(resource.Clock(bytes(art)).b, idle_s=30, off_s=600, night_on=20, night_off=6).ljust(len(art), b"\0")
kb.flash[M.CLOCK.start:M.CLOCK.end] = art
plugged(kb)
c.screen(home="file", boot="file")
ready, item = c.draft()
check("D5 its settings were changed from another PC: what the keyboard says it has is kept, not what this panel remembers", panel.state.data["theme"]["clock"]["idle_s"] == 300
      and ready["parts"]["clock"]["from"] == "kept" and resource.Clock(item["payload"][M.CLOCK.start:]).idle_s == 30 and c.state("clock")["theme"]["settings"] == c.state("clock")["data"], str(c.state("clock")["theme"]))
c.req("POST", "/api/features/clock/draft", {"data": {"on": False}})
c.screen(home="file", boot="file")
ready, item = c.draft()
check("D5 no clock any more: it is taken away, and that is said", ready["parts"]["clock"]["from"] == "backup" and ready["included"] == ["home", "boot", "clock"] and item["payload"][M.CLOCK.start:][:4096] == REF[M.CLOCK.start:][:4096], str(ready["parts"]))
c.send()
check("D5 and the panel does not write it again by itself", panel.state.data["theme"]["clock"] is None and c.state("clock")["held"] is None and c.status()["pending"] == [], str(c.status()["pending"]))

# ---------------------------------------------------------------- D6 a keyboard whose theme is not known
other = new(clock=False)
other.flash[:] = b"\x3C" * len(other.flash)
plugged(other)
for k in core.store.OWN:
    panel.state.data.pop(k, None)                          # a panel in a new folder: it knows nothing of this keyboard
c.file("home", "autre.png")
c.screen(home="file")
ready, item = c.draft()
check("D6 the menus of the backup would come back: it is said, before anything is sent", ready["parts"]["theme"] == {"from": "backup", "name": None} and ready["parts"]["home"]["from"] == "file" and item["payload"][:M.HOME.start] == REF[:M.HOME.start], str(ready["parts"]))
c.file("boot", "onde.gif")
c.screen(home="kept", boot="file")
check("D6 the picture too, when it has to be written and nobody knows it", c.draft()[0]["parts"]["home"] == {"from": "backup", "name": None} and area(c.draft()[1]["payload"], "home") == area(REF, "home"))
c.screen(theme="sakura", lang="fr", home="file", boot="file")
check("D6 with a theme, nothing is lost", {p["from"] for n, p in c.draft()[0]["parts"].items() if n != "clock"} == {"theme", "file"}, str(c.draft()[0]["parts"]))
c.send()
c.file("boot", "onde.gif")
c.screen(boot="file")
ready, item = c.draft()
s = c.state("clock")
check("D6 its theme is known now, and it has no clock: his animation alone, and nothing is said to be set for a clock it cannot have", ready["parts"]["theme"] == {"from": "kept", "name": "Sakura"} and ready["parts"]["clock"]["from"] == "backup"
      and ready["included"] == ["boot"] and (s["status"], s["theme"]["settings"]) == ("absent", None), str((ready["parts"], s["status"], s["theme"])))
c.send()
backup = REF[:M.BOOT.start] + theme_boot(studio)
shown = {v: core.picture(backup, v) for v in ("home", "menus", "boot")}
last = ba.playback(ba.plan(ba.load_animation(studio.file("boot")))[0])[-1][0]
check("D6 the backup itself can be drawn, for the day it is sent: its home screen, a menu, the end of its boot animation", all(im is not None and im.size == (160, 96) for im in shown.values())
      and shown["home"].crop((0, 0, 100, 65)).tobytes() == core.pictures.image(area(REF, "home"), 160, 65).crop((0, 0, 100, 65)).tobytes() and shown["boot"].tobytes() == core.pictures.image(last).tobytes()
      and core.picture(REF[:M.HOME.start], "home") is None and core.picture(REF[:M.BOOT.start], "boot") is None and core.picture(b"\xFF" * M.GIF.end, "boot") is None)

panel.state.data["theme"] = {"id": "nobody", "lang": "fr", "name": "Nobody", "time": "", "active": True, "clock": None}
c.file("home", "autre.png")
c.screen(home="file")
check("D6 the theme it got last is not on this PC any more: it cannot be written again", c.draft()[0]["parts"]["theme"]["from"] == "backup" and c.state("home")["known"] is None)
c.send()
check("D6 once the menus of the backup took its place, the panel knows that it is gone", panel.state.theme() is None and panel.state.data["home"]["active"], str(panel.state.data["theme"]))

# ---------------------------------------------------------------- D7 what a draft holds of a keyboard is not for another one
c.file("home", "moi.png")
c.screen(home="file")
ready = c.draft()[0]
check("D7 made with what this keyboard had: it says which one", ready["device"] == c.state("theme")["device"] == "0DB0:EA47:0120", str(ready["device"]))
plugged(kb)
s = c.state("theme")
check("D7 another one is there: the draft is still the first one's, that can be told", s["prepared"]["item"] == ready["item"] and s["device"] == "0DB0:EA47:0117" != s["prepared"]["device"], str(s["device"]))
kb.sent.clear()
got = c.send()
check("D7 and it cannot be sent to it", got["error"] == "file_again" and not screens(kb), str(got))
c.screen(home="file")
check("D7 made again: with what that one has", c.draft()[0]["device"] == "0DB0:EA47:0117" and c.draft()[0]["parts"]["theme"]["name"] == "Neon" and c.send()["state"] == "done")
c.screen(theme="atome", lang="fr")
check("D7 a theme with nothing of a keyboard in it is for any of them", c.draft()[0]["device"] is None)

# ---------------------------------------------------------------- D8 the older page sends things one by one
c.file("home", "autre.png")
panel.prepare_theme("grimoire", "fr", boot=False, with_gif=False, layers=panel.wanted_layers())
ready = c.draft()[0]
check("D8 its theme does not take the file that waits, and does not put it aside either: the new interface is told to leave it alone", ready["parts"]["home"]["from"] == "theme" and ready["files"]["home"] is None
      and c.status()["pending"] == ["theme", "home"] and ready["whole"] is False, str((ready["parts"], ready["whole"])))
kb.sent.clear()
c.send()
check("D8 the theme is over, the picture still waits: it was not in it", c.status()["pending"] == ["home"] and c.state("home")["source"] == "file", str(c.status()["pending"]))
file_id = c.state("home")["prepared"]["item"]
c.req("POST", "/api/job", {"kind": "home", "id": file_id})
check("D8 then the picture, with its own button: over that theme", ended()["state"] == "done" and c.status()["pending"] == [] and bytes(kb.flash[:384 * 4096]) == th.compose(REF, th.find("grimoire"), "fr", panel.items[file_id]["layer"])[:384 * 4096]
      and [s[:5] for s in screens(kb)] == ["04 38", "04 38"], str((c.status()["pending"], screens(kb))))
c.screen(theme="studio", lang="fr", home="theme", boot="theme")
same = c.draft()[1]["payload"]
panel.prepare_theme("studio", "fr", boot=True, with_gif=False, layers=panel.wanted_layers())
check("D8 both ways of asking for the same thing make the same bytes", c.draft()[1]["payload"] == same and c.screen(theme="studio", lang="fr")["ok"] and c.draft()[0]["whole"] is True)
c.req("POST", "/api/features/theme/draft", {"data": None})

# ---------------------------------------------------------------- D9 a theme goes away while a draft holds it
user = os.path.join(panel.user_themes, "aurore")
shutil.copytree(th.find("neon").dir, user)
with open(os.path.join(user, "theme.json"), encoding="utf-8") as f:
    meta = dict(json.load(f), id="aurore", name={"fr": "Aurore", "en": "Aurora"})
with open(os.path.join(user, "theme.json"), "w", encoding="utf-8") as f:
    json.dump(meta, f)
c.file("home", "moi.png")
c.screen(theme="aurore", lang="fr", home="file", boot="theme")
c.req("POST", "/api/theme/remove", {"id": "aurore"})
ready = c.draft()[0]
check("D9 the theme of the draft is removed from this PC: his picture stays, with the theme of the keyboard", ready["theme"] is None and ready["included"] == ["home"] and ready["parts"]["theme"] == {"from": "kept", "name": "Grimoire"}
      and c.status()["pending"] == ["home"], str((ready["parts"], c.status()["pending"])))
c.req("POST", "/api/features/home/draft", {"data": None})

# ---------------------------------------------------------------- D10 whatever is chosen, in whatever order: what is said is what is written
rnd = random.Random(20261225)
wrong, sent, seen = [], 0, set()
names = {"home": ["moi.png", "autre.png"], "boot": ["onde.gif", "longue.gif"]}
plugged(kb)


def truth(ready, item):
    """The bytes against what is said of them. Returns what does not fit."""
    out, data, parts = [], item["payload"], ready["parts"]
    look = th.find(item["look"]) if item["look"] else None
    kept = [n for n in ("theme", "home", "clock") if parts[n]["from"] == "kept"]
    if parts["theme"]["from"] == "backup":
        if data[:M.HOME.start] != REF[:M.HOME.start]:
            out.append("menus are not the backup's")
    elif area(data, "menus") != area(th.compose(REF, look, item["lang"], area(data, "home")), "menus"):
        out.append("menus are not the theme's")
    want = {"file": lambda: panel.items[ready["files"]["home"]]["layer"], "theme": lambda: look.home_picture(), "kept": lambda: area(kb.flash, "home"), "backup": lambda: area(REF, "home")}[parts["home"]["from"]]()
    if area(data, "home") != want:
        out.append("home picture is not from: " + parts["home"]["from"])
    if len(kept) > 1 and "home" in kept and "theme" in kept and data[:M.HOME.end] != bytes(kb.flash[:M.HOME.end]):
        out.append("menus and picture kept, but not the ones of the keyboard")
    at, how = data[M.CLOCK.start:M.CLOCK.start + 4096], parts["clock"]["from"]
    if how in ("theme", "kept"):
        t = resource.Clock(data[M.CLOCK.start:])
        if [t.idle_s, t.off_s, t.night_on, t.night_off] != [item["wanted"]["clock"][k] for k in ("idle_s", "off_s", "night_on", "night_off")]:
            out.append("clock: other settings")
        if how == "kept" and "clock" not in ready["included"] and area(data, "clock")[:len(t.b)] != area(kb.flash, "clock")[:len(t.b)]:
            out.append("clock kept, but not the one of the keyboard")
    elif how == "backup" and at != REF[M.CLOCK.start:][:4096] or how is None and len(data) > M.CLOCK.start:
        out.append("clock: %s" % how)
    how, there = parts["boot"]["from"], data[M.BOOT.start:]
    want = {"file": lambda: panel.items[ready["files"]["boot"]]["layer"], "theme": lambda: theme_boot(look), None: lambda: b""}[how]()
    if there[:len(want)] != want or any(there[len(want):]) or bool(there) != bool(want):
        out.append("boot animation is not from: %s" % how)
    waits = c.status()["pending"]
    if [n for n in ("home", "boot") if (n in waits) != bool(ready["files"][n])] or ("theme" in waits) != bool(ready["theme"]):
        out.append("what waits is not what is in it: %s, %s" % (waits, ready["files"]))
    if not set(ready["included"]) <= set(SCREEN) or ready["info"]["pages"] * 4096 != len(data) or len(data) > M.GIF.start:
        out.append("counts")
    return out


told = {}


def silent():
    """The parts of the screen that say something else than at the last look, although their rev is the same: the page would not
    ask for them again."""
    out = []
    for n in SCREEN:
        now = c.state(n)
        rev = (now.pop("rev"), now.pop("live", None) and None)        # live: the time of the clock goes on by itself
        if n in told and told[n][0] == rev and told[n][1] != now:
            out.append("%s: %s" % (n, [k for k in now if now[k] != told[n][1].get(k)]))
        told[n] = (rev, now)
    return out


for step in range(140):
    op, quiet = rnd.choice(["theme"] * 3 + ["home", "boot", "clock"] * 2 + ["out", "send", "send", "unplug"]), len(kb.sent)
    ready = c.draft()[0]
    wish = dict(ready["wish"]) if ready and not ready["sent"] else {"theme": None, "lang": "fr", "home": "kept", "boot": "kept"}
    if op == "theme":
        wish.update(theme=rnd.choice(["studio", "neon", "atome", None]), lang=rnd.choice(["fr", "en"]), home=rnd.choice(["theme", "kept", wish["home"]]), boot=rnd.choice(["theme", "kept", wish["boot"]]))
    elif op in names:
        if rnd.random() < .6:
            c.file(op, rnd.choice(names[op]), rnd.randrange(2))
            wish[op] = "file"
        else:
            wish[op] = rnd.choice(["theme", "kept"])
    elif op == "clock":
        c.req("POST", "/api/features/clock/draft", {"data": dict(CLOCK, on=rnd.random() < .8, idle_s=rnd.choice([30, 60, 120, 300]))})
    elif op == "out" and ready:
        c.req("POST", "/api/features/%s/draft" % rnd.choice(ready["included"]), {"data": None})
    elif op == "unplug":
        usb.plug()
        plugged(kb)
    elif op == "send" and ready and not ready["sent"]:
        item, was, waits = c.draft()[1], bytes(kb.flash), c.status()["pending"]
        kb.sent.clear()
        job, left = c.send(), c.status()["pending"]
        end = len(item["payload"])
        sent += 1
        seen.add(tuple(sorted((n, str(p["from"])) for n, p in ready["parts"].items())))
        if job["state"] != "done" or [x for x in screens(kb)] != ["04 38 x%d" % (end // 4096)] or bytes(kb.flash[:end]) != item["payload"] or bytes(kb.flash[end:]) != was[end:]:
            wrong.append("%d: not written as it should: %s %s" % (step, job["state"], screens(kb)))
        if [n for n in ready["included"] if n in left] or [n for n in waits if n not in ready["included"] and n not in left]:
            wrong.append("%d: %s waited, %s was in it, %s still waits" % (step, waits, ready["included"], left))
        wrong += ["%d send: the page is not told of %s" % (step, x) for x in silent()]
        continue
    if op not in ("send", "unplug", "out"):
        if not wish["theme"]:
            wish.update({n: "kept" for n in ("home", "boot") if wish[n] == "theme"})
        got = c.screen(**{k: wish[k] for k in ("theme", "lang", "home", "boot")})
        if not got["ok"]:
            wrong.append("%d: %s refused: %s" % (step, wish, got))
    ready, item = c.draft()
    if ready and not ready["sent"]:
        wrong += ["%d %s: %s %s" % (step, op, w, ready["parts"]) for w in truth(ready, item)]
    wrong += ["%d %s: the page is not told of %s" % (step, op, x) for x in silent()]
    if screens(kb) and op != "send" and len(kb.sent) != quiet and [x for x in kb.sent[quiet:] if x.startswith(("04 38", "04 72"))]:
        wrong.append("%d %s: something was written" % (step, op))
check("D10 140 random choices, %d writes, %d kinds of screens: what is said of each part is what its bytes are, what waits is what was not written, and the page is told of every change" % (sent, len(seen)), sent > 12 and len(seen) > 6 and not wrong, " | ".join(wrong[:4]))
check("D10 nothing the keyboard did not expect", not kb.faults and not other.faults, str((kb.faults[:3], other.faults[:3])))

server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
