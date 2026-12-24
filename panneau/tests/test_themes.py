#!/usr/bin/env python3
"""
test_themes.py - screen themes (panneau/themes): the theme files, the image the panel composes from
them, what the real firmware code draws from that image (Frieren V1.17 code, emulated), and the theme
job through the panel's real web server: the GIF first (04 72, no restart), one restart, then a single
04 38 write. Home picture and boot animation writes keep the theme; the repair removes it.

Usage (from this folder; unicorn, Pillow needed):
  python -I test_themes.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <picture.png>
"""

import hashlib
import http.client
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

from PIL import Image  # noqa: E402
import gk600_restore as g  # noqa: E402
import gk600_gif as gif  # noqa: E402
import gk600_home_picture as hp  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_theme as th  # noqa: E402

fw_path, dump_path, pic_path = sys.argv[1:4]
fw = open(fw_path, "rb").read()
ref = open(dump_path, "rb").read()
assert hashlib.sha256(ref).hexdigest() == g.DUMP_SHA256, "not the reference dump"

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def word(buf, i):
    return buf[2 * i] | buf[2 * i + 1] << 8


def word565(rgb):
    r, gg, b = rgb[:3]
    return (r & 0xF8) << 8 | (gg & 0xFC) << 3 | b >> 3


def themed_spans(t):
    return sorted([(r["addr"], r["addr"] + r["w"] * r["h"] * 2) for r in t.resources]
                  + [(th.HOME_ADDR, th.HOME_ADDR + th.HOME_SIZE)])


def outside_equal(a, b, spans, end):
    pos, same = 0, True
    for s, e in spans:
        same &= a[pos:s] == b[pos:s]
        pos = e
    return same and a[pos:end] == b[pos:end]


ATLAS = {}


def atlas_of(t, lang):
    if (t.id, lang) not in ATLAS:
        ATLAS[(t.id, lang)] = Image.open(t.file("atlas", lang)).convert("RGBA")
    return ATLAS[(t.id, lang)]


def rgb(w):
    return ((w >> 11) & 31) * 255 // 31, ((w >> 5) & 63) * 255 // 63, (w & 31) * 255 // 31


def close565(a, b):
    return (abs((a >> 11) - (b >> 11)) <= 1 and abs(((a >> 5) & 63) - ((b >> 5) & 63)) <= 1
            and abs((a & 31) - (b & 31)) <= 1)


def baked_ok(image, t, lang, r, picture):
    """A baked icon: opaque pixels are the icon, clear ones exactly what the firmware draws under it
    (home picture or background, at the icon's position), soft edges a blend of both."""
    atlas = atlas_of(t, lang)
    icon = atlas.crop((0, r["y"], r["w"], r["y"] + r["h"])).load()
    bg = [r2 for r2 in t.resources if r2["addr"] == 0][0]
    bgt = atlas.crop((0, bg["y"], 160, bg["y"] + 96)).load()
    x0, y0 = r["pos"]
    raw = image[r["addr"]:r["addr"] + r["w"] * r["h"] * 2]
    n = {"opaque": 0, "soft": 0, "clear": 0}
    for y in range(r["h"]):
        for x in range(r["w"]):
            ir, ig, ib, a = icon[x, y]
            got = word(raw, y * r["w"] + x)
            sx, sy = x0 + x, y0 + y
            under = (rgb(word(picture, sy * th.HOME_W + sx)) if r["on"] == "scene" and sy < th.HOME_H
                     else bgt[sx, sy][:3])
            if a == 255:
                ok, k = got == word565((ir, ig, ib)), "opaque"
            elif a == 0:
                ok, k = got == word565(under), "clear"
            else:
                mix = [(c * a + u * (255 - a) + 127) // 255 for c, u in zip((ir, ig, ib), under)]
                ok, k = close565(got, word565(mix)), "soft"
            if not ok:
                return False, "%s pixel (%d,%d) of 0x%06X" % (k, x, y, r["addr"])
            n[k] += 1
    return n["opaque"] > 0 and n["soft"] + n["clear"] > 0, "0x%06X %s" % (r["addr"], n)


t_start = time.time()

# ---------------------------------------------------------------- U1 theme files and the composed image
themes = th.list_themes()
IDS = ["atome", "grimoire", "neon", "sakura", "studio", "terminal"]
check("U1 every theme found (%s), each with both menu languages, home picture, GIF, boot "
      "animation and preview" % ", ".join(IDS), [t.id for t in themes] == IDS
      and all(t.has(k) for t in themes for k in ("home_picture", "gif", "boot", "preview"))
      and all(os.path.isfile(t.file("atlas", lang)) for t in themes for lang in th.LANGS))
counts = {t.id: len(t.resources) for t in themes}
check("U1 same 82 screen resources (80 pictures, 2 selection-bar strips) + the home picture in every theme, "
      "background at 0x000000",
      counts == {i: 82 for i in IDS} and all(t.resources[0]["addr"] == 0 for t in themes), counts)
composed = {}
for t in themes:
    for lang in th.LANGS:
        img = th.compose(ref, t, lang)
        composed[(t.id, lang)] = img
        atlas = atlas_of(t, lang)
        opaque_ok = all(atlas.crop((0, r["y"], r["w"], r["y"] + r["h"])).getextrema()[3][0] == 255
                        and img[r["addr"]:r["addr"] + r["w"] * r["h"] * 2]
                        == th.rgb565le(atlas.crop((0, r["y"], r["w"], r["y"] + r["h"])))
                        for r in t.resources if not r["on"])
        pic = t.home_picture()
        baked = [baked_ok(img, t, lang, r, pic) for r in t.resources if r["on"]]
        check("U1 %s/%s: [0, 0x1A0000) = the reference outside the theme's areas (font, unused pictures)"
              % (t.id, lang), len(img) == th.MENUS_END and outside_equal(img, ref, themed_spans(t), th.MENUS_END))
        check("U1 %s/%s: every screen and menu = its atlas tile (opaque), home picture at 0x17A1CE"
              % (t.id, lang), opaque_ok and img[th.HOME_ADDR:th.HOME_ADDR + th.HOME_SIZE] == pic)
        check("U1 %s/%s: %d icons baked over what the firmware draws under them (battery over the picture, "
              "bottom row over the background)" % (t.id, lang, len(baked)),
              len(baked) == 25 and all(ok for ok, _ in baked), [d for ok, d in baked if not ok][:3])
check("U1 French and English differ only in the menus, not in the home screen",
      composed[("neon", "fr")][:0x109E6] == composed[("neon", "en")][:0x109E6]
      and composed[("neon", "fr")] != composed[("neon", "en")])

# ---------------------------------------------------------------- U2 the user's home picture with a theme
picture = hp.load_picture(pic_path)
neon = th.find("neon")
mine = th.compose(ref, neon, "fr", picture)
bats = [r for r in neon.resources if r["on"] == "scene"]
check("U2 own picture: written at 0x17A1CE, the 7 battery icons redrawn over it, nothing else changes",
      mine[th.HOME_ADDR:th.HOME_ADDR + th.HOME_SIZE] == picture and len(bats) == 7
      and all(baked_ok(mine, neon, "fr", r, picture)[0] for r in bats)
      and all(mine[r["addr"]:r["addr"] + 650] != composed[("neon", "fr")][r["addr"]:r["addr"] + 650] for r in bats)
      and outside_equal(mine, composed[("neon", "fr")],
                        sorted([(r["addr"], r["addr"] + 650) for r in bats] + [(th.HOME_ADDR, th.HOME_ADDR + th.HOME_SIZE)]),
                        th.MENUS_END))

# ---------------------------------------------------------------- U3 broken themes refused
work = tempfile.mkdtemp(prefix="gk600_themes_")


def broken(name, edit_map=None, edit_meta=None, edit_files=None):
    d = os.path.join(work, name)
    shutil.copytree(neon.dir, d)
    if edit_map:
        m = json.load(open(os.path.join(d, "map.json"), encoding="utf-8"))
        edit_map(m)
        json.dump(m, open(os.path.join(d, "map.json"), "w", encoding="utf-8"))
    if edit_meta:
        m = json.load(open(os.path.join(d, "theme.json"), encoding="utf-8"))
        m["id"] = name
        edit_meta(m)
        json.dump(m, open(os.path.join(d, "theme.json"), "w", encoding="utf-8"))
    if edit_files:
        edit_files(d)
    return d


def refused(fn):
    try:
        fn()
        return False
    except th.ThemeError:
        return True


cases = {
    "overlap": lambda m: m["resources"][1].update(addr="0x%06X" % (int(m["resources"][0]["addr"], 16) + 2)),
    "beyond": lambda m: m["resources"][-1].update(addr="0x17F000"),
    "bad_on": lambda m: m["resources"][1].update(on="sky"),
    "off_screen": lambda m: m["resources"][1].update(pos=[150, 10]),
    "no_background": lambda m: m["resources"].pop(0),
}
check("U3 map refused: overlapping areas, area past 0x180000, unknown background, icon off the screen, "
      "no background", all(refused(lambda: th.Theme(broken(k, edit_map=f))) for k, f in cases.items()))
small = th.Theme(broken("small_pic", edit_files=lambda d: Image.new("RGB", (100, 50)).save(os.path.join(d, "home.png"))))
short = th.Theme(broken("short_atlas", edit_files=lambda d: Image.open(os.path.join(d, "atlas_fr.png")).crop(
    (0, 0, 160, 500)).save(os.path.join(d, "atlas_fr.png"))))
escape = th.Theme(broken("escape", edit_meta=lambda m: m.update(home_picture="../neon/home.png")))
check("U3 compose refused: home picture not 160 x 65, atlas too small, file outside the theme folder, "
      "short reference", refused(lambda: th.compose(ref, small, "fr")) and refused(lambda: th.compose(ref, short, "fr"))
      and refused(lambda: th.compose(ref, escape, "fr")) and refused(lambda: th.compose(ref[:0x100000], neon, "fr")))
listed = tempfile.mkdtemp(prefix="gk600_list_")
shutil.copytree(neon.dir, os.path.join(listed, "neon"))
shutil.copytree(os.path.join(work, "overlap"), os.path.join(listed, "overlap"))
check("U3 a broken theme is left out of the list, the others still listed",
      [t.id for t in th.list_themes(listed)] == ["neon"])

# ---------------------------------------------------------------- F1 what the real firmware code draws
import gk600_fw_emu as E  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,  # noqa: E402
                               UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC)


def status_screen_blits(image, sel, locks):
    """Runs the real status-screen code (0xF868 queue + 0xF156 display task); returns its blits
    (flash address, x, y, w, h) in drawing order."""
    saved = E.STUBS.pop(0xF868)
    out = []
    try:
        e = E.FirmwareEmu(fw, E.SpiFlash(16 << 20, init=image + ref[len(image):]))
        uc = e.uc

        def draw(uc, addr, size, _):
            sp = uc.reg_read(UC_ARM_REG_SP)
            out.append((struct.unpack("<I", uc.mem_read(sp, 4))[0], uc.reg_read(UC_ARM_REG_R0),
                        uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)

        def stub(uc, addr, size, _):
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
        uc.hook_add(UC_HOOK_CODE, draw, begin=0x7BF4, end=0x7BF4)
        for a in (0x7A76, 0x7B04, 0x6B60):          # LCD window / pixel push / panel init
            uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
        e.w8(0x200000E8, sel)
        e.w8(0x20000184, locks)
        e.w8(0x20000278, 1)
        e.w8(0x20000201, 1)
        e.call(0xF868)
        for _ in range(e.u8(0x200001E6) + 2):
            e.call(0xF156)
    finally:
        E.STUBS[0xF868] = saved
    return out


EDITION = 0x183FCE                       # Frieren's own picture; the GK600 firmware draws 0x17A1CE there
image = composed[("neon", "fr")]
by_addr = {r["addr"]: r for r in neon.resources}
meta_ok, seen, render_ok = True, set(), True
for sel in (0, 1, 2):
    for locks in (0x00, 0x0F):
        blits = status_screen_blits(image, sel, locks)
        scr = Image.new("RGB", (160, 96))
        for a, x, y, w, h in blits:
            if a == EDITION:
                a, x, y, w, h = th.HOME_ADDR, 0, 0, th.HOME_W, th.HOME_H
            else:
                r = by_addr.get(a)
                seen.add(a)
                if not r or (r["w"], r["h"]) != (w, h):
                    meta_ok = False
                elif a == 0:
                    meta_ok &= (x, y) == (0, 0)
                else:
                    meta_ok &= r["pos"] == [x, y] and r["on"] == ("scene" if y < th.HOME_H else "home_bg")
            scr.paste(th.from_rgb565le(image[a:a + w * h * 2], w, h), (x, y))
        bat = [b for b in blits if b[3:] == (25, 13)][0]
        r = by_addr[bat[0]]
        atlas = atlas_of(neon, "fr")
        icon = atlas.crop((0, r["y"], 25, r["y"] + 13)).load()
        px, pic = scr.load(), neon.home_picture()
        for y in range(13):
            for x in range(25):
                if icon[x, y][3] == 0:
                    render_ok &= word565(px[bat[1] + x, bat[2] + y]) == word(pic, (bat[2] + y) * 160 + bat[1] + x)
check("F1 real status-screen code (3 switch positions x 2 lock states): every icon it draws is a theme "
      "resource of the same size, baked at the very position the firmware draws it",
      meta_ok and len(seen) == 12, sorted(hex(a) for a in seen))
check("F1 drawn as the firmware does, the battery sits on the home picture with no box around it", render_ok)

# ---------------------------------------------------------------- F2 the menus' selection bars
# The display task draws the bar under the chosen item as a plain picture from the flash, at fixed
# places; the themes' menus are laid out for exactly these (panneau/themes/source/layout.py).
BARS = {0x1D: (0x1092C, 36, 46, 20, 3), 0x1E: (0x1092C, 108, 46, 20, 3), 0x1F: (0x1092C, 36, 80, 20, 3),
        0x20: (0x1092C, 108, 80, 20, 3)}                                                      # effects
BARS.update({0x22 + k: (0x109A4, 15 + 30 * k, 50, 11, 2) for k in range(5)})                # colours
BARS.update({0x27 + k: (0x109A4, 15 + 30 * k, 85, 11, 2) for k in range(4)})
BARS.update({0x39: (0x1092C, 30, 52, 15, 2), 0x3A: (0x1092C, 72, 52, 15, 2), 0x3B: (0x1092C, 114, 52, 15, 2),
             0x3C: (0x1092C, 30, 84, 15, 2), 0x3D: (0x1092C, 72, 84, 15, 2), 0x57: (0x1092C, 114, 84, 15, 2)})  # connect
BARS.update({0x37: (0x10806, 23, 79, 49, 2), 0x38: (0x10806, 90, 79, 49, 2), 0x68: (0x10806, 55, 79, 49, 2)})  # settings
BARS.update({0x3E: (0x1092C, 38, 70, 20, 2), 0x3F: (0x1092C, 100, 70, 20, 2)})            # WIN / MAC
BARS.update({0x5B: (0x1092C, 42, 78, 20, 2), 0x5C: (0x1092C, 100, 78, 20, 2)})            # language


def element_blits(image, elem):
    """Queues one display element (0xF850) and runs the real display task (0xF156)."""
    saved = E.STUBS.pop(0xF868)
    out = []
    try:
        e = E.FirmwareEmu(fw, E.SpiFlash(16 << 20, init=image + ref[len(image):]))
        uc = e.uc

        def draw(uc, addr, size, _):
            sp = uc.reg_read(UC_ARM_REG_SP)
            out.append((struct.unpack("<I", uc.mem_read(sp, 4))[0], uc.reg_read(UC_ARM_REG_R0),
                        uc.reg_read(UC_ARM_REG_R1), uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3)))
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)

        def stub(uc, addr, size, _):
            uc.reg_write(UC_ARM_REG_R0, 0)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR) | 1)
        uc.hook_add(UC_HOOK_CODE, draw, begin=0x7BF4, end=0x7BF4)
        for a in (0x7A76, 0x7B04, 0x6B60):
            uc.hook_add(UC_HOOK_CODE, stub, begin=a, end=a)
        e.w8(0x20000278, 1)
        e.w8(0x200001E6, 0)
        e.w8(0x200001E7, 0)
        e.call(0xF850, elem)
        e.call(0xF156)
    finally:
        E.STUBS[0xF868] = saved
    return out


traced = {elem: element_blits(image, elem) for elem in BARS}
check("F2 real display code: the %d selection bars of the menus are drawn at the places the themes are laid "
      "out for (effects, colours, connection, settings, WIN / MAC, language)" % len(BARS),
      all(traced[k] == [v] for k, v in BARS.items()),
      [(hex(k), traced[k]) for k, v in BARS.items() if traced[k] != [v]][:3])
bar_ok = True
for t in themes:
    img = th.compose(ref, t, "fr")
    words = {word(img[0x10806:0x109E6], i) for i in range(240)}
    bar_ok &= len(words) == 1
    if t.id == "grimoire":
        bar_ok &= words != {0xFFFF}
check("F2 the bars' 240 pixels (0x10806-0x109E6) take the theme's colour: white for Neon, gold for Grimoire",
      bar_ok)

# ---------------------------------------------------------------- server
import emu_backend  # noqa: E402
emu_backend.fw, emu_backend.ref = fw, ref
emu, backend, panel, server = emu_backend.new_panel(0x0120)


class Client:
    def __init__(self, server):
        self.port, self.token = server.port, server.token

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        h = {"Host": "127.0.0.1:%d" % self.port, "X-Token": self.token}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        if r.getheader("Content-Type", "").startswith("application/json"):
            return r.status, json.loads(data)
        return r.status, data

    def post(self, path, obj):
        return self.req("POST", path, json.dumps(obj).encode(), {"Content-Type": "application/json"})

    def upload(self, kind, path):
        return self.req("POST", "/api/file?kind=%s&fill=0" % kind, open(path, "rb").read(),
                        {"X-File-Name": os.path.basename(path), "Content-Type": "application/octet-stream"})

    def wait_job(self, until=("done", "error", "cancelled"), timeout=900):
        t0 = time.time()
        while time.time() - t0 < timeout:
            _, st = self.req("GET", "/api/status")
            j = st["job"]
            if j and j["phase"] in until:
                return j
            time.sleep(0.2)
        raise TimeoutError("job did not finish")

    def restart(self):
        self.wait_job(until=("cycle_off",), timeout=600)
        backend.present = False
        self.wait_job(until=("cycle_on",), timeout=30)
        backend.present = True
        return self.wait_job()


def flash():
    return bytes(emu.flash.mem)


def reloads():
    return sum(1 for x in emu.calls if x[1] == "user animation reload FE20")


def png(data):
    return Image.open(io.BytesIO(data)).convert("RGB")


c = Client(server)

# ---------------------------------------------------------------- T1 list, previews, refusals
_, st = c.req("GET", "/api/status")
check("T1 status lists every theme (GIF, boot animation, home picture), none on the keyboard yet",
      [x["id"] for x in st["themes"]] == IDS
      and all(x["gif"] and x["boot"] and x["home"] for x in st["themes"]) and st["theme"] is None)
s1, prev = c.req("GET", "/api/theme/preview/neon?lang=fr")
s3, prev_en = c.req("GET", "/api/theme/preview/neon?lang=en")
s2, _ = c.req("GET", "/api/theme/preview/..%2Fneon")
check("T1 gallery previews served (488 x 96 PNG, menus in French or English); unknown theme: 404",
      s1 == s3 == 200 and png(prev).size == png(prev_en).size == (488, 96)
      and png(prev).tobytes() != png(prev_en).tobytes() and s2 == 404)
s1, r1 = c.post("/api/theme", {"id": "nope", "lang": "fr"})
s2, r2 = c.post("/api/job", {"kind": "theme", "id": "nope"})
check("T1 unknown theme refused, a theme job needs a prepared theme",
      s1 == 400 and r1["error"] == "bad_request" and s2 == 400 and r2["error"] == "file_again")

# ---------------------------------------------------------------- T2 / T3 full theme: GIF, restart, one write
boot_neon = ba.plan(ba.load_animation(neon.file("boot")))[0]
exp3 = ba.build_payload(composed[("neon", "fr")], ba.build_boot_area(boot_neon))
stream_neon = gif.build_stream(gif.plan(ba.load_animation(neon.file("gif")))[0])
t0 = time.time()
st, r = c.post("/api/theme", {"id": "neon", "lang": "fr", "boot": True, "gif": True})
prep_s = time.time() - t0
_, prev = c.req("GET", r["preview"])
local = os.path.join(work, "neon_home.png")
th.save_home_preview(composed[("neon", "fr")], local, scale=3)
check("T2 theme prepared: pages = screen + boot animation + GIF, home-screen preview as the firmware draws it",
      st == 200 and r["info"]["screen_pages"] == len(exp3) // 4096 and r["info"]["gif_pages"] == len(stream_neon) // 4096
      and r["info"]["pages"] == (len(exp3) + len(stream_neon)) // 4096 and png(prev).tobytes() == png(open(local, "rb").read()).tobytes(),
      "%s, %.1f s" % (r.get("info"), prep_s))
before, n0 = flash(), reloads()
st, j = c.post("/api/job", {"kind": "theme", "id": r["id"]})
j = c.wait_job(until=("cycle_off", "error", "done"), timeout=600)
mem = flash()
check("T3 the theme's GIF goes first, without a restart; then the panel waits for the restart",
      j["phase"] == "cycle_off" and j["gif"] and j["gif_sent"] and reloads() == n0 + 1
      and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_neon)] == stream_neon and mem[:gif.SLOT_ADDR] == before[:gif.SLOT_ADDR])
backend.present = False
c.wait_job(until=("cycle_on",), timeout=30)
backend.present = True
j = c.wait_job()
mem = flash()
check("T3 after the restart, one 04 38 write: icons, menus, home picture and boot animation = expected bytes",
      j["phase"] == "done" and mem[:len(exp3)] == exp3)
check("T3 each step counted its own pages: the GIF's, then the screen's", j["done"] == j["total"] == len(exp3) // 4096
      and [(s["id"], s["state"], s.get("done"), s.get("total")) for s in j["steps"]] == [
          ("gif", "done", len(stream_neon) // 4096, len(stream_neon) // 4096), ("restart", "done", None, None),
          ("check", "done", None, None), ("screen", "done", len(exp3) // 4096, len(exp3) // 4096)], str(j["steps"]))
check("T3 nothing else touched: dump up to the GIF slot, the theme's GIF in it, dump after it",
      mem[len(exp3):gif.SLOT_ADDR] == ref[len(exp3):gif.SLOT_ADDR]
      and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_neon)] == stream_neon
      and mem[gif.SLOT_ADDR + len(stream_neon):] == ref[gif.SLOT_ADDR + len(stream_neon):])
_, st = c.req("GET", "/api/status")
check("T3 panel remembers the theme (Néon, French menus)", st["theme"] and st["theme"]["id"] == "neon"
      and st["theme"]["lang"] == "fr" and st["theme"]["name"] == "Néon" and not st["home"]["active"])

# ---------------------------------------------------------------- T4 home picture keeps the theme
st, f = c.upload("home", pic_path)
_, prev = c.req("GET", f["preview"])
local = os.path.join(work, "mine_home.png")
th.save_home_preview(mine, local, scale=3)
check("T4 home picture preview shows the theme's icons, battery redrawn on the picture",
      png(prev).tobytes() == png(open(local, "rb").read()).tobytes())
st, j = c.post("/api/job", {"kind": "home", "id": f["id"]})
j = c.restart()
mem = flash()
check("T4 home picture written with the theme kept: [0, 0x180000) = theme + own picture, boot animation and GIF kept",
      j["phase"] == "done" and mem[:hp.END] == mine[:hp.END] and mem[hp.END:len(exp3)] == exp3[hp.END:]
      and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_neon)] == stream_neon)
_, st = c.req("GET", "/api/status")
check("T4 theme still on, own picture on", st["theme"]["id"] == "neon" and st["home"]["active"])

# ---------------------------------------------------------------- T5 boot animation keeps the theme
anim = os.path.join(work, "three.gif")
fr3 = [Image.new("RGB", (160, 96), col) for col in ((200, 30, 30), (30, 200, 30), (30, 30, 200))]
fr3[0].save(anim, save_all=True, append_images=fr3[1:], duration=300, loop=0)
st, f = c.upload("boot", anim)
area = ba.build_boot_area(ba.plan(ba.load_animation(anim))[0])
exp5 = ba.build_payload(mine, area)
st, j = c.post("/api/job", {"kind": "boot", "id": f["id"], "keep_home": True})
j = c.restart()
mem = flash()
check("T5 boot animation written with the theme and own picture kept",
      j["phase"] == "done" and mem[:len(exp5)] == exp5 and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_neon)] == stream_neon)

# ---------------------------------------------------------------- T6 another theme, own picture, no GIF, no boot
gri = th.find("grimoire")
exp6 = th.compose(ref, gri, "en", picture)[:hp.END]
st, r = c.post("/api/theme", {"id": "grimoire", "lang": "en", "boot": False, "gif": False, "keep_home": True})
check("T6 Grimoire, English menus, own picture, menus only: 384 pages, no GIF",
      st == 200 and r["info"]["pages"] == r["info"]["screen_pages"] == 384 and r["info"]["gif_pages"] == 0)
st, j = c.post("/api/job", {"kind": "theme", "id": r["id"]})
j = c.wait_job(until=("cycle_off", "error"), timeout=60)
no_gif = j["phase"] == "cycle_off" and not j["gif"] and not j["gif_sent"]
backend.present = False
c.wait_job(until=("cycle_on",), timeout=30)
backend.present = True
j = c.wait_job()
mem = flash()
check("T6 restart asked at once; [0, 0x180000) = Grimoire + own picture; boot animation and GIF kept",
      no_gif and j["phase"] == "done" and mem[:hp.END] == exp6 and mem[hp.END:len(exp5)] == exp5[hp.END:]
      and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_neon)] == stream_neon)
_, st = c.req("GET", "/api/status")
check("T6 panel: Grimoire (English) on, own picture still on",
      st["theme"]["id"] == "grimoire" and st["theme"]["lang"] == "en" and st["home"]["active"])

# ---------------------------------------------------------------- T7 cancelled after the GIF
stream_gri = gif.build_stream(gif.plan(ba.load_animation(gri.file("gif")))[0])
st, r = c.post("/api/theme", {"id": "grimoire", "lang": "fr", "boot": False, "gif": True})
before = flash()
st, j = c.post("/api/job", {"kind": "theme", "id": r["id"]})
j = c.wait_job(until=("cycle_off", "error"), timeout=600)
c.post("/api/job/cancel", {})
j = c.wait_job()
mem = flash()
check("T7 cancelled while waiting for the restart: the GIF is sent (and said so), the screen areas untouched",
      j["phase"] == "cancelled" and j["gif_sent"] and mem[:gif.SLOT_ADDR] == before[:gif.SLOT_ADDR]
      and mem[gif.SLOT_ADDR:gif.SLOT_ADDR + len(stream_gri)] == stream_gri)

# ---------------------------------------------------------------- T8 Frieren Edition, unvalidated firmware
refused_all = []
for pid, version, why in ((0x54EB, 0x0120, "frieren"), (0xEA47, 0x0117, "not_validated")):
    backend.pid, backend.version = pid, version
    st, r = c.post("/api/theme", {"id": "neon", "lang": "fr", "boot": True, "gif": True})
    before, n0 = flash(), reloads()
    st, j = c.post("/api/job", {"kind": "theme", "id": r["id"]})
    j = c.wait_job(until=("cycle_off", "done", "error", "cancelled"), timeout=60)
    if j["phase"] == "cycle_off":
        c.post("/api/job/cancel", {})
        j = c.wait_job()
    refused_all.append(j["phase"] == "error" and j["error"] == why and not j["gif_sent"]
                       and flash() == before and reloads() == n0)
backend.pid, backend.version = 0xEA47, 0x0120
check("T8 Frieren Edition and unvalidated firmware: theme refused before anything is sent (GIF included)",
      refused_all == [True, True])

# ---------------------------------------------------------------- T9 repair removes the theme
st, j = c.post("/api/job", {"kind": "repair"})
j = c.restart()
mem = flash()
_, st = c.req("GET", "/api/status")
check("T9 repair: original screen back (= dump up to 0x3C0000), panel forgets the theme and the picture",
      j["phase"] == "done" and mem[:g.BOOT_END] == ref[:g.BOOT_END] and st["theme"] is None and not st["home"]["active"])

server.shutdown()
server.server_close()
panel.close()
shutil.rmtree(work, ignore_errors=True)
shutil.rmtree(listed, ignore_errors=True)
ok = sum(1 for _, k, _ in results if k)
print("\n%d/%d passed in %.0f s" % (ok, len(results), time.time() - t_start))
sys.exit(0 if ok == len(results) else 1)
