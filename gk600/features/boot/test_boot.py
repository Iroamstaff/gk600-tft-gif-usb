#!/usr/bin/env python3
"""
test_boot.py - the user's own boot animation: what his file becomes, never more than the 72 slots of the keyboard, what the
page shows of it (read back from the very bytes that are ready), and the write that puts it on the keyboard, with everything
that stands before it in the memory. What goes with it in the same write is checked in panneau/tests/test_draft.py, and how
the firmware plays it in restauration/tests/test_boot_animation.py.
On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_boot.py
"""

import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
from PIL import Image  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_boot_animation as older  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600.core import code_of, pictures  # noqa: E402
from gk600.features.boot import area  # noqa: E402
from gk600.features.boot import feature as F  # noqa: E402
from gk600.hw import memmap  # noqa: E402

results = []
work = tempfile.mkdtemp(prefix="gk600_boot_")
FRAME = memmap.FRAME


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def animation(name, n, ms=50, size=(160, 96)):
    """n pictures, each of its own colour. ms: one time, or one for each."""
    path = os.path.join(work, name)
    ims = [Image.new("RGB", size, ((i * 8) % 256, (i * 56) % 256, (i * 24) % 256)) for i in range(n)]
    ims[0].save(path, **(dict(save_all=True, append_images=ims[1:], duration=ms, loop=0) if n > 1 else {}))
    return path


def refused(fn, code):
    try:
        fn()
        return False
    except Exception as e:
        return code_of(e) == code


# ---------------------------------------------------------------- B1 what a file becomes
check("B1 its place: up to the GIF's, 72 slots and not one more", (area.ADDR, area.MAX_SLOTS) == (memmap.BOOT.start, 72) and area.ADDR + area.HDR_SIZE + 72 * FRAME <= memmap.GIF.start < area.ADDR + area.HDR_SIZE + 73 * FRAME)
data, info = area.encode(animation("a.gif", 20))
check("B1 20 pictures of 50 ms: one slot each, and one more for the first: it waits for the backlight", info == {"frames_in": 20, "frames": 20, "slots": 21, "max": 72, "seconds": 2.5, "file_s": 1.0, "cut": False} and data[0] == 21, str(info))
times = [ms for _, ms in area.playback(data)]
check("B1 how long each one stays, as the firmware reads it: 50 ms, the wait, their own time, then a second", times == [50, 500] + [50] * 18 + [1000] and len(data) == 256 + 21 * FRAME, str(times))
data, info = area.encode(animation("long.gif", 100))
check("B1 100 pictures: 71 picked evenly, 72 slots, the whole time kept", (info["frames_in"], info["frames"], info["slots"]) == (100, 71, 72) and abs(info["seconds"] - (100 * 50 + 500 - 50 + 1000 - 50) / 1000) < 0.3, str(info))
data, info = area.encode(animation("slow.gif", 5, 1200))
check("B1 a picture that stays 1.2 s takes three slots, and keeps its time", info["frames"] == 5 and info["slots"] == 1 + 4 + 3 * 3 + 1 and [ms for _, ms in area.film(data)][1:4] == [1200] * 3, str((info, [ms for _, ms in area.film(data)])))
data, info = area.encode(animation("very_slow.gif", 20, 1500))
check("B1 never more than 72 slots, however long the pictures stay; the whole time is kept", info["slots"] <= 72 and data[0] == info["slots"] and abs(info["seconds"] - info["file_s"]) < 1 and not info["cut"], str(info))
data, info = area.encode(animation("endless.gif", 90, 1000))
check("B1 longer than the keyboard can play: as many pictures as there is room for, half a second each, and both times are told", info["slots"] == 72 and info["frames"] == 70 and info["cut"] and info["file_s"] == 90.0 and 35 < info["seconds"] < 38, str(info))
data, info = area.encode(animation("two_long.gif", 2, 60000))
check("B1 even two pictures of a minute", info["slots"] <= 72 and info["frames"] == 2 and info["cut"], str(info))
data, info = area.encode(animation("last.gif", 10, [100] * 9 + [5000]))
check("B1 the last picture stays a second, whatever its own time: nothing is said to be too long for that", (info["seconds"], info["file_s"], info["cut"]) == (2.4, 5.9, False), str(info))
data, info = area.encode(animation("one.png", 1))
check("B1 a single picture: one slot, three seconds", (info["slots"], info["seconds"]) == (1, 3.0) and area.playback(data)[0][1] == 3000, str(info))
wide = animation("wide.gif", 3, size=(320, 96))
top = [pictures.image(area.playback(area.encode(wide, fill)[0])[-1][0]).getpixel((80, 5)) for fill in (False, True)]
check("B1 a wide one: whole with black above, or cut to fill the screen", top[0] == (0, 0, 0) and sum(top[1]) > 100, str(top))
with open(os.path.join(work, "no.gif"), "wb") as f:
    f.write(b"GIF89a but not really")
check("B1 not an animation: refused, with its code", refused(lambda: area.encode(os.path.join(work, "no.gif")), "bad_file"))
slot = (bytes(FRAME), 100)
check("B1 0 or 73 slots never become bytes", refused(lambda: area.build([]), "internal") and refused(lambda: area.build([slot] * 73), "internal") and area.build([slot] * 72)[0] == 72)
whole = area.build([slot] * 3)
check("B1 bytes that do not match their header are refused: the keyboard would show what comes after them", refused(lambda: area.playback(whole[:-1]), "check_failed")
      and refused(lambda: area.playback(bytes([73]) + bytes(255 + 73 * FRAME)), "check_failed") and refused(lambda: area.playback(b""), "check_failed") and refused(lambda: area.playback(bytes(FRAME)), "check_failed"))
check("B1 the older script does the same thing, with the same names", older.plan is area.plan and older.build_boot_area is area.build and older.MAX_FRAMES == 72
      and older.playback([slot] * 3) == area.playback(whole))


# ---------------------------------------------------------------- B2 from the file to what is ready
class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, raw=None, **headers):
        h = dict({"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token, "Content-Type": "application/json"}, **headers)
        k = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        k.request(method, path, body=raw if raw is not None else None if body is None else json.dumps(body).encode(), headers=h)
        r = k.getresponse()
        got, self.type = r.read(), r.getheader("Content-Type", "")
        k.close()
        return r.status, json.loads(got) if self.type.startswith("application/json") else got

    def send(self, name, fill=0):
        with open(os.path.join(work, name), "rb") as f:
            return self.req("POST", "/api/file?kind=boot&fill=%d" % fill, raw=f.read(), **{"X-File-Name": name})

    def state(self, name="boot"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def film(self):
        """[(picture, ms)] of what the page plays, or None."""
        code, got = self.req("GET", "/api/features/boot/picture?view=play")
        if code != 200 or self.type != "image/gif":
            return None
        im, out = Image.open(io.BytesIO(got)), []
        for i in range(im.n_frames):
            im.seek(i)
            out.append((im.convert("RGB"), im.info["duration"]))
        return out


def ended():
    for _ in range(300):
        if not panel.job.active:
            break
        time.sleep(0.05)
    return panel.job.snapshot()


def same_film(shown, data):
    """What the page plays is what these bytes hold: as many pictures, about the same colours, the same time in all."""
    real = area.film(data)
    return bool(shown) and len(shown) == len(real) and abs(sum(ms for _, ms in shown) - sum(ms for _, ms in real)) <= 10 and all(
        im.size == (160, 96) and max(abs(a - b) for p in ((3, 3), (80, 48), (150, 90)) for a, b in zip(im.getpixel(p), own.getpixel(p))) < 12 for (im, _), (own, _) in zip(shown, real))


kb = fake.FakeKeyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.req("GET", "/api/status")
s = c.state()
check("B2 nothing chosen: the one of the keyboard stays, there is nothing to play", s["prepared"] is None and s["draft"] is None and (s["source"], s["sources"]) == ("kept", ["file", "kept"]) and c.film() is None, str(s))
code, got = c.send("long.gif")
s = c.state()
check("B2 a file: ready, waiting, one change", code == 200 and s["prepared"]["name"] == "long.gif" and (s["status"], s["changes"], s["source"]) == ("pending", 1, "file"), str(s))
check("B2 how many of the 72 slots it takes is said, with what was left out", {k: s["prepared"]["info"][k] for k in ("slots", "max", "frames", "frames_in", "pages")} == {"slots": 72, "max": 72, "frames": 71, "frames_in": 100, "pages": 957}, str(s["prepared"]["info"]))
code, shown = c.req("GET", "/api/preview/" + got["id"])
im = Image.open(io.BytesIO(shown))
im.seek(im.n_frames - 1)
last = im.info["duration"]
check("B2 the older page plays it dark at first, then what follows, the home screen at the end", (im.format, im.size) == ("GIF", (480, 288)) and im.n_frames >= 72 and last == 2000, str((im.n_frames, last)))
code, ready = c.req("POST", "/api/screen", {"boot": "file"})
draft, item = c.state("theme")["prepared"], panel.items[ready["id"]]
mine = panel.items[c.state()["prepared"]["item"]]["layer"]
check("B2 alone in the draft: the bytes the older script writes", item["payload"] == older.build_payload(fake.REFERENCE, mine) and draft["info"]["pages"] == 957, str(draft["info"]))
check("B2 it says whose it is, and what the write goes over on its way", draft["parts"]["boot"] == {"from": "file", "name": "long.gif"} and draft["parts"]["theme"]["from"] == draft["parts"]["home"]["from"] == "backup"
      and draft["included"] == ["boot"] and draft["theme"] is None, str(draft["parts"]))
check("B2 what the page plays is made from the bytes that are ready", same_film(c.film(), item["payload"][area.ADDR:]))
own = panel.items[c.state()["prepared"]["item"]]
own["layer"] = mine[:-FRAME]
code, wrong = c.req("POST", "/api/screen", {"boot": "file"})
own["layer"] = mine
check("B2 bytes that are not what their header says never get in a write", (code, wrong["error"]) == (400, "check_failed") and c.state("theme")["prepared"]["item"] == ready["id"], str((code, wrong)))
s = c.state()
check("B2 the view gets all it says of it at once", s["draft"]["from"] == "file" and s["draft"]["info"]["slots"] == 72 and s["draft"]["sign"] == s["prepared"]["item"] and s["draft"]["item"] == ready["id"], str(s["draft"]))
code, again = c.req("POST", "/api/features/boot/prepare", {"fill": True})
now = c.state("theme")["prepared"]
check("B2 fitted another way: it takes the place of the one that was in the draft, at once", code == 200 and now["item"] != ready["id"] and now["files"]["boot"] == again["state"]["prepared"]["item"] and again["state"]["draft"]["sign"] == now["files"]["boot"]
      and ready["id"] not in panel.items, str(now["files"]))

# ---------------------------------------------------------------- B3 to the keyboard, over a theme it has
panel.start_job("theme", panel.prepare_theme("studio", "fr", boot=True, with_gif=False)["id"])
ended()
s = c.state()
check("B3 the one of a theme can be played too, from its own bytes", s["draft"]["from"] == "theme" and same_film(c.film(), bytes(kb.flash[area.ADDR:memmap.GIF.start])) and 0 < s["draft"]["info"]["slots"] <= 72, str(s["draft"]))
check("B3 sent with the theme: it is the one the panel remembers; the file still waits, it was not in it", s["held"]["name"] == "Studio" and s["pending"] and s["source"] == "file", str(s))
c.send("a.gif")
code, ready = c.req("POST", "/api/screen", {"boot": "file", "home": "kept"})
draft, item = c.state("theme")["prepared"], panel.items[ready["id"]]
mine = panel.items[c.state()["prepared"]["item"]]["layer"]
check("B3 his own over that theme: menus, icons and home picture are written again as they are", item["payload"] == older.build_payload(th.compose(fake.REFERENCE, th.find("studio"), "fr"), mine)
      and draft["parts"]["theme"] == draft["parts"]["home"] == {"from": "kept", "name": "Studio"}, str(draft["parts"]))
kb.sent.clear()
gif = bytes(kb.flash[memmap.GIF.start:])
code, got = c.req("POST", "/api/job", {"kind": "theme", "id": ready["id"], "plug": c.req("GET", "/api/status")[1]["keyboard"]["plug"]})
job = ended()
check("B3 sent: one 04 38 after one restart, named after the file", job["state"] == "done" and (job["kind"], job["name"], job["parts"]) == ("boot", "a.gif", ["boot"])
      and [x for x in kb.sent if x.startswith(("04 38", "04 72"))] == ["04 38 x%d" % (len(item["payload"]) // 4096)] and not kb.faults, str((job, kb.faults)))
check("B3 it is where the keyboard plays it, and the GIF was not touched", bytes(kb.flash[area.ADDR:area.ADDR + len(mine)]) == mine and bytes(kb.flash[memmap.GIF.start:]) == gif)
s = c.state()
check("B3 nothing waits any more", (s["status"], s["pending"]) == ("saved", False) and s["held"]["name"] == "a.gif" and c.req("GET", "/api/status")[1]["pending"] == [], str(s))
panel.prepare_screen(theme="neon", lang="fr", boot="kept")
check("B3 without one, the write stops before it: the one of the keyboard stays", len(panel.items[c.state("theme")["prepared"]["item"]]["payload"]) <= area.ADDR and c.state()["draft"]["from"] is None and c.film() is None)

server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
