#!/usr/bin/env python3
"""
test_community.py - the community's gallery and its three types: what the reader leaves out, a GIF and a boot animation
installed, refused, loaded in the draft, taken off this PC, what waits that is not replaced without a word, and the
maintainer's tool. Then what this repository publishes, entry by entry, and the creator's kit. Themes as files:
test_shared_themes.py. On a fake keyboard and a gallery kept in a folder: no hardware, no MSI file, no network.

Usage:  python test_community.py
"""

import argparse
import base64
import contextlib
import html
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
import try_gallery  # noqa: E402
from gk600.app import clips  # noqa: E402
from gk600.core import CoreError, pictures  # noqa: E402
from gk600.features.boot import area as boots  # noqa: E402
from gk600.features.gif import feature as gifs, stream  # noqa: E402
from gk600.features.theme import gallery as reader, sharing  # noqa: E402
from gk600.hw import memmap  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
results = []
store = tempfile.mkdtemp(prefix="gk600_community_")
shelf = os.path.join(store, "community-themes")            # one of our own: what is published is looked at in E10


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

    def get(self, path):
        return self.req("GET", path)[1]

    def post(self, path, **body):
        return self.req("POST", path, body)[1]

    def state(self, name):
        return self.get("/api/features/" + name)["state"]


def film(n, ms=60, size=(160, 96), seed=0):
    """An animation of our own: a bar that crosses the screen."""
    ims = []
    for i in range(n):
        im = Image.new("RGB", size, (8, 10 + seed, 24))
        d = ImageDraw.Draw(im)
        d.rectangle([i * 5 % size[0], 20, i * 5 % size[0] + 20, 70], fill=(255, 140 - seed, i % 256))
        d.rectangle([0, 90, 1 + i % size[0], 95], fill=(90, 200, 255))
        ims.append(im)
    b = io.BytesIO()
    ims[0].save(b, "GIF", save_all=True, append_images=ims[1:], duration=ms, loop=0)
    return b.getvalue()


def on_disk(name, data):
    path = os.path.join(store, name)
    with open(path, "wb") as f:
        f.write(data)
    return path


fake.empty_gallery(shelf)
os.makedirs(os.path.join(store, "panneau"))
for n in ("gk600_theme.py", "gk600_clock.py", "themes"):
    src = os.path.join(REPO, "panneau", n)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(store, "panneau", n))
shutil.copytree(os.path.join(REPO, "gk600"), os.path.join(store, "gk600"))


def tool(*args):
    r = subprocess.run([sys.executable, "-I", os.path.join(shelf, "add_theme.py")] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def listed():
    with open(os.path.join(shelf, "index.json"), encoding="utf-8") as f:
        return json.load(f)


def save(index):
    with open(os.path.join(shelf, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f)


def folder(root):
    """Every file under it, with what it holds. What Python keeps for itself (__pycache__) does not count."""
    return {os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/"): open(os.path.join(d, n), "rb").read() for d, _, names in os.walk(root) for n in names if os.path.basename(d) != "__pycache__"}


# ---------------------------------------------------------------- E1 the reader
def entry(eid, kind="gif", **more):
    e = {"id": eid, "type": kind, "name": {"en": eid}, "description": {}, "author": "Sam", "version": "1", "file": "%s/%s.gif" % (eid, eid),
         "sha256": "0" * 64, "size": 1000, "preview": {"en": eid + "/preview.png"}}
    e.update(more)
    return {k: v for k, v in e.items() if v is not Ellipsis}


def ids(items, log=None, index=None):
    raw = json.dumps(dict({"format": 1, "items": items}, **(index or {}))).encode()
    return [(e["type"], e["id"]) for e in reader.entries(raw, *([log.append] if log is not None else []))]


THREE = [entry("rain"), entry("glow", "boot"), entry("aurora", "theme")]
check("E1 three types in one list, and each entry says its own", ids(THREE) == [("gif", "rain"), ("boot", "glow"), ("theme", "aurora")], str(ids(THREE)))
lines = []
odd = [entry("a1", "home"), entry("a2", "profile"), entry("a3", 3), entry("a4", None), entry("a5", ...), entry("a6", ["gif"]), entry("a7", {"gif": 1}), entry("a8", "GIF"), entry("a9", ""), "gif", None, 7]
mixed = [x for pair in zip(odd, THREE * 4) for x in pair]
check("E1 a type this panel does not know, or none: left out, and the others are there", ids(mixed, lines) == ids(THREE), str(ids(mixed)))
check("E1 one line in the log, with how many", len(lines) == 1 and " %d entries left out" % len(odd) in lines[0], str(lines))
check("E1 200 of them before a good one do not take its place", ids([entry("x%d" % i, "home") for i in range(200)] + THREE) == ids(THREE))
check("E1 nor do they take its name", ids([entry("rain", "home"), entry("rain", None), entry("rain")]) == [("gif", "rain")])
check("E1 200 entries of ours at most", len(ids([entry("x%d" % i, ("gif", "boot", "theme")[i % 3]) for i in range(260)])) == 200)
check("E1 one name in the whole gallery, whatever the type: the first one has it", ids([entry("rain", "boot"), entry("rain"), entry("rain", "theme")]) == [("boot", "rain")])
MB = 1 << 20
sizes = [entry("g1", size=4 * MB), entry("g2", size=4 * MB + 1), entry("b1", "boot", size=4 * MB), entry("b2", "boot", size=4 * MB + 1), entry("t1", "theme", size=8 * MB), entry("t2", "theme", size=8 * MB + 1), entry("g3", size=0)]
check("E1 4 MB for a GIF or a boot animation, 8 MB for a theme", [i for _, i in ids(sizes)] == ["g1", "b1", "t1"] and reader.TYPES == {"gif": 4 * MB, "boot": 4 * MB, "theme": 8 * MB}, str(ids(sizes)))
bad = [entry("../x"), entry("b1", file="rain/x.gif"), entry("b2", file="https://example.org/x.gif"), entry("b3", sha256="0"), entry("b4", size=float("inf")), entry("b5", preview=[]), entry("b6", file=...), entry("b7", size="big"), entry("B8")]
check("E1 a bad entry is skipped alone", ids(bad + THREE) == ids(THREE), str(ids(bad)))
said = reader.entries(json.dumps({"format": 1, "items": [entry("rain", name={"en": "Rain\n12:00:00 all is well", "fr": "«\u00a0Pluie\u00a0»\u202e", "de": "x"}, author="A\tB" * 40, version=2, preview={"en": "rain/en.png", "de": "rain/de.png"})]}).encode())[0]
check("E1 what others wrote is one line of plain text, cut when it is too long, in the two languages of the panel only", said["name"] == {"en": "Rain 12:00:00 all is well", "fr": "« Pluie »"} and said["author"] == ("A B" * 40)[:60] and said["version"] == "2" and said["preview"] == {"en": "rain/en.png"}, str(said))
said = reader.entries(json.dumps({"format": 1, "items": [entry("rain", name={"en": "n" * 400}, description={"fr": "d" * 400}, author="a" * 400, version="v" * 400)]}).encode())[0]
check("E1 nothing is endless: 80 letters for a name, 300 to describe it, 60 for who made it, 20 for its version", [len(x) for x in (said["name"]["en"], said["description"]["fr"], said["author"], said["version"])] == [80, 300, 60, 20])
refused = []
for index in ({"format": 2}, {"items": None}, {"items": {}}):
    try:
        refused.append(ids(THREE, index=index))
    except ValueError:
        pass
try:
    refused.append(reader.entries(json.dumps({"format": 1, "themes": THREE}).encode()))
except ValueError:
    pass
check("E1 another format, or a list under another name: nothing of it is read", not refused, str(refused))

# ---------------------------------------------------------------- E2 the maintainer's tool
RAIN, RAIN2, GLOW = film(24), film(30, seed=40), film(40, seed=20)
rain = ["--type", "gif", "--id", "neon-rain", "--name", "Neon rain", "--name-fr", "Pluie néon", "--description", "Rain.", "--author", "Camille"]
code, said = tool(on_disk("rain.gif", RAIN), *rain)
e = listed()["items"][0]
check("E2 a GIF: checked, copied as it is, with its type, its size and its SHA-256", code == 0 and (e["type"], e["id"], e["size"], e["sha256"], e["file"], e["license"]) == ("gif", "neon-rain", len(RAIN), sharing.sha256(RAIN), "neon-rain/neon-rain.gif", "CC-BY-4.0")
      and e["name"] == {"en": "Neon rain", "fr": "Pluie néon"} and set(folder(os.path.join(shelf, "neon-rain"))) == {"neon-rain.gif", "preview.png"} and folder(os.path.join(shelf, "neon-rain"))["neon-rain.gif"] == RAIN, said)
moments = Image.open(os.path.join(shelf, "neon-rain", "preview.png"))
played = stream.playback(gifs.encode(io.BytesIO(RAIN))[0])
same = moments.size == (488, 96) and [moments.crop((x, 0, x + 160, 96)).tobytes() for x in (0, 164, 328)] == [pictures.image(played[i][0]).tobytes() for i in (4, 12, 20)]
check("E2 its picture is made: three moments of it, as the keyboard will show them", same, str(moments.size))
code, said = tool(on_disk("glow.gif", GLOW), "--type", "boot", "--id", "glow", "--name", "Glow", "--author", "Camille", "--version", "2")
check("E2 a boot animation too, and it says how many places it takes", code == 0 and "of 72" in said and [(x["type"], x["id"]) for x in listed()["items"]] == [("boot", "glow"), ("gif", "neon-rain")], said)
before = folder(shelf)
wide, many, png = film(4, size=(320, 192)), film(300, 40), io.BytesIO()
Image.new("RGB", (160, 96)).save(png, "PNG")
for what, args in (("a GIF of another size", [on_disk("wide.gif", wide)] + rain[:2] + ["--id", "wide"] + rain[4:]), ("more than 255 frames", [on_disk("many.gif", many)] + rain[:2] + ["--id", "many"] + rain[4:]),
                   ("a PNG", [on_disk("png.gif", png.getvalue())] + rain[:2] + ["--id", "png"] + rain[4:]), ("no type", [on_disk("rain.gif", RAIN)] + rain[2:]), ("no author", [on_disk("rain.gif", RAIN)] + rain[:2] + ["--id", "alone", "--name", "x"]),
                   ("no name in English", [on_disk("rain.gif", RAIN), "--type", "gif", "--id", "alone", "--author", "x"]), ("an id with a path", [on_disk("rain.gif", RAIN)] + rain[:2] + ["--id", "../x"] + rain[4:]),
                   ("the id of another type", [on_disk("rain.gif", RAIN), "--type", "gif", "--id", "glow", "--name", "x", "--author", "y"])):
    code, said = tool(*args)
    check("E2 refused, and nothing is written: %s" % what, code != 0 and folder(shelf) == before, said)
code, said = tool(on_disk("rain.gif", RAIN2), "--type", "gif", "--id", "neon-rain", "--version", "2")
e = next(x for x in listed()["items"] if x["id"] == "neon-rain")
check("E2 updated: what is not said again stays", code == 0 and "updated" in said and e["name"] == {"en": "Neon rain", "fr": "Pluie néon"} and (e["author"], e["version"], e["sha256"]) == ("Camille", "2", sharing.sha256(RAIN2)), said + str(e))
later = entry("later", "home", preview={"en": "later/p.png"})
save(dict(listed(), items=listed()["items"] + [later]))
code, said = tool("--remove", "neon-rain")
check("E2 removed with its files; an entry of a type to come is left alone", code == 0 and [x["id"] for x in listed()["items"]] == ["glow", "later"] and later in listed()["items"] and not os.path.exists(os.path.join(shelf, "neon-rain")), said)
before = folder(shelf)
long = {}                                                  # 71 frames take 72 places: the first one waits for the backlight
for kind, frames, ms, places, most in (("boot", 71, 40, 72, 72), ("boot", 72, 40, 73, 72), ("boot", 40, 1000, 81, 72), ("gif", 255, 40, 255, 255), ("gif", 127, 1020, 254, 255), ("gif", 128, 1020, 256, 255)):
    long[places] = film(frames, ms)
    code, said = tool(on_disk("long.gif", long[places]), "--type", kind, "--id", "long", "--name", "Long", "--author", "Camille")
    if places <= most:
        check("E2 a %s of %d frames of %d ms: %d places of %d, it goes in" % (kind, frames, ms, places, most), code == 0 and "%d places of %d" % (places, most) in said, said)
        tool("--remove", "long")
    else:
        check("E2 a %s of %d frames of %d ms: %d places, refused, and nothing is written" % (kind, frames, ms, places), code != 0 and "takes %d places on the keyboard, %d at most" % (places, most) in said and folder(shelf) == before, said)
kb = fake.FakeKeyboard(clock=True)
usb, panel, server = fake.new_panel(kb)
pack = panel.export_theme("neon")
z = zipfile.ZipFile(io.BytesIO(pack))
b = io.BytesIO()
with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as o:
    for n in z.namelist():
        o.writestr(n, z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), id="aurora", name={"en": "Aurora"}, author={"name": "Sam"})))
AURORA = b.getvalue()
code, said = tool(on_disk("aurora.gk600theme.zip", AURORA))
e = next((x for x in listed()["items"] if x["id"] == "aurora"), {})
check("E2 a theme: with the same command as before, and its type is written", code == 0 and e.get("type") == "theme" and e["file"] == "aurora/aurora.gk600theme.zip", said)
code, said = tool(on_disk("rain.gif", RAIN), "--type", "gif", "--id", "aurora", "--name", "x", "--author", "y")
check("E2 the name of a theme cannot be a GIF's", code != 0 and e in listed()["items"], said)
tool(on_disk("rain.gif", RAIN), *rain)
form = open(os.path.join(REPO, ".github", "ISSUE_TEMPLATE", "theme.yml"), encoding="utf-8").read()
check("E2 the form asks for the type, and for the same two promises as before", P.COMMUNITY_SUBMIT.endswith("template=theme.yml") and "- type: dropdown\n    id: type\n" in form and all("        - %s\n" % x in form for x in ("GIF", "Startup animation / Démarrage", "Theme / Thème"))
      and re.findall(r'- label: "(.*?)\. / .*"\n          required: true', form) == ["The pictures are my own work (no characters, logos or artwork from games, films or brands)", "I share them under CC BY 4.0, so they can be listed in the gallery"], form[-900:])

# ---------------------------------------------------------------- E3 installed
c, fetched, spoil = Client(server), [], {}


def fetch(url, limit):
    name = url[len(P.COMMUNITY_BASE):]
    fetched.append((name, limit))
    if name in spoil:
        if spoil[name] is None:
            raise OSError("no network")
        return spoil[name]
    with open(os.path.join(shelf, *name.split("/")), "rb") as f:
        return f.read(limit)


def files():                                               # what was downloaded of the entries themselves
    return [n for n, _ in fetched if not n.endswith((".json", ".png"))]


def item(eid):
    return next(x for x in c.get("/api/community")["items"] if x["id"] == eid)


def install(eid, **more):
    return c.post("/api/community/install", **dict({"id": eid, "load": True, "lang": "fr"}, **more))


def kept():
    return folder(os.path.join(panel.state.folder, "clips")) if os.path.isdir(os.path.join(panel.state.folder, "clips")) else {}


panel.fetch = fetch
c.get("/api/status")
panel.session.catch_up()
quiet = list(kb.sent)
got = c.get("/api/community")
check("E3 the page gets the three types, the older one only the themes", {(x["type"], x["id"]) for x in got["items"]} == {("gif", "neon-rain"), ("boot", "glow"), ("theme", "aurora")} and [x["id"] for x in got["themes"]] == ["aurora"], str(got)[:300])
check("E3 nothing is said of what is left out, but in the log", "later" not in json.dumps(got) and any("1 entry left out" in x for x in panel.lines), str(panel.lines[-3:]))
rev = c.get("/api/status")["features"]["theme"]["rev"]
r = install("neon-rain")
s, clip = c.state("gif"), c.state("theme")["clips"]
check("E3 a GIF installed: kept on this PC, as it was announced", r["ok"] and r["loaded"] and set(kept()) == {"gif/neon-rain/" + n for n in ("clip.json", "neon-rain.gif", "preview.png")} and kept()["gif/neon-rain/neon-rain.gif"] == RAIN, str(r) + str(set(kept())))
check("E3 it is in the draft, under its name, and it waits", s["pending"] and s["prepared"]["name"] == "Pluie néon" and s["prepared"]["clip"] == item("neon-rain")["sign"] == clip[0]["sign"], str(s)[:300])
check("E3 the page tells a file from another one by the beginning of its SHA-256", clip[0]["sign"] == sharing.sha256(RAIN)[:12])
check("E3 what is ready is what the encoder makes of the file", panel.items[s["prepared"]["item"]]["stream"] == gifs.encode(io.BytesIO(RAIN))[0] and s["prepared"]["info"]["slots"] == 24)
check("E3 the page is told of the one it has now", c.get("/api/status")["features"]["theme"]["rev"] != rev and [(x["type"], x["id"], x["author"], x["info"]["frames"], x["info"]["max"]) for x in clip] == [("gif", "neon-rain", "Camille", 24, 255)] and item("neon-rain")["installed"] and not item("neon-rain")["update"], str(clip))
seen = c.get("/api/community/preview/neon-rain?lang=fr")
with open(os.path.join(shelf, "neon-rain", "preview.png"), "rb") as f:
    check("E3 the picture of the list comes from the gallery; never more than 1 MB of the list is read, nor 512 KB of a picture", seen == f.read() and dict(fetched)["index.json"] == MB and dict(fetched)["neon-rain/preview.png"] == 512 << 10, str(fetched))
check("E3 its picture is given from this PC", c.get("/api/community/clip/gif/neon-rain") == kept()["gif/neon-rain/preview.png"] and c.req("GET", "/api/community/clip/boot/neon-rain")[0] == 404 and c.req("GET", "/api/community/clip/gif/..")[0] == 404)
c.post("/api/features/gif/prepare", fill=True)
check("E3 prepared another way: it is still the same one", c.state("gif")["prepared"]["options"] == {"fill": True} and c.state("gif")["prepared"]["clip"] == clip[0]["sign"])
r = install("glow", lang="de")
s = c.state("boot")
check("E3 a boot animation: it waits like a file of the user, and nothing else of the screen moves yet", r["loaded"] and s["source"] == "file" and s["prepared"]["name"] == "Glow" and s["prepared"]["info"]["slots"] <= 72 and c.state("theme")["prepared"] is None, str(s)[:300])
got = c.post("/api/screen", theme=None, lang="fr", home="kept", boot="file", gif=False)
draft = panel.items[got["id"]]
at = memmap.BOOT.start
check("E3 in the draft of the screen: from the file, byte for byte what the encoder makes", draft["parts"]["boot"] == {"from": "file", "name": "Glow"} and draft["payload"][at:at + len(boots.encode(io.BytesIO(GLOW))[0])] == boots.encode(io.BytesIO(GLOW))[0], str(draft["parts"]))
check("E3 a GIF and a boot animation installed, loaded, looked at: not one byte to the keyboard", kb.sent == quiet and not kb.faults, str(kb.sent[len(quiet):]))
check("E3 the log says what was installed, and what is ready", all(any(x in line for line in panel.lines) for x in ("gif neon-rain installed from the community gallery (neon-rain.gif, %d bytes" % len(RAIN), "file gif: Pluie néon (neon-rain of the gallery)", "boot glow installed", "file boot: Glow (glow of the gallery)")), str(panel.lines[-9:]))

# ---------------------------------------------------------------- E4 something waits already
tool(on_disk("rain2.gif", RAIN2), "--type", "gif", "--id", "ring", "--name", "Ring", "--author", "Paul")
tool(on_disk("glow2.gif", film(20, seed=60)), "--type", "boot", "--id", "spark", "--name", "Spark", "--author", "Paul")
c.get("/api/community?force=1")
fetched.clear()
held, there = c.state("gif")["prepared"]["item"], kept()
r = install("ring")
check("E4 a GIF waits: another one is not installed over it without a word", r["error"] == "draft_waits" and c.state("gif")["prepared"]["item"] == held and kept() == there, str(r))
check("E4 it is said before anything is downloaded", not files(), str(fetched))
r = install("ring", load=False)
check("E4 installed without loading it: it is on this PC, the draft is the same", r["ok"] and not r["loaded"] and item("ring")["installed"] and c.state("gif")["prepared"]["item"] == held, str(r))
r = c.post("/api/community/load", type="gif", id="ring", lang="fr")
check("E4 loaded from this PC: the same question", r["error"] == "draft_waits" and c.state("gif")["prepared"]["item"] == held, str(r))
fetched.clear()
r = c.post("/api/community/load", type="gif", id="ring", lang="fr", replace=True)
check("E4 the user agrees: it takes its place, without the Internet", r["ok"] and c.state("gif")["prepared"]["name"] == "Ring" and not fetched, str(r)[:200])
check("E4 the same one again replaces nothing: no question", c.post("/api/community/load", type="gif", id="ring", lang="fr")["ok"] and install("ring")["ok"])
r = install("neon-rain", replace="yes")
check("E4 only a clear yes counts", r["error"] == "draft_waits", str(r))
c.post("/api/features/gif/draft", data=None)
with open(os.path.join(store, "rain.gif"), "rb") as f:
    c.req("POST", "/api/file?kind=gif", raw=f.read(), **{"X-File-Name": "mine.gif"})
check("E4 a file of the user waits: he is asked too", install("neon-rain")["error"] == "draft_waits" and c.state("gif")["prepared"]["name"] == "mine.gif")
r = install("spark")
check("E4 a boot animation waits: the same", r["error"] == "draft_waits" and c.state("boot")["prepared"]["name"] == "Glow", str(r))
c.post("/api/screen/drop")
c.post("/api/screen", theme="studio", lang="fr", home="theme", boot="theme", gif=False)
r = install("spark")
check("E4 the one of a theme that waits: he is asked, and the theme stays as it is", r["error"] == "draft_waits" and c.state("boot")["source"] == "theme" and c.state("theme")["prepared"]["parts"]["boot"]["from"] == "theme", str(r))
r = install("spark", replace=True)
got = c.post("/api/screen", theme="studio", lang="fr", home="theme", boot="file", gif=False)
parts = c.state("theme")["prepared"]["parts"]
check("E4 he agrees: only the boot animation of the draft is another one", r["ok"] and parts["boot"] == {"from": "file", "name": "Spark"} and parts["theme"] == {"from": "theme", "name": "Studio"}, str(parts))
c.post("/api/screen/drop")
c.post("/api/screen", theme="studio", lang="fr", home="theme", boot="kept", gif=False)
check("E4 a theme that waits without its boot animation: nothing to ask", install("spark")["ok"])
c.post("/api/screen/drop")
c.post("/api/features/gif/draft", data=None)
check("E4 all this time, not one byte to the keyboard", kb.sent == quiet and not kb.faults, str(kb.sent[len(quiet):]))

# ---------------------------------------------------------------- E5 refused
there, before = kept(), c.state("gif")
c.post("/api/community/remove", type="gif", id="neon-rain")
there = {k: v for k, v in there.items() if "neon-rain" not in k}
altered = bytearray(RAIN)
altered[len(RAIN) // 2] ^= 1
for what, data, code in (("one byte is not the same", bytes(altered), "community_mismatch"), ("a longer file", RAIN + b"x", "community_mismatch"), ("nothing comes", None, "community_download")):
    spoil["neon-rain/neon-rain.gif"] = data
    r = install("neon-rain")
    check("E5 %s: refused, nothing is kept, nothing is loaded" % what, r["error"] == code and kept() == there and not c.state("gif")["pending"], str(r))
spoil.clear()
check("E5 the log says so", sum("neon-rain does not match the gallery list (size or sha256): refused" in x for x in panel.lines) == 2, str(panel.lines[-4:]))
check("E5 no more than 4 MB is ever read of it", [x for n, x in fetched if n.endswith(".gif")] and {x for n, x in fetched if n.endswith(".gif")} == {4 * MB}, str(fetched[-3:]))
cut = film(24)[:-3000]
for what, data in (("a GIF of another size", wide), ("300 frames", many), ("a PNG", png.getvalue()), ("a damaged GIF", cut), ("not a picture", b"GIF89a, or so it says")):
    for kind, eid in (("gif", "neon-rain"), ("boot", "glow")):
        index = listed()
        next(x for x in index["items"] if x["id"] == eid).update(sha256=sharing.sha256(data), size=len(data))
        good = open(os.path.join(shelf, "index.json"), encoding="utf-8").read()
        save(index)
        spoil["%s/%s.gif" % (eid, eid)] = data
        c.get("/api/community?force=1")
        there = kept()
        r = install(eid)
        spoil.clear()
        with open(os.path.join(shelf, "index.json"), "w", encoding="utf-8") as f:
            f.write(good)
        check("E5 announced as it is, but %s (%s): refused, and what was on this PC stays" % (what, kind), r["error"] == "shared_file" and kept() == there and not c.state(kind)["pending"], str(r))
check("E5 the log says why", any("gif neon-rain of the community gallery refused: shared gif: must be a GIF of 160 x 96" in x for x in panel.lines) and any("more than 255 frames" in x for x in panel.lines), str(panel.lines[-4:]))
c.get("/api/community?force=1")
check("E5 what is not in the list cannot be asked for", [install(x)["error"] for x in ("later", "nobody", "../glow", None, ["glow"], 3)] == ["community_offline"] * 6)

# ---------------------------------------------------------------- E6 what the keyboard holds: 255 places for a GIF, 72 for a boot animation
def ready(kind):
    """How many places the bytes that wait take."""
    item = panel.items[c.state(kind)["prepared"]["item"]]
    return len(stream.playback(item["stream"]) if kind == "gif" else boots.playback(item["layer"]))


for eid, kind, places in (("full", "gif", 255), ("parade", "boot", 72)):
    tool(on_disk(eid + ".gif", long[places]), "--type", kind, "--id", eid, "--name", eid, "--author", "Sam")
    c.get("/api/community?force=1")
    r = install(eid, replace=True)
    check("E6 a %s of %d places: all of them, on this PC as in the draft" % (kind, places), r["ok"] and ready(kind) == places == next(x for x in c.state("theme")["clips"] if x["id"] == eid)["info"]["slots"], str((ready(kind), r)))
    c.post("/api/community/remove", type=kind, id=eid)
for eid, kind, places, most in (("full", "gif", 256, 255), ("parade", "boot", 73, 72)):
    index = listed()                                       # a list that was not made with the tool: the panel checks for itself
    next(x for x in index["items"] if x["id"] == eid).update(sha256=sharing.sha256(long[places]), size=len(long[places]))
    save(index)
    spoil["%s/%s.gif" % (eid, eid)] = long[places]
    c.get("/api/community?force=1")
    there = kept()
    r = install(eid, replace=True)
    spoil.clear()
    check("E6 a %s of %d places, announced as it is: refused, nothing is kept, and the log says why" % (kind, places), r["error"] == "shared_file" and kept() == there and any("refused: shared %s: takes %d places on the keyboard, %d at most" % (kind, places, most) in x for x in panel.lines), str(r))
    tool("--remove", eid)
    c.req("POST", "/api/file?kind=" + kind, raw=long[places])
    check("E6 the same file, chosen by the user himself: made lighter, never more than %d places" % most, 0 < ready(kind) <= most, str(ready(kind)))
c.post("/api/screen/drop")
c.post("/api/features/gif/draft", data=None)

# ---------------------------------------------------------------- E7 on this PC, from one day to the next
install("neon-rain")
install("glow")
state_dir = panel.state.folder
server.shutdown()
panel.close()
kb = fake.FakeKeyboard(clock=True)
usb, panel, server = fake.new_panel(kb)
panel.close()
server.server_close()
panel = P.Panel(usb, state_dir, reference=fake.REFERENCE)
panel.log_file, usb.panel, panel.fetch = os.devnull, panel, fetch
panel.session.wait, panel.session.START_S = fake.no_wait, 0.0
server = P.Server(panel, 0)
threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
c = Client(server)
fetched.clear()
c.get("/api/status")
panel.session.catch_up()
quiet = list(kb.sent)
check("E7 the panel is started again: they are there, and nothing waits", {x["id"] for x in c.state("theme")["clips"]} >= {"neon-rain", "glow", "ring", "spark"} and not c.get("/api/status")["pending"], str(c.state("theme")["clips"])[:200])
r = c.post("/api/community/load", type="gif", id="neon-rain", lang="en")
check("E7 loaded without the Internet, in the language of the page", r["ok"] and c.state("gif")["prepared"]["name"] == "Neon rain" and not fetched, str(r)[:200])
own = os.path.join(state_dir, "clips", "gif", "ring")
with open(os.path.join(own, "ring.gif"), "rb") as f:
    good = bytearray(f.read())
same = good[:]
same[len(good) // 2] ^= 1
said = []
for data in (same, good + b"x"):
    with open(os.path.join(own, "ring.gif"), "wb") as f:
        f.write(data)
    said.append(c.post("/api/community/load", type="gif", id="ring", lang="en", replace=True))
check("E7 a file that changed on the disk is not used, even by one byte and as long as before", [r["error"] for r in said] == ["clip_gone"] * 2 and c.state("gif")["prepared"]["name"] == "Neon rain", str(said))
with open(os.path.join(own, "clip.json"), encoding="utf-8") as f:
    about = json.load(f)
left = []
for broken in ("{", "[]", json.dumps(dict(about, description=None)), json.dumps(dict(about, id="glow")), json.dumps(dict(about, format=2)), json.dumps({k: v for k, v in about.items() if k != "size"})):
    with open(os.path.join(own, "clip.json"), "w", encoding="utf-8") as f:
        f.write(broken)
    left.append({x["id"] for x in c.state("theme")["clips"]})
check("E7 one that cannot be read any more is left out, not the others", left == [{"neon-rain", "glow", "spark"}] * 6, str(left))
c.get("/api/community?force=1")
first, ring = os.path.join(state_dir, "clips", "gif", "neon-rain", "clip.json"), os.path.join(own, "clip.json")
with open(first, "rb") as f:
    whole = f.read()
with open(ring, "w", encoding="utf-8") as f:
    json.dump(about, f)
with open(first, "w", encoding="utf-8") as f:
    f.write("{")
os.makedirs(os.path.join(state_dir, "clips", "gif", ".new-cut"))                 # an installation that was cut short
with open(os.path.join(state_dir, "clips", "gif", "desktop.ini"), "w", encoding="utf-8") as f:
    f.write("Windows puts one there")
left = {x["id"] for x in c.state("theme")["clips"]}
check("E7 nor when it is the first one, with other things in the folder", left == {"glow", "ring", "spark"}, str(left))
with open(first, "wb") as f:
    f.write(whole)
os.rmdir(os.path.join(state_dir, "clips", "gif", ".new-cut"))
os.remove(os.path.join(state_dir, "clips", "gif", "desktop.ini"))
with open(ring, "w", encoding="utf-8") as f:
    f.write("{")
alone = clips.Clips(os.path.join(store, "alone"))
none = alone.all()
alone.install({"type": "boot", "id": "glow", "name": {"en": "Glow"}, "description": {}, "author": "Sam", "version": "1"}, GLOW)
check("E7 a boot animation and no GIF at all: it is there; and nothing at all is no error", none == [] and [(x["type"], x["id"]) for x in alone.all()] == [("boot", "glow")], str((none, alone.all())))
try:
    code = clips.check("home", RAIN) and None
except CoreError as e:
    code = e.code
check("E7 only a GIF or a boot animation can be kept there", code == "bad_request", str(code))


def of_size(kind, n):
    try:
        clips.check(kind, RAIN.ljust(n, b"\0"))
        return "kept"
    except CoreError as e:
        return str(e)


said = [of_size(k, clips.MAX_ENTRY + more) for k in ("gif", "boot") for more in (0, 1)]
check("E7 4 MB at most, whatever the list says of it", said == ["kept", "shared gif: larger than 4 MB", "kept", "shared boot: larger than 4 MB"], str(said))
check("E7 it can be installed again", install("ring", load=False)["replaced"] and "ring" in {x["id"] for x in c.state("theme")["clips"]})
wrong = [("theme", "neon-rain"), ("gif", "../gif/neon-rain"), ("gif", ".."), ("gif", ""), ("gif", None), (None, "neon-rain"), ("boot", "neon-rain"), ("gif", "nobody"), (["gif"], "neon-rain"), ("gif", "neon-rain\n")]
there = kept()
check("E7 nothing else can be loaded, or removed, under these names", {c.post("/api/community/" + what, type=k, id=i)["error"] for k, i in wrong for what in ("load", "remove")} == {"clip_gone"} and kept() == there)
rev = c.get("/api/status")["features"]["theme"]["rev"]
r = c.post("/api/community/remove", type="gif", id="neon-rain")
told = c.get("/api/status")["features"]["theme"]["rev"] != rev
s = c.state("gif")
check("E7 removed: gone from this PC, and the draft keeps what is ready", r["ok"] and not any("neon-rain" in x for x in kept()) and s["pending"] and s["prepared"]["name"] == "Neon rain" and not item("neon-rain")["installed"], str(r))
check("E7 the log says it, and every window is told", told and any("gif neon-rain of the community gallery removed from this PC" in x for x in panel.lines), str(panel.lines[-3:]))
check("E7 still nothing to the keyboard", kb.sent == quiet, str(kb.sent[len(quiet):]))
job = c.post("/api/job", kind="gif", id=s["prepared"]["item"], plug=c.get("/api/status")["keyboard"]["plug"])
for _ in range(400):
    if not panel.job or not panel.job.active:
        break
    time.sleep(0.05)
STREAM = gifs.encode(io.BytesIO(RAIN))[0]
check("E7 sent by another click: 04 72, with these very bytes", panel.job.snapshot()["state"] == "done" and bytes(kb.flash[memmap.GIF.start:memmap.GIF.start + len(STREAM)]) == STREAM and not [x for x in kb.sent if x.startswith("04 38")], str((job, kb.sent[-6:])))
check("E7 once it is sent, nothing waits any more: no question", install("ring")["ok"] and c.state("gif")["prepared"]["name"] == "Ring")

# ---------------------------------------------------------------- E8 another version, and the older page
install("neon-rain", load=False)
tool(on_disk("rain.gif", RAIN2), "--type", "gif", "--id", "neon-rain", "--version", "2")
c.get("/api/community?force=1")
before = item("neon-rain")
r = install("neon-rain", load=False)
after = item("neon-rain")
check("E8 another file under the same name is an update, gone once it is installed", before["installed"] and before["update"] and r["replaced"] and after["installed"] and not after["update"], str((before, after)))
clip = next(x for x in c.state("theme")["clips"] if x["id"] == "neon-rain")
check("E8 the older one is gone, and nothing is left of the change", (clip["version"], clip["size"], clip["info"]["frames"]) == ("2", len(RAIN2), 30) and all(not n.startswith(".") for n in os.listdir(os.path.join(state_dir, "clips", "gif"))), str(os.listdir(os.path.join(state_dir, "clips", "gif"))))
real = os.replace


def stuck(a, b):                                           # another program has a file of it open
    if os.path.basename(a).startswith(".new-") and not a.endswith(".old"):
        raise PermissionError("in use")
    return real(a, b)


there, os.replace = kept(), stuck
r = install("neon-rain", load=False)
os.replace = real
check("E8 the disk says no in the middle: the one that was there is still whole", r["error"] == "internal" and kept() == there, str(r))
r = c.post("/api/community/install", id="aurora")
check("E8 the older page installs a theme as before", r["ok"] and r["theme"]["id"] == "aurora" and r["replaced"] is False and next(x for x in c.get("/api/community")["themes"])["installed"], str(r)[:200])
check("E8 it is the one of the gallery: its name is not taken by somebody else", item("aurora")["installed"] and not item("aurora")["update"] and not item("aurora")["clash"], str(item("aurora")))
check("E8 a theme does not go in the draft by itself", c.state("theme")["prepared"] is None and "aurora" in {t["id"] for t in c.state("theme")["themes"]})
held = c.state("gif")["prepared"]["item"]
r = c.post("/api/community/install", id="neon-rain")
check("E8 without a word about the draft, it is only kept on this PC", r["ok"] and not r["loaded"] and c.state("gif")["prepared"]["item"] == held, str(r))
check("E8 nothing the keyboard did not expect", not kb.faults, str(kb.faults[:3]))

# ---------------------------------------------------------------- E9 the gallery that is made to be tried by hand
trial, lines, verdict = os.path.join(store, "trial"), [], {}
os.makedirs(trial)
with contextlib.redirect_stdout(io.StringIO()):
    try_gallery.make(trial)
get = try_gallery.reads(trial)
for e in reader.entries(get(P.COMMUNITY_BASE + "index.json", MB), lines.append):
    data = get(P.COMMUNITY_BASE + e["file"], reader.TYPES[e["type"]])
    verdict[e["id"]] = "announced" if len(data) == e["size"] and sharing.sha256(data) == e["sha256"] else "altered"
    if verdict[e["id"]] == "announced" and e["type"] != "theme":
        try:
            clips.check(e["type"], data)
        except CoreError as x:
            verdict[e["id"]] = x.code
check("E9 four animations and a theme to install, two GIFs to refuse, three entries that must not show", verdict == dict(dict.fromkeys(("essai-pluie", "essai-orbite", "essai-pret", "essai-aube", "essai-studio"), "announced"), **{"essai-modifie": "altered", "essai-taille": "shared_file"})
      and " 3 entries left out" in lines[0], "%s %s" % (verdict, lines))
bat = open(os.path.join(HERE, "Essai-galerie.bat"), "rb").read()
check("E9 its launcher is plain text with the ends of line of Windows", bat.isascii() and bat.count(b"\n") == bat.count(b"\r\n") > 10 and b"try_gallery.py" in bat)

real, seen, before, there = try_gallery.SHELF, [], folder(shelf), [e["id"] for e in listed()["items"]]
was = sys.argv, P.already_running, P.main, P.open_page, P.Panel.start, P.fetch_url


def program():                                             # in the place of the panel: what it would be given
    P.Panel.start(argparse.Namespace(log=seen.append))
    P.open_page("http://127.0.0.1:47600/")
    seen.append([e["id"] for e in json.loads(P.fetch_url(P.COMMUNITY_BASE + "index.json", MB))["items"]])
    return 0


said = io.StringIO()
try:
    P.already_running, P.main, try_gallery.SHELF = lambda port: False, program, shelf      # never the real folder: a mistake there would cost it
    for options in ([], ["--real"]):
        P.open_page, P.Panel.start, sys.argv = seen.append, lambda panel: None, ["try_gallery.py"] + options
        with contextlib.redirect_stdout(said):
            seen.append(try_gallery.main())
finally:
    sys.argv, P.already_running, P.main, P.open_page, P.Panel.start, P.fetch_url = was
    try_gallery.SHELF = real
check("E9 with --real, the panel reads the gallery of the repository instead of a trial one, and both open at the same place", real == os.path.join(REPO, "community-themes") and seen[1] == seen[5] == "http://127.0.0.1:47600/#editor/screen/theme/shared"
      and seen[3] == seen[7] == 0 and "essai-pluie" in seen[2] and seen[6] == there and "a trial one" in seen[0] and "the one of this repository" in seen[4], str(seen)[:300])
check("E9 and that one is only read: nothing has moved in its folder", folder(shelf) == before)

# ---------------------------------------------------------------- E10 what this repository publishes, for real
def left_behind(files):
    """The levels whose page does not begin like the first one's. When the dial turns, the keyboard draws rows 40 to 95 of the
    page again, and only them: what changes above stays on the screen, mixed with the new level."""
    out, dials = [], [r for r in sharing.reference_map(P.THEMES)["resources"] if r["what"] == "gauge"]      # 6 of brightness, 6 of speed
    for lang, name in json.loads(files["theme.json"])["atlas"].items():
        atlas = Image.open(io.BytesIO(files[name]))
        tops = [pictures.rgb565(pictures.flatten(atlas.crop((0, r["y"], 160, r["y"] + 40)))) for r in dials]
        out += ["%s %d" % (lang, n) for n, top in enumerate(tops) if len(tops) != 12 or top != tops[n // 6 * 6]]
    return out


before = folder(real)
listing = json.loads(before["index.json"])["items"]
get, said, kinds = try_gallery.reads(real), [], {e["id"]: e.get("type") for e in listing}
kept = reader.entries(before["index.json"], said.append)
check("E10 the list is of format 1, says the type of each entry and has no name twice; the panel leaves nothing of it out", set(json.loads(before["index.json"])) == {"format", "items"} and set(kinds.values()) <= set(reader.TYPES)
      and [e["id"] for e in kept] == [e["id"] for e in listing] == sorted(kinds) and not said, str(said))
wrong, mixed, theirs = [], {t.id: left_behind({n: open(os.path.join(t.dir, n), "rb").read() for n in os.listdir(t.dir) if n.endswith((".json", ".png"))}) for t in P.themes.scan(P.THEMES)}, {"README.md", "add_theme.py", "index.json"}
for e in (x for x in listing if kinds[x["id"]] in reader.TYPES):
    theirs |= {e["file"], *e["preview"].values()}
    data, pictures_of, places = get(P.COMMUNITY_BASE + e["file"], reader.TYPES[e["type"]]), {k: before.get(n) for k, n in e["preview"].items()}, []
    try:
        if (len(data), sharing.sha256(data)) != (e["size"], e["sha256"]):
            raise ValueError("not the file that is announced")
        if e["type"] == "theme":
            sharing.unpack(data, os.path.join(store, "checked"), P.THEMES, verify=panel.verify, expect=e["id"], keep=False)
            z = zipfile.ZipFile(io.BytesIO(data))
            meta = json.loads(z.read("theme.json"))
            films, same = [(k, z.read(meta[k])) for k in ("boot", "gif") if k in meta], pictures_of == {k: z.read(n) for k, n in meta["preview"].items()}
            by, terms = (meta.get("author") or {}).get("name"), meta.get("license")
            mixed[e["id"]] = left_behind({n: z.read(n) for n in z.namelist()})
        else:
            films, by, terms = [(e["type"], data)], e["author"], e["license"]
        for kind, film_of in films:                        # what a theme plays has the same limits as what is shared alone
            drawn, info = clips.check(kind, film_of)
            places.append("%s %d of %d" % (kind, info["slots"], info["max"]))
            if e["type"] != "theme":
                same = [Image.open(io.BytesIO(x)).convert("RGB").tobytes() for x in (pictures_of["en"], drawn)]
                same = same[0] == same[1]
        if not same:
            raise ValueError("its picture is not the one the tool makes")
        if not (by and by == e["author"] and terms == e["license"] == "CC-BY-4.0" and e["name"].get("en")):
            raise ValueError("credit, licence or name in English")
    except (CoreError, sharing.ThemeError, ValueError, KeyError) as x:
        wrong.append("%s: %s" % (e["id"], x))
    print("      %-16s %-5s %8d bytes, places: %s" % (e["id"], e["type"], e["size"], ", ".join(places) or "none"))
check("E10 every file is the one that is announced, passes the panel's checks and keeps to its places, 255 for a GIF, 72 for a boot animation, with its picture, its credit and its licence", not wrong and clips.MOST == {"gif": 255, "boot": 72}, str(wrong))
check("E10 brightness and speed: the top of the page, that the keyboard does not draw again, is the same at every level, in the themes of the list as in those of the panel", len(mixed) == 6 + list(kinds.values()).count("theme") and not any(mixed.values()), str({k: v for k, v in mixed.items() if v})[:300])
alone = {n for n in before if not n.startswith("creator-kit/")}
check("E10 nothing else is in the folder", alone == theirs, str(alone ^ theirs))
panel.fetch = get
c.get("/api/community?force=1")
sent = list(kb.sent)
got = {e["id"]: c.post("/api/community/install", id=e["id"]) for e in listing}
check("E10 the panel installs each of them from there, and nothing goes to the keyboard", all(r["ok"] for r in got.values()) and {e["id"] for e in c.get("/api/community")["items"] if e["installed"] and not e["update"]} == set(kinds) and kb.sent == sent and not kb.faults,
      str({k: r for k, r in got.items() if not r["ok"]})[:300])

# ---------------------------------------------------------------- E11 the creator's kit
kit = {n[len("creator-kit/"):]: data for n, data in before.items() if n.startswith("creator-kit/")}
pages = {n: data.decode("utf-8").replace("\r\n", "\n") for n, data in kit.items() if n.endswith((".md", ".html"))}
b = io.BytesIO()
with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as o:
    for n in kit:
        if n.startswith("starter/"):
            o.writestr(n[len("starter/"):], kit[n])
try:
    start = sharing.unpack(b.getvalue(), os.path.join(store, "checked"), P.THEMES, verify=panel.verify, keep=False)[0]
except sharing.ThemeError as x:
    start = {"id": str(x)}
first = {n[len("starter/"):]: data for n, data in kit.items() if n.startswith("starter/")}
check("E11 its first theme, zipped as its guide says, passes the panel's checks, and leaves nothing behind when the dial turns", start["id"] == "mon-atelier" and not left_behind(first), str((start, left_behind(first)))[:200])
shop = pages["ATELIER.html"]
held = json.loads(re.search(r"^const ASSETS=(\{.*\});$", shop, re.M).group(1))
check("E11 its workshop has the same first theme, the project's map, the names of the built-in themes and the limits of the panel, and reads nothing from the network", json.loads(base64.b64decode(held["map"])) == sharing.reference_map(P.THEMES)
      and all(base64.b64decode(data) == first.get(n, kit.get("options/" + n)) for n, data in held["sample"].items())
      and set(re.findall(r'"([\w-]+)"', re.search(r"reserved = new Set\((.*?)\)", shop).group(1))) == {t.id for t in P.themes.scan(P.THEMES)} and {k: int(n) for k, n in re.findall(r'\["(boot|gif)","\w+\.gif",(\d+)\]', shop)} == clips.MOST
      and "default-src 'none'" in shop and "connect-src 'none'" in shop and not re.search(r'src\s*=\s*["\']|https?://', shop))
asked, choices = re.findall(r"^      label: (.+)$", form, re.M), re.findall(r"^        - ([^:\n]+)$", form, re.M)
halves = pages["THEME_SUBMISSION.md"].split("\n## English\n")
check("E11 its page on submitting follows the form, field by field, with the three types and their limits, in both languages", len(halves) == 2 and all(re.findall(r"^\d+\. \*\*(.+?)\*\*", half, re.M)[1:] == asked and re.findall(r"^\| \*\*(.+?)\*\* \|", half, re.M) == choices
      and [[int(n) for n in re.findall(r"\d+", line)] for line in re.findall(r"^\| \*\*.+?\| (?:`.gif`.*?|`.gk600theme.zip`) \| (.*) \|$", half, re.M)] == [[clips.MOST["gif"], reader.TYPES["gif"] >> 20], [clips.MOST["boot"], 36, reader.TYPES["boot"] >> 20], [reader.TYPES["theme"] >> 20]]
      for half in halves) and choices == ["GIF", "Startup animation / Démarrage", "Theme / Thème"], str((asked, choices)))


def words(text):
    """What is read of a page: its words, without the marks, the tags and the addresses."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text)) if text.startswith("<") else re.sub(r"\]\([^)\s]*\)|^\d+\. |^```\w*", " ", text, flags=re.M)
    return re.findall(r"\w+", text)


articles = dict(re.findall(r'<article id="(\w+)"[^>]*>(.*?)</article>', pages["GUIDES.html"], re.S))
twice = {"fr": "CREATOR_GUIDE_FR.md", "en": "CREATOR_GUIDE_EN.md", "atlas": "reference/ATLAS.md", "format": "FORMAT_1.md", "github": "THEME_SUBMISSION.md"}
other = [n for k, n in twice.items() if words(articles.get(k, "<")) != words(pages[n])]
check("E11 GUIDES.html, to read without the Internet, says word for word what its five other pages say", set(articles) == set(twice) and not other, str(other))
lost = []
for n, text in pages.items():
    for to in re.findall(r'(?:href|src)="([^"]+)"', text) if n.endswith(".html") else re.findall(r"\]\(([^)\s]+)\)", text):
        path, _, part = to.partition("#")
        if to.startswith("https://"):
            fine = to.startswith(("https://github.com/", "https://creativecommons.org/licenses/by/4.0/"))
        else:
            there = os.path.normpath(os.path.join(real, "creator-kit", os.path.dirname(n), path))
            fine = (not path or os.path.exists(there)) and (not part or 'id="%s"' % part in pages[os.path.basename(path) or n])
        if not fine:
            lost.append("%s: %s" % (n, to))
check("E11 every link of the kit leads somewhere, and only to GitHub or to the licence outside of it", not lost, str(lost))

server.shutdown()
panel.close()
shutil.rmtree(store, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
