#!/usr/bin/env python3
"""
ui_test_ui4.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright), first part: the
frame and its four destinations, the strip of what is waiting, the picture of the keyboard with the light of each key,
the keyboard's settings and the standby clock. The names A01, A02... are those of the design specification. What is
looked at each time: what the user sees, and what the keyboard received. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_ui4.py <out dir> [chrome]
"""

import datetime
import json
import os
import re
import shutil
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_panel as P  # noqa: E402
import gk600_theme as th  # noqa: E402
from gk600.app import page as step4  # noqa: E402
from gk600.features.clock import resource  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results = [], []
T = step4.tokens()
WORDS = {lang: step4._json(lang + ".json") for lang in ("fr", "en")}
CLOCK = P.hw.memmap.REGIONS["clock"].start


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """Can refuse the end of a write, as a real one does when something went wrong."""
    refuses = False

    def _op_02(self, p, n, r):
        if self.refuses and self.job and "data" in self.job:
            self.job = self.opened = None
            return False
        return super()._op_02(p, n, r)


def keyboard(clock=True, installed=True, **more):
    """A keyboard with the clock firmware, and the clock of Studio in its screen. clock=False: MSI's own V1.20."""
    options = more.pop("options", {})
    kb = Keyboard(clock=clock, **more)
    if clock:
        kb.set_time(datetime.datetime.now())
        if installed:
            with open(th.find("studio").file("clock", "fr"), "rb") as f:
                art = resource.with_options(f.read(), **options)
            kb.flash[CLOCK:CLOCK + len(art)] = art
    return kb


def opened(server, where="", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=80):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def when(page, js, arg=None, timeout=10000):
    """Waits for something in the page. Playwright's own way runs code the policy of the page refuses."""
    for _ in range(timeout // 50):
        if page.evaluate(js, arg) if arg is not None else page.evaluate(js):
            return
        page.wait_for_timeout(50)
    raise AssertionError("waited in vain for: " + js)


def box(page, selector):
    b = page.locator(selector).first.bounding_box()
    return tuple(round(b[k], 1) for k in ("x", "y", "width", "height")) if b else None


def style(page, selector, *names, pseudo=None):
    return page.eval_on_selector(selector, """(e, [names, pseudo]) => { const s = getComputedStyle(e, pseudo);
        return names.map((n) => s.getPropertyValue(n)); }""", [list(names), pseudo])


def rgb(name_or_hex):
    h = T["couleur"].get(name_or_hex, name_or_hex).lstrip("#")
    return "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def strip(page):
    return re.sub(r"\s+", " ", page.inner_text(".strip")).strip() if page.is_visible(".strip") else ""


def standing(panel, name):
    return panel.status()["features"][name]


FORM, KEYS, WRITTEN = "[data-field=%s] ", ".case [data-key=%s]", "04 17 x1"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ================================================================ the frame
    raw = cfg.build_settings({"sleep": 2, "debounce": 2})
    raw = raw[:20] + b"\x5a" + raw[21:]                                   # a byte nobody knows: it must stay the keyboard's
    lit = {"39": "#ff8547", "56": "#ff8547", "57": "#22c55e", "1": "#000000", "85": "#3b82f6"}
    kb = keyboard(settings=raw, colours=cfg.build_colours(lit))
    usb, panel, server = fake.new_panel(kb, thread=True)
    page = opened(server)
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=15000)
    check("A01 four destinations in one bar, the editor first", [b.inner_text() for b in page.locator(".bar nav button").all()] == ["Éditeur", "Macros", "Profils", "Réglages"]
          and page.get_attribute(".bar nav [aria-current]", "data-place") == "editor" and page.locator(".bar nav [aria-current=page]").count() == 1)
    check("A01 at 1180 x 860: bar 72, scene 796, inspector 384", box(page, ".bar")[3] == 72 and box(page, ".scene") == (0, 72, 796, 788) and box(page, ".inspector") == (796, 72, 384, 788),
          "%s %s %s" % (box(page, ".bar"), box(page, ".scene"), box(page, ".inspector")))
    check("A01 the keyboard: 728 x 278, a key of 36 every 40, 16 from the edge", box(page, ".case")[2:] == (728, 278) and box(page, KEYS % "f1")[2:] == (36, 36)
          and box(page, KEYS % "f2")[0] - box(page, KEYS % "f1")[0] == 40 and box(page, KEYS % "esc")[0] - box(page, ".case")[0] == 16
          and box(page, KEYS % "esc")[1] - box(page, ".case")[1] == 16, "%s %s" % (box(page, ".case"), box(page, KEYS % "f1")))
    check("A01 the frame of the preview, for 320 x 192: twice the screen", box(page, ".inspector .tft")[2:] == (336, 208)
          and page.is_hidden(".inspector .tft img"), str(box(page, ".inspector .tft")))
    check("the state of the cable and the firmware, on the right", page.inner_text(".link-state").split() == ["USB", "connecté", "V1.17"])
    check("nothing is waiting: no strip, no dot", strip(page) == "" and page.locator(".dot:visible").count() == 0)
    page.screenshot(path=os.path.join(out, "u01_editor.png"))

    seen = []
    page.on("request", lambda r: seen.append((r.method, r.url.split("/", 3)[3])))
    page.wait_for_timeout(3600)
    polls = [u for m, u in seen if u == "api/status"]
    check("at rest: the panel is asked where it stands every 1.5 s, by one loop, and nothing else is asked", 2 <= len(polls) <= 3 and len(seen) == len(polls), str(seen))
    check("no key of the session in an address", not any(server.token in u for _, u in seen))
    page.click("[data-help]")
    check("the question mark opens About", page.get_attribute("[data-place=settings]", "aria-current") == "page" and P.__version__ in page.inner_text(".scene:visible"))
    check("the way to the older interface is there, and it says what it is", page.locator("a[href='/?ui=1']:visible").count() == 1 and "L’ancienne interface, celle des versions 1" in page.inner_text(".later:visible"))
    page.click("[data-place=profiles]")
    check("the four destinations are in this interface: none sends the user to the older one", page.inner_text("h1:visible") == "Profils" and page.locator("a[href='/']:visible").count() == 0)

    # ================================================================ the settings of the keyboard (board 22)
    n = len(kb.sent)
    page.click("[data-place=settings]")
    page.click("[data-tab=keyboard]")
    when(page, "document.querySelector('[data-role=says]').textContent.includes('Relu')", timeout=15000)
    check("A19 read when somebody looks at them, and not again (one read is two, that must agree)", kb.sent.count("04 16 x1") == 2 and page.input_value(FORM % "sleep" + "select") == "2"
          and page.is_checked(FORM % "debounce" + "input[value='2']") and page.is_checked(FORM % "fn_toggle" + "input[value=false]"), str(kb.sent[n:]))
    check("two sections, with their names", [h.inner_text() for h in page.locator("#prefs h2:visible").all()] == ["Veille et anti-rebond", "Verrous et touche Fn"])
    page.select_option(FORM % "sleep" + "select", "3")
    page.click(FORM % "no_win" + ".box")
    until(page, lambda: standing(panel, "settings")["changes"] == 2)
    when(page, "document.querySelector('.strip strong').textContent.startsWith('2 ')", timeout=5000)
    check("A19 two changes: they wait, the strip says how many and where", strip(page) == "2 modifications en attente Réglages · 2 Voir le détail" and WRITTEN not in kb.sent, strip(page))
    check("a round orange dot of 8 on the destination and on its tab", page.is_visible("[data-place=settings] .dot") and page.is_visible("[data-tab=keyboard] .dot")
          and page.locator(".dot:visible").count() == 3 and style(page, "[data-place=settings] .dot", "width", "border-radius", "background-color") == ["8px", "50%", rgb("accent")]
          and "modifications en attente" in page.inner_text("[data-place=settings]"), str(page.locator(".dot:visible").count()))
    check("with the strip, 716 are left for the rest", box(page, "main") == (0, 72, 1180, 716) and box(page, ".strip")[3] == 72, "%s %s" % (box(page, "main"), box(page, ".strip")))
    page.screenshot(path=os.path.join(out, "u02_settings.png"))

    kb.blocks["settings"] = cfg.build_settings({"sleep": 3, "debounce": 4}).ljust(64, b"\0")[:20] + b"\x5a" + kb.blocks["settings"][21:]
    page.click("[data-do=read]:visible")
    when(page, "document.querySelector('[data-role=says]').textContent.includes('Relu')", timeout=10000)
    check("read again: what was changed stays, and is compared with what the keyboard holds now", page.input_value(FORM % "sleep" + "select") == "3" and page.is_checked(FORM % "no_win" + "input")
          and standing(panel, "settings")["changes"] == 2 and page.is_checked(FORM % "debounce" + "input[value='2']"), str(standing(panel, "settings")))
    page.click("[data-do=drop]:visible")
    check("to drop them, a question first", page.is_visible("dialog[open]") and page.evaluate("document.activeElement.closest('dialog') !== null"))
    page.screenshot(path=os.path.join(out, "u03_question.png"))
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog", state="detached")
    check("Escape: nothing is dropped, the focus is back on the button", standing(panel, "settings")["changes"] == 2 and page.evaluate("document.activeElement.dataset.do") == "drop",
          page.evaluate("document.activeElement.outerHTML")[:100])
    page.click("[data-do=drop]:visible")
    page.click("dialog [data-do=yes]")
    when(page, "document.querySelector('.strip').hidden", timeout=10000)
    check("yes: the keyboard's own values are back, nothing is waiting", page.is_checked(FORM % "debounce" + "input[value='4']") and not page.is_checked(FORM % "no_win" + "input")
          and not standing(panel, "settings")["pending"] and WRITTEN not in kb.sent)

    # an answer that comes late, computed before the last change
    held = []
    page.route("**/api/features/settings", lambda r: held.append((r, r.fetch())))
    panel.board.touch("settings")                                          # the page asks where they stand
    until(page, lambda: held)
    page.select_option(FORM % "sleep" + "select", "0")
    until(page, lambda: standing(panel, "settings")["changes"] == 1)
    page.wait_for_timeout(200)
    held[0][0].fulfill(response=held[0][1])
    page.unroute("**/api/features/settings")
    shown = set()
    for _ in range(12):
        shown.add(page.input_value(FORM % "sleep" + "select"))
        page.wait_for_timeout(25)
    check("an answer older than the last change does not bring the old value back", held and shown == {"0"}, str(shown))
    page.select_option(FORM % "sleep" + "select", "3")
    until(page, lambda: standing(panel, "settings")["changes"] == 0)

    page.click(FORM % "debounce" + "label:has(input[value='1'])")
    page.click(FORM % "fn_toggle" + "label:has(input[value=true])")
    until(page, lambda: standing(panel, "settings")["changes"] == 2)
    page.dblclick("[data-do=send]:visible")
    when(page, "document.querySelector('.strip').dataset.kind === 'sent'", timeout=10000)
    check("A22 sent once, even on a double click, and the strip says the keyboard confirmed it", kb.sent.count(WRITTEN) == 1 and strip(page) == "Envoi confirmé par le clavier Réglages", strip(page))
    held = cfg.parse_settings(kb.blocks["settings"])
    check("A19 the right bytes, and the one nobody knows is still there", held == {"no_alt_tab": False, "no_alt_f4": False, "no_win": False, "fn_toggle": True, "sleep": 3, "debounce": 1}
          and kb.blocks["settings"][20] == 0x5a, "%s %s" % (held, kb.blocks["settings"][20]))
    check("the button that was used keeps the focus", page.evaluate("document.activeElement.dataset.do") == "send")
    when(page, "document.querySelector('.strip').hidden", timeout=5000)
    check("two seconds later the strip goes away", not standing(panel, "settings")["pending"] and page.locator(".dot:visible").count() == 0)

    kb.refuses = True
    page.click(FORM % "no_win" + ".box")
    until(page, lambda: standing(panel, "settings")["changes"] == 1)
    page.click("[data-do=send]:visible")
    when(page, "document.querySelector('.strip').dataset.kind === 'failed'", timeout=15000)
    check("refused by the keyboard: said in the strip and beside the button, and it is still waiting", strip(page).startswith("Échec de l’envoi Réglages · L’écriture n’a pas été confirmée")
          and "confirmée" in page.inner_text("[data-role=says]") and page.is_checked(FORM % "no_win" + "input") and standing(panel, "settings")["pending"], strip(page))
    page.click(".strip .btn")
    check("the list says what went wrong", page.locator("[data-line=settings]").inner_text().split("\n")[0] == "Réglages" and "confirmée" in page.inner_text(".alerts"), page.inner_text(".lines"))
    page.click(".back:visible")
    kb.refuses = False
    page.click("[data-do=send]:visible")
    when(page, "document.querySelector('.strip').dataset.kind === 'sent'", timeout=10000)
    when(page, "document.querySelector('.strip').hidden", timeout=5000)

    # ---------------------------------------------------------------- what belongs to this PC
    n, before = len(kb.sent), standing(panel, "settings")["rev"]
    page.focus("[data-t-label='prefs.language'] input[value=en]")
    page.keyboard.press("Space")
    check("A19 language: at once, everywhere, the focus stays", page.inner_text("h1:visible") == "Settings" and page.inner_text("[data-do=send]:visible") == "Send the settings"
          and page.inner_text("[data-place=editor]") == "Editor" and page.get_attribute("html", "lang") == "en" and page.evaluate("document.activeElement.value") == "en"
          and page.evaluate("localStorage.getItem('gk600-lang')") == "en")
    left = page.evaluate("""() => [...document.querySelectorAll('body *')].filter((e) => !e.children.length && /^[a-z]+(\\.[a-zA-Z]+)+$/.test(e.textContent)).map((e) => e.textContent)""")
    check("no word is missing in the page", not left, str(left))
    page.click("label:has(input[value=us])")
    page.click("[data-place=editor]")
    check("A19 layout: at once too, 83 keys and the screen", page.locator(".case .key").count() == 84 and page.inner_text(KEYS % "q") == "Q"
          and page.evaluate("localStorage.getItem('gk600-kbl')") == "us" and page.locator(KEYS % "iso_lt").count() == 0)
    page.select_option(".plain select", "fr")
    check("and from the editor: 84 keys", page.locator(".case .key").count() == 85 and page.inner_text(KEYS % "q") == "A")
    page.click("[data-place=settings]")
    page.click("label:has(input[value=fr]):has-text('Français')")
    check("A19 none of it counts as a change, or goes to the keyboard", strip(page) == "" and len(kb.sent) == n and standing(panel, "settings")["rev"] == before,
          "%r %s %s" % (strip(page), kb.sent[n:], standing(panel, "settings")))

    # ================================================================ the light of the keys (board 25)
    page.click("[data-place=editor]")
    page.click("[data-tab=light]")
    page.wait_for_selector(".case [data-painted]", timeout=15000)
    painted = sorted(int(b.get_attribute("data-idx")) for b in page.locator(".case [data-painted]").all())
    check("A20 a square on every key that has a colour, from what the keyboard holds, black included", painted == sorted(int(k) for k in lit), str(painted))
    Z = KEYS % "w"
    mark = style(page, Z, "width", "height", "top", "right", "border-radius", "background-color", "box-shadow", pseudo="::after")
    check("A20 8 x 8, 4 from the top and from the right, square, of the light's own colour", mark[:6] == ["8px", "8px", "4px", "4px", "0px", "rgb(255, 133, 71)"], str(mark))
    check("A20 two thin edges around it, one dark and one light", mark[6] == "%s 0px 0px 0px 1px, %s 0px 0px 0px 2px" % (rgb("fond"), rgb("contour")), mark[6])
    check("A20 only painted: no outline, no underline", page.get_attribute(Z, "aria-pressed") == "false" and rgb("accent") not in style(page, Z, "box-shadow")[0]
          and style(page, Z + " .legend", "text-decoration-line") == ["none"])
    page.click(Z)
    page.mouse.move(5, 5)
    page.wait_for_timeout(250)
    look = style(page, Z, "background-color", "color", "box-shadow", "outline-style")
    check("A20 selected too: its background, an outline of 2 inside, its name underlined, and the square is still there", look[:3] == [rgb("selection"), rgb("accent"), "%s 0px 0px 0px 2px inset" % rgb("accent")]
          and style(page, Z + " .legend", "text-decoration-line", "text-decoration-thickness", "text-underline-offset") == ["underline", "2px", "4px"]
          and style(page, Z, "background-color", pseudo="::after") == ["rgb(255, 133, 71)"], str(look))
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowLeft")
    ring = style(page, Z, "outline-style", "outline-width", "outline-offset", "outline-color")
    check("A20 with the focus: a light ring outside, besides the rest", ring == ["solid", "2px", "2px", rgb("focus")] and page.evaluate("document.activeElement.dataset.key") == "w"
          and rgb("accent") in style(page, Z, "box-shadow")[0], str(ring))
    page.screenshot(path=os.path.join(out, "u04_light.png"))
    said = {k: page.get_attribute(KEYS % k, "aria-label") for k in ("w", "s", "esc", "e", "enter")}
    check("A20 said as well as shown", said == {"w": "Z, LED orange, FF8547", "s": "S, LED vert, 22C55E", "esc": "Échap, LED éteinte", "e": "E, couleur non définie", "enter": "Entrée, LED bleu, 3B82F6"}, str(said))
    check("the colour of the chosen key, in words", page.inner_text(".card:visible .measure") == "Z · LED #FF8547" and not standing(panel, "colours")["pending"], page.inner_text(".card:visible .measure"))
    page.click("[data-tab=keys]")
    check("the squares only show where lights are looked at, the selection stays", page.locator(".case [data-painted]").count() == 0 and page.get_attribute(Z, "aria-pressed") == "true"
          and page.locator(".case [aria-pressed=true]").count() == 1)

    # ---------------------------------------------------------------- with the keyboard only
    check("one stop for the Tab key in the whole picture", page.locator(".case [tabindex='0']").count() == 1)
    page.focus(KEYS % "f4")
    walk = []
    for key in ("ArrowRight", "ArrowDown", "ArrowDown", "ArrowRight", "ArrowUp", "ArrowUp", "Home", "ArrowLeft", "End", "ArrowDown", "ArrowDown", "ArrowDown", "ArrowDown"):
        page.keyboard.press(key)
        walk.append(page.evaluate("document.activeElement.dataset.key || document.activeElement.dataset.idx"))
    check("the arrows go where they point, whatever the width of the keys", walk == ["f5", "6", "t", "y", "6", "f5", "esc", "esc", "screen", "insert", "delete", "pgup", "up"], str(walk))
    lost = page.evaluate("""async () => {
      const { beside } = await import("/app/keyboard.js"), catalogue = await (await fetch("/api/catalog", { headers: { "X-Token": %s } })).json(), bad = [];
      for (const [name, keys] of Object.entries(catalogue.layouts)) {
        const reached = new Set([keys[0]]), faces = (a, b) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 0.01;
        for (const from of reached) for (const arrow of ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"]) {
          const to = beside(from, arrow, keys);
          if (!to) continue;
          reached.add(to);
          const side = arrow === "ArrowUp" ? -1 : 1;                        // no row with a key above or below is jumped over
          if (/Up|Down/.test(arrow) && keys.some((k) => faces(k, from) && side * (k.y - from.y) > 0.01 && side * (to.y - k.y) > 0.01 && k.h === 1)) bad.push([name, from.id, arrow, to.id]);
        }
        if (reached.size !== keys.length) bad.push([name, keys.length - reached.size]);
      }
      return bad; }""" % json.dumps(server.token))
    check("every key can be reached with them, and no row is jumped over, in both layouts", not lost, str(lost))
    page.focus(KEYS % "enter")
    page.keyboard.press("Enter")
    check("Enter chooses: the ISO key, whose outline follows its shape", page.get_attribute(KEYS % "enter", "aria-pressed") == "true"
          and style(page, KEYS % "enter" + " .edge", "stroke") == [rgb("accent")] and style(page, KEYS % "enter" + " .ring", "stroke") == [rgb("focus")]
          and style(page, KEYS % "enter", "outline-style") == ["none"])
    page.focus("[data-tab=keys]")
    page.keyboard.press("End")
    check("tabs: End goes to the last one and opens it", page.get_attribute("[data-tab=screen]", "aria-selected") == "true" and page.evaluate("document.activeElement.dataset.tab") == "screen"
          and page.get_attribute("#under", "aria-labelledby") == "under-screen")
    page.click(KEYS % "a")
    check("a key chosen from the screen's tab: the keys open", page.get_attribute("[data-tab=keys]", "aria-selected") == "true")
    page.click(".key.display")
    check("the small screen opens the screen's tab", page.get_attribute("[data-tab=screen]", "aria-selected") == "true" and page.get_attribute(".key.display", "aria-pressed") == "true")
    check("Fn has its padlock", page.locator(KEYS % "fn" + " .icon").count() == 1)

    # ================================================================ the standby clock (boards 01 and 30)
    n = len(kb.sent)
    page.click("[data-tab=clock]")
    card = page.inner_text(".clock")
    check("A03 the clock the keyboard has, and its time", "Horloge installée" in card and re.search(r"\b\d\d:\d\d\b", card) and "15 s avant la veille" in card, card)
    check("A03 no theme ready: choose one first", page.is_visible("#sub >> text=Choisir un thème avec horloge") and page.is_hidden("#sub [data-feature=clock] .switch") and page.is_hidden("#sub [value=night]"))
    page.click("#sub >> text=Choisir un thème avec horloge")
    check("that opens the themes", page.get_attribute("[data-tab=theme]", "aria-selected") == "true" and page.locator("[data-theme]:visible").count() == 6)
    page.click("[data-theme=studio]")
    page.wait_for_selector(".tft img:not([hidden])", timeout=15000)
    check("a theme chosen: prepared, waiting, the GIF left alone, nothing sent", until(page, lambda: strip(page).startswith("1 modification en attente Thème · 1")) and "GIF exclu" in page.inner_text("#review-why")
          and page.is_checked("[data-feature=theme] input[value=fr]") and page.is_checked("[data-feature=theme] .check input") and len(kb.sent) == n, page.inner_text("[data-feature=theme]"))
    page.click("[data-tab=clock]")
    check("the keyboard is back, its small screen shows the same picture", page.is_visible(".case") and page.get_attribute(".key.display img", "src") == page.get_attribute(".inspector .tft img", "src"))
    when(page, "document.querySelector('#sub [data-feature=clock] .switch') && !document.querySelector('#sub [data-feature=clock] .switch').closest('[hidden]')", timeout=10000)
    home = page.get_attribute(".inspector .tft img", "src")
    check("the theme's clock, in the words of the theme", "Inclure l’horloge Studio" in page.inner_text("#sub") and page.is_checked("#sub [data-feature=clock] .switch input"))
    page.select_option("[aria-labelledby=clock-idle_s]", "120")
    page.select_option("[aria-labelledby=clock-night]", "21-7")
    ok = until(page, lambda: standing(panel, "clock")["changes"] == 2)
    when(page, "document.querySelector('.strip').textContent.includes('Horloge · 2')", timeout=5000)
    check("board 01: three changes, one for the theme and two for the clock", ok and strip(page) == "3 modifications en attente Thème · 1 Horloge · 2 Voir le détail"
          and page.is_visible("[data-tab=theme] .dot") and page.is_visible("[data-tab=clock] .dot") and style(page, "[data-tab=clock] .dot", "width") == ["4px"], strip(page))
    ok = until(page, lambda: [i for i in panel.items.values() if i["kind"] == "theme"][0]["wanted"].get("clock", {}).get("night_on") == 21)
    item = [i for i in panel.items.values() if i["kind"] == "theme"][0]
    c = resource.Clock(item["layers"]["clock"])
    check("the theme was prepared again with them, once for the last wish", ok and (c.idle_s, c.night_on, c.night_off) == (120, 21, 7), str(item["wanted"]))
    when(page, "(home) => document.querySelector('.inspector .tft img').src !== home", arg=home, timeout=10000)
    page.wait_for_timeout(400)
    page.screenshot(path=os.path.join(out, "u05_clock_day.png"))
    day = page.get_attribute(".inspector .tft img", "src")
    page.click("#sub label:has([value=night])")
    when(page, "(day) => document.querySelector('.inspector .tft img').src !== day", arg=day, timeout=10000)
    page.wait_for_timeout(200)
    page.screenshot(path=os.path.join(out, "u06_clock_night.png"))
    check("A04 the moon of the inspector only changes the preview: not a word to the keyboard", len(kb.sent) == n and kb.showing is None)
    page.click("[data-ck=night]")
    check("A04 the button under the keyboard acts on the keyboard: 04 CB, and nothing else", until(page, lambda: kb.showing is not None) and set(kb.sent[n:]) == {"04 CB"}, str(kb.sent[n:]))
    page.click("[data-ck=hide]")
    until(page, lambda: kb.showing is None)
    kb.set_time(datetime.datetime.now() - datetime.timedelta(hours=3))
    page.click("[data-ck=sync]")
    check("A04 the time is set at once (04 28), still nothing written", until(page, lambda: abs(kb.time_off.total_seconds()) < 5) and any(s.startswith("04 28") for s in kb.sent)
          and not any(s.startswith(("04 38", "04 72")) for s in kb.sent), str(kb.time_off))

    page.select_option("[aria-labelledby=clock-off_s]", "0")
    page.select_option("[aria-labelledby=clock-night]", "0-0")
    check("A03 'never' is accepted for both", until(page, lambda: panel.board.wanted("clock")["off_s"] == 0 and panel.board.wanted("clock")["night_on"] == panel.board.wanted("clock")["night_off"]))
    page.click("#sub [data-feature=clock] .switch")
    when(page, "document.querySelector('#sub').innerText.includes('sera retirée')", timeout=8000)
    check("A03 without the clock: its settings fold, and the page says the one on the keyboard will go", page.is_hidden("[aria-labelledby=clock-idle_s]") and until(page, lambda: not panel.board.wanted("clock")["on"]))
    page.click("#sub [data-do=drop]:visible")
    page.click("dialog [data-do=yes]")
    check("dropped: the clock's changes only", until(page, lambda: not standing(panel, "clock")["pending"]) and standing(panel, "theme")["pending"], str(standing(panel, "clock")))
    until(page, lambda: page.get_attribute("[data-do=review]", "aria-disabled") == "false")
    page.click("[data-do=review]")
    check("the clock goes with the theme: one button for both, that leads to the draft and sends nothing", until(page, lambda: page.is_visible("[data-line=clock]")) and panel.job is None
          and not any(s.startswith(("04 38", "04 72")) for s in kb.sent))
    page.click(".back:visible")
    check("back where we were", page.get_attribute("[data-tab=clock]", "aria-selected") == "true" and page.evaluate("document.activeElement.dataset.do") == "review", page.evaluate("document.activeElement.outerHTML")[:90])
    prepare, begun, tries = panel.prepare_screen, threading.Event(), []

    def broken(*a, **k):
        tries.append(a)
        raise P.CoreError("on purpose", "theme_file")
    panel.prepare_screen = broken
    page.select_option("[aria-labelledby=clock-idle_s]", "120")
    until(page, lambda: tries)
    page.wait_for_timeout(3500)
    check("a theme that cannot be prepared again: tried once, and said under the preview", len(tries) == 1 and page.is_visible(".inspector [role=alert] >> text=Thème incomplet ou invalide"), str(len(tries)))
    panel.prepare_screen = prepare
    page.select_option("[aria-labelledby=clock-idle_s]", "600")
    check("the next change prepares it, and the message goes away", until(page, lambda: next(iter(panel.items.values()))["wanted"]["clock"]["idle_s"] == 600)
          and until(page, lambda: page.is_hidden(".inspector [role=alert] >> text=Thème incomplet ou invalide")))

    def slowly(*a, **k):
        begun.set()
        threading.Event().wait(1)
        return prepare(*a, **k)
    panel.prepare_screen = slowly
    page.select_option("[aria-labelledby=clock-idle_s]", "300")            # prepared again, and dropped before that ends
    until(page, begun.is_set)
    page.click("[data-tab=theme]")
    page.click("[data-feature=theme] [data-do=drop]")
    page.click("dialog [data-do=yes]")
    page.wait_for_timeout(2000)
    panel.prepare_screen = prepare
    check("dropped while it was being prepared again: it does not come back", "theme" not in panel.status()["pending"] and not panel.items, str(panel.status()["pending"]))
    page.click("[data-tab=clock]")
    page.click("#sub [data-do=drop]:visible")
    page.click("dialog [data-do=yes]")
    page.click("[data-tab=theme]")
    check("the theme can be dropped too", until(page, lambda: not panel.status()["pending"]) and until(page, lambda: strip(page) == "") and page.locator("[data-theme][aria-pressed=true]").count() == 0)
    check("dropped for good: no picture of it stays, and the clock asks for a theme again", until(page, lambda: page.is_hidden(".inspector .tft img") and page.is_hidden(".key.display img"))
          and (page.click("[data-tab=clock]") or page.is_visible("#sub >> text=Choisir un thème avec horloge")) and page.is_hidden("#sub [data-feature=clock] .switch"))

    # ================================================================ the list of what is waiting (board 26)
    long = [{"name": "", "steps": [{"t": "down", "code": 4}, {"t": "delay", "ms": 20}, {"t": "up", "code": 4}, {"t": "delay", "ms": 20}] * 400}]
    panel.board.read(["keys", "fnkeys", "macros", "settings"])
    panel.prepare_theme("studio", "fr", boot=True, with_gif=False, layers=panel.wanted_layers())
    panel.board.draft("clock", dict(panel.board.wanted("clock"), idle_s=300, off_s=3600))
    panel.board.draft("fnkeys", {"actions": {"6": {"type": "disabled"}}})
    panel.board.draft("macros", {"macros": long})
    panel.board.draft("settings", dict(panel.board.wanted("settings"), sleep=1, debounce=5))
    when(page, "document.querySelector('.strip strong').textContent.startsWith('5 ')", timeout=8000)
    check("A16 board 26: five features, six changes counted, the macros still to check", strip(page) == "5 fonctions en attente 6 modifications comptées Macros à vérifier Voir le détail", strip(page))
    page.click(".strip .btn")
    lines = [re.sub(r"\s+", " ", b.inner_text()) for b in page.locator(".line:visible").all()]
    check("one line for each thing that is sent on its own", lines == ["Écran TFT Thème · 1 / Horloge · 2 3", "Couche Fn Fn + F5 1",
          "Macros La capacité du clavier est dépassée. Réduis le contenu avant l’envoi. À vérifier", "Réglages Veille et anti-rebond 2"], str(lines))
    check("the title has the focus, the strip closes the list", page.evaluate("document.activeElement.textContent") == "Modifications en attente" and strip(page).endswith("Fermer")
          and "Macros" in page.inner_text(".alerts"))
    page.screenshot(path=os.path.join(out, "u07_waiting.png"))
    check("no button there sends anything", page.locator("main >> text=/^Envoyer/ >> visible=true").count() == 0)
    page.click(".strip .btn")
    check("closed: back where we were, the focus on what opened it", page.get_attribute("[data-tab=screen]", "aria-selected") == "true" and page.evaluate("document.activeElement.closest('.strip') !== null"))
    page.click(".strip .btn")
    page.click("[data-line=macros]")
    check("a line opens the place of its feature, on what was changed", page.inner_text("h1:visible") == "Macros" and page.evaluate("location.hash") == "#macros/01", page.evaluate("location.hash"))
    page.click(".foot:visible [data-do=drop]")
    when(page, "document.querySelector('.strip strong').textContent === '6 modifications en attente'", timeout=8000)
    check("dropped there, it does not wait any more, and the rest still does", not standing(panel, "macros")["pending"] and standing(panel, "fnkeys")["pending"])

    # ================================================================ another keyboard (A13)
    other = keyboard(settings=cfg.build_settings({"sleep": 0, "debounce": 1}))
    n = len(kb.sent)
    page.click("[data-place=settings]")
    usb.plug()
    when(page, "document.querySelector('.link-state').textContent.includes('débranché')", timeout=8000)
    check("unplugged: said at the top and beside the buttons, which wait; what was changed stays", "Branche un clavier" in page.inner_text("[data-role=says]")
          and page.get_attribute("[data-do=send]:visible", "aria-disabled") == "true" and page.input_value(FORM % "sleep" + "select") == "1"
          and "Réglages à vérifier" in strip(page),
          "%s / %s / %s" % (page.inner_text("[data-role=says]"), page.get_attribute("[data-do=send]:visible", "aria-disabled"), strip(page)))
    page.click("[data-do=send]:visible", force=True)
    page.wait_for_timeout(300)
    usb.plug(other)
    when(page, "document.querySelector('.strip').dataset.kind === 'moved'", timeout=10000)
    check("A13 another keyboard: look at what is waiting again, nothing goes by itself", strip(page).startswith("Le clavier a changé Vérifie à nouveau") and WRITTEN not in other.sent and len(kb.sent) == n, strip(page))
    check("A13 read by itself, compared with this one", until(page, lambda: "04 16 x1" in other.sent) and until(page, lambda: standing(panel, "settings")["changes"] == 4)
          and page.input_value(FORM % "sleep" + "select") == "1", str(standing(panel, "settings")))
    page.click(".strip .btn")
    page.click("[data-line=settings]")
    check("once looked at, the strip counts again", until(page, lambda: "modifications en attente" in strip(page) or "en attente" in strip(page)) and page.get_attribute(".strip", "data-kind") == "pending", strip(page))

    # ================================================================ a write that the older interface started
    gate = threading.Event()
    ask = other.write_page

    def write_page(data):
        gate.wait(10)
        ask(data)
    other.write_page = write_page
    gif = panel.prepare_theme("neon", "fr", boot=False, with_gif=True, layers=panel.wanted_layers())
    panel.accept_risk("RISQUE", panel.status()["keyboard"]["key"])
    panel.start_job("theme", gif["id"])
    when(page, "document.querySelector('.strip').dataset.kind === 'writing'", timeout=8000)
    check("a long write: the strip says which step and how far, the buttons wait", re.match(r"Envoi en cours GIF du thème · 0 / \d+ pages Néon Voir le suivi$", strip(page)) and "Un transfert est en cours" in page.inner_text("[data-role=says]")
          and page.get_attribute("[data-do=send]:visible", "aria-disabled") == "true", strip(page))
    gate.set()
    check("the page follows it to its end", until(page, lambda: panel.job.state == "done", 300) and until(page, lambda: page.get_attribute(".strip", "data-kind") == "pending"), "%s %s" % (panel.job.state, strip(page)))

    # ================================================================ the panel stops
    calls = []
    page.on("request", lambda r: calls.append((r.method, r.url.rsplit("/", 1)[1])))
    server.shutdown()
    server.server_close()
    when(page, "document.querySelector('.strip').dataset.kind === 'lost'", timeout=15000)
    kept = page.input_value(FORM % "sleep" + "select")
    check("A22 the panel is gone: said, the last state stays, the buttons wait", strip(page).startswith("Connexion au panneau perdue") and strip(page).endswith("Réessayer") and kept == "1"
          and page.get_attribute("[data-do=send]:visible", "aria-disabled") == "true" and page.inner_text(".link-state").strip() == "Connexion au panneau perdue", strip(page))
    page.click("[data-do=send]:visible", force=True)
    page.click(".strip .btn")
    page.wait_for_timeout(2000)
    check("A22 only the state is asked again, no command is sent a second time", calls and set(calls) == {("GET", "status")}, str(calls))
    page.close()
    panel.close()
    check("nothing the keyboards did not expect", not kb.faults and not other.faults, "%s %s" % (kb.faults, other.faults))

    # ================================================================ before the clock has answered, and without one (A02)
    kb = keyboard(options={"idle_s": 300})                               # not what the panel would show without it
    usb, panel, server = fake.new_panel(kb)                              # nobody greets it until catch_up()
    page = opened(server)
    page.wait_for_timeout(1800)
    names = page.evaluate("[...document.querySelectorAll('button, [role=tab], h2')].filter((e) => e.offsetParent).map((e) => e.innerText)")
    check("A02 the clock has not answered yet: no trace of it", standing(panel, "clock")["status"] == "reading" and not any("orloge" in x for x in names) and page.is_hidden("[data-tab=clock]"), str(names))
    page.focus("[data-tab=theme]")
    page.keyboard.press("End")
    check("A02 nor with the keyboard: End stops at the last tab that shows", page.evaluate("document.activeElement.dataset.tab") == "boot")
    page.keyboard.press("ArrowLeft"), page.keyboard.press("ArrowLeft")

    def ready():
        return next((i["wanted"] for i in panel.items.values() if i["kind"] == "theme"), None)
    page.click("[data-do=see]")
    page.click("[data-theme=studio]")
    check("A02 a theme chosen meanwhile is prepared without it", until(page, lambda: ready() == {}), str(ready()))
    panel.session.catch_up()
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=8000)
    check("A02 it answers: it is there, and the tab that was chosen stays", page.get_attribute("[data-tab=theme]", "aria-selected") == "true" and page.is_visible("[data-theme=studio]"))
    check("and prepared again with it, as this keyboard has it, once it has answered", until(page, lambda: ready().get("clock", {}).get("idle_s") == 300), str(ready()))
    page.click("[data-tab=clock]")
    page.focus("[data-tab=clock]")
    prepared, item = [], next(iter(panel.items))
    page.on("request", lambda r: prepared.append(r.method) if r.url.endswith("/api/screen") else None)
    usb.plug()
    until(page, lambda: "débranché" in page.inner_text(".link-state"))
    usb.plug(kb)
    until(page, lambda: "connecté" in page.inner_text(".link-state"))
    panel.session.catch_up()
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=8000)
    page.wait_for_timeout(300)
    check("unplugged and plugged in again: the clock's tab is back, and the theme that waits is still the same", page.get_attribute("[data-tab=clock]", "aria-selected") == "true"
          and not prepared and item in panel.items, str(prepared))
    page.select_option("[aria-labelledby=clock-idle_s]", "60")
    until(page, lambda: ready().get("clock", {}).get("idle_s") == 60)
    page.focus("[data-tab=clock]")
    usb.plug(keyboard(clock=False))
    page.wait_for_selector("[data-tab=clock]", state="hidden", timeout=8000)
    check("the clock's tab goes with its keyboard: the themes open, the focus follows, and it is said", page.get_attribute("[data-tab=theme]", "aria-selected") == "true"
          and page.evaluate("document.activeElement.dataset.tab") == "theme" and "thèmes" in page.inner_text("[aria-live=polite].unseen") and page.is_hidden(".clock"))
    check("and the theme that waits is prepared again without the clock: this keyboard has none", until(page, lambda: ready() == {}), str(ready()))
    page.goto("http://127.0.0.1:%d/#editor/screen/clock" % server.port)
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    page.wait_for_timeout(300)
    check("A02 V1.20 without the clock firmware: nothing of it anywhere, even asked for by address", page.is_hidden("[data-tab=clock]") and page.is_hidden(".clock")
          and page.get_attribute("[data-tab=theme]", "aria-selected") == "true" and "V1.20" in page.inner_text(".link-state"))
    page.click("[data-place=settings]")
    page.wait_for_timeout(300)
    check("A02 nor in the settings", "orloge" not in page.inner_text("main"))
    page.close()
    server.shutdown()
    panel.close()

    # the same, when the answer of the clock comes to the page before the one that says what is ready
    kb = keyboard(options={"idle_s": 300})
    usb, panel, server = fake.new_panel(kb)
    page, held = opened(server), []
    page.click("[data-do=see]")
    page.route("**/api/features/theme", lambda route: held.append(route))
    page.click("[data-theme=studio]")
    until(page, lambda: ready() == {})
    panel.session.catch_up()
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=8000)
    for route in held:
        route.continue_()
    page.unroute("**/api/features/theme")
    check("A02 whichever comes first: the theme is prepared again with the clock", held and until(page, lambda: ready().get("clock", {}).get("idle_s") == 300), str(ready()))
    page.close()
    server.shutdown()
    panel.close()

    # ================================================================ the other cases of the clock (A03)
    kb = keyboard(installed=False)
    usb, panel, server = fake.new_panel(kb, thread=True)
    bare = os.path.join(panel.user_themes, "bare")
    shutil.copytree(os.path.dirname(th.find("neon").file("home_picture")), bare)
    meta = json.load(open(os.path.join(bare, "theme.json"), encoding="utf-8"))
    meta.pop("clock")
    json.dump(dict(meta, id="bare", name={"en": "Bare", "fr": "Nu"}), open(os.path.join(bare, "theme.json"), "w", encoding="utf-8"))
    page = opened(server)
    page.wait_for_selector("[data-tab=clock]:not([hidden])", timeout=15000)
    check("A03 none installed: said so, only the time can be set", "Aucune horloge installée" in page.inner_text(".clock")
          and [b.get_attribute("aria-disabled") for b in page.locator("[data-ck]").all()] == ["true", "true", "true", "false"])
    n = len(kb.sent)
    page.click("[data-ck=day]", force=True)
    page.wait_for_timeout(300)
    check("A03 a button that waits does nothing", len(kb.sent) == n, str(kb.sent[n:]))
    page.click("[data-tab=theme]")
    page.click("[data-theme=bare]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=15000)
    page.click("[data-tab=clock]")
    check("A03 a theme that has no clock: choose another one", page.is_visible("#sub >> text=Choisir un thème avec horloge") and page.is_hidden("#sub [data-feature=clock] .switch")
          and page.is_hidden("#sub >> text=sera retirée"))
    page.close()
    server.shutdown()
    panel.close()
    kb = keyboard(options={"idle_s": 3600, "off_s": 7200})               # what another program could have set
    usb, panel, server = fake.new_panel(kb, thread=True)
    shutil.copytree(bare, os.path.join(panel.user_themes, "bare"))
    panel.prepare_theme("bare", "fr", boot=False, with_gif=False)
    page = opened(server, "#editor/screen/clock")
    check("A03 a theme without a clock, on a keyboard that has one: it will be taken away, and that is said", page.is_visible("#sub >> text=sera retirée")
          and page.is_visible("#sub >> text=Choisir un thème avec horloge"))
    page.close()
    panel.prepare_theme("studio", "fr", boot=False, with_gif=False)
    page = opened(server, "#editor/screen/clock")
    page.wait_for_selector("#sub [data-feature=clock] .switch", timeout=15000)
    when(page, "document.querySelector('[aria-labelledby=clock-idle_s]').value === '3600'", timeout=8000)
    check("a value that is not in the list is kept as it is", page.eval_on_selector("[aria-labelledby=clock-idle_s]", "e => e.selectedOptions[0].text") == "60 min")
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
    page.select_option("[aria-labelledby=clock-off_s]", "3600")
    page.wait_for_timeout(400)
    check("A03 off when it should show: said under the field, and not given to the panel", page.is_visible("#clock-delay") and "doit suivre" in page.inner_text("#clock-delay") and not sent
          and panel.board.wanted("clock")["off_s"] == 7200 and page.input_value("[aria-labelledby=clock-off_s]") == "3600", str(sent))
    page.select_option("[aria-labelledby=clock-idle_s]", "600")
    check("put right: both go together", until(page, lambda: panel.board.wanted("clock")["idle_s"] == 600) and panel.board.wanted("clock")["off_s"] == 3600 and page.is_hidden("#clock-delay"))
    page.close()

    # ================================================================ no keyboard: what nobody has read is not shown as the keyboard's
    usb.plug()
    until(page, lambda: panel.status()["keyboard"] is None)
    page = opened(server, "#settings")
    check("no keyboard: the settings say that these values are not its own", page.inner_text("[data-role=says]") == "Branche un clavier compatible par câble USB. Ces valeurs ne viennent pas encore du clavier.",
          page.inner_text("[data-role=says]"))
    page.click("[data-place=editor]")
    check("nor is there a clock, although its changes are still waiting", page.is_hidden("[data-tab=clock]") and page.is_hidden(".clock") and standing(panel, "clock")["pending"])
    page.click("[data-tab=light]")
    page.click(KEYS % "w")
    check("and no key is said to be without a colour", page.get_attribute(KEYS % "w", "aria-label") == "Z" and page.inner_text(".card:visible .measure") == "" and "Branche un clavier" in page.inner_text(".foot:visible"),
          page.get_attribute(KEYS % "w", "aria-label"))
    panel.board.draft("settings", dict(panel.board.wanted("settings"), sleep=1))
    until(page, lambda: "Réglages à vérifier" in strip(page))
    page.click(".strip .btn")
    check("the list says why something cannot be counted", page.inner_text("[data-line=settings]").split("\n") == ["Réglages", "À comparer avec le clavier, qui n’est pas encore lu", "À vérifier"],
          page.inner_text("[data-line=settings]"))
    page.screenshot(path=os.path.join(out, "u08_no_keyboard.png"))
    page.close()
    usb.plug(kb)

    # ================================================================ an address that means nothing
    for where in ("#nowhere", "#constructor", "#editor/none", "#editor/screen/none", "#settings/none"):
        page = opened(server, where)
        page.click("[data-place=editor]")
        page.click("[data-tab=screen]")
        shown = page.locator("[role=tab][aria-selected=true]:visible").count(), page.locator(".place:visible").count()
        if shown != (2, 1):
            check("an address that means nothing opens the editor all the same: %s" % where, False, str(shown))
        page.close()
    check("an address that means nothing does no harm", not errors, str(errors))

    # ================================================================ another place, and back by the bar
    page, back = opened(server), {}
    for where in ("#editor/keys/fnkeys/6", "#settings/about", "#editor/light/colours", "#editor/screen/theme"):
        page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
        page.click("[data-place=macros]")
        page.click("[data-place=%s]" % where[1:].split("/")[0])
        back[where] = page.evaluate("location.hash")
    page.click("[data-tab=light]")
    back["#editor/light/colours "] = page.evaluate("location.hash") + " "
    check("what was open in a place still is, and the address says it", all(a == b for a, b in back.items()), str(back))
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("so the page can be loaded again there", page.locator("[data-tab=light][aria-selected=true]:visible").count() == 1 and page.locator("[data-tab=colours][aria-selected=true]:visible").count() == 1)
    page.close()

    # ================================================================ both interfaces open
    panel.draft("theme", None)
    new = opened(server, "#editor/screen/clock")
    old = browser.new_page(viewport={"width": 1180, "height": 860}, locale="fr-FR")
    old.goto("http://127.0.0.1:%d/?ui=1" % server.port)
    old.click("nav button[data-tab=themes]")
    old.click("#theme-list .tcard:has-text('Studio')")
    old.wait_for_selector("#theme-screen img", timeout=20000)
    prepare, asked = panel.prepare_theme, []

    def late(*a, **k):                                                     # long enough for the other page to notice
        threading.Event().wait(2.5)
        return prepare(*a, **k)
    panel.prepare_theme = late
    new.on("request", lambda r: asked.append(r.url) if r.url.endswith("/api/screen") else None)
    old.select_option("#clock-idle", "30")
    new.wait_for_timeout(3500)
    until(new, lambda: next(iter(panel.items.values()))["wanted"]["clock"]["idle_s"] == 30)
    new.wait_for_timeout(1800)
    panel.prepare_theme = prepare
    check("a theme prepared in the older interface is left to it: it can still send what it shows", not asked and old.evaluate("files.theme.id") in panel.items, str(asked))
    check("and the new one shows the same settings", new.input_value("[aria-labelledby=clock-idle_s]") == "30" and "Inclure l’horloge Studio" in new.inner_text("#sub"))
    old.close()
    new.close()

    # ================================================================ every width (A01)
    panel.board.draft("settings", dict(panel.board.wanted("settings"), sleep=1))
    for lang in ("fr-FR", "en-GB"):
        bad = []
        for width, height, zoom in ((1180, 860, 1), (1164, 820, 1), (1120, 860, 1), (1119, 860, 1), (840, 860, 1), (839, 860, 1), (944, 688, 1.25), (500, 860, 1)):
            page = opened(server, "#editor/screen", width, height, lang)
            for where in ("#editor/screen/clock", "#editor/screen/gif", "#editor/screen/theme/local", "#editor/screen/theme/import", "#editor/keys/keys/54", "#editor/keys/fnkeys/6", "#editor/light/colours", "#editor/light/lighting", "#settings/keyboard"):
                page.evaluate("(h) => { location.hash = h; }", where)
                page.wait_for_timeout(120)
                wide = page.evaluate("document.documentElement.scrollWidth > innerWidth || document.body.scrollHeight > innerHeight")
                key = page.evaluate("(() => { const k = document.querySelector('.case [data-key=f1]').getBoundingClientRect(); return k.width; })()")
                if wide or (key and key < T["ciblePx"]["toucheMin"] - 0.1):
                    bad.append((width, where, wide, key))
                cut = page.evaluate("""() => { for (const e of document.querySelectorAll('.unseen')) e.hidden = true; return [...document.querySelectorAll('.bar button, .strip *, .tabs button, .modes button, .btn, .code, .foot *, h1, h2, .row > *')].filter((e) => e.offsetParent && !e.classList.contains('unseen') && !e.closest('.unseen')
                    && e.scrollWidth > e.clientWidth + 1 && e.clientWidth && getComputedStyle(e).display !== 'inline' && !(document.documentElement.dataset.width === 'tall' && e.closest('nav, .tabs')))
                    .map((e) => e.className + ':' + e.textContent.slice(0, 30)); }""")
                if cut:
                    bad.append((width, where, cut))
            send = box(page, "[data-do=send]:visible")
            if not send or send[1] + send[3] > height or send[0] + send[2] > width:
                bad.append((width, "send", send))
            mode = page.get_attribute("html", "data-width")
            if mode != ("two" if width >= 1120 else "over" if width >= 840 else "tall"):
                bad.append((width, mode))
            page.close()
        check("A01 %s: at every width the whole fits, a key is 32 at least, and what sends is in sight" % lang[:2], not bad, str(bad)[:600])

    page = opened(server, "#editor/keys", 1000, 800)
    about = page.locator(".about:visible")
    check("narrow: the inspector is closed, the keyboard has the whole width", page.get_attribute("html", "data-width") == "over" and about.count() == 0 and page.is_visible(".opener")
          and box(page, ".scene")[2] == 1000, str(box(page, ".scene")))
    page.click(KEYS % "d")
    check("a key opens it, over the scene", until(page, lambda: about.count() == 1) and about.locator("h2:visible").inner_text() == "D" and "closer" in page.evaluate("document.activeElement.className"),
          page.evaluate("document.activeElement.outerHTML")[:120])
    page.keyboard.press("Escape")
    check("closed: the focus is back on the key", page.evaluate("document.activeElement.dataset.key") == "d" and until(page, lambda: about.count() == 0))

    # ================================================================ leaving
    asked, waiting = [], panel.status()["pending"]
    page.on("dialog", lambda d: (asked.append(d.type), d.accept()))
    page.click("[data-help]")
    page.click("main [data-older]:visible")
    page.wait_for_selector("#nav button[data-tab=gif]", timeout=15000)
    check("to the older interface: the same window, no question, what is waiting is still there", not asked and waiting and panel.status()["pending"] == waiting, "%s %s" % (asked, panel.status()["pending"]))
    old = [i["id"] for i in panel.items.values()]
    page.click("nav button[data-tab=themes]")
    page.click("#theme-list .tcard:has-text('Studio')")
    page.wait_for_selector("#theme-screen img", timeout=20000)
    item = [i for i in panel.items.values() if i["kind"] == "theme"][0]
    check("the theme chosen again there, as the new one says: prepared with the clock settings that were made here", item["id"] not in old
          and resource.Clock(item["layers"]["clock"]).idle_s == 30 and item["wanted"]["clock"]["off_s"] == 3600, str(item["wanted"]))
    page.click("nav button[data-tab=about]")
    page.click("#new-ui")
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("and back to this one, from its About tab: what is waiting is still there", page.url.split("#")[0] == "http://127.0.0.1:%d/" % server.port and set(waiting) <= set(panel.status()["pending"]), "%s %s" % (page.url, panel.status()["pending"]))
    page.click("[data-place=settings]")
    byes, post = [], P.Handler.do_POST
    asked.clear()
    P.Handler.do_POST = lambda h: (byes.append(h.path) if h.path == "/api/bye" else None, post(h))[1]
    page.goto("about:blank")
    until(page, lambda: byes)
    page.wait_for_timeout(500)
    check("leaving with something waiting: the browser asks, then the panel is told, once, that the page is gone", asked == ["beforeunload"] and byes == ["/api/bye"], "%s %s" % (asked, byes))
    P.Handler.do_POST = post
    browser.close()

server.shutdown()
panel.close()
check("no error in the page, and nothing the keyboard did not expect", not errors and not kb.faults, "%s %s" % (errors[:3], kb.faults[:3]))
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
