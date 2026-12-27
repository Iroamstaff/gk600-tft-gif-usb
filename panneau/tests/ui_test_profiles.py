#!/usr/bin/env python3
"""
ui_test_profiles.py - what goes into a profile, in a real browser (headless Chrome, Playwright)
against emulated keyboards (real Frieren V1.17 firmware code, MCU flash modelled): the lighting of
the keyboard and never the tab's default values, unsent changes, another keyboard plugged in while
the panel stays open.

Usage:  python -I ui_test_profiles.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <out dir> [chrome]
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

from playwright.sync_api import sync_playwright  # noqa: E402
import emu_backend  # noqa: E402
import emu_flash  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_restore as g  # noqa: E402
import gk600_fw_emu as E  # noqa: E402
import gk600_layout as lay  # noqa: E402
import gk600_lighting as light  # noqa: E402

fw_path, dump_path, out = sys.argv[1:4]
chrome = sys.argv[4] if len(sys.argv) > 4 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
emu_backend.fw = open(fw_path, "rb").read()
emu_backend.ref = open(dump_path, "rb").read()
errors, results = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


def keyboard(**blocks):
    emu = emu_flash.FlashEmu(emu_backend.fw, E.SpiFlash(16 << 20, init=emu_backend.ref))
    for name, data in blocks.items():
        cfg.write_block(emu_backend.EmuTransport(emu), name, data, log=lambda *_: None)
    return emu


CYAN = {k["idx"]: "#00d5ff" for k in lay.keys("iso")}
ROLLING_RED = 11                                              # what the lighting tab starts with


class Session:
    """A panel that has never been used (no state file), a keyboard on the cable, and its page."""

    def __init__(self, browser, emu):
        _, self.backend, self.panel, self.server = emu_backend.new_panel(flash_model=True, thread=True)
        self.backend.emu = emu
        self.page = page = browser.new_page(viewport={"width": 1180, "height": 860}, locale="fr-FR")
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("dialog", lambda d: d.accept())
        page.goto("http://127.0.0.1:%d/?ui=1" % self.server.port)
        page.wait_for_function("document.querySelector('#pill-text').textContent.includes('V1.20')", timeout=15000)

    def tab(self, name):
        self.page.click("nav button[data-tab=%s]" % name)

    def wait(self, sel, text, to=30000):
        self.page.wait_for_function("([s, t]) => document.querySelector(s).textContent.includes(t)", arg=[sel, text],
                                    timeout=to)

    def save(self, name):
        """Saves a profile from the page; returns it as stored (None when the page had nothing to save)."""
        self.tab("profiles")
        self.page.fill("#prof-name", name)
        self.page.click("#prof-save")
        self.page.wait_for_function("/Profil enregistré|Rien à enregistrer/.test(document.querySelector('#prof-msg').textContent)",
                                    timeout=30000)
        found = [p for p in self.panel.profiles() if p["name"] == name]
        return self.panel.profile_get(found[0]["id"]) if found else None

    def apply(self, name):
        self.tab("profiles")
        self.page.click("#prof-list .prof:has-text('%s') button >> text=Appliquer au clavier" % name)
        self.wait("#prof-msg", "Profil appliqué")

    def swap(self, emu):
        self.backend.present = False
        self.page.wait_for_function("document.querySelector('#pill-dot').className.includes('bad')", timeout=15000)
        self.backend.emu, self.backend.present = emu, True
        self.page.wait_for_function("!document.querySelector('#pill-dot').className.includes('bad')", timeout=15000)

    def close(self):
        self.page.close()
        self.server.shutdown()
        self.panel.close()


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ---------------------------------------------------------------- the bug: per-key colours lost with the profile
    kb = keyboard(colours=cfg.build_colours(CYAN), lighting=cfg.custom_mode(4))
    s = Session(browser, kb)
    s.tab("perkey")
    s.wait("#pk-msg", "Relu depuis le clavier")
    p = s.save("Cyan")
    check("Y1 keyboard in per-key colours: the profile says so (brightness 4)",
          p and p.get("lighting") == {"effect": "custom", "brightness": 4}, str(p and p.get("lighting")))
    check("Y1 the colours are in it", p and len(p["colours"]["colours"]) >= 84 and p["colours"]["brightness"] == 4)
    s.apply("Cyan")
    check("Y1 applied: the keyboard still shows its per-key colours", kb.iflash(0x9800, 16) == cfg.custom_mode(4)[:16],
          kb.iflash(0x9800, 16).hex())
    s.page.screenshot(path=os.path.join(out, "p01_profile.png"))
    s.close()

    # ---------------------------------------------------------------- lighting tab, no other tab opened
    blue = light.payload(7, (0x10, 0x20, 0xF0), 2, 4, 3, False)
    kb = keyboard(lighting=blue)
    s = Session(browser, kb)
    p = s.save("Bleu")
    check("Y2 no tab opened: the lighting is read from the keyboard when the profile is saved",
          p and p.get("lighting") == cfg.parse_lighting(blue), str(p and p.get("lighting")))
    s.close()

    s = Session(browser, kb)
    s.tab("light")
    s.wait("#light-msg", "Relu depuis le clavier")
    check("Y3 the lighting tab shows the keyboard's own lighting", s.page.input_value("#effect") == "7"
          and s.page.input_value("#color") == "#1020f0" and s.page.input_value("#brightness") == "2"
          and s.page.input_value("#speed") == "4", "%s %s" % (s.page.input_value("#effect"), s.page.input_value("#color")))
    s.page.screenshot(path=os.path.join(out, "p02_light.png"))
    s.page.select_option("#effect", "2")                      # changed in the tab, not sent
    s.page.eval_on_selector("#brightness", "e => { e.value = '5'; e.dispatchEvent(new Event('input')); }")
    p = s.save("Pas envoyé")
    check("Y4 lighting changed in the tab but not sent: the profile holds what the tab shows",
          p and p["lighting"]["effect"] == 2 and p["lighting"]["brightness"] == 5 and p["lighting"]["color"] == "#1020f0",
          str(p and p.get("lighting")))
    check("Y4 nothing was sent to the keyboard", kb.iflash(0x9800, 64) == blue)
    s.tab("light")
    s.page.wait_for_timeout(1200)
    check("Y4 the unsent choice is still in the tab", s.page.input_value("#effect") == "2")
    s.page.click("#light-go")
    s.wait("#light-msg", "Appliqué")
    p = s.save("Envoyé")
    check("Y5 once sent, it is the lighting of the keyboard and of the profile", kb.iflash(0x9800, 1) == b"\x02"
          and p and p["lighting"]["effect"] == 2, "%s %s" % (kb.iflash(0x9800, 16).hex(), p and p.get("lighting")))
    s.close()

    # ---------------------------------------------------------------- factory keyboard
    s = Session(browser, keyboard())
    s.tab("perkey")
    s.wait("#pk-msg", "Relu depuis le clavier")
    p = s.save("Usine")
    check("Y6 factory keyboard: no lighting stored, so none invented in the profile, and no black colours",
          p is None or ("lighting" not in p and "colours" not in p), str(p))
    s.close()

    # ---------------------------------------------------------------- another keyboard, the panel stays open
    first = keyboard(keys=cfg.build_keys({13: {"type": "media", "code": 0xE2}}),
                     lighting=light.payload(5, (255, 0, 0), 5, 3, 0, False))
    second = keyboard(keys=cfg.build_keys({55: {"type": "key", "mods": 0, "code": 0xE0}}),
                      colours=cfg.build_colours(CYAN), lighting=cfg.custom_mode(3))
    s = Session(browser, first)
    s.tab("light")
    s.wait("#light-msg", "Relu depuis le clavier")
    s.tab("keys")
    s.wait("#keys-msg", "Relu depuis le clavier")
    check("Y7 first keyboard: F12 = mute shown", "Muet" in s.page.inner_text("#keys-kbd .k[data-id=f12]"))
    answers, not_yet = s.backend.open, [1]

    def still_starting(info):                                 # the second one does not answer at once
        if not_yet:
            not_yet.pop()
            raise g.RestoreError("the keyboard is busy (reply 04 18 00 ff): switch it off and on, then try again")
        return answers(info)

    s.backend.open = still_starting
    s.swap(second)
    try:
        s.page.wait_for_function("document.querySelector('#keys-kbd .k[data-id=caps]').textContent.includes('Ctrl')", timeout=15000)
    except Exception:
        pass
    check("Y7 second keyboard plugged in: the open tab shows its own keys, read again while it was starting",
          not not_yet and "Ctrl" in s.page.inner_text("#keys-kbd .k[data-id=caps]") and "Muet" not in s.page.inner_text("#keys-kbd .k[data-id=f12]"),
          s.page.inner_text("#keys-kbd .k[data-id=f12]"))
    errors[:] = [e for e in errors if "status of 400" not in e]       # the answer refused on purpose
    p = s.save("Deuxième")
    check("Y8 a profile saved now holds the second keyboard's keys and lighting",
          p and p.get("keys") == {"55": {"type": "key", "mods": 0, "code": 0xE0}}
          and p.get("lighting") == {"effect": "custom", "brightness": 3}, "%s %s" % (p and p.get("keys"), p and p.get("lighting")))
    s.tab("perkey")
    s.wait("#pk-msg", "Relu depuis le clavier")
    s.page.click("#pk-pal button[title='#1f5bff']")
    s.page.click("#pk-groups button >> text=Tout le clavier")
    s.swap(first)
    s.page.wait_for_timeout(4500)
    check("Y9 back to the first one: the colours painted and not sent are kept, and flagged",
          "pas encore envoyées" in s.page.inner_text("#pk-dirty")
          and "31, 91, 255" in s.page.eval_on_selector("#perkey-kbd .k[data-id=f1]", "e => getComputedStyle(e).cssText + e.outerHTML"),
          s.page.inner_text("#pk-dirty"))
    p = s.save("Peint")
    check("Y9 a profile saved now: this keyboard's keys, the painted colours, and the mode that shows them",
          p and p.get("keys") == {"13": {"type": "media", "code": 0xE2}} and p["colours"]["colours"].get("39") == "#1f5bff"
          and p.get("lighting") == {"effect": "custom", "brightness": 3}, "%s %s" % (p and p.get("keys"), p and p.get("lighting")))
    check("Y9 one backup per keyboard, not one per plug-in", sum(1 for x in s.panel.profiles() if x["backup"]) == 2,
          str([x for x in s.panel.profiles() if x["backup"]]))
    s.page.screenshot(path=os.path.join(out, "p03_second_keyboard.png"))
    s.close()

    check("Y10 no JavaScript error", not errors, " | ".join(errors[:3]))
    browser.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
