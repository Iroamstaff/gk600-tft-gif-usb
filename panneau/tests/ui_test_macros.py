#!/usr/bin/env python3
"""
ui_test_macros.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright), seventh part: the macros (boards 16 to
18), and the way from a key to them and back (board 19). 100 slots whose numbers never move, how much room they take, a macro event after event,
recorded, made by hand or simulated, what is said before one that a key plays goes away, and what is never sent. What is looked at each
time: what the user sees, what the page asked the panel, and what the keyboard received. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_macros.py <out dir> [chrome]
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results, posts = [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. deaf: the blocks it cannot give back."""
    refuses, deaf = None, ()

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if fake.READ[p[1]].name in self.deaf else super()._read(p, n, r)


def opened(where="#macros", width=1180, height=860, locale="fr-FR", **more):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale, **more)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append((r.url.split("/api/", 1)[1], json.loads(r.post_data or "{}"))) if r.method == "POST" and "/api/bye" not in r.url else None)
    page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=100):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def quiet(page, ms=200):
    """Nothing more is on its way to the panel."""
    n = -1
    while n != len(posts):
        n = len(posts)
        page.wait_for_timeout(ms)


def drafts(since, name="macros"):
    return [body["data"] for path, body in posts[since:] if path == "features/%s/draft" % name]


def one(page, since):
    """The macro that is open, in the only change that was sent to the panel since; or how many changes there were."""
    quiet(page)
    got, slot = drafts(since), int(page.evaluate("location.hash").split("/")[1]) - 1
    return brief(got[0]["macros"][slot]["steps"]) if len(got) == 1 else len(got)


def blocks(since, *ops):
    """The blocks the keyboard was asked for (10, 14, 26) or given (11, 15, 27...), in order."""
    return [s for s in kb.sent[since:] if s[3:5] in ops]


ANY = ("11", "13", "15", "17", "23", "27")


def standing(name="macros"):
    return panel.status()["features"][name]


def table():
    """What the panel knows the page has made."""
    return panel.feature_state("macros")["data"]["macros"]


def given(name):
    return panel.feature_state(name)["data"]["actions"]


def text(page, selector):
    """What is written there; "" when there is nothing to be seen."""
    e = page.locator(selector + " >> visible=true")
    return re.sub(r"\s+", " ", e.first.inner_text()).strip() if e.count() else ""


def brief(steps):
    """down 4, 20 ms, up 4... -> [("+", 4, 20), ("-", 4, 10)]: an event, and how long after it."""
    rows, sign = [], {"down": "+", "up": "-", "mdown": "+", "mup": "-"}
    for s in steps:
        if s["t"] == "delay" or s["t"] == "raw" and s["bytes"][6] == "5":
            if not rows or len(rows[-1]) == 3:
                rows.append((None, None))
            rows[-1] += (s.get("ms", s.get("bytes")),)
        else:
            rows.append((sign.get(s["t"], "?"), s.get("code", s.get("button", s.get("bytes")))))
    return rows


def steps(*rows):
    """The other way round."""
    made = []
    for sign, what, ms in rows:
        if sign:
            made.append({"t": "raw", "bytes": what} if sign == "?" else {"t": {"+": "mdown", "-": "mup"}[sign], "button": what} if isinstance(what, str) else {"t": {"+": "down", "-": "up"}[sign], "code": what})
        made.append({"t": "delay", "ms": ms} if isinstance(ms, int) else {"t": "raw", "bytes": ms})
    return made


def press(*codes, ms=20):
    """Pressed one after the other, then released."""
    rows = [("+", c) for c in codes] + [("-", c) for c in reversed(codes)]
    return [r + (ms if i < len(rows) - 1 else 10,) for i, r in enumerate(rows)]


def shown(page):
    """The rows of the macro that is open: ["Ctrl gauche Enfoncer 20 ms", ...]"""
    return page.eval_on_selector_all(".events:not([hidden]) > li", "(all) => all.map((e) => ['kbd', '.pick > span', '[data-part=after]'].map((s) => e.querySelector(s)).filter(Boolean).map((x) => x.textContent).join(' ').replace(/\\s/g, ' '))")


def lines(page):
    """The list: {"01": "Coller 4 événements F6", ...}, and the slots without anything: ["03 Emplacement vide", "Emplacements vides · 05 à 06"...]
    Found and read at once: in a line that was replaced in between, the words would stick together."""
    all_ = page.evaluate("[...document.querySelectorAll('.slots > *')].map((e) => [e.className, e.querySelector('summary') ? e.querySelector('summary').textContent : e.innerText])")
    all_ = [(kind, re.sub(r"\s+", " ", words).strip()) for kind, words in all_]
    return {w[:w.index(" ")]: w[w.index(" ") + 1:] for kind, w in all_ if kind == "line"}, [w for kind, w in all_ if kind == "hole"]


def gauges(page):
    return [re.sub(r"\s", " ", x) for x in page.locator(".gauge .measure").all_inner_texts()]


def put(page, macros, name="macros"):
    """Changed by somebody else than this page; it is shown."""
    panel.board.draft(name, {"macros" if name == "macros" else "actions": macros})
    rev = standing(name)["rev"]
    until(page, lambda: page.evaluate("""async (args) => { const { App } = await import("/app/shell.js"); return !!App && document.documentElement.dataset.ready !== undefined; }""", [name, rev]))
    page.wait_for_timeout(1700)                           # the next time it asks where the panel stands


def sized(used):
    """A table that takes so many bytes: the one of the board, and a long macro in the slot 02."""
    rest = sum(8 + 4 * len(m["steps"]) for m in MACROS if m and m["name"] != "Copier")
    n = (used - 400 - rest - 8) // 4
    long = steps(*[("+" if i % 2 == 0 else "-", 4 + i // 2 % 26, 20) for i in range(n // 2)])
    macros = [m if i != 1 else {"name": "Montage long", "steps": long} for i, m in enumerate(MACROS)]
    assert cfg.macro_bytes(macros) == used, (cfg.macro_bytes(macros), used)
    return macros


def macro(index, mode=0, count=1):
    return {"type": "macro", "index": index, "mode": mode, "count": count}


CTRL, SHIFT, ALT, WIN, ALTGR = 0xE0, 0xE1, 0xE2, 0xE3, 0xE6
C, V, D, W, A = 0x06, 0x19, 0x07, 0x1A, 0x04
ISO = {k["id"]: str(k["idx"]) for k in lay.keys("iso")}
SHOT, OFF = {"type": "key", "mods": 10, "code": 0x16}, {"type": "disabled"}
MAIN = {ISO["f6"]: macro(0), ISO["f8"]: macro(3)}
FNS = {ISO["f5"]: SHOT}
MACROS = [{"name": "Coller", "steps": steps(*press(CTRL, V))}, {"name": "Copier", "steps": steps(*press(CTRL, C))}, None, {"name": "Afficher le Bureau", "steps": steps(*press(WIN, SHIFT, D))},
          None, None, {"name": "Fermer l’onglet", "steps": steps(*press(CTRL, SHIFT, W))}]
SEND, DROP, WHY = ".foot:visible [data-do=send]", ".foot:visible [data-do=drop]", ".foot:visible .hint"
UNDO, REDO, NEW = ".sequences [data-do=undo]", ".sequences [data-do=redo]", "[data-do=new]"
RECORD, STOP, ADD, INSERT, NAME = ".sequence [data-do=record]", ".sequence [data-do=stop]", ".sequence [data-do=add]", "[data-do=insert]", ".named input"
RISE, SINK, REMOVE, SIMULATE, DELETE = ".toolbar [data-do=rise]", ".toolbar [data-do=sink]", ".toolbar [data-do=cut]", "[data-do=simulate]", ".sequences [data-do=delete]"
BAR, GIVE, RETURN, FIRST = ".low .shared", ".low [data-do=give]", ".low [data-do=return]", ".foot:visible [data-do=first]"
TITLE, KEY = ".sequences .inspector h2", ".about h2"
DIALOG = "dialog[open]"
locked = lambda page, selector: page.get_attribute(selector, "aria-disabled") == "true"       # noqa: E731
slot = lambda n: ".slots [data-slot='%d']" % (n - 1)                                            # noqa: E731
row = lambda n, part="pick": ".events > li:nth-child(%d) [data-part=%s]" % (n, part)            # noqa: E731
key = lambda k: ".case [data-key='%s']" % k                                                     # noqa: E731


def choose(page, what, how=None):
    """By hand: what is taken from the list, by the name it has there."""
    page.select_option(".adding select", label=what)
    if how:
        page.check(".adding .seg input[value=%s]" % how)
    page.click(INSERT)


def make(page, *macros):
    """Another table in the keyboard, sent by this panel; the page knows."""
    panel.board.draft("macros", {"macros": list(macros)})
    panel.board.send("macros", {"macros": list(macros)})
    page.wait_for_timeout(1700)


kb = Keyboard(keys=cfg.build_keys(MAIN), fnkeys=cfg.build_keys(FNS), macros=cfg.build_macros(MACROS))
usb, panel, server = fake.new_panel(kb, thread=True)
panel.status()
panel.board.send("macros", {"macros": MACROS})              # from this panel: it knows their names

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ================================================================ nothing was read: nothing can be changed
    usb.plug()
    panel.status()
    page = opened()
    page.wait_for_timeout(300)
    check("without a keyboard: no macro is shown, and no room is said to be left", lines(page) == ({}, []) and gauges(page) == ["–"] * 3 and text(page, ".slots") == "Branche un clavier compatible par câble USB.", "%s %s" % (lines(page), gauges(page)))
    check("nothing can be made nor sent, and it is said why", all(locked(page, b) for b in (NEW, SEND, "[data-do=reread]:visible")) and text(page, WHY) == "Branche un clavier compatible par câble USB." and page.is_hidden(NAME), text(page, WHY))
    since, n = len(kb.sent), len(posts)
    usb.plug(kb)
    check("a keyboard comes: its macros are read, then both layers of its keys", until(page, lambda: lines(page)[0].get("01", "").endswith("F6")) and [p for p in posts[n:] if p[0].endswith("/read")] == [("features/%s/read" % f, {"keep": True}) for f in ("macros", "keys", "fnkeys")]
          and not blocks(since, *ANY), "%s %s" % (posts[n:], lines(page)))

    # ================================================================ board 16
    seen, holes = lines(page)
    check("board 16: each macro with its number, its name, how many events, and the keys that play it", seen == {"01": "Coller 4 événements F6", "02": "Copier 4 événements Non affectée", "04": "Afficher le Bureau 6 événements F8", "07": "Fermer l’onglet 6 événements Non affectée"}, str(seen))
    check("the slots without a macro keep their numbers too", holes == ["03 Emplacement vide", "Emplacements vides · 05 à 06", "Emplacements vides · 08 à 100"] and sorted(int(x) for x in page.eval_on_selector_all("[data-slot]", "(all) => all.map((e) => e.dataset.slot)")) == list(range(100)), str(holes))
    check("the three gauges of the board: 4 / 100, 592 / 3 008, 11 / 48", gauges(page) == ["4 / 100", "592 / 3 008", "11 / 48"] and text(page, ".slots ~ *") == "" and text(page, "header .chip") == "4 utilisées", str(gauges(page)))
    check("and for those who do not see them", page.eval_on_selector_all("[role=meter]", "(all) => all.map((e) => [e.getAttribute('aria-label'), e.getAttribute('aria-valuenow'), e.getAttribute('aria-valuemax')])") == [["Macros", "4", "100"], ["Octets", "592", "3008"], ["Paquets", "11", "48"]])
    page.click(slot(2))
    check("one is open beside the list: its events, each one with the pause after it", text(page, TITLE) == "Séquence 02" and page.input_value(NAME) == "Copier" and shown(page) == ["Ctrl gauche Enfoncer 20 ms", "C Enfoncer 20 ms", "C Relâcher 20 ms", "Ctrl gauche Relâcher 10 ms"]
          and page.evaluate("location.hash") == "#macros/02" and page.locator(".slots [aria-current]").count() == 1, str(shown(page)))
    check("nothing waits: the button says so", locked(page, SEND) and text(page, WHY) == "Rien à envoyer : le clavier a déjà ces macros." and page.locator(".dot:visible").count() == 0, text(page, WHY))
    page.screenshot(path=os.path.join(out, "u01_board16.png"))
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("loaded again: the same one", until(page, lambda: text(page, TITLE) == "Séquence 02" and len(shown(page)) == 4))
    page.click("[data-place=settings]")
    page.click("[data-place=macros]")
    check("the way back to the macros opens the last one", text(page, TITLE) == "Séquence 02" and page.evaluate("location.hash") == "#macros/02")

    # ================================================================ their names
    quiet(page)
    n = len(kb.sent)
    page.fill(NAME, "  Copier   la\tligne ")
    page.keyboard.press("Enter")
    quiet(page)
    check("another name: the keyboard does not keep them, so nothing waits, and the panel knows it already", table()[1]["name"] == "Copier la ligne" and not standing()["pending"] and lines(page)[0]["02"].startswith("Copier la ligne 4") and page.input_value(NAME) == "Copier la ligne" and len(kb.sent) == n,
          "%s %s" % (table()[1]["name"], standing()))
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    usb.plug()
    until(page, lambda: page.is_hidden(NAME))
    usb.plug(kb)
    check("it is still there once the keyboard was unplugged, and read again", until(page, lambda: page.is_visible(NAME) and page.input_value(NAME) == "Copier la ligne", 150), page.input_value(NAME))
    page.fill(NAME, "é" * 60)
    page.keyboard.press("Tab")
    quiet(page)
    long = table()[1]["name"]
    page.fill(NAME, " ")
    page.keyboard.press("Enter")
    quiet(page)
    check("40 letters at most; without a name, it is called by its number", long == "é" * 40 and table()[1]["name"] == "Macro 2" and lines(page)[0]["02"].startswith("Séquence 02 4") and page.get_attribute(NAME, "placeholder") == "Séquence 02", long)
    page.fill(NAME, "Copier")
    page.keyboard.press("Enter")
    quiet(page)

    # ================================================================ the pause after an event
    n = len(posts)
    page.click(row(2, "after"))
    page.keyboard.type("350")
    page.keyboard.press("Enter")
    check("a pause is changed where it is: one change", one(page, n) == [("+", CTRL, 20), ("+", C, 350), ("-", C, 20), ("-", CTRL, 10)] and page.evaluate("document.activeElement.dataset.part") == "after" and shown(page)[1] == "C Enfoncer 350 ms", str(drafts(n)))
    check("it waits: the strip, the destination and the line of the list say so", until(page, lambda: text(page, ".strip").startswith("1 modification en attente Macros · 1")) and page.is_visible("[data-place=macros] .dot") and page.is_visible(slot(2) + " .dot") and not locked(page, SEND)
          and text(page, WHY) == "1 macro modifiée. Remplace la table des macros. La couche Fn sera envoyée séparément.", "%s | %s" % (text(page, ".strip"), text(page, WHY)))
    n, wrong = len(posts), []
    for value in ("9", "65536", "", "12.5", "-20"):
        page.click(row(3, "after")) if not page.locator(".event .code").count() else None
        page.fill(".event .code", value)
        page.keyboard.press("Enter")
        wrong.append((page.get_attribute(".event .code", "aria-invalid"), re.sub(r"\s", " ", text(page, ".event .hint"))))
    page.keyboard.press("Escape")
    check("10 to 65 535 ms: anything else is refused beside it, and changes nothing", wrong == [("true", "Saisis un délai de 10 à 65 535 ms.")] * 5 and one(page, n) == 0 and shown(page)[2] == "C Relâcher 20 ms" and page.evaluate("document.activeElement.dataset.part") == "after", str(wrong))
    ends = []
    for value in ("10", "65535"):
        n = len(posts)
        page.click(row(3, "after"))
        page.fill(".event .code", value)
        page.click(TITLE)
        ends.append(one(page, n)[2])
    check("both ends are pauses like any other, and going away from the field is enough", ends == [("-", C, 10), ("-", C, 65535)] and shown(page)[2] == "C Relâcher 65 535 ms", str(ends))
    for _ in range(3):
        page.keyboard.press("Control+z")
    quiet(page)
    check("Ctrl+Z takes back one gesture at a time, down to what the keyboard has: nothing waits any more", brief(table()[1]["steps"]) == press(CTRL, C) and not standing()["pending"] and shown(page)[1] == "C Enfoncer 20 ms", str(standing()))
    page.click(REDO)
    page.keyboard.press("Control+Shift+z")
    quiet(page)
    check("and Ctrl+Y the other way", [r[2] for r in brief(table()[1]["steps"])] == [20, 350, 10, 10] and not locked(page, REDO))
    page.click(slot(1))
    page.click(UNDO)
    quiet(page)
    check("the way back shows the macro it is about", text(page, TITLE) == "Séquence 02" and page.evaluate("location.hash") == "#macros/02" and [r[2] for r in brief(table()[1]["steps"])] == [20, 350, 20, 10])
    page.click(DROP)
    quiet(page)
    check("back to what the keyboard holds, in one gesture", not standing()["pending"] and brief(table()[1]["steps"]) == press(CTRL, C))

    # ================================================================ events moved, taken away
    page.click(row(2))
    check("a row that is chosen says so, and what can be done with it", page.get_attribute(row(2), "aria-pressed") == "true" and not any(locked(page, b) for b in (RISE, SINK, REMOVE)))
    page.click(row(1))
    top = locked(page, RISE), locked(page, SINK)
    page.keyboard.press("End")
    check("the arrows, Home and End go through the rows; the first one cannot rise, nor the last one sink", top == (True, False) and page.get_attribute(row(4), "aria-pressed") == "true" and (locked(page, RISE), locked(page, SINK)) == (False, True) and page.locator(".events [tabindex='0']").count() == 3)
    page.keyboard.press("Home")
    page.keyboard.press("ArrowDown")
    n = len(posts)
    page.click(SINK)
    check("moved: the event goes with the pause after it, and stays chosen", one(page, n) == [("+", CTRL, 20), ("-", C, 20), ("+", C, 20), ("-", CTRL, 10)] and page.get_attribute(row(3), "aria-pressed") == "true", str(drafts(n)))
    n = len(posts)
    page.click(row(4, "more"))
    menu = page.eval_on_selector_all(".menu button", "(all) => all.map((e) => e.textContent + (e.getAttribute('aria-disabled') === 'true' ? ' (off)' : ''))"), page.evaluate("document.activeElement.textContent")
    page.screenshot(path=os.path.join(out, "u02_menu.png"))
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    check("the menu of a row does the same, with the keyboard only", menu == (["Modifier le délai", "Monter", "Descendre (off)", "Supprimer"], "Modifier le délai") and one(page, n) == [("+", CTRL, 20), ("-", C, 20), ("-", CTRL, 10), ("+", C, 20)]
          and page.evaluate("document.activeElement.dataset.part") == "more" and page.is_hidden(".menu"), "%s %s" % (menu, drafts(n)))
    page.keyboard.press("Enter")
    first = page.is_visible(".menu")
    page.keyboard.press("Escape")
    check("Escape closes it, and the focus is back on its button", first and page.is_hidden(".menu") and page.evaluate("document.activeElement.dataset.part") == "more")
    n = len(posts)
    page.click(row(4))
    page.keyboard.press("Delete")
    page.wait_for_timeout(100)
    page.click(REMOVE)
    quiet(page)
    check("taken away, with the key or with the button: one change each, and the next one is chosen", [len(brief(d["macros"][1]["steps"])) for d in drafts(n)] == [3, 2] and len(shown(page)) == 2 and page.locator(".event [aria-pressed=true]").count() == 1, str(drafts(n)))
    page.click(DROP)
    quiet(page)

    # ================================================================ a new one, by hand
    page.click(NEW)
    check("a new macro: the first number that is free, and nothing waits as long as it has no event", text(page, TITLE) == "Séquence 03" and page.evaluate("document.activeElement === document.querySelector('.named input')") and lines(page)[0]["03"] == "Séquence 03 Emplacement vide" and not standing()["pending"])
    page.keyboard.type("Rafale")
    page.keyboard.press("Enter")
    quiet(page)
    check("its name does not make it one", not standing()["pending"] and lines(page)[0]["03"].startswith("Rafale") and locked(page, DELETE) and text(page, ".sequence").count("Aucun événement") == 1)
    page.click(ADD)
    families = page.eval_on_selector(".adding select", "(s) => [...s.children].map((g) => g.label || g.textContent)")
    check("what can be added: whole shortcuts, what is held, every key, the buttons of the mouse", families == ["Choisir", "Raccourcis prêts", "Touches maintenues", "Lettres", "Chiffres", "Symboles", "Édition et navigation", "F1 à F24", "Pavé numérique", "Souris"] and locked(page, INSERT)
          and page.eval_on_selector(".adding optgroup[label=Souris]", "(g) => [...g.children].map((o) => o.textContent)") == ["Clic gauche", "Clic droit", "Clic milieu"], str(families))
    n, got = len(posts), []
    for what, how in (("Alt Gr", "down"), ("E", "tap"), ("Clic droit", "tap"), ("Alt Gr", "up")):
        choose(page, what, how)
        quiet(page)
        got.append(len(brief(table()[2]["steps"])))
    made = [("+", ALTGR, 10), ("+", 0x08, 20), ("-", 0x08, 10), ("+", "right", 20), ("-", "right", 10), ("-", ALTGR, 10)]
    check("pressed, released, or both; each one after the last, 20 ms between two that are added together", got == [1, 3, 5, 6] and brief(table()[2]["steps"]) == made and table()[2]["name"] == "Rafale" and len(drafts(n)) == 4 and standing()["changes"] == 1, "%s %s" % (got, table()[2]))
    page.click(row(2))
    where = text(page, ".sequence .hint:has-text('iront')")
    page.uncheck(".sequence .check input", force=True)
    n = len(posts)
    choose(page, "Copier (Ctrl+C)")
    check("after the one that is chosen, and it is said; a whole shortcut has no gesture to choose; without the fixed pause, the shortest one", where == "Les nouveaux événements iront après l’événement 2." and one(page, n) == made[:2] + press(CTRL, C, ms=10) + made[2:] and page.is_hidden(".adding .seg"),
          "%s %s" % (where, drafts(n)))
    page.check(".sequence .check input", force=True)
    page.screenshot(path=os.path.join(out, "u03_by_hand.png"))
    check("the other macros have not moved", [bool(m) for m in table()] == [True, True, True, True, False, False, True] and [m and m["name"] for m in table()][3] == "Afficher le Bureau")
    page.keyboard.press("Control+z")
    page.click(DELETE)
    quiet(page)
    check("taken away: no key plays it, so nothing is asked; its slot is free again, and nothing waits", page.locator(DIALOG).count() == 0 and not standing()["pending"] and table() == MACROS and lines(page)[0]["03"].endswith("Emplacement vide"), str(standing()))

    # ================================================================ recorded (board 17)
    page.fill(NAME, "")
    n, sent = len(posts), len(kb.sent)
    page.focus(RECORD)
    page.keyboard.press("Enter")
    check("board 17: it listens, and says how to stop", text(page, ".sequence .slim") == "Capture en cours 0 événements" and "Tape dans cette fenêtre. Échap arrête la capture." in page.inner_text(".sequence"), text(page, ".sequence .slim"))
    for what in ("down", "up"):
        for k in (("ControlLeft", "KeyC") if what == "down" else ("KeyC", "ControlLeft")):
            getattr(page.keyboard, what)(k)
            page.wait_for_timeout(35)
        if what == "down":
            live = text(page, ".sequence .slim"), shown(page), gauges(page)[1], lines(page)[0]["03"], locked(page, SEND), text(page, WHY)
            page.screenshot(path=os.path.join(out, "u04_board17.png"))
    check("each event shows at once, the room it takes too, and nothing can be sent meanwhile", live == ("Capture en cours 2 événements", ["Ctrl gauche Enfoncer 20 ms", "C Enfoncer …"], "616 / 3 008", "Séquence 03 2 événements Non affectée", True, "Arrête la capture pour vérifier la séquence."), str(live))
    check("the panel is not told before it is over", not drafts(n))
    page.keyboard.press("Escape")
    check("Escape stops it, and is not a part of it; nor is the key that began it. All of it is one change", one(page, n) == press(CTRL, C) and page.is_hidden(STOP) and page.evaluate("document.activeElement.dataset.do") == "record" and kb.sent[sent:] == [], str(drafts(n)))
    feet = []
    for listening in (False, True, False):
        if listening:
            page.click(RECORD)
        elif feet:
            page.keyboard.press("Escape")
        feet.append((locked(page, SEND), page.is_hidden(DROP)))
    quiet(page)
    check("what waited already cannot be sent or removed while it listens; afterwards, it can", feet == [(False, False), (True, True), (False, False)] and len(drafts(n)) == 1, str((feet, drafts(n))))
    page.keyboard.press("Control+z")
    quiet(page)
    check("and one Ctrl+Z", not standing()["pending"] and table() == MACROS)

    page.uncheck(".sequence .check input", force=True)
    n = len(posts)
    page.click(RECORD)
    page.evaluate("""() => { const press = (type, code, key, at, more) => { const e = new KeyboardEvent(type, { code, key, bubbles: true, cancelable: true, ...more }); Object.defineProperty(e, "timeStamp", { value: at }); window.dispatchEvent(e); };
        press("keydown", "KeyA", "q", 1000); press("keydown", "KeyA", "q", 1500, { repeat: true }); press("keyup", "KeyA", "q", 1123.4); press("keydown", "Enter", "Enter", 1127); press("keyup", "Enter", "Enter", 99000);
        press("keyup", "Space", " ", 99100); press("keydown", "BrowserBack", "", 99200); press("keyup", "PrintScreen", "PrintScreen", 99300); }""")
    page.click(STOP)
    check("the user's own rhythm, from 10 to 65 535 ms; a key that repeats, one that nobody knows, or the end of one that was already down are not events; Print Screen, which Windows only says at the end, is one",
          one(page, n) == [("+", A, 123), ("-", A, 10), ("+", 0x28, 65535), ("-", 0x28, 300), ("+", 0x46, 10), ("-", 0x46, 10)], str(drafts(n)))
    page.check(".sequence .check input", force=True)
    page.click(DROP)
    quiet(page)
    n = len(posts)
    page.click(RECORD)
    page.evaluate("""() => { const press = (type, code, key, more) => window.dispatchEvent(new KeyboardEvent(type, { code, key, bubbles: true, cancelable: true, ...more }));
        press("keydown", "ControlLeft", "Control", { ctrlKey: true }); press("keydown", "AltRight", "AltGraph", { ctrlKey: true, altKey: true }); press("keydown", "KeyE", "€"); press("keyup", "KeyE", "€");
        press("keyup", "ControlLeft", "Control"); press("keyup", "AltRight", "AltGraph"); }""")
    page.click(STOP)
    check("Alt Gr is Alt Gr, without the Ctrl that Windows adds", one(page, n) == press(ALTGR, 0x08), str(drafts(n)))
    page.click(DROP)
    quiet(page)
    n = len(posts)
    page.focus(RECORD)
    for what in ("down", "down", "up"):                   # held for a while: Windows says it again and again
        getattr(page.keyboard, what)("Enter")
    page.evaluate("""() => { const press = (type, code, key, at, more) => { const e = new KeyboardEvent(type, { code, key, bubbles: true, cancelable: true, ...more }); Object.defineProperty(e, "timeStamp", { value: at }); window.dispatchEvent(e); };
        press("keydown", "ControlLeft", "Control", 1000); press("keydown", "AltRight", "AltGraph", 1400); press("keyup", "AltRight", "AltGraph", 1500); press("keyup", "ControlLeft", "Control", 1600);
        press("keydown", "KeyA", "q", 1700); press("keydown", "KeyA", "q", 1710); press("keyup", "KeyA", "q", 1800); press("keydown", "KeyC", "Process", 1900, { isComposing: true }); press("keyup", "KeyC", "Process", 1950, { isComposing: true }); }""")
    page.click(STOP)
    check("the key that began it is not in it, even held down; a Ctrl that the user pressed before Alt Gr is; a key goes down once; what an input method makes is not a key",
          one(page, n) == [("+", CTRL, 20), ("+", ALTGR, 20), ("-", ALTGR, 20), ("-", CTRL, 20), ("+", A, 20), ("-", A, 10)], str(drafts(n)))
    page.click(DROP)
    quiet(page)
    n = len(posts)
    page.click(RECORD)
    page.keyboard.press("Control+KeyS")
    page.keyboard.press("Control+KeyC")
    asked = page.locator(DIALOG).count()
    page.click(STOP)
    check("Ctrl+S, which saves everywhere else in the page, is recorded like the others", asked == 0 and page.locator(DIALOG).count() == 0 and [r[:2] for r in one(page, n)] == [r[:2] for r in press(CTRL, 0x16) + press(CTRL, C)], "%s %s" % (asked, drafts(n)))
    page.click(DROP)
    quiet(page)
    page.click(RECORD)
    held = page.evaluate("""() => ["F5", "Tab", "Space", "KeyZ", "KeyW"].map((code) => { const e = new KeyboardEvent("keydown", { code, key: code, ctrlKey: code.startsWith("Key"), bubbles: true, cancelable: true }); document.activeElement.dispatchEvent(e); return e.defaultPrevented; })""")
    page.click(STOP)
    page.click(DROP)
    quiet(page)
    page.click(RECORD)
    for k in ("Space", "Enter", "Tab"):
        page.keyboard.press(k)
    going = page.is_visible(STOP) and page.evaluate("document.activeElement.dataset.do") == "stop"
    n = len(posts)
    page.click(STOP)
    check("what is pressed does nothing else, neither here nor in the browser: Enter and Space do not press the button, Tab does not leave it", held == [True] * 5 and going and one(page, n) == [("+", 0x2C, 20), ("-", 0x2C, 20), ("+", 0x28, 20), ("-", 0x28, 20), ("+", 0x2B, 20), ("-", 0x2B, 10)], str(drafts(n)))
    page.click(DROP)
    quiet(page)

    # ---- where it stops by itself
    ways = {
        "the window loses the focus": lambda: page.evaluate("window.dispatchEvent(new Event('blur'))"),
        "another tab": lambda: page.evaluate("(() => { Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange')); delete document.hidden; })()"),
        "something else in the page": lambda: page.focus(NAME),
        "another macro": lambda: page.click(slot(4)),
        "another place": lambda: page.click("[data-place=settings]"),
        "the list of what waits": lambda: page.evaluate("document.querySelector('.strip .btn').click()"),
        "the address": lambda: page.evaluate("location.hash = '#editor/keys'"),
    }
    page.click(slot(7))
    page.click(row(1, "after"))
    page.fill(".event .code", "44")
    page.keyboard.press("Enter")                          # something waits: the strip is there
    ends = {}
    for name, go in ways.items():
        if page.evaluate("location.hash") != "#macros/07" or page.is_hidden(RECORD):
            page.click("[data-place=macros]")
            page.click(slot(7))
        until(page, lambda: page.is_visible(RECORD) and page.is_visible(".strip .btn"))
        before = [r[:2] for r in brief(table()[6]["steps"])]
        page.click(RECORD)
        page.keyboard.down("KeyB")
        go()
        page.wait_for_timeout(150)
        page.keyboard.up("KeyB")
        page.keyboard.press("KeyN")
        quiet(page, 120)
        after = [r[:2] for r in brief(table()[6]["steps"])]
        ends[name] = len(after) == len(before) + 1 and after.count(("+", 0x05)) == before.count(("+", 0x05)) + 1, page.is_hidden(STOP)
    check("A17 it stops by itself: %s. What was pressed before is kept, and nothing after" % ", ".join(ways), all(v == (True, True) for v in ends.values()), str(ends))
    page.click("[data-place=macros]")
    page.click(slot(7))
    page.click(RECORD)
    page.keyboard.press("KeyB")
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    check("and it says so", "La capture s’est arrêtée. Vérifie les touches encore enfoncées." in page.inner_text(".sequence"))
    page.click(RECORD)
    guard = page.evaluate("(() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; })()")
    page.click(STOP)
    page.click(DROP)
    quiet(page)
    page.click(RECORD)
    alone = page.evaluate("(() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; })()")
    page.click(STOP)
    quiet(page)
    over = page.evaluate("(() => { const e = new Event('beforeunload', { cancelable: true }); window.dispatchEvent(e); return e.defaultPrevented; })()")
    check("Ctrl+W, which the browser keeps for itself, asks before the page closes in the middle of it", (guard, alone, over) == (True, True, False), str((guard, alone, over)))
    n = len(posts)
    page.click(RECORD)
    page.keyboard.press("KeyB")
    usb.plug()
    check("A17 unplugged in the middle: it stops, and the macro is kept, with the whole table around it", until(page, lambda: page.is_hidden(STOP)) and until(page, lambda: standing()["pending"]) and [m and (m["name"], len(brief(m["steps"]))) for m in table()] == [("Coller", 4), ("Copier", 4), None, ("Afficher le Bureau", 6), None, None, ("Fermer l’onglet", 8)]
          and until(page, lambda: "La capture s’est arrêtée." in page.inner_text(".sequence")), "%s %s" % ([m and len(m["steps"]) for m in table()], text(page, ".sequence")))
    check("there is no way back to what nobody is sure of", locked(page, UNDO))
    page.click(slot(2))
    page.click(DELETE)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    check("without a keyboard, nobody can say which keys play a macro: both layers are named before it goes", all("%s : ses touches n’ont pas pu être vérifiées. L’une d’elles lance peut-être cette macro." % x in question for x in ("Couche principale", "Couche Fn")), question)
    usb.plug(kb)
    until(page, lambda: standing()["changes"] == 1, 150)
    page.click(DROP)
    quiet(page)
    check("plugged in again, it is compared with what the keyboard holds, and can be dropped", table() == MACROS and not standing()["pending"], str(standing()))

    # ================================================================ keys that stay down
    page.click(slot(2))
    page.click(row(4))
    page.click(REMOVE)
    page.click(ADD)
    choose(page, "Maj gauche", "down")
    quiet(page)
    check("keys left down at the end are named, and it is said on the line of the list too", text(page, ".sequence .alert") == "Touches restées enfoncées à la fin : Ctrl gauche, Maj gauche. Elles peuvent rester actives. Ajouter les relâchements" and page.locator(slot(2) + " strong > .icon").count() == 1
          and not locked(page, SEND), text(page, ".sequence .alert"))
    page.screenshot(path=os.path.join(out, "u05_left_down.png"))
    n = len(posts)
    page.click("[data-do=release]")
    check("one click releases them, the last one first: one change", one(page, n)[-3:] == [("+", SHIFT, 10), ("-", SHIFT, 20), ("-", CTRL, 10)] and page.locator(".sequence .alert:visible").count() == 0 and page.evaluate("document.activeElement.dataset.part") == "pick", str(drafts(n)))
    page.click(DROP)
    quiet(page)

    # ================================================================ what is chosen, and what somebody else changes meanwhile
    page.click(row(2))
    n = len(posts)
    page.click(RECORD)
    page.click(STOP)
    page.click(row(1, "after"))
    page.keyboard.press("Enter")
    quiet(page)
    check("recorded without a key, a pause left as it is: no change, and nothing to go back to", not drafts(n) and page.get_attribute(row(1), "aria-pressed") == "true" and not standing()["pending"], str(drafts(n)))
    page.click(row(2))
    went = []
    for k in ("ArrowUp", "ArrowUp", "End", "ArrowDown", "Home", "ArrowDown"):
        page.keyboard.press(k)
        went.append(page.evaluate("(() => { const all = [...document.querySelectorAll('.events > li')], on = all.filter((e) => e.querySelector('[aria-pressed=true]')); return [on.length, all.indexOf(on[0]) + 1, on[0] && on[0].contains(document.activeElement)]; })()"))
    check("with the arrows, Home and End: one event is always chosen, and the first and the last ones are the ends", went == [[1, i, True] for i in (1, 1, 4, 4, 1, 2)], str(went))
    page.click("[data-place=settings]")
    page.click("[data-place=macros]")
    check("gone somewhere else and back: the same macro, from its beginning, nothing is chosen", text(page, TITLE) == "Séquence 02" and len(shown(page)) == 4 and page.locator(".event [aria-pressed=true]").count() == 0 and locked(page, REMOVE))
    opens = []
    for wrong in ("abc", "300", "0", "2"):
        page.evaluate("(w) => { location.hash = '#macros/' + w; }", wrong)
        page.wait_for_timeout(120)
        opens.append((text(page, TITLE), page.evaluate("location.hash")))
    check("an address that is not the one of a slot: the macro that was open stays, and the address says which one it is", opens == [("Séquence 02", "#macros/02")] * 4, str(opens))
    page.click(SIMULATE)
    page.click("[data-place=settings]")
    page.wait_for_timeout(1100)
    page.click("[data-place=macros]")
    check("a simulation does not go on while the user is somewhere else", text(page, SIMULATE) == "Simuler" and "Simulation terminée" not in page.inner_text(".sequence"))
    page.click("[data-place=settings]")
    page.click(".inspector:visible label:has(input[value=en])")
    page.click("[data-place=macros]")
    english = shown(page)
    page.click("[data-place=settings]")
    page.click(".inspector:visible label:has(input[value=fr])")
    page.click("[data-place=macros]")
    check("in the other language, every line of it is", [x.split(" ")[-3] for x in english] == ["Press", "Press", "Release", "Release"] and shown(page)[0] == "Ctrl gauche Enfoncer 20 ms", str(english))
    page.click(row(4))
    longer = steps(("+", CTRL, 20), ("+", C, 20), ("-", C, 20), ("-", CTRL, 77))
    put(page, MACROS[:1] + [dict(MACROS[1], steps=longer)] + MACROS[2:])
    check("another window changes the event that has the focus: it is shown, still chosen, and the focus is still on it", shown(page)[3].endswith("77 ms") and page.get_attribute(row(4), "aria-pressed") == "true" and page.evaluate("document.activeElement === document.querySelector('.events > li:nth-child(4) [data-part=pick]')"), str(shown(page)))
    page.click(row(1, "after"))
    page.fill(".event .code", "33")
    page.keyboard.press("Enter")
    quiet(page)
    page.click(row(4))
    was = locked(page, UNDO)
    put(page, MACROS[:1] + [dict(MACROS[1], steps=longer[:4])] + MACROS[2:])
    check("or takes it away: nothing is chosen any more; and nobody can go back over what somebody else did", len(shown(page)) == 2 and page.locator(".event [aria-pressed=true]").count() == 0 and locked(page, REMOVE) and (was, locked(page, UNDO)) == (False, True), str(was))
    page.focus(slot(2))
    put(page, MACROS)
    check("the line of a macro is written again: the focus is still on it", text(page, slot(2)).startswith("02 Copier 4 événements") and page.evaluate("document.activeElement.dataset.slot") == "1", page.evaluate("document.activeElement.outerHTML.slice(0, 120)"))
    page.click(NAME)
    page.keyboard.press("End")
    page.keyboard.type(" tout")
    put(page, MACROS[:3] + [dict(MACROS[3], steps=longer)] + MACROS[4:])
    check("the name that is being typed is left alone", page.input_value(NAME) == "Copier tout" and "4 événements" in text(page, slot(4)), "%s %s" % (page.input_value(NAME), text(page, slot(4))))
    n = len(posts)
    page.fill(NAME, "  Copier    le   mot ")
    page.keyboard.press("Enter")
    quiet(page)
    page.fill(NAME, "")
    page.keyboard.press("Enter")
    quiet(page)
    check("a name is written without the spaces that are not needed; without a name, a macro has its number", [d["macros"][1]["name"] for d in drafts(n)] == ["Copier le mot", "Macro 2"] and lines(page)[0]["02"].startswith("Séquence 02 4 événements"), "%s %s" % ([d["macros"][1]["name"] for d in drafts(n)], lines(page)[0]["02"]))
    page.click(DROP)
    quiet(page)

    put(page, MACROS[:3] + [dict(MACROS[3], steps=longer), None, None, dict(MACROS[6], steps=longer)])
    page.click(".strip .btn")
    listed = text(page, "[data-line=macros]")
    page.click("[data-line=macros]")
    check("the list of what waits names them, and leads to the first one", listed == "Macros 04 · Afficher le Bureau / 07 · Fermer l’onglet 2" and page.evaluate("location.hash") == "#macros/04", "%s %s" % (listed, page.evaluate("location.hash")))
    page.click(DROP)
    quiet(page)

    # ---- the way back, with a keyboard that comes and goes
    page.click(slot(2))
    page.click(row(4, "after"))
    page.fill(".event .code", "55")
    page.keyboard.press("Enter")
    quiet(page)
    page.click(RECORD)
    ways = [locked(page, UNDO)]
    page.click(STOP)
    ways.append(locked(page, UNDO))
    page.click(UNDO)
    quiet(page)
    ways.append(locked(page, REDO))
    usb.plug()
    until(page, lambda: page.inner_text(".link-state").startswith("USB débranché"))
    page.wait_for_timeout(200)
    ways.append(locked(page, REDO))
    usb.plug(kb)
    back = until(page, lambda: not locked(page, REDO), 150)
    check("one goes back or forward when nothing is being recorded, and with a keyboard that was read; the same one again, and it can still be done", ways == [True, False, False, True] and back and table() == MACROS and not standing()["pending"], "%s %s" % (ways, back))
    until(page, lambda: not locked(page, "[data-do=reread]:visible"))
    quiet(page, 700)
    n = len(posts)
    page.click("[data-do=reread]:visible")
    until(page, lambda: len(posts) - n >= 3 and not locked(page, "[data-do=reread]:visible"))
    quiet(page)
    check("read again when it is asked for: the macros and both layers, and what waits is kept", sorted(posts[n:]) == sorted(("features/%s/read" % x, {"keep": True}) for x in ("fnkeys", "keys", "macros")), str(posts[n:]))

    # ---- deleted, or not
    page.click(slot(1))
    twice = page.evaluate("(async () => { const b = document.querySelector('.sequences [data-do=delete]'); b.click(); b.click(); await new Promise((go) => setTimeout(go, 500)); return document.querySelectorAll('dialog[open]').length; })()")
    put(page, [dict(MACROS[0], steps=longer)] + MACROS[1:])
    page.click(DIALOG + " [data-do=yes]")
    quiet(page)
    changed = table()[0] and brief(table()[0]["steps"])[-1]
    put(page, MACROS)
    page.click(DELETE)
    page.wait_for_selector(DIALOG)
    page.evaluate("location.hash = '#macros/02'")
    page.wait_for_timeout(200)
    if page.locator(DIALOG).count():
        page.click(DIALOG + " [data-do=yes]")
    quiet(page)
    check("one question, however many clicks; and what it was about is not deleted when it is another macro by then, or another one is open", (twice, changed) == (1, ("-", CTRL, 77)) and table() == MACROS and page.locator(DIALOG).count() == 0, "%s %s %s" % (twice, changed, [bool(m) for m in table()]))
    page.click(slot(7))
    page.click(DELETE)
    quiet(page)
    kept = table() == MACROS[:4], page.input_value(NAME)
    page.click(ADD)
    choose(page, "Copier (Ctrl+C)")
    quiet(page)
    check("deleted: its name stays there for the next one, as long as the page is open", kept == (True, "Fermer l’onglet") and table()[6] and table()[6]["name"] == "Fermer l’onglet", "%s %s" % (kept, table()[4:]))
    page.click(DROP)
    quiet(page)
    keys = {ISO[k]: macro(0) for k in ("f6", "f7", "f9", "f10")}
    panel.board.draft("keys", {"actions": dict(keys, **{ISO["f8"]: macro(3)})})
    check("four keys play it: two are named, and how many more there are", until(page, lambda: lines(page)[0]["01"] == "Coller 4 événements F6 F7 +2"), lines(page)[0]["01"])
    panel.board.draft("keys", None)
    until(page, lambda: lines(page)[0]["01"] == "Coller 4 événements F6")
    put(page, [{"name": "Macro %d" % (i + 1), "steps": steps(("+", A, 20), ("-", A, 10))} for i in range(100)])
    full = locked(page, NEW), page.get_attribute(NEW, "title"), gauges(page)[0]
    page.click(NEW, force=True)
    page.wait_for_timeout(100)
    check("the hundred slots are taken: there is no new one, and it is said", full[0] and "100" in full[1] and full[2] == "100 / 100" and page.evaluate("location.hash") == "#macros/07", str(full))
    page.click(DROP)
    quiet(page)
    page.click(slot(2))

    # ================================================================ the simulation
    n, sent = len(posts), len(kb.sent)
    page.evaluate("""() => { window.lit = []; new MutationObserver(() => { const li = document.querySelector('.event[data-now] .pick'), held = [...document.querySelectorAll('.holding:not([hidden]) kbd')].map((k) => k.textContent).join('+'), now = li && li.textContent + ' | ' + held;
        if (now && window.lit[window.lit.length - 1] !== now) window.lit.push(now); }).observe(document.querySelector('.sequence'), { subtree: true, childList: true, attributes: true }); window.keys = []; for (const t of ['keydown', 'keyup', 'keypress']) window.addEventListener(t, (e) => window.keys.push(e.code), true); }""")
    page.click(SIMULATE)
    page.wait_for_timeout(120)
    running = text(page, SIMULATE), page.locator(".event[data-now]").count()
    done = until(page, lambda: "Simulation terminée." in page.inner_text(".sequence"))
    check("the simulation lights the events one after the other, with what is held down", running == ("Arrêter", 1) and done and page.evaluate("window.lit") == ["Ctrl gaucheEnfoncer | Ctrl gauche", "CEnfoncer | Ctrl gauche+C", "CRelâcher | Ctrl gauche", "Ctrl gaucheRelâcher | "], str(page.evaluate("window.lit")))
    check("it says how long the keyboard takes. Nothing was pressed, nothing asked to the panel, nothing sent", "Sur le clavier, cette séquence dure 60 ms. Rien n’a été envoyé." in re.sub(r"\s", " ", page.inner_text(".sequence")) and page.evaluate("window.keys") == [] and posts[n:] == [] and kb.sent[sent:] == [], str(posts[n:]))
    page.click(SIMULATE)
    page.click(SIMULATE)
    check("stopped with the same button", text(page, SIMULATE) == "Simuler" and page.locator(".event[data-now]").count() == 0 and "Simulation terminée" not in page.inner_text(".sequence"))
    page.click(SIMULATE)
    page.click(slot(4))
    page.wait_for_timeout(300)
    check("or as soon as another macro is opened", text(page, SIMULATE) == "Simuler" and page.locator(".event[data-now]").count() == 0)

    # ================================================================ what this panel does not know, and a pause at the beginning
    ODD = steps(("+", A, 20), ("?", "00000890", 1500), ("?", "000001a0", "00000150"), ("+", "left", 20), ("-", "left", 20), ("-", A, 10))
    make(page, *(MACROS[:1] + [{"name": "Étrange", "steps": ODD}] + MACROS[2:]))
    page.click(slot(2))
    rows_ = shown(page)
    check("an event that this panel does not know is shown in bytes, and says that it cannot be changed", rows_[1:3] == ["00 00 08 90 Événement brut · lecture seule 1 500 ms", "00 00 01 A0 Événement brut · lecture seule 00 00 01 50"] and locked(page, row(3, "after")) and not locked(page, row(2, "after")), str(rows_))
    page.screenshot(path=os.path.join(out, "u06_raw.png"))
    twice = [{"t": "delay", "ms": 30}, {"t": "delay", "ms": 40}]
    kept = page.evaluate("""async (all) => { const { flat, length, rows } = await import("/app/steps.js"), same = (s) => JSON.stringify(flat(rows(s))) === JSON.stringify(s);
        return [all.map(same), ["00000150", "e8030050", "0a000050"].map((bytes) => length({ t: "raw", bytes }))]; }""", [ODD, twice + ODD, ODD[:1] + twice + ODD[1:], ODD + twice, twice, []])
    check("nothing of what was read is lost in the rows, two pauses in a row included; a pause in bytes has its length, the low byte first", kept == [[True] * 6, [65536, 1000, 10]], str(kept))
    n = len(posts)
    page.click(row(2, "after"))
    page.fill(".event .code", "77")
    page.keyboard.press("Enter")
    quiet(page)
    page.click(row(2))
    page.click(REMOVE)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    quiet(page)
    check("it only goes when the user says so: it could not be made again here", question.startswith("Supprimer cet événement brut ?") and "00 00 08 90" in question and len(drafts(n)) == 1 and [r[1] for r in brief(table()[1]["steps"])] == [A, "00000890", "000001a0", "left", "left", A], question)
    sent = len(kb.sent)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    raw = kb.blocks["macros"]
    check("sent with the rest: not one of their bytes has changed", blocks(sent, *ANY) == ["04 15 x11"] and bytes.fromhex("000008904d000050000001a000000150") in raw, raw[440:520].hex())
    page.click(row(2))
    page.click(REMOVE)
    page.click(DIALOG + " [data-do=yes]")
    quiet(page)
    check("agreed: it is gone", [r[1] for r in brief(table()[1]["steps"])] == [A, "000001a0", "left", "left", A])
    make(page, *(MACROS[:1] + [{"name": "Attente", "steps": [{"t": "delay", "ms": 500}] + steps(*press(CTRL, C))}] + MACROS[2:]))
    check("a pause at the very beginning: the keyboard would play nothing, and it is said", shown(page)[0] == "Pause au début 500 ms" and text(page, ".sequence .alert").startswith("Le clavier lit un événement, puis son délai. Avec une pause en premier, il ne joue pas la séquence.") and locked(page, SIMULATE)
          and text(page, slot(2)).startswith("02 Attente 4 événements"), "%s %s" % (shown(page), text(page, ".sequence .alert")))
    page.click(row(2))
    ends = locked(page, RISE), locked(page, SINK), page.get_attribute(row(2, "after"), "aria-label")
    page.click(row(1))
    check("that pause belongs to no event: it is not counted, and stays where it is", ends == (True, False, "Délai après l’événement 1 : 20 ms") and locked(page, RISE) and locked(page, SINK), str(ends))
    page.click("[data-do=lead]")
    quiet(page)
    check("one click takes it away", brief(table()[1]["steps"]) == press(CTRL, C) and page.locator(".sequence .alert:visible").count() == 0)
    make(page, *MACROS)

    # ================================================================ one goes away: who plays it is said first
    page.click(slot(1))
    check("the one that is open says which keys play it", text(page, ".sequences .inspector .hint") == "Utilisée par F6.", text(page, ".sequences .inspector .hint"))
    panel.board.draft("fnkeys", {"actions": dict(FNS, **{ISO["f9"]: macro(0, 1, 3)})})
    panel.board.draft("keys", {"actions": {ISO["f8"]: macro(3), ISO["f7"]: macro(0)}})
    until(page, lambda: "Fn + F9" in text(page, slot(1)) or "+1" in text(page, slot(1)))
    page.click(DELETE)
    question = text(page, DIALOG)
    page.screenshot(path=os.path.join(out, "u07_still_used.png"))
    check("taken away: the keys that play it are named first, in the keyboard as in what waits, and what an empty slot does", question.startswith("Supprimer cette macro ? Séquence 01 · Coller Encore utilisée par") and all(x in question for x in ("F6 (encore dans le clavier)", "F7 (dans ton brouillon)", "Fn + F9 (dans ton brouillon)",
          "peut redémarrer le clavier ou jouer d’autres macros")), question)
    n = len(posts)
    page.keyboard.press("Escape")
    quiet(page)
    check("Escape: nothing changes", not drafts(n) and table() == MACROS)
    page.click(DELETE)
    page.click(DIALOG + " [data-do=other]")
    check("the question leads to one of these keys", until(page, lambda: page.evaluate("location.hash").startswith("#editor/keys/")) and page.locator(DIALOG).count() == 0 and text(page, KEY) in ("F7", "Fn + F9") and not drafts(n), page.evaluate("location.hash"))
    page.click("[data-place=macros]")
    page.click(DELETE)
    page.click(DIALOG + " [data-do=yes]")
    quiet(page)
    check("agreed: the slot is empty, and every other macro keeps its number", table() == [None] + MACROS[1:] and lines(page)[0]["02"].startswith("Copier") and lines(page)[0]["04"].startswith("Afficher"), str(table())[:200])
    check("as long as a key plays it, it is said where it can be seen", "Emplacement vide, encore lancé par une touche" in lines(page)[0]["01"] and text(page, WHY).startswith("L’emplacement 01 est vide, mais il est encore lancé par") and not locked(page, SEND), "%s | %s" % (lines(page)[0]["01"], text(page, WHY)))
    page.click(NEW)
    check("a new macro does not go there: a key would play it without anybody having said so", text(page, TITLE) == "Séquence 03")
    for name in ("keys", "fnkeys"):
        panel.board.draft(name, None)
    sent = len(kb.sent)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    check("sent all the same when the user wants it: FF FF FF FF there, like MSI's software", blocks(sent, *ANY) == ["04 15 x10"] and kb.blocks["macros"][:4] == b"\xff" * 4 and kb.blocks["macros"][4:8] != b"\xff" * 4, kb.blocks["macros"][:16].hex())
    check("and it is still said afterwards: a key of the keyboard plays that slot", until(page, lambda: text(page, WHY) == "L’emplacement 01 est vide, mais il est encore lancé par F6. Change cette affectation : elle peut redémarrer le clavier.") and page.locator(slot(1) + " strong > .icon").count() == 1, text(page, WHY))
    make(page, *MACROS)
    page.click(slot(2))
    n = len(posts)
    page.click(row(1))
    for _ in range(4):
        page.click(REMOVE)
        page.wait_for_timeout(80)
    quiet(page)
    check("its last event taken away, there is no macro any more; no key plays this one: nothing is asked", table()[1] is None and len(table()) == 7 and page.locator(DIALOG).count() == 0 and page.evaluate("document.activeElement.dataset.do") == "record", str(table()[1]))
    page.click(DROP)
    quiet(page)
    page.click(slot(1))
    page.click(row(1))
    for _ in range(3):
        page.click(REMOVE)
        page.wait_for_timeout(80)
    page.click(REMOVE)
    check("but it is for one that a key plays", text(page, DIALOG).startswith("Supprimer cette macro ? Séquence 01 · Coller Encore utilisée par F6."), text(page, DIALOG))
    page.click(DIALOG + " [data-do=no]")
    quiet(page)
    check("no: its last event is still there, and still chosen", len(brief(table()[0]["steps"])) == 1 and len(shown(page)) == 1 and page.get_attribute(row(1), "aria-pressed") == "true")
    page.click(DROP)
    quiet(page)

    # ---- a layer that nobody could read
    first_kb, kb = kb, Keyboard(keys=cfg.build_keys({}), macros=cfg.build_macros(MACROS))
    kb.deaf = ("fnkeys",)
    usb.plug(kb)
    check("another keyboard, that does not give its Fn layer back: it is said that some keys are not known", until(page, lambda: "Couche Fn : touches non vérifiées." in page.inner_text(".sequences .inspector"), 150) and lines(page)[0]["02"].endswith("À vérifier"), text(page, ".sequences .inspector"))
    page.click(slot(2))
    page.click(DELETE)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=yes]")
    quiet(page)
    check("then nothing goes without a question, even when no key is known to play it", "Couche Fn : ses touches n’ont pas pu être vérifiées. L’une d’elles lance peut-être cette macro." in question and "Couche principale" not in question and "Encore utilisée" not in question and table()[1] is None, question)
    page.click(DROP)
    quiet(page)
    other_kb, kb = kb, first_kb
    usb.plug(kb)
    until(page, lambda: lines(page)[0].get("01", "").endswith("F6"), 150)

    # ---- the keys are not read yet
    slow, held, fails = Keyboard(keys=cfg.build_keys({ISO["f7"]: macro(1)}), macros=cfg.build_macros([None] + MACROS[1:])), [], []
    page.route(re.compile("/api/features/(keys|fnkeys)$"), lambda r: held.append(r))
    usb.plug(slow)
    until(page, lambda: "Emplacement vide" in lines(page)[0].get("01", "") and held, 150)
    page.wait_for_timeout(200)
    whose = text(page, ".sequences .inspector .hint")
    check("another keyboard is there, and the page only has the keys of the last one: nobody knows yet who plays its macros", "Couche principale : touches non vérifiées." in whose and "Couche Fn : touches non vérifiées." in whose and "Utilisée par" not in whose, whose)
    for r in held:
        r.continue_()
    page.unroute(re.compile("/api/features/(keys|fnkeys)$"))
    page.goto("about:blank")
    held.clear()
    for _ in range(2):
        usb.plug()
        panel.status()
        usb.plug(slow)
        panel.status()
    gate = []
    page.route(re.compile("/api/features/(keys|fnkeys)/read$"), lambda r: r.continue_() if gate else held.append(r))
    page.goto("http://127.0.0.1:%d/#macros" % server.port)
    first = until(page, lambda: text(page, TITLE) == "Séquence 02", 150), page.evaluate("location.hash")
    check("opened without saying which one: the first slot that has a macro", first == (True, "#macros/02"), "%s %s" % (first, text(page, TITLE)))
    until(page, lambda: len(held) > 0)
    page.click(DELETE)
    page.wait_for_timeout(500)
    early = page.locator(DIALOG).count()
    gate.append("open")
    for r in held:
        r.continue_()
    page.wait_for_selector(DIALOG, timeout=15000)
    page.unroute(re.compile("/api/features/(keys|fnkeys)/read$"))
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    check("deleted before the keys are read: they are read first, then the question names the one that plays it", early == 0 and "Encore utilisée par F7" in question and "vérifiées" not in question, "%s %s" % (early, question))
    usb.plug()
    panel.status()
    until(page, lambda: page.inner_text(".link-state").startswith("USB débranché"))

    def once(r):
        if fails:
            r.continue_()
        else:
            fails.append(r.request.url)
            r.fulfill(status=400, content_type="application/json", body='{"ok": false, "error": "timeout", "detail": ""}')
    page.route(re.compile("/api/features/keys/read$"), once)
    usb.plug(slow)
    until(page, lambda: fails and not locked(page, DELETE), 200)
    page.click(DELETE)
    page.wait_for_selector(DIALOG, timeout=15000)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    check("their first read went wrong: they are read once more before anything is said of them", len(fails) == 1 and "Encore utilisée par F7" in question and "vérifiées" not in question, question)
    page.unroute(re.compile("/api/features/keys/read$"))
    usb.plug(kb)
    until(page, lambda: lines(page)[0].get("01", "").endswith("F6"), 150)
    quiet(page)

    # ================================================================ how much room there is (board 18)
    seen, red = {}, []
    for used in (3008, 3016, 3024):
        put(page, sized(used))
        until(page, lambda: gauges(page)[1].startswith("3 0"))
        page.wait_for_timeout(150)
        seen[used] = gauges(page), locked(page, SEND), text(page, ".low .alert strong"), text(page, WHY)
        red.append(page.locator(".gauge[data-over]").count())
        if used == 3008:
            sent = len(kb.sent)
            page.click(SEND)
            until(page, lambda: not standing()["pending"])
            seen["sent"] = blocks(sent, *ANY)
        if used == 3024:
            page.screenshot(path=os.path.join(out, "u08_board18.png"))
    check("S3 3 008 bytes and 48 packets: it is sent, whole", seen[3008][:3] == (["4 / 100", "3 008 / 3 008", "48 / 48"], False, "") and seen["sent"] == ["04 15 x48"], "%s %s" % (seen[3008], seen["sent"]))
    check("S3 8 bytes more, the 49th packet: it cannot be sent", seen[3016] == (["4 / 100", "3 016 / 3 008", "49 / 48"], True, "Limite dépassée de 8 octets", "Dépassement de la capacité du clavier."), str(seen[3016]))
    check("board 18: 3 024 bytes, 16 too many, and why it matters", seen[3024] == (["4 / 100", "3 024 / 3 008", "49 / 48"], True, "Limite dépassée de 16 octets", "Dépassement de la capacité du clavier.") and "Le 49ᵉ paquet endommagerait la couche Fn." in text(page, ".low .alert"), str(seen[3024]))
    check("the two gauges that go over are marked, and only then", red == [0, 2, 2], str(red))
    page.click(slot(2))
    check("nothing more can be recorded or simulated; what is there can still be changed", locked(page, RECORD) and locked(page, SIMULATE) and not locked(page, ADD) and page.eval_on_selector(".gauge:nth-child(2) i", "(e) => e.getBoundingClientRect().width / e.parentElement.getBoundingClientRect().width") == 1)
    sent = len(kb.sent)
    page.click(SEND, force=True)
    quiet(page)
    refused = 0
    try:
        panel.board.send("macros")
    except Exception as e:  # noqa: BLE001
        refused = getattr(e, "code", str(e))
    check("S3 the button does nothing, and the panel refuses too: not a byte goes to the keyboard", not blocks(sent, *ANY) and refused == "too_long" and standing()["pending"], str(refused))
    check("the strip says it, and leads to the macro", until(page, lambda: text(page, ".strip") == "Macros en attente Total à vérifier Capacité dépassée Corriger"), text(page, ".strip"))
    page.click("[data-place=settings]")
    page.click(".strip .btn")
    check("from anywhere", page.evaluate("location.hash") == "#macros/02" and text(page, TITLE) == "Séquence 02")
    page.click(slot(1))
    page.click(slot(2))
    page.click(row(1))
    n = len(posts)
    page.click(REMOVE)
    page.wait_for_timeout(80)
    page.click(REMOVE)
    quiet(page)
    check("two events less, and it can go again", gauges(page)[1:] == ["3 008 / 3 008", "48 / 48"] and not locked(page, SEND) and page.locator(".low .alert:visible").count() == 0, str(gauges(page)))
    put(page, MACROS + [None] * 93 + [{"name": "De trop", "steps": steps(*press(A))}])
    check("S3 a macro after the hundredth slot (a table made elsewhere): shown, and nothing can be sent", locked(page, SEND) and text(page, ".low .alert strong") == "Macro au-delà de l’emplacement 100" and lines(page)[0]["101"].startswith("De trop") and gauges(page)[0] == "5 / 100", "%s %s" % (text(page, ".low .alert"), gauges(page)))
    page.click(slot(101))
    page.click(DELETE)
    quiet(page)
    check("it can only be taken away: then nothing waits any more", table() == MACROS and page.locator(".low .alert:visible").count() == 0 and "101" not in lines(page)[0], str(len(table())))
    make(page, *sized(3000))
    page.click(slot(1))
    page.click(RECORD)
    for k in ("KeyA", "KeyB", "KeyD"):
        page.keyboard.press(k)
        page.wait_for_timeout(80)
    check("S3 no room left while it records: it stops by itself, and says why", until(page, lambda: page.is_hidden(STOP)) and "La capture s’est arrêtée : il n’y a plus de place dans le clavier." in page.inner_text(".sequence") and locked(page, SEND) and gauges(page)[2] == "49 / 48", "%s %s" % (gauges(page), text(page, ".sequence")))
    page.click(DROP)
    quiet(page)
    make(page, *MACROS)
    page.route("**/api/config/bytes", lambda r: r.abort())
    page.click(row(1, "after"))
    page.fill(".event .code", "33")
    page.keyboard.press("Enter")
    check("S3 the room cannot be counted: nothing is sent as long as nobody knows", until(page, lambda: text(page, WHY) == "Capacité à vérifier. Le panneau réessaie.") and locked(page, SEND) and gauges(page)[1:] == ["– / 3 008", "– / 48"], "%s %s" % (text(page, WHY), gauges(page)))
    page.unroute("**/api/config/bytes")
    check("then it is", until(page, lambda: not locked(page, SEND)) and gauges(page)[1] == "592 / 3 008")
    errors[:] = [e for e in errors if "ERR_FAILED" not in e]

    # ================================================================ sent
    others = {name: raw for name, raw in kb.blocks.items() if name != "macros"}
    sent = len(kb.sent)
    kb.refuses = "macros"
    page.click(SEND)
    check("refused by the keyboard: it is said, and what was changed is still there", until(page, lambda: page.get_attribute(".strip", "data-kind") == "failed") and text(page, WHY).startswith("L’écriture n’a pas été confirmée.") and brief(table()[0]["steps"])[0] == ("+", CTRL, 33), text(page, WHY))
    panel.session.retry_after = 0.0
    until(page, lambda: standing()["changes"] == 1, 100)
    sent = len(kb.sent)
    page.click(SEND)
    check("sent: one write, checked, and nothing else in the keyboard has moved", until(page, lambda: text(page, WHY) == "Envoyé, et relu à l’identique par le clavier.") and blocks(sent, *ANY) == ["04 15 x11"] and {n: r for n, r in kb.blocks.items() if n != "macros"} == others
          and kb.blocks["macros"] == cfg.build_macros([dict(MACROS[0], steps=steps(("+", CTRL, 33), *press(CTRL, V)[1:]))] + MACROS[1:]), "%s %s" % (text(page, WHY), blocks(sent, *ANY)))
    make(page, *MACROS)

    # ================================================================ from a key, and back (board 19)
    page.click("[data-place=editor]")
    page.click("#under-keys")
    page.click("#layer-fnkeys")
    page.click(key("f5"))
    page.select_option(".inspector [aria-labelledby=fnkeys-kind]", "macro")
    page.click("[data-do=macros]:visible")
    bar = "Depuis la couche Fn Retrouve ta touche et choisis le mode de lecture dans l’éditeur. Retour sans affecter Choisir pour Fn + F5"
    check("board 16: from a key, a bar says where the user comes from, and how to go back", text(page, BAR) == bar and page.evaluate("document.activeElement.dataset.slot") == "0", text(page, BAR))
    page.click(NEW)
    check("an empty macro cannot be given to a key", locked(page, GIVE) and "Cette séquence est vide." in text(page, BAR), text(page, BAR))
    page.click(slot(2))
    check("the one that is open says that it is to be given", lines(page)[0]["02"].endswith("À affecter") and not locked(page, GIVE))
    page.screenshot(path=os.path.join(out, "u09_from_a_key.png"))
    page.click(RECORD)
    stopped = locked(page, GIVE), "Arrête la capture" in text(page, BAR), locked(page, UNDO)
    page.click(STOP)
    check("nor as long as something is being recorded", stopped == (True, True, True) and not locked(page, GIVE), str(stopped))
    n, sent = len(posts), len(kb.sent)
    page.click(GIVE)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("board 19: back to the key, that plays it once from now on. One change in its layer, nothing sent", given("fnkeys") == dict(FNS, **{ISO["f5"]: macro(1)}) and [p for p, _ in posts[n:]] == ["features/fnkeys/draft"] and not blocks(sent, *ANY) and standing("fnkeys")["changes"] == 1 and not standing("keys")["pending"],
          "%s %s" % (given("fnkeys"), posts[n:]))
    check("the same layer, the same key, and the focus on it; where the user comes from is said", page.evaluate("location.hash") == "#editor/keys/fnkeys/" + ISO["f5"] and page.evaluate("document.activeElement.dataset.key") == "f5" and text(page, KEY) == "Fn + F5" and text(page, ".came") == "Retour de l’éditeur de macros")
    check("the keyboard has this macro: the layer can go", page.is_visible(SEND) and not locked(page, SEND) and page.is_hidden(FIRST))
    page.keyboard.press("Control+z")
    quiet(page)
    check("one Ctrl+Z gives the key what it had", given("fnkeys") == FNS and not standing("fnkeys")["pending"])
    page.click(key("f7"))
    page.click(key("f5"))
    check("another key, and that is not said any more", text(page, ".came") == "")

    panel.board.draft("fnkeys", {"actions": {ISO["f5"]: macro(0, 1, 5)}})
    until(page, lambda: "Coller 01" in text(page, ".does"))
    page.click("[data-do=macros]:visible")
    same = page.evaluate("location.hash"), text(page, BAR)
    page.click(slot(4))
    n = len(posts)
    page.click(RETURN)
    quiet(page)
    check("back without giving anything: nothing changes, and the focus is on the key", same[0] == "#macros/01" and "Revenir à Fn + F5" in same[1] and "Retour sans affecter" not in same[1] and not drafts(n, "fnkeys") and given("fnkeys")[ISO["f5"]] == macro(0, 1, 5) and page.evaluate("document.activeElement.dataset.key") == "f5",
          "%s %s" % (same, given("fnkeys")))
    page.click("[data-do=macros]:visible")
    page.click(slot(4))
    page.click(GIVE)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("a key that already played a macro keeps the way it plays it", given("fnkeys")[ISO["f5"]] == macro(3, 1, 5), str(given("fnkeys")))
    page.click("[data-do=macros]:visible")
    page.click("[data-place=profiles]")
    page.click("[data-place=macros]")
    check("the bar is only there for somebody who comes from a key", page.is_hidden(BAR))
    page.click("[data-place=editor]")
    page.click(DROP)
    quiet(page)

    # ---- what changed meanwhile
    seen = page.evaluate("""async () => { const { Macros } = await import("/app/macros.js"), one = { type: "disabled" }, state = { unread: false, readable: true, pending: false, data: { actions: { 6: one } } };
        const app = { layout: "fr", status: { keyboard: { plug: 3 } }, features: { views: new Map([["fnkeys", { state }]]), here: () => app.status.keyboard !== null } }, m = Object.assign(new Macros(app), { from: { layer: "fnkeys", key: 6, action: { ...one }, plug: 3, layout: "fr" } });
        const now = [m.differs], look = (change) => { change(); now.push(m.differs); };
        look(() => { app.layout = "us"; }); look(() => { app.layout = "fr"; app.status.keyboard.plug = 4; }); look(() => { app.status.keyboard.plug = 3; state.data.actions[6] = { type: "media", code: 205 }; }); look(() => { delete state.data.actions[6]; });
        look(() => { state.unread = true; }); look(() => { app.status.keyboard = null; }); return now; }""")
    check("before a key gets a macro: the layout, the plug, what the key does and its layer are compared with what they were", seen == ["", "layout", "plug", "action", "action", "unread", "unread"], str(seen))

    def leave_from_f5():
        page.click("[data-place=editor]")
        page.click("#layer-fnkeys")
        page.click(key("f5"))
        if page.input_value(".inspector [aria-labelledby=fnkeys-kind]") != "macro":
            page.select_option(".inspector [aria-labelledby=fnkeys-kind]", "macro")
        page.click("[data-do=macros]:visible")
        page.click(slot(2))

    leave_from_f5()
    panel.board.draft("fnkeys", {"actions": {ISO["f5"]: OFF}})
    n = len(posts)
    page.click(GIVE)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    quiet(page)
    check("the key does something else since: the user is asked, and no leaves it as it is", question.startswith("La touche a changé entre-temps Fn + F5 ne fait plus la même chose qu’à ton départ. Action actuelle de Fn + F5 : Désactivée.") and page.evaluate("location.hash") == "#macros/02" and given("fnkeys") == {ISO["f5"]: OFF} and not drafts(n, "fnkeys"), question)
    page.click(GIVE)
    page.click(DIALOG + " [data-do=yes]")
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("yes gives it", given("fnkeys") == {ISO["f5"]: macro(1)})
    page.click(DROP)
    quiet(page)
    leave_from_f5()
    usb.plug()
    until(page, lambda: page.inner_text(".link-state").startswith("USB débranché"))
    page.click(GIVE)
    quiet(page)
    gone = text(page, BAR), page.evaluate("location.hash")
    usb.plug(kb)
    until(page, lambda: not panel.feature_state("fnkeys")["unread"], 150)
    until(page, lambda: not locked(page, GIVE) and "n’est pas lue" not in text(page, BAR), 60)
    page.click(GIVE)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=yes]")
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("the keyboard left: the key waits until its layer is read again; then, another plug, and the user is asked", gone[1] == "#macros/02" and "débranché ou remplacé depuis que tu as quitté Fn + F5" in question and given("fnkeys") == {ISO["f5"]: macro(1)}, "%s %s %s" % (gone, question, given("fnkeys")))
    page.click(DROP)
    quiet(page)
    leave_from_f5()
    page.evaluate("import('/app/macros.js')")
    page.click("[data-place=settings]")
    page.click(".seg:visible label:has-text('QWERTY')")
    page.click("[data-place=macros]")
    check("another layout is another place: the bar is gone, and the names follow", page.is_hidden(BAR) and shown(page)[1] == "C Enfoncer 20 ms")
    page.click("[data-place=settings]")
    page.click(".seg:visible label:has-text('AZERTY')")

    # ---- a macro that has to go first
    page.click("[data-place=macros]")
    page.click(slot(2))
    page.click(row(2, "after"))
    page.fill(".event .code", "80")
    page.keyboard.press("Enter")
    quiet(page)
    leave_from_f5()
    page.click(GIVE)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("board 19: the macro waits too, so the layer cannot go: the button leads to the macros", page.is_hidden(SEND) and text(page, FIRST) == "Revenir aux macros" and text(page, ".about .alert").startswith("Macro à envoyer") and until(page, lambda: text(page, ".strip").startswith("2 modifications en attente Couche Fn · 1 Macros · 1")), text(page, ".strip"))
    page.screenshot(path=os.path.join(out, "u10_board19.png"))
    sent = len(kb.sent)
    page.click(FIRST)
    waits = page.evaluate("location.hash"), text(page, BAR)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    until(page, lambda: "Le clavier a cette séquence" in text(page, BAR))
    after = text(page, BAR), blocks(sent, *ANY), standing("fnkeys")["pending"]
    page.click(GIVE)
    until(page, lambda: page.is_visible(SEND) and page.evaluate("location.hash").startswith("#editor/"))
    check("there, the macro goes first; then back to the key, whose layer still waits: nothing went by itself", waits == ("#macros/02", "Depuis la couche Fn Envoie d’abord les macros : Fn + F5 attend cette séquence. Revenir à Fn + F5") and after[1:] == (["04 15 x11"], True) and until(page, lambda: not locked(page, SEND)), "%s %s" % (waits, after))
    page.click(SEND)
    check("and the layer after it", until(page, lambda: not standing("fnkeys")["pending"]) and blocks(sent, *ANY) == ["04 15 x11", "04 27 x9"], str(blocks(sent, *ANY)))
    put(page, sized(3024))
    page.click(key("f7"))
    page.select_option(".inspector [aria-labelledby=fnkeys-kind]", "macro")
    slots_ = page.eval_on_selector(".inspector [aria-labelledby=fnkeys-slot]", "(s) => [...s.querySelectorAll('option')].filter((o) => o.value !== '').slice(0, 5).map((o) => o.textContent + (o.disabled ? ' (off)' : ''))")
    check("S3 too many of them: the one that waits cannot be given to a key, the others can", slots_[:2] == ["01 · Coller", "02 · Montage long · ne tient pas dans le clavier (off)"] or slots_[1] == "02 · Montage long · ne tient pas dans le clavier (off)", str(slots_))
    page.click("[data-do=macros]:visible")
    page.click(slot(2))
    check("nor from their own place", locked(page, GIVE) and "Capacité dépassée." in text(page, BAR), text(page, BAR))
    panel.board.draft("macros", None)
    page.close()

    # ================================================================ narrower windows, in English
    page = opened("#macros", 1000, 800, "en-GB")
    until(page, lambda: "01" in lines(page)[0])
    page.click(slot(4))
    check("narrow: a macro opens over the list, and the focus goes there", until(page, lambda: page.is_visible(NAME)) and text(page, TITLE) == "Sequence 04" and "closer" in page.evaluate("document.activeElement.className") and gauges(page)[1] == "592 / 3,008", "%s %s" % (text(page, TITLE), gauges(page)))
    page.screenshot(path=os.path.join(out, "u11_narrow_en.png"))
    page.click(row(1, "after"))
    page.keyboard.press("Escape")
    check("Escape in the field of a pause only leaves that field", page.is_visible(NAME) and page.locator(".event .code").count() == 0 and page.evaluate("document.activeElement.dataset.part") == "after", page.evaluate("document.activeElement.outerHTML.slice(0, 120)"))
    page.keyboard.press("Escape")
    check("Escape closes it, and gives the focus back to its line", until(page, lambda: page.is_hidden(NAME)) and page.evaluate("document.activeElement.dataset.slot") == "3")
    page.click(NEW)
    check("a new one opens it too, on its name", until(page, lambda: page.is_visible(NAME)) and text(page, TITLE) == "Sequence 03" and page.evaluate("document.activeElement === document.querySelector('.named input')"))
    page.close()
    bad = []
    for width in (1400, 1180, 1121, 1119, 1000, 841, 839, 700):
        page = opened("#macros/02", width, 860, "fr-FR" if width % 2 else "en-GB")
        until(page, lambda: "02" in lines(page)[0])
        for state in ("", "add"):
            if state and page.is_visible(ADD):
                page.click(ADD)
            wide = page.evaluate("""() => { const w = document.documentElement.clientWidth; return [...document.querySelectorAll('.sequences *')].filter((e) => { if (!e.checkVisibility({ visibilityProperty: true }) || e.closest('.unseen')) return false;
                let p = e.parentElement; while (getComputedStyle(p).display === "contents") p = p.parentElement;
                const r = e.getBoundingClientRect(); p = p.getBoundingClientRect(); return r.width > 0 && (r.right > w + .5 && !e.closest('.inspector') || r.right > p.right + 1.5 && !e.matches('.icon, .icon *, input, i, span.unseen')); }).map((e) => e.outerHTML.slice(0, 90)); }""")
            if wide:
                bad.append((width, state, wide[:2]))
        small = page.eval_on_selector_all(".sequences button, .sequences select, .sequences .named", "(all) => all.filter((e) => e.checkVisibility({ visibilityProperty: true }) && e.getBoundingClientRect().height < 32).map((e) => e.outerHTML.slice(0, 80))")
        if small:
            bad.append((width, "small", small[:2]))
        if page.is_hidden(".gauges"):
            bad.append((width, "no gauge"))
        page.close()
    check("at every width everything fits, and can be pressed", not bad, str(bad)[:700])
    page = opened("#editor/keys/fnkeys/" + ISO["f5"], 700, 860)
    until(page, lambda: page.is_visible(".inspector [aria-labelledby=fnkeys-kind]"))
    page.select_option(".inspector [aria-labelledby=fnkeys-kind]", "macro")
    page.click("[data-do=macros]:visible")
    first = page.evaluate("['.gauges', '.low .shared', '.slots'].map((s) => document.querySelector(s).getBoundingClientRect().top)")
    page.click(slot(4))
    page.wait_for_timeout(200)
    then = page.evaluate("(() => { const g = document.querySelector('.gauges').getBoundingClientRect(), t = document.querySelector('.sequences .inspector h2').getBoundingClientRect(); return [g.top >= 0, t.top > g.bottom, t.bottom < innerHeight / 2]; })()")
    check("everything one below the other: the gauges, the way back to the key, the list; and the macro that is opened comes into sight, under the gauges", first == sorted(first) and first[1] < 400 and then == [True] * 3, "%s %s" % (first, then))
    page.close()
    page = opened("#macros/02", 1180, 640)
    make(page, *(MACROS + [{"name": "M%d" % i, "steps": steps(*press(A))} for i in range(30)]))
    page.mouse.move(300, 400)
    page.mouse.wheel(0, 4000)
    page.wait_for_timeout(200)
    top, bar_ = page.evaluate("[document.querySelector('.gauges').getBoundingClientRect().top, document.querySelector('.bar').getBoundingClientRect().bottom]")
    check("however long the list is, the gauges stay in sight", top == bar_ and page.eval_on_selector(".scene:has(.gauges)", "(e) => e.scrollTop > 300"), "%s %s" % (top, bar_))
    page.evaluate("location.hash = '#macros/36'")
    page.wait_for_timeout(200)
    spot = page.evaluate("(() => { const r = document.querySelector('.slots [aria-current]').getBoundingClientRect(), g = document.querySelector('.gauges').getBoundingClientRect(); return [r.top >= g.bottom, r.bottom <= innerHeight]; })()")
    check("and the one that is opened is in sight too", spot == [True, True] and text(page, TITLE) == "Séquence 36", str(spot))
    page.close()

    # ================================================================ a firmware that cannot give them back
    first_kb, kb = kb, Keyboard(pid=0x54EB, version=0x0117)
    kb.deaf = ("macros",)
    panel.state.data.get("config", {}).pop("macros", None)
    usb.plug(kb)
    page = opened()
    check("a firmware that does not give its macros back: it is said, and one can be made all the same", until(page, lambda: text(page, WHY) == "Ce firmware ne rend pas ses macros : celles qu’il contient ne sont pas connues.", 150) and locked(page, SEND) and not locked(page, NEW), text(page, WHY))
    page.click(NEW)
    page.click(ADD)
    choose(page, "A", "tap")
    quiet(page)
    page.click(DROP)
    question = text(page, DIALOG)
    page.click(DIALOG + " [data-do=no]")
    quiet(page)
    check("there, nothing to go back to: the user is asked before what he made is dropped", "Retirer" in question and standing()["pending"] and len([m for m in table() if m]) == 1, question)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    usb.plug()
    until(page, lambda: locked(page, SEND))
    usb.plug(kb)
    check("sent, then plugged in again: the panel starts from what it sent last", until(page, lambda: text(page, WHY).startswith("Ce firmware ne rend pas ses macros : le panneau part de son dernier envoi.") and not locked(page, SEND), 150) and lines(page)[0]["01"].startswith("Séquence 01 2 événements"), text(page, WHY))
    page.close()
    browser.close()

server.shutdown()
panel.close()
check("no error in the page", not errors, str(errors[:3]))
check("the fake keyboards never got anything they did not expect", not any(k.faults for k in (first_kb, other_kb, kb)), str([k.faults[:3] for k in (first_kb, other_kb, kb)]))
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
