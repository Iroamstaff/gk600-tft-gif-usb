#!/usr/bin/env python3
"""
test_reference.py - the safety net of the refactoring: the panel must keep sending the same bytes.

Every operation of the panel runs twice on a fake keyboard (fake_keyboard.py: no hardware, no MSI file,
no dump to download), the second time through the real gk600/hw code and a fake hidapi (fake_hid.py),
and gives a SHA-256 of everything that was sent. They are compared with the ones
recorded in reference.json. A refactoring changes none of them; when a change is meant to send
something else, the operations it touches are recorded again, and the diff of reference.json shows
which ones.

Usage:  python test_reference.py             compare
        python test_reference.py --update    record again (only for a change of bytes that is wanted)
"""

import hashlib
import io
import json
import os
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_boot_animation as ba  # noqa: E402
import gk600_clock as gc  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_theme as th  # noqa: E402
import PIL  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

FILE = os.path.join(HERE, "reference.json")
CLOCK = {"idle_s": 120, "off_s": 900, "night_on": 23, "night_off": 7}
work = tempfile.mkdtemp(prefix="gk600_reference_")
results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


# ---------------------------------------------------------------- pictures, always the same
def picture(size, k):
    im = Image.new("RGB", size, (16 * k % 256, 40, 90))
    d = ImageDraw.Draw(im)
    d.rectangle((8 + 6 * k, 10, 60 + 6 * k, 50), fill=(248, 200 - 12 * k, 0))
    d.line((0, size[1] - 1, size[0] - 1, 0), fill=(255, 255, 255))
    return im


def animation(name, ms):
    path = os.path.join(work, name)
    frames = [picture((160, 96), k) for k in range(len(ms))]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, disposal=1)
    return open(path, "rb").read()


GIF = animation("a.gif", [40, 100, 250, 1200])                # the last one needs several slots
BOOT = animation("b.gif", [100, 60, 80])
home = os.path.join(work, "h.png")
picture((160, 65), 3).save(home)
HOME = open(home, "rb").read()


# ---------------------------------------------------------------- one session: a new panel, a fake keyboard
class Session:
    def __init__(self, hidapi=False, **kb):
        self.kb = fake.FakeKeyboard(**kb)
        self.usb, self.panel, self.server = fake.new_panel(self.kb, hidapi=hidapi)
        s = self.panel.session                                # what a keyboard is asked when it arrives is not one of the operations
        s._errands = [e for e in s._errands if e.name != "base"]             # recorded here: test_ff13.py checks these frames

    def job(self, kind, item, keep_home=False):
        """A write, run to its end (the fake keyboard is switched off and on when the panel asks)."""
        job = self.panel.job = P.Job(kind, item, keep_home)
        self.panel._run(job)
        if job.phase != "done":
            raise AssertionError("%s: %s %s" % (kind, job.error, job.detail))
        return job

    def file(self, kind, name, data, keep_home=False):
        got = self.panel.add_file(kind, name, data)
        return self.job(kind, self.panel.items[got["id"]], keep_home)

    def theme(self, theme_id, lang="fr", **options):
        got = self.panel.prepare_theme(theme_id, lang, **options)
        job = self.job("theme", self.panel.items[got["id"]])
        size = len(job.item["payload"])
        if bytes(self.kb.flash[:size]) != job.item["payload"]:
            raise AssertionError("the screen's memory is not what was prepared")
        return job


MACROS = [{"name": "ok", "steps": [{"t": "down", "code": 18}, {"t": "delay", "ms": 30}, {"t": "up", "code": 18}]}, None,
          {"name": "click", "steps": [{"t": "mdown", "button": "left"}, {"t": "mup", "button": "left"}]}]
KEYS = {"13": {"type": "media", "code": 0xE2}, "55": {"type": "key", "mods": 1, "code": 6}, "117": {"type": "disabled"},
        "41": {"type": "macro", "index": 0, "mode": 1, "count": 3}}
COLOURS = {str(i): "#%02x%02x%02x" % (i, 255 - i, 40) for i in range(1, 100)}
EFFECT = {"effect": 7, "color": "#1020f0", "multicolour": False, "brightness": 2, "speed": 4, "direction": 3}
SETTINGS = {"no_win": True, "no_alt_f4": False, "no_alt_tab": True, "fn_toggle": True, "sleep": 3, "debounce": 1}


def odd_settings():
    block = bytearray(cfg.build_settings({}))
    block[20] = 0xA1                                          # a byte the panel does not know
    return bytes(block)


def op_keys(s):
    s.panel.config_write("keys", {"actions": KEYS})


def op_fn_layer(s):
    s.panel.config_write("fnkeys", {"actions": {"6": {"type": "key", "mods": 10, "code": 22}}})


def op_colours(s):
    s.panel.config_write("colours", {"colours": COLOURS, "brightness": 3})


def op_lighting(s):
    for l in (EFFECT, dict(EFFECT, effect=11, multicolour=True), dict(EFFECT, effect=0), {"effect": "custom", "brightness": 4}):
        s.panel.apply_lighting(l)


def op_macros(s):
    s.panel.config_write("macros", {"macros": MACROS})


def op_settings(s):
    s.panel.config_write("settings", SETTINGS)
    if s.kb.blocks["settings"][20] != 0xA1:
        raise AssertionError("an unknown settings byte was changed")


def op_read(s):
    s.panel.config_read(list(cfg.ORDER))


def op_profile(s):
    s.panel.profile_apply({"format": "gk600-profile", "version": 1, "name": "x", "keys": KEYS, "fnkeys": {}, "macros": MACROS,
                           "colours": {"colours": COLOURS, "brightness": 5}, "lighting": EFFECT, "settings": SETTINGS})


def op_gif(s):
    s.file("gif", "a.gif", GIF)


def op_home(s):
    s.file("home", "h.png", HOME)


def op_boot(s):
    s.file("boot", "b.gif", BOOT)


def op_boot_home(s):
    s.file("home", "h.png", HOME)
    s.file("boot", "b.gif", BOOT, keep_home=True)


def op_theme(s):
    s.theme("neon")


def op_theme_menus(s):
    s.theme("grimoire", "en", boot=False, with_gif=False)


def op_theme_home(s):
    s.file("home", "h.png", HOME)
    s.theme("sakura", keep_home=True)


def op_home_theme(s):
    s.theme("terminal", with_gif=False)
    s.file("home", "h.png", HOME)
    s.file("boot", "b.gif", BOOT, keep_home=True)


def op_repair(s):
    s.job("repair", None)


def risk(s):
    s.panel.accept_risk("RISQUE", P.device_key(s.kb.info))


def op_clock_theme(s):
    risk(s)
    s.theme("studio", clock=CLOCK)
    s.file("boot", "b.gif", BOOT)                             # the clock of the theme stays
    c = gc.Clock(bytes(s.kb.flash[gc.BASE:gc.BASE + gc.ROOM]))
    if (c.idle_s, c.off_s, c.night_on, c.night_off) != tuple(CLOCK.values()):
        raise AssertionError("clock settings")


def op_clock_off(s):
    risk(s)
    s.theme("studio", clock=CLOCK, boot=False, with_gif=False)
    s.panel.session.catch_up()                                # the keyboard arrived: the panel asks for its clock
    s.theme("studio", clock=None, boot=False, with_gif=False)
    if bytes(s.kb.flash[gc.BASE:gc.BASE + 4]) == gc.MAGIC:
        raise AssertionError("the old clock is still there")


def op_clock_buttons(s):
    risk(s)
    s.theme("neon", clock=CLOCK, boot=False, with_gif=False)
    s.panel.session.catch_up()
    for action in ("day", "night", "hide", "sync"):
        s.panel.board.act("clock", action)


OPERATIONS = [
    ("keys, main layer", op_keys, {}), ("keys, Fn layer", op_fn_layer, {}), ("per-key colours", op_colours, {}),
    ("lighting effects", op_lighting, {}), ("macros", op_macros, {}), ("settings", op_settings, {"settings": odd_settings()}),
    ("read everything", op_read, {}), ("apply a profile", op_profile, {"settings": odd_settings()}),
    ("GIF", op_gif, {}), ("home picture", op_home, {}), ("boot animation", op_boot, {}),
    ("home picture, then boot animation", op_boot_home, {}),
    ("theme with GIF and boot animation", op_theme, {}), ("theme, menus only", op_theme_menus, {}),
    ("theme, own home picture kept", op_theme_home, {}), ("home picture and boot animation over a theme", op_home_theme, {}),
    ("repair", op_repair, {}),
    ("theme with its clock, then boot animation", op_clock_theme, {"clock": True}),
    ("clock taken away", op_clock_off, {"clock": True}), ("clock buttons", op_clock_buttons, {"clock": True}),
]


def commands(kb):
    """'04 18, 04 10 x9 ...' with repeats counted, to see what changed."""
    out = []
    for c in kb.sent:
        if out and out[-1][0] == c:
            out[-1][1] += 1
        else:
            out.append([c, 1])
    return ", ".join(c if n == 1 else "%d times %s" % (n, c) for c, n in out)


def run(op, kb, hidapi=False):
    s = Session(hidapi, **kb)
    try:
        op(s)
        return s.kb, None
    except Exception as e:
        return s.kb, "%s: %s" % (type(e).__name__, e)
    finally:
        s.server.shutdown()
        s.panel.close()


got = {}
for name, op, kb in OPERATIONS:
    k, error = run(op, kb)
    k2, error2 = run(op, kb, hidapi=True)
    got[name] = {"sha256": k.fingerprint, "commands": commands(k)}
    check("%s: works, nothing a keyboard would refuse, same bytes through hidapi" % name,
          not error and not error2 and not k.faults and not k2.faults and k.fingerprint == k2.fingerprint,
          "%s %s | %s %s" % (error, k.faults[:3], error2, k2.faults[:3]))

# a shared copy of a theme must write exactly what the theme writes
s = Session()
pack = s.panel.export_theme("neon")
z = zipfile.ZipFile(io.BytesIO(pack))
copy = os.path.join(work, "copy.zip")
with zipfile.ZipFile(copy, "w", zipfile.ZIP_DEFLATED) as out:
    for n in z.namelist():
        data = z.read(n)
        if n == "theme.json":
            data = json.dumps(dict(json.loads(data), id="neon-copy")).encode()
        out.writestr(n, data)
s.panel.import_theme("copy.zip", open(copy, "rb").read())
s.theme("neon-copy")
check("a theme shared and imported writes the same bytes as the original",
      s.kb.fingerprint == got["theme with GIF and boot animation"]["sha256"] and not s.kb.faults, str(s.kb.faults[:3]))
s.server.shutdown()
s.panel.close()

# what every built-in theme writes, in each language, with its clock
for t in th.list_themes():
    for lang in th.LANGS:
        blob = t.clock(lang, **CLOCK) if t.has("clock") else None
        payload = ba.build_payload(th.compose(fake.REFERENCE, t, lang, None, blob), ba.build_boot_area(
            ba.plan(ba.load_animation(t.file("boot")))[0]))
        got["theme %s, %s" % (t.id, lang)] = {"sha256": hashlib.sha256(payload).hexdigest(), "pages": len(payload) // 4096}

if "--update" in sys.argv[1:]:
    if not all(results):
        sys.exit("\nnot recorded: fix the operations above first")
    with open(FILE, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"panel": P.__version__, "pillow": PIL.__version__, "operations": got}, f, indent=1)
        f.write("\n")
    print("\n%d operations recorded in reference.json" % len(got))
    sys.exit(0)

recorded = json.load(open(FILE, encoding="utf-8"))
if recorded["pillow"] != PIL.__version__:
    print("note: recorded with Pillow %s, this is %s: pictures could be read a little differently" % (recorded["pillow"], PIL.__version__))
known = recorded["operations"]
for name in got:
    want = known.get(name)
    check("%s: same bytes as recorded" % name, want and want["sha256"] == got[name]["sha256"],
          "not recorded" if not want else "was: %s | now: %s" % (want.get("commands", want.get("pages")),
                                                                 got[name].get("commands", got[name].get("pages"))))
check("every recorded operation still exists", not set(known) - set(got), str(sorted(set(known) - set(got))))
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
