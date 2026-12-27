#!/usr/bin/env python3
"""
ui_test_update.py - the new-version banner, the About setting and the "What's new" window in the
real page (headless Chrome, Playwright). No keyboard and no network: GitHub's answer is given by the
test.

Usage:  python -I ui_test_update.py <out dir> [chrome]
"""

import json
import os
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO):
    sys.path.insert(0, p)

from playwright.sync_api import sync_playwright  # noqa: E402
import gk600_panel as P  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)


class NoKeyboard:
    def keyboards(self):
        return []

    def conflicts(self):
        return []


state = tempfile.mkdtemp(prefix="gk600_upd_ui_")
with open(os.path.join(state, "state.json"), "w", encoding="utf-8") as f:
    json.dump({"gif": {"name": "x.gif", "time": "2026-12-01 10:00"}}, f)     # used before: an update
panel = P.Panel(NoKeyboard(), state_dir=state, reference=b"")
cur = P.version_tuple(P.RELEASE)
newer = "v%d.%d.0" % (cur[0], cur[1] + 1)
panel.check_update(fetch=lambda: {"tag": newer, "url": P.REPO + "/releases/tag/" + newer, "name": newer})
server = P.Server(panel, 0)
threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True).start()
url = "http://127.0.0.1:%d/?ui=1" % server.port
errors, results = [], []


def check(name, ok):
    results.append(ok)
    print("%s  %s" % ("PASS" if ok else "FAIL", name))


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 860}, locale="fr-FR")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    shot = lambda n: page.screenshot(path=os.path.join(out, "update_" + n + ".png"), full_page=True)  # noqa: E731

    page.goto(url)
    page.wait_for_selector("#news-overlay:not(.hidden)", timeout=15000)
    check("after an update: 'Nouveau dans la version ...' opens once, with the list and a link to the release",
          P.RELEASE in page.inner_text("#news-title") and page.locator("#news-list li").count() >= 4
          and page.get_attribute("#news-more", "href").endswith("/releases/tag/" + P.RELEASE)
          and "panneau\\state" in page.inner_text("#news-overlay"))
    shot("01_news")
    page.click("#news-ok")
    page.wait_for_function("document.querySelector('#news-overlay').classList.contains('hidden')")
    page.wait_for_timeout(500)
    check("OK closes it and the server remembers", panel.show_news is False)

    page.wait_for_selector("#update-bar:not(.hidden)", timeout=15000)
    check("newer release: blue banner with both versions and a link to its GitHub page",
          newer in page.inner_text("#update-text") and P.RELEASE in page.inner_text("#update-text")
          and page.get_attribute("#update-open", "href") == P.REPO + "/releases/tag/" + newer
          and page.get_attribute("#update-open", "target") == "_blank")
    shot("02_banner")
    page.click("#update-later")
    page.wait_for_function("document.querySelector('#update-bar').classList.contains('hidden')", timeout=10000)
    check("'Plus tard' hides it for this version", panel.update_info()["available"] is False)

    page.click("nav button[data-tab=about]")
    check("About: the setting, on, with what is sent, and the panel's version",
          page.is_checked("#upd-enabled") and "anonyme" in page.inner_text("#tab-about")
          and P.RELEASE in page.inner_text("#upd-version"))
    page.click("#upd-enabled")
    page.wait_for_timeout(600)
    check("unticked: the check is off on the server", panel.update_info()["enabled"] is False)
    shot("03_about")

    page.reload()
    page.wait_for_timeout(1500)
    check("reload: no 'What's new' again, no banner",
          page.is_hidden("#news-overlay") and page.is_hidden("#update-bar"))
    page.click(".lang button[data-lang=en]")
    page.click("nav button[data-tab=about]")
    check("English", "Look for new versions" in page.inner_text("#tab-about"))
    browser.close()

server.shutdown()
check("no JavaScript error in the page", not errors)
if errors:
    print("\n".join(errors[:10]))
print("%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
