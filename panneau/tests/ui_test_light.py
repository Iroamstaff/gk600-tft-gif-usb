#!/usr/bin/env python3
"""
ui_test_light.py - the interface of step 4 (/?ui=4) in a real browser (headless Chrome, Playwright), fifth part: the lights. A
brush on the keys, whole groups, the way back from each gesture, one effect for the whole keyboard, and the two blocks that go
together (boards 03 and 25). S1 and A20 are names of the design specification. What is looked at each time: what the user sees,
what the page asked the panel, and what the keyboard received. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_light.py <out dir> [chrome]
"""

import io
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
import gk600_lighting as light  # noqa: E402
from gk600.app import page as step4  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results, posts = [], [], []
T = step4.tokens()["couleur"]
ORANGE, BLACK = "#ff8547", "#000000"


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. deaf: a block it cannot give back. wait: how long each packet takes."""
    refuses, deaf, wait = None, None, 0.0

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        return False if self.deaf and fake.READ[p[1]].name == self.deaf else super()._read(p, n, r)

    def sleep(self, seconds):
        time.sleep(self.wait)


def opened(where="#editor/light", width=1180, height=860, locale="fr-FR", **more):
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


def drafts(since, name="colours"):
    return [body["data"] for path, body in posts[since:] if path == "features/%s/draft" % name]


def writes(since):
    return [s for s in kb.sent[since:] if s.startswith(("04 23", "04 13"))]


def standing(name="colours"):
    return panel.status()["features"][name]


def full(name="colours"):
    return panel.feature_state(name)


def says(page, selector=".foot:visible .hint"):
    return re.sub(r"\s+", " ", page.inner_text(selector)).strip()


def key(k):
    return ".case [data-key='%s']" % k


def middle(page, k):
    b = page.locator(key(k)).bounding_box()
    return b["x"] + b["width"] / 2, b["y"] + b["height"] / 2


def painted(page):
    """{key number: colour} as the picture shows it."""
    return page.evaluate("Object.fromEntries([...document.querySelectorAll('.case .key[data-painted]')].map((b) => [b.dataset.idx, b.style.getPropertyValue('--led')]))")


def slide(page, *keys, steps=1, leave=False):
    """From one key to the next ones, the button held."""
    page.mouse.move(*middle(page, keys[0]))
    page.mouse.down()
    for k in keys[1:]:
        page.mouse.move(*middle(page, k), steps=steps)
    if not leave:
        page.mouse.up()


def drag(page, handle, to):
    """A slider, pulled to the value `to` through every place in between; what it says and what was posted before it is let go."""
    b = page.locator(handle).bounding_box()
    low, high, now = (float(page.get_attribute(handle, n)) for n in ("min", "max", "min"))
    now = float(page.input_value(handle))
    at = lambda v: (b["x"] + 8 + (b["width"] - 16) * (v - low) / (high - low), b["y"] + b["height"] / 2)      # noqa: E731
    page.mouse.move(*at(now))
    page.mouse.down()
    n = len(posts)
    page.mouse.move(*at(low), steps=6)
    page.mouse.move(*at(to), steps=9)
    page.wait_for_timeout(150)
    held = page.input_value(handle), page.inner_text(handle + " + output"), [p for p in posts[n:] if "/draft" in p[0]]
    page.mouse.up()
    quiet(page)
    return held


IDX = {lay_: {k["id"]: str(k["idx"]) for k in lay.keys(lay_)} for lay_ in lay.LAYOUTS}
ISO, ANSI = IDX["iso"], IDX["ansi"]
ZQSD, KEYS_F = {ISO[k] for k in "wasd"}, {ISO["f%d" % n] for n in range(1, 13)}
EFFECT = light.payload(7, (16, 32, 240), 2, 4, 3, False)
SEND, DROP, UNDO, REDO = ".foot:visible [data-do=send]", ".foot:visible [data-do=drop]", "[data-do=undo]", "[data-do=redo]"
locked = lambda page, selector: page.get_attribute(selector, "aria-disabled") == "true"       # noqa: E731
kb = Keyboard(lighting=EFFECT)
usb, panel, server = fake.new_panel(kb, thread=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True, ignore_default_args=["--hide-scrollbars"])

    # ================================================================ nothing was read: nothing is guessed
    usb.plug()
    panel.status()
    page = opened()
    page.wait_for_timeout(600)
    check("without a keyboard: no colour is said, not even that there is none", painted(page) == {} and page.get_attribute(key("w"), "aria-label") == "Z", page.get_attribute(key("w"), "aria-label"))
    page.click(key("w"))
    slide(page, "f1", "f12")
    page.click("[data-group=all]", force=True)
    page.focus(".slider input:visible")
    page.keyboard.press("ArrowLeft")
    quiet(page)
    check("nor can anything be painted: one key would become the whole map", not drafts(0) and not standing()["pending"] and painted(page) == {} and page.input_value(".slider input:visible") == "5"
          and all(locked(page, "[data-group=%s]" % g) for g in ("moves", "arrows", "functions", "letters", "all")) and locked(page, "[data-do=sample]"), str(posts[-3:]))
    check("the button says why it waits; the brush can be chosen meanwhile", locked(page, SEND) and says(page) == "Branche un clavier compatible par câble USB." and not locked(page, "[data-do=off]"), says(page))
    check("what the keyboard was told last is not known either", "n’est pas encore lu" in says(page, ".told .hint") and locked(page, "[data-do=reread]"), says(page, ".told .hint"))
    kb.wait = 0.03
    since, n = len(kb.sent), len(posts)
    usb.plug(kb)
    check("a keyboard comes: it is read, and the page says so", until(page, lambda: says(page) == "Lecture du clavier…"), says(page))
    kb.wait = 0.0
    check("read: this one has no colour, and that is said", until(page, lambda: page.get_attribute(key("w"), "aria-label") == "Z, couleur non définie") and painted(page) == {}, page.get_attribute(key("w"), "aria-label"))
    quiet(page)
    check("one reading, that keeps what is waiting: the colours, and the lighting that goes with them", [p for p in posts[n:] if p[0].startswith("features/")] == [("features/colours/read", {"keep": True})]
          and [s for s in kb.sent[since:] if s[3:5] in ("22", "12")] == ["04 22 x9"] * 2 + ["04 12 x1"] * 2, "%s %s" % (posts[n:], kb.sent[since:]))
    check("an empty map is not sent: it would turn everything off", locked(page, SEND) and "Peins au moins une touche" in says(page) and not locked(page, "[data-group=all]"), says(page))
    check("what the keyboard was told last, and what it cannot say", says(page, ".told .hint") == "Dernier envoi connu : Respiration. Un effet changé directement sur le clavier ne se lit pas par USB.", says(page, ".told .hint"))
    page.screenshot(path=os.path.join(out, "u01_empty_map.png"))

    # ================================================================ S1 a slide over several keys is one gesture
    usb_before, n = len(kb.sent), len(posts)
    slide(page, "f1", "f12", leave=True)
    page.wait_for_timeout(200)
    check("S1 the keys take the colour while the button is held, none is skipped", painted(page) == {k: ORANGE for k in KEYS_F}, str(painted(page)))
    page.wait_for_timeout(1800)                                             # the panel was asked where it stands meanwhile
    check("S1 nothing is said to the panel before it is released, and what it says does not erase the gesture", not drafts(n) and painted(page) == {k: ORANGE for k in KEYS_F} and not standing()["pending"], str(posts[n:]))
    page.mouse.up()
    quiet(page)
    check("S1 released: one change, all of it", [d["colours"] for d in drafts(n)] == [{k: ORANGE for k in KEYS_F}] and standing()["changes"] == 12, str(drafts(n)))
    check("S1 the first key is the one that is selected", page.locator(".case [aria-pressed=true]").count() == 1 and page.get_attribute(key("f1"), "aria-pressed") == "true"
          and says(page, ".card:visible .measure") == "F1 · LED #FF8547", says(page, ".card:visible .measure"))
    check("said in the inspector, on the strip, on the three dots", says(page).startswith("12 touches modifiées. L’envoi remplace la carte des couleurs et active le mode par touche.")
          and "12 modifications en attente" in page.inner_text(".strip") and "Couleurs · 12" in page.inner_text(".strip") and page.locator(".dot:visible").count() == 4, says(page))
    n = len(posts)
    page.keyboard.press("Control+z")
    quiet(page)
    check("S1 one Ctrl+Z takes the whole gesture back: nothing waits, nothing is shown", drafts(n) == [{"colours": {}, "brightness": 2}] and not standing()["pending"] and painted(page) == {}
          and page.locator(".dot:visible").count() == 0, "%s %s" % (drafts(n), standing()))
    check("S1 there is nothing more to take back", locked(page, UNDO) and page.get_attribute(UNDO, "aria-label") == "Rien à annuler" and not locked(page, REDO))
    n = len(posts)
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+Shift+z")
    quiet(page)
    check("S1 and it can be done again, once", len(drafts(n)) == 1 and painted(page) == {k: ORANGE for k in KEYS_F} and locked(page, REDO), str(drafts(n)))
    page.click(UNDO)
    page.click(REDO)
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+y")
    quiet(page)
    check("S1 the two buttons and Ctrl+Y do the same", painted(page) == {k: ORANGE for k in KEYS_F} and standing()["changes"] == 12)
    page.keyboard.press("Control+z")
    quiet(page)
    check("S1 all of this without a word to the keyboard", len(kb.sent) == usb_before, str(kb.sent[usb_before:]))

    n = len(posts)
    slide(page, "q", "p", leave=True)
    page.keyboard.press("Escape")
    page.wait_for_timeout(100)
    gone = painted(page)
    page.mouse.move(*middle(page, "l"), steps=4)
    page.mouse.up()
    quiet(page)
    check("S1 Escape in the middle: the gesture is dropped, and the rest of it does nothing", gone == {} == painted(page) and not drafts(n) and locked(page, UNDO), str(drafts(n)))
    page.mouse.move(*middle(page, "g"))
    page.mouse.down()
    page.keyboard.press("Escape")
    page.mouse.up()
    quiet(page)
    check("S1 even when it is released on the key where it began", painted(page) == {} and not drafts(n), str(drafts(n)))
    slide(page, "esc", "f4", "4", "1", "tab", leave=True)
    page.mouse.move(1000, 700, steps=5)
    page.mouse.up()
    quiet(page)
    way = {ISO[k] for k in ("esc", "f1", "f2", "f3", "f4", "4", "3", "2", "1", "tab")}
    check("S1 a way with corners, that ends outside the keyboard: the keys it went over, in one change", way <= set(painted(page)) and len(drafts(n)) == 1, str(painted(page)))
    n, first, uio = len(posts), painted(page), {ISO[k] for k in "uio"}
    slide(page, "u", "o", leave=True)
    page.keyboard.press("Control+z")
    page.wait_for_timeout(150)
    during = set(painted(page)), drafts(n)
    page.mouse.up()
    quiet(page)
    after = set(painted(page)), len(drafts(n))
    page.keyboard.press("Control+z")
    quiet(page)
    check("S1 Ctrl+Z while the button is held does nothing; once it is released, it takes that gesture back and not the one before", during == (set(first) | uio, []) and after == (set(first) | uio, 1)
          and painted(page) == first and not uio & set(first), "%s %s" % (during, after))
    page.keyboard.press("Control+z")
    quiet(page)
    n = len(posts)
    slide(page, "a", "l", leave=True)
    late = []
    page.route("**/api/features/colours", lambda r: late.append(r))      # the page knows that it left, and not yet what becomes of the colours
    usb.plug()
    until(page, lambda: page.inner_text(".link-state").startswith("USB débranché") and late)
    page.mouse.up()
    page.wait_for_timeout(200)
    kept = drafts(n), painted(page)
    for answer in list(late):
        answer.continue_()
    page.unroute("**/api/features/colours")
    quiet(page)
    check("S1 the keyboard leaves in the middle: nothing is kept of the gesture, however late the panel's answer is", kept == ([], {}) and not drafts(n) and not standing()["pending"] and painted(page) == {}
          and page.get_attribute(key("w"), "aria-label") == "Z", str(kept))
    usb.plug(kb)
    until(page, lambda: not standing()["pending"] and not full()["unread"])
    until(page, lambda: page.get_attribute(key("w"), "aria-label") != "Z")

    # ================================================================ S1 a group is one gesture too
    sizes = {}
    for group, word in (("moves", "ZQSD"), ("arrows", "Flèches"), ("functions", "F1 à F12"), ("letters", "Lettres"), ("all", "Tout")):
        n = len(posts)
        page.click("[data-group=%s]" % group)
        quiet(page)
        sizes[group] = (page.inner_text("[data-group=%s]" % group) == word, len(drafts(n)), set(painted(page)))
        page.keyboard.press("Control+z")
        quiet(page)
        if painted(page) or standing()["pending"]:
            sizes[group] = "one Ctrl+Z was not enough"
    letters = {ISO[k] for k in "q w e r t y u i o p a s d f g h j k l semicolon z x c v b n".split()}
    check("S1 each group: one change, and one Ctrl+Z", sizes == {"moves": (True, 1, ZQSD), "arrows": (True, 1, {ISO[k] for k in ("up", "down", "left", "right")}), "functions": (True, 1, KEYS_F),
          "letters": (True, 1, letters), "all": (True, 1, set(ISO.values()))}, str({k: v if isinstance(v, str) else (v[0], v[1], len(v[2])) for k, v in sizes.items()}))
    page.select_option(".tools select", "us")
    page.click("[data-group=letters]")
    quiet(page)
    check("on a QWERTY keyboard, the groups are its own: WASD, and M where it is", page.inner_text("[data-group=moves]") == "WASD" and set(painted(page)) == {ANSI[k] for k in "qwertyuiopasdfghjklzxcvbnm"}, str(painted(page)))
    page.keyboard.press("Control+z")
    page.select_option(".tools select", "fr")
    quiet(page)

    # ================================================================ one key, with the mouse or without
    n = len(posts)
    page.click("[data-group=moves]")
    page.click(key("w"))
    quiet(page)
    check("a key painted with the colour it has: selected, and no change for nothing", len(drafts(n)) == 1 and page.get_attribute(key("w"), "aria-pressed") == "true" and standing()["changes"] == 4)
    page.screenshot(path=os.path.join(out, "u02_zqsd.png"))
    page.focus(key("w"))
    page.keyboard.press("ArrowRight")
    n = len(posts)
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Space")
    quiet(page)
    check("with the keyboard only: the arrows go, Enter and Space paint", len(drafts(n)) == 2 and set(painted(page)) == ZQSD | {ISO["e"], ISO["r"]} and page.get_attribute(key("r"), "aria-pressed") == "true", str(painted(page)))
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    quiet(page)

    # ================================================================ A20 the three marks at once, as pixels
    for scale in (1, 1.25):
        close = opened(device_scale_factor=scale, height=900)
        until(close, lambda: close.locator(key("w") + "[data-painted]").count() == 1)
        close.click(key("w"))
        close.keyboard.press("ArrowRight")
        close.keyboard.press("ArrowLeft")
        close.mouse.move(5, 5)
        close.wait_for_timeout(300)
        b = close.locator(key("w")).bounding_box()
        at = Image.open(io.BytesIO(close.screenshot(clip={"x": b["x"] - 6, "y": b["y"] - 6, "width": b["width"] + 12, "height": b["height"] + 12}))).convert("RGB")
        point = lambda x, y: "#%02x%02x%02x" % at.getpixel((int((x + 6.5) * scale), int((y + 6.5) * scale)))         # noqa: E731
        w, h = b["width"], b["height"]
        got = {"square": point(w - 8, 8), "outline": point(w - 1.2, h / 2 + 2), "background": point(6, 6), "ring": point(-3.5, h / 2), "gap": point(-1.4, h / 2)}
        want = {"square": ORANGE, "outline": ORANGE, "background": T["selection"].lower(), "ring": T["focus"].lower(), "gap": T["fond"].lower()}
        row = [at.getpixel((x, int((8 + 6.5) * scale))) for x in range(int((w - 4 + 6) * scale), int((w - 2 + 6) * scale) + 1)]        # from the square to the outline
        orange = tuple(int(ORANGE[i:i + 2], 16) for i in (1, 3, 5))
        across = [sum(at.getpixel((x, y)) == orange for x in range(int(12 * scale), int(24 * scale))) >= 4 * scale for y in range(int((h / 2 + 6) * scale), int((h + 6) * scale))]
        under = [y for y in range(1, len(across)) if across[y] and not across[y - 1]]       # where each orange line begins: the foot of the Z, the line under it, the outline
        check("A20 painted in the very colour of the outline, selected and with the focus, at %d %%: the square, the outline, the line under its name and the ring are all there" % (100 * scale), got == want and len(under) == 3, "%s %s" % (got, under))
        check("A20 and the square does not touch the outline, although both are orange", any(p != orange and max(p) < 60 for p in row) and any(min(p) > 90 for p in row), str(row))
        close.screenshot(path=os.path.join(out, "u03_three_marks_%d.png" % (100 * scale)))
        close.close()

    # ================================================================ the brush: a colour that is ready, a code, any other
    picked = lambda: page.input_value(".code:visible").lower(), page.locator(".swatch input:checked").count(), page.locator(".swatch[data-on]").count()       # noqa: E731
    n = len(posts)
    check("the colours of the board, the first one in hand", [page.get_attribute(".swatches:visible label:nth-child(%d) input" % (i + 1), "value") for i in range(6)] == ["#ff8547", "#ffba59", "#91d39e", "#4fb9de", "#ac91ff", "#f5f6f8"]
          and page.input_value(".code:visible") == "#FF8547" and page.get_attribute(".swatches:visible input", "aria-label") == "orange, FF8547")
    page.click(".swatches:visible label:nth-child(4)")
    check("another one: its code follows", page.input_value(".code:visible") == "#4FB9DE" and page.locator(".swatches:visible input:checked").get_attribute("value") == "#4fb9de")
    page.fill(".code:visible", "7dd3fc")
    page.keyboard.press("Enter")
    check("a code: any colour, with or without its #", page.input_value(".code:visible") == "#7DD3FC" and page.locator(".swatch[data-on]:visible").count() == 1 and page.locator(".swatches:visible input[type=radio]:checked").count() == 0)
    page.fill(".code:visible", "#f0c")
    page.keyboard.press("Tab")
    check("three digits are enough", page.input_value(".code:visible") == "#FF00CC")
    page.fill(".code:visible", "#12")
    page.keyboard.press("Tab")
    wrong = page.is_visible("[id^=code-]:visible") and page.get_attribute(".code:visible", "aria-invalid") == "true"
    page.click(key("g"))
    quiet(page)
    check("what is not a code is said, and the brush keeps its colour", wrong and painted(page)[ISO["g"]] == "#ff00cc", str(painted(page)))
    page.keyboard.press("Control+z")
    page.fill(".swatches:visible input[type=color]", "#123456")
    check("any other one, in the browser's own window", page.input_value(".code:visible") == "#123456" and page.get_attribute(".code:visible", "aria-invalid") == "false" and page.is_hidden("[id^=code-]"))
    page.focus(".code:visible")
    page.keyboard.press("Control+z")
    quiet(page)
    check("Ctrl+Z in the field is the field's own: the keys stay", set(painted(page)) == ZQSD)

    # ================================================================ take the colour of a key, turn a key off
    page.click(".swatches:visible label:nth-child(3)")
    n = len(posts)
    page.click(key("w"), button="right")
    check("the right button takes the colour of a key, and paints nothing", page.input_value(".code:visible") == "#FF8547" and not drafts(n) and set(painted(page).values()) == {ORANGE})
    page.click(".swatches:visible label:nth-child(3)")
    page.click("[data-do=sample]")
    waiting = page.get_attribute("[data-do=sample]", "aria-pressed"), page.is_visible(".hint:has-text('Choisis une touche : le pinceau prend sa couleur.')"), page.get_attribute(".case", "data-brush")
    page.click(key("g"))
    none = page.is_visible(".hint:has-text('G n’a pas encore de couleur.')") and page.input_value(".code:visible") == "#91D39E"
    page.click(key("s"))
    quiet(page)
    check("so does the button: the next key gives its colour", waiting == ("true", True, "pick") and page.input_value(".code:visible") == "#FF8547" and page.get_attribute("[data-do=sample]", "aria-pressed") == "false"
          and page.get_attribute(".case", "data-brush") == "paint", str(waiting))
    check("a key without a colour says so, and the brush keeps its own", none and not drafts(n))
    page.click("[data-do=sample]")
    page.keyboard.press("Escape")
    put_down = page.get_attribute("[data-do=sample]", "aria-pressed") == "false" and page.get_attribute(".case", "data-brush") == "paint" and page.locator(".hint:has-text('Choisis une touche : le pinceau')").count() == 0
    page.click(key("g"), button="right")
    told = page.is_visible(".hint:has-text('G n’a pas encore de couleur.')")
    page.click(key("g"))
    quiet(page)
    check("Escape goes back to painting; what was said of a key goes away once it is painted", put_down and told and page.locator(".hint:has-text('G n’a pas encore de couleur.')").count() == 0 and painted(page)[ISO["g"]] == ORANGE)
    page.keyboard.press("Control+z")
    quiet(page)
    page.click("[data-do=off]")
    check("off: black on the brush, and no swatch pretends to be it", page.get_attribute("[data-do=off]", "aria-pressed") == "true" and page.input_value(".code:visible") == "#000000" and page.locator(".swatches:visible :is(input[type=radio]:checked, [data-on])").count() == 0)
    page.click(key("a"))
    page.click(key("h"))
    quiet(page)
    seen = painted(page)
    check("a key turned off shows a black square: it is not a key without a colour", seen[ISO["a"]] == seen[ISO["h"]] == BLACK and page.get_attribute(key("h"), "aria-label") == "H, LED éteinte"
          and page.get_attribute(key("j"), "aria-label") == "J, couleur non définie" and drafts(n)[-1]["colours"][ISO["h"]] == BLACK and standing()["changes"] == 5, str(seen))
    b = page.locator(key("h")).bounding_box()
    square = Image.open(io.BytesIO(page.screenshot(clip={"x": b["x"] + b["width"] - 14, "y": b["y"] + 2, "width": 12, "height": 12}))).convert("RGB")
    check("and that square can be seen on a dark key", square.getpixel((6, 6)) == (0, 0, 0) and min(square.getpixel((0, 6))) > 120, str([square.getpixel((x, 6)) for x in range(12)]))
    page.screenshot(path=os.path.join(out, "u04_turned_off.png"))
    page.click("[data-do=off]")
    check("pressed again: the last colour is back on the brush", page.input_value(".code:visible") == "#FF8547" and page.get_attribute("[data-do=off]", "aria-pressed") == "false")

    # ================================================================ the brightness: one change when the handle is let go
    n, usb_before = len(posts), len(kb.sent)
    value, said, early = drag(page, "[data-feature=colours] .slider input", 5)
    check("the handle moves and says its value, nothing is said to the panel", (value, said) == ("5", "5") and not early, "%s %s %s" % (value, said, early))
    check("let go: one change, and not a word to the keyboard", [d["brightness"] for d in drafts(n)] == [5] and len(kb.sent) == usb_before and full()["data"]["brightness"] == 5, str(drafts(n)))
    page.keyboard.press("Control+z")
    quiet(page)
    check("one Ctrl+Z for it too", page.input_value("[data-feature=colours] .slider input") == "2" and full()["data"]["brightness"] == 2 and full()["data"]["colours"][ISO["h"]] == BLACK)

    # ================================================================ sent: the colours, then the mode
    page.click(DROP)
    quiet(page)
    check("back to the keyboard's own colours: nothing waits, and that can be taken back", not standing()["pending"] and painted(page) == {} and not locked(page, UNDO))
    page.keyboard.press("Control+z")
    quiet(page)
    check("taken back: all of it waits again", standing()["changes"] == 5 and len(painted(page)) == 5)
    n, usb_before = len(posts), len(kb.sent)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    quiet(page)
    check("the button sends the map, then the mode that shows it", writes(usb_before) == ["04 23 x9", "04 13 x1"] and kb.blocks["lighting"] == cfg.custom_mode(2)
          and cfg.parse_colours(kb.blocks["colours"]) == {int(k): v for k, v in seen.items()}, str(kb.sent[usb_before:]))
    check("it says so, no dot is left, and the lighting follows", says(page) == "Envoyé, et relu à l’identique par le clavier." and page.locator(".dot:visible").count() == 0
          and says(page, ".told .hint").startswith("Dernier envoi connu : Couleurs par touche."), "%s | %s" % (says(page), says(page, ".told .hint")))
    page.keyboard.press("Control+z")
    quiet(page)
    check("Ctrl+Z after that: a change that waits, nothing on its own", standing()["pending"] and len(writes(usb_before)) == 2)
    page.keyboard.press("Control+y")
    quiet(page)
    check("and done again: nothing waits any more", not standing()["pending"])
    usb_before = len(kb.sent)
    check("an effect may have been chosen with Fn: the same colours can go once more", not locked(page, SEND) and "Renvoie ces couleurs si un effet a été choisi sur le clavier." in says(page), says(page))
    page.click(SEND)
    until(page, lambda: len(writes(usb_before)) == 2)
    quiet(page)
    check("sent again, and still no dot", writes(usb_before) == ["04 23 x9", "04 13 x1"] and page.locator(".dot:visible").count() == 0)

    # ================================================================ one effect for the whole keyboard
    page.click("[data-tab=lighting]")
    pick = "select[aria-labelledby=lighting-effect]"
    check("the other mode has its address, and says what the keyboard does now", page.url.endswith("#editor/light/lighting") and page.input_value(pick) == "custom" and locked(page, SEND)
          and "Choisis un effet" in says(page) and painted(page) == {}, says(page))
    n, usb_before = len(posts), len(kb.sent)
    page.select_option(pick, "7")
    quiet(page)
    check("an effect: one change; the keys do not pretend to know how it looks", len(drafts(n, "lighting")) == 1 and standing("lighting")["changes"] == 1 and painted(page) == {} and page.inner_text(".card:visible h2") == "Respiration"
          and page.locator(pick + " option").count() == 20, str(standing("lighting")))
    told = {}
    for name, to in (("brightness", 5), ("speed", 1)):
        told[name] = drag(page, "input[aria-labelledby=lighting-%s]" % name, to)
    check("brightness and speed: nothing before the handle is let go, then one change each", all(not t[2] for t in told.values()) and [t[0] for t in told.values()] == ["5", "1"] and len(drafts(n, "lighting")) == 3
          and (full("lighting")["data"]["brightness"], full("lighting")["data"]["speed"]) == (5, 1), "%s %s" % (told, drafts(n, "lighting")))
    check("and not a word to the keyboard", len(kb.sent) == usb_before, str(kb.sent[usb_before:]))
    page.click(".seg:visible label:nth-child(3)")
    page.click(".swatches:visible label:nth-child(4)")
    page.select_option(pick, "1")
    quiet(page)
    check("one colour that does not move: that is sure, every key shows it", set(painted(page).values()) == {"#4fb9de"} and len(painted(page)) == 84 and full("lighting")["data"]["direction"] == 2, str(full("lighting")["data"]))
    page.screenshot(path=os.path.join(out, "u05_effect.png"))
    page.click(".switch:visible")
    quiet(page)
    check("every colour instead of one: nothing left to choose there", page.is_hidden(".swatches") and painted(page) == {} and full("lighting")["data"]["multicolour"] is True)
    page.select_option(pick, "0")
    quiet(page)
    check("off: a black square on each key, and nothing else to choose", set(painted(page).values()) == {BLACK} and len(painted(page)) == 84 and page.is_hidden(".slider"))
    check("eight choices so far, eight changes", len(drafts(n, "lighting")) == 8, str(len(drafts(n, "lighting"))))
    page.focus(pick)
    for _ in range(7):
        page.keyboard.press("Control+z")
    seventh = page.input_value(pick), page.input_value("input[aria-labelledby=lighting-brightness]")
    page.keyboard.press("Control+z")
    quiet(page)
    check("and eight steps back, as fast as the user likes: nothing waits", seventh == ("7", "2") and not standing("lighting")["pending"] and page.input_value(pick) == "custom", "%s %s" % (seventh, full("lighting")["data"]))
    check("the way back is each mode's own", locked(page, UNDO) and not locked(page, REDO))
    page.select_option(pick, "1")
    quiet(page)
    n = len(posts)
    window = "[...document.querySelectorAll('input[type=color]')].find((e) => e.offsetParent)"
    page.evaluate("(colour) => { const i = %s; i.value = colour; i.dispatchEvent(new Event('input', { bubbles: true })); }" % window, "#112233")
    page.wait_for_timeout(200)
    trying = set(painted(page).values()), page.input_value(".code:visible"), drafts(n, "lighting")
    page.evaluate("() => %s.dispatchEvent(new Event('change', { bubbles: true }))" % window)
    quiet(page)
    check("any other colour: the keys show it while its window is open, and it is one change once it is closed", trying == ({"#112233"}, "#112233", []) and [d["color"] for d in drafts(n, "lighting")] == ["#112233"],
          "%s %s" % (trying, drafts(n, "lighting")))
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    quiet(page)
    page.click("[data-tab=colours]")
    check("the brush and the map are where they were", not locked(page, UNDO) and len(painted(page)) == 5)

    # ================================================================ the two go together
    page.click(key("k"))
    page.click("[data-tab=lighting]")
    page.select_option(pick, "7")
    quiet(page)
    both = page.locator("[role=tab] .dot:visible").count(), says(page)
    page.click("[data-tab=colours]")
    check("both wait: a dot on each, and each one says what becomes of the other", both[0] == 3 and "Tes couleurs par touche restent en attente." in both[1] and "L’effet global en attente sera abandonné." in says(page), "%s | %s" % (both, says(page)))
    page.click(SEND)
    until(page, lambda: not panel.status()["pending"])
    quiet(page)
    check("the colours are sent: the effect that waited is over, without a dot that nobody could explain", panel.status()["pending"] == [] and page.locator(".dot:visible").count() == 0 and full("lighting")["data"]["effect"] == "custom")
    page.click("[data-tab=lighting]")
    check("nor a way back to something that is gone", locked(page, UNDO) and page.input_value(pick) == "custom")
    page.select_option(pick, "3")
    quiet(page)
    page.click(SEND)
    until(page, lambda: not standing("lighting")["pending"])
    quiet(page)
    page.click("[data-tab=colours]")
    check("an effect is sent: the colours are still on the keyboard, and the page says they do not show", kb.blocks["lighting"][0] == 3 and len(painted(page)) == 6 and not standing()["pending"]
          and says(page).startswith("Le clavier a reçu un effet global depuis.") and says(page, ".told .hint").startswith("Dernier envoi connu : Touche éteinte."), "%s | %s" % (says(page), says(page, ".told .hint")))
    page.click(key("l"))
    page.keyboard.press("Control+z")
    quiet(page)
    check("painted and taken back meanwhile: no dot either", not standing()["pending"] and page.locator(".dot:visible").count() == 0, str(standing()))

    # ================================================================ refused half way
    page.click("[data-group=arrows]")
    quiet(page)
    kb.refuses = "lighting"
    usb_before, n = len(kb.sent), len(posts)
    page.click(SEND)
    failed = until(page, lambda: standing()["status"] == "failed" or full()["error"])
    check("the mode is refused after the colours: said, and they still wait", failed and until(page, lambda: "n’a pas été confirmée" in says(page)) and writes(usb_before) == ["04 23 x9", "04 13 x1"], says(page))
    check("the keyboard is read again on its own, and what waits is kept", until(page, lambda: ("features/colours/read", {"keep": True}) in posts[n:] and not full()["unread"]) and standing()["pending"] and standing()["changes"] == 1, str(standing()))
    quiet(page)
    check("the reason stays in sight, on the strip too", "n’a pas été confirmée" in says(page) and "Échec de l’envoi" in page.inner_text(".strip"), "%s | %s" % (says(page), page.inner_text(".strip")))
    page.click(SEND)
    check("sent again: over", until(page, lambda: not panel.status()["pending"]) and until(page, lambda: page.locator(".dot:visible").count() == 0) and kb.blocks["lighting"][0] == 0x80)

    # ================================================================ painted while the last colours are on their way
    page.click(key("b"))
    quiet(page)
    kb.wait = 0.02
    usb_before = len(kb.sent)
    page.click(SEND)
    until(page, lambda: standing()["status"] == "sending")
    sending = says(page), locked(page, SEND)
    page.click(key("v"))
    kb.wait = 0.0
    until(page, lambda: standing()["status"] != "sending")
    quiet(page)
    held = cfg.parse_colours(kb.blocks["colours"])
    check("painted while the others are on their way: they go, this one waits", sending == ("Envoi au clavier…", True) and int(ISO["b"]) in held and int(ISO["v"]) not in held and standing()["changes"] == 1
          and writes(usb_before) == ["04 23 x9", "04 13 x1"] and painted(page)[ISO["v"]] == ORANGE, "%s %s %s" % (sending, standing(), writes(usb_before)))
    page.keyboard.press("Control+z")
    quiet(page)
    check("and it can be taken back alone", not standing()["pending"] and ISO["b"] in painted(page) and ISO["v"] not in painted(page), str(standing()))

    # ================================================================ from the list of what waits, and in another window
    page.click(key("n"))
    quiet(page)
    page.click(".strip .btn")
    line = page.inner_text("[data-line=colours]").split("\n")
    page.click("[data-place=settings]")
    page.click(".strip .btn")
    page.click("[data-line=colours]")
    check("the list says how many keys, and leads to them", line == ["Couleurs", "1 touche", "1"] and page.url.endswith("#editor/light/colours") and page.is_visible("[data-group=moves]"), str(line))
    panel.board.draft("colours", {"colours": {ISO["b"]: "#123456"}, "brightness": 2})
    until(page, lambda: painted(page) == {ISO["b"]: "#123456"})
    check("changed from somewhere else: shown, and the way back does not mix the two", painted(page) == {ISO["b"]: "#123456"} and locked(page, UNDO))
    panel.board.draft("colours", None)
    page.close()

    # ================================================================ a narrow window: the brush stays in the hand
    page = opened(width=1000, height=800)
    until(page, lambda: len(painted(page)) > 5)
    n = len(posts)
    page.click(key("d"))
    quiet(page)
    check("narrow: painting does not open the inspector over the keyboard", page.locator("[data-group=moves]:visible").count() == 0 and page.get_attribute(key("d"), "aria-pressed") == "true" and page.is_visible(".told"))
    page.click(".opener:visible")
    check("the button does", until(page, lambda: page.is_visible("[data-group=moves]")))
    page.close()

    # ================================================================ a firmware that cannot give the colours back
    panel.board.draft("colours", None)
    mute = Keyboard(pid=0x54EB, version=0x0117)
    mute.deaf = "colours"
    usb.plug(mute)
    page = opened(locale="en-GB")
    until(page, lambda: full()["readable"] is False)
    quiet(page)
    check("in English, on a keyboard that cannot say: painted all the same, and it is told", page.inner_text("[data-tab=colours]").strip() == "Per key" and not locked(page, "[data-group=moves]")
          and page.inner_text("[data-group=moves]") == "WASD", says(page))
    page.click("[data-group=moves]")
    quiet(page)
    check("the panel can only show what it sent itself", "This firmware does not give its colours back" in says(page) and standing()["pending"], says(page))
    page.click(DROP)
    page.wait_for_selector("dialog[open]")
    page.keyboard.press("Escape")
    page.wait_for_selector("dialog[open]", state="detached")
    kept = standing()["pending"], len(painted(page))
    page.click(DROP)
    page.click("dialog[open] [data-do=yes]")
    quiet(page)
    check("nobody knows what this keyboard holds: there is no way back from a dropped change, so it is asked first", kept == (True, 4) and not standing()["pending"] and painted(page) == {}, str(kept))
    page.click("[data-group=moves]")
    quiet(page)
    page.click(SEND)
    until(page, lambda: not standing()["pending"])
    check("sent", cfg.parse_colours(mute.blocks["colours"]) == {int(ANSI[k]): ORANGE for k in "wasd"}, str(cfg.parse_colours(mute.blocks["colours"])))
    page.close()

    check("no error in the page", not errors, str(errors[:3]))
    check("the fake keyboards never got anything they did not expect", not kb.faults and not mute.faults, str((kb.faults + mute.faults)[:3]))
    browser.close()

server.shutdown()
panel.close()
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
