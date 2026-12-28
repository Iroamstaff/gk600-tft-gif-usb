#!/usr/bin/env python3
"""
test_theme.py - the themes as a folder of gk600/features/: what is ready to be written and how it was prepared, the
pictures the page checks (drawn from the very bytes that are written), a shared file checked before it is installed, the
gallery that is only read when it is asked for, and the last click that is for one keyboard. What the bytes of a theme
are, and what a shared file may hold, is checked in panneau/tests/test_themes.py and test_shared_themes.py.
On a fake keyboard (panneau/tests/fake_keyboard.py): no hardware, no MSI file, no network.

Usage:  python test_theme.py
"""

import datetime
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..", "..", "..", "panneau", "tests")))
from PIL import Image  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_theme as older  # noqa: E402
from gk600.core import CoreError, pictures  # noqa: E402
from gk600.features.theme import gallery, sharing, themes  # noqa: E402
from gk600.features.theme import feature as F  # noqa: E402
from gk600.hw import memmap  # noqa: E402

results, asked = [], []
work = tempfile.mkdtemp(prefix="gk600_theme_")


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

    def state(self, name="theme"):
        return self.req("GET", "/api/features/" + name)[1]["state"]

    def picture(self, view):
        code, got = self.req("GET", "/api/features/theme/picture?view=" + view)
        return Image.open(io.BytesIO(got)).convert("RGB") if code == 200 else None


def ended():
    for _ in range(300):
        if not panel.job.active:
            return panel.job.snapshot()
        time.sleep(0.05)
    return panel.job.snapshot()


kb = fake.FakeKeyboard(clock=True)
kb.set_time(datetime.datetime.now())
usb, panel, server = fake.new_panel(kb)
c = Client(server)
c.req("GET", "/api/status")
panel.session.catch_up()

# ---------------------------------------------------------------- H1 what the page knows of the themes
s = c.state()
check("H1 the themes of this PC, and nothing ready yet", {t["id"] for t in s["themes"]} == {"atome", "grimoire", "neon", "sakura", "studio", "terminal"} and s["prepared"] is None, str(s["prepared"]))
check("H1 each one says what it has", all({"id", "name", "source", "gif", "boot", "clock"} <= set(t) and t["source"] == "builtin" and t["gif"] and t["boot"] and t["clock"] for t in s["themes"]), str(s["themes"][0]))
check("H1 no home picture of the user yet: there is none to keep", s["home"] is None)
check("H1 the older script has the same themes, under the same names", older.find("studio").id == "studio" and issubclass(older.Theme, themes.Theme) and older.compose is not None)

# ---------------------------------------------------------------- H2 prepared, and prepared again
code, got = c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "boot": True, "gif": False, "keep_home": False})
p = c.state()["prepared"]
item = panel.items[p["item"]]
check("H2 prepared: under a number of its own, with the way it was made", code == 200 and p["item"] == got["id"] and p["theme"] == "studio" and p["options"] == {"lang": "fr", "boot": True, "gif": False, "keep_home": False}, str(p))
check("H2 how much there is to send", p["info"]["screen_pages"] == len(item["payload"]) // 4096 and p["info"]["gif_pages"] == 0 and p["info"]["pages"] == p["info"]["screen_pages"] and p["info"]["gif"] is None, str(p["info"]))
check("H2 what its boot animation became, out of 72 places", 0 < p["info"]["boot"]["slots"] <= p["info"]["boot"]["max"] == 72 and p["info"]["boot"]["frames"] <= p["info"]["boot"]["frames_in"], str(p["info"]["boot"]))
check("H2 the clock of the theme goes with it: this keyboard has one", p["layers"] == ["clock"] and c.state("clock")["theme"]["ready"] is True, str(p["layers"]))
c.req("POST", "/api/theme", {"id": "studio", "lang": "en", "boot": False, "gif": True, "keep_home": True})
q = c.state()["prepared"]
check("H2 another way: another number, the first one cannot be sent any more", q["item"] != p["item"] and p["item"] not in panel.items and c.req("POST", "/api/job", {"kind": "theme", "id": p["item"]})[1]["error"] == "file_again")
check("H2 the home picture was not kept, since there is none: that is said", q["options"] == {"lang": "en", "boot": False, "gif": True, "keep_home": False}, str(q["options"]))
check("H2 without its boot animation: fewer pages, its GIF counted apart", q["info"]["boot"] is None and q["info"]["screen_pages"] < p["info"]["screen_pages"] and q["info"]["gif_pages"] * 4096 == len(panel.items[q["item"]]["stream"]) and 0 < q["info"]["gif"]["slots"] <= 255, str(q["info"]))
check("H2 nothing went to the keyboard", not any(x.startswith(("04 38", "04 72")) for x in kb.sent), str(kb.sent))
code, got = c.req("POST", "/api/theme", {"id": "nobody", "lang": "fr"})
check("H2 a theme that is not there: refused, what was ready stays", code >= 400 and c.state()["prepared"]["item"] == q["item"], str(got))

# ---------------------------------------------------------------- H3 the pictures the user checks
for theme_id, lang in (("sakura", "fr"), ("terminal", "en")):
    c.req("POST", "/api/theme", {"id": theme_id, "lang": lang, "boot": True, "gif": False})
    ready = panel.items[c.state()["prepared"]["item"]]
    seen = {v: c.picture(v) for v in ("home", "menus", "boot")}
    check("H3 %s: its home screen, a menu and the end of its boot animation, three times their size" % theme_id, all(im is not None and im.size == (480, 288) for im in seen.values()))
    panel.accept_risk("RISQUE", panel.status()["keyboard"]["key"])
    c.req("POST", "/api/job", {"kind": "theme", "id": ready["id"]})
    job = ended()
    screen = bytes(kb.flash[:len(ready["payload"])])
    same = {v: F.picture(screen, v).resize((480, 288), 0).tobytes() == im.tobytes() for v, im in seen.items()}
    check("H3 %s: they are what the keyboard holds once it is written, dot for dot" % theme_id, job["state"] == "done" and all(same.values()), str((job["error"], same)))
    tile = pictures.image(screen[memmap.EFFECTS:memmap.EFFECTS + memmap.FRAME]).resize((480, 288), 0)
    drawn = {r["addr"]: (r["what"], r["w"], r["h"]) for r in older.find(theme_id).resources}
    check("H3 %s: the menu is a page of the effects" % theme_id, tile.tobytes() == seen["menus"].tobytes() and drawn.get(memmap.EFFECTS) == ("effects", 160, 96), str(drawn.get(memmap.EFFECTS)))
    icons = [((i.x, i.y), i.at[k], i.w, i.h) for i, k in ((memmap.ICONS["usb"], 1), (memmap.ICONS["charge"], 0))]       # its cable, its battery that charges
    home = F.picture(screen, "home")
    check("H3 %s: the home screen is the one of a keyboard on its cable, as it is when this is written" % theme_id,
          all(home.crop((x, y, x + w, y + h)).tobytes() == pictures.image(screen[a:a + w * h * 2], w, h).tobytes() for (x, y), a, w, h in icons))
c.req("POST", "/api/theme", {"id": "neon", "lang": "fr", "boot": False, "gif": False})
check("H3 without a boot animation in the write, there is no picture of one", c.picture("boot") is None and c.picture("home") is not None)
check("H3 nor of anything else", c.req("GET", "/api/features/theme/picture?view=keys")[0] == 404 and c.req("GET", "/api/features/gif/picture?view=home")[0] == 404)
c.req("POST", "/api/features/theme/draft", {"data": None})
check("H3 dropped: no picture stays", c.picture("home") is None and c.state()["prepared"] is None)

# ---------------------------------------------------------------- H4 the home picture of the user
Image.new("RGB", (160, 65), (10, 120, 60)).save(os.path.join(work, "moi.png"))
with open(os.path.join(work, "moi.png"), "rb") as f:
    code, got = c.req("POST", "/api/file?kind=home", raw=f.read(), **{"X-File-Name": "moi.png"})
c.req("POST", "/api/job", {"kind": "home", "id": got["id"]})
check("H4 a picture of the user is on the keyboard: it can be kept, under its name", ended()["state"] == "done" and c.state()["home"] == "moi.png", str(c.state()["home"]))
c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "boot": False, "gif": False, "keep_home": True})
kept = c.picture("home").getpixel((60, 90))
c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "boot": False, "gif": False, "keep_home": False})
check("H4 kept, or replaced by the one of the theme: the picture to check says which", max(abs(a - b) for a, b in zip(kept, (10, 120, 60))) < 9 and c.picture("home").getpixel((60, 90)) != kept, str(kept))

# ---------------------------------------------------------------- H5 the last click is for one keyboard
c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "boot": True, "gif": True})
ready, plug = c.state()["prepared"]["item"], c.req("GET", "/api/status")[1]["keyboard"]["plug"]
before = len(kb.sent)
usb.plug()
usb.plug(kb)                                               # the same one, taken out and put back: nobody can tell
code, got = c.req("POST", "/api/job", {"kind": "theme", "id": ready, "plug": plug})
check("H5 the cable was out since the draft was checked: refused, not even the GIF leaves", got["error"] == "risk_changed" and not [x for x in kb.sent[before:] if x.startswith(("04 38", "04 72"))], str(got))
check("H5 the draft is still there, for another look", c.state()["prepared"]["item"] == ready and c.state()["pending"])
panel.session.catch_up()
now = c.req("GET", "/api/status")[1]["keyboard"]["plug"]
code, got = c.req("POST", "/api/job", {"kind": "theme", "id": ready, "plug": now})
job = ended()
check("H5 checked again, for the one that is there: sent", now != plug and job["state"] == "done" and [x["id"] for x in job["steps"]] == ["gif", "restart", "check", "screen"] and (job["item"], job["lang"]) == (ready, "fr"), str(job))
check("H5 the older page does not say which keyboard it looked at: as before", c.req("POST", "/api/job", {"kind": "theme", "id": ready})[0] == 200 and ended()["state"] == "done")

# ---------------------------------------------------------------- H6 a file: checked, then installed
z = zipfile.ZipFile(io.BytesIO(panel.export_theme("neon")))


def packed(change=None, **meta):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            data = z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), **meta)).encode()
            o.writestr(n, (change or {}).get(n, data))
    return b.getvalue()


own = {"id": "aurora", "name": {"en": "Aurora", "fr": "Aurore"}, "version": "1"}
code, got = c.req("POST", "/api/theme/import?check=1", raw=packed(**own), **{"X-File-Name": "aurora.zip"})
check("H6 only checked: what it is, and nothing of it on this PC", code == 200 and got["theme"]["id"] == "aurora" and got["replaced"] is False and not os.path.exists(os.path.join(panel.user_themes, "aurora"))
      and "aurora" not in {t["id"] for t in c.state()["themes"]}, str(got)[:200])
bad = packed({"home.png": z.read("preview_en.png")}, **own)
first, second = (c.req("POST", "/api/theme/import" + q, raw=bad, **{"X-File-Name": "a.zip"})[1] for q in ("?check=1", ""))
check("H6 a file that would be refused is refused already, for the same reason", first["error"] == second["error"] == "theme_file" and first["detail"] == second["detail"], str((first, second)))
rev = c.req("GET", "/api/status")[1]["features"]["theme"]["rev"]
code, got = c.req("POST", "/api/theme/import", raw=packed(**own), **{"X-File-Name": "aurora.zip"})
check("H6 installed: among the others, and the page is told that the list changed", code == 200 and "aurora" in {t["id"] for t in c.state()["themes"]} and c.req("GET", "/api/status")[1]["features"]["theme"]["rev"] != rev)
code, got = c.req("POST", "/api/theme/import?check=1", raw=packed(**dict(own, version="2")), **{"X-File-Name": "aurora.zip"})
check("H6 the same name again: it says it would replace it, and does not yet", got["replaced"] is True and [t["version"] for t in c.state()["themes"] if t["id"] == "aurora"] == ["1"], str(got)[:200])
c.req("POST", "/api/theme", {"id": "aurora", "lang": "fr", "boot": False, "gif": False})
old = c.state()["prepared"]["item"]
c.req("POST", "/api/theme/import", raw=packed(**dict(own, version="2")), **{"X-File-Name": "aurora.zip"})
check("H6 replaced: what was made from the older one cannot be sent", c.state()["prepared"] is None and not c.state()["pending"] and c.req("POST", "/api/job", {"kind": "theme", "id": old})[1]["error"] == "file_again")
c.req("POST", "/api/theme", {"id": "aurora", "lang": "fr", "boot": False, "gif": False})
c.req("POST", "/api/theme/remove", {"id": "aurora"})
check("H6 removed: the draft made of it goes too", c.state()["prepared"] is None and "aurora" not in {t["id"] for t in c.state()["themes"]})
c.req("POST", "/api/theme", {"id": "studio", "lang": "fr", "boot": False, "gif": False})
other = c.state()["prepared"]["item"]
c.req("POST", "/api/theme/import", raw=packed(**own), **{"X-File-Name": "aurora.zip"})
c.req("POST", "/api/theme/remove", {"id": "aurora"})
check("H6 another theme comes and goes: the draft stays", c.state()["prepared"]["item"] == other)

# ---------------------------------------------------------------- H7 the gallery of the community
index = {"format": 1, "items": [{"id": "koi", "type": "theme", "name": {"en": "Koi"}, "file": "koi/koi.zip", "sha256": "0" * 64, "size": 10, "preview": {"en": "koi/p.png"}},
                                {"id": "studio", "type": "theme", "name": {"en": "Mine"}, "file": "studio/s.zip", "sha256": "0" * 64, "size": 10, "preview": {"en": "studio/p.png"}}]}
net = {"on": True}


def fetch(url, limit):
    asked.append(url)
    if not net["on"]:
        raise OSError("no network")
    return json.dumps(index).encode() if url.endswith("index.json") else b"0123456789"


said = []
shown = gallery.Gallery("https://example.invalid/", fetch, panel.themes, log=said.append)
check("H7 made with the panel: nothing is asked for", not asked)
first = {t["id"]: t for t in shown.shown(now=1000)}
check("H7 opened: what each one is, for this PC", first["koi"]["installed"] is False and first["koi"]["clash"] is False and first["studio"]["clash"] is True and first["studio"]["installed"] is False and "file" not in first["koi"], str(first))
shown.shown(now=1500)
check("H7 again within ten minutes: the same list, not a word to the Internet", len(asked) == 1)
shown.shown(now=1000 + gallery.Gallery.KEPT_S + 1)
shown.shown(force=True, now=1700)
check("H7 later, or when the user asks: read again", len(asked) == 3 and gallery.Gallery.KEPT_S == 600)
net["on"] = False


def code_of(fn):
    try:
        fn()
    except CoreError as e:
        return e.code
    return None


check("H7 no network: its own code, so that the page can say what still works", code_of(lambda: shown.shown(force=True)) == "community_offline")
check("H7 the one of another file: refused, nothing kept", code_of(lambda: shown.entry("nobody")) == "community_offline" and (net.update(on=True) or code_of(lambda: shown.download(shown.entry("koi")))) == "community_mismatch")
check("H7 a picture that is not one is not passed on", code_of(lambda: shown.preview("koi", "en")) == "community_offline")
wants = []
for has, lang in (("fr en", "fr"), ("fr en", "en"), ("fr en", "de"), ("fr", "en"), ("en", "fr"), ("", "en")):
    index["items"][0]["preview"] = {k: "koi/%s.png" % k for k in has.split()}
    shown.shown(force=True)
    del asked[:]
    code = code_of(lambda: shown.preview("koi", lang))
    wants.append([u.rsplit("/", 1)[1] for u in asked] or code)
check("H7 a picture in the language of the page, else in English, else the one there is; none: said, and nothing is asked for", wants == [["fr.png"], ["en.png"], ["en.png"], ["fr.png"], ["en.png"], "community_offline"], str(wants))
net["on"] = False
code_of(lambda: shown.shown(force=True)), code_of(lambda: shown.download(shown.entry("koi")))
check("H7 the log says how many there are of each type, that the list cannot be had, and which file did not come", "community gallery: 0 gif, 0 boot, 2 theme" in said and "community gallery: not reachable (no network)" in said and "community: download of koi failed (no network)" in said, str(said))
check("H7 a theme never gives an address: only names of files", all(sharing.names_of(json.loads(z.read("theme.json"))) and "/" not in n for n in sharing.names_of(json.loads(z.read("theme.json")))))

check("H8 nothing the keyboard did not expect", not kb.faults, str(kb.faults[:3]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
