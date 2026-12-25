#!/usr/bin/env python3
"""
ui_test_features.py - the features in a real browser (headless Chrome, Playwright). Three folders are dropped in a
copy of the panel, and nothing else is changed: one without a view (its form is drawn from its settings), one with a
view of its own, one whose view is broken. Then: a change waits, survives a reload and an unplugged keyboard, the tabs
show what is waiting as the panel sees it, and a long write counts its pages step by step and only says it is done at
the end. The same folders are then looked at in the interface of step 4 (/?ui=4), which was not told about them either.
On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_features.py <out dir> [chrome]
"""

import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
COPY = tempfile.mkdtemp(prefix="gk600_features_")
for folder in ("gk600", "panneau", "restauration"):
    shutil.copytree(os.path.join(REPO, folder), os.path.join(COPY, folder),
                    ignore=shutil.ignore_patterns("__pycache__", "*.log", "state", "runtime", "*.bin", "source"))
FEATURES = os.path.join(COPY, "gk600", "features")
for demo in ("gamemode", "badge"):
    shutil.copytree(os.path.join(HERE, "demo", demo), os.path.join(FEATURES, demo))
shutil.copytree(os.path.join(HERE, "demo", "badge"), os.path.join(FEATURES, "broken"))
meta = json.load(open(os.path.join(FEATURES, "broken", "feature.json"), encoding="utf-8"))
json.dump(dict(meta, id="broken", order=95), open(os.path.join(FEATURES, "broken", "feature.json"), "w", encoding="utf-8"))
for lang in ("fr", "en"):
    json.dump({"title": "Broken", "on": "x"}, open(os.path.join(FEATURES, "broken", lang + ".json"), "w", encoding="utf-8"))
for name in ("view.js", "view4.js"):
    with open(os.path.join(FEATURES, "broken", name), "w", encoding="utf-8") as f:
        f.write("export function mount() { throw new Error('on purpose'); }\nexport function update() {}\n")

sys.path.insert(0, os.path.join(COPY, "panneau", "tests"))
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_panel as P  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results = [], []
MODE = "[data-feature=gamemode] "


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Slow(fake.FakeKeyboard):
    """Pages take a moment; the end of a screen write can wait, then be refused."""
    page_s, end_s, refuses = 0.0, 0.0, False

    def write_page(self, page):
        time.sleep(self.page_s)
        super().write_page(page)

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == "screen":
            time.sleep(self.end_s)
            if self.refuses:
                self.job = self.opened = None
                return False
        return super()._op_02(p, n, r)


def until(page, test, tries=100):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


kb = Slow(settings=cfg.build_settings({"sleep": 3}))
usb, panel, server = fake.new_panel(kb, thread=True)
assert P.__file__.startswith(COPY), P.__file__
url = "http://127.0.0.1:%d/" % server.port


def standing(name):
    return panel.status()["features"][name]


def opened(browser, locale="fr-FR"):
    page = browser.new_page(viewport={"width": 1180, "height": 860}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    page.wait_for_selector("nav button[data-tab=broken]", timeout=20000)         # the last one to be added
    return page


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)
    page = opened(browser)

    # ---------------------------------------------------------------- one folder, one tab
    tabs = [b.get_attribute("data-tab") for b in page.locator("nav button").all()]
    check("F1 a folder dropped in gk600/features gives a tab, in its group and at its place", tabs == [
        "gif", "themes", "home", "boot", "repair", "badge", "broken", "light", "perkey", "keys", "macros", "gamemode", "settings",
        "profiles", "about"], str(tabs))
    page.click("nav button[data-tab=gamemode]")
    page.wait_for_function("document.querySelector('[data-feature=gamemode] [data-role=message]').textContent.includes('Relu')", timeout=15000)
    check("F2 its form is drawn from its settings, and filled with what the keyboard holds", page.inner_text("#title") == "Mode jeu"
          and "un dossier" in page.inner_text(MODE + ".lead") and not page.is_checked(MODE + "[data-field=on] input")
          and page.input_value(MODE + "[data-field=response] select") == "2" and page.locator(MODE + "option").count() == 3)
    check("F2 no other folder was touched, and nothing was written", not any("04 17" in s for s in kb.sent), str(kb.sent))

    # ---------------------------------------------------------------- a change that waits
    page.check(MODE + "[data-field=on] input")
    page.select_option(MODE + "[data-field=response] select", "3")
    check("F3 two changes: they wait in the panel, nothing is sent", until(page, lambda: standing("gamemode")["changes"] == 2)
          and not any("04 17" in s for s in kb.sent), str(standing("gamemode")))
    page.wait_for_selector("nav button[data-tab=gamemode].waiting", timeout=10000)
    check("F3 the page says so, and marks the tab", "pas encore envoyées" in page.inner_text(MODE + "[data-role=waiting]")
          and page.locator("nav button.waiting").count() == 1)
    page.screenshot(path=os.path.join(out, "f01_waiting.png"))
    page.close()
    page = opened(browser)
    page.click("nav button[data-tab=gamemode]")
    page.wait_for_selector("nav button[data-tab=gamemode].waiting", timeout=10000)
    check("F4 the page opened again: the change is still there", page.is_checked(MODE + "[data-field=on] input")
          and page.input_value(MODE + "[data-field=response] select") == "3")
    usb.plug()
    page.wait_for_selector(MODE + "[data-do=send][disabled]", timeout=15000)
    check("F5 keyboard unplugged: the change stays, the buttons wait and say why", page.is_checked(MODE + "[data-field=on] input")
          and "Branche le clavier" in page.inner_text(MODE + "[data-role=why]") and standing("gamemode")["pending"],
          page.inner_text(MODE + "[data-role=why]"))
    n = len(kb.sent)
    usb.plug(kb)
    check("F5 plugged in again: read again by itself, the change is still waiting", until(page, lambda: standing("gamemode")["changes"] == 2, 150)
          and any("04 16" in s for s in kb.sent[n:]), str(standing("gamemode")))
    page.wait_for_selector(MODE + "[data-do=send]:not([disabled])", timeout=10000)
    page.click(MODE + "[data-do=send]")
    page.wait_for_function("document.querySelector('[data-feature=gamemode] [data-role=message]').textContent.includes('relu exactement')", timeout=15000)
    check("F6 sent and checked by the keyboard: nothing is waiting any more", kb.blocks["settings"][:9].hex() == "000101010100030003"
          and standing("gamemode")["status"] == "saved" and page.inner_text(MODE + "[data-role=waiting]") == "", kb.blocks["settings"][:9].hex())
    page.wait_for_selector("nav button[data-tab=gamemode].waiting", state="detached", timeout=10000)
    page.click("nav button[data-tab=settings]")
    page.wait_for_function("document.querySelector('[data-feature=settings] [data-field=no_win] input').checked", timeout=10000)
    check("F6 the settings tab, on the same block, shows it too", page.inner_text("[data-feature=settings] [data-field=sleep] button.on") == "30 min")

    # ---------------------------------------------------------------- views of their own, one of them broken
    page.click("nav button[data-tab=broken]")
    check("F7 a view that breaks says so in its own tab", "inattendue" in page.inner_text("[data-feature=broken]"), page.inner_text("[data-feature=broken]"))
    page.click("nav button[data-tab=badge]")
    page.wait_for_function("document.querySelector('#badge-said').textContent.length > 0", timeout=10000)
    said = page.inner_text("#badge-said")
    page.check("#badge-on")
    page.wait_for_function("document.querySelector('#badge-said').textContent === 'pending true'", timeout=10000)
    check("F7 the others go on: a view.js of its own gets its state", said == "saved false" and standing("badge")["pending"], said)

    # ---------------------------------------------------------------- the older tabs tell the panel what is waiting
    page.click("nav button[data-tab=keys]")
    page.wait_for_function("document.querySelector('#keys-msg').textContent.includes('Relu')", timeout=15000)
    page.click("#keys-kbd .k[data-id=f1]")
    page.click("#key-editor .types button >> text=Désactivée")
    page.click("#ed-apply")
    check("F8 a key changed in the older tab: the panel knows, one change", until(page, lambda: standing("keys")["changes"] == 1), str(standing("keys")))
    page.wait_for_selector("nav button[data-tab=keys].waiting", timeout=10000)
    page.screenshot(path=os.path.join(out, "f02_marks.png"))
    page.close()
    page = opened(browser)
    page.wait_for_selector("nav button[data-tab=keys].waiting", timeout=10000)
    page.click("nav button[data-tab=keys]")
    page.wait_for_function("document.querySelector('#keys-dirty').textContent.includes('pas encore envoyées')", timeout=10000)
    check("F8 the page opened again: it is still there, in the older tab too", until(page, lambda: standing("keys")["changes"] == 1
          and page.locator("#keys-kbd .k[data-id=f1] .fx").count() + page.locator("#keys-kbd .k.set[data-id=f1]").count() > 0),
          page.eval_on_selector("#keys-kbd .k[data-id=f1]", "e => e.outerHTML"))
    page.click("#keys-read")
    check("F8 read again instead: it is dropped on both sides", until(page, lambda: not standing("keys")["pending"]), str(standing("keys")))
    page.wait_for_selector("nav button[data-tab=keys].waiting", state="detached", timeout=10000)

    # ---------------------------------------------------------------- a long write, step by step
    page.click("nav button[data-tab=themes]")
    page.click("#theme-list .tcard:has-text('Néon')")
    page.wait_for_selector("#theme-screen img", timeout=20000)
    page.wait_for_function("!document.querySelector('#theme-go').disabled", timeout=20000)
    kb.page_s, kb.end_s = 0.004, 2.5
    page.click("#theme-go")
    page.wait_for_function("document.querySelector('#job-steps li.now')?.textContent.includes('/ 361')", timeout=20000)
    first = page.inner_text("#job-steps")
    page.wait_for_function("document.querySelectorAll('#job-steps li.ok').length === 3", timeout=30000)
    page.wait_for_timeout(700)
    count, bar = page.inner_text("#job-count"), page.eval_on_selector("#job-bar", "e => parseInt(e.style.width)")
    page.screenshot(path=os.path.join(out, "f03_steps.png"))
    check("F9 the GIF counted its own pages; the screen starts again from zero", "672" not in first and "/ 672" in count and bar < 100, "%s | %s %s" % (first, count, bar))
    page.wait_for_function("document.querySelector('#job-count').textContent.includes('termine')", timeout=30000)
    last = page.inner_text("#job-count")
    check("F9 every page acknowledged: not done yet, the keyboard still has to accept the whole", "672 / 672" in last and page.locator("#job-result.ok").count() == 0
          and panel.job.state == "running", last)
    page.wait_for_selector("#job-result.ok", timeout=20000)
    check("F9 then, and only then, it is done", panel.job.state == "done" and page.locator("#job-steps li.ok").count() == 5)
    free = P.hw.memmap.REGIONS["free"].start
    check("F9 the badge went with it", bytes(kb.flash[free:free + 4]) == b"BADG" and until(page, lambda: standing("badge")["status"] == "saved"), str(standing("badge")))
    page.click("#job-close")
    kb.page_s, kb.end_s, kb.refuses = 0.0, 0.0, True
    page.wait_for_function("!document.querySelector('#theme-go').disabled", timeout=20000)
    page.click("#theme-go")
    page.wait_for_selector("#job-result.bad", timeout=30000)
    check("F10 its end refused by the keyboard: said as a failure, although every page was acknowledged", page.locator("#job-result.ok").count() == 0
          and panel.job["screen"].done == panel.job["screen"].total and "arrêtée" in page.inner_text("#job-result"), page.inner_text("#job-result"))
    check("F10 the theme is still waiting", standing("theme")["status"] == "failed" and standing("theme")["error"] == "write_failed", str(standing("theme")))
    page.click("#job-close")
    kb.refuses = False

    page.click(".lang button[data-lang=en]")
    page.click("nav button[data-tab=gamemode]")
    check("F11 in English too", page.inner_text("#title") == "Game mode" and "one folder" in page.inner_text(MODE + ".lead")
          and page.inner_text("nav button[data-tab=gamemode]") == "Game mode")
    page.close()

    # ---------------------------------------------------------------- the same folders in the interface of step 4
    page = browser.new_page(viewport={"width": 1180, "height": 860}, locale="fr-FR")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url + "?ui=4#settings")
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("F13 a feature of the keyboard: one more section in the settings, with its own buttons", until(page, lambda: "Relu" in page.inner_text("#says-gamemode"))
          and [h.inner_text() for h in page.locator("#prefs h2:visible").all()] == ["Mode jeu", "Veille et anti-rebond", "Verrous et touche Fn"]
          and page.locator("[data-do=send]:visible").count() == 2 and page.is_checked("[data-field=on] input") and page.input_value("[data-field=response] select") == "3",
          str([h.inner_text() for h in page.locator("#prefs h2:visible").all()]))
    page.select_option("[data-field=response] select", "1")
    check("F13 its change waits; what failed before it comes first in the strip", until(page, lambda: standing("gamemode")["changes"] == 1 and page.is_visible("[data-place=settings] .dot"))
          and page.inner_text(".strip").startswith("Échec de l’envoi"), page.inner_text(".strip"))
    page.evaluate("location.hash = '#editor/screen/theme'")
    page.click("[data-feature=theme] [data-do=drop]")
    page.click("dialog [data-do=yes]")
    check("F13 that one dropped: the strip counts what is left", until(page, lambda: "Mode jeu · 1" in page.inner_text(".strip")) and "1 modification en attente" in page.inner_text(".strip"), page.inner_text(".strip"))
    page.click("[data-place=settings]")
    page.screenshot(path=os.path.join(out, "f04_step4_settings.png"))
    page.click(MODE + "[data-do=send]")
    check("F13 and is sent on its own", until(page, lambda: kb.blocks["settings"][:9].hex() == "000101010100030001") and until(page, lambda: "Envoi confirmé" in page.inner_text(".strip")), kb.blocks["settings"][:9].hex())
    page.click("[data-place=editor]")
    tabs = [b.inner_text().split("\n")[0] for b in page.locator("[role=tab][data-tab]:visible").all()]
    check("F14 the features of the screen: one more tab each", tabs[3:] == ["GIF", "Thèmes", "Accueil", "Démarrage", "Badge", "Broken"], str(tabs))
    row = page.evaluate("(() => { const r = document.querySelector('.inspector .tabs').getBoundingClientRect(), p = document.querySelector('.inspector .panel').getBoundingClientRect(); return [r.right <= p.right + 1, document.documentElement.scrollWidth <= innerWidth]; })()")
    check("F14 however many they are, the row of tabs keeps its place", row == [True, True], str(row))
    page.click(".inspector [data-tab=broken]")
    check("F14 a view that breaks says so in its own tab", "erreur" in page.inner_text("#sub"), page.inner_text("#sub"))
    page.click(".inspector [data-tab=badge]")
    check("F14 the others go on: a form drawn from the settings, that sends nothing by itself", page.is_visible("#sub [data-field=on]") and page.is_visible("#sub [data-field=colour]")
          and page.locator("#sub [data-do=send]:visible, #sub [data-do=read]:visible").count() == 0)
    page.click("#sub [data-field=colour] label:has-text('blue')")
    check("F14 and its change waits for the next theme", until(page, lambda: standing("badge")["pending"]) and until(page, lambda: "Badge" in page.inner_text(".strip")), str(standing("badge")))
    page.screenshot(path=os.path.join(out, "f05_step4_badge.png"))
    browser.close()
server.shutdown()
panel.close()
check("F12 no JavaScript error in the page, and nothing the keyboard did not expect", not errors and not kb.faults, "%s %s" % (errors[:3], kb.faults[:3]))
shutil.rmtree(COPY, ignore_errors=True)

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
