#!/usr/bin/env python3
"""
test_gif.py - the GIF of the screen: what the user's file becomes, never more than the keyboard can hold, how it is
prepared again with other options, and the one write that puts it on the keyboard, alone. The header itself is checked
against the firmware in panneau/tests/test_gif_playback.py.
On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_gif.py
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
import gk600_gif as older  # noqa: E402
from gk600.core import pictures  # noqa: E402
from gk600.features.gif import feature as F  # noqa: E402
from gk600.features.gif import stream  # noqa: E402

results = []
work = tempfile.mkdtemp(prefix="gk600_gif_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def animation(name, colours, ms=50, size=(160, 96), mode="RGB", **options):
    """A file with one picture for each colour. ms: one time, or one for each."""
    path = os.path.join(work, name)
    ims = [Image.new(mode, size, c) for c in colours]
    ims[0].save(path, **(dict(options, save_all=True, append_images=ims[1:], duration=ms, loop=0) if len(ims) > 1 else options))
    return path


def shades(n):
    return [(i % 256, (i * 7) % 256, (i * 31) % 256) for i in range(n)]


def refused(fn, code):
    try:
        fn()
    except ValueError as e:                                # a CoreError is one
        return getattr(e, "code", None) == code
    except Exception as e:
        return getattr(e, "code", None) == code
    return False


# ---------------------------------------------------------------- G1 the colours of the screen
every = b"".join(bytes((v & 255, v >> 8)) for v in range(65536))
check("G1 the 65,536 colours of the screen come back as they were", pictures.rgb565(pictures.image(every, 256, 256)) == every)
red, green, blue = (pictures.rgb565(Image.new("RGB", (1, 1), c)) for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255)))
check("G1 red, green and blue, low byte first", (red, green, blue) == (b"\x00\xf8", b"\xe0\x07", b"\x1f\x00"), str((red, green, blue)))

# ---------------------------------------------------------------- G2 what a file becomes
data, info = F.encode(animation("a.gif", shades(24), 100))
check("G2 24 pictures: 24 on the screen, their time kept", info == {"frames_in": 24, "frames": 24, "slots": 24, "max": 255, "loop_s": 2.4, "file_s": 2.4} and data[0] == 24, str(info))
check("G2 the pages of 04 72 and nothing else", stream.check_stream(data) == len(data) // 4096 == -(-(256 + 24 * 30720) // 4096))
data, info = F.encode(animation("long.gif", shades(300), 50))
check("G2 300 pictures: 255, picked evenly, the whole time kept", (info["frames_in"], info["frames"], info["slots"]) == (300, 255, 255) and data[0] == 255 and abs(info["loop_s"] - 15.0) < 0.2, str(info))
check("G2 they still end before the end of the memory", stream.SLOT_ADDR + len(data) <= stream.CHIP_END)
data, info = F.encode(animation("slow.gif", shades(3), 2000))
check("G2 a picture that stays 2 s: several times in a row, it keeps its time", (info["frames"], info["slots"], info["loop_s"]) == (3, 12, 6.0), str(info))
data, info = F.encode(animation("slow_long.gif", shades(100), 1200))
check("G2 too many places that way: fewer pictures, never more than 255 places, the time kept", info["slots"] <= 255 and info["frames"] < 100 and data[0] == info["slots"] and abs(info["loop_s"] - 120) < 1, str(info))
data, info = F.encode(animation("too_slow.gif", shades(100), 2000))
check("G2 longer than the screen can play: cut, and both times are told", (info["file_s"], info["loop_s"]) == (200.0, 51.0) and info["slots"] <= 255, str(info))
data, info = F.encode(animation("one.png", [(10, 200, 90)], size=(400, 100)))
check("G2 a single picture is a GIF of one", (info["frames_in"], info["slots"]) == (1, 1) and data[0] == 1, str(info))
top = pictures.image(stream.playback(data)[0][0])
check("G2 a wide one: whole, with black above and below", top.getpixel((80, 5)) == (0, 0, 0) and sum(top.getpixel((80, 48))) > 200)
top = pictures.image(stream.playback(F.encode(os.path.join(work, "one.png"), fill=True)[0])[0][0])
check("G2 or cut to fill the screen", sum(top.getpixel((80, 2))) > 200 and sum(top.getpixel((2, 48))) > 200)
clear = animation("clear.png", [(255, 0, 0, 0)], mode="RGBA")
check("G2 what is transparent is black", pictures.image(stream.playback(F.encode(clear)[0])[0][0]).getpixel((50, 50)) == (0, 0, 0))
webp = animation("b.webp", shades(5), 80)
check("G2 an animated WebP too", F.encode(webp)[1]["frames_in"] == 5)
with open(os.path.join(work, "no.gif"), "wb") as f:
    f.write(b"GIF89a but not really")
check("G2 not a picture: refused, with its code", refused(lambda: F.encode(os.path.join(work, "no.gif")), "bad_file"))
frame = (bytes(30720), 100)
check("G2 0 or 256 pictures never become pages", refused(lambda: stream.build_stream([]), "internal") and refused(lambda: stream.build_stream([frame] * 256), "internal"))
whole = stream.build_stream([frame] * 3)
check("G2 pages that do not match their header are not sent", refused(lambda: stream.check_stream(whole + bytes(4096)), "internal") and refused(lambda: stream.check_stream(whole[:-4096]), "internal")
      and refused(lambda: stream.check_stream(b""), "internal") and refused(lambda: stream.check_stream(whole[:1] + bytes(3) + whole[4:]), "internal"))
check("G2 the older script does the same thing, with the same names", older.build_stream is stream.build_stream and older.plan is stream.plan and older.MAX_FRAMES == 255)


# ---------------------------------------------------------------- G3 from the file to the keyboard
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

    def send(self, path, fill=0):
        with open(path, "rb") as f:
            return self.req("POST", "/api/file?kind=gif&fill=%d" % fill, raw=f.read(), **{"X-File-Name": os.path.basename(path)})

    def state(self):
        return self.req("GET", "/api/features/gif")[1]["state"]


kb = fake.FakeKeyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.req("GET", "/api/status")
s = c.state()
check("G3 nothing chosen: nothing is ready", s["prepared"] is None and s["status"] == "unread" and not s["pending"], str(s))
code, got = c.send(os.path.join(work, "a.gif"))
s = c.state()
check("G3 a file: ready, waiting, one change", code == 200 and s["prepared"]["item"] == got["id"] and s["prepared"]["name"] == "a.gif" and (s["status"], s["changes"]) == ("pending", 1), str(s))
check("G3 with everything the page says about it", s["prepared"]["info"] == dict(F.encode(os.path.join(work, "a.gif"))[1], pages=181, minutes=got["info"]["minutes"]) and s["prepared"]["options"] == {"fill": False}, str(s["prepared"]))
code, preview = c.req("GET", "/api/preview/" + got["id"])
shown = Image.open(io.BytesIO(preview))
check("G3 the preview plays what the screen will play", (shown.format, shown.size, shown.n_frames) == ("GIF", (480, 288), 24))
code, again = c.req("POST", "/api/features/gif/prepare", {"fill": True})
check("G3 other options: the same file again, under another number", code == 200 and again["state"]["prepared"]["item"] != got["id"] and again["state"]["prepared"]["name"] == "a.gif"
      and again["state"]["prepared"]["options"] == {"fill": True}, str(again)[:300])
check("G3 what was ready before is not any more: it cannot be sent by mistake", c.req("POST", "/api/job", {"kind": "gif", "id": got["id"]})[1]["error"] == "file_again" and not kb.sent)
ready = c.state()["prepared"]["item"]
for what, body in (("an option that does not exist", {"size": 3}), ("a value that is not one", {"fill": "perhaps"})):
    code, got = c.req("POST", "/api/features/gif/prepare", body)
    check("G3 %s: refused, what is ready stays" % what, code == 400 and c.state()["prepared"]["item"] == ready, str(got))
code, got = c.send(os.path.join(work, "no.gif"))
check("G3 a file that cannot be read: refused, what is ready stays", got["error"] == "bad_file" and c.state()["prepared"]["item"] == ready, str(got))
code, got = c.req("POST", "/api/features/gif/draft", {"data": {"item": "x", "name": "y"}})
check("G3 the page cannot say that a file is ready: only the panel can", code == 400 and c.state()["prepared"]["item"] == ready, str(got))

plug = c.req("GET", "/api/status")[1]["keyboard"]["plug"]
code, got = c.req("POST", "/api/job", {"kind": "gif", "id": ready, "plug": plug + 1})
check("G4 for another keyboard than the one on the cable: refused, not a word to it", got["error"] == "risk_changed" and not kb.sent and not (panel.job and panel.job.active), str(got))
before = bytes(kb.flash[:stream.SLOT_ADDR])
code, got = c.req("POST", "/api/job", {"kind": "gif", "id": ready, "plug": plug})
for _ in range(200):
    if not panel.job.active:
        break
    time.sleep(0.05)
job, data = panel.job.snapshot(), panel.items[ready]["stream"]
check("G4 sent: one step, all its pages, done", code == 200 and [(x["id"], x["state"]) for x in job["steps"]] == [("gif", "done")] and job["state"] == "done" and job["done"] == job["total"] == len(data) // 4096, str(job))
check("G4 the job says what it was", job["item"] == ready and job["name"] == "a.gif" and job["lang"] is None, str(job))
check("G4 04 72 and nothing else, without a restart", [x for x in kb.sent if x.startswith(("04 38", "04 72"))] == ["04 72 x%d" % (len(data) // 4096)] and not kb.faults, str(kb.sent))
check("G4 it is where the keyboard plays it, and the menus were not touched", bytes(kb.flash[stream.SLOT_ADDR:stream.SLOT_ADDR + len(data)]) == data and bytes(kb.flash[:stream.SLOT_ADDR]) == before)
s = c.state()
check("G4 nothing is waiting any more, the panel remembers what it sent", not s["pending"] and s["held"]["name"] == "a.gif" and s["status"] == "saved", str(s))
c.send(os.path.join(work, "one.png"))
code, got = c.req("POST", "/api/features/gif/draft", {"data": None})
check("G4 dropped: nothing is ready", code == 200 and got["state"]["prepared"] is None and not got["state"]["pending"] and not panel.items
      and c.req("POST", "/api/features/gif/prepare", {"fill": True})[1]["error"] == "file_again")

server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
