#!/usr/bin/env python3
"""
ui_test_risk.py - the locks and risk mode in the real page (headless Chrome, Playwright), against the
emulated keyboard: firmware not validated, Frieren Edition, Womier SK80, an untested keyboard.

Usage:  python -I ui_test_risk.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <picture.png> <out dir> [chrome]
"""

import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

from playwright.sync_api import sync_playwright  # noqa: E402
import emu_backend  # noqa: E402

fw_path, dump_path, pic, out = sys.argv[1:5]
chrome = sys.argv[5] if len(sys.argv) > 5 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
emu_backend.fw = open(fw_path, "rb").read()
emu_backend.ref = open(dump_path, "rb").read()
emu, backend, panel, server = emu_backend.new_panel(0x0117, flash_model=True, thread=True)
url = "http://127.0.0.1:%d/?ui=1" % server.port
errors, results = [], []


def check(name, ok):
    results.append(ok)
    print("%s  %s" % ("PASS" if ok else "FAIL", name))


def text_has(page, sel, s):
    return "document.querySelector('%s').textContent.includes('%s')" % (sel, s.replace("'", "\\'"))


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 860}, locale="fr-FR")
    page.on("pageerror", lambda e: errors.append(str(e)))
    # the refused word (400) is expected: Chrome logs it as a failed resource, nothing else may fail
    page.on("console", lambda m: errors.append(m.text) if m.type == "error"
            and "status of 400" not in m.text else None)
    shot = lambda n: page.screenshot(path=os.path.join(out, "risk_" + n + ".png"), full_page=True)  # noqa: E731

    page.goto(url)
    page.wait_for_function(text_has(page, "#pill-text", "V1.17"), timeout=15000)
    page.click("nav button[data-tab=home]")
    page.set_input_files("#tab-home input[type=file]", pic)
    page.wait_for_selector("#home-screen img", timeout=60000)
    check("V1.17: banner says not validated, offers 'Passer outre…' and a GitHub report",
          "pas encore validé" in page.inner_text("#banner") and page.is_visible("#ban-unlock")
          and page.is_visible("#ban-report") and page.is_disabled("#home-go"))
    href = page.get_attribute("#ban-report", "href")
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(href).query)
    check("report button: new GitHub issue, pre-filled with the firmware, opens in a new window",
          href.startswith("https://github.com/Iroamstaff/gk600-tft-gif-usb/issues/new?") and "V1.17" in q["title"][0]
          and page.get_attribute("#ban-report", "target") == "_blank")
    shot("01_banner")

    page.click("#ban-unlock")
    page.wait_for_selector("#risk-overlay:not(.hidden)")
    check("dialog: what can go wrong, the reversible test, and the word RISQUE",
          "rayures" in page.inner_text("#risk-list") and "GK600-Repair.bat" in page.inner_text("#risk-list")
          and "RISQUE" in page.inner_text("#risk-ask") and "REMPLACER" not in page.inner_text("#risk-ask"))
    shot("02_dialog")
    page.fill("#risk-word", "oui")
    page.click("#risk-ok")
    page.wait_for_function("document.querySelector('#risk-msg').textContent.length > 0", timeout=10000)
    check("wrong word: the dialog stays, nothing unlocked", page.is_visible("#risk-overlay")
          and "pas le mot" in page.inner_text("#risk-msg") and panel.risk is None)
    page.fill("#risk-word", "risque")
    page.press("#risk-word", "Enter")
    page.wait_for_function(text_has(page, "#banner", "Mode risque actif"), timeout=15000)
    check("RISQUE: red banner 'Mode risque actif', home picture button open, locks can be put back",
          "bad" in page.get_attribute("#banner", "class") and not page.is_disabled("#home-go")
          and page.is_visible("#ban-relock") and not page.is_visible("#risk-overlay"))
    shot("03_risk_on")

    page.click("#home-go")
    page.wait_for_function(text_has(page, "#job-howto", "débranche le câble"), timeout=30000)
    backend.present = False
    page.wait_for_function(text_has(page, "#job-howto", "Clavier débranché"), timeout=30000)
    backend.present = True
    page.wait_for_selector("#job-result.result.ok", timeout=300000)
    check("write done under risk mode: the job window offers the GitHub report",
          page.is_visible("#job-report") and "V1.17" in urllib.parse.unquote_plus(page.get_attribute("#job-report", "href"))
          and "retour" in page.inner_text("#job-report-note"))
    shot("04_done_report")
    page.click("#job-close")
    page.click("#ban-relock")
    page.wait_for_function("!document.querySelector('#banner').textContent.includes('Mode risque')", timeout=15000)
    check("'Remettre les verrous': locks back", page.is_disabled("#home-go") and panel.risk is None)

    backend.version, backend.pid = 0x0120, 0x54EB
    page.wait_for_function(text_has(page, "#banner", "Frieren"), timeout=15000)
    page.click("#ban-unlock")
    page.wait_for_selector("#risk-overlay:not(.hidden)")
    check("Frieren: the dialog warns its artwork is replaced for good and asks for REMPLACER",
          "pour de bon" in page.inner_text("#risk-list") and "REMPLACER" in page.inner_text("#risk-ask"))
    shot("05_frieren_dialog")
    page.click("#risk-cancel")

    backend.pid = 0x024F
    page.wait_for_function(text_has(page, "#banner", "Womier SK80"), timeout=15000)
    check("SK80: banner names it, GIF and lighting open, home picture locked with its reason",
          not page.is_disabled("#light-go") and page.is_disabled("#home-go")
          and "écran d'origine" in page.inner_text("#home-why"))
    shot("06_sk80")

    backend.vid, backend.pid = 0x1234, 0x5678
    page.wait_for_function(text_has(page, "#pill-text", "1234:5678"), timeout=15000)
    page.click("nav button[data-tab=light]")
    check("unknown keyboard: pill shows its ids, everything locked, lighting says why",
          page.is_disabled("#light-go") and "non testé" in page.inner_text("#light-why"))
    page.click("#ban-unlock")
    page.wait_for_selector("#risk-overlay:not(.hidden)")
    check("unknown keyboard: dialog offers REMPLACER for everything or RISQUE for GIF, lighting and keys",
          "REMPLACER" in page.inner_text("#risk-ask") and "RISQUE" in page.inner_text("#risk-ask"))
    page.fill("#risk-word", "RISQUE")
    page.click("#risk-ok")
    page.wait_for_function("!document.querySelector('#light-go').disabled", timeout=15000)
    page.click("nav button[data-tab=home]")
    check("unknown keyboard after RISQUE: lighting open, screen writes still locked, banner says so "
          "and still offers to go further",
          page.is_disabled("#home-go") and "restent verrouillées" in page.inner_text("#banner")
          and page.is_visible("#ban-unlock") and page.is_visible("#ban-relock"))
    shot("07_unknown")
    page.click("#ban-unlock")
    page.wait_for_selector("#risk-overlay:not(.hidden)")
    check("unknown keyboard, second step: only REMPLACER is asked now",
          "REMPLACER" in page.inner_text("#risk-ask") and "RISQUE" not in page.inner_text("#risk-ask"))
    page.fill("#risk-word", "REMPLACER")
    page.click("#risk-ok")
    page.wait_for_function("!document.querySelector('#home-go').disabled", timeout=15000)
    check("unknown keyboard after REMPLACER: screen writes open, full risk banner",
          "verrous sont levés" in page.inner_text("#banner"))

    page.click(".lang button[data-lang=en]")
    page.wait_for_function(text_has(page, "#banner", "Risk mode on"), timeout=15000)
    check("English: banner and buttons translated", page.inner_text("#ban-relock") == "Put the locks back")
    shot("08_english")
    browser.close()

server.shutdown()
check("no JavaScript error in the page", not errors)
if errors:
    print("\n".join(errors[:10]))
print("%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
