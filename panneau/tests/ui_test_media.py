#!/usr/bin/env python3
"""
ui_test_media.py - the interface of step 4 (/?ui=4) in a real browser (headless Chrome, Playwright), fourth part: the user's
own home picture and boot animation. Chosen in their tab, they go straight in the draft of the screen, next to the theme and
the standby clock: each line of the draft says whose it is, and can go back to the theme's. One write takes it all. What is
looked at each time: what the user sees, what the page asked the panel, the bytes that are ready and what the keyboard got.
On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_media.py <out dir> [chrome]
"""

import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600.core import pictures  # noqa: E402
from gk600.features.boot import area  # noqa: E402
from gk600.features.clock import resource  # noqa: E402
from gk600.hw import memmap as M  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
work = tempfile.mkdtemp(prefix="gk600_media_")
errors, results, posts = [], [], []
with open(os.path.join(HERE, "..", "..", "gk600", "app", "GK600_Tokens.json"), encoding="utf-8") as f:
    TFT = json.load(f)["tft"]
BLUE, RED = (20, 90, 160), (170, 40, 60)


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """refuses: it does not confirm the end of a write of the screen. page_s: how long it takes for each page."""
    refuses, page_s = False, 0

    def write_page(self, page):
        time.sleep(self.page_s)
        super().write_page(page)

    def _op_02(self, p, n, r):
        if self.refuses and self.job and self.job["what"] == "screen":
            self.job = self.opened = None
            return False
        return super()._op_02(p, n, r)


def keyboard(clock=False, version=0x0120):
    kb = Keyboard(clock=clock, version=version)
    if clock:
        kb.set_time(datetime.datetime.now())
        with open(th.find("studio").file("clock", "fr"), "rb") as f:
            art = f.read()
        kb.flash[M.CLOCK.start:M.CLOCK.start + len(art)] = art
    return kb


def opened(where="", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append((r.url.split("/", 3)[3], r.post_data if "/api/file" not in r.url else None)) if r.method == "POST" and "/api/bye" not in r.url else None)
    page.goto("http://127.0.0.1:%d/?ui=4%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=120):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def says(page, selector):
    return re.sub(r"\s+", " ", page.inner_text(selector)).strip() if page.is_visible(selector) else ""


def picture(page, name, wait=250):
    page.wait_for_timeout(wait)
    page.screenshot(path=os.path.join(out, name + ".png"))


def file(name, colour, size=(160, 65), frames=1, ms=50):
    path = os.path.join(work, name)
    ims = [Image.new("RGB", size, tuple((c + i * 5) % 256 for c in colour) if frames > 1 else colour) for i in range(frames)]
    ims[0].save(path, **(dict(save_all=True, append_images=ims[1:], duration=ms, loop=0) if frames > 1 else {}))
    return path


def draft():
    """(what the page knows, what the panel holds)"""
    while True:
        ready = panel.feature_state("theme")["prepared"]
        if not ready or ready["item"] in panel.items:      # another one may take its place in between
            return ready, panel.items.get(ready["item"]) if ready else None


def origins():
    ready = draft()[0]
    return {n: p["from"] for n, p in ready["parts"].items()} if ready else None


def send_file(page, name, path):
    page.set_input_files("[data-feature=%s] [data-do=file]" % name, path)
    return until(page, lambda: (panel.feature_state(name)["prepared"] or {}).get("name") == os.path.basename(path) and (draft()[0] or {"files": {}})["files"].get(name)
                 == panel.feature_state(name)["prepared"]["item"] and settled(page))


def settled(page):
    return page.get_attribute("[data-do=review]", "aria-disabled") == "false"


def choice(page, name):
    """The sources that are offered, and the one that is chosen."""
    return page.evaluate("""(name) => { const all = [...document.querySelectorAll(`[data-feature=${name}] .words input`)].filter((i) => i.closest('label').offsetParent && ['theme', 'file', 'kept'].includes(i.value));
        return [all.map((i) => i.value), (all.find((i) => i.checked) || {}).value]; }""", name)


def take(page, name, source):
    before = (draft()[0] or {}).get("item")
    page.click("[data-feature=%s] .words label:has(input[value=%s])" % (name, source))
    return until(page, lambda: (draft()[0] or {}).get("item") != before and settled(page))


def dot_of(page, selector, x, y):
    """The colour of a picture of the page, at (x, y) of the keyboard's screen."""
    return page.evaluate("""([s, x, y]) => { const i = document.querySelector(s), w = i.naturalWidth || i.width, h = i.naturalHeight || i.height, c = document.createElement('canvas'); c.width = w; c.height = h;
        const p = c.getContext('2d'); p.drawImage(i, 0, 0); return [...p.getImageData(Math.floor((x + .5) * w / 160), Math.floor((y + .5) * h / 96), 1, 1).data.slice(0, 3)]; }""", [selector, x, y])


def near(a, b, by=9):
    return max(abs(x - y) for x, y in zip(a, b)) < by


def marks(page):
    """Where the marks are, in dots of the keyboard's screen."""
    return page.evaluate("""() => { const o = [...document.querySelectorAll('.overlay')].find((e) => e.offsetParent), i = document.querySelector('.inspector .tft img').getBoundingClientRect(), z = i.width / 160;
        return [...o.querySelectorAll('i')].map((m) => { const b = m.getBoundingClientRect(); return [b.left - i.left, b.top - i.top, b.width, b.height].map((v) => Math.round(v / z * 10) / 10); }); }""")


def review(page):
    page.click("[data-do=review]")
    return until(page, lambda: page.is_visible("[data-do=go]") and says(page, "[data-do=go]") != "" and page.get_attribute("[data-do=go]", "aria-disabled") == "false")


def dots(page):
    return page.evaluate("[...document.querySelectorAll('.dot')].filter((d) => d.offsetParent).length")


def writes(since):
    return [s for s in kb.sent[since:] if s.startswith(("04 38", "04 72"))]


def room(page):
    """How much the inspector and the page stick out, in pixels."""
    return page.evaluate("(() => { const p = [...document.querySelectorAll('.inspector .panel')].find((e) => e.offsetParent); return [p ? p.scrollHeight - p.clientHeight : 0, p ? p.scrollWidth - p.clientWidth : 0, document.documentElement.scrollWidth - innerWidth]; })()")


blue, red = file("bleu.png", BLUE), file("rouge.png", RED, (400, 300))
waves, long = file("vagues.gif", (10, 60, 90), (160, 96), 20), file("longue.gif", (90, 10, 120), (320, 192), 100)
kb = keyboard()
usb, panel, server = fake.new_panel(kb, thread=True)
panel.session.wait = lambda task, s: task.wait(min(s, 0.05))
quiet = len(kb.sent)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ============================================================ the home picture, on a keyboard this panel knows nothing of
    page = opened("#editor/screen/home")
    until(page, lambda: page.is_visible("[data-feature=home]"))
    check("H1 its tab: the user's file, or what the keyboard has; nothing is said to be known", choice(page, "home") == [["file", "kept"], "kept"] and "ne connaît pas l’image de ce clavier" in says(page, "[data-feature=home]")
          and page.locator(".zone:visible").count() == 1 and page.get_attribute("[data-do=review]", "aria-disabled") == "true", str(choice(page, "home")))
    check("H1 nothing waits, no dot, nothing was prepared", dots(page) == 0 and page.is_hidden(".strip") and not posts and draft() == (None, None), str(posts))
    with page.expect_file_chooser() as asked:
        page.click("[data-feature=home] .words label:has(input[value=file])")
    check("H1 'my file' without one: the browser asks for it, the choice stays what it was", asked.value and choice(page, "home")[1] == "kept")
    asked.value.set_files(red)
    check("H1 the file goes straight in the draft: two requests, no question", until(page, lambda: origins() and origins()["home"] == "file" and settled(page)) and [p for p, _ in posts] == ["api/file?kind=home", "api/screen"]
          and page.locator("dialog").count() == 0, str(posts))
    check("H1 one change waits; the file, its size and what becomes of it are there", says(page, ".strip strong") == "1 modification en attente" and choice(page, "home")[1] == "file" and "rouge.png" in says(page, "[data-feature=home]")
          and "400 × 300 px → 87 × 65 px" in says(page, "[data-feature=home]"), says(page, "[data-feature=home]"))
    until(page, lambda: page.is_visible(".inspector .tft img") and near(dot_of(page, ".inspector .tft img", 80, 30), RED))
    check("H1 the preview is the screen the panel made: the picture in its place, black beside it, the system strip under it", near(dot_of(page, ".inspector .tft img", 80, 30), RED) and dot_of(page, ".inspector .tft img", 10, 30) == [0, 0, 0]
          and not near(dot_of(page, ".inspector .tft img", 80, 90), RED, 30))
    item = draft()[0]["item"]
    page.click("[data-feature=home] label:has-text('Remplir')")
    check("H1 cut to fill its place: made again from the same file, and it takes its place in the draft", until(page, lambda: draft()[0]["item"] != item and draft()[0]["files"]["home"] == panel.feature_state("home")["prepared"]["item"])
          and until(page, lambda: "160 × 65 px, coupée" in says(page, "[data-feature=home]")) and until(page, lambda: near(dot_of(page, ".inspector .tft img", 10, 30), RED)), says(page, "[data-feature=home]"))

    # ------------------------------------------------------------ the parts of the screen the keyboard draws over it
    until(page, lambda: settled(page))
    posts.clear()
    item, bytes_ = draft()[0]["item"], draft()[1]["payload"]
    check("H2 the marks are off at first", page.locator(".overlay:visible").count() == 0 and page.is_hidden(".zones") and not page.is_checked("[data-do=zones]"))
    page.click("[data-feature=home] label:has([data-do=zones])")
    want = [TFT["batteriePx"], TFT["exclusionBatterieProposeePx"], TFT["bandeEtatPx"]]
    check("H2 the switch: battery, margin around it and system strip, each at its place on the screen", page.locator(".overlay:visible").count() == 1 and marks(page) == [[float(v) for v in z] for z in want] and want[0] == [131, 10, 25, 13] and want[2] == [0, 65, 160, 31], str(marks(page)))
    legend = says(page, ".zones")
    check("H2 what they are, their size and place in full, and that they are never sent", all("%d × %d px · %d, %d" % (w, h, x, y) in legend for x, y, w, h in want) and "jamais envoyés" in legend, legend)
    picture(page, "m01_home_zones")
    page.click(".inspector .seg label:has-text('1×')")
    page.wait_for_timeout(200)
    check("H2 the preview half as large: the marks follow", marks(page) == [[float(v) for v in z] for z in want] and page.evaluate("document.querySelector('.inspector .tft img').getBoundingClientRect().width") == 160, str(marks(page)))
    page.click(".inspector .seg label:has-text('2×')")
    check("H2 they are only drawn by the page: nothing asked, the bytes and the picture are the same", not posts and draft()[0]["item"] == item and draft()[1]["payload"] is bytes_ and panel.preview(item)[0] == panel.preview(item)[0], str(posts))
    check("H2 1180 × 860: everything of this tab is in the window", max(room(page)) <= 0, str(room(page)))
    page.click("[data-tab=theme]")
    check("H2 not over the picture of another tab", page.locator(".overlay:visible").count() == 0)
    page.click("[data-tab=home]")
    check("H2 back: still on", page.locator(".overlay:visible").count() == 1 and page.is_checked("[data-do=zones]"))

    # ============================================================ the draft, when nobody knows what the keyboard has
    check("D1 the draft can be looked at", review(page))
    check("D1 the original menus would come back: it is said first, with a way to choose a theme", "Les menus d’origine du GK600 reviendront" in says(page, "[data-role=unknown]") and origins() == {"theme": "backup", "home": "file", "clock": None, "boot": None}
          and "issue de la référence" in says(page, "[data-line=theme]"), str(origins()))
    check("D1 the picture is his, the boot animation stays", "rouge.png · ton fichier" in says(page, "[data-line=home]") and "Démarrage conservé" in says(page, "[data-line=boot]") and "Garder l’accueil actuel" in says(page, "[data-swap=home]"), says(page, ".lines"))
    check("D1 it can be sent as it is: it is a warning, not a lock", says(page, "[data-do=go]") == "Envoyer l’écran")
    picture(page, "m02_unknown")
    page.click("[data-do=pick]")
    page.wait_for_selector("[data-theme=studio]", timeout=10000)
    page.click("[data-theme=studio]")
    until(page, lambda: origins()["theme"] == "theme" and settled(page))
    check("D1 a theme is chosen: his picture stays in it", origins() == {"theme": "theme", "home": "file", "clock": "backup", "boot": "theme"} and draft()[0]["included"] == ["theme", "home"], str(origins()))
    check("D1 the tab of the themes says so, with the way to it", "Accueil · rouge.png" in says(page, "[data-feature=theme]"), says(page, "[data-feature=theme]"))
    page.click("[data-feature=theme] .link:has-text('rouge.png')")
    check("D1 back on the tab of the picture: the theme's can be taken too", until(page, lambda: page.get_attribute("#sub-home", "aria-selected") == "true") and choice(page, "home") == [["theme", "file"], "file"], str(choice(page, "home")))
    take(page, "home", "theme")
    check("D1 the theme's: his does not wait any more, it is not lost", origins()["home"] == "theme" and panel.status()["pending"] == ["theme"] and "L’image du thème Studio" in says(page, "[data-feature=home]") and choice(page, "home")[1] == "theme")
    take(page, "home", "file")
    check("D1 his again: no file to choose a second time", origins()["home"] == "file" and "rouge.png" in says(page, "[data-feature=home]") and panel.status()["pending"] == ["theme", "home"])

    # ============================================================ the boot animation
    posts.clear()
    page.click("[data-tab=boot]")
    check("B1 the one of the theme plays, as the keyboard will", until(page, lambda: page.locator("[data-feature=boot]").count() == 1 and page.locator(".marks:visible canvas").count() == 8) and choice(page, "boot") == [["theme", "file", "kept"], "theme"]
          and "L’animation du thème Studio" in says(page, "[data-feature=boot]"), str(choice(page, "boot")))
    slots = draft()[0]["info"]["boot"]["slots"]
    check("B1 how many of the 72 places it takes", "%d / 72" % slots in says(page, "[data-feature=boot]") and page.evaluate("(() => { const b = [...document.querySelectorAll('progress')].find((e) => e.offsetParent); return [b.value, b.max]; })()") == [slots, 72], says(page, "[data-feature=boot]"))
    check("B1 it was only asked for once its tab was open", len(draft()[1]["films"]) == 1 and not posts)
    check("B1 the file", send_file(page, "boot", long) and origins()["boot"] == "file" and [p for p, _ in posts] == ["api/file?kind=boot", "api/screen"], str((origins(), posts)))
    until(page, lambda: "longue.gif" in says(page, ".player:visible") and page.locator(".player[aria-busy]").count() == 0)
    said = says(page, "[data-feature=boot]")
    check("B1 100 pictures: 71 of them, 72 places out of 72, and it is said", "72 / 72" in said and "71 images gardées sur 100" in says(page, ".player:visible") and "La durée totale est conservée" in says(page, ".player:visible"), says(page, ".player:visible"))
    page.click(".player:visible [aria-label='Mettre en pause']")
    page.click(".marks:visible button:nth-child(5)")
    ms = int(page.get_attribute(".marks:visible button:nth-child(5)", "data-ms"))
    at, moment = 0, None
    for data, stays in area.playback(draft()[1]["payload"][M.BOOT.start:]):
        if at <= ms:
            moment = data
        at += stays
    own = pictures.image(moment).getpixel((80, 48))
    big, small = (page.evaluate("(s) => { const c = document.querySelector(s); return [...c.getContext('2d').getImageData(80, 48, 1, 1).data.slice(0, 3)]; }", s) for s in (".inspector .tft canvas", ".key.display canvas"))
    check("B1 what is shown at a moment is what the bytes that are ready hold for it, large and small", near(big, own, 12) and big == small, str((big, small, own)))
    picture(page, "m03_boot_file")
    check("B1 1180 × 860: everything of this tab is in the window", max(room(page)) <= 0, str(room(page)))
    item = draft()[0]["item"]
    page.click("[data-feature=boot] label:has-text('Remplir')")
    check("B1 fitted another way: in the draft at once", until(page, lambda: draft()[0]["item"] != item and draft()[0]["files"]["boot"] == panel.feature_state("boot")["prepared"]["item"] and panel.feature_state("boot")["prepared"]["options"] == {"fill": True}))
    until(page, lambda: settled(page))
    send_file(page, "boot", waves)
    check("B1 another file: it takes the place of the last one", panel.feature_state("boot")["prepared"]["name"] == "vagues.gif" and "21 / 72" in says(page, "[data-feature=boot]"), says(page, "[data-feature=boot]"))
    nothing = os.path.join(work, "photo.png")
    with open(nothing, "wb") as f:
        f.write(b"nothing of the kind")
    item = draft()[0]["item"]
    page.set_input_files("[data-feature=boot] [data-do=file]", nothing)
    check("B1 a file that cannot be read: said there, the draft stays as it was", until(page, lambda: "ne peut pas être lu" in says(page, "[data-feature=boot] [role=alert]")) and draft()[0]["item"] == item and origins()["boot"] == "file", says(page, "[data-feature=boot]"))

    # ============================================================ everything in one write, with the clock (a keyboard that has one)
    kb = keyboard(clock=True)
    usb.plug(kb)
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=10000)
    panel.accept_risk("RISQUE", panel.status()["keyboard"]["key"])
    page.click("[data-tab=clock]")
    page.wait_for_selector("[aria-labelledby=clock-idle_s]:visible", timeout=10000)
    page.select_option("[aria-labelledby=clock-idle_s]", "120")
    until(page, lambda: draft()[1]["wanted"].get("clock", {}).get("idle_s") == 120 and settled(page))
    check("U1 the draft, once more", review(page))
    lines = {n: says(page, "[data-line=%s]" % n) for n in ("theme", "home", "boot", "clock")}
    check("U1 four lines, each with whose it is", "Studio · menus et icônes" in lines["theme"] and "rouge.png · ton fichier" in lines["home"] and "vagues.gif · ton fichier" in lines["boot"] and "21 / 72 emplacements" in lines["boot"] and "Après 2 min" in lines["clock"], str(lines))
    check("U1 each with the picture of what will be there", until(page, lambda: page.evaluate("[...document.querySelectorAll('[data-line] .thumb:not([hidden]) img')].filter((i) => i.naturalWidth > 0).length") == 4)
          and near(dot_of(page, "[data-line=home] img", 80, 30), RED))
    check("U1 no warning about the menus, no lock, no question", page.is_hidden("[data-role=unknown]") and says(page, "[data-do=go]") == "Envoyer l’écran" and page.locator("dialog").count() == 0)
    picture(page, "m04_review")
    seen = draft()[0]["item"]
    page.click("[data-swap=home]")
    check("U1 back to the theme's picture, from there: one click, and it is looked at again", until(page, lambda: draft()[0]["item"] != seen and page.get_attribute("[data-do=go]", "aria-disabled") == "false") and origins()["home"] == "theme"
          and "Image du thème" in says(page, "[data-line=home]") and "Remettre rouge.png" in says(page, "[data-swap=home]") and panel.status()["pending"] == ["theme", "boot", "clock"], str(panel.status()["pending"]))
    check("U1 with the picture of the theme", until(page, lambda: not near(dot_of(page, "[data-line=home] img", 80, 30), RED, 30)))
    page.click("[data-swap=home]")
    check("U1 and his again", until(page, lambda: origins()["home"] == "file" and page.get_attribute("[data-do=go]", "aria-disabled") == "false") and "rouge.png · ton fichier" in says(page, "[data-line=home]"))
    check("U1 until now, nothing was written", not writes(0) and not [p for p, _ in posts if p == "api/job"])

    ready, item = draft()
    kb.refuses, before = True, len(kb.sent)
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=failed]", timeout=30000)
    s = panel.status()["features"]
    check("U2 the end is not confirmed: what the keyboard cannot tell by itself failed together; its clock, it can tell", {n: (s[n]["status"], s[n]["pending"]) for n in ("theme", "home", "boot")} == {n: ("failed", True) for n in ("theme", "home", "boot")}
          and (s["clock"]["status"], s["clock"]["pending"]) in (("failed", True), ("saved", False)), str({n: s[n]["status"] for n in s}))
    until(page, lambda: "Échec" in says(page, ".strip"))
    said = says(page, ".strip")
    check("U2 it is one failure, said once", said.count("Échec") == 1 and said.count("n’a pas été confirmée") == 1 and page.locator(".strip .parts span").count() == 1, said)
    picture(page, "m05_failed")
    kb.refuses = False
    page.click("[data-do=leave]")
    until(page, lambda: page.is_visible("[data-do=go]") and page.get_attribute("[data-do=go]", "aria-disabled") == "false")
    before, posts[:] = len(kb.sent), []
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    pages = len(item["payload"]) // 4096
    check("U3 sent again: one click, one write of the screen", [p for p, _ in posts] == ["api/job"] and writes(before) == ["04 38 x%d" % pages], str((posts, writes(before))))
    c = resource.Clock(bytes(kb.flash[M.CLOCK.start:M.CLOCK.end]))
    check("U3 on the keyboard: the theme, his picture, his animation and the clock", bytes(kb.flash[:len(item["payload"])]) == draft()[1]["payload"] and kb.flash[M.HOME.start:M.HOME.end] == panel.items[ready["files"]["home"]]["layer"]
          and c.idle_s == 120 and not kb.faults, str(kb.faults))
    page.click("[data-do=leave]")
    check("U3 everything is over at once: no dot anywhere, no strip, nothing pending", until(page, lambda: page.is_hidden(".strip")) and dots(page) == 0 and panel.status()["pending"] == []
          and {panel.status()["features"][n]["status"] for n in ("theme", "home", "boot", "clock")} == {"saved"}, str(panel.status()["pending"]))
    page.wait_for_timeout(1500)
    check("U3 and it stays so", dots(page) == 0 and panel.status()["pending"] == [])
    page.click("[data-tab=home]")
    check("U3 the tab says what the keyboard has now", "d’après le dernier envoi : rouge.png" in says(page, "[data-feature=home]") and choice(page, "home")[1] == "kept", says(page, "[data-feature=home]"))
    picture(page, "m06_after")

    # the clock was set from another PC meanwhile: what the keyboard says of it is what goes with the next theme, and nothing is
    # prepared again while the keyboard restarts, before it can say it once more
    art = resource.with_options(resource.Clock(bytes(kb.flash[M.CLOCK.start:M.CLOCK.end])).b, idle_s=30, off_s=600, night_on=20, night_off=6)
    kb.flash[M.CLOCK.start:M.CLOCK.start + len(art)] = art
    usb.plug()
    until(page, lambda: "débranché" in says(page, ".link-state"))
    usb.plug(kb)
    until(page, lambda: panel.board.live("clock") and panel.board.wanted("clock")["idle_s"] == 30 and page.locator("#sub-clock:visible").count() == 1)
    page.evaluate("location.hash = '#editor/screen/theme/local'")
    page.click("[data-theme=sakura]")
    until(page, lambda: (draft()[0] or {}).get("theme") == "sakura" and draft()[1]["wanted"]["clock"]["idle_s"] == 30 and settled(page))
    review(page)
    posts.clear()
    kb.page_s = .004                                       # long enough for the page to look several times meanwhile
    page.click("[data-do=go]")
    until(page, lambda: panel.job.snapshot()["state"] == "done" and panel.job.snapshot()["name"] == "Sakura")
    kb.page_s = 0
    until(page, lambda: page.is_hidden(".strip"))
    page.wait_for_timeout(2500)
    check("U4 a clock set from another PC goes on as it is; one write, nothing prepared meanwhile, nothing waits", [p for p, _ in posts] == ["api/job"] and resource.Clock(bytes(kb.flash[M.CLOCK.start:M.CLOCK.end])).idle_s == 30
          and panel.status()["pending"] == [], str((posts, panel.status()["pending"])))
    page.click("[data-do=leave]")
    page.evaluate("location.hash = '#editor/screen/home'")

    # ============================================================ a file alone, over the theme the keyboard has
    send_file(page, "home", blue)
    check("K1 no theme chosen: the one of the keyboard is written again, it is not said to be a change", origins() == {"theme": "kept", "home": "file", "clock": None, "boot": None} and says(page, ".strip strong") == "1 modification en attente", str(origins()))
    review(page)
    check("K1 the draft says so, without the warning", "Sakura · déjà sur le clavier" in says(page, "[data-line=theme]") and page.is_hidden("[data-role=unknown]") and "bleu.png · ton fichier" in says(page, "[data-line=home]"), says(page, ".lines"))
    page.click("[data-swap=home]")
    check("K1 the current one after all: nothing is left in the draft, the keyboard is back", until(page, lambda: page.is_visible(".case")) and draft()[0] is None and until(page, lambda: page.is_hidden(".strip")) and dots(page) == 0)
    page.click("[data-tab=home]")
    take(page, "home", "file")
    check("K1 the file is still there", origins()["home"] == "file" and "bleu.png" in says(page, "[data-feature=home]"))
    page.click("[data-feature=home] [data-do=drop]")
    check("K1 thrown away: asked first", page.is_visible("dialog[open]"))
    page.click("dialog[open] [data-do=no]")
    check("K1 no: it stays", origins()["home"] == "file")
    page.click("[data-feature=home] [data-do=drop]")
    page.click("dialog[open] [data-do=yes]")
    check("K1 yes: out of the draft, and forgotten", until(page, lambda: draft()[0] is None and panel.feature_state("home")["prepared"] is None) and until(page, lambda: page.is_hidden(".strip")) and choice(page, "home")[1] == "kept")

    # ============================================================ both interfaces open, and a keyboard that changes
    old = browser.new_page(viewport={"width": 1180, "height": 860}, locale="fr-FR")
    old.goto("http://127.0.0.1:%d/" % server.port)
    old.wait_for_selector("nav button[data-tab=home]", timeout=20000)
    old.click("nav button[data-tab=home]")
    old.set_input_files("#tab-home input[type=file]", blue)
    check("O1 a file chosen in the older interface: its dot is there", until(page, lambda: page.is_visible("#sub-home .dot")) and says(page, ".strip strong") == "1 modification en attente")
    page.click("[data-tab=home]")
    check("O1 the tab shows it, the draft can be made of it", until(page, lambda: "bleu.png" in says(page, "[data-feature=home]")) and review(page) and origins()["home"] == "file" and "bleu.png · ton fichier" in says(page, "[data-line=home]"))
    old.close()
    other = keyboard(version=0x0120)
    usb.plug(other)
    check("O2 another keyboard: what this draft kept was the last one's; it has to be looked at again", until(page, lambda: says(page, "[data-do=go]") == "Vérifier à nouveau") and draft()[0]["device"] == "0DB0:EA47:0117", says(page, "[data-do=go]"))
    page.click("[data-do=go]")
    check("O2 then it is made for this one", until(page, lambda: says(page, "[data-do=go]") == "Envoyer l’écran") and draft()[0]["device"] == "0DB0:EA47:0120", str(draft()[0]["device"]))
    # that one has no clock: once it has a theme, an animation goes alone, over the place where a clock could be
    kb = other
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=done]:visible", timeout=30000)
    page.click("[data-do=leave]")
    page.evaluate("location.hash = '#editor/screen/theme/local'")
    page.click("[data-theme=neon]")
    until(page, lambda: (origins() or {}).get("theme") == "theme" and settled(page))
    review(page)
    page.click("[data-do=go]")
    until(page, lambda: panel.job.snapshot()["state"] == "done" and panel.status()["pending"] == [])
    page.click("[data-do=leave]")
    page.evaluate("location.hash = '#editor/screen/boot'")
    send_file(page, "boot", waves)
    before = len(kb.sent)
    check("O3 a firmware without a clock, its theme known: his animation alone can be sent, looked at once", review(page) and says(page, "[data-do=go]") == "Envoyer l’écran" and origins() == {"theme": "kept", "home": "kept", "clock": "backup", "boot": "file"}
          and "Néon · déjà sur le clavier" in says(page, "[data-line=theme]") and page.locator("[data-line=clock]:visible").count() == 0, str((says(page, "[data-do=go]"), origins())))
    page.wait_for_timeout(1200)
    check("O3 and nothing asks for another look", says(page, "[data-do=go]") == "Envoyer l’écran", says(page, "[data-do=go]"))
    page.click("[data-do=go]")
    check("O3 sent", until(page, lambda: panel.status()["pending"] == [] and panel.job.snapshot()["state"] == "done") and [w[:5] for w in writes(before)] == ["04 38"], str(writes(before)))
    page.close()

    # ============================================================ every width, both languages
    for n in ("theme", "home", "boot", "clock"):
        panel.draft(n, None)
    kb = keyboard(clock=True)
    usb.plug(kb)
    for _ in range(100):
        if panel.state.data.get("keyboard") == "0DB0:EA47:0117" and panel.board.live("clock"):
            break
        time.sleep(0.05)
    for k in fake.core.store.OWN + ("keyboards",):
        panel.state.data.pop(k, None)                      # nothing known: the longest draft there is
    for width, lang in ((1180, "en-GB"), (1120, "fr-FR"), (1119, "fr-FR"), (840, "en-GB"), (839, "fr-FR"), (500, "fr-FR")):
        page = opened("#editor/screen/home", width, 860, lang)
        page.wait_for_selector("[data-feature=home] [data-do=file]", state="attached", timeout=10000)
        until(page, lambda: page.locator("[data-tab=clock]").count() == 1)
        send_file(page, "home", red)
        fits = """() => { const seen = (e) => e.offsetParent, w = innerWidth; const out = (e) => { const b = e.getBoundingClientRect(); return b.width > 0 && (b.left < -1 || b.right > w + 1); };
            return [document.documentElement.scrollWidth <= w, [...document.querySelectorAll('main button, main label, main .card, main img')].filter((e) => seen(e) && !e.closest('.inspector, .case') && out(e)).length]; }"""
        if page.locator(".opener:visible").count():
            page.click(".opener:visible")
            page.wait_for_timeout(300)
        page.click("[data-feature=home] label:has([data-do=zones])")
        ok = page.evaluate(fits)
        check("W %d px, %s: the picture, its marks at their place, nothing sticks out" % (width, lang[:2]), ok == [True, 0] and marks(page) == [[float(v) for v in z] for z in want] and room(page)[1] <= 0 and page.is_visible("[data-feature=home] [data-do=choose]"), str((ok, marks(page), room(page))))
        picture(page, "w_%d_home" % width)
        page.click("[data-tab=boot]")
        send_file(page, "boot", long)
        until(page, lambda: page.locator(".player[aria-busy]").count() == 0 and page.locator(".marks canvas").count() == 8)
        page.wait_for_timeout(200)
        ok = page.evaluate(fits)
        check("W %d px: the boot animation too, 72 places out of 72" % width, ok == [True, 0] and "72 / 72" in says(page, "[data-feature=boot]") and room(page)[1] <= 0, str((ok, room(page))))
        picture(page, "w_%d_boot" % width)
        review(page)
        ok = page.evaluate(fits)
        check("W %d px: the draft with the warning and both files" % width, ok == [True, 0] and page.is_visible("[data-role=unknown]") and page.is_visible("[data-swap=home]") and page.is_visible("[data-swap=boot]")
              and page.evaluate("[...document.querySelectorAll('.part')].every((e) => e.scrollWidth <= e.clientWidth)"), str(ok))
        picture(page, "w_%d_review" % width)
        page.close()
        for n in ("home", "boot"):
            panel.draft(n, None)

    check("Z no error in the browser", not errors, " | ".join(errors[:4]))
    browser.close()

check("Z nothing the keyboards did not expect", not kb.faults and not other.faults, str((kb.faults[:4], other.faults[:4])))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
