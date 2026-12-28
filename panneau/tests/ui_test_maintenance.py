#!/usr/bin/env python3
"""
ui_test_maintenance.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright), fourth part: the
settings about the panel itself. The repair of the screen, looked at before it is sent (board 31), the state of the keyboard, the
locks, the log and the report (board 23), the versions and their notices (board 24). The names A12, A13... are those of the design
specification. What is looked at each time: what the user sees, what the page asked the panel (and nobody else), and what the
keyboard received. On a fake keyboard, with a backup made of a theme of this project: no hardware, no MSI file.

Usage:  python ui_test_maintenance.py <out dir> [chrome]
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
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import page as step4  # noqa: E402
from gk600.hw import memmap as M  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
work = tempfile.mkdtemp(prefix="gk600_maintenance_")
REF = fake.drawn_reference()
SCREEN = REF[:M.BOOT.end]
WORDS = step4._json("fr.json")
GITHUB = re.compile(r"^https://github\.com/")
errors, results, posts, asks, outside = [], [], [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """stops: page numbers where a write waits for go(), or "end": before it confirms. refuses: it does not confirm the screen."""
    refuses = False

    def __init__(self, *args, **more):
        self.stops, self._go, self.held = [], threading.Event(), False
        super().__init__(*args, **more)

    def _stop(self, at):
        if at in self.stops:
            self.stops.remove(at)
            self.held = True
            self._go.wait(30)
            self._go.clear()
            self.held = False

    def write_page(self, page):
        if self.job:
            self._stop(self.job.get("pages"))
        super().write_page(page)

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == "screen":
            self._stop("end")
            if self.refuses:
                self.job = self.opened = None
                return False
        return super()._op_02(p, n, r)

    def go(self):
        self._go.set()


def keyboard(**more):
    kb = Keyboard(**more)
    if kb.clock_fw:
        kb.set_time(datetime.datetime.now())
    return kb


def opened(where="#settings/maintenance", width=1180, height=860, locale="fr-FR", **more):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale, **more)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)

    def seen(r):
        host, path = r.url.split("/", 3)[2:] if r.url.startswith("http") else ("", "")
        if host and host != "127.0.0.1:%d" % server.port:
            outside.append(r.url)
        elif r.method == "POST" and path != "api/bye":
            posts.append((path, r.post_data))
        elif path.startswith("api/"):
            asks.append(path)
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


def picture(page, name, wait=250):
    page.wait_for_timeout(wait)
    page.screenshot(path=os.path.join(out, name + ".png"))


def locked(page, selector):
    return page.get_attribute(selector, "aria-disabled") == "true"


def focus(page):
    return page.evaluate("(() => { const e = document.activeElement; return e.dataset.do || e.dataset.tab || e.textContent; })()")


def writes(kb, since=0):
    return [s for s in kb.sent[since:] if s.startswith(("04 38", "04 72"))]


def waiting():
    return panel.status()["pending"]


def file(kind, name):
    with open(os.path.join(work, name), "rb") as f:
        return panel.add_file(kind, name, f.read())


def plugged(page, kb):
    """Another one on the cable, and the page knows it."""
    usb.plug(kb)
    ids = "%04X:%04X / %s" % (kb.info["vid"], kb.info["pid"], P.fw_name(kb.info["version"]))
    return until(page, lambda: ids in says(page, ".inspector:visible"))


def look(page):
    """From the maintenance to the repair, its pictures there."""
    page.click("[data-do=look]")
    until(page, lambda: "Préparation" not in why(page) and "Preparing" not in why(page))


def why(page):
    return says(page, "#repair-why")


def dots(page, selector):
    """The dots of the screen, out of a picture of the page: 3 x 3 each, or one."""
    return bytes(page.evaluate("""(s) => { const i = [...document.querySelectorAll(s)].find((e) => e.offsetParent), c = document.createElement('canvas'); if (!i || !i.naturalWidth) return []; c.width = i.naturalWidth; c.height = i.naturalHeight;
        const x = c.getContext('2d'); x.drawImage(i, 0, 0); const d = x.getImageData(0, 0, c.width, c.height).data, k = c.width / 160, half = k >> 1, out = [];
        for (let row = 0; row < 96; row++) for (let col = 0; col < 160; col++) { const at = ((row * k + half) * c.width + col * k + half) * 4; out.push(d[at], d[at + 1], d[at + 2]); }
        return out; }""", selector))


def overflow(page):
    """What is wider than its place, or cut."""
    return page.evaluate("""() => [...document.querySelectorAll('body *')].filter((e) => e.offsetParent && !e.closest('pre, .unseen, svg, [data-help]') && !e.matches('input, select, option, progress, img, .tabs, nav')
        && (e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('nav, .tabs') || e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible' && e.clientWidth))
        .map((e) => e.className + ' ' + e.textContent.slice(0, 40))""")


FITS = "(s) => { const b = document.querySelector(s).getBoundingClientRect(); return b.width > 0 && b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight; }"
Image.new("RGB", (160, 65), (20, 90, 160)).save(os.path.join(work, "mon_accueil.png"))
frames = [Image.new("RGB", (160, 96), (i * 9, 40, 90)) for i in range(20)]
frames[0].save(os.path.join(work, "mon_gif.gif"), save_all=True, append_images=frames[1:], duration=50, loop=0)

kb = keyboard(version=0x0120)
usb, panel, server = fake.new_panel(kb, thread=True, reference=REF)
panel.session.wait = lambda task, s: task.wait(min(s, 0.05))
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ============================================================ the maintenance (board 23), a keyboard that is all right
    page = opened()
    side = says(page, ".inspector:visible")
    check("M1 the keyboard on the cable: what it is, the backup, and whether its screen may be written", all(x in side for x in ("FORGE GK600 TKL", "0DB0:EA47 / V1.20", "Mode filaire USB", "Référence Complète", "Écriture d’écran Autorisée")), side)
    check("M1 nothing is wrong: no warning, no permission to take back", page.is_hidden("[data-role=trouble]") and page.is_hidden("[data-role=allowed]") and page.is_hidden("[data-do=relock]"))
    card = says(page, "#prefs .card:has([data-do=look])")
    check("M1 the way to the repair says what goes and what stays", "Sauvegarde de référence complète disponible" in card and "Le thème sera retiré." in card and "Le GIF et les réglages du clavier restent en place" in card and not locked(page, "[data-do=look]"), card)
    check("M1 at 1180 x 860 everything is there, the log takes what is left of the window", page.evaluate("(() => { const s = document.querySelector('.scene.settings'), p = document.querySelector('.inspector:not([hidden]) .panel'); return s.scrollHeight <= s.clientHeight && p.scrollHeight <= p.clientHeight; })()")
          and page.locator("#prefs .log").bounding_box()["height"] > 250 and page.evaluate(FITS, "[data-do=report]"))
    picture(page, "m01_maintenance")

    # ------------------------------------------------------------ the log
    asks.clear()
    quiet = len(kb.sent)
    page.wait_for_timeout(3500)
    check("M2 the log is not asked for again on its own", "api/log" not in asks, str(asks))
    font = page.eval_on_selector("#prefs .log", "(e) => { const s = getComputedStyle(e); return [s.fontFamily.split(',')[0].replace(/\"/g, ''), s.fontSize, s.lineHeight]; }")
    check("M2 in DM Mono, like every measure", font == ["DM Mono", "13px", "18px"], str(font))
    panel.lines = ["10:%02d:%02d line %d" % (i // 60, i % 60, i) for i in range(299)] + ["10:59:59 <img src=x onerror=alert(1)> & \"quotes\""]
    page.click("#prefs [data-do=refresh]")
    until(page, lambda: page.locator("#prefs .log > span").count() == 120)
    lines = page.evaluate("[...document.querySelectorAll('#prefs .log > span')].map((e) => e.textContent)")
    check("M2 asked for: the last 120 lines, as they are. Text stays text", lines == panel.lines[-120:] and page.locator("#prefs .log img").count() == 0 and asks.count("api/log") == 1, "%d %s" % (len(lines), lines[-1:]))
    place = "(() => { const p = document.querySelector('#prefs .log'); const first = [...p.children].find((e) => e.offsetTop + e.offsetHeight > p.scrollTop); return [first.textContent, Math.round(p.scrollTop - first.offsetTop), p.scrollHeight - p.scrollTop - p.clientHeight < 2]; })()"
    check("M2 its end first: what has just happened", page.evaluate(place)[2] is True, str(page.evaluate(place)))
    page.evaluate("document.querySelector('#prefs .log').scrollTop = 700")
    before = page.evaluate(place)
    panel.lines = panel.lines[30:] + ["11:00:%02d new %d" % (i, i) for i in range(30)]
    page.click("#prefs [data-do=refresh]")
    until(page, lambda: "new 29" in page.inner_text("#prefs .log"))
    check("M2 more lines, older ones gone: the line he was reading does not move", page.evaluate(place)[:2] == before[:2] and not before[2], "%s %s" % (before, page.evaluate(place)))
    page.evaluate("(() => { const p = document.querySelector('#prefs .log'); p.scrollTop = p.scrollHeight; })()")
    panel.log("one more")
    page.click("#prefs [data-do=refresh]")
    check("M2 at the end, he stays at the end", until(page, lambda: "one more" in page.inner_text("#prefs .log")) and page.evaluate(place)[2] is True)
    page.set_viewport_size({"width": 1180, "height": 700})
    page.wait_for_timeout(200)
    small = page.evaluate(place)
    page.click("[data-tab=about]")
    page.set_viewport_size({"width": 1180, "height": 620})
    page.click("[data-tab=maintenance]")
    page.wait_for_timeout(300)
    check("M2 with less room, a strip at the bottom for instance, the end stays in sight; when he comes back too", small[2] is True and page.evaluate(place)[2] is True, "%s %s" % (small, page.evaluate(place)))
    page.set_viewport_size({"width": 1180, "height": 860})
    page.wait_for_timeout(200)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.click("#prefs [data-do=copy]")
    check("M2 copied: the lines, and nothing else", until(page, lambda: "Journal copié." in says(page, "#prefs")) and page.evaluate("navigator.clipboard.readText()").replace("\r", "") == "\n".join(panel.lines[-120:]))
    page.evaluate("(() => { navigator.clipboard.writeText = () => Promise.reject(new Error('refused')); })()")
    page.click("#prefs [data-do=copy]")
    check("M2 the browser refuses: the text is selected, Ctrl + C does it, and that is said", until(page, lambda: "fais Ctrl + C" in says(page, "#prefs")) and page.evaluate("getSelection().toString()").split("\n") == panel.lines[-120:]
          and page.evaluate("document.activeElement.matches('#prefs .log')"), says(page, "#prefs"))
    page.route("**/api/log", lambda r: r.abort())
    page.click("#prefs [data-do=refresh]")
    check("M2 the panel does not answer: said, the lines that were read stay", until(page, lambda: WORDS["e_offline"] in says(page, "#prefs .log + .help")) and "one more" in page.inner_text("#prefs .log"), says(page, "#prefs .log + .help"))
    page.unroute("**/api/log")
    check("M2 none of it says anything to the keyboard", len(kb.sent) == quiet, str(kb.sent[quiet:]))

    # ------------------------------------------------------------ the report
    link = page.locator("[data-do=report]")
    url = panel.status()["keyboard"]["report_url"]
    check("M3 a report is a link to the form of the project, for this keyboard; nothing was opened or asked for", link.get_attribute("href") == url and not outside and "Relis le rapport sur GitHub avant de le publier. Le journal n’y est pas joint." in says(page, ".foot:visible"), str(outside))
    check("M3 in another window, that knows nothing of this one", link.get_attribute("target") == "_blank" and link.get_attribute("rel") == "noopener noreferrer")
    page.click(".foot:visible summary")
    inside, given = page.inner_text(".foot:visible .log"), urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    check("M3 what will be in it can be read before: all of it, to the letter", inside.split() == (given["title"][0] + " " + given["body"][0]).split() and "**Firmware:** V1.20" in inside, inside[:200])
    check("M3 the log is not in it", not any(line in urllib.parse.unquote_plus(url) for line in panel.lines if len(line) > 12) and "one more" not in inside)
    picture(page, "m02_report")
    with page.context.expect_page() as other:
        link.click()
    other.value.wait_for_load_state()
    check("M3 clicked: the form opens, with the same address", other.value.url == url and other.value.evaluate("window.opener") is None and not outside and page.is_visible("[data-do=report]"), "%s %s" % (other.value.url, outside))
    other.value.close()
    page.click(".foot:visible summary")

    # ============================================================ the repair, looked at (board 31)
    posts.clear()
    quiet = len(kb.sent)
    slow = []
    page.route("**/api/preview/*?view=menus", lambda r: slow.append(r))
    page.click("[data-do=look]")
    until(page, lambda: slow)
    check("R1 its title has the focus, it is being prepared", focus(page) == "Réparer l’écran" and [p for p, _ in posts] == ["api/repair"], str(posts))
    page.wait_for_timeout(400)
    check("R1 a picture is missing yet: it cannot be sent", locked(page, "[data-do=repair]") and "Préparation de l’aperçu en cours" in why(page), why(page))
    page.click("[data-do=repair]", force=True)
    page.wait_for_timeout(200)
    check("R1 whatever is clicked", panel.job is None and [p for p, _ in posts] == ["api/repair"])
    slow[0].continue_()
    page.unroute("**/api/preview/*?view=menus")
    check("R1 they are all there: it can", until(page, lambda: not locked(page, "[data-do=repair]")) and says(page, "[data-do=repair]") == "Réparer l’écran" and "Garde ce clavier branché" in why(page), why(page))
    good = {v: dots(page, "[data-line=%s] img" % v) == core.picture(SCREEN, v).convert("RGB").tobytes() for v in ("menus", "home", "boot")}
    check("R2 the pictures are the backup's, dot by dot: menus, home, the end of the boot animation", all(good.values()), str(good))
    lines = [says(page, "[data-line=%s]" % n) for n in ("menus", "home", "boot", "theme", "kept")]
    check("R2 what is replaced, what goes away, what stays", lines == ["Menus et icônes Référence du GK600 standard", "Accueil Référence du GK600 standard", "Démarrage Animation d’origine du GK600", "Thème Retiré de l’écran", "GIF et réglages du clavier Conservés"], str(lines))
    side = says(page, ".target:visible")
    check("R2 which keyboard, which backup, which command, how long", all(x in side for x in ("FORGE GK600 TKL", "0DB0:EA47 / V1.20", "Référence Complète", "Commande 04 38", "960 pages", "2,3 min", "160 × 96 px")), side)
    main = says(page, "main")
    check("R2 one restart, and no firmware is installed", "1 redémarrage" in main and "Aucun firmware n’est installé." in main)
    check("R2 the large picture: the home screen first", until(page, lambda: dots(page, ".target .tft img") == core.picture(SCREEN, "home").convert("RGB").tobytes()))
    picture(page, "m03_repair")
    page.click(".target:visible label:has(input[value=menus])")
    check("R2 then the menus", until(page, lambda: dots(page, ".target .tft img") == core.picture(SCREEN, "menus").convert("RGB").tobytes()))
    page.click(".target:visible label:has(input[value=boot])")
    until(page, lambda: page.evaluate("[...document.querySelectorAll('.target .tft img')].find((e) => e.offsetParent).naturalWidth") == 160)
    seen = {page.locator(".target:visible .tft img").screenshot() for _ in range(12) if page.wait_for_timeout(100) is None}
    check("R2 then the boot animation, that plays", len(seen) > 2 and asks.count("api/preview/%s?view=play" % panel._item("repair")["id"]) == 1, "%d pictures" % len(seen))
    check("R2 looking sends nothing, and nothing waits", len(kb.sent) == quiet and waiting() == [] and page.is_hidden(".strip") and [p for p, _ in posts] == ["api/repair"], str(posts))
    page.click(".back:visible")
    check("R2 back: the maintenance, the focus where it was", page.is_visible("[data-do=report]") and focus(page) == "look", focus(page))
    page.route("**/api/preview/*?view=boot", lambda r: r.fulfill(status=404, content_type="application/json", body='{"ok": false, "error": "not_found"}'))
    look(page)
    check("R3 a picture cannot be shown: the repair is not offered, looking again is", says(page, "[data-do=repair]") == "Vérifier à nouveau" and "n’a pas pu être affiché" in why(page), why(page))
    page.unroute("**/api/preview/*?view=boot")
    posts.clear()
    page.click("[data-do=repair]")
    check("R3 and that click only looks again", until(page, lambda: says(page, "[data-do=repair]") == "Réparer l’écran" and not locked(page, "[data-do=repair]")) and [p for p, _ in posts] == ["api/repair"] and not writes(kb), str(posts))
    page.close()
    calm = opened(reduced_motion="reduce")
    look(calm)
    calm.click(".target:visible label:has(input[value=boot])")
    check("R3 less motion asked in Windows: its last picture, that does not move", until(calm, lambda: dots(calm, ".target .tft img") == core.picture(SCREEN, "boot").convert("RGB").tobytes()))
    calm.close()

    # ============================================================ sent: a firmware that was tried asks for no word (A12, A14, A22)
    file("gif", "mon_gif.gif")
    page = opened()
    look(page)
    check("R4 a GIF that waits is somewhere else: it is not concerned", page.is_hidden("[data-role=conflict]") and not locked(page, "[data-do=repair]") and says(page, "[data-do=repair]") == "Réparer l’écran", why(page))
    ready = panel._item("repair")
    usb.restarts, kb.stops, before = False, [400, "end"], len(kb.sent)
    posts.clear()
    page.dblclick("[data-do=repair]")
    page.wait_for_selector("[data-step=restart][data-state=running]")
    check("R4 a double click: asked once, with what was looked at and the keyboard it is for", [p for p, _ in posts] == ["api/job"] and json.loads(posts[0][1]) == {"kind": "repair", "id": ready["id"], "plug": panel.link.plug}, str(posts))
    check("R4 three steps, the cable first", [e.get_attribute("data-step") for e in page.locator(".steps li").all()] == ["restart", "check", "screen"] and says(page, "main h1:visible") == "Réparation de l’écran" and "Débranche le câble USB" in says(page, ".now"))
    page.click("[data-place=settings]")
    check("R4 meanwhile, in the maintenance: no other one can begin", locked(page, "[data-do=look]") and "Un transfert est en cours" in says(page, "#repair-needs") and "Voir le suivi" in says(page, ".strip"), says(page, "#repair-needs"))
    page.click(".strip .btn")
    usb.plug()
    until(page, lambda: "Rallume le même clavier" in says(page, ".now"))
    kb.restart()
    usb.plug(kb)
    until(page, lambda: kb.held and "560 / 960 pages" in says(page, ".now"))
    check("R4 the pages, counted as they are acknowledged; it cannot be cancelled any more", "Écriture de l’écran" in says(page, ".now") and page.is_hidden("[data-do=cancel]"), says(page, ".now"))
    page.on("dialog", lambda d: d.accept())
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("R4 the page is loaded again in the middle: it follows the same one", until(page, lambda: page.is_visible(".steps") and "560 / 960 pages" in says(page, ".now")) and says(page, "main h1:visible") == "Réparation de l’écran")
    kb.go()
    until(page, lambda: kb.held and "Confirmation finale" in says(page, ".now"))
    check("R4 960 out of 960 is not the end", "960 / 960 pages" in says(page, ".now") and page.locator("[data-step=screen][data-state=running]").count() == 1 and "Écran réparé" not in says(page, "main"), says(page, "main"))
    kb.go()
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    check("R4 the keyboard confirms: it is", until(page, lambda: says(page, "main h1:visible") == "Écran réparé") and "L’écran d’origine du GK600 est revenu" in says(page, ".now") and "Transfert confirmé par le clavier" in says(page, ".strip"), says(page, "main"))
    picture(page, "m04_done")
    check("R4 the bytes that were looked at, in one write; his GIF still waits", writes(kb, before) == ["04 38 x960"] and bytes(kb.flash[:M.BOOT.end]) == SCREEN == ready["payload"] and waiting() == ["gif"] and not kb.faults, str((writes(kb, before), waiting())))
    page.click("[data-do=leave]")
    check("R4 back to the maintenance", page.is_visible("[data-do=look]") and until(page, lambda: not locked(page, "[data-do=look]")))
    check("R4 the report is now about that write, and still without the log", until(page, lambda: page.get_attribute("[data-do=report]", "href") == panel.status()["job"]["report_url"]) and "repair, done" in urllib.parse.unquote_plus(page.get_attribute("[data-do=report]", "href")),
          urllib.parse.unquote_plus(page.get_attribute("[data-do=report]", "href")))
    page.click("[data-place=editor]")
    page.click("[data-tab=home]")
    check("R4 the home picture's tab knows what the keyboard has", "l’image d’origine du GK600" in says(page, "[data-feature=home]"), says(page, "[data-feature=home]"))
    file("home", "mon_accueil.png")
    until(page, lambda: page.is_visible("#sub-home .dot"))
    page.click("[data-do=review]")
    until(page, lambda: page.is_visible("[data-line=theme]"))
    check("R4 his picture over it: the draft says that the original menus stay", until(page, lambda: "Version d’origine du GK600 · déjà sur le clavier" in says(page, "[data-line=theme]")) and "ton fichier" in says(page, "[data-line=home]"), says(page, ".lines:visible"))
    page.click("[data-place=settings]")

    # ============================================================ a draft that the repair would go over
    panel.prepare_screen(theme="studio", lang="fr", home="file")
    until(page, lambda: "3 modifications" in says(page, ".strip"))
    draft = panel._item("theme")["id"]
    page.click("[data-tab=maintenance]")
    look(page)
    card = says(page, "[data-role=conflict]")
    check("R5 what waits for the same places is named, not the GIF; the repair waits for a decision", "Thème · 1 / Accueil · 1. La réparation réécrit les mêmes zones." in card and "GIF" not in card and locked(page, "[data-do=repair]") and "Décide d’abord quoi faire" in why(page), card)
    page.click("[data-do=repair]", force=True)
    page.wait_for_timeout(200)
    check("R5 the button does nothing", panel.job.kind == "repair" and panel.job.state == "done" and waiting() == ["gif", "theme", "home"], str(waiting()))
    picture(page, "m05_conflict")
    page.click("[data-do=draft]")
    check("R5 it can be looked at: it is still what it was", until(page, lambda: page.is_visible("[data-line=theme]") and "Studio" in says(page, "[data-line=theme]")) and panel._item("theme")["id"] == draft)
    page.evaluate("location.hash = '#settings/maintenance'")
    look(page)
    posts.clear()
    page.click("[data-do=drop]:visible")
    check("R5 or dropped, after a question", "Rien ne change sur le clavier, et tes fichiers restent disponibles" in says(page, "dialog"))
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog", state="detached")
    check("R5 no: nothing is dropped", not posts and waiting() == ["gif", "theme", "home"] and focus(page) == "drop", str((posts, focus(page))))
    late = []
    page.route("**/api/features/theme", lambda r: late.append(r) if not late else r.continue_())       # the clock and the pictures answer first
    page.click("[data-do=drop]:visible")
    page.click("dialog [data-do=yes]")
    until(page, lambda: late)
    page.wait_for_timeout(500)
    late[0].continue_()
    check("R5 yes: all of it at once, the GIF stays", until(page, lambda: page.is_hidden("[data-role=conflict]")) and [p for p, _ in posts] == ["api/screen/drop"] and waiting() == ["gif"], str((posts, waiting())))
    page.unroute("**/api/features/theme")
    page.wait_for_timeout(700)
    check("R5 it does not come back, and the repair is offered, for another click", [p for p, _ in posts] == ["api/screen/drop"] and waiting() == ["gif"] and not locked(page, "[data-do=repair]") and focus(page) == "Réparer l’écran", str((posts, focus(page))))
    page.click("[data-place=editor]")
    page.click("[data-tab=home]")
    page.click("[data-feature=home] label:has(input[value=file])")
    check("R5 his picture is still there, one click away", until(page, lambda: waiting() == ["gif", "home"]) and until(page, lambda: "mon_accueil.png" in says(page, "[data-feature=home]")), "%s %s" % (waiting(), says(page, "[data-feature=home]")))
    until(page, lambda: "2 modifications" in says(page, ".strip"))
    panel.drop_screen()
    panel.draft("gif", None)
    until(page, lambda: page.is_hidden(".strip"))

    # ============================================================ given up, or not confirmed (A14, A15)
    page.evaluate("location.hash = '#settings/maintenance'")
    look(page)
    before = len(kb.sent)
    panel.prepare_repair()                                 # in another window
    posts.clear()
    page.click("[data-do=repair]")
    check("R6 looked at in another window since: refused, looked at again here, nothing is sent before another click", until(page, lambda: [p for p, _ in posts] == ["api/job", "api/repair"])
          and until(page, lambda: not locked(page, "[data-do=repair]") and says(page, "[data-do=repair]") == "Réparer l’écran") and panel.job.state == "done" and not writes(kb, before), str(posts))
    page.click("[data-do=repair]")
    page.wait_for_selector("[data-step=restart][data-state=running]")
    page.click("[data-do=cancel]")
    page.wait_for_selector("[data-step=restart][data-state=cancelled]")
    check("R6 given up before the restart: nothing was written, and it says where to find it again", until(page, lambda: "Rien n’a été écrit" in says(page, ".now")) and "La réparation peut être relancée depuis Maintenance." in says(page, ".inspector:visible") and not writes(kb, before)
          and says(page, "[data-do=leave]") == "Revoir la réparation", says(page, "main"))
    page.click("[data-do=leave]")
    check("R6 there: looked at again, ready", until(page, lambda: page.is_visible("[data-do=repair]") and not locked(page, "[data-do=repair]")) and focus(page) == "Réparer l’écran", focus(page))
    usb.restarts, kb.refuses = True, True
    page.click("[data-do=repair]")
    page.wait_for_selector("[data-step=screen][data-state=failed]", timeout=30000)
    main = says(page, "main")
    check("R6 the end was refused after the last page: not a success, and what to look at", "Écriture non confirmée" in main and "960 / 960 pages" in main and "Vérifie l’écran et les menus avant tout nouvel essai." in main and "Écran réparé" not in main, main)
    check("R6 the strip keeps it in sight, although nothing waits", until(page, lambda: "Échec de l’envoi" in says(page, ".strip")) and "Réparation · L’écriture n’a pas été confirmée" in says(page, ".strip") and waiting() == [] and page.locator(".strip .dot").count() == 0, says(page, ".strip"))
    picture(page, "m06_failed")
    page.click("[data-do=tell]")
    check("R6 and the log of that tab is at its end: what went wrong is what he sees", until(page, lambda: page.evaluate("(() => { const p = document.querySelector('#prefs .log').getBoundingClientRect(); return [...document.querySelectorAll('#prefs .log > span')].some((e) => { const b = e.getBoundingClientRect(); return b.top >= p.top && b.bottom <= p.bottom && e.textContent.includes('not acknowledged'); }); })()"), 40)
          and page.evaluate(place)[2] is True, str(page.evaluate(place)))
    check("R6 to say what happened: the maintenance, whose report is about that write", page.is_visible("[data-do=report]") and until(page, lambda: page.get_attribute("[data-do=report]", "href") == panel.status()["job"]["report_url"])
          and "repair, error write_failed" in urllib.parse.unquote_plus(page.get_attribute("[data-do=report]", "href")) and not outside, urllib.parse.unquote_plus(page.get_attribute("[data-do=report]", "href")))
    page.click("[data-place=editor]")
    check("R6 from anywhere, the strip leads back to it", says(page, ".strip .btn") == "Voir le suivi" and (page.click(".strip .btn") or page.is_visible(".steps")))
    page.click("[data-do=log]")
    check("R6 the log, from there", until(page, lambda: "04 02 not acknowledged" in says(page, "dialog .log")))
    page.click("dialog [data-do=no]")
    kb.refuses = False
    kb.restart()
    page.click("[data-do=leave]")
    until(page, lambda: page.is_visible("[data-do=repair]") and not locked(page, "[data-do=repair]"))
    page.click("[data-do=repair]")
    page.wait_for_selector("[data-step=screen][data-state=done]", timeout=30000)
    check("R6 once more: it goes through, and the strip has nothing left to say", until(page, lambda: page.is_hidden(".strip"), 60) and bytes(kb.flash[:M.BOOT.end]) == SCREEN)
    page.click("[data-do=leave]")

    # ============================================================ RISQUE, and the locks put back (A12, A21)
    kb = keyboard(clock=True)
    plugged(page, kb)
    until(page, lambda: "horloge de veille" in says(page, "#prefs"))
    check("S1 V1.17: its screen is locked, and it has a clock that would go too", "Écriture d’écran Verrouillée" in says(page, ".inspector:visible") and "Le thème et l’horloge de veille seront retirés." in says(page, "#prefs"), says(page, "#prefs"))
    panel.prepare_screen(theme="studio", lang="fr")
    until(page, lambda: "Thème" in says(page, ".strip") if page.is_visible(".strip") else False)
    panel.draft("clock", dict(on=True, idle_s=120, off_s=1800, night_on=21, night_off=7))
    until(page, lambda: "Horloge · 1" in says(page, ".strip") and panel._item("theme")["wanted"].get("clock", {}).get("idle_s") == 120)
    page.wait_for_timeout(300)
    look(page)
    check("R7 the settings of the clock are in the way too", "Thème · 1 / Horloge · 1" in says(page, "[data-role=conflict]"), says(page, "[data-role=conflict]"))
    late.clear(), posts.clear()
    page.route("**/api/features/theme", lambda r: late.append(r) if not late else r.continue_())       # the clock says that nothing waits before the theme does
    page.click("[data-do=drop]:visible")
    page.click("dialog [data-do=yes]")
    until(page, lambda: late)
    page.wait_for_timeout(700)
    late[0].continue_()
    until(page, lambda: page.is_hidden("[data-role=conflict]"))
    page.wait_for_timeout(700)
    page.unroute("**/api/features/theme")
    check("R7 dropped with the theme: the page does not make the draft again by itself", [p for p, _ in posts] == ["api/screen/drop"] and waiting() == [] and panel._item("theme") is None, str((posts, waiting())))
    check("S1 looked at first, then the warning before the button that sends", says(page, "[data-do=repair]") == "Lire l’avertissement" and "n’a pas été validé" in why(page) and "Thème et horloge de veille Retirés de l’écran" in says(page, "[data-line=theme]:visible"), why(page))
    posts.clear()
    page.click("[data-do=repair]")
    said = says(page, "dialog.risk")
    check("S1 the warning: which keyboard, and exactly what this write replaces", "Firmware non validé" in said and "0DB0:EA47 / V1.17" in said and "Menus, icônes, accueil et démarrage du GK600 standard. GIF conservé." in said and "Tape RISQUE" in said, said)
    picture(page, "m07_risk")
    page.keyboard.type("remplacer")
    check("S1 another word does not open it", locked(page, "[data-do=unlock]"))
    page.fill("dialog .field", "risque")
    page.keyboard.press("Enter")
    check("S1 the word lifts the lock, and that is all", until(page, lambda: says(page, "[data-do=repair]") == "Réparer l’écran") and "Autorisation active" in why(page) and [p for p, _ in posts] == ["api/risk"] and not writes(kb), str(posts))
    page.click(".back:visible")
    side = says(page, ".inspector:visible")
    check("S2 in the maintenance: the permission is active, it can be taken back", "Écriture d’écran Déverrouillée" in side and "Autorisation active Firmware non validé. Rétablis les verrous" in side and page.is_visible("[data-do=relock]"), side)
    picture(page, "m08_active")
    posts.clear()
    page.click("[data-do=relock]:visible")
    check("S2 one click: the locks are back, nothing else is asked", until(page, lambda: "Écriture d’écran Verrouillée" in says(page, ".inspector:visible")) and posts == [("api/risk/clear", "{}")] and page.is_hidden("[data-do=relock]") and panel.status()["keyboard"]["risk"] is None, str(posts))
    check("S2 it is said, the focus is not lost, the log has it", until(page, lambda: focus(page) == "look") and "Les verrous sont rétablis" in page.inner_text(".unseen[aria-live]") and until(page, lambda: "locks back" in page.inner_text("#prefs .log")), focus(page))
    look(page)
    check("S2 the repair asks for the word again", says(page, "[data-do=repair]") == "Lire l’avertissement")
    page.click("[data-do=repair]")
    page.keyboard.type("RISQUE")
    page.keyboard.press("Enter")
    until(page, lambda: says(page, "[data-do=repair]") == "Réparer l’écran")
    # the same one, unplugged and back
    usb.plug()
    until(page, lambda: "Branche un clavier" in why(page))
    check("S3 the keyboard is gone: nothing can be sent", locked(page, "[data-do=repair]") and "USB débranché" in says(page, ".target:visible"), why(page))
    usb.plug(kb)
    check("S3 it is back, or another one is: to be looked at again, that click sends nothing", until(page, lambda: says(page, "[data-do=repair]") == "Vérifier à nouveau") and "Le clavier a changé" in why(page) and (posts.clear() or page.click("[data-do=repair]") or until(page, lambda: says(page, "[data-do=repair]") == "Réparer l’écran"))
          and [p for p, _ in posts] == ["api/repair"] and not writes(kb), str(posts))
    kb.stops = [700]
    page.click("[data-do=repair]")
    until(page, lambda: kb.held)
    page.click("[data-place=settings]")
    check("S3 during the write, the locks cannot be touched", page.is_hidden("[data-do=relock]") and page.is_hidden("[data-role=allowed]") and locked(page, "[data-do=look]"))
    kb.go()
    check("S3 it goes to its end, and the clock is gone with the theme", until(page, lambda: panel.job.state == "done") and bytes(kb.flash[:M.BOOT.end]) == SCREEN and until(page, lambda: page.is_visible("[data-do=relock]")), panel.job.state)

    # ============================================================ REMPLACER: a keyboard with its own artwork (board 09)
    kb = keyboard(vid=0x05AC, pid=0x024F, version=0x0108)
    plugged(page, kb)
    check("S4 a Womier SK80: what the repair cannot do is said before anything is opened", "Ce clavier a ses propres visuels. La réparation ne peut pas les rendre" in says(page, "#prefs") and "Verrouillée" in says(page, ".inspector:visible"), says(page, "#prefs"))
    look(page)
    check("S4 and again beside its pictures", page.is_visible("[data-role=own]") and "définitivement" in says(page, "[data-role=own]") and says(page, "[data-do=repair]") == "Lire l’avertissement")
    picture(page, "m09_own")
    page.click("[data-do=repair]")
    said = says(page, "dialog.risk")
    page.keyboard.type("risque")
    check("S4 another warning, another word", "Remplacer les visuels d’origine ?" in said and "Tape REMPLACER" in said and "05AC:024F" in said and locked(page, "[data-do=unlock]"), said)
    other = keyboard(version=0x0122)
    posts.clear()
    usb.plug(other)
    check("S4 swapped while the warning is open: it closes, nothing was asked, and the repair is looked at again for this one", until(page, lambda: page.locator("dialog").count() == 0) and until(page, lambda: says(page, "[data-do=repair]") == "Vérifier à nouveau") and not posts and page.is_hidden("[data-role=own]"), str(posts))
    plugged(page, kb)
    page.click("[data-do=repair]")
    until(page, lambda: says(page, "[data-do=repair]") == "Lire l’avertissement")
    page.click("[data-do=repair]")
    page.keyboard.type("remplacer")
    page.keyboard.press("Enter")
    check("S4 accepted: another click sends", until(page, lambda: says(page, "[data-do=repair]") == "Réparer l’écran") and not writes(kb))
    page.click(".back:visible")
    check("S4 which permission it is", "Les visuels d’origine de ce clavier ne sont plus protégés" in says(page, "[data-role=allowed]"), says(page, "[data-role=allowed]"))
    page.click("[data-do=relock]:visible")
    until(page, lambda: page.is_hidden("[data-do=relock]"))

    kb = keyboard(vid=0x1234, pid=0x5678, version=0x0101)
    plugged(page, kb)
    check("S5 a keyboard nobody knows: locked as a whole", until(page, lambda: "Appareil non validé" in says(page, ".strip")) and "Verrouillée" in says(page, ".inspector:visible") and not kb.sent, says(page, ".strip"))
    look(page)
    page.click("[data-do=repair]")
    check("S5 its first warning is about the keyboard", "Tape RISQUE" in says(page, "dialog.risk"))
    page.keyboard.type("risque")
    page.keyboard.press("Enter")
    check("S5 the one about its screen comes after it", until(page, lambda: page.locator("dialog").count() == 0) and until(page, lambda: "visuels d’origine" in why(page)) and says(page, "[data-do=repair]") == "Lire l’avertissement", why(page))
    page.click(".back:visible")
    check("S5 in the maintenance, both are said", "L’écriture de son écran garde son propre verrou" in says(page, "[data-role=allowed]") and "Écriture d’écran Verrouillée" in says(page, ".inspector:visible"), says(page, ".inspector:visible"))
    page.click("[data-do=relock]:visible")
    check("S5 locked again as a whole", until(page, lambda: "Appareil non validé" in says(page, ".strip")) and panel.risk is None)

    # ============================================================ without the whole backup, or a keyboard (A21)
    kb = keyboard(version=0x0120)
    plugged(page, kb)
    look(page)
    panel._reference = REF[:fake.g.MENUS_END]
    check("S6 the backup is not whole any more, while it is looked at: locked, and what to do about it", until(page, lambda: "Il faut la sauvegarde complète de 16 Mo" in why(page)) and locked(page, "[data-do=repair]") and "Référence Partielle" in says(page, ".target:visible"), why(page))
    page.click(".back:visible")
    check("S6 a part of it is there: the repair cannot be opened, the reason is beside its button", locked(page, "[data-do=look]") and "Sauvegarde de référence partielle" in says(page, "#prefs") and "GK600-Panel.bat" in says(page, "#repair-needs") and page.get_attribute("[data-do=look]", "aria-describedby") == "repair-needs"
          and "Référence Partielle" in says(page, ".inspector:visible"), says(page, "#prefs .card >> nth=0"))
    posts.clear()
    page.click("[data-do=look]", force=True)
    page.wait_for_timeout(200)
    check("S6 the button does nothing", page.is_visible("[data-do=look]") and not posts, str(posts))
    panel._reference, panel._reference_error = None, "nothing in this folder"
    check("S6 none at all: said too", until(page, lambda: "Sauvegarde de référence introuvable" in says(page, "#prefs")) and "Référence Indisponible" in says(page, ".inspector:visible") and locked(page, "[data-do=look]"))
    picture(page, "m10_no_backup")
    panel._reference, panel._reference_error = REF, None
    until(page, lambda: not locked(page, "[data-do=look]"))
    usb.plug()
    until(page, lambda: "Débranché" in says(page, ".inspector:visible"))
    side = says(page, ".inspector:visible")
    check("S7 no keyboard: said, with what to do; the report is still about the last write", "USB débranché" in side and "Branche un clavier compatible par câble USB." in side and "Écriture d’écran" not in side
          and "repair, done" in urllib.parse.unquote_plus(page.get_attribute("[data-do=report]", "href")), side)
    usb.plug(kb, keyboard(version=0x0120))
    check("S7 two of them: said too, neither is chosen", until(page, lambda: "Plusieurs claviers Mode filaire USB" in says(page, ".inspector:visible")) and "Garde seulement celui à configurer" in says(page, "[data-role=trouble]"), says(page, ".inspector:visible"))
    usb.plug(kb)
    usb.conf = ["GK600.exe"]
    check("S7 another program has it: which one, and what to do", until(page, lambda: "GK600.exe" in says(page, "[data-role=trouble]") if page.is_visible("[data-role=trouble]") else False) and "Ferme les autres logiciels" in says(page, "[data-role=trouble]"))
    usb.conf = []
    until(page, lambda: page.is_hidden("[data-role=trouble]"))
    page.close()
    bare = fake.new_panel(reference=REF)                   # a panel that has written nothing, and no keyboard
    kept, (usb, panel, server) = (usb, panel, server), bare
    page = opened()
    check("S7 nothing on the cable and nothing written: the form opens empty, and that is said", page.get_attribute("[data-do=report]", "href") == P.REPO + "/issues/new" and "le formulaire s’ouvrira vide" in says(page, ".foot:visible") and page.is_hidden(".foot details"), says(page, ".foot:visible"))
    page.close()
    server.shutdown()
    panel.close()
    usb, panel, server = kept

    # ============================================================ the versions (board 24)
    page = opened("#settings/about")
    main = says(page, "#prefs")
    check("V1 two versions that are not the same thing", "Panneau %s" % P.__version__ in main and "Firmware du clavier V1.20" in main, main)
    check("V1 a project of its own, not MSI's; its code is MIT, its guides and pictures CC BY 4.0", "Projet communautaire" in main and "Projet indépendant, sans affiliation avec MSI." in main and "Code source · MIT" in main and "Guides et visuels · CC BY 4.0" in main, main)
    check("V1 updating the panel is not updating the keyboard: no firmware is ever installed", "Une mise à jour du panneau ne change pas le firmware du clavier." in says(page, ".foot:visible") and not [b for b in page.locator("button:visible, a:visible").all() if "irmware" in b.inner_text()])
    ways = page.evaluate("[...document.querySelectorAll('main a')].filter((a) => a.offsetParent).map((a) => [a.getAttribute('href'), a.target, a.rel, a.dataset.older !== undefined])")
    away = [w for w in ways if not w[3]]
    files = [w[0][len(P.REPO + "/blob/main/"):] for w in away if w[0].startswith(P.REPO + "/blob/main/")]
    check("V1 every address is the project's, in another window; the files are there", len(away) >= 4 and all(w[0].startswith(P.REPO) and w[1:3] == ["_blank", "noopener noreferrer"] for w in away) and files == ["README.fr.md", "LICENSE-docs.md"]
          and all(os.path.isfile(os.path.join(ROOT, f)) for f in files), str(ways))
    check("V1 the older interface is one click away", ["/?ui=1", "", "", True] in ways, str(ways))
    check("V2 nothing new: it does not say that the last look went well", "Aucune annonce disponible" in says(page, "[data-role=update]") and "a pu échouer" in says(page, "[data-role=update]") and page.is_hidden("[data-do=open]") and page.is_hidden("[data-do=dismiss]") and page.is_checked("[data-do=notices]"), says(page, "[data-role=update]"))
    picture(page, "m11_about")
    posts.clear()
    page.click(".switch:has([data-do=notices])")
    check("V2 the notices turned off: kept by the panel, which asks GitHub nothing any more", until(page, lambda: "Avis désactivés" in says(page, "[data-role=update]")) and posts == [("api/update", '{"enabled":false}')] and panel.update_info()["enabled"] is False
          and panel.check_update(fetch=lambda: 1 / 0) is False and not page.is_checked("[data-do=notices]"), str(posts))
    page.click(".switch:has([data-do=notices])")
    check("V2 and on again", until(page, lambda: "Aucune annonce" in says(page, "[data-role=update]")) and panel.update_info()["enabled"] is True)
    panel.state.data["update"]["latest"] = {"tag": "v2.2.0", "url": P.REPO + "/releases/tag/v2.2.0"}
    check("V3 a newer one: which, what it means, where it is, and the way to it (ui_test_about.py). Nothing is downloaded from here", until(page, lambda: "Version v2.2.0 disponible" in says(page, "[data-role=update]")) and "Tu as la %s" % P.RELEASE in says(page, "[data-role=update]")
          and page.get_attribute("[data-do=open]", "href") == P.REPO + "/releases/tag/v2.2.0" and page.is_visible("[data-do=update]") and page.is_visible("[data-do=dismiss]"), says(page, "[data-role=update]"))
    check("V3 said at the top as well, beside the question mark, without an orange dot", says(page, "[data-help]") == "Version v2.2.0" and "Version v2.2.0" in page.get_attribute("[data-help]", "aria-label") and page.locator(".dot:visible").count() == 0, says(page, "[data-help]"))
    picture(page, "m12_newer")
    posts.clear()
    page.click("[data-do=dismiss]")
    check("V3 ignored: that one only", until(page, lambda: "Version v2.2.0 ignorée" in says(page, "[data-role=update]")) and posts == [("api/update", '{"dismiss":"v2.2.0"}')] and says(page, "[data-help]") == "" and page.is_hidden("[data-do=open]") and page.is_hidden("[data-do=update]")
          and page.locator(".ring:visible").count() == 0 and focus(page) == "notices", str((posts, focus(page))))
    panel.state.data["update"]["latest"] = {"tag": "v2.3.0", "url": P.REPO + "/releases/tag/v2.3.0"}
    check("V3 the next one is said again", until(page, lambda: says(page, "[data-help]") == "Version v2.3.0") and page.is_visible("[data-do=dismiss]"))
    page.click("[data-do=dismiss]")
    page.route("**/api/update", lambda r: r.fulfill(status=500, content_type="application/json", body='{"ok": false, "error": "state_not_saved", "detail": ""}'))
    page.click(".switch:has([data-do=notices])")
    check("V3 the panel could not keep it: the switch goes back to what is true", until(page, lambda: page.is_checked("[data-do=notices]")) and panel.update_info()["enabled"] is True)
    page.unroute("**/api/update")
    news = step4._json("news.json")
    panel.show_news = True
    until(page, lambda: page.is_visible("[data-role=news]"))
    shown = [li.inner_text() for li in page.locator("[data-role=news] li").all()]
    check("V4 the first time after an update: what it brought, first in the page, and at the top", shown == news["fr"] and "Nouveau dans la version %s" % P.RELEASE in says(page, "[data-role=news]") and says(page, "[data-help]") == "Nouveautés"
          and page.locator("#prefs .card:visible").first.get_attribute("data-role") == "news", str(shown[:2]))
    same = []
    for lang in ("en", "fr"):
        page.click("[data-tab=keyboard]")
        page.click(".inspector:visible label:has(input[value=%s])" % lang)
        page.click("[data-tab=about]")
        same.append([li.inner_text() for li in page.locator("[data-role=news] li").all()] == news[lang])
    check("V4 in the language that is chosen, as soon as it is", same == [True, True], str(same))
    page.click("[data-place=editor]")
    page.click("[data-help]")
    check("V4 the question mark leads there", page.is_visible("[data-role=news]"))
    posts.clear()
    page.click("[data-do=seen]")
    check("V4 read: not shown again, the panel keeps it", until(page, lambda: page.is_hidden("[data-role=news]")) and posts == [("api/news/seen", "{}")] and panel.show_news is False and says(page, "[data-help]") == "" and focus(page) == "about", str((posts, focus(page))))
    usb.plug()
    check("V5 no keyboard: no firmware is said to be there", until(page, lambda: "Firmware du clavier USB débranché" in says(page, "#prefs")), says(page, "#prefs"))
    usb.plug(kb)
    check("V5 all this time, not one request to anybody else", not outside, str(outside))
    page.close()

    # ============================================================ smaller windows, and English
    panel.show_news = True
    panel.state.data["update"]["latest"] = {"tag": "v2.4.0", "url": P.REPO + "/releases/tag/v2.4.0"}
    panel.log("a long line " + "without any space in it " * 3 + "x" * 160)
    for width, lang in ((1180, "en-GB"), (1120, "fr-FR"), (1119, "fr-FR"), (840, "en-GB"), (839, "fr-FR"), (500, "fr-FR")):
        file("home", "mon_accueil.png")
        page = opened(width=width, locale=lang)
        until(page, lambda: page.locator("#prefs .log > span").count() > 1)
        page.wait_for_timeout(200)
        cut = overflow(page)
        over = page.evaluate("(() => { const a = document.querySelector('#prefs .log').getBoundingClientRect(), b = [...document.querySelectorAll('.foot')].find((e) => e.offsetParent).getBoundingClientRect(); return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom; })()")
        check("W %d px: the destination is in sight in the bar, and nothing stands over the log" % width, page.evaluate(FITS, "[data-place=settings]") and page.evaluate("(() => { const n = document.querySelector('.bar nav').getBoundingClientRect(), b = document.querySelector('[data-place=settings]').getBoundingClientRect(); return b.left >= n.left - 1 && b.right <= n.right + 1; })()") and not over, str(over))
        reach = "(s) => { const e = document.querySelector(s); e.scrollIntoView({ block: 'nearest' }); const b = e.getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth && b.top >= 0 && b.bottom <= innerHeight; }"
        ok = page.evaluate("document.documentElement.scrollWidth") <= width and not cut and page.evaluate(reach, "[data-do=report]") and page.evaluate(reach, "[data-do=look]")
        check("W %d px, %s: the maintenance, nothing cut, its buttons can be reached" % (width, lang[:2]), ok, str(cut))
        picture(page, "w_%d_maintenance" % width)
        page.click("[data-do=look]")
        until(page, lambda: page.is_visible("[data-role=conflict]"))
        until(page, lambda: page.evaluate("[...document.querySelectorAll('[data-line] .thumb img')].filter((i) => i.offsetParent && i.naturalWidth === 480).length") >= 3)
        cut = overflow(page)
        check("W %d px: the repair, with a draft that waits: the button and its reason stay in sight" % width, page.evaluate("document.documentElement.scrollWidth") <= width and not cut and page.evaluate(FITS, "[data-do=repair]") and page.evaluate(FITS, "#repair-why"), str(cut))
        picture(page, "w_%d_repair" % width)
        page.evaluate("location.hash = '#settings/about'")
        until(page, lambda: page.is_visible("[data-role=news]"))
        cut = overflow(page)
        check("W %d px: the versions" % width, page.evaluate("document.documentElement.scrollWidth") <= width and not cut and page.evaluate(reach, "[data-do=dismiss]") and page.evaluate(reach, "[data-do=seen]") and page.evaluate(FITS, "[data-help]")
              and page.evaluate("(() => { const e = document.querySelector('.link-state > span'); return !e.offsetParent || e.scrollWidth <= e.clientWidth; })()"), str(cut))
        picture(page, "w_%d_about" % width)
        page.close()
        panel.drop_screen()
        panel.draft("home", None)

    check("Z no error in the browser", not errors, " | ".join(errors[:4]))
    browser.close()

check("Z nothing the keyboard did not expect", not kb.faults, str(kb.faults[:4]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
