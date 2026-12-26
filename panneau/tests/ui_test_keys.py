#!/usr/bin/env python3
"""
ui_test_keys.py - the interface of step 4 (/?ui=4) in a real browser (headless Chrome, Playwright), sixth part: what the keys do. Two
layers, a key chosen on the picture of the keyboard, everything that can be given to it, the way back from each choice, one layer
sent and the other one left alone, and a macro that exists given to a key (board 02, and board 19 for the macro). The macros themselves,
and the way from a key to them and back, are in ui_test_macros.py. What is looked at each time: what the user sees, what the page asked
the panel, and what the keyboard received. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_keys.py <out dir> [chrome]
"""

import json
import os
import re
import sys
import time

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
    """refuses: the block whose end it does not confirm, once. deaf: the blocks it cannot give back. wait: how long each packet takes."""
    refuses, deaf, wait = None, (), 0.0

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if fake.READ[p[1]].name in self.deaf else super()._read(p, n, r)

    def sleep(self, seconds):
        time.sleep(self.wait)


def opened(where="#editor/keys", width=1180, height=860, locale="fr-FR", **more):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale, **more)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append((r.url.split("/api/", 1)[1], json.loads(r.post_data or "{}"))) if r.method == "POST" and "/api/bye" not in r.url else None)
    page.goto("http://127.0.0.1:%d/?ui=4%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=100):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def quiet(page, ms=250):
    """Nothing more is on its way to the panel."""
    n = -1
    while n != len(posts):
        n = len(posts)
        page.wait_for_timeout(ms)


def drafts(since, name="fnkeys"):
    return [(body["data"] or {}).get("actions") for path, body in posts[since:] if path == "features/%s/draft" % name]


def blocks(since, *ops):
    """The blocks the keyboard was asked for (10, 26, 14) or given (11, 27, 15...), in order."""
    return [s for s in kb.sent[since:] if s[3:5] in ops]


ANY = ("11", "13", "15", "17", "23", "27")


def standing(name="fnkeys"):
    return panel.status()["features"][name]


def given(name="fnkeys"):
    """What the panel knows the page has chosen for the keys of a layer."""
    return panel.feature_state(name)["data"]["actions"]


def text(page, selector):
    """What is written there; "" when there is nothing to be seen."""
    e = page.locator(selector)
    return re.sub(r"\s+", " ", e.first.inner_text()).strip() if e.count() else ""


def key(k):
    return ".case [data-key='%s']" % k


def field(name, layer="fnkeys"):
    return ".inspector [aria-labelledby=%s-%s]" % (layer, name)


def pick(page, name, value, layer="fnkeys"):
    page.select_option(field(name, layer), str(value))


def last(page, n):
    """What was sent to the panel since: one change, or how many of them."""
    quiet(page)
    got = drafts(n)
    return got[0] if len(got) == 1 else len(got)


def options(page, name, layer="fnkeys"):
    return page.eval_on_selector(field(name, layer), "(s) => [...s.children].map((g) => (g.tagName === 'OPTGROUP' ? [g.label, [...g.children].map((o) => o.textContent + (o.disabled ? ' (off)' : ''))] : g.textContent))")


def shortcut(mods, code):
    return {"type": "key", "mods": mods, "code": code}


def ctrl(code):
    """A macro: Ctrl and a key."""
    pause = {"t": "delay", "ms": 20}
    return [{"t": "down", "code": 0xE0}, pause, {"t": "down", "code": code}, pause, {"t": "up", "code": code}, pause, {"t": "up", "code": 0xE0}, pause]


ISO = {k["id"]: str(k["idx"]) for k in lay.keys("iso")}
SHOT, PLAY, OFF = shortcut(10, 0x16), {"type": "media", "code": 0xCD}, {"type": "disabled"}
MAIN = {ISO["caps"]: shortcut(0, 0xE0)}
FNS = {ISO["f5"]: SHOT, ISO["f6"]: PLAY}
MACROS = [None, {"name": "Copier", "steps": ctrl(0x06)}, None, {"name": "Coller", "steps": ctrl(0x19)}]
FIRST = ".foot:visible [data-do=first]"               # in the place of the button that sends, as long as the macros have to go first
SEND, DROP, UNDO, REDO, HEAR = ".foot:visible [data-do=send]", ".foot:visible [data-do=drop]", "[data-do=undo]", "[data-do=redo]", ".inspector [data-do=hear]:visible"
WHY, LINE, GIVEN = ".foot:visible .hint", ".does:visible", ".given:visible"
TITLE = ".about h2:visible"
locked = lambda page, selector: page.get_attribute(selector, "aria-disabled") == "true"       # noqa: E731
kb = Keyboard(keys=cfg.build_keys(MAIN), fnkeys=cfg.build_keys(FNS), macros=cfg.build_macros(MACROS))
usb, panel, server = fake.new_panel(kb, thread=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ================================================================ nothing was read: nothing can be changed
    usb.plug()
    panel.status()
    page = opened()
    page.click(key("f5"))
    page.wait_for_timeout(300)
    check("without a keyboard: the key is named, and nothing is said of what it does", text(page, TITLE) == "F5" and text(page, LINE) == "F5" and page.is_hidden(field("kind", "keys")) and text(page, GIVEN) == "", text(page, LINE))
    check("the button says why it waits, and there is nothing to change", locked(page, SEND) and text(page, WHY) == "Branche un clavier compatible par câble USB." and page.locator(".about select:visible, .about summary:visible").count() == 0, text(page, WHY))
    kb.wait = 0.03
    since, n = len(kb.sent), len(posts)
    usb.plug(kb)
    check("a keyboard comes: this layer is read, and the page says so", until(page, lambda: text(page, WHY) == "Lecture du clavier…"), text(page, WHY))
    kb.wait = 0.0
    check("read: what this key does, and the ones that were given something", until(page, lambda: text(page, LINE) == "F5 → Fonction d’origine") and text(page, GIVEN) == "1 touche réaffectée Verr. Maj Ctrl gauche", text(page, LINE) + " | " + text(page, GIVEN))
    quiet(page)
    check("one reading, that keeps what is waiting, of the main layer only", [p for p in posts[n:] if p[0].startswith("features/")] == [("features/keys/read", {"keep": True})] and blocks(since, "10", "26", "14") == ["04 10 x9"] * 2,
          "%s %s" % (posts[n:], kb.sent[since:]))

    # ================================================================ two layers (board 02)
    n = len(kb.sent)
    page.click("#layer-fnkeys")
    check("the other layer is read as soon as it is opened", until(page, lambda: text(page, LINE) == "Fn + F5 → Win + Maj + S Capture d’écran") and blocks(n, "10", "26") == ["04 26 x9"] * 2, text(page, LINE))
    check("board 02: the same key, with Fn; what it does, key by key; and what that is known for", text(page, TITLE) == "Fn + F5" and text(page, ".about .chip:visible") == "Couche Fn"
          and page.locator(LINE + " kbd").all_inner_texts() == ["Fn", "F5", "Win", "Maj", "S"] and page.get_attribute(key("f5"), "aria-pressed") == "true" and page.locator(".case [aria-pressed=true]").count() == 1)
    check("the address says the layer and the key", page.evaluate("location.hash") == "#editor/keys/fnkeys/" + ISO["f5"], page.evaluate("location.hash"))
    check("everything it does is in the form", page.input_value(field("kind")) == "key" and page.locator(".about .caps:visible kbd").all_inner_texts() == ["Win", "Maj", "S"] and page.input_value(field("usage")) == str(0x16)
          and page.eval_on_selector_all(".about .chips input", "(all) => all.filter((x) => x.offsetParent && x.checked).map((x) => x.dataset.mod)") == ["2", "8"] and "Capture d’écran" in page.inner_text(field("known") + " option:checked"))
    check("a key says it to those who do not see it, and when it is pointed at", page.get_attribute(key("f6"), "aria-label") == "Fn + F6, Lecture / Pause" and page.get_attribute(key("f6"), "title") == "Fn + F6 → Lecture / Pause"
          and page.get_attribute(key("f7"), "aria-label") == "Fn + F7", str(page.get_attribute(key("f6"), "aria-label")))
    page.screenshot(path=os.path.join(out, "u01_board02.png"))
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("loaded again: the same layer, the same key", until(page, lambda: text(page, LINE) == "Fn + F5 → Win + Maj + S Capture d’écran") and page.get_attribute("#layer-fnkeys", "aria-selected") == "true")
    page.click(GIVEN + " [data-given='%s']" % ISO["f6"])
    check("the keys that were given something: one click goes to it", text(page, TITLE) == "Fn + F6" and page.input_value(field("kind")) == "media" and page.input_value(field("media")) == str(0xCD)
          and page.get_attribute(GIVEN + " [data-given='%s']" % ISO["f6"], "aria-pressed") == "true" and page.evaluate("document.activeElement.dataset.given") == ISO["f6"])
    page.focus(key("f6"))
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    check("with the keyboard only: the arrows go, Enter selects", text(page, TITLE) == "Fn + F7" and text(page, LINE) == "Fn + F7 → Fonction d’origine")
    page.focus("#layer-fnkeys")
    page.keyboard.press("ArrowLeft")
    check("the switch too: the arrows change the layer, and the key stays", text(page, TITLE) == "F7" and page.get_attribute("#layer-keys", "aria-selected") == "true" and page.evaluate("document.activeElement.id") == "layer-keys")
    page.keyboard.press("ArrowRight")

    # ================================================================ Fn itself
    quiet(page)
    n = len(posts)
    seen = []
    for tab in ("#layer-keys", "#layer-fnkeys"):
        page.click(tab)
        page.click(key("fn"))
        seen.append((text(page, TITLE), text(page, LINE), text(page, ".about .alert:visible"), page.locator(".about select:visible").count(), page.locator(key("fn") + " .icon").count()))
    check("Fn (96) is locked in both layers: a padlock, why, and nothing to choose", seen == [("Fn", "Fn Touche verrouillée", "Touche verrouillée Fn ouvre la couche Fn. Le clavier en a besoin : elle garde toujours cette fonction.", 0, 1)] * 2, str(seen))
    check("and it says so to those who do not see it", page.get_attribute(key("fn"), "aria-label") == "Fn, verrouillée" and ISO["fn"] == "96" and not drafts(n) and not drafts(n, "keys"))
    page.screenshot(path=os.path.join(out, "u02_fn.png"))

    # ================================================================ everything that can be given to a key
    page.click(key("f7"))
    check("all the kinds, in words", options(page, "kind") == ["Fonction d’origine", "Touche ou raccourci", "Média", "Souris", "Macro", "Désactivée"], str(options(page, "kind")))
    n = len(posts)
    pick(page, "kind", "key")
    check("a kind alone is not a choice yet: it is said, and the key keeps what it does", "Rien ne change tant que ce choix n’est pas complet." in page.inner_text(".about") and text(page, LINE) == "Fn + F7 → Fonction d’origine" and last(page, n) == 0)
    n = len(posts)
    known = page.eval_on_selector(field("known"), "(s) => [...s.options].find((o) => o.textContent.includes('Win+D')).value")
    pick(page, "known", known)
    check("a ready-made shortcut: one change", last(page, n) == dict(FNS, **{ISO["f7"]: shortcut(8, 0x07)}) and text(page, LINE).startswith("Fn + F7 → Win + D ") and text(page, LINE).endswith("À envoyer"), text(page, LINE))
    n = len(posts)
    page.check(".about .chips:visible [data-mod='1']", force=True)
    first = last(page, n)
    n = len(posts)
    pick(page, "usage", 0x2C)
    page.uncheck(".about .chips:visible [data-mod='8']", force=True)
    quiet(page)
    check("by hand: what is held, then the key; each gesture is one change", first[ISO["f7"]] == shortcut(9, 0x07) and [d[ISO["f7"]] for d in drafts(n)] == [shortcut(9, 0x2C), shortcut(1, 0x2C)] and text(page, LINE).startswith("Fn + F7 → Ctrl + Espace"), str(drafts(n)))
    pick(page, "usage", 0)
    quiet(page)
    alone = given()[ISO["f7"]], text(page, LINE)
    page.uncheck(".about .chips:visible [data-mod='1']", force=True)
    quiet(page)
    check("Ctrl alone is a key like any other; without anything at all, it is no choice: the key keeps the last one", alone == (shortcut(0, 0xE0), "Fn + F7 → Ctrl gauche À envoyer") and given()[ISO["f7"]] == shortcut(0, 0xE0)
          and "Rien ne change" in page.inner_text(".about") and text(page, ".about .row:has([data-do=hear]):visible").startswith("Aucune"), str(alone))
    letters = dict(o for o in options(page, "usage") if isinstance(o, list))
    check("the keys of a list, by what is printed on them: M is a letter on an AZERTY keyboard, and Ctrl has its box", letters["Lettres"] == list("ABCDEFGHIJKLMNOPQRSTUVWXYZ") and letters["F1 à F24"] == ["F%d" % i for i in range(1, 25)]
          and not any("Ctrl" in x for group in letters.values() for x in group), str(letters)[:300])
    got = []
    for name, value in (("media", 0xE9), ("mouse", "mouse button back"), ("mouse", "wheel dir up")):
        n = len(posts)
        if page.input_value(field("kind")) != name:
            pick(page, "kind", name)
        pick(page, name, value)
        got.append((last(page, n)[ISO["f7"]], text(page, LINE)))
    check("a media key, a button of the mouse, its wheel", got == [({"type": "media", "code": 0xE9}, "Fn + F7 → Volume + Média À envoyer"), ({"type": "mouse", "button": "back"}, "Fn + F7 → Bouton précédent (4) Souris À envoyer"),
          ({"type": "wheel", "dir": "up"}, "Fn + F7 → Molette vers le haut Souris À envoyer")], str(got))
    n = len(posts)
    pick(page, "kind", "disabled")
    off = last(page, n), text(page, LINE), "Cette touche ne fait plus rien." in page.inner_text(".about")
    n = len(posts)
    pick(page, "kind", "default")
    check("nothing any more; then what it did at the factory: these are whole choices", off == (dict(FNS, **{ISO["f7"]: OFF}), "Fn + F7 → Désactivée À envoyer", True) and last(page, n) == FNS and text(page, LINE) == "Fn + F7 → Fonction d’origine"
          and not standing()["pending"] and "Cette combinaison garde sa fonction d’origine" in page.inner_text(".about"), str(off))
    offered = page.evaluate("""async () => { const { join, sign, split } = await import("/app/actions.js"), c = await (await fetch("/api/catalog", { headers: { "X-Token": "%s" } })).json(), bad = [];
        for (const { code } of c.usages) for (let mods = 0; mods < 256; mods += 1) { const a = { type: "key", mods, code }, b = join(split(a)); if (sign(a) !== sign(b)) bad.push([a, b]); }
        for (let mods = 1; mods < 256; mods += 1) { const { mods: m, code } = split(join({ mods, code: 0 })); if (m !== mods || code) bad.push([mods]); }
        return bad.slice(0, 4); }""" % server.token)
    check("whatever a shortcut is made of, the form gives back the same one", offered == [], str(offered))

    # ================================================================ pressed instead of chosen
    pick(page, "kind", "key")
    n = len(posts)
    page.click(HEAR)
    check("it listens when it is asked to, and says how to stop", page.get_attribute(HEAR, "aria-pressed") == "true" and "Appuie sur la touche ou la combinaison. Échap arrête l’écoute." in page.inner_text(".about"))
    page.screenshot(path=os.path.join(out, "u03_listening.png"))
    page.keyboard.press("Control+Alt+KeyK")
    check("a shortcut that is pressed: one change, whatever this page or the browser would do with it", last(page, n) == dict(FNS, **{ISO["f7"]: shortcut(5, 0x0E)}) and page.get_attribute(HEAR, "aria-pressed") == "false" and text(page, LINE).startswith("Fn + F7 → Ctrl + Alt + K"), str(drafts(n)))
    got = []
    for press in ("Control+z", "Tab", "Shift", "Enter", "Shift+Escape", "Control+Shift", "NumpadAdd"):
        n = len(posts)
        page.click(HEAR)
        page.keyboard.press(press)
        got.append(last(page, n)[ISO["f7"]])
    check("Ctrl+Z, Tab, Shift alone, Enter, two that are held...: all of them can be given to a key", got == [shortcut(1, 0x1D), shortcut(0, 0x2B), shortcut(0, 0xE1), shortcut(0, 0x28), shortcut(2, 0x29), shortcut(3, 0), shortcut(0, 0x57)], str(got))
    n = len(posts)
    page.click(HEAR)
    page.evaluate("""() => { const press = (type, code, key, more) => window.dispatchEvent(new KeyboardEvent(type, { code, key, bubbles: true, cancelable: true, ...more }));
        press("keydown", "ControlLeft", "Control", { ctrlKey: true }); press("keydown", "AltRight", "AltGraph", { ctrlKey: true, altKey: true, modifierAltGraph: true });
        press("keydown", "KeyE", "€", { ctrlKey: true, altKey: true, modifierAltGraph: true }); }""")
    euro = last(page, n)[ISO["f7"]]
    n = len(posts)
    page.click(HEAR)
    page.evaluate("""() => { const press = (type, code, key, more) => window.dispatchEvent(new KeyboardEvent(type, { code, key, bubbles: true, cancelable: true, ...more }));
        press("keydown", "ControlLeft", "Control", { ctrlKey: true }); press("keydown", "AltRight", "AltGraph", { ctrlKey: true, altKey: true, modifierAltGraph: true }); press("keyup", "AltRight", "AltGraph", {}); }""")
    check("Alt Gr is Alt Gr, not the Ctrl and Alt that Windows says", euro == shortcut(64, 0x08) and last(page, n)[ISO["f7"]] == shortcut(0, 0xE6) and text(page, LINE).startswith("Fn + F7 → Alt Gr"), "%s %s" % (euro, drafts(n)))
    n, state = len(posts), given()
    page.click(HEAR)
    page.keyboard.press("Escape")
    stopped = page.get_attribute(HEAR, "aria-pressed")
    page.click(HEAR)
    page.click(HEAR)
    again = page.get_attribute(HEAR, "aria-pressed")
    page.click(HEAR)
    page.click(".about h2:visible")
    elsewhere = page.get_attribute(HEAR, "aria-pressed")
    page.click(HEAR)
    page.evaluate("window.dispatchEvent(new Event('blur'))")
    away = page.get_attribute(HEAR, "aria-pressed"), "Écoute arrêtée : la fenêtre a perdu la main." in page.inner_text(".about")
    page.keyboard.press("KeyQ")
    check("A17 it stops with Escape, with its button, with a click elsewhere, and when Windows takes over, which is said: nothing is kept", (stopped, again, elsewhere, away) == ("false", "false", "false", ("false", True)) and last(page, n) == 0 and given() == state,
          "%s %s" % ((stopped, again, elsewhere, away), drafts(n)))
    page.click(HEAR)
    page.click(key("f8"))
    page.keyboard.press("KeyQ")
    page.click(key("f7"))
    check("another key is chosen: nobody listens any more, and neither key got anything", last(page, n) == 0 and given() == state and page.get_attribute(HEAR, "aria-pressed") == "false")
    older = browser.new_page()
    older.goto("http://127.0.0.1:%d/" % server.port)
    codes = [older.evaluate("Object.entries(CODE2HID)"), page.evaluate("import('/app/capture.js').then((m) => [...m.USAGES])")]
    older.close()
    check("the same keys as in the usual interface, and all of them in the lists", len(codes[1]) > 100 and dict(map(tuple, codes[0])).items() <= dict(map(tuple, codes[1])).items() and {u for _, u in codes[1]} <= set(lay.USAGE_CODES),
          str(set(map(tuple, codes[0])) - set(map(tuple, codes[1]))))

    # ================================================================ S1 the way back, one choice at a time
    page.click(DROP)
    quiet(page)
    check("back to what the keyboard holds: nothing waits any more, and that is one gesture too", not standing()["pending"] and given() == FNS and locked(page, SEND) and text(page, WHY) == "Rien à envoyer : le clavier a déjà cette couche.", text(page, WHY))
    page.keyboard.press("Control+z")
    quiet(page)
    check("S1 Ctrl+Z takes it back", given() == state and standing()["changes"] == 1)
    page.keyboard.press("Control+y")
    quiet(page)
    page.click(key("f8"))
    pick(page, "kind", "disabled")
    page.click(key("f9"))
    pick(page, "kind", "media")
    pick(page, "media", 0xE2)
    page.click(key("esc"))
    quiet(page)
    both = given()
    page.keyboard.press("Control+z")
    quiet(page)
    one = given(), text(page, TITLE), page.evaluate("location.hash")
    page.click(UNDO)
    quiet(page)
    two = given(), text(page, TITLE)
    page.click(REDO)
    page.keyboard.press("Control+Shift+z")
    quiet(page)
    check("S1 each one takes one choice back, and shows the key it was about", both == dict(FNS, **{ISO["f8"]: OFF, ISO["f9"]: {"type": "media", "code": 0xE2}}) and one == (dict(FNS, **{ISO["f8"]: OFF}), "Fn + F9", "#editor/keys/fnkeys/" + ISO["f9"])
          and two == (FNS, "Fn + F8") and given() == both and text(page, TITLE) == "Fn + F9" and locked(page, REDO), "%s %s" % (one, two))
    page.click("#layer-keys")
    until(page, lambda: text(page, LINE) == "F9 → Fonction d’origine")
    n = len(posts)
    page.keyboard.press("Control+z")
    quiet(page)
    check("S1 each layer has its own: nothing was done in this one", locked(page, UNDO) and page.get_attribute(UNDO, "aria-label") == "Rien à annuler" and not drafts(n) and not drafts(n, "keys") and given() == both)
    page.click("#layer-fnkeys")
    page.click("details:visible summary")
    n = len(posts)
    page.click("[data-do=reset]:visible")
    quiet(page)
    empty = drafts(n), text(page, GIVEN)
    page.keyboard.press("Control+z")
    quiet(page)
    check("the whole layer back to the factory: one gesture, the keys that lose something are still shown, and Ctrl+Z gives all of it back", empty[0] == [{}] and empty[1].startswith("Aucune touche réaffectée dans cette couche. F5 Fonction d’origine") and given() == both, str(empty))

    # ================================================================ sent: this layer, and nothing else
    check("what the button will do, before it is pressed", text(page, WHY) == "2 touches modifiées. L’envoi remplace toute la couche Fn. La couche principale reste intacte." and text(page, SEND) == "Envoyer la couche Fn" and not locked(page, SEND), text(page, WHY))
    check("the strip, the tab, the layer and the keys say what waits", "Couche Fn · 2" in page.inner_text(".strip") and page.is_visible("#under-keys .dot") and page.is_visible("#layer-fnkeys .dot") and page.is_hidden("#layer-keys .dot")
          and page.locator(GIVEN + " button .dot").count() == 2)
    page.click(".strip .btn")
    row = text(page, "[data-line=fnkeys]")
    page.click("[data-line=fnkeys]")
    check("the list names the keys, and leads to the first one", row == "Couche Fn Fn + F8 / Fn + F9 2" and text(page, TITLE) == "Fn + F8" and page.evaluate("location.hash") == "#editor/keys/fnkeys/" + ISO["f8"], row)
    others = {name: raw for name, raw in kb.blocks.items() if name != "fnkeys"}
    n, m = len(kb.sent), len(posts)
    page.click("#layer-keys")
    page.click(key("caps"))
    pick(page, "kind", "disabled", "keys")
    page.click("#layer-fnkeys")
    quiet(page)
    page.click(SEND)
    check("the Fn layer goes, whole, in one write that is checked", until(page, lambda: text(page, WHY) == "Envoyé, et relu à l’identique par le clavier.") and blocks(n, *ANY) == ["04 27 x9"] and kb.blocks["fnkeys"] == cfg.build_keys(both),
          "%s %s" % (text(page, WHY), blocks(n, *ANY)))
    check("the main layer is as it was in the keyboard, and what waits for it still does", {name: raw for name, raw in kb.blocks.items() if name != "fnkeys"} == others and standing("keys")["changes"] == 1 and not standing()["pending"]
          and page.is_visible("#layer-keys .dot") and page.is_hidden("#layer-fnkeys .dot") and not drafts(m), str(standing("keys")))
    page.click("#layer-keys")
    check("the other one says the same of itself", text(page, WHY) == "1 touche modifiée. L’envoi remplace toute la couche principale. La couche Fn reste intacte." and text(page, SEND) == "Envoyer la couche principale", text(page, WHY))
    n = len(kb.sent)
    kb.refuses = "keys"
    page.click(SEND)
    until(page, lambda: standing("keys")["status"] == "failed")
    failed = until(page, lambda: page.get_attribute(".strip", "data-kind") == "failed"), text(page, WHY)
    check("refused by the keyboard: it is said, and what was chosen is still there", failed[0] and "Verr. Maj" in text(page, TITLE) and page.input_value(field("kind", "keys")) == "disabled" and failed[1].startswith("L’écriture n’a pas été confirmée."), str(failed))
    panel.session.retry_after = 0.0
    until(page, lambda: standing("keys")["changes"] == 1, 80)
    page.click(SEND)
    check("sent again: over, and the Fn layer was not touched", until(page, lambda: not standing("keys")["pending"]) and cfg.parse_keys(kb.blocks["keys"]) == {int(ISO["caps"]): OFF} and kb.blocks["fnkeys"] == cfg.build_keys(both)
          and set(blocks(n, *ANY)) == {"04 11 x9"}, str(blocks(n, *ANY)))

    # ================================================================ a macro that exists (board 19)
    page.click("#layer-fnkeys")
    page.click(key("f5"))
    m, n = len(posts), len(kb.sent)
    pick(page, "kind", "macro")
    check("board 19: the macros are read when somebody needs them, and nothing is chosen yet", until(page, lambda: "02 · 4 événements" in str(options(page, "slot"))) and blocks(n, "14") and not blocks(n, *ANY) and page.input_value(field("slot")) == ""
          and [p for p in posts[m:] if "macros" in p[0]] == [("features/macros/read", {"keep": True})] and page.is_hidden(field("mode")) and text(page, "[data-do=macros]:visible") == "Choisir dans Macros" and last(page, m) == 0, str(posts[m:]))
    panel.board.draft("macros", {"macros": MACROS})
    panel.board.send("macros", {"macros": MACROS})                         # from this panel: it knows their names
    check("the 100 slots, 01 to 100: the ones with a macro, by name; the others cannot be given to a key", until(page, lambda: ["Macros", ["02 · Copier", "04 · Coller"]] in options(page, "slot"))
          and options(page, "slot")[2][0] == "Emplacements vides" and len(options(page, "slot")[2][1]) == 98 and options(page, "slot")[2][1][:3] == ["01 (off)", "03 (off)", "05 (off)"] and options(page, "slot")[2][1][-1] == "100 (off)",
          str(options(page, "slot"))[:300])
    m = len(posts)
    pick(page, "slot", 1)
    check("chosen: played once, and said by its name and its number", last(page, m)[ISO["f5"]] == {"type": "macro", "index": 1, "mode": 0, "count": 1} and text(page, LINE) == "Fn + F5 → Copier 02 Une fois À envoyer"
          and text(page, "[data-do=macros]:visible") == "Modifier dans Macros" and page.is_hidden(field("count")), text(page, LINE))
    modes = page.eval_on_selector(field("mode"), "(s) => [...s.options].map((o) => [Number(o.value), o.textContent])")
    check("the ways to play it are the panel's", modes == [[x["mode"], x["fr"].replace("'", "’")] for x in lay.catalog()["macro_modes"]], str(modes))
    page.screenshot(path=os.path.join(out, "u04_board19.png"))
    m = len(posts)
    pick(page, "mode", 1)
    twice = last(page, m)[ISO["f5"]]
    m = len(posts)
    page.fill(field("count"), "255")
    page.keyboard.press("Enter")
    most = last(page, m)[ISO["f5"]], text(page, LINE)
    m, wrong = len(posts), []
    for value in ("256", "0", "", "2.5"):
        page.fill(field("count"), value)
        page.keyboard.press("Tab")
        wrong.append((page.get_attribute(field("count"), "aria-invalid"), page.is_visible("#fnkeys-wrong")))
    check("several times: twice to begin with, up to 255; anything else is refused beside the field, and changes nothing", twice == {"type": "macro", "index": 1, "mode": 1, "count": 2} and most == ({"type": "macro", "index": 1, "mode": 1, "count": 255},
          "Fn + F5 → Copier 02 255 fois À envoyer") and wrong == [("true", True)] * 4 and last(page, m) == 0, "%s %s %s" % (twice, most, wrong))
    m = len(posts)
    page.fill(field("count"), "12")
    page.keyboard.press("Control+z")
    typed = last(page, m)
    page.fill(field("count"), "12")
    page.keyboard.press("Tab")
    quiet(page)
    check("put right: it counts again. Ctrl+Z there is about what is typed", typed == 0 and given()[ISO["f5"]]["count"] == 12 and page.get_attribute(field("count"), "aria-invalid") == "false", str(typed))
    pick(page, "mode", 3)
    quiet(page)
    check("another way of playing it has no number", given()[ISO["f5"]] == {"type": "macro", "index": 1, "mode": 3, "count": 1} and page.is_hidden(field("count")))
    wide = page.evaluate("(() => { const edge = document.querySelector('.about').getBoundingClientRect().right; return [...document.querySelectorAll('.about *')].filter((e) => e.offsetParent && e.getBoundingClientRect().right > edge + .5).map((e) => e.outerHTML.slice(0, 80)); })()")
    check("the longest words stay in the inspector", not wide, str(wide))
    page.click("[data-do=macros]:visible")
    there = page.evaluate("location.hash"), text(page, "main h1:visible"), text(page, ".sequences .inspector h2")
    page.click("[data-place=editor]")
    check("the way to the macros says which slot; coming back, the layer and the key are still chosen", there == ("#macros/02", "Macros", "Séquence 02") and text(page, TITLE) == "Fn + F5" and page.input_value(field("slot")) == "1", str(there))
    n = len(kb.sent)
    page.click(SEND)
    check("a macro the keyboard already has: the layer goes alone", until(page, lambda: not standing()["pending"]) and blocks(n, *ANY) == ["04 27 x9"] and kb.blocks["fnkeys"][int(ISO["f5"]) * 4:][:4].hex() == "06010301", str(blocks(n, *ANY)))

    # ---- a macro that the keyboard does not have yet
    panel.board.draft("macros", {"macros": MACROS + [{"name": "Rafale", "steps": ctrl(0x2C)}]})
    check("one that was made and not sent is offered, and marked", until(page, lambda: "05 · Rafale · à envoyer" in str(options(page, "slot"))), str(options(page, "slot"))[:300])
    pick(page, "slot", 4)
    quiet(page)
    check("board 19: given to the key, but this layer waits: the macros go first, it is said twice, and the button leads to them", page.is_hidden(SEND) and text(page, FIRST) == "Revenir aux macros" and text(page, WHY) == "Envoie d’abord les macros : celle de l’emplacement 05, donnée à Fn + F5, n’est pas encore dans le clavier."
          and text(page, ".about .alert:visible") == "Macro à envoyer L’emplacement 05 a été modifié. Envoie d’abord les macros pour que Fn + F5 lance la bonne séquence." and page.is_visible("[data-place=macros] .dot"), text(page, WHY))
    page.screenshot(path=os.path.join(out, "u05_macro_first.png"))
    n = len(kb.sent)
    page.click(FIRST)
    quiet(page)
    there = page.evaluate("location.hash")
    page.click("[data-place=editor]")
    check("it sends nothing", there == "#macros/05" and not blocks(n, *ANY) and standing()["pending"], there)
    panel.board.send("macros")
    check("once they are sent, it can go", until(page, lambda: page.is_visible(SEND) and not locked(page, SEND)) and page.is_hidden(FIRST) and page.locator(".about .alert:visible").count() == 0 and text(page, WHY).startswith("1 touche modifiée."), text(page, WHY))
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    panel.board.draft("macros", {"macros": MACROS})
    panel.board.send("macros")
    check("its macro is taken away afterwards: the key says that its slot is empty, and what could happen", until(page, lambda: page.locator(".about .alert:visible").count() == 1) and text(page, ".about .alert:visible")
          == "Emplacement vide Il n’y a pas de macro à l’emplacement 05. Fn + F5 pourrait redémarrer le clavier ou lancer autre chose : choisis une macro, ou une autre action." and text(page, "[data-do=macros]:visible") == "Choisir dans Macros")
    page.click(key("f6"))
    pick(page, "kind", "disabled")
    quiet(page)
    check("what it already does in the keyboard does not keep the other keys from being sent", not locked(page, SEND) and text(page, WHY).startswith("1 touche modifiée."), text(page, WHY))
    page.click(DROP)
    quiet(page)

    # ================================================================ from somewhere else
    kb.blocks["fnkeys"] = cfg.build_keys({ISO["f5"]: {"type": "raw", "bytes": "07112233"}, "111": OFF, "67": PLAY})
    page.click("[data-do=reread]:visible")
    page.click(key("f5"))
    check("read again when it is asked for: what this panel does not know is shown as it is, and kept", until(page, lambda: text(page, LINE) == "Fn + F5 → Réglage inconnu 07 11 22 33") and page.input_value(field("kind")) == "raw" and "Lu dans le clavier" in page.inner_text(".about"), text(page, LINE))
    pick(page, "kind", "media")
    trying = options(page, "kind")[-1], text(page, LINE)
    pick(page, "kind", "raw")
    check("another kind can be looked at, and it is still there to come back to", trying == ("Réglage inconnu", "Fn + F5 → Réglage inconnu 07 11 22 33") and page.input_value(field("kind")) == "raw" and not standing()["pending"], str(trying))
    page.select_option(".tools select", "us")
    check("on a QWERTY keyboard the names are its own; a key it does not have is counted, not lost", until(page, lambda: "\\" in text(page, GIVEN)) and text(page, GIVEN).endswith("+ 1 autre, absente de cette disposition") and page.inner_text(key("q")) == "Q", text(page, GIVEN))
    page.click(key("f7"))
    pick(page, "kind", "disabled")
    quiet(page)
    check("and it stays when another one is changed", given() == {ISO["f5"]: {"type": "raw", "bytes": "07112233"}, "111": OFF, "67": PLAY, ISO["f7"]: OFF}, str(given()))
    page.select_option(".tools select", "fr")
    c = panel.board.wanted("fnkeys")
    panel.board.draft("fnkeys", {"actions": dict(c["actions"], **{ISO["f8"]: PLAY})})
    check("changed from somewhere else: shown, and the way back does not mix the two", until(page, lambda: "F8 Lecture / Pause" in text(page, GIVEN)) and locked(page, UNDO), text(page, GIVEN))
    n = len(posts)
    usb.plug()
    until(page, lambda: page.inner_text(".link-state").startswith("USB débranché"))
    check("the keyboard leaves: what was chosen stays, and cannot be sent", until(page, lambda: locked(page, SEND)) and text(page, WHY) == "Branche un clavier compatible par câble USB." and "F8 Lecture / Pause" in text(page, GIVEN), text(page, WHY))
    other = Keyboard(fnkeys=cfg.build_keys({ISO["f8"]: PLAY}))
    kb, first_kb = other, kb
    usb.plug(other)
    check("another one comes: it is read, what was chosen is kept, and compared with this one", until(page, lambda: standing()["changes"] == 4) and ("features/fnkeys/read", {"keep": True}) in posts[n:] and not blocks(0, *ANY)
          and page.locator(GIVEN + " button .dot").count() == 4, "%s %s" % (standing(), posts[n:]))
    page.click(DROP)
    quiet(page)
    check("dropped: what this one holds", given() == {ISO["f8"]: PLAY} and not standing()["pending"])
    page.close()

    # ================================================================ a firmware that cannot give them back, in English, in a narrow window
    mute = Keyboard(pid=0x54EB, version=0x0117)
    mute.deaf = ("fnkeys", "macros")
    kb = mute
    usb.plug(mute)
    page = opened("#editor/keys/fnkeys", 1000, 800, "en-GB")
    page.click(key("f5"))
    check("narrow: a key opens the inspector over the keyboard", until(page, lambda: page.is_visible(TITLE)) and text(page, TITLE) == "Fn + F5" and "closer" in page.evaluate("document.activeElement.className"))
    check("a firmware that does not give its keys back: it is said, and a key can be changed all the same", until(page, lambda: text(page, WHY) == "This firmware does not give its keys back: what they do now is not known.") and locked(page, SEND), text(page, WHY))
    pick(page, "kind", "macro")
    check("nor its macros: a slot is chosen by its number, any of them", until(page, lambda: page.locator(".about .alert:visible").count() == 1) and text(page, ".about .alert:visible").startswith("Macros cannot be read") and len(options(page, "slot")) == 101
          and options(page, "slot")[1] == "01", str(options(page, "slot"))[:200])
    pick(page, "kind", "key")
    page.click(HEAR)
    page.keyboard.press("Control+KeyC")
    quiet(page)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    check("sent, then plugged in again: what the panel sent last is shown, and can be sent once more", mute.blocks["fnkeys"] == cfg.build_keys({ISO["f5"]: shortcut(1, 6)}) and until(page, lambda: text(page, WHY).startswith("Sent")), text(page, WHY))
    usb.plug()
    until(page, lambda: locked(page, SEND))
    usb.plug(mute)
    n = len(mute.sent)
    check("the button says what it starts from", until(page, lambda: not locked(page, SEND), 120) and text(page, WHY) == "This firmware does not give its keys back: the panel starts from what it sent last. Sending replaces the whole Fn layer. The main layer stays as it is.", text(page, WHY))
    page.click(SEND)
    check("and does it", until(page, lambda: blocks(n, "27") == ["04 27 x9"] and not standing()["pending"]), str(blocks(n, *ANY)))
    page.keyboard.press("Escape")
    page.click(GIVEN + " [data-given='%s']" % ISO["f5"])
    check("one of the keys under the keyboard opens the inspector too", until(page, lambda: page.is_visible(TITLE)) and text(page, LINE) == "Fn + F5 → Ctrl + C Copy", text(page, LINE))
    page.screenshot(path=os.path.join(out, "u06_narrow_en.png"))
    page.close()
    browser.close()

server.shutdown()
panel.close()
check("no error in the page", not errors, str(errors[:3]))
check("the fake keyboards never got anything they did not expect", not any(k.faults for k in (first_kb, other, mute)), str([k.faults[:3] for k in (first_kb, other, mute)]))
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
