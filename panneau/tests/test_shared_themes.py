#!/usr/bin/env python3
"""
test_shared_themes.py - themes shared as files and through the community gallery: what is exported
(the clock too), what is accepted, everything that must be refused, the gallery and its tool. On a
fake keyboard and without network: no hardware, no MSI file.

Usage:  python test_shared_themes.py
"""

import http.client
import io
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_clock as gc  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_theme as th  # noqa: E402
from PIL import Image  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


class Client:
    def __init__(self, server, token=True):
        self.port, self.token = server.port, server.token if token else "x"

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        h = dict({"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token}, **(headers or {}))
        if isinstance(body, dict):
            body, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, (json.loads(data) if "json" in (r.getheader("Content-Type") or "") else data)


def files(pack):
    z = zipfile.ZipFile(io.BytesIO(pack))
    return {n: z.read(n) for n in z.namelist()}


def zipped(content, method=zipfile.ZIP_DEFLATED):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", method) as z:
        for n, d in content.items():
            z.writestr(n, d if isinstance(d, bytes) else json.dumps(d, ensure_ascii=False).encode("utf-8"))
    return buf.getvalue()


def png(size, color=(200, 30, 30), fmt="PNG", **k):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt, **k)
    return buf.getvalue()


kb = fake.FakeKeyboard(clock=True)
usb, panel, server = fake.new_panel(kb)
c = Client(server)
fetched = []


def no_network(url, limit):
    fetched.append(url)
    raise OSError("no network in this test")


panel.fetch = no_network
shared = panel.user_themes

# ---------------------------------------------------------------- X1 what is shared
for t in th.list_themes():
    st, pack = c.req("GET", "/api/theme/export/" + t.id)
    got = files(pack) if st == 200 else {}
    names = {n for v in th._names(t.meta).values() for n in v} | {"theme.json"}
    check("X1 %s exported: its files and nothing else, clock included" % t.id, set(got) == names
          and {"clock_fr.dat", "clock_en.dat"} <= set(got) and json.loads(got["theme.json"]).get("clock")
          and all(got[n] == open(os.path.join(t.dir, n), "rb").read() for n in names - {"theme.json"}), str(sorted(got)))
check("X1 unknown theme: refused", c.req("GET", "/api/theme/export/nope")[1]["error"] == "theme_user")
check("X1 without the page's token: refused", Client(server, token=False).req("GET", "/api/theme/export/neon")[0] == 403)

base = files(c.req("GET", "/api/theme/export/neon")[1])
META = json.loads(base["theme.json"])


def theme(**meta):
    """A shared theme made from Neon, as its author would."""
    m = dict(META, id="aurora", name={"fr": "Aurore", "en": "Aurora"}, author={"name": "Sam"}, version="1")
    for k, v in meta.items():
        if v is None:
            m.pop(k, None)
        else:
            m[k] = v
    return dict(base, **{"theme.json": json.dumps(m, ensure_ascii=False).encode("utf-8")})


def send(content):
    data = content if isinstance(content, bytes) else zipped(content)
    return c.req("POST", "/api/theme/import", data, {"X-File-Name": "x.gk600theme.zip"})


# ---------------------------------------------------------------- X2 what is accepted
st, r = send(theme())
listed = {x["id"]: x for x in c.req("GET", "/api/status")[1]["themes"]}
check("X2 imported: installed among the themes, with its author and its clock", st == 200 and not r["replaced"]
      and listed["aurora"]["source"] == "user" and listed["aurora"]["author"] == "Sam" and listed["aurora"]["clock"]
      and listed["neon"]["source"] == "builtin", str(r)[:200])
again = files(c.req("GET", "/api/theme/export/aurora")[1])
check("X2 exported again: the same files", {k: v for k, v in again.items() if k != "theme.json"} ==
      {k: v for k, v in base.items() if k != "theme.json"} and json.loads(again["theme.json"])["author"] == {"name": "Sam"})
opts = {"id": "aurora", "lang": "fr", "layers": {"clock": {"idle_s": 60, "off_s": 900, "night_on": 22, "night_off": 7}}}
mine = c.req("POST", "/api/theme", opts)[1]
one = panel.items[mine["id"]]["payload"]
other = c.req("POST", "/api/theme", dict(opts, id="neon"))[1]
check("X2 it writes exactly what the original writes, clock included", mine["layers"] == ["clock"] and one == panel.items[other["id"]]["payload"])
st, r = send(theme(clock=None, gif=None, boot=None))
check("X2 clock, GIF and boot animation are optional", st == 200 and r["replaced"] and not r["theme"]["clock"]
      and not r["theme"]["gif"] and not r["theme"]["boot"], str(r)[:200])
check("X2 only the files theme.json names are kept", not {"clock_fr.dat", "screen.gif", "boot.gif"}
      & set(os.listdir(os.path.join(shared, "aurora"))), str(os.listdir(os.path.join(shared, "aurora"))))
st, r = send(theme(name={"fr": "A" * 200, "en": "Tab\there\u202e"}, version="2" * 50))
check("X2 texts shortened and cleaned", st == 200 and len(r["theme"]["name"]["fr"]) == 80
      and r["theme"]["name"]["en"] == "Tabhere" and len(r["theme"]["version"]) == 20, str(r)[:300])
by_hand = theme(author="Ana", name={"en": "Mine"}, description={"en": "Mine."})
by_hand["theme.json"] = b"\xef\xbb\xbf" + by_hand["theme.json"]
by_hand["map.json"] = json.dumps(json.loads(by_hand["map.json"])).encode("utf-8")
st, r = send(by_hand)
check("X2 files saved by any editor are understood (mark at the start, other layout, author as text)", st == 200
      and r["theme"]["author"] == "Ana" and r["theme"]["name"] == {"en": "Mine"}, str(r)[:300])

# ---------------------------------------------------------------- X3 what is refused
clock = base["clock_fr.dat"]


def broken_clock(at, value, fix=True):
    """The clock with one header byte changed, sums made right again: only the strict checks can see it."""
    b = bytearray(clock)
    b[at] = value
    if fix:
        struct.pack_into("<I", b, 12, sum(b[gc.HEAD:-4]) & 0xFFFFFFFF)
        struct.pack_into("<H", b, 94, sum(b[:94]) & 0xFFFF)
    return bytes(b)


def far_table():
    b = bytearray(clock)
    struct.pack_into("<I", b, 52, len(b) - 100)                 # the day background would be read past the end
    struct.pack_into("<H", b, 94, sum(b[:94]) & 0xFFFF)
    return bytes(b)


big = io.BytesIO()
Image.new("RGB", (160, 96)).save(big, "GIF", save_all=True, duration=20,
                                 append_images=[Image.new("RGB", (160, 96), (k % 256, k // 256 * 90, 40)) for k in range(1, 300)])
encrypted = bytearray(zipped(theme(), zipfile.ZIP_STORED))
for sig, at in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):         # the "encrypted" flag, on every entry
    i = encrypted.find(sig)
    while i >= 0:
        encrypted[i + at] |= 1
        i = encrypted.find(sig, i + 4)
map2 = json.loads(base["map.json"])
map2["resources"][5]["addr"] = "0x%06X" % (int(map2["resources"][5]["addr"], 16) + 2)
before = {n: sorted(os.listdir(os.path.join(shared, n))) for n in os.listdir(shared)}
REFUSED = [
    ("not a zip", b"hello"), ("an empty file", b""),
    ("a file outside the theme's folder", dict(theme(), **{"../evil.py": b"x"})),
    ("a sub-folder", dict(theme(), **{"sub/": b""})),
    ("too many files", dict(theme(), **{"x%d.png" % i: b"" for i in range(30)})),
    ("a file of 5 MB once unpacked", dict(theme(), **{"zero.png": bytes(5 << 20)})),
    ("no theme.json", {k: v for k, v in base.items() if k != "theme.json"}),
    ("theme.json that is not JSON", dict(base, **{"theme.json": b"{"})),
    ("another format", theme(format=2)), ("an id with a path", theme(id="../neon")),
    ("the id of a built-in theme", theme(id="neon")), ("no picture of the menus", theme(atlas=None)),
    ("menus named without a language", theme(atlas="atlas_en.png")),
    ("a map given per language", theme(map={"en": "map.json"})),
    ("a file it names but does not hold", theme(home_picture="other.png")),
    ("theme.json used as a picture", theme(home_picture="theme.json")),
    ("a file name with a path", theme(home_picture="..\\home.png")),
    ("a map that writes elsewhere", dict(theme(), **{"map.json": json.dumps(map2).encode()})),
    ("a home picture of another size", dict(theme(), **{"home.png": png((160, 96))})),
    ("a JPEG named .png", dict(theme(), **{"home.png": png((160, 65), fmt="JPEG")})),
    ("a damaged picture", dict(theme(), **{"atlas_fr.png": base["atlas_fr.png"][:-3000]})),
    ("a GIF of 300 frames", dict(theme(), **{"screen.gif": big.getvalue()})),
    ("an encrypted zip", bytes(encrypted)), ("no name", theme(name={})),
    ("a name in another language", theme(name={"de": "x"})),
    ("a clock without English", theme(clock={"fr": "clock_fr.dat"})),
    ("a damaged clock", dict(theme(), **{"clock_en.dat": broken_clock(5000, clock[5000] ^ 1, fix=False)})),
    ("a clock whose digits leave the screen", dict(theme(), **{"clock_fr.dat": broken_clock(27, 158)})),
    ("a clock whose bar leaves the screen", dict(theme(), **{"clock_fr.dat": broken_clock(40, 95)})),
    ("a clock whose date does not fit", dict(theme(), **{"clock_fr.dat": broken_clock(35, 3)})),
    ("a clock that points outside its file", dict(theme(), **{"clock_en.dat": far_table()})),
    ("a picture as a clock", dict(theme(), **{"clock_en.dat": base["home.png"]})),
]
for what, content in REFUSED:
    st, r = send(content)
    check("X3 refused: %s" % what, st == 400 and r["error"] == "theme_file" and len(r["detail"]) > 12, "%s %s" % (st, str(r)[:200]))
st, r = c.req("POST", "/api/theme/import", bytes(th.MAX_PACK + 1), {"X-File-Name": "big.zip"})
check("X3 refused: a file over 8 MB, with a clear reason", st == 400 and r["error"] == "theme_file" and "8 MB" in r["detail"], str(r))
check("X3 nothing left behind by the refused files", {n: sorted(os.listdir(os.path.join(shared, n)))
                                                      for n in os.listdir(shared)} == before)

# ---------------------------------------------------------------- X4 removing
send(theme())
panel.state.data["theme"] = {"id": "aurora", "lang": "fr", "name": "Aurore", "active": True}
check("X4 a built-in theme cannot be removed", c.req("POST", "/api/theme/remove", {"id": "neon"})[1]["error"] == "theme_user"
      and th.find("neon"))
check("X4 nor anything outside the folder", c.req("POST", "/api/theme/remove", {"id": "../themes/aurora"})[0] == 400
      and os.path.isdir(os.path.join(shared, "aurora")))
st, r = c.req("POST", "/api/theme/remove", {"id": "aurora"})
check("X4 a shared one is, and the panel no longer counts on it to redraw the menus", st == 200
      and not os.path.exists(os.path.join(shared, "aurora")) and c.req("GET", "/api/status")[1]["theme"] is None)

# ---------------------------------------------------------------- X5 the gallery
check("X5 nothing was asked to the Internet so far", fetched == [], str(fetched))
st, r = c.req("GET", "/api/community")
check("X5 no network: said so, once", st == 502 and r["error"] == "community_offline" and len(fetched) == 1, str(r))
store = tempfile.mkdtemp(prefix="gk600_gallery_")
gallery = os.path.join(store, "community-themes")
shutil.copytree(os.path.join(REPO, "community-themes"), gallery)
os.makedirs(os.path.join(store, "panneau"))
for n in ("gk600_theme.py", "gk600_clock.py", "themes"):
    src = os.path.join(REPO, "panneau", n)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(store, "panneau", n))
shutil.copytree(os.path.join(REPO, "gk600"), os.path.join(store, "gk600"))


def tool(*args):
    return subprocess.run([sys.executable, "-I", os.path.join(gallery, "add_theme.py")] + list(args), capture_output=True, text=True)


def pack_file(name, content):
    path = os.path.join(store, name)
    with open(path, "wb") as f:
        f.write(zipped(content))
    return path


r1 = tool(pack_file("a.zip", theme()), "--version", "1")
index = json.load(open(os.path.join(gallery, "index.json"), encoding="utf-8"))
check("X6 the maintainer's tool adds a theme", r1.returncode == 0 and [(e["type"], e["id"]) for e in index["items"]] == [("theme", "aurora")]
      and index["items"][0]["author"] == "Sam" and sorted(os.listdir(os.path.join(gallery, "aurora"))) ==
      ["aurora.gk600theme.zip", "preview_en.png", "preview_fr.png"], r1.stdout + r1.stderr)
r2 = tool(pack_file("b.zip", dict(theme(), **{"home.png": png((10, 10))})))
check("X6 and refuses what the panel would refuse", r2.returncode != 0 and "refused" in r2.stderr, r2.stdout + r2.stderr)


def fetch(url, limit):
    fetched.append(url)
    if not url.startswith(P.COMMUNITY_BASE):
        raise ValueError("refused address")
    with open(os.path.join(gallery, *url[len(P.COMMUNITY_BASE):].split("/")), "rb") as f:
        return f.read(limit)


panel.fetch = fetch
st, r = c.req("GET", "/api/community")
check("X7 the gallery lists it, not installed yet", st == 200 and [(e["id"], e["installed"]) for e in r["themes"]] == [("aurora", False)], str(r)[:300])
n = len(fetched)
c.req("GET", "/api/community")
check("X7 the list is kept for a while: no new request", len(fetched) == n)
st, data = c.req("GET", "/api/community/preview/aurora?lang=fr")
check("X7 its picture is shown", st == 200 and data[:4] == b"\x89PNG")
st, r = c.req("POST", "/api/community/install", {"id": "aurora"})
e = c.req("GET", "/api/community")[1]["themes"][0]
check("X7 installed in one click, with its clock; no update offered for the same file", st == 200 and r["theme"]["id"] == "aurora"
      and r["theme"]["clock"] and e["installed"] and not e["update"], "%s %s" % (str(r)[:200], e))
tool(pack_file("c.zip", theme(description={"en": "Brighter."})))
e = c.req("GET", "/api/community?force=1")[1]["themes"][0]
c.req("POST", "/api/community/install", {"id": "aurora"})
e2 = c.req("GET", "/api/community")[1]["themes"][0]
check("X7 another file under the same name is an update, whatever its version label; gone once installed",
      e["installed"] and e["update"] and e2["installed"] and not e2["update"], "%s %s" % (e, e2))
with open(os.path.join(gallery, "aurora", "aurora.gk600theme.zip"), "ab") as f:
    f.write(b"x")
st, r = c.req("POST", "/api/community/install", {"id": "aurora"})
check("X8 a file that does not match the list is refused", st == 400 and r["error"] == "community_mismatch", str(r))
good = json.load(open(os.path.join(gallery, "index.json"), encoding="utf-8"))["items"][0]
bad = [dict(good, id="../x"), dict(good, id="b2", file="aurora/../../x.zip"), dict(good, id="b3", file="https://evil.example/x.zip"),
       dict(good, id="b4", sha256="0"), dict(good, id="b5", size=th.MAX_PACK + 1), {"id": "b6"}, "x", dict(good, id="b7", preview=[])]
check("X8 bad entries of the list are left out", [e["id"] for e in P.community_entries(json.dumps(
      {"format": 1, "items": bad + [good]}).encode())] == ["aurora"])
send(theme(id="other", version="mine"))
swapped = zipped(theme(id="other"))
with open(os.path.join(gallery, "aurora", "aurora.gk600theme.zip"), "wb") as f:
    f.write(swapped)
with open(os.path.join(gallery, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"format": 1, "items": [dict(good, sha256=th.sha256(swapped), size=len(swapped))]}, f)
c.req("GET", "/api/community?force=1")
st, r = c.req("POST", "/api/community/install", {"id": "aurora"})
check("X8 a file that holds another theme is refused, and does not touch the one of that name", st == 400
      and r["error"] == "theme_file" and th.find("other", user_folder=shared).meta["version"] == "mine", str(r))
try:
    P.fetch_url("https://example.com/index.json", 100)
    refused = False
except ValueError:
    refused = True
check("X8 the panel only downloads from the gallery's folder", refused and P.COMMUNITY_BASE.startswith("https://raw.githubusercontent.com/Iroamstaff/"))
r3 = tool("--remove", "aurora")
check("X9 the tool removes a theme", r3.returncode == 0 and json.load(open(os.path.join(gallery, "index.json")))["items"] == []
      and not os.path.exists(os.path.join(gallery, "aurora")), r3.stdout + r3.stderr)
published = json.load(open(os.path.join(REPO, "community-themes", "index.json"), encoding="utf-8"))
ok = published["format"] == 1 and len(P.community_entries(json.dumps(published).encode())) == len(published["items"])
for e in published["items"]:
    data = open(os.path.join(REPO, "community-themes", *e["file"].split("/")), "rb").read()
    ok = ok and len(data) == e["size"] and th.sha256(data) == e["sha256"]
check("X9 the gallery of this repository is valid (%d entries)" % len(published["items"]), ok)
caught = []
server.handle_error = lambda *a: caught.append(sys.exc_info()[1])
whole = ("GET /api/theme/export/neon HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nX-Token: %s\r\n\r\n" % (server.port, server.token)).encode()
for said in (whole, whole[:20], b"") * 5:                      # the window is closed while the server answers, or while it reads (Windows)
    k = socket.create_connection(("127.0.0.1", server.port))
    k.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
    k.sendall(said)
    k.close()
asked, closed, seen = threading.Event(), threading.Event(), panel.news_seen
panel.news_seen = lambda: (asked.set(), closed.wait(5), seen())
k = socket.create_connection(("127.0.0.1", server.port))       # or while the panel does what was asked
k.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
k.sendall(whole.replace(b"GET /api/theme/export/neon", b"POST /api/news/seen"))
asked.wait(5)
k.close()
closed.set()
time.sleep(1)
panel.news_seen = seen
wrong = [x for x in panel.lines if "request error" in x]
check("X9 page closed in the middle of a request or of its answer: no error in the panel's window, nor in its log", not caught and not wrong
      and c.req("GET", "/api/status")[0] == 200, str((caught[:2], [x[:200] for x in wrong[:1]])))
check("X9 the fake keyboard never got anything it did not expect", not kb.faults, str(kb.faults[:3]))

server.shutdown()
panel.close()
shutil.rmtree(store, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
