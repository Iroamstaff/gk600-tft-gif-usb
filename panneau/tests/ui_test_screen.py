#!/usr/bin/env python3
"""
ui_test_screen.py - the interface of step 4 (/?ui=4) in a real browser (headless Chrome, Playwright), third part: the
draft of the screen checked before it is sent, the words typed before a keyboard or a write nobody tried (RISQUE,
REMPLACER), and the long writes followed step by step to their real end. The names A05, A06... are those of the design
specification. What is looked at each time: what the user sees, what the page asked the panel, and what the keyboard
received. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_screen.py <out dir> [chrome]
"""

import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600.features.clock import resource  # noqa: E402
from gk600.hw import memmap  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
work = tempfile.mkdtemp(prefix="gk600_screen_")
errors, results, posts = [], [], []
CLOCK = memmap.REGIONS["clock"].start


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """stops: page numbers where a write waits for go(). refuses: "GIF" or "screen", whose end it does not confirm."""
    refuses = None

    def __init__(self, *args, **more):
        self.stops, self._go, self.held = [], threading.Event(), False
        super().__init__(*args, **more)

    def write_page(self, page):
        if self.job and self.job.get("pages") in self.stops:       # so many pages left
            self.stops.remove(self.job["pages"])
            self.held = True
            self._go.wait(30)
            self._go.clear()
            self.held = False
        super().write_page(page)

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] in ("GIF", "screen"):
            if "end" in self.stops:
                self.stops.remove("end")
                self.held = True
                self._go.wait(30)
                self._go.clear()
                self.held = False
            if self.job["what"] == self.refuses:
                self.job = self.opened = None
                return False
        return super()._op_02(p, n, r)

    def go(self):
        self._go.set()


def keyboard(installed=False, **more):
    kb = Keyboard(**more)
    if kb.clock_fw:
        kb.set_time(datetime.datetime.now())
        if installed:
            with open(th.find("studio").file("clock", "fr"), "rb") as f:
                art = f.read()
            kb.flash[CLOCK:CLOCK + len(art)] = art
    return kb


def opened(where="", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append((r.url.split("/", 3)[3], r.post_data)) if r.method == "POST" and "/api/bye" not in r.url else None)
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
    return re.sub(r"\s+", " ", page.inner_text(selector)).strip()


def picture(page, name, wait=250):
    page.wait_for_timeout(wait)
    page.screenshot(path=os.path.join(out, name + ".png"))


def asked(what):
    return [body for path, body in posts if path == what]


def choose(page, theme="studio"):
    """A theme, from the editor to the draft, ready to be looked at."""
    page.click("[data-place=editor]")                      # out of the draft or of a transfer, if one is open
    page.evaluate("location.hash = '#editor/screen/theme/local'")
    page.click("[data-theme=%s]" % theme)
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)


def review(page):
    page.click("[data-do=review]")
    until(page, lambda: page.get_attribute("[data-do=go]", "aria-disabled") == "false")


def go(page):
    return says(page, "[data-do=go]")


def why(page):
    return says(page, "#send-why") if page.locator("#send-why").count() else says(page, ".foot:visible .hint")


def job():
    return panel.job.snapshot() if panel.job else None


def on(page, step, state, timeout=30000):
    page.wait_for_selector("[data-step=%s][data-state=%s]" % (step, state), timeout=timeout)


def writes(since):
    return [s for s in kb.sent[since:] if s.startswith(("04 38", "04 72"))]


def by_hand():
    """The user has to switch the keyboard off and on: nothing does it for him, and the panel looks often."""
    usb.restarts = False


kb = keyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb, thread=True)
panel.session.wait = lambda task, s: task.wait(min(s, 0.05))
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ============================================================ the draft, checked and sent (boards 02, 29, 13, 15), MSI's V1.20
    page = opened()
    choose(page)
    before = len(kb.sent)
    review(page)
    check("R1 the draft: one line for each part, no clock on this keyboard", [e.get_attribute("data-line") for e in page.locator("[data-line]:visible").all()] == ["theme", "home", "boot"]
          and "1 redémarrage" in says(page, "main") and page.evaluate("document.activeElement.textContent") == "Brouillon d’écran")
    check("R1 what each one is", "Studio · menus et icônes" in says(page, "[data-line=theme]") and "Français" in says(page, "[data-line=theme]") and "Image du thème" in says(page, "[data-line=home]")
          and "Animation du thème" in says(page, "[data-line=boot]") and "/ 72 images" in says(page, "[data-line=boot]"), says(page, ".lines:visible"))
    check("R1 its pictures come from the bytes that are ready", until(page, lambda: page.evaluate("[...document.querySelectorAll('[data-line] .thumb:not([hidden]) img')].filter((i) => i.naturalWidth === 480).length") == 3))
    ready = panel.items[panel.feature_state("theme")["prepared"]["item"]]
    pages = len(ready["payload"]) // 4096
    check("R1 where it goes, how much, how long", "0DB0:EA47 / V1.20" in says(page, ".target") and "%d pages" % pages in says(page, ".target") and re.search(r"\d,\d min", says(page, ".target")), says(page, ".target"))
    check("A08 the GIF of the theme is not in it, and it says so", not page.is_checked(".with-gif input") and "Le GIF actuel reste en place" in says(page, ".with-gif") and ready["stream"] is None
          and page.is_hidden("text=GIF du thème >> visible=true") is False and "481 pages" not in says(page, ".target"))
    check("A12 a firmware that was tried: no word to type, the button sends", go(page) == "Envoyer l’écran" and not writes(before))
    picture(page, "s01_review")

    by_hand()
    kb.stops = [pages - 40, "end"]
    posts.clear()
    page.dblclick("[data-do=go]")
    on(page, "restart", "running")
    check("A22 a double click: asked once, with what was looked at and the keyboard it is for", len(asked("api/job")) == 1 and json.loads(asked("api/job")[0]) == {"kind": "theme", "id": ready["id"], "plug": panel.link.plug}, str(asked("api/job")))
    check("A08 the screen alone: three steps", [e.get_attribute("data-step") for e in page.locator(".steps li").all()] == ["restart", "check", "screen"] and says(page, "main h1:visible") == "Envoi de l’écran")
    check("R2 first, the cable: what to do is written in full", "Débranche le câble USB" in says(page, ".now") and "attends 10 secondes" in says(page, ".now") and page.is_visible("[data-do=cancel]"))
    check("R2 the focus is on the title of the new view", page.evaluate("document.activeElement.textContent") == "Envoi de l’écran")
    picture(page, "s02_restart")
    first = job()["id"]
    usb.plug()
    check("R2 the cable is out: the second instruction, and still the same transfer", until(page, lambda: "Rallume le même clavier" in says(page, ".now")) and job()["id"] == first and "USB débranché" in says(page, ".link-state"))
    check("R2 this absence is expected: no alarm about another keyboard", "Envoi en cours" in says(page, ".strip") and page.locator("dialog").count() == 0)
    kb.restart()
    usb.plug(kb)
    on(page, "screen", "running")
    until(page, lambda: kb.held)
    until(page, lambda: "40 / %d pages" % pages in says(page, ".now"))
    now = says(page, ".now")
    check("R3 the pages, counted as they are acknowledged", "Écriture de l’écran" in now and "40 / %d pages" % pages in now and page.evaluate("[document.querySelector('.now progress').value, document.querySelector('.now progress').max]") == [40, pages], now)
    check("A15 the pages are on their way: nothing can be cancelled any more, it is said", page.is_hidden("[data-do=cancel]") and "L’annulation est indisponible" in says(page, "main") and "%d %%" % (4000 // pages) in says(page, ".card.step"), says(page, ".card.step"))
    picture(page, "s03_pages")
    kb.go()
    until(page, lambda: kb.held and "Confirmation finale" in says(page, ".now"))
    now = says(page, "main")
    check("A14 every page acknowledged is not the end: it waits for the keyboard", "Confirmation finale" in now and "%d / %d pages" % (pages, pages) in now and page.locator("[data-step=screen][data-state=running]").count() == 1
          and "Transfert confirmé" not in now and "Écran envoyé" not in now and "En cours" in says(page, "[data-step=screen]"), now)
    picture(page, "s04_last")
    kb.go()
    on(page, "screen", "done")
    until(page, lambda: "Transfert confirmé par le clavier" in says(page, ".now"))
    check("A14 done, once the keyboard said so", "Écran envoyé" in says(page, "main h1:visible") and "Transfert confirmé par le clavier" in says(page, ".strip") and writes(before) == ["04 38 x%d" % pages], str(writes(before)))
    picture(page, "s05_done")
    check("R3 the strip goes away on its own, nothing is waiting", until(page, lambda: page.is_hidden(".strip")) and not panel.status()["pending"])
    page.click("[data-do=leave]")
    check("R3 back to the editor: the theme is the last one that was sent", page.is_visible(".case") and says(page, "[data-feature=theme] h2:visible") == "Studio" and "Dernier envoi connu" in says(page, "[data-feature=theme]")
          and page.get_attribute("[data-do=review]", "aria-disabled") == "true")

    # ============================================================ its GIF with it, and an end that does not come (boards 28, 10, 14)
    choose(page, "neon")
    review(page)
    without = panel.feature_state("theme")["prepared"]["item"]
    page.click(".with-gif .switch")
    check("A08 the switch: prepared again, looked at again", until(page, lambda: go(page) == "Envoyer le GIF et l’écran" and page.get_attribute("[data-do=go]", "aria-disabled") == "false")
          and panel.feature_state("theme")["prepared"]["item"] != without and "envoyé en premier" in says(page, ".with-gif") and re.search(r"GIF du thème \d+ pages", says(page, ".target")), says(page, ".target"))
    picture(page, "s06_with_gif")
    kb.refuses, before = "screen", len(kb.sent)
    page.click("[data-do=go]")
    on(page, "restart", "running")
    check("A08 with the GIF: four steps, the GIF first", [e.get_attribute("data-step") for e in page.locator(".steps li").all()] == ["gif", "restart", "check", "screen"] and page.get_attribute("[data-step=gif]", "data-state") == "done")
    check("A15 the GIF is already there: said, next to the button that cancels the rest", "Le GIF est déjà écrit" in says(page, ".foot:visible"))
    usb.plug()
    until(page, lambda: "Rallume le même clavier" in says(page, ".now"))
    kb.restart()
    usb.plug(kb)
    on(page, "screen", "failed")
    now = says(page, "main")
    check("A14 the end was refused after the last page: not a success, and what to look at", "Écriture non confirmée" in now and "Le GIF a bien été envoyé." in now and "Le clavier n’a pas confirmé la fin de l’écriture" in now
          and "Vérifie l’écran et les menus avant tout nouvel essai." in now and "Transfert confirmé" not in now, now)
    check("A14 the strip keeps it in sight, with what went through", until(page, lambda: "Échec" in says(page, ".strip") or "Envoi" in says(page, ".strip")) and "GIF déjà envoyé" in says(page, ".strip"), says(page, ".strip"))
    picture(page, "s07_failed")
    page.click("[data-place=settings]")
    check("A14 from another view, the strip leads back to what happened", "Voir le suivi" in says(page, ".strip"), says(page, ".strip"))
    page.click(".strip .btn")
    check("A14 with what to look at", "Vérifie l’écran et les menus" in says(page, ".now"))
    page.click("[data-do=log]")
    check("R4 the log, to read or to copy", until(page, lambda: "04 38" in says(page, "dialog .log")))
    page.click("dialog [data-do=no]")
    failed, count = job()["item"], len(asked("api/job"))
    page.wait_for_timeout(1500)
    check("A22 nothing starts again on its own", len(asked("api/job")) == count and job()["state"] == "error")
    kb.refuses = None
    page.click("[data-do=leave]")
    check("A14 the draft again: prepared without the GIF that went through", until(page, lambda: page.is_visible(".with-gif") and not page.is_checked(".with-gif input") and page.get_attribute("[data-do=go]", "aria-disabled") == "false")
          and go(page) == "Envoyer l’écran" and panel.feature_state("theme")["prepared"]["item"] != failed and panel.feature_state("theme")["prepared"]["options"]["gif"] is False, go(page))
    usb.restarts, before = True, len(kb.sent)
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    check("A14 sent again: the screen only", [w[:5] for w in writes(before)] == ["04 38"], str(writes(before)))
    page.click("[data-do=leave]")
    until(page, lambda: page.is_hidden(".strip"))
    usb.restarts = False

    # ============================================================ cancelled, or too late (A15)
    choose(page)
    review(page)
    before = len(kb.sent)
    page.click("[data-do=go]")
    on(page, "restart", "running")
    page.click("[data-do=cancel]")
    page.wait_for_selector("[data-step=restart][data-state=cancelled]", timeout=10000)
    check("A15 cancelled before anything was written: said, and nothing was", "Suite annulée" in says(page, "main h1:visible") and "Rien n’a été écrit" in says(page, ".now") and not writes(before) and panel.status()["pending"] == ["theme"], says(page, "main"))
    picture(page, "s08_cancelled")
    page.click("[data-do=leave]")
    check("A15 the draft is still there", until(page, lambda: page.is_visible("[data-line=theme]") and page.get_attribute("[data-do=go]", "aria-disabled") == "false"))
    kb.stops = [pages - 10]
    held = []

    def late(route):                                       # the pages leave while the question is on its way
        held.append(route)
    page.click("[data-do=go]")
    on(page, "restart", "running")
    page.route("**/api/job/cancel", late)
    page.click("[data-do=cancel]")
    until(page, lambda: held)
    check("A15 asked: it says it waits for the answer, not that it is cancelled", "Annulation demandée" in says(page, ".foot:visible") and "annulée" not in says(page, "main h1:visible"), says(page, ".foot:visible"))
    usb.plug()
    until(page, lambda: "Rallume" in says(page, ".now"))
    kb.restart()
    usb.plug(kb)
    until(page, lambda: kb.held)
    held[0].continue_()
    page.wait_for_timeout(900)
    check("A15 too late: it goes on, and nothing says otherwise", "Écriture de l’écran" in says(page, ".now") and "annulée" not in says(page, "main") and job()["state"] == "running", says(page, "main"))
    page.unroute("**/api/job/cancel")

    # ============================================================ meanwhile, elsewhere (A22)
    page.click("[data-place=settings]")
    check("A22 another view during a write: the strip leads back to it", "Envoi en cours" in says(page, ".strip") and "Voir le suivi" in says(page, ".strip"))
    page.click("[data-place=editor]")
    page.click("[data-tab=gif]")
    check("A22 nothing else can be sent", page.get_attribute(".foot:visible [data-do=send]", "aria-disabled") == "true")
    page.click(".strip .btn")
    check("A22 back to the same transfer", page.is_visible(".steps") and "10 / %d pages" % pages in says(page, ".now"))
    page.on("dialog", lambda d: d.accept())
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("A22 the page is loaded again in the middle: it finds the transfer, and starts nothing", until(page, lambda: page.is_visible(".steps") and "10 / %d pages" % pages in says(page, ".now")) and len(job()["steps"]) == 3)
    count = len(posts)
    page.route("**/api/status", lambda r: r.abort())
    check("A22 the panel does not answer: said, the last known state stays", until(page, lambda: "perdue" in says(page, ".strip")) and "10 / %d pages" % pages in says(page, ".now"), says(page, ".strip"))
    page.wait_for_timeout(1500)
    check("A22 and nothing is sent again", len(posts) == count, str(posts[count:]))
    page.unroute("**/api/status")
    kb.go()
    on(page, "screen", "done")
    check("A22 the panel is back: the transfer is followed to its end", until(page, lambda: "Transfert confirmé" in says(page, ".now")))
    page.click("[data-do=leave]")

    # a status that was on its way at the last click arrives after it: it knows nothing of what has begun
    choose(page, "grimoire")
    review(page)
    usb.restarts, older, slow = False, job()["id"], []

    def hold(route):
        if not slow:
            slow.append((route, route.fetch()))            # answered by the panel now, given to the page later
        else:
            route.continue_()
    page.route("**/api/status", hold)
    until(page, lambda: slow)
    page.click("[data-do=go]")
    until(page, lambda: page.is_visible(".steps"))
    page.evaluate("""() => { const title = [...document.querySelectorAll('main h1')].find((h) => h.offsetParent); window.titles = [title.textContent];
        new MutationObserver(() => window.titles.push(title.textContent)).observe(title, { childList: true, characterData: true, subtree: true }); }""")
    slow[0][0].fulfill(response=slow[0][1])
    page.wait_for_timeout(700)
    shown = page.evaluate("window.titles")
    check("A22 an answer older than the click: what is shown stays the transfer that has begun", set(shown) == {"Envoi de l’écran"} and job()["id"] != older, str(shown))
    page.unroute("**/api/status")
    on(page, "restart", "running")
    page.click("[data-do=cancel]")
    page.wait_for_selector("[data-do=leave]:visible", timeout=10000)
    page.click("[data-do=leave]")

    # the answer to the last click gets lost, although the panel had it
    choose(page, "sakura")
    review(page)
    usb.restarts, before, first = True, len(kb.sent), job()["id"]

    def lost(route):
        route.fetch()
        route.abort()
    page.route("**/api/job", lost)
    posts.clear()
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    check("A22 no answer to the click: the panel is asked where it stands, nothing is sent twice", job()["id"] != first and len(asked("api/job")) == 1 and [w[:5] for w in writes(before)] == ["04 38"], str(writes(before)))
    page.unroute("**/api/job")
    page.click("[data-do=leave]")
    page.close()

    # ============================================================ what a user who listens hears (A14)
    page = opened()
    page.evaluate("""() => { window.heard = []; new MutationObserver(() => window.heard.push(document.querySelector('[aria-live=polite].unseen').textContent)).observe(document.querySelector('[aria-live=polite].unseen'), { childList: true, characterData: true, subtree: true }); }""")
    choose(page, "terminal")
    review(page)
    usb.restarts, kb.stops = False, [300, 200, 100, "end"]
    page.click("[data-do=go]")
    on(page, "restart", "running")
    usb.plug()
    until(page, lambda: "Rallume le même clavier" in says(page, ".now"))
    kb.restart()
    usb.plug(kb)
    for left in (300, 200, 100, "end"):
        until(page, lambda: kb.held)
        until(page, lambda: ("/ %d pages" % job()["total"] in says(page, ".now") and str(job()["done"]) in says(page, ".now")))
        kb.go()
        until(page, lambda: not kb.held or left != "end")
        page.wait_for_timeout(200)
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    page.wait_for_timeout(300)
    heard = [h for h in page.evaluate("window.heard") if h]
    check("R5 each step and the end, once: not each page", 4 <= len(heard) <= 7 and "Transfert confirmé" in heard[-1] and sum("Écriture de l’écran" in h for h in heard) == 1 and len(set(heard)) == len(heard), str(heard))
    usb.restarts = True
    page.click("[data-do=leave]")

    # ============================================================ two files of the user (board 03, A06)
    own_home, own_boot = os.path.join(work, "mon_accueil.png"), os.path.join(work, "mon_demarrage.gif")
    Image.new("RGB", (160, 65), (20, 90, 160)).save(own_home)
    ims = [Image.new("RGB", (160, 96), (i * 9, 40, 90)) for i in range(20)]
    ims[0].save(own_boot, save_all=True, append_images=ims[1:], duration=50, loop=0)
    choose(page)
    for kind, path in (("home", own_home), ("boot", own_boot)):
        with open(path, "rb") as f:
            panel.add_file(kind, os.path.basename(path), f.read())
    until(page, lambda: page.is_visible("#sub-home .dot") and page.is_visible("#sub-boot .dot"))
    check("A06 two files chosen in the older interface: the editor already says so", "fichier personnel" in says(page, "#review-why"), says(page, "#review-why"))
    page.click("[data-tab=home]")
    check("A06 their tabs name them, and lead to the interface that can send them", "mon_accueil.png" in says(page, "[data-feature=home]") and page.is_visible("[data-feature=home] a[data-older]"))
    posts.clear()
    before = len(kb.sent)
    page.click("[data-do=review]")
    until(page, lambda: "Deux fichiers à vérifier" in says(page, ".target"))
    lines, side = says(page, ".lines:visible"), says(page, ".target")
    check("A06 the draft: what is not in it is named, on its line", "mon_accueil.png · fichier personnel" in lines and "mon_demarrage.gif · fichier personnel" in lines and lines.count("À résoudre") == 2 and page.locator("[data-line][data-wrong]").count() == 2, lines)
    check("A06 what can be done about it", "ne sont pas inclus dans le thème Studio" in side and "Réunir dans une copie locale" in side and "Choisir les médias du thème" in side, side)
    check("A06 putting them together comes later: the button is locked, and says why", page.get_attribute("[data-do=merge]", "aria-disabled") == "true" and "prochain lot" in says(page, "#merge-why") and page.get_attribute("[data-do=merge]", "aria-describedby") == "merge-why")
    page.click("[data-do=merge]", force=True)
    page.click("[data-do=go]", force=True)
    page.wait_for_timeout(400)
    check("A06 nothing leaves, whatever is clicked", page.get_attribute("[data-do=go]", "aria-disabled") == "true" and not posts and not writes(before) and "Aucun fichier n’a été envoyé" in why(page), str(posts))
    picture(page, "s09_conflict")
    page.click("[data-do=source]")
    page.wait_for_selector("dialog[open]")
    check("A06 the media of the theme instead: asked first, with the names", "mon_accueil.png" in says(page, "dialog[open]") and "Les originaux restent sur ton PC" in says(page, "dialog[open]"), says(page, "dialog[open]"))
    page.click("dialog[open] [data-do=no]")
    check("A06 no: both are still there", set(panel.status()["pending"]) == {"theme", "home", "boot"})
    page.click("[data-do=source]")
    page.click("dialog[open] [data-do=yes]")
    check("A06 yes: out of the draft, which can be sent", until(page, lambda: page.get_attribute("[data-do=go]", "aria-disabled") == "false") and panel.status()["pending"] == ["theme"] and go(page) == "Envoyer l’écran" and "Image du thème" in says(page, "[data-line=home]"))
    page.click("[data-line=boot]")
    check("R6 a line leads to its tab, the way back is there", page.get_attribute("#sub-boot", "aria-selected") == "true")
    page.click("[data-do=review]")
    until(page, lambda: page.get_attribute("[data-do=go]", "aria-disabled") == "false")
    until(page, lambda: page.is_visible("[data-line=home] img"))
    posts.clear()
    before = page.get_attribute("[data-line=home] img", "src")
    panel.prepare_theme("neon", "fr", boot=False, with_gif=False)          # in the older interface, for instance
    check("A13 something else was prepared meanwhile: what was looked at does not count any more", until(page, lambda: go(page) == "Vérifier à nouveau") and "Le brouillon a changé" in why(page), why(page))
    page.click("[data-do=go]")
    check("A13 that click only looks again", until(page, lambda: go(page) == "Envoyer l’écran") and "Néon" in says(page, "[data-line=theme]") and "Démarrage conservé" in says(page, "[data-line=boot]") and not posts, str(posts))
    check("A13 with the pictures of what is there now", until(page, lambda: page.get_attribute("[data-line=home] img", "src") != before) and page.is_hidden("[data-line=boot] .thumb"))
    panel.draft("theme", None)
    check("A13 dropped from elsewhere: there is no draft to look at any more", until(page, lambda: page.is_visible(".case")) and until(page, lambda: page.is_hidden(".strip")))
    page.close()

    # the user's own home picture, already on the keyboard
    usb.restarts = True
    got = panel.add_file("home", "mon_accueil.png", open(own_home, "rb").read())
    panel.start_job("home", got["id"])
    for _ in range(200):
        if not panel.job.active:
            break
        time.sleep(0.1)
    page = opened()
    choose(page)
    check("R7 a personal home picture is on the keyboard: it can be kept, it is named", "Garder mon accueil" in says(page, "[data-feature=theme]") and "mon_accueil.png" in says(page, "[data-feature=theme]"))
    page.click("[data-feature=theme] label:has-text('Garder mon accueil')")
    until(page, lambda: (panel.feature_state("theme")["prepared"] or {"options": {}})["options"].get("keep_home"))
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    review(page)
    until(page, lambda: page.evaluate("document.querySelector('[data-line=home] img').naturalWidth") > 0)
    middle = page.evaluate("""() => { const i = document.querySelector('[data-line=home] img'), c = document.createElement('canvas'); c.width = i.naturalWidth; c.height = i.naturalHeight;
        const x = c.getContext('2d'); x.drawImage(i, 0, 0); return [...x.getImageData(60, 90, 1, 1).data.slice(0, 3)]; }""")
    check("R7 the draft says which one it is, and shows it", "mon_accueil.png" in says(page, "[data-line=home]") and max(abs(a - b) for a, b in zip(middle, (20, 90, 160))) < 9, str((says(page, "[data-line=home]"), middle)))
    page.close()

    # ============================================================ the clock of the theme: quick changes, one write (A05)
    panel.draft("theme", None)
    kb = keyboard(clock=True, installed=True)
    usb.plug(kb)
    page = opened()
    until(page, lambda: page.is_visible("[data-tab=clock]"))
    choose(page)
    page.click("[data-tab=clock]")
    page.wait_for_selector("[aria-labelledby=clock-idle_s]", timeout=10000)
    page.select_option("[aria-labelledby=clock-idle_s]", "120")
    page.select_option("[aria-labelledby=clock-night]", "21-7")
    page.click("[data-do=review]")
    check("A05 two quick settings, then the draft: it waits for the last ones", until(page, lambda: "Après 2 min" in says(page, "[data-line=clock]") and "21 h → 7 h" in says(page, "[data-line=clock]")
          and page.get_attribute("[data-do=go]", "aria-disabled") == "false"), says(page, "[data-line=clock]"))
    item = panel.items[panel.feature_state("theme")["prepared"]["item"]]
    check("A05 and what is ready has them", (item["wanted"]["clock"]["idle_s"], item["wanted"]["clock"]["night_on"]) == (120, 21) and panel.feature_state("clock")["theme"]["item"] == item["id"], str(item["wanted"]))
    check("A12 V1.17, the project's own firmware: not tried for everybody, a warning before the button that sends", go(page) == "Lire l’avertissement" and "n’a pas été validé" in why(page))
    picture(page, "s10_review_locked")

    # ============================================================ RISQUE (boards 08 and 27)
    posts.clear()
    before = len(kb.sent)
    page.click("[data-do=go]")
    page.wait_for_selector("dialog.risk[open]")
    said = says(page, "dialog.risk")
    check("A12 the warning: which keyboard, which write, what goes with it", "Firmware non validé" in said and "FORGE GK600 TKL" in said and "0DB0:EA47 / V1.17" in said and "Thème, accueil, démarrage et horloge de veille. GIF conservé." in said, said)
    check("A12 an empty field that has the focus, nothing kept or filled in by the browser", page.evaluate("document.activeElement.matches('dialog .field')") and page.input_value("dialog .field") == ""
          and page.get_attribute("dialog .field", "autocomplete") == "off" and "Tape RISQUE pour déverrouiller." in said and page.get_attribute("[data-do=unlock]", "aria-disabled") == "true")
    check("A12 a dialog a screen reader can present", page.evaluate("(() => { const d = document.querySelector('dialog.risk'), t = (a) => document.getElementById(d.getAttribute(a)).textContent; return [t('aria-labelledby'), t('aria-describedby').length > 40, document.querySelector('label[for=\"' + document.querySelector('dialog .field').id + '\"]') !== null]; })()")
          == ["Firmware non validé", True, True])
    picture(page, "s11_risk")
    page.keyboard.type("envoyer")
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    check("A12 another word: the button stays locked, Enter does nothing", page.get_attribute("[data-do=unlock]", "aria-disabled") == "true" and not posts)
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    check("A12 Escape: closed, nothing was asked, the focus is back on the button", page.locator("dialog").count() == 0 and not posts and page.evaluate("document.activeElement.dataset.do") == "go")
    page.click("[data-do=go]")
    page.keyboard.type("remplacer")
    check("A12 the word of another warning is not enough", page.get_attribute("[data-do=unlock]", "aria-disabled") == "true")
    page.fill("dialog .field", " risque ")
    check("A12 the word: the button opens, nothing happens on its own", page.get_attribute("[data-do=unlock]", "aria-disabled") == "false" and not posts)
    page.route("**/api/risk", lambda r: r.fulfill(status=409, content_type="application/json", body='{"ok": false, "error": "risk_word", "detail": ""}'))
    page.click("[data-do=unlock]")
    check("A12 refused by the panel: the warning stays, says so, and the field is empty", until(page, lambda: "Le mot ne correspond pas" in says(page, "dialog.risk")) and page.input_value("dialog .field") == "" and page.get_attribute("[data-do=unlock]", "aria-disabled") == "true")
    page.unroute("**/api/risk")
    page.route("**/api/risk", lambda r: r.fulfill(status=409, content_type="application/json", body='{"ok": false, "error": "risk_changed", "detail": ""}'))
    page.fill("dialog .field", "RISQUE")
    page.click("[data-do=unlock]")
    check("A13 the panel says it is another keyboard: the warning closes, nothing is unlocked", until(page, lambda: page.locator("dialog").count() == 0) and go(page) == "Lire l’avertissement")
    page.unroute("**/api/risk")
    posts.clear()
    page.click("[data-do=go]")
    page.keyboard.type("RISQUE")
    page.keyboard.press("Enter")
    check("A12 accepted: the lock is lifted, and that is all", until(page, lambda: go(page) == "Envoyer l’écran") and [p for p, _ in posts] == ["api/risk"] and json.loads(posts[0][1])["key"] == panel.status()["keyboard"]["key"]
          and not writes(before) and (job() or {}).get("state") != "running", str(posts))
    check("A12 it is written that the permission is active, and it can be taken back", "Autorisation active" in why(page) and page.is_visible("[data-do=relock]:visible"))
    picture(page, "s12_unlocked")
    page.click("[data-do=relock]:visible")
    check("A12 taken back: the warning again", until(page, lambda: go(page) == "Lire l’avertissement") and panel.status()["features"]["theme"]["locked"] == "risk")
    page.click("[data-do=go]")
    page.keyboard.type("risque")
    page.click("[data-do=unlock]")
    until(page, lambda: go(page) == "Envoyer l’écran")
    check("A12 the word is written nowhere", not [ln for ln in panel.lines if "risque" in ln.lower()] and page.evaluate("JSON.stringify(localStorage).toLowerCase().includes('risque')") is False)

    # ============================================================ another keyboard, or the same one plugged in again (A13)
    seen, plug = panel.feature_state("theme")["prepared"]["item"], panel.link.plug
    usb.plug()
    until(page, lambda: "Branche un clavier" in why(page))
    check("A13 the keyboard is gone: nothing can be sent", page.get_attribute("[data-do=go]", "aria-disabled") == "true")
    usb.plug(kb)
    check("A13 it is back, or another one is: what was checked does not count any more", until(page, lambda: go(page) == "Vérifier à nouveau") and "Le clavier a changé" in why(page) and panel.link.plug != plug, go(page))
    posts.clear()
    page.click("[data-do=go]")
    check("A13 that click sends nothing: it only checks again", until(page, lambda: go(page) == "Envoyer l’écran") and not asked("api/job"), str(posts))
    # swapped at the last moment: the page does not know yet
    unanswered = []
    page.route("**/api/status", lambda r: unanswered.append(r))
    until(page, lambda: unanswered)
    known = panel.link.plug
    usb.plug()
    until(page, lambda: panel.link.keyboard is None)
    usb.plug(kb)
    until(page, lambda: panel.link.keyboard is not None and panel.link.plug != known)
    before = len(kb.sent)
    page.click("[data-do=go]")
    check("A13 swapped just before the last click: the panel refuses, nothing is written", until(page, lambda: len(asked("api/job")) == 1) and (page.wait_for_timeout(400) or True) and json.loads(asked("api/job")[0])["plug"] == known and not writes(before)
          and not (job() or {}).get("state") == "running")
    unanswered[0].abort()
    page.unroute("**/api/status")
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    until(page, lambda: page.get_attribute("[data-do=review]", "aria-disabled") == "false")
    review(page)
    check("A13 the permission is about the model and the firmware: still there", go(page) == "Envoyer l’écran")
    before, posts[:] = len(kb.sent), []
    page.click("[data-do=go]")
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    c = resource.Clock(bytes(kb.flash[CLOCK:CLOCK + memmap.REGIONS["clock"].size]))
    check("A05 one write of the screen in all, with the settings that were shown", [w[:5] for w in writes(before)] == ["04 38"] and (c.idle_s, c.night_on, c.night_off) == (120, 21, 7) and not kb.faults, str((writes(before), c.idle_s, kb.faults)))
    page.click("[data-do=leave]")

    # the clock left out: the write takes it off the keyboard
    choose(page)
    page.click("[data-tab=clock]")
    page.click("[data-feature=clock] .switch >> nth=0")
    page.wait_for_timeout(300)
    page.click("[data-do=review]")
    check("R8 the clock left out although the keyboard has one: the draft warns", until(page, lambda: "Sera retirée du clavier" in says(page, "[data-line=clock]")) and page.is_visible("[data-line=clock] .icon >> nth=1"), says(page, "[data-line=clock]"))
    page.close()

    # ============================================================ REMPLACER (board 09)
    panel.draft("theme", None)
    panel.draft("clock", None)
    kb = keyboard(vid=0x05AC, pid=0x024F, version=0x0108)
    usb.plug(kb)
    page = opened()
    choose(page)
    review(page)
    check("A12 a Womier SK80: its own pictures would be lost, it is said", go(page) == "Lire l’avertissement" and "définitivement" in why(page), why(page))
    page.click("[data-do=go]")
    said = says(page, "dialog.risk")
    check("A12 another warning, another word", "Remplacer les visuels d’origine ?" in said and "Aucune sauvegarde publique" in said and "Tape REMPLACER" in said and "SK80" in said and "05AC:024F" in said, said)
    picture(page, "s13_replace")
    page.keyboard.type("risque")
    check("A12 RISQUE is not enough there", page.get_attribute("[data-do=unlock]", "aria-disabled") == "true")
    # the keyboard is swapped while the warning is open
    posts.clear()
    other = keyboard(version=0x0120)
    usb.plug(other)
    check("A13 the warning was about another keyboard: it closes, nothing was asked", until(page, lambda: page.locator("dialog").count() == 0) and not asked("api/risk"))
    check("A13 the draft has to be checked again, for the keyboard that is there now", until(page, lambda: "Le clavier a changé" in why(page) and "V1.20" in says(page, ".target")), why(page))
    page.close()

    # ============================================================ a keyboard nobody tried (RISQUE for everything, then REMPLACER)
    panel.draft("theme", None)
    kb = keyboard(vid=0x1234, pid=0x5678, version=0x0101)
    usb.plug(kb)
    page = opened()
    check("A12 an unknown keyboard: the strip says it is locked, and leads to the warning", until(page, lambda: "Appareil non validé" in says(page, ".strip")) and "Lire l’avertissement" in says(page, ".strip"), says(page, ".strip"))
    check("A12 nothing was sent to it", not kb.sent, str(kb.sent))
    page.click("[data-tab=gif]")
    check("A12 the GIF is behind the same warning", says(page, ".foot:visible [data-do=send]") == "Lire l’avertissement")
    page.click(".strip .btn")
    said = says(page, "dialog.risk")
    check("A12 the general warning, and what it does not cover", "Accès au clavier" in said.replace("ACCÈS AU CLAVIER", "Accès au clavier") and "L’écriture de son écran gardera son propre avertissement" in said and "Tape RISQUE" in said, said)
    page.keyboard.type("risque")
    page.keyboard.press("Enter")
    check("A12 accepted: the keyboard can be used", until(page, lambda: page.is_hidden(".strip")) and until(page, lambda: says(page, ".foot:visible [data-do=send]") == "Envoyer le GIF"))
    choose(page)
    review(page)
    page.click("[data-do=go]")
    check("A12 its screen keeps its own: REMPLACER", "Tape REMPLACER" in says(page, "dialog.risk"))
    page.keyboard.type("replace")
    check("A12 in the language of the page", page.get_attribute("[data-do=unlock]", "aria-disabled") == "true")
    page.fill("dialog .field", "remplacer")
    page.click("[data-do=unlock]")
    check("A12 accepted: the last button, for another click", until(page, lambda: go(page) == "Envoyer l’écran") and not writes(0))
    page.click("[data-place=settings]")
    page.click("[data-tab=maintenance]")
    check("A12 the locks can also be put back from the settings", page.is_visible("[data-do=relock]:visible"))
    page.click("[data-do=relock]:visible")
    check("A12 put back: locked again", until(page, lambda: "Appareil non validé" in says(page, ".strip")))
    page.close()

    # ============================================================ no word helps there
    panel.draft("theme", None)
    usb.plug()                                             # nothing, or a keyboard of the same family with other commands: USB does not list it
    page = opened()
    choose(page)
    posts.clear()
    page.click("[data-do=review]")
    check("A12 no keyboard this panel can drive: the draft can be looked at, nothing to accept, nothing to send", until(page, lambda: "Branche un clavier compatible" in why(page)) and page.get_attribute("[data-do=go]", "aria-disabled") == "true"
          and "USB débranché" in says(page, ".target") and "Lire l’avertissement" not in says(page, "main"), why(page))
    page.click("[data-do=go]", force=True)
    page.wait_for_timeout(200)
    check("A12 and nothing was asked", page.locator("dialog").count() == 0 and not posts, str(posts))
    page.close()

    # ============================================================ smaller windows, and English
    panel.draft("theme", None)
    kb = keyboard(clock=True, installed=True)
    usb.plug(kb)
    usb.restarts = False
    for width, lang in ((1180, "en-GB"), (1120, "fr-FR"), (1119, "fr-FR"), (840, "en-GB"), (839, "fr-FR"), (500, "fr-FR")):
        page = opened(width=width, locale=lang)
        until(page, lambda: page.locator("[data-tab=clock]").count() == 1)
        choose(page)
        review(page)
        until(page, lambda: page.locator("[data-line]").count() == 4)
        fits = "(s) => { const b = document.querySelector(s).getBoundingClientRect(); return b.width > 0 && b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight; }"
        check("W %d px, %s: the draft and its button are in the window" % (width, lang[:2]), page.evaluate("document.documentElement.scrollWidth") <= width and page.evaluate(fits, "[data-do=go]"))
        picture(page, "w_%d_review" % width)
        page.click("[data-do=go]")
        page.wait_for_selector("dialog.risk[open]")
        check("W %d px: the warning is whole" % width, page.evaluate(fits, "dialog.risk") and page.evaluate("(() => { const d = document.querySelector('dialog.risk'); return d.scrollWidth <= d.clientWidth; })()"))
        picture(page, "w_%d_risk" % width)
        page.keyboard.type("risk" if lang == "en-GB" else "risque")
        page.keyboard.press("Enter")
        until(page, lambda: go(page) in ("Send screen", "Envoyer l’écran"))
        page.click("[data-do=go]")
        on(page, "restart", "running")
        page.wait_for_timeout(200)
        check("W %d px: the transfer and its button too" % width, page.evaluate("document.documentElement.scrollWidth") <= width and page.evaluate(fits, "[data-do=cancel]") and page.evaluate("(() => { const s = document.querySelector('.steps'); return s.scrollWidth <= s.clientWidth; })()"))
        picture(page, "w_%d_job" % width)
        page.click("[data-do=cancel]")
        page.wait_for_selector("[data-do=leave]:visible", timeout=10000)
        page.close()
        panel.draft("theme", None)
        panel.clear_risk()

    check("Z no error in the browser", not errors, " | ".join(errors[:4]))
    browser.close()

check("Z nothing the keyboard did not expect", not kb.faults, str(kb.faults[:4]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
