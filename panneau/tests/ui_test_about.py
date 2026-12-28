#!/usr/bin/env python3
"""
ui_test_about.py - the interface of step 4 in a real browser (headless Chrome, Playwright), ninth part: what the About tab does for
the user on his PC. The icon of the window, the ring that says that there is a newer version, the shortcut on the desktop, and the
guided update: three steps, the closing, and what is left to do once nothing answers any more. On a fake keyboard; Windows is played
by the test, except for the closing: the panel really stops.

Usage:  python -I ui_test_about.py <out dir> [chrome]
"""

import os
import re
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import page as step4, windows as W  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
FR, EN = step4._json("fr.json"), step4._json("en.json")
ZIP = P.REPO + "/releases/latest/download/GK600-Panel.zip"
GITHUB = re.compile(r"^https://github\.com/")
errors, results, posts, asked, outside, windows = [], [], [], [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def opened(where="#settings/about", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)

    def seen(r):
        host, path = r.url.split("/", 3)[2:] if r.url.startswith("http") else ("", "")
        if host and host != "127.0.0.1:%d" % server.port:
            outside.append(r.url)
        elif r.method == "POST" and path != "api/bye":
            posts.append((path, r.post_data))
        elif path.startswith("api/"):
            asked.append(path)
    page.on("request", seen)
    page.context.route(GITHUB, lambda r: r.fulfill(status=200, content_type="text/html", body="<title>GitHub</title>"))
    page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=120):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def says(page, selector):
    return re.sub(r"\s+", " ", page.inner_text(selector)).strip()


def picture(page, name):
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(out, name + ".png"))


def locked(page, selector):
    return page.get_attribute(selector, "aria-disabled") == "true"


def focus(page):
    return page.evaluate("(() => { const e = document.activeElement; return e.dataset.do || e.dataset.tab || e.textContent; })()")


def main_one(page):
    """The step that stands out."""
    return page.evaluate("[...document.querySelectorAll('.guide .btn.main')].map((b) => b.dataset.do)")


def rings(page):
    return page.evaluate("[...document.querySelectorAll('.ring')].filter((e) => e.offsetParent).map((e) => { const b = e.closest('button'); return b.dataset.place || b.dataset.tab; })")


def overflow(page):
    """What is wider than its place, or cut."""
    return page.evaluate("""() => [...document.querySelectorAll('body *')].filter((e) => e.offsetParent && !e.closest('pre, .unseen, svg, [data-help]') && !e.matches('input, select, option, progress, img, .tabs, nav')
        && (e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('nav, .tabs') || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible' && e.clientWidth))
        .map((e) => e.className + ' ' + e.textContent.slice(0, 40))""")


def latest(tag):
    panel.state.data.setdefault("update", {})["latest"] = {"tag": tag, "url": P.REPO + "/releases/tag/" + tag} if tag else {}


def stops():
    """What main() does once the server is asked to stop."""
    P.watchdog(server)
    server.server_close()
    panel.close()


REACH = "(s) => { const e = document.querySelector(s); e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(); return b.width > 0 && b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight; }"
kb = fake.FakeKeyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb, thread=True)
W.HERE = False
W.show = lambda folder: windows.append(("folder", folder))
again = []


def shortcut(target, icon):
    windows.append(("shortcut", target, icon))
    if again and again[0] == "no":
        raise core.CoreError("the shortcut was not made: no", "shortcut")
    again.append(True)
    return len(again) > 1


W.shortcut = shortcut
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ============================================================ the icon of the window
    page = browser.new_page()                              # nothing stands in between: Playwright, when it does, answers for favicon.ico itself
    page.goto("http://127.0.0.1:%d/" % server.port)
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    icons = page.evaluate("""async () => { const out = []; for (const l of document.querySelectorAll('link[rel=icon]')) { const i = new Image(); i.src = l.href; await i.decode(); out.push([l.getAttribute('href'), i.naturalWidth, i.naturalHeight]); } return out; }""")
    check("N1 the browser can draw both files of the icon", [i[0] for i in icons] == ["/favicon.ico", "/icon.png"] and icons[1][1:] == [256, 256] and icons[0][1] == icons[0][2] >= 16, str(icons))

    page.close()

    # ============================================================ nothing newer, and not on Windows
    page = opened()
    main = says(page, "#prefs")
    check("N2 one number for the panel, and the one of the firmware", "Panneau 2.0.0" in main and "Firmware du clavier V1.20" in main and "Version distribuée" not in main, main)
    check("N2 not on Windows: no shortcut is offered", page.is_hidden("[data-role=shortcut]") and "Raccourci" not in main)
    check("N2 nothing newer: no ring, no update", rings(page) == [] and page.is_hidden("[data-do=update]"))
    page.close()

    # ============================================================ the shortcut
    W.HERE = True
    page = opened()
    card = says(page, "[data-role=shortcut]")
    check("N3 on Windows: what it does, and the black window that comes with it", "Un double clic ouvre le panneau, avec son icône" in card and "reste réduite dans la barre des tâches, et se ferme avec le panneau" in card and not windows, card)
    picture(page, "n01_about")
    page.click("[data-do=shortcut]")
    check("N3 one click: Windows makes it, and it is said", until(page, lambda: "C’est fait : « GK600 Panel » est sur ton Bureau." in says(page, "[data-role=shortcut]")) and windows == [("shortcut", P.LAUNCHER, step4.ICON)] and posts == [("api/shortcut", "{}")], str((windows, posts)))
    page.click("[data-do=shortcut]")
    check("N3 once more: it was there, it was made again", until(page, lambda: "était déjà sur ton Bureau" in says(page, "[data-role=shortcut]")))
    page.click("[data-tab=keyboard]")
    page.click(".inspector:visible label:has(input[value=en])")
    page.click("[data-tab=about]")
    check("N3 in the other language, what was said is too", "was already on your desktop" in says(page, "[data-role=shortcut]"), says(page, "[data-role=shortcut]"))
    page.click("[data-tab=keyboard]")
    page.click(".inspector:visible label:has(input[value=fr])")
    page.click("[data-tab=about]")
    again[:] = ["no"]
    page.click("[data-do=shortcut]")
    check("N3 Windows refuses: said, with the way to do it by hand", until(page, lambda: "Envoyer vers" in says(page, "[data-role=shortcut]")), says(page, "[data-role=shortcut]"))

    # ============================================================ a newer version: the ring, not a dot
    latest("v2.0.1")
    check("N4 a ring on the settings and on their last tab, and nowhere else", until(page, lambda: rings(page) == ["settings", "about"]), str(rings(page)))
    seen = page.evaluate("(() => { const r = getComputedStyle(document.querySelector('.bar .ring')), d = getComputedStyle(document.documentElement); return [r.backgroundColor, r.borderTopColor, r.width, d.getPropertyValue('--accent').trim()]; })()")
    check("N4 hollow and grey: a round orange dot only says that something waits", seen[0] == "rgba(0, 0, 0, 0)" and seen[1] == "rgb(192, 199, 208)" and seen[2] == "8px" and page.locator(".dot:visible").count() == 0, str(seen))
    check("N4 a screen reader says it", "nouvelle version" in page.locator("[data-place=settings] .ring").text_content())
    page.click("[data-place=editor]")
    check("N4 from anywhere", rings(page) == ["settings"], str(rings(page)))
    page.click("[data-place=settings]")
    check("N4 what it means, and one button that stands out", "Version v2.0.1 disponible" in says(page, "[data-role=update]") and "tes réglages sont conservés" in says(page, "[data-role=update]") and says(page, "[data-do=update]") == "Mettre à jour"
          and page.locator(".inspector:visible .btn.main:visible").count() == 1, says(page, "[data-role=update]"))
    picture(page, "n02_newer")

    # ============================================================ the window
    posts.clear(), windows.clear()
    page.click("[data-do=update]")
    box = says(page, "dialog")
    check("N5 first of all: what the user has is kept, and why", box.index("Tes données sont conservées") < box.index("Télécharger la mise à jour") and all(x in box for x in ("profils", "noms de tes macros", "thèmes", "GIF", "panneau\\state", "Le ZIP ne contient pas ce dossier")), box)
    steps = page.evaluate("[...document.querySelectorAll('dialog .guide li')].map((e) => e.querySelector('.btn').textContent)")
    check("N5 three steps, in order", steps == ["Télécharger la mise à jour", "Ouvrir le dossier de destination", "Fermer le panneau avant d’extraire"], str(steps))
    link = page.locator("dialog [data-do=download]")
    check("N5 the first one is a link to the ZIP of the last release, in another window; opening this one asked for nothing", (link.get_attribute("href"), link.get_attribute("target"), link.get_attribute("rel")) == (ZIP, "_blank", "noopener noreferrer") and not outside and not posts, str((outside, posts)))
    check("N5 it stands out, and has the focus", main_one(page) == ["download"] and focus(page) == "download", str((main_one(page), focus(page))))
    check("N5 the folder is written: it can be selected", says(page, "dialog [data-role=folder]") == REPO)
    picture(page, "n03_window")
    with page.context.expect_page() as other:
        link.click()
    other.value.wait_for_load_state()
    check("N5 clicked: that address opens, for the browser to download it; then the next step stands out", other.value.url == ZIP and other.value.evaluate("window.opener") is None and until(page, lambda: main_one(page) == ["folder"]) and not outside, "%s %s" % (other.value.url, main_one(page)))
    other.value.close()
    page.click("dialog [data-do=folder]")
    check("N6 the second one opens that very folder, then the last step stands out", until(page, lambda: main_one(page) == ["stop"]) and windows == [("folder", REPO)] and posts == [("api/update/folder", "{}")], str((windows, posts, main_one(page))))
    show, W.show = W.show, lambda folder: (_ for _ in ()).throw(core.CoreError("the folder was not opened: no", "folder"))
    page.click("dialog [data-do=folder]")
    check("N6 Windows does not open it: said, where it is stays written", until(page, lambda: "Ouvre-le toi-même" in says(page, "dialog .guide")) and page.is_visible("dialog [data-role=folder]"), says(page, "dialog .guide"))
    W.show = show
    page.click("dialog [data-do=folder]")
    check("N6 then it does: nothing is wrong any more", until(page, lambda: "Ouvre-le toi-même" not in says(page, "dialog .guide")))
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog", state="detached")
    check("N6 it can be closed, the panel goes on: the focus is back on the button", focus(page) == "update" and not server.leaving, focus(page))

    page.close()
    W.HERE = False
    page = opened()
    page.click("[data-do=update]")
    apart = page.locator("dialog [data-do=folder]").count(), says(page, "dialog [data-role=folder]")
    with page.context.expect_page() as other:
        page.click("dialog [data-do=download]")
    other.value.close()
    check("N6 not on Windows: the folder is only written, and what comes after the download is the closing", apart == (0, REPO) and until(page, lambda: main_one(page) == ["stop"]), "%s %s" % (apart, main_one(page)))
    page.click("dialog .icon-button")
    page.wait_for_selector("dialog", state="detached")
    page.close()
    W.HERE = True
    page = opened()

    # ============================================================ what stands in the way
    panel.board.draft("settings", dict(panel.board.wanted("settings"), sleep=1))
    until(page, lambda: page.is_visible(".strip"))
    posts.clear()
    page.click("[data-do=update]")
    page.click("dialog [data-do=stop]")
    page.wait_for_selector("dialog >> nth=1")
    question = says(page, "dialog >> nth=1")
    check("N7 something waits: it is named before anything stops", "Fermer le panneau ?" in question and "n’ont pas été envoyées au clavier" in question and "Réglages" in question and not posts, question)
    picture(page, "n04_question")
    page.keyboard.press("Escape")
    until(page, lambda: page.locator("dialog").count() == 1)
    check("N7 no: the panel stays, and what waits too", not posts and not server.leaving and panel.status()["pending"] == ["settings"] and focus(page) == "stop", str((posts, focus(page))))
    panel.job = P.Job("repair", None)
    check("N7 a long write: this step waits, and says why", until(page, lambda: locked(page, "dialog [data-do=stop]")) and FR["e_busy"] in says(page, "dialog .guide li:last-child"), says(page, "dialog .guide li:last-child"))
    page.click("dialog [data-do=stop]", force=True)
    page.wait_for_timeout(300)
    check("N7 whatever is clicked", not posts and not server.leaving and page.locator("dialog").count() == 1)
    panel.job.state = "done"
    check("N7 over: it can be done again", until(page, lambda: not locked(page, "dialog [data-do=stop]")) and FR["e_busy"] not in says(page, "dialog"))
    panel.board.draft("settings", None)
    until(page, lambda: panel.status()["pending"] == [] and page.evaluate("document.querySelector('.strip').hidden"))
    page.route("**/api/close", lambda r: r.fulfill(status=400, content_type="application/json", body='{"ok": false, "error": "busy", "detail": ""}'))
    page.click("dialog [data-do=stop]")
    check("N7 the panel refuses, a write began in another window: said, the window is as it was", until(page, lambda: FR["e_busy"] in says(page, "dialog .guide li:last-child")) and not locked(page, "dialog [data-do=stop]") and page.is_visible("dialog [data-do=no]"), says(page, "dialog"))
    page.unroute("**/api/close")
    page.click("dialog [data-do=no]")
    page.wait_for_selector("dialog", state="detached")
    page.close()

    # ============================================================ every width, both languages
    for lang in ("fr-FR", "en-GB"):
        words = FR if lang == "fr-FR" else EN
        for width, height in ((1180, 860), (1119, 860), (840, 700), (839, 860), (500, 860)):
            page = opened("#settings/about", width, height, lang)
            page.click("[data-do=shortcut]") if again[:1] != ["no"] else again.clear()
            until(page, lambda: page.is_visible("[data-do=update]"))
            cut = overflow(page)
            inside = page.evaluate("(() => { const n = document.querySelector('.bar nav').getBoundingClientRect(), b = document.querySelector('[data-place=settings] .ring').getBoundingClientRect(); return b.left >= n.left - 1 && b.right <= n.right + 1; })()")
            check("N8 %s, %d px: nothing cut, the ring is in sight, its buttons can be reached" % (lang[:2], width), not cut and inside and page.evaluate("document.documentElement.scrollWidth") <= width and all(page.evaluate(REACH, "[data-do=%s]" % d) for d in ("shortcut", "update", "dismiss")), str((cut, inside)))
            page.click("[data-do=update]")
            cut = overflow(page)
            check("N8 %s, %d px: the window too" % (lang[:2], width), not cut and all(page.evaluate(REACH, "dialog [data-do=%s]" % d) for d in ("download", "folder", "stop", "no")) and words["update.keepsTitle"] in says(page, "dialog"), str(cut))
            picture(page, "w_%s_%d" % (lang[:2], width))
            page.close()

    # ============================================================ closed for good
    page = opened("#settings/about")
    kept = opened("#editor/keys")                          # another window, that nobody told
    until(page, lambda: page.is_visible("[data-do=update]"))
    questions = []
    page.on("dialog", lambda d: (questions.append(d.type), d.accept()))
    panel.board.draft("settings", dict(panel.board.wanted("settings"), sleep=1))
    until(page, lambda: page.is_visible(".strip"))
    quiet = len(kb.sent)
    posts.clear()
    dog = threading.Thread(target=stops)
    dog.start()
    page.click("[data-do=update]")
    page.click("dialog [data-do=stop]")
    page.click("dialog >> nth=1 >> [data-do=yes]")
    page.wait_for_selector("dialog .guide li:nth-child(4)", timeout=20000)
    dog.join(10)
    box = says(page, "dialog")
    check("N9 asked once, and the panel really stopped", posts == [("api/close", "{}")] and not dog.is_alive() and len(kb.sent) == quiet, str(posts))
    check("N9 the window stays, and says how to finish: the ZIP, the folder, replace the files, start again", page.locator("dialog").count() == 1 and "Le panneau est fermé" in box and "GK600-Panel.zip" in box and "Ctrl + V" in box and REPO in box and "« Remplacer les fichiers dans la destination »" in box
          and "Relance le panneau" in box and FR["update.still"] not in box, box)
    check("N9 which ZIP is the new one when there was one already, what Windows asks and how it stops asking, and the number to read at the end", "GK600-Panel (1).zip" in box and "il vient d’Internet : clique sur Exécuter." in box and "« Windows a protégé votre PC »" in box and "coche Débloquer" in box
          and says(page, "dialog [data-role=check]").startswith("Le panneau relancé doit dire 2.0.1 dans À propos."), box)
    check("N9 its title has the focus: it is what is read first", focus(page) == "Le panneau est fermé" and page.locator("dialog button, dialog a").count() == 0, focus(page))
    picture(page, "n05_closed")
    small = []
    for width, height in ((840, 700), (500, 860), (1180, 860)):
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(200)
        small.append((overflow(page), page.evaluate(REACH, "dialog [data-role=check]")))
        picture(page, "n05_closed_%d" % width)
    check("N9 in a small window too: nothing cut, and its last line can be read", all(not cut and seen for cut, seen in small), str(small))
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    page.evaluate("document.querySelector('dialog').close()")      # what Chrome may do by itself, once Escape was refused
    page.wait_for_timeout(300)
    asked.clear(), posts.clear()
    kept.close()
    page.wait_for_timeout(3500)
    check("N9 Escape does not make it go: there is nothing behind it. Nothing is asked to the panel any more, and it is not said to be lost", page.is_visible("dialog .guide") and not asked and not posts and "perdue" not in page.locator(".strip").text_content(), str((asked, posts, page.locator(".strip").text_content())))
    page.goto("about:blank")
    check("N9 the window can go without a question", not questions, str(questions))
    page.close()

    # ============================================================ a panel that does not stop
    usb, panel, server = fake.new_panel(fake.FakeKeyboard(version=0x0120), thread=True)
    latest("v2.0.1")
    page = opened("#settings/about")
    until(page, lambda: page.is_visible("[data-do=update]"))
    page.route("**/api/ping", lambda r: r.fulfill(status=503, content_type="application/json", body='{"ok": false, "error": "offline"}'))
    page.click("[data-do=update]")
    page.click("dialog [data-do=stop]")
    check("N10 meanwhile, nothing else can be clicked", until(page, lambda: "Fermeture en cours" in says(page, "dialog")) and locked(page, "dialog [data-do=stop]") and locked(page, "dialog [data-do=no]"), says(page, "dialog"))
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check("N10 it still answers after a while: the user is told to close its black window first", page.is_visible("dialog") and until(page, lambda: FR["update.still"] in says(page, "dialog"), 200) and "GK600-Panel.zip" in says(page, "dialog"), says(page, "dialog"))
    picture(page, "n06_still")
    page.close()
    check("Z nothing was asked to anybody else, but by a click on a link", not outside, str(outside))
    check("Z no error in the browser", not errors, " | ".join(errors[:4]))
    browser.close()

server.shutdown()
panel.close()
check("Z nothing the keyboard did not expect", not kb.faults, str(kb.faults[:4]))
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
