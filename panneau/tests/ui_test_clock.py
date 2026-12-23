#!/usr/bin/env python3
"""
ui_test_clock.py - the standby clock in a real browser (headless Chrome, Playwright): offered on the
clock firmware only, the theme's day and night pictures, the delays, the theme written with its clock,
the buttons that show it, a refusal explained. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_clock.py <out dir> [chrome]
"""

import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_clock as gc  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results = [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def opened(browser, server, locale="fr-FR"):
    page = browser.new_page(viewport={"width": 1180, "height": 860}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:%d/" % server.port)
    page.wait_for_function("document.querySelector('#pill-text').textContent.includes('V1.')", timeout=15000)
    page.click("nav button[data-tab=themes]")
    page.wait_for_selector("#theme-list .tcard")
    page.click("#theme-list .tcard:has-text('Studio')")
    page.wait_for_selector("#theme-screen img", timeout=20000)
    return page


def prepared(usb):
    """The theme the panel holds ready to be written (one at a time)."""
    return [i for i in usb.panel.items.values() if i["kind"] == "theme"][-1]


def until(page, test, what, tries=100):
    """Waits for something on the keyboard's side."""
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    print("      waited in vain for: " + what)
    return False


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ---------------------------------------------------------------- MSI's own firmware
    kb = fake.FakeKeyboard()
    usb, panel, server = fake.new_panel(kb)
    page = opened(browser, server)
    check("L1 MSI's firmware: no clock box, no clock card, nothing asked to the keyboard",
          page.is_hidden("#clock-row") and page.is_hidden("#clock-card") and page.is_hidden("#clock-pics") and not kb.sent, str(kb.sent))
    page.close()
    server.shutdown()
    panel.close()

    # ---------------------------------------------------------------- the clock firmware
    kb = fake.FakeKeyboard(clock=True)
    kb.set_time(datetime.datetime.now() - datetime.timedelta(hours=5))
    usb, panel, server = fake.new_panel(kb)
    page = opened(browser, server)
    page.wait_for_selector("#clock-day img", timeout=20000)
    check("L2 clock firmware: the theme's clock is offered, day and night pictures shown",
          page.is_visible("#clock-row") and page.is_checked("#theme-clock") and page.locator("#clock-dark img").count() == 1)
    check("L2 none on the keyboard yet: said so, only its time can be set", "Aucune horloge" in page.inner_text("#clock-state")
          and page.is_disabled("[data-ck=day]") and page.is_disabled("[data-ck=hide]") and page.is_enabled("[data-ck=sync]"))
    check("L2 the keyboard was five hours late: set right when the panel opened", abs(kb.time_off.total_seconds()) < 5, str(kb.time_off))
    for box, value in (("#clock-idle", "120"), ("#clock-off", "0"), ("#clock-night", "23-7")):
        page.select_option(box, value)
    want = {"idle_s": 120, "off_s": 0, "night_on": 23, "night_off": 7}
    check("L3 the delays and night hours chosen are the ones prepared", until(page, lambda: prepared(usb).get("clock") == want, "the choices"),
          str(prepared(usb).get("clock")))
    page.uncheck("#theme-clock")
    page.wait_for_selector("#clock-pics", state="hidden", timeout=20000)
    check("L3 box unticked: theme prepared without a clock", until(page, lambda: not prepared(usb).get("clock"), "no clock")
          and page.is_hidden("#clock-opts"))
    page.check("#theme-clock")
    page.wait_for_selector("#clock-pics", state="visible", timeout=20000)
    page.wait_for_selector("#clock-day img", timeout=20000)
    page.screenshot(path=os.path.join(out, "l01_clock.png"), full_page=True)

    page.click("#ban-unlock")
    page.wait_for_selector("#risk-overlay:not(.hidden)")
    page.fill("#risk-word", "RISQUE")
    page.click("#risk-ok")
    page.wait_for_function("!document.querySelector('#theme-go').disabled", timeout=20000)
    page.click("#theme-go")
    page.wait_for_selector("#job-result.result.ok", timeout=60000)
    said = page.inner_text("#job-result")
    page.click("#job-close")
    blob = bytes(kb.flash[gc.BASE:gc.BASE + gc.ROOM])
    try:
        c = gc.Clock(blob)
        there = {k: getattr(c, k) for k in want}
    except ValueError as e:
        there = str(e)
    check("L4 theme written with its clock and these choices", there == want and "L'horloge viendra" in said, "%s %s" % (there, said))
    panel.clock, panel.retry_after = None, 0.0               # as when the panel is opened again
    page.wait_for_function("document.querySelector('#clock-state').textContent.includes('Heure du clavier')", timeout=20000)
    now = datetime.datetime.now()
    text = page.inner_text("#clock-state")
    check("L4 the card shows the keyboard's time", any((now - datetime.timedelta(minutes=m)).strftime("%H:%M") in text for m in (0, 1)), text)
    seen = []
    for action in ("day", "night", "hide"):
        page.click("[data-ck=%s]" % action)
        want_mode = {"day": 1, "night": 2, "hide": None}[action]
        seen.append(until(page, lambda: kb.showing == want_mode, action))
    check("L5 buttons: day, night, back", all(seen))
    kb.flash[gc.BASE] ^= 0xFF                                # as if another program had written over it
    page.click("[data-ck=day]")
    page.wait_for_function("document.querySelector('#clock-why').textContent.length > 0", timeout=20000)
    check("L5 refused by the keyboard: the page says what to do", "Appuie sur une touche" in page.inner_text("#clock-why"), page.inner_text("#clock-why"))
    kb.flash[gc.BASE] ^= 0xFF
    page.screenshot(path=os.path.join(out, "l02_written.png"), full_page=True)
    page.close()

    panel.clock, panel.retry_after = None, 0.0
    page = opened(browser, server, "en-GB")
    page.wait_for_selector("#clock-day img", timeout=20000)
    check("L6 opened again, in English: the keyboard's own choices are the ones shown",
          [page.input_value(b) for b in ("#clock-idle", "#clock-off", "#clock-night")] == ["120", "0", "23-7"]
          and "Keyboard time" in page.inner_text("#clock-state") and "23:00 → 7:00" in page.inner_text("#clock-night"))
    check("L7 no JavaScript error, and the fake keyboard never got anything it did not expect", not errors and not kb.faults,
          "%s %s" % (errors[:3], kb.faults[:3]))
    browser.close()
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
