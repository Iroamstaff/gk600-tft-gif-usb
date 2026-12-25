#!/usr/bin/env python3
"""
test_home.py - the user's own home picture: what becomes of his file, how it is prepared again another way, and the write
that puts it on the keyboard, with the menus it had before. What goes with it in the same write (a theme, a boot animation,
the clock) is checked in panneau/tests/test_draft.py.
On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file.

Usage:  python test_home.py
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
from PIL import Image, ImageDraw  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_home_picture as older  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600.core import pictures  # noqa: E402
from gk600.features.home import picture as F  # noqa: E402
from gk600.hw import memmap  # noqa: E402

results = []
work = tempfile.mkdtemp(prefix="gk600_home_")
BLUE, RED, GREEN, WHITE = (24, 60, 200), (200, 24, 24), (24, 140, 40), (255, 255, 255)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def save(im, name, **options):
    path = os.path.join(work, name)
    im.save(path, **options)
    return path


def corners(size, mode="RGB"):
    """Red and blue above, green and white below: which corner is which can be told after anything that was done to it, and no
    side is one plain colour, which would be taken for a margin."""
    im, (w, h) = Image.new(mode, size), size
    for k, colour in enumerate((RED, BLUE, GREEN, WHITE)):
        ImageDraw.Draw(im).rectangle((w // 2 * (k % 2), h // 2 * (k // 2), w, h), fill=colour + ((255,) if mode == "RGBA" else ()))
    return im


def near(a, b):
    return max(abs(x - y) for x, y in zip(a, b)) < 9


def seen(data):
    return pictures.image(data, F.W, F.H)


# ---------------------------------------------------------------- J1 what becomes of a file
check("J1 its place: 160 x 65, the top of the screen, 20 800 bytes", (F.W, F.H, F.SIZE) == (160, 65, 20800) == (older.PIC_W, older.PIC_H, older.PIC_SIZE))
exact = corners((160, 65))
data, info = F.load(save(exact, "exact.png"))
check("J1 a picture of that size is used as it is, dot for dot", data == pictures.rgb565(exact) and info == {"size": [160, 65], "drawn": [160, 65], "cut": False}, str(info))
raw = bytes(i % 251 for i in range(F.SIZE))
with open(os.path.join(work, "raw.bin"), "wb") as f:
    f.write(raw)
data, info = F.load(os.path.join(work, "raw.bin"))
check("J1 20 800 bytes: already in the screen's format", data == raw and info["size"] is None, str(info))
data, info = F.load(save(corners((1600, 900)), "wide.jpg", quality=95))
im = seen(data)
check("J1 a photo: whole, black on both sides, its proportions kept", info == {"size": [1600, 900], "drawn": [116, 65], "cut": False} and im.getpixel((5, 32)) == im.getpixel((155, 32)) == (0, 0, 0)
      and near(im.getpixel((40, 12)), RED) and near(im.getpixel((120, 12)), BLUE), str(info))
data, info = F.load(os.path.join(work, "wide.jpg"), fill=True)
im = seen(data)
check("J1 or filling its place, what does not go in is cut", info == {"size": [1600, 900], "drawn": [160, 65], "cut": True} and near(im.getpixel((2, 2)), RED) and near(im.getpixel((157, 62)), WHITE), str(info))
check("J1 same proportions: nothing to cut", F.load(save(corners((320, 130)), "double.png"), fill=True)[1]["cut"] is False)
data, info = F.load(save(corners((40, 20)), "small.png"))
im = seen(data)
check("J1 a small one keeps its size, in the middle", info["drawn"] == [40, 20] and near(im.getpixel((61, 24)), RED) and near(im.getpixel((98, 24)), BLUE)
      and {im.getpixel(p) for p in ((59, 30), (101, 30), (80, 21), (80, 43))} == {(0, 0, 0)}, str(info))
check("J1 ... unless it has to fill", F.load(os.path.join(work, "small.png"), fill=True)[1]["drawn"] == [160, 65])
logo = Image.new("RGB", (900, 700), WHITE)
logo.paste(corners((300, 100)), (300, 300))
data, info = F.load(save(logo, "logo.png"))
im = seen(data)
check("J1 a logo on a plain background: its margins go, it takes the place there is", info["drawn"][0] == 160 and near(im.getpixel((20, 20)), RED) and near(im.getpixel((140, 20)), BLUE), str(info))
clear = Image.new("RGBA", (160, 65), (0, 0, 0, 0))
clear.paste(corners((80, 65), "RGBA"), (0, 0))
im = seen(F.load(save(clear, "clear.png"))[0])
check("J1 what is transparent is black", im.getpixel((120, 30)) == (0, 0, 0) and near(im.getpixel((20, 10)), RED))
turned = corners((400, 100)).transpose(Image.Transpose.ROTATE_90)          # as the sensor saw it: 100 x 400
exif = Image.Exif()
exif[0x0112] = 6                                                          # to be turned a quarter to the right
data, info = F.load(save(turned, "phone.jpg", exif=exif, quality=95))
im = seen(data)
check("J1 a photo taken with the phone on its side: upright, as Windows shows it", info["size"] == [400, 100] and near(im.getpixel((30, 22)), RED) and near(im.getpixel((130, 22)), BLUE), str(info))
colours = {}
for mode, name in (("L", "grey.png"), ("P", "palette.png"), ("LA", "la.png"), ("CMYK", "print.jpg"), ("1", "ink.png")):
    colours[mode] = len(F.load(save(corners((300, 200)).convert(mode), name))[0])
check("J1 whatever the kind of picture", set(colours.values()) == {F.SIZE}, str(colours))
with open(os.path.join(work, "no.png"), "wb") as f:
    f.write(b"\x89PNG but not really")
try:
    F.load(os.path.join(work, "no.png"))
    code = None
except ValueError as e:
    code = str(e)
except Exception as e:
    code = getattr(e, "code", None)
check("J1 not a picture: refused, with its code", code == "bad_file", str(code))
check("J1 the older script does the same thing, with the same names", older.load_picture(os.path.join(work, "logo.png")) == F.load(os.path.join(work, "logo.png"))[0] and older.trim_borders is F.trim_borders)


# ---------------------------------------------------------------- J2 from the file to what is ready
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

    def send(self, name, fill=0):
        with open(os.path.join(work, name), "rb") as f:
            return self.req("POST", "/api/file?kind=home&fill=%d" % fill, raw=f.read(), **{"X-File-Name": name})

    def state(self, name="home"):
        return self.req("GET", "/api/features/" + name)[1]["state"]


def ended():
    for _ in range(300):
        if not panel.job.active:
            break
        time.sleep(0.05)
    return panel.job.snapshot()


def area(kb):
    return bytes(kb.flash[memmap.HOME.start:memmap.HOME.end])


kb = fake.FakeKeyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.req("GET", "/api/status")
s = c.state()
check("J2 nothing chosen: what the keyboard has stays, and the panel does not say what it is", s["prepared"] is None and s["held"] is None and s["known"] is None and s["draft"] is None
      and (s["source"], s["sources"]) == ("kept", ["file", "kept"]) and not s["pending"], str(s))
code, got = c.send("wide.jpg")
s = c.state()
check("J2 a file: ready, waiting, one change", code == 200 and s["prepared"]["item"] == got["id"] and s["prepared"]["name"] == "wide.jpg" and (s["status"], s["changes"], s["source"]) == ("pending", 1, "file"), str(s))
check("J2 with everything the page says about it", s["prepared"]["info"] == {"size": [1600, 900], "drawn": [116, 65], "cut": False, "pages": 384, "minutes": 0.9} and s["prepared"]["options"] == {"fill": False}, str(s["prepared"]))
before = panel.items[got["id"]]["layer"]
code, again = c.req("POST", "/api/features/home/prepare", {"fill": True})
now = panel.items[again["state"]["prepared"]["item"]]
check("J2 fitted another way: the same file, under another number", code == 200 and now["id"] != got["id"] and got["id"] not in panel.items and now["layer"] != before and now["name"] == "wide.jpg"
      and again["state"]["prepared"]["options"] == {"fill": True}, str(again)[:300])
code, shown = c.req("GET", "/api/preview/" + now["id"])
shown = Image.open(io.BytesIO(shown))
icon = memmap.ICONS["charge"]
battery = pictures.image(fake.REFERENCE[icon.at[0]:icon.at[0] + icon.w * icon.h * 2], icon.w, icon.h).resize((icon.w * 3, icon.h * 3), 0)
check("J2 the older page shows it on the home screen, under the battery the keyboard draws over it", (shown.format, shown.size) == ("PNG", (480, 288)) and near(shown.convert("RGB").getpixel((30, 30)), RED)
      and shown.convert("RGB").crop((icon.x * 3, icon.y * 3, (icon.x + icon.w) * 3, (icon.y + icon.h) * 3)).tobytes() == battery.tobytes())
code, got = c.send("no.png")
check("J2 a file that cannot be read: refused, what is ready stays", got["error"] == "bad_file" and c.state()["prepared"]["item"] == now["id"])
code, got = c.req("POST", "/api/features/home/draft", {"data": {"item": "x", "name": "y"}})
check("J2 the page cannot say that a file is ready: only the panel can", code == 400 and c.state()["prepared"]["item"] == now["id"], str(got))

# ---------------------------------------------------------------- J3 to the keyboard
plug = c.req("GET", "/api/status")[1]["keyboard"]["plug"]
code, ready = c.req("POST", "/api/screen", {"home": "file"})
draft = c.state("theme")["prepared"]
item = panel.items[ready["id"]]
check("J3 alone in the draft: the bytes the older script writes, 384 pages", code == 200 and item["payload"] == older.build_payload(fake.REFERENCE, now["layer"]) and draft["info"]["pages"] == 384, str(draft))
check("J3 it is what the older page sends with its own button", panel.drafts.build(files={"home": now}, home="file", boot="kept", changes=False)["payload"] == item["payload"])
check("J3 it says whose it is, and that the menus are the ones of the backup: no theme is known on this keyboard", draft["theme"] is None and draft["parts"]["home"] == {"from": "file", "name": "wide.jpg"}
      and draft["parts"]["theme"] == {"from": "backup", "name": None} and draft["parts"]["boot"]["from"] is None and draft["included"] == ["home"], str(draft["parts"]))
kb.flash[memmap.PAGE * 384:memmap.GIF.start] = b"\x5A" * (memmap.GIF.start - memmap.PAGE * 384)                  # what was there after it
code, got = c.req("POST", "/api/job", {"kind": "theme", "id": ready["id"], "plug": plug})
job = ended()
check("J3 sent: one 04 38 after one restart, named after the file", job["state"] == "done" and (job["kind"], job["name"], job["parts"]) == ("home", "wide.jpg", ["home"]) and [x["id"] for x in job["steps"]] == ["restart", "check", "screen"]
      and [x for x in kb.sent if x.startswith(("04 38", "04 72"))] == ["04 38 x384"] and not kb.faults, str((job, kb.sent, kb.faults)))
check("J3 it is where the keyboard draws it; the boot animation and the GIF were not touched", area(kb) == now["layer"] and set(kb.flash[memmap.PAGE * 384:memmap.GIF.start]) == {0x5A})
s = c.state()
check("J3 nothing waits any more, and the panel remembers whose picture is there", (s["status"], s["pending"], s["source"]) == ("saved", False, "kept") and s["held"]["name"] == "wide.jpg" and c.req("GET", "/api/status")[1]["pending"] == [], str(s))

# ---------------------------------------------------------------- J4 over a theme, then given back
panel.start_job("theme", panel.prepare_theme("neon", "fr", boot=False, with_gif=False)["id"])
ended()
check("J4 a theme brings its own picture: the user's is not there any more", c.state()["held"] is None and c.state()["known"] == {"name": "Néon", "has": True} and area(kb) == th.find("neon").home_picture())
c.send("logo.png")
code, ready = c.req("POST", "/api/screen", {"home": "file"})
draft, item = c.state("theme")["prepared"], panel.items[ready["id"]]
mine = panel.items[c.state()["prepared"]["item"]]["layer"]
check("J4 his own over that theme: its menus are written again, the battery drawn over his picture", item["payload"] == th.compose(fake.REFERENCE, th.find("neon"), "fr", mine)[:384 * 4096]
      and draft["parts"]["theme"] == {"from": "kept", "name": "Néon"} and draft["theme"] is None, str(draft["parts"]))
c.req("POST", "/api/job", {"kind": "theme", "id": ready["id"]})
check("J4 sent, and the theme is still the one of the keyboard", ended()["state"] == "done" and c.state("theme")["held"]["id"] == "neon" and area(kb) == mine)
c.send("small.png")
c.req("POST", "/api/screen", {"home": "file"})
code, got = c.req("POST", "/api/screen", {"home": "kept"})
s = c.state()
check("J4 the one of the keyboard after all: nothing waits, nothing to send, and the file is still there to be taken", got["id"] is None and not s["pending"] and s["prepared"]["name"] == "small.png" and s["source"] == "kept"
      and c.state("theme")["prepared"] is None and c.req("GET", "/api/status")[1]["pending"] == [], str(s))
c.req("POST", "/api/screen", {"home": "file"})
check("J4 taken again", c.state()["source"] == "file" and c.state("theme")["prepared"]["files"]["home"] == c.state()["prepared"]["item"])
code, got = c.req("POST", "/api/features/home/draft", {"data": None})
check("J4 dropped: no file, no draft, no change", code == 200 and got["state"]["prepared"] is None and not got["state"]["pending"] and not panel.items and c.req("POST", "/api/screen", {"home": "file"})[1]["error"] == "file_again")
check("J4 nothing the keyboard did not expect", not kb.faults, str(kb.faults))

server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
