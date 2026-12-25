#!/usr/bin/env python3
"""
test_repair.py - the repair of the screen, as the interface of step 4 asks for it: looked at first (/api/repair, then its
pictures), sent as it was looked at, and what the panel knows of the keyboard afterwards. What is checked: the pictures are
drawn from the very bytes that are written, and these are the backup's, up to the end of the boot animation; looking sends
nothing; the locks of the screen are asked before anything else; nothing older comes back after it, whatever was waiting.
Then what else the maintenance page needs: every change of the screen dropped at once, and the locks of the keyboard that is there.
On a fake keyboard (fake_keyboard.py), with a backup made of a theme of this project: no hardware, no MSI file.

Usage:  python test_repair.py
"""

import datetime
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.features.boot import area as boots  # noqa: E402
from gk600.hw import memmap as M  # noqa: E402

REF = fake.drawn_reference()
SCREEN = REF[:M.BOOT.end]
PAGES = "04 38 x960"
results = []
work = tempfile.mkdtemp(prefix="gk600_repair_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def req(method, path, body=None, raw=None, token=None, **headers):
    h = dict({"Host": "127.0.0.1:%d" % server.port, "X-Token": server.token if token is None else token, "Content-Type": "application/json"}, **headers)
    k = http.client.HTTPConnection("127.0.0.1", server.port, timeout=60)
    k.request(method, path, body=raw if raw is not None else None if body is None else json.dumps(body).encode(), headers=h)
    r = k.getresponse()
    got = r.read()
    k.close()
    return r.status, json.loads(got) if r.getheader("Content-Type", "").startswith("application/json") else (r.getheader("Content-Type"), got)


def post(path, body=None):
    return req("POST", path, body or {})[1]


def status():
    return req("GET", "/api/status")[1]


def state(name):
    return req("GET", "/api/features/" + name)[1]["state"]


def look(view=None, item=None):
    """(status, type, bytes) of one picture of the repair that is ready."""
    code, got = req("GET", "/api/preview/%s%s" % (item or ready["id"], "" if view is None else "?view=" + view))
    return (code,) + (got if isinstance(got, tuple) else (None, got))


def ended():
    for _ in range(4000):
        if not panel.job.active:
            break
        time.sleep(0.005)
    panel.session.catch_up()                               # the clock is asked again, as the session's thread does
    return panel.job.snapshot()


def send(kind="repair", item=None, plug=None):
    """The last click, on what is ready. Returns the job once it is over, or what the panel answered."""
    got = post("/api/job", {"kind": kind, "id": item or panel.prepare_repair()["id"], "plug": plug or status()["keyboard"]["plug"]})
    return ended() if got["ok"] else got


def new(clock=False, **more):
    kb = fake.FakeKeyboard(clock=clock, **more)
    if clock:
        kb.set_time(datetime.datetime.now())
    kb.flash[M.GIF.start:M.GIF.start + 8192] = b"GIF!" * 2048               # the user's: nobody touches it
    return kb


def plugged(kb):
    usb.plug(kb)
    status()
    panel.session.catch_up()


def writes(kb):
    return [s for s in kb.sent if s.startswith(("04 38", "04 72"))]


def small(data):
    """A picture of the page, back to the dots of the screen."""
    return Image.open(io.BytesIO(data)).convert("RGB").resize((160, 96), 0).tobytes()


def file(kind, name):
    with open(os.path.join(work, name), "rb") as f:
        return req("POST", "/api/file?kind=%s&fill=0" % kind, raw=f.read(), **{"X-File-Name": name})[1]


def screen(**wish):
    post("/api/screen", wish)
    now = state("theme")["prepared"]
    return now, panel.items[now["item"]]["payload"] if now else None


Image.new("RGB", (160, 65), (20, 90, 160)).save(os.path.join(work, "moi.png"))
frames = [Image.new("RGB", (160, 96), (i * 9, 40, 90)) for i in range(20)]
frames[0].save(os.path.join(work, "onde.gif"), save_all=True, append_images=frames[1:], duration=50, loop=0)

# ---------------------------------------------------------------- P1 looked at first
kb = new()
usb, panel, server = fake.new_panel(kb, reference=REF)
status()
panel.session.catch_up()
quiet, before = len(kb.sent), status()
code, ready = req("POST", "/api/repair", {})
now = status()
check("P1 ready: the whole backup, up to the end of the boot animation. 960 pages, 2.3 min", code == 200 and ready == {"ok": True, "id": ready["id"], "kind": "repair", "info": {"pages": 960, "minutes": 2.3}, "preview": "/api/preview/" + ready["id"]}
      and panel.items[ready["id"]]["payload"] == SCREEN, str(ready))
check("P1 nothing is sent, and nothing waits: it is not a change of the user", len(kb.sent) == quiet and now["pending"] == [] and now["features"] == before["features"] and now["job"] is None, str(now["pending"]))
got = {view: look(view) for view in ("home", "menus", "boot", "play")}
check("P1 three pictures, 480 x 288, drawn from these bytes: the home screen, a page of the menus, the boot animation", all(got[v][:2] == (200, "image/png") and Image.open(io.BytesIO(got[v][2])).size == (480, 288)
      and small(got[v][2]) == core.picture(SCREEN, v).convert("RGB").tobytes() for v in ("home", "menus", "boot")) and len({small(got[v][2]) for v in ("home", "menus", "boot")}) == 3, str({v: g[:2] for v, g in got.items()}))
top = Image.open(io.BytesIO(got["home"][2])).convert("RGB").resize((160, 96), 0).crop((0, 0, 100, 65)).tobytes()
check("P1 the home picture of the backup, at its place", top == core.pictures.image(REF[M.HOME.start:M.HOME.end], 160, 65).convert("RGB").crop((0, 0, 100, 65)).tobytes())
film, shown = Image.open(io.BytesIO(got["play"][2])), boots.film(SCREEN[M.BOOT.start:])
times = [film.seek(i) or film.info["duration"] for i in range(film.n_frames)]
off = max(abs(a - b) for a, b in zip(film.convert("RGB").tobytes(), shown[-1][0].convert("RGB").tobytes()))
check("P1 and the animation, as the screen will play it: its pictures, for as long, until its last one", got["play"][:2] == (200, "image/gif") and 5 < film.n_frames <= len(shown) and abs(sum(times) - sum(ms for _, ms in shown)) <= 10 and off < 40,
      "%s of %s pictures, %s ms of %s, %s off" % (film.n_frames, len(shown), sum(times), sum(ms for _, ms in shown), off))
check("P1 without a view: its home screen, for the page that follows the write", look()[2] == got["home"][2])
made = dict(panel.items[ready["id"]]["looks"])
check("P1 each one is drawn once", set(made) == {"home", "menus", "boot", "play"} and [look(v)[2] for v in made] == [data for data, _ in made.values()] and all(panel.items[ready["id"]]["looks"][v] is made[v] for v in made))
check("P1 nothing else can be looked at that way", [look(v)[0] for v in ("all", "..%2Fhome", "payload")] == [404] * 3 and look("home", "0123456789ab")[0] == 404)
check("P1 a GET prepares nothing, and drops nothing", [req("GET", p)[0] for p in ("/api/repair", "/api/screen/drop")] == [404, 404])
refused = [req(m, p, {} if m == "POST" else None, token="")[0] for m, p in (("POST", "/api/repair"), ("POST", "/api/screen/drop"), ("GET", "/api/preview/%s?view=home" % ready["id"]))]
refused += [req("POST", p, {}, Origin="https://example.org")[0] for p in ("/api/repair", "/api/screen/drop")]
check("P1 another website gets none of it", refused == [403] * 5, str(refused))
again = post("/api/repair")
got = post("/api/job", {"kind": "repair", "id": ready["id"], "plug": now["keyboard"]["plug"]})
check("P1 looked at again, in another window for instance: only that one can be sent", again["id"] != ready["id"] and got["error"] == "file_again" and look("home")[0] == 404 and look("home", again["id"])[0] == 200 and not writes(kb), str(got))
got = [post("/api/job", {"kind": kind, "id": item})["error"] for kind, item in (("repair", ""), ("theme", again["id"]), ("home", again["id"]))]
check("P1 it is a repair, and nothing else", got == ["file_again"] * 3 and panel.job is None, str(got))

# ---------------------------------------------------------------- P2 without the whole backup there is no repair
panel._reference = REF[:fake.g.MENUS_END]
s, got = status()["reference"], post("/api/repair")
check("P2 a backup that stops before the boot animation: said, and refused", s == "menus" and got["error"] == "no_reference", str((s, got)))
got = send(item=again["id"])
check("P2 what was ready is still the whole backup", got["state"] == "done" and bytes(kb.flash[:M.BOOT.end]) == SCREEN, str(got))
panel._reference, panel._reference_error = None, "no backup in this folder"
s, got = status()["reference"], post("/api/repair")
check("P2 no backup at all: the same", s is None and got["error"] == "no_reference", str((s, got)))
panel._reference, panel._reference_error = fake.REFERENCE, None
ready = post("/api/repair")
check("P2 a backup in which there is no animation: that picture is missing, the others are there", [look(v)[0] for v in ("home", "menus", "boot", "play")] == [200, 200, 404, 404])
panel._reference = REF

# ---------------------------------------------------------------- P3 sent: what was looked at, and nothing else
one, two = new(), new()
plugged(one)
post("/api/job", {"kind": "repair"})                       # the older page: one click, without looking
older = ended()
plugged(two)
ready = post("/api/repair")
job = send(item=ready["id"])
check("P3 the same bytes as the older page, frame by frame", job["state"] == older["state"] == "done" and one.fingerprint == two.fingerprint and writes(two) == writes(one) == [PAGES], str((job, writes(two))))
check("P3 they are the backup's, up to the GIF of the user: that one stays", bytes(two.flash[:M.BOOT.end]) == SCREEN and bytes(two.flash[M.GIF.start:M.GIF.start + 8192]) == b"GIF!" * 2048 and not two.faults, str(two.faults))
check("P3 followed step by step: one restart, a check, 960 pages", [s["id"] for s in job["steps"]] == ["restart", "check", "screen"] and {s["state"] for s in job["steps"]} == {"done"} and job["steps"][2]["done"] == job["steps"][2]["total"] == 960
      and (job["kind"], job["item"], job["parts"], job["name"], job["gif_sent"]) == ("repair", ready["id"], [], None, False), str(job))

kb = new()
plugged(kb)
ready, plug = post("/api/repair"), status()["keyboard"]["plug"]
plugged(new(version=0x0104))
got = send(item=ready["id"], plug=plug)
check("P3 another keyboard took its place since: refused, nothing is sent to it", got["error"] == "risk_changed" and not writes(usb.plugged[0]) and not writes(kb), str(got))
plugged(kb)
close = kb._op_02
panel.state.data.pop("original")                           # a repair went through above, on the same model
kb._op_02 = lambda p, n, r: setattr(kb, "opened", None) or setattr(kb, "job", None) or False if kb.job and kb.job["what"] == "screen" else close(p, n, r)
job = send(item=ready["id"])
check("P3 the end is not confirmed: an error, whatever the number of pages, and nothing waits", job["state"] == "error" and job["error"] == "write_failed" and job["steps"][2]["done"] == 960 and status()["pending"] == [], str(job))
check("P3 the panel does not believe that it is there", not panel.state.original())
kb._op_02 = close
kb.restart()
kb.faults.clear()
check("P3 the same one can be sent again", send(item=ready["id"])["state"] == "done" and panel.state.original() and not kb.faults, str(kb.faults))
usb.restarts = False
panel.session.wait = lambda task, seconds: task.wait(0.01)
n = len(kb.sent)
got = post("/api/job", {"kind": "repair", "id": ready["id"], "plug": status()["keyboard"]["plug"]})
for _ in range(400):
    if panel.job.phase == "cycle_off":
        break
    time.sleep(0.005)
post("/api/job/cancel")
job = ended()
check("P3 given up before the restart: nothing was written", job["state"] == "cancelled" and len(kb.sent) == n and [s["state"] for s in job["steps"]] == ["cancelled", "waiting", "waiting"], str(job))
usb.restarts, panel.session.wait = True, fake.no_wait

# ---------------------------------------------------------------- P4 the locks of the screen, before anything is asked or sent
for name, kb, error, no, yes in (("V1.17, a firmware nobody validated", new(clock=True), "not_validated", "", "RISQUE"), ("a Womier SK80", new(vid=0x05AC, pid=0x024F, version=0x0108), "foreign_art", "RISQUE", "REMPLACER"),
                                 ("a Frieren Edition", new(pid=0x54EB, version=0x0101), "frieren", "RISQUE", "REMPLACER"), ("a keyboard nobody knows", new(vid=0x1234, pid=0x5678, version=0x0101), "risk_needed", "", "REMPLACER")):
    plugged(kb)
    ready = post("/api/repair")
    job, key = send(item=ready["id"]), status()["keyboard"]["key"]
    check("P4 %s: the repair can be looked at, not sent. Refused before the restart" % name, look("home")[0] == 200 and job["state"] == "error" and job["error"] == error and {s["state"] for s in job["steps"]} == {"waiting"} and not writes(kb), str(job))
    if no:
        got = post("/api/risk", {"word": no, "key": key})
        check("P4 %s is not the word" % no, got["error"] == "risk_word" and send(item=ready["id"])["error"] == error and not writes(kb), str(got))
    got = post("/api/risk", {"word": yes, "key": key})
    job = send(item=ready["id"])
    check("P4 %s: accepted, then sent" % yes, got["ok"] and job["state"] == "done" and job["risk"] == {"RISQUE": "risk", "REMPLACER": "replace"}[yes] and writes(kb) == [PAGES] and bytes(kb.flash[:M.BOOT.end]) == SCREEN and not kb.faults, str((got, job)))
kb = new(vid=0x1234, pid=0x5678, version=0x0101)
panel.clear_risk()
plugged(kb)
post("/api/risk", {"word": "RISQUE", "key": status()["keyboard"]["key"]})
job = send()
check("P4 RISQUE opens that keyboard, not its screen", job["error"] == "foreign_art" and not writes(kb), str(job))

# ---------------------------------------------------------------- P5 what the panel knows afterwards
kb = new(clock=True)
plugged(kb)
post("/api/risk", {"word": "RISQUE", "key": status()["keyboard"]["key"]})
file("home", "moi.png")
file("boot", "onde.gif")
post("/api/features/clock/draft", {"data": {"on": True, "idle_s": 120, "off_s": 900, "night_on": 21, "night_off": 7}})
now, payload = screen(theme="studio", lang="fr", home="file", boot="file")
send("theme", now["item"])
d = panel.state.data
check("P5 before: a theme, his picture, his animation and the clock", (d["theme"]["id"], d["home"]["active"], d["boot"]["name"]) == ("studio", True, "onde.gif") and state("clock")["held"] is not None and state("home")["known"] == {"name": "Studio", "has": True}
      and not panel.state.original() and status()["home"]["active"], str(d))
kb.sent.clear()
job = send()
s = {n: state(n) for n in ("theme", "home", "boot", "clock")}
check("P5 repaired: nothing of them is said to be there any more, the clock is asked to the keyboard", job["state"] == "done" and all(s[n]["held"] is None and not s[n]["pending"] for n in s) and status()["theme"] is None and not status()["home"]["active"] and "04 CB" in kb.sent, str({n: s[n]["held"] for n in s}))
check("P5 its menus are known all the same: the ones of a GK600, that no theme has drawn", panel.state.original() and all(s[n]["known"] == {"name": None, "has": False} for n in ("home", "clock")), str({n: s[n].get("known") for n in s}))
file("home", "moi.png")
now, payload = screen(home="file")
check("P5 a picture of his own, over them: they stay, and it is not said that something is lost", now["parts"]["theme"] == {"from": "kept", "name": None} and now["parts"]["home"]["from"] == "file" and payload[:M.HOME.start] == REF[:M.HOME.start] == bytes(kb.flash[:M.HOME.start]), str(now["parts"]))
check("P5 the clock cannot be drawn without a theme: it is not in it", now["included"] == ["home"] and now["parts"]["clock"]["from"] is None, str(now["parts"]))
file("boot", "onde.gif")
now, payload = screen(home="kept", boot="file")
check("P5 his animation alone: the picture of the backup is what this keyboard has", {n: p["from"] for n, p in now["parts"].items()} == {"theme": "kept", "home": "kept", "clock": "backup", "boot": "file"} and payload[:M.HOME.end] == bytes(kb.flash[:M.HOME.end]), str(now["parts"]))
now, _ = screen(home="file", boot="kept")
send("theme", now["item"])
check("P5 his picture is there: the menus are still the original ones", panel.state.original() and d is panel.state.data and d["home"]["active"] and state("home")["held"]["name"] == "moi.png" and state("home")["known"] == {"name": None, "has": False}, str(state("home")["known"]))
file("boot", "onde.gif")
now, payload = screen(home="kept", boot="file")
check("P5 and then the picture that is kept is his, not the backup's", now["parts"]["home"] == {"from": "kept", "name": "moi.png"} and now["parts"]["theme"] == {"from": "kept", "name": None} and payload[:M.HOME.end] == bytes(kb.flash[:M.HOME.end]), str(now["parts"]))
now, payload = screen(home="theme", boot="file")
check("P5 the backup's takes its place: that is said, his is lost", now["parts"]["home"] == {"from": "backup", "name": None} and payload[M.HOME.start:M.HOME.end] == REF[M.HOME.start:M.HOME.end] != bytes(kb.flash[M.HOME.start:M.HOME.end]), str(now["parts"]))
post("/api/screen/drop")
plugged(new(vid=0x1234, pid=0x9999, version=0x0101))
check("P5 another keyboard: nobody knows what its screen has", state("home")["known"] is None and not panel.state.original())
plugged(new(version=0x0122))
check("P5 the same model with a newer firmware: it was just updated, its screen is the same", state("home")["known"] == {"name": None, "has": False})
plugged(kb)
check("P5 the first one is back: it is known again, and after a restart of the panel too", state("home")["known"] == {"name": None, "has": False} and core.Store(panel.state.folder).original())
post("/api/risk", {"word": "RISQUE", "key": status()["keyboard"]["key"]})
now, _ = screen(theme="neon", lang="en")
send("theme", now["item"])
check("P5 a theme takes their place: they are not there any more", not panel.state.original() and "original" not in panel.state.data and state("home")["known"]["name"] == "Neon", str(panel.state.data.get("original")))
post("/api/job", {"kind": "repair"})
ended()
check("P5 after the older page's own repair, the panel knows the same", panel.state.original() and state("theme")["held"] is None and state("home")["known"] == {"name": None, "has": False})

# ---------------------------------------------------------------- P6 what waits for the screen, dropped at once
file("home", "moi.png")
file("boot", "onde.gif")
file("gif", "onde.gif")
post("/api/features/clock/draft", {"data": {"on": True, "idle_s": 60, "off_s": 900, "night_on": 21, "night_off": 7}})
post("/api/features/settings/draft", {"data": dict(state("settings")["data"], sleep=3)})
now, payload = screen(theme="studio", lang="fr", home="file", boot="file")
got = [req("GET", p)[1] for p in ("/api/features/boot/picture?view=play", "/api/preview/%s?view=play" % now["item"], "/api/features/boot/picture?view=play", "/api/preview/%s?view=menus" % now["item"])]
check("P6 a draft can be looked at the same way as the repair, without upsetting what its features show", [g[0] for g in got] == ["image/gif"] * 3 + ["image/png"] and got[0] == got[2] and small(got[3][1]) == core.picture(payload, "menus").convert("RGB").tobytes(), str([g[0] for g in got]))
waited, n = status()["pending"], len(kb.sent)
seen, touch = [], panel.board.touch


def peek(name):
    """What another window would see at that very moment, if it could."""
    other = threading.Thread(target=lambda: seen.append({k for k, s in panel.board.states().items() if s["pending"]}))
    other.start()
    other.join(0.05)
    touch(name)


panel.board.touch = peek
got = post("/api/screen/drop")
panel.board.touch = touch
time.sleep(0.2)
s = {name: state(name) for name in ("theme", "home", "boot", "gif", "clock")}
check("P6 the theme, his files and the clock: nothing of the screen waits any more, all of it at once", set(waited) == {"theme", "home", "boot", "clock", "gif", "settings"} and got == {"ok": True} and set(status()["pending"]) == {"gif", "settings"}
      and s["theme"]["prepared"] is None and now["item"] not in panel.items, str((waited, status()["pending"])))
check("P6 whoever looks meanwhile sees all of it, or nothing", len(seen) >= 5 and all(x in ({"gif", "settings"}, set(waited)) for x in seen), str(seen))
check("P6 his files are still there, ready to be taken again; his GIF still waits", s["home"]["prepared"]["name"] == "moi.png" and s["boot"]["prepared"]["name"] == "onde.gif" and s["gif"]["pending"] and s["gif"]["prepared"]["name"] == "onde.gif"
      and screen(home="file")[0]["files"]["home"] == s["home"]["prepared"]["item"], str({k: v.get("prepared") for k, v in s.items()}))
check("P6 the keyboard is not told", len(kb.sent) == n, str(kb.sent[n:]))
post("/api/screen/drop")
check("P6 nothing waits: nothing to drop, and no error", post("/api/screen/drop") == {"ok": True} and set(status()["pending"]) == {"gif", "settings"})
post("/api/features/settings/draft", {"data": None})
post("/api/features/gif/draft", {"data": None})

# ---------------------------------------------------------------- P7 the screen has changed under a draft that waits
kb = new()
plugged(kb)
send("theme", screen(theme="studio", lang="fr")[0]["item"])
gate, slow = threading.Event(), kb.write_page


def held(page):
    gate.wait(20)
    slow(page)


def meanwhile(kind, item, change):
    """A write that has begun, something done before its end, then its end."""
    gate.clear()
    kb.write_page = held
    post("/api/job", {"kind": kind, "id": item, "plug": status()["keyboard"]["plug"]})
    for _ in range(2000):
        if panel.job.phase == "write":
            break
        time.sleep(0.005)
    out = change()
    gate.set()
    job = ended()
    kb.write_page = slow
    return out, job


file("home", "moi.png")
neon = panel.prepare_theme("neon", "fr", boot=False, with_gif=False)
was, job = meanwhile("theme", neon["id"], lambda: screen(home="file"))
now = state("theme")["prepared"]
check("P7 a picture chosen while another theme is being written: prepared with the older one, and once more at the end, with what is there", job["state"] == "done" and was[0]["parts"]["theme"] == {"from": "kept", "name": "Studio"}
      and now["item"] != was[0]["item"] and now["parts"]["theme"] == {"from": "kept", "name": "Néon"} and now["parts"]["home"]["from"] == "file" and status()["pending"] == ["home"], str((was[0]["parts"], now["parts"])))
send("theme", now["item"])
check("P7 sent: that theme stays", bytes(kb.flash[:384 * 4096]) == th.compose(REF, th.find("neon"), "fr", panel.items[now["files"]["home"]]["layer"])[:384 * 4096] and panel.state.data["theme"]["id"] == "neon")
file("home", "moi.png")
was, job = meanwhile("repair", post("/api/repair")["id"], lambda: screen(home="file"))
now = state("theme")["prepared"]
check("P7 the same during a repair: the older theme does not come back with his picture", job["state"] == "done" and was[0]["parts"]["theme"]["name"] == "Néon" and now["parts"]["theme"] == {"from": "kept", "name": None}
      and panel.items[now["item"]]["payload"][:M.HOME.start] == REF[:M.HOME.start] and status()["pending"] == ["home"], str((was[0]["parts"], now["parts"])))
now, _ = screen(theme="sakura", lang="fr", home="file")
job = send()
check("P7 a theme that waits owes nothing to what was there: it is left as it is", now["device"] is None and state("theme")["prepared"]["item"] == now["item"] and status()["pending"] == ["theme", "home"], str(status()["pending"]))
post("/api/screen/drop")
one = panel.prepare_theme("studio", "fr", boot=False, with_gif=False)
send()
check("P7 neither is what the older page prepared: that one belongs to it", state("theme")["prepared"]["item"] == one["id"])
post("/api/screen/drop")
now, _ = screen(home="file")
real, panel._again = panel._again, lambda *a, **k: 1 / 0
job = send()
panel._again = real
check("P7 something goes wrong there: the write is a success all the same, and the log says what", job["state"] == "done" and any("ZeroDivisionError" in line for line in panel.lines) and panel.state.original(), str(job))
post("/api/screen/drop")

# ---------------------------------------------------------------- P8 what the maintenance page reads
kb = new(clock=True)
plugged(kb)
key = status()["keyboard"]["key"]
panel.clear_risk()
check("P8 no permission yet", status()["keyboard"]["risk"] is None and status()["features"]["theme"]["locked"] == "risk")
post("/api/risk", {"word": "risque", "key": key})
check("P8 a permission is active: which one", status()["keyboard"]["risk"] == "risk" and status()["features"]["theme"]["locked"] is None)
sk80 = new(vid=0x05AC, pid=0x024F, version=0x0108)
usb.plug(sk80)
first = status()["keyboard"]
check("P8 another keyboard: the permission was not for that one, from the first answer on", first["name"] != "MSI FORGE GK600 TKL WIRELESS (USB)" and first["risk"] is None, str(first))
post("/api/risk", {"word": "remplacer", "key": first["key"]})
usb.conf = ["GK600.exe"]                                   # MSI's software holds it: the panel does not talk to it
usb.plug(kb)
now = status()
check("P8 the same when another program holds the keyboard that came", now["conflicts"] == ["GK600.exe"] and now["keyboard"]["risk"] is None, str(now["keyboard"]))
usb.conf = []
status()
post("/api/risk", {"word": "risque", "key": key})
got = post("/api/risk/clear")
check("P8 the locks again, in one click: nothing goes to the keyboard", got["ok"] and status()["keyboard"]["risk"] is None and status()["features"]["theme"]["locked"] == "risk")
panel.lines = ["%02d:%02d:%02d line %d" % (i // 3600, i // 60 % 60, i % 60, i) for i in range(300)]
n = len(kb.sent)
lines = req("GET", "/api/log")[1]["lines"]
check("P8 the log: its last 120 lines, in their order, and nothing is asked to the keyboard", len(lines) == 120 and lines == panel.lines[-120:] and lines[-1].endswith("line 299") and len(kb.sent) == n, str(len(lines)))
check("P8 it is not for another website", req("GET", "/api/log", token="")[0] == 403)
s = status()
about = s["keyboard"]["report_url"]
check("P8 a report says which keyboard, which firmware, which panel; it has no line of the log in it", about.startswith(fake.P.REPO + "/issues/new?") and "V1.17" in about and s["version"] in about and "line+299" not in about and "line%20299" not in about)
check("P8 three versions that are not the same thing", s["version"] == fake.P.__version__ != s["update"]["current"] == fake.P.RELEASE and s["keyboard"]["firmware"] == "V1.17", str((s["version"], s["update"]["current"])))
check("P8 nothing the keyboards did not expect", not kb.faults and not sk80.faults, str(kb.faults + sk80.faults))

server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
