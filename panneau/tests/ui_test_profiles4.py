#!/usr/bin/env python3
"""
ui_test_profiles4.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright), eighth part: the profiles (boards 20 and
21) and their way into the editor. The two lists and what is in each profile, without a word to the keyboard; one that is kept, imported,
exported, opened as changes that wait, applied or deleted; what is said before something would be lost, and once an application stopped on the
way. What is looked at each time: what the user sees, what the page asked the panel, and what the keyboard received. The profiles of the older
interface are in ui_test_profiles.py. On a fake keyboard: no hardware, no MSI file.

Usage:  python ui_test_profiles4.py <out dir> [chrome]
"""

import io
import json
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_config as cfg  # noqa: E402
import gk600_layout as lay  # noqa: E402
from gk600.app.profiles import words  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
errors, results, posts = [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


class Keyboard(fake.FakeKeyboard):
    """refuses: the block whose end it does not confirm, once. deaf: the blocks it cannot give back. slow: called before a block is written;
    reading: before one is given back, with its name."""
    refuses, deaf, slow, reading = None, (), None, None

    def _op_02(self, p, n, r):
        if self.job and self.job["what"] == self.refuses and "data" in self.job:
            self.job = self.opened = self.refuses = None
            return False
        return super()._op_02(p, n, r)

    def _read(self, p, n, r):
        name = fake.READ[p[1]].name
        if self.reading:
            self.reading(name)
        return False if name in self.deaf else super()._read(p, n, r)

    def _write(self, p, n, r):
        if self.slow:
            self.slow()
        return super()._write(p, n, r)


def opened(where="#profiles", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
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


def quiet(page, ms=250):
    """Nothing more is on its way to the panel."""
    n = -1
    while n != len(posts):
        n = len(posts)
        page.wait_for_timeout(ms)


def text(page, selector):
    """What is written there; "" when there is nothing to be seen."""
    e = page.locator(selector + " >> visible=true")
    return re.sub(r"\s+", " ", e.first.inner_text()).strip() if e.count() else ""


def verbs(since):
    return [path for path, _ in posts[since:]]


def bodies(since, verb):
    return [body for path, body in posts[since:] if path == verb]


def drafts(since):
    return {path.split("/")[1]: body["data"] for path, body in posts[since:] if path.endswith("/draft")}


def told(kb, since):
    """The blocks the keyboard was given."""
    return [s[3:5] for s in kb.sent[since:] if s[3:5] in ("11", "13", "15", "17", "23", "27")]


def put(name, saved, *parts, pid=None, backup=False, **more):
    """A profile that is already on this PC."""
    p = dict({"format": "gk600-profile", "version": 1, "name": name, "saved": saved}, **{k: WHOLE[k] for k in parts}, **more)
    if backup:
        p.update(backup=True, raw={"keys": "00ff"})
    os.makedirs(panel.shelf.folder, exist_ok=True)
    with open(os.path.join(panel.shelf.folder, (pid or name.lower()) + ".json"), "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False)
    return p


def clear():
    for f in os.listdir(panel.shelf.folder) if os.path.isdir(panel.shelf.folder) else []:
        os.remove(os.path.join(panel.shelf.folder, f))


def listed(page, group="mine"):
    """[(name, what is said under it, how many blocks)] of a list, as they are shown."""
    return [tuple(x) for x in page.eval_on_selector_all("[data-role=%s] .line" % group, "(all) => all.map((e) => ['.name', '.what > :last-child', '.measure'].map((s) => e.querySelector(s).textContent))")]


def rows(page, where=".profiles .inspector"):
    """The blocks, one line each: {"Touches": "sur le clavier"...}."""
    return dict(page.eval_on_selector_all(where + " .blocks li", "(all) => all.map((e) => [...e.querySelectorAll('span')].map((s) => s.textContent)).map(([a, b]) => [a, b || ''])"))


def ready(page):
    """The window has read what it wanted."""
    return until(page, lambda: page.locator(DIALOG).count() == 1 and "Lecture" not in text(page, DIALOG) and "Reading" not in text(page, DIALOG))


def waiting():
    return set(panel.status()["pending"])


def seen(page, ms=1800):
    """Changed by somebody else than this page: it asks again every 1.5 s."""
    page.wait_for_timeout(ms)


def day(words):
    """A day of 2026, as the page says it: the year too, once it is another one."""
    return words if time.localtime().tm_year == 2026 else words + " 2026"


def file_of(name, content):
    path = os.path.join(out, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
    return path


def tap(*codes):
    return [s for c in codes for s in ({"t": "down", "code": c}, {"t": "delay", "ms": 20}, {"t": "up", "code": c}, {"t": "delay", "ms": 10})]


ISO = {k["id"]: str(k["idx"]) for k in lay.keys("iso")}
BLOCKS = ["macros", "keys", "fnkeys", "colours", "lighting", "settings"]
NAMES = ["Macros", "Touches", "Couche Fn", "Couleurs par touche", "Éclairage", "Réglages du clavier"]
SENTENCE = "Macros, touches, couche Fn, couleurs par touche, éclairage et réglages du clavier"
SCOPE = "Chaque profil contient la configuration du clavier. Les médias TFT restent séparés."
LIGHT = "L’USB renvoie le dernier effet envoyé par un logiciel. Un effet choisi sur le clavier reste invisible."
WARNING = "Les blocs présents dans ce profil remplaceront ceux du clavier. En cas d’interruption, certains peuvent déjà avoir été écrits."
INTERRUPTED = "Application interrompue. Relis le clavier pour vérifier les blocs déjà appliqués."
OFF, MUTE = {"type": "disabled"}, {"type": "media", "code": 0xE2}
WHOLE = {"macros": [{"name": "Coller", "steps": tap(0x19)}, None, {"name": "Copier", "steps": tap(0x06)}], "keys": {ISO["f6"]: {"type": "macro", "index": 0, "mode": 0, "count": 1}}, "fnkeys": {ISO["f5"]: {"type": "key", "mods": 10, "code": 0x16}},
         "colours": {"colours": {ISO["z"]: "#ff8547", ISO["q"]: "#4fb9de"}, "brightness": 4}, "lighting": {"effect": "custom", "brightness": 4},
         "settings": {"no_win": True, "no_alt_f4": False, "no_alt_tab": False, "fn_toggle": False, "sleep": 3, "debounce": 1}}
buffer = io.BytesIO()
Image.new("RGB", (160, 96), "#203040").save(buffer, "GIF")
GIF = buffer.getvalue()
DIALOG, YES, NO = "dialog[open]", "dialog[open] [data-do=yes]", "dialog[open] [data-do=no]"
KEEP, IMPORT, READ = ".profiles [data-do=keep]", ".profiles input[type=file]", "[data-do=read]"
OPEN, APPLY, EXPORT, DELETE = ".profiles [data-do=propose]", ".profiles [data-do=apply]", ".profiles [data-do=export]", ".profiles [data-do=delete]"
CHOOSER, MENU, STRIP, TOLD = "[data-do=profile]", ".menu:popover-open", ".strip", "[data-role=told]"
SIDE = ".profiles .inspector"
locked = lambda page, selector: page.get_attribute(selector, "aria-disabled") == "true"       # noqa: E731
line = lambda pid: ".profiles [data-profile='%s']" % pid                                        # noqa: E731

kb = Keyboard(keys=cfg.build_keys({ISO["f9"]: MUTE}), settings=cfg.build_settings({"sleep": 1}))
usb, panel, server = fake.new_panel(kb, thread=True)
panel.status()

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ================================================================ the lists, and what is in a profile (board 20)
    page = opened()
    check("nothing yet: it is said, with the two ways to have one", "Aucun profil sur ce PC" in text(page, "[data-role=mine]") and "Aucune sauvegarde" in text(page, "[data-role=backups]") and not locked(page, KEEP) and text(page, KEEP) == "Enregistrer sur ce PC"
          and text(page, ".profiles [data-do=import]") == "Importer" and page.locator(APPLY + ":visible").count() == 0, text(page, ".profiles .scene"))
    check("the rule about the screen is at the top, always", text(page, ".profiles .head + .lead") == SCOPE)
    page.screenshot(path=os.path.join(out, "x01_nothing.png"))

    put("Jeu du soir", "2026-12-24 18:36", *BLOCKS, pid="jeu-du-soir-a1b2c3")
    put("Bureau", "2026-12-23 09:12", "macros", "keys", "fnkeys", "settings")
    put("Montage", "2025-12-20 14:05", "macros", "keys")
    put("Keyboard backup 2026-12-24 18:08", "2026-12-24 18:08", "macros", "keys", "fnkeys", "lighting", "settings", pid="backup-20261224-180801", backup=True)
    page.close()
    n, m = len(kb.sent), len(posts)
    page = opened()
    until(page, lambda: len(listed(page)) == 3)
    check("two groups. The ones of this PC, the newest first: its name, its day, how many blocks", listed(page) == [("Jeu du soir", day("24 déc.") + " · 18:36", "6 blocs"), ("Bureau", day("23 déc.") + " · 09:12", "4 blocs"), ("Montage", "20 déc. 2025 · 14:05", "2 blocs")] and text(page, ".profiles .chip") == "3 profils", str(listed(page)))
    check("the backups of the panel are apart, with the names of their blocks", listed(page, "backups") == [(day("Sauvegarde du 24 décembre"), "18:08 · Macros, touches, couche Fn, éclairage et réglages du clavier", "5 blocs")] and "Une copie peut être partielle" in text(page, "[data-role=backups] .hint"), str(listed(page, "backups")))
    check("the newest one is open: where it is kept, its name, its day, and the exact names of its blocks", text(page, SIDE + " .eyebrow").upper() == "PROFIL LOCAL / JSON" and text(page, SIDE + " h2") == "Jeu du soir" and text(page, SIDE + " .measure") == "24/12/2026 18:36"
          and list(rows(page)) == NAMES and page.evaluate("location.hash") == "#profiles/jeu-du-soir-a1b2c3", "%s %s" % (text(page, SIDE), rows(page)))
    check("what USB says of the lights is said where there are some", text(page, SIDE + " .hint") == LIGHT)
    page.screenshot(path=os.path.join(out, "x02_board20.png"))
    page.click(line("montage"))
    check("another one: only the blocks that are in it", list(rows(page)) == NAMES[:2] and text(page, SIDE + " h2") == "Montage" and text(page, SIDE + " .measure") == "20/12/2025 14:05" and LIGHT not in text(page, SIDE) and page.get_attribute(line("montage"), "aria-current") == "true"
          and page.locator(".profiles [aria-current]").count() == 1 and page.evaluate("location.hash") == "#profiles/montage", "%s %s" % (rows(page), text(page, SIDE)))
    page.click(line("backup-20261224-180801"))
    check("a backup is said to be one", text(page, SIDE + " .eyebrow").upper() == "SAUVEGARDE AUTOMATIQUE / JSON" and text(page, SIDE + " h2") == day("Sauvegarde du 24 décembre") and list(rows(page)) == [NAMES[i] for i in (0, 1, 2, 4, 5)])
    quiet(page)
    check("all of this without a word to the keyboard, and nothing asked of the panel but its list", len(kb.sent) == n and len(posts) == m, "%s %s" % (kb.sent[n:], posts[m:]))

    page.route("**/api/profiles", lambda r: r.fulfill(status=500, content_type="application/json", body='{"ok": false, "error": "internal"}'))
    page.click("[data-place=settings]")
    page.click("[data-place=profiles]")
    said = until(page, lambda: page.is_visible("[data-role=lost]"))
    check("the list cannot be read again: said, with a way to try once more, and the last one stays", said and "dernière liste connue" in text(page, "[data-role=lost]") and len(listed(page)) == 3, text(page, "[data-role=lost]"))
    page.unroute("**/api/profiles")
    page.click("[data-do=retry]")
    check("once more: it is there", until(page, lambda: page.is_hidden("[data-role=lost]")) and len(listed(page)) == 3)

    for i in range(6):
        put("Keyboard backup", "2026-11-%02d 08:00" % (i + 1), "keys", pid="backup-202611%02d-080000" % (i + 1), backup=True)
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    backups = lambda: sum(p["backup"] for p in panel.profiles())                                # noqa: E731  the editor reads the keys: the panel may make one meanwhile
    until(page, lambda: text(page, "[data-do=more]") == "Voir les %d sauvegardes plus anciennes" % (backups() - 5))
    few = len(listed(page, "backups")), text(page, "[data-do=more]"), backups()
    page.click("[data-do=more]")
    check("there is one more backup each time the panel is started: the older ones are only shown when they are asked for", few[:2] == (5, "Voir les %d sauvegardes plus anciennes" % (few[2] - 5)) and few[2] in (7, 8) and len(listed(page, "backups")) >= 7 and text(page, "[data-do=more]") == "Voir seulement les plus récentes", str(few))
    page.close()
    put("Été", "2026-07-01 10:00", "settings", pid="Été 100 % (1)")
    page = opened()
    until(page, lambda: len(listed(page)) == 4)
    page.click(line("Été 100 % (1)"))
    picked, where = text(page, SIDE + " h2"), page.evaluate("location.hash")
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    check("the address opens one of them, whatever the name of its file is", picked == "Été" and until(page, lambda: text(page, SIDE + " h2") == "Été") and page.evaluate("location.hash") == where, "%s %s" % (picked, where))
    page.click("[data-place=settings]")
    page.click("[data-place=profiles]")
    check("another place and back: the one that was open still is, and the address says it", text(page, SIDE + " h2") == "Été" and page.evaluate("location.hash") == where, page.evaluate("location.hash"))
    page.evaluate("location.hash = '#profiles/nobody'")
    check("one that is not there any more: another is open instead", until(page, lambda: text(page, SIDE + " h2") == "Jeu du soir") and page.evaluate("location.hash") == "#profiles/jeu-du-soir-a1b2c3")
    clear()
    page.close()

    # ================================================================ the keyboard is read
    page = opened()
    panel.board.draft("fnkeys", {"actions": {ISO["f1"]: OFF}})
    seen(page)
    n = len(posts)
    page.click(READ)
    check("the keyboard is read, block by block, and what waits stays", until(page, lambda: "Clavier relu" in text(page, TOLD)) and posts[n:] == [("features/%s/read" % b, {"keep": True}) for b in BLOCKS] and waiting() == {"fnkeys"}, "%s %s" % (posts[n:], text(page, TOLD)))
    check("what it held is in its backup, that is in the list now, without the blocks that never got anything", [x[1][8:] for x in listed(page, "backups")] == ["Macros, touches, couche Fn et réglages du clavier"], str(listed(page, "backups")))
    kb.deaf = ("macros", "keys")
    usb.plug()
    seen(page)
    check("unplugged: the button waits", locked(page, READ))
    usb.plug(kb)
    until(page, lambda: not locked(page, READ))
    page.click(READ)
    check("two of them cannot be read: they are named", until(page, lambda: "Lecture incomplète" in text(page, TOLD)) and text(page, TOLD) == "Lecture incomplète. Blocs non lus : macros et touches.", text(page, TOLD))
    kb.deaf = ()
    usb.plug()
    seen(page)
    usb.plug(kb)
    seen(page)
    panel.board.draft("fnkeys", None)
    seen(page)
    clear()

    # ================================================================ kept on this PC
    n, usb_before = len(posts), len(kb.sent)
    page.click(KEEP)
    ready(page)
    said = rows(page, DIALOG)
    check("each block is read again, and the window says where it comes from. What nobody ever set is left out", [p for p, _ in posts[n:]] == ["features/%s/read" % b for b in BLOCKS] and said == {**{x: "depuis le clavier" for x in NAMES}, NAMES[3]: "aucune donnée sur le clavier", NAMES[4]: "aucune donnée sur le clavier"}, "%s %s" % (posts[n:], said))
    check("it names the keyboard, and proposes a name that is ready to be replaced", "FORGE GK600 TKL · V1.20" in text(page, DIALOG).replace("Forge gk600 tkl", "FORGE GK600 TKL") and page.evaluate("(document.activeElement.selectionEnd - document.activeElement.selectionStart) === document.activeElement.value.length")
          and page.input_value(DIALOG + " .field").startswith("Profil du ") and page.is_hidden("[data-do=mine]"), text(page, DIALOG))
    page.screenshot(path=os.path.join(out, "x03_keep.png"))
    page.fill(DIALOG + " .field", "  ")
    nameless = locked(page, YES), text(page, DIALOG + " .hint")
    page.fill(DIALOG + " .field", "y" * 70)
    longest = len(page.input_value(DIALOG + " .field"))
    page.fill(DIALOG + " .field", "Départ")
    n = len(posts)
    page.keyboard.press("Enter")
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("no name: it waits, and says so; 60 letters at most", nameless == (True, "Donne un nom à ce profil.") and longest == 60, "%s %s" % (nameless, longest))
    sent = bodies(n, "profiles/save")
    check("Enter keeps it: one file, format 1, with these blocks and no other", len(sent) == 1 and set(sent[0]["profile"]) == {"format", "version", "name", "macros", "keys", "fnkeys", "settings"} and sent[0]["profile"]["format"] == "gk600-profile" and sent[0]["profile"]["version"] == 1
          and sent[0]["profile"]["keys"] == {ISO["f9"]: MUTE} and sent[0]["profile"]["fnkeys"] == {} and sent[0]["profile"]["macros"] == [] and sent[0]["profile"]["settings"]["sleep"] == 1, str(sent))
    check("said for a moment, and it is the one that is open now", until(page, lambda: "Enregistré sur ce PC" in text(page, STRIP)) and "Départ" in text(page, STRIP) and text(page, SIDE + " h2") == "Départ" and listed(page)[0][0] == "Départ", text(page, STRIP))
    check("the keyboard was only read", not told(kb, usb_before))
    check("the keyboard has all of it: each block says so", until(page, lambda: set(rows(page).values()) == {"sur le clavier"}), str(rows(page)))

    called = []
    for answer in (YES, NO):
        page.click(KEEP)
        ready(page)
        called.append(page.input_value(DIALOG + " .field"))
        page.click(answer)
        until(page, lambda: page.locator(DIALOG).count() == 0)
    check("a second one the same day: the name that is proposed is not taken yet", called[1] == called[0] + " (2)", str(called))
    late, n = [], len(posts)
    page.route("**/api/features/*/read", lambda r: late.append(r))
    page.click(KEEP)
    until(page, lambda: len(late) == 1)
    waits = locked(page, YES), text(page, DIALOG + " .hint >> nth=-1")
    page.click(NO)
    late[0].continue_()
    page.wait_for_timeout(700)
    read = [p for p, _ in posts[n:]]
    page.unroute("**/api/features/*/read")
    check("nothing is kept while it reads the keyboard; closed meanwhile, it stops there", waits[0] and "Lecture" in waits[1] and page.locator(DIALOG).count() == 0 and read == ["features/macros/read"], "%s %s" % (waits, read))
    os.remove(os.path.join(panel.shelf.folder, next(p["id"] for p in panel.profiles() if p["name"] == called[0]) + ".json"))
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")

    # ---- with what waits
    panel.board.draft("keys", {"actions": {ISO["f9"]: MUTE, ISO["f1"]: OFF}})
    panel.board.draft("colours", {"colours": {ISO["d"]: "#ff0000"}, "brightness": 2})
    seen(page)
    page.keyboard.press("Control+s")
    ready(page)
    said = rows(page, DIALOG)
    check("Ctrl + S does the same. What waits is in it, and the colours bring the mode that shows them", page.is_visible(".asks .switch") and page.is_checked("[data-do=mine]") and said[NAMES[1]] == said[NAMES[3]] == "avec tes modifications" and said[NAMES[4]] == "mode par touche, avec tes couleurs" and said[NAMES[5]] == "depuis le clavier"
          and "restent en attente" in text(page, DIALOG), str(said))
    n = len(posts)
    page.fill(DIALOG + " .field", "Avec")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    p = bodies(n, "profiles/save")[0]["profile"]
    check("what is kept is what waits; and it still waits, with its dots", p["keys"] == {ISO["f9"]: MUTE, ISO["f1"]: OFF} and p["colours"] == {"colours": {ISO["d"]: "#ff0000"}, "brightness": 2} and p["lighting"] == {"effect": "custom", "brightness": 2} and waiting() == {"keys", "colours"}
          and page.is_visible("[data-place=editor] .dot") and until(page, lambda: "modifications en attente" in text(page, STRIP)), "%s %s" % (p, waiting()))
    page.click(KEEP)
    ready(page)
    page.click(".asks .switch")
    said = rows(page, DIALOG)
    page.fill(DIALOG + " .field", "Sans")
    n = len(posts)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    p = bodies(n, "profiles/save")[0]["profile"]
    check("without them: what the keyboard holds, and nothing else", said[NAMES[1]] == "depuis le clavier" and said[NAMES[3]] == "aucune donnée sur le clavier" and p["keys"] == {ISO["f9"]: MUTE} and "colours" not in p and "lighting" not in p and waiting() == {"keys", "colours"}, "%s %s" % (said, p))
    panel.board.draft("macros", {"macros": [{"name": "Long", "steps": tap(*[4] * 200)}]})
    panel.board.draft("keys", None)
    panel.board.draft("colours", None)
    seen(page)
    page.click(KEEP)
    ready(page)
    said = rows(page, DIALOG)[NAMES[0]]
    page.fill(DIALOG + " .field", "Sans la longue")
    n = len(posts)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("a change that could not be sent as it is does not go in it: the keyboard's own macros do, and it is said", said == "modification à corriger : version du clavier" and bodies(n, "profiles/save")[0]["profile"]["macros"] == [] and waiting() == {"macros"}, said)
    panel.board.draft("macros", None)
    seen(page)

    panel.board.draft("colours", {"colours": {ISO["d"]: "#ff0000"}, "brightness": 2})
    panel.board.draft("lighting", {"effect": 3, "brightness": 1})
    seen(page)
    page.click(KEEP)
    ready(page)
    said, n = rows(page, DIALOG), len(posts)
    page.fill(DIALOG + " .field", "Effet")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    p = bodies(n, "profiles/save")[0]["profile"]
    check("the colours wait, and an effect too: both are kept as they are, the effect with every setting it has", said[NAMES[3]] == said[NAMES[4]] == "avec tes modifications" and p["colours"]["brightness"] == 2
          and p["lighting"] == {"effect": 3, "color": "#ff0000", "multicolour": False, "brightness": 1, "speed": 3, "direction": 0}, "%s %s" % (said, p.get("lighting")))
    panel.board.draft("colours", None)
    panel.board.draft("lighting", None)
    seen(page)

    # ---- a copy that is not whole
    fails = []

    def once(r):
        if fails:
            r.continue_()
        else:
            fails.append(r.request.url)
            r.fulfill(status=400, content_type="application/json", body='{"ok": false, "error": "timeout", "detail": ""}')
    page.route("**/api/features/fnkeys/read", once)
    page.click(KEEP)
    ready(page)
    first = rows(page, DIALOG)[NAMES[2]], page.is_visible(DIALOG + " [data-do=reread]"), text(page, YES)
    n = len(posts)
    page.click(DIALOG + " [data-do=reread]")
    ready(page)
    page.unroute("**/api/features/fnkeys/read")
    check("a read that went wrong: it is said, and the keyboard can be read again from there; then the copy is whole", len(fails) == 1 and first[1:] == (True, "Enregistrer une copie partielle") and [p for p, _ in posts[n:]] == ["features/%s/read" % b for b in BLOCKS]
          and rows(page, DIALOG)[NAMES[2]] == "depuis le clavier" and text(page, YES) == "Enregistrer sur ce PC" and page.is_hidden(DIALOG + " [data-do=reread]"), "%s %s" % (first, rows(page, DIALOG)))
    page.click(NO)
    kb.deaf = ("fnkeys",)
    usb.plug()
    seen(page)
    usb.plug(kb)
    seen(page)
    page.click(KEEP)
    ready(page)
    said, word, n = text(page, DIALOG + " .alert"), text(page, YES), len(posts)
    page.keyboard.press("Enter")
    page.wait_for_timeout(300)
    kept = bodies(n, "profiles/save")
    page.screenshot(path=os.path.join(out, "x04_partial.png"))
    check("a block cannot be read: the copy is said to be partial, what is missing is named, and Enter is not enough", said == "Copie partielle Blocs absents : couche Fn." and word == "Enregistrer une copie partielle" and not kept and rows(page, DIALOG)[NAMES[2]] == "ce firmware ne rend pas ce bloc", "%s %s %s" % (said, word, rows(page, DIALOG)))
    page.fill(DIALOG + " .field", "Partiel")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("the user says yes to that: it is kept without it", "fnkeys" not in bodies(n, "profiles/save")[0]["profile"] and "keys" in bodies(n, "profiles/save")[0]["profile"] and until(page, lambda: text(page, SIDE + " h2") == "Partiel") and rows(page) and NAMES[2] not in rows(page))
    kb.deaf = ()
    usb.plug()
    seen(page)
    page.click(KEEP)
    ready(page)
    check("no keyboard, and nothing waits: there is nothing to keep, never an empty profile", locked(page, YES) and "Rien à enregistrer" in text(page, DIALOG) and "Branche un clavier" in text(page, DIALOG), text(page, DIALOG))
    page.keyboard.press("Escape")
    panel.board.draft("settings", dict(WHOLE["settings"], sleep=0))
    seen(page)
    page.click(KEEP)
    ready(page)
    page.fill(DIALOG + " .field", "Hors ligne")
    n = len(posts)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    p = bodies(n, "profiles/save")[0]["profile"]
    check("no keyboard, but something waits: that can be kept", p["settings"]["sleep"] == 0 and not {"keys", "fnkeys", "macros", "colours", "lighting"} & set(p), str(p))
    usb.plug(kb)
    seen(page)

    # ---- it goes wrong
    page.click(KEEP)
    ready(page)
    page.fill(DIALOG + " .field", "Têtu")
    real, panel.shelf.save = panel.shelf.save, lambda p: open(os.path.join(out, "nobody", "file"))
    n = len(os.listdir(panel.shelf.folder))
    page.click(YES)
    check("the file cannot be written: said, the window stays, with the name, and what waits too", until(page, lambda: "erreur" in text(page, DIALOG + " .alert")) and page.input_value(DIALOG + " .field") == "Têtu" and waiting() == {"settings"} and len(os.listdir(panel.shelf.folder)) == n, text(page, DIALOG))
    panel.shelf.save = real
    page.click(YES)
    check("once more: it is kept", until(page, lambda: page.locator(DIALOG).count() == 0 and listed(page)[0][0] == "Têtu"), str(listed(page)))
    panel.board.draft("settings", None)
    seen(page)

    # ================================================================ from a file
    clear()
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    until(page, lambda: "Aucun profil" in text(page, "[data-role=mine]"))
    n, usb_before = len(posts), len(kb.sent)
    head = {"format": "gk600-profile", "version": 1, "name": "Ailleurs"}
    files = {"cut.json": '{"format": "gk600-pro', "list.json": [1, 2], "theme.json": {"name": "Neon"}, "later.json": dict(head, version=2, **WHOLE), "none.json": head, "blank.json": dict(head, colours={"colours": {}, "brightness": 5}),
             "other.json": dict(head, format="gk600-theme", **WHOLE), "large.json": json.dumps(dict(head, **WHOLE)) + " " * (1 << 20)}
    said = {}
    for name, content in files.items():
        page.set_input_files(IMPORT, file_of(name, content))
        until(page, lambda: page.is_visible(TOLD))
        said[name] = text(page, TOLD), page.locator(DIALOG).count()
        page.evaluate("document.querySelector('[data-role=told] p').textContent = ''")
    check("a file that is not a profile of format 1, or that has no block: said, and nothing is asked of the panel", set(said.values()) == {("Ce fichier n’est pas un profil de clavier valide. Vérifie le format.", 0)} and not posts[n:], "%s %s" % (said, posts[n:]))
    theirs = dict(head, backup=True, saved="2026-10-02 21:15", raw={"keys": "00"}, **WHOLE)
    page.set_input_files(IMPORT, file_of("theirs.json", theirs))
    ready(page)
    said = text(page, DIALOG)
    page.screenshot(path=os.path.join(out, "x05_import.png"))
    check("what is in it is shown first: the file, its name, its day, its blocks", "theirs.json" in said.lower() and "6 blocs 02/10/2026 21:15" in said and SENTENCE + "." in said and "Rien n’est envoyé au clavier" in said and "Cette sauvegarde automatique devient un profil ordinaire de ce PC." in said and page.input_value(DIALOG + " .field") == "Ailleurs" and not posts[n:], said)
    page.click(NO)
    page.wait_for_timeout(200)
    check("no: nothing is kept", not posts[n:] and not listed(page))
    page.set_input_files(IMPORT, file_of("theirs.json", theirs))
    ready(page)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    sent = bodies(n, "profiles/save")
    check("yes: it is one of this PC now, even if a panel had made it by itself. It is only kept: never applied", len(sent) == 1 and "backup" not in sent[0]["profile"] and {k: sent[0]["profile"][k] for k in WHOLE} == WHOLE and until(page, lambda: listed(page) and listed(page)[0][0] == "Ailleurs")
          and text(page, SIDE + " h2") == "Ailleurs" and verbs(n) == ["profiles/save"] and len(kb.sent) == usb_before, "%s %s" % (verbs(n), kb.sent[usb_before:]))
    n, m = len(posts), len(listed(page))
    page.set_input_files(IMPORT, file_of("theirs.json", dict(theirs, name="Leur nom")))
    ready(page)
    page.fill(DIALOG + " .field", " ")
    page.keyboard.press("Enter")
    page.wait_for_timeout(200)
    nameless = locked(page, YES), len(posts) - n, page.locator(DIALOG).count()
    page.fill(DIALOG + " .field", "Chez moi")
    page.keyboard.press("Enter")
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("the user gives it another name; without one, it waits", nameless == (True, 0, 1) and bodies(n, "profiles/save")[0]["profile"]["name"] == "Chez moi" and until(page, lambda: listed(page)[0][0] == "Chez moi"), "%s %s" % (nameless, listed(page)))
    os.remove(os.path.join(panel.shelf.folder, "%s.json" % next(x["id"] for x in panel.profiles() if x["name"] == "Chez moi")))
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line(next(x["id"] for x in panel.profiles() if x["name"] == "Ailleurs")))
    n = len(posts)
    page.set_input_files(IMPORT, file_of("wrong.json", dict(head, keys={"57": {"type": "key", "code": 0x99}})))
    ready(page)
    page.click(YES)
    check("a block that makes no sense: the panel refuses it, and it is said in the window", until(page, lambda: "n’est pas un profil de clavier valide" in text(page, DIALOG + " .alert")) and len(listed(page)) == m, text(page, DIALOG))
    page.click(NO)

    # ================================================================ to a file
    with page.expect_download() as got:
        page.click(EXPORT)
    with open(got.value.path(), encoding="utf-8") as f:
        copy = json.load(f)
    pid = page.evaluate("location.hash").split("/")[1]
    check("exported: the whole file, every field of it", copy == panel.profile_get(pid) and copy["raw"] == {"keys": "00"} and got.value.suggested_filename == "gk600-Ailleurs.json", "%s %s" % (got.value.suggested_filename, copy))
    put("Keyboard backup 2026-12-24 18:08", "2026-12-24 18:08", "keys", "macros", pid="backup-20261224-180801", backup=True)
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("backup-20261224-180801"))
    with page.expect_download() as got:
        page.click(EXPORT)
    with open(got.value.path(), encoding="utf-8") as f:
        copy = json.load(f)
    check("a backup too, with its bytes, and it can come back", got.value.suggested_filename == "gk600-backup-2026-12-24_18_08.json" and copy["backup"] and copy["raw"] == {"keys": "00ff"} and copy["macros"] == WHOLE["macros"], got.value.suggested_filename)

    # ================================================================ opened: changes that wait
    clear()
    put("Jeu du soir", "2026-12-24 18:36", *BLOCKS, pid="jeu")
    put("Ancien", "2026-01-01 10:00", "keys", pid="ancien", colours={"colours": {}, "brightness": 5}, lighting={"effect": 3, "color": "#00ff00", "multicolour": False, "brightness": 4, "speed": 2, "direction": 1})
    page.close()
    usb.plug()
    panel.status()
    usb.plug(kb)
    panel.status()
    page = opened("#profiles/jeu")
    n, usb_before = len(posts), len(kb.sent)
    page.click(OPEN)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    made = drafts(n)
    check("opened: what nobody had read is read first, then each block is a change that waits, the way its feature takes it", verbs(n)[:1] == ["profiles/get"] and {b["keep"] for p_, b in posts[n:] if p_.endswith("/read")} == {True} and made == {"macros": {"macros": WHOLE["macros"]}, "keys": {"actions": WHOLE["keys"]}, "fnkeys": {"actions": WHOLE["fnkeys"]}, "colours": WHOLE["colours"], "settings": WHOLE["settings"]}, str(made))
    check("nothing goes to the keyboard, and the user is where the first one can be looked at", not told(kb, usb_before) and "profiles/apply" not in verbs(n) and page.evaluate("location.hash").startswith("#editor/keys") and waiting() == {"macros", "keys", "fnkeys", "colours", "settings"}, "%s %s" % (page.evaluate("location.hash"), waiting()))
    check("the strip counts them, against what the keyboard holds", until(page, lambda: "modifications en attente" in text(page, STRIP)), text(page, STRIP))
    page.keyboard.press("Control+z")
    check("Ctrl + Z: the layer is what it was", until(page, lambda: waiting() == {"macros", "fnkeys", "colours", "settings"}) and panel.feature_state("keys")["data"]["actions"] == {ISO["f9"]: MUTE}, str(waiting()))
    page.keyboard.press("Control+y")
    until(page, lambda: "keys" in waiting())

    # ---- something waits already
    panel.board.draft("fnkeys", {"actions": {ISO["f2"]: OFF}})
    panel.board.draft("settings", None)
    seen(page)
    page.click("[data-place=profiles]")
    n = len(posts)
    page.click(OPEN)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    ticked = page.eval_on_selector_all(DIALOG + " input", "(all) => all.map((e) => [e.dataset.block, e.checked])")
    said = text(page, DIALOG)
    page.screenshot(path=os.path.join(out, "x06_open.png"))
    check("a block where something else waits is not taken without asking: it is named, and not ticked", ["fnkeys", False] in ticked and all(on for b, on in ticked if b != "fnkeys") and "Couche Fn 1 modification en attente" in said and "Couleurs par touche avec le mode par touche" in said and text(page, YES) == "Ouvrir 4 blocs", "%s %s" % (ticked, said))
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    quiet(page)
    check("only the ones that are ticked: what waited there still does", "fnkeys" not in drafts(n) and panel.feature_state("fnkeys")["data"]["actions"] == {ISO["f2"]: OFF} and "settings" in waiting(), "%s %s" % (drafts(n), waiting()))
    page.click("[data-place=profiles]")
    page.click(OPEN)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    for b in ("fnkeys", "macros", "keys", "fnkeys", "fnkeys"):
        page.click(DIALOG + " .check:has([data-block=%s])" % b)
    word, n = text(page, YES), len(posts)
    page.click(YES)
    check("ticked: the profile takes its place; what is not ticked any more is left alone", until(page, lambda: panel.feature_state("fnkeys")["data"]["actions"] == WHOLE["fnkeys"]) and word == "Ouvrir 3 blocs" and not {"macros", "keys"} & set(drafts(n)), "%s %s" % (word, set(drafts(n))))
    quiet(page)
    page.click("[data-place=profiles]")
    page.click(line("ancien"))
    check("a blank table of colours, that an older panel had kept, is not a block", list(rows(page)) == [NAMES[1], NAMES[4]], str(rows(page)))
    for b in BLOCKS:
        panel.board.draft(b, None)
    seen(page)
    n = len(posts)
    page.click(OPEN)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"))
    quiet(page)
    check("and it is not opened", set(drafts(n)) == {"keys", "lighting"} and waiting() == {"keys", "lighting"}, str(drafts(n)))
    for b in BLOCKS:
        panel.board.draft(b, None)
    put("Pareil", "2026-12-25 10:00", pid="pareil", keys={ISO["f9"]: MUTE})
    put("À la main", "2026-12-25 11:00", pid="main", settings=dict(WHOLE["settings"], sleep="3"))
    page.click("[data-place=profiles]")
    page.click(line("pareil"))
    page.click(OPEN)
    check("the keyboard already has it: nothing waits, and it is said", until(page, lambda: text(page, TOLD) == "Rien à ouvrir : le clavier a déjà ces blocs.") and not waiting() and page.evaluate("location.hash") == "#profiles/pareil", text(page, TOLD))
    page.click(line("main"))
    page.click(OPEN)
    check("a block the page cannot show, in a file written by hand: named, and nothing waits", until(page, lambda: text(page, TOLD) == "Blocs non ouverts, leur contenu n’a pas la forme attendue : réglages du clavier.") and not waiting(), text(page, TOLD))
    page.click("[data-place=settings]")
    check("and what is shown there is still what the keyboard has", page.evaluate("document.querySelector('[data-field=no_win] input').checked") is False and page.evaluate("document.querySelector('.strip').hidden"))
    page.click("[data-place=profiles]")

    # ---- the colours of the keys are there already, but the keyboard shows an effect
    effect, wrong = {"effect": 1, "color": "#ff0000", "multicolour": False, "brightness": 4, "speed": 3, "direction": 0}, len(errors)
    put("Couleurs", "2026-12-25 11:30", "colours", "lighting", pid="couleurs")
    panel.board.send("colours", WHOLE["colours"])
    panel.board.send("lighting", effect)
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("couleurs"))
    seen(page)
    n, usb_before = len(posts), len(kb.sent)
    page.click(OPEN)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/") or text(page, TOLD))
    quiet(page)
    check("the keyboard has these colours but does not show them: the mode alone waits, where it can be seen", drafts(n) == {"lighting": dict(effect, **WHOLE["lighting"])} and waiting() == {"lighting"} and page.evaluate("location.hash") == "#editor/light/lighting"
          and page.eval_on_selector("[aria-labelledby=lighting-effect]", "(e) => e.options[e.selectedIndex].textContent") == "Couleurs par touche" and not told(kb, usb_before), "%s %s %s" % (drafts(n), waiting(), text(page, TOLD)))
    if waiting():
        page.click("[data-do=send] >> visible=true")
    check("sent: a single block, and the keyboard shows them again", until(page, lambda: told(kb, usb_before) == ["13"] and not waiting(), 30) and [words(b, kb.blocks[b]) for b in ("colours", "lighting")] == [WHOLE["colours"]["colours"], WHOLE["lighting"]], "%s %s" % (told(kb, usb_before), waiting()))
    panel.board.draft("lighting", effect)
    page.click("[data-place=profiles]")
    seen(page)
    usb_before = len(kb.sent)
    page.click(OPEN)
    until(page, lambda: page.locator(DIALOG).count() == 1, 30)
    ticked = page.eval_on_selector_all(DIALOG + " input", "(all) => all.map((e) => [e.dataset.block, e.checked])")
    said = text(page, DIALOG)
    if ticked:
        page.click(DIALOG + " .check:has([data-block=lighting])")
        page.click(YES)
    check("shown, with another effect that waits: it is named, and gives way once the user agrees", ticked == [["lighting", False]] and "Éclairage 1 modification en attente" in said and until(page, lambda: not waiting(), 30) and not told(kb, usb_before), "%s %s %s" % (ticked, said, waiting()))
    until(page, lambda: page.locator(DIALOG).count() == 0, 30)
    put("Éteint", "2026-12-25 11:40", pid="eteint", lighting={"effect": 0})
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("eteint"))
    n = len(posts)
    page.click(OPEN)
    until(page, lambda: "lighting" in waiting(), 30)
    quiet(page)
    check("lights that are off, in a profile of an older panel that says nothing else: the other settings stay as they are", drafts(n) == {"lighting": dict(effect, effect=0)} and waiting() == {"lighting"} and len(errors) == wrong, "%s %s" % (drafts(n), errors[wrong:]))
    panel.board.draft("lighting", None)
    both = {}
    for pid, light in (("clair", {"effect": "custom", "brightness": 5}), ("deux", {"effect": 3, "brightness": 1})):
        put(pid.capitalize(), "2026-12-25 11:50", pid=pid, colours={"colours": {ISO["w"]: "#00ff00"}, "brightness": 2}, lighting=light)
        page.click("[data-place=editor]")
        page.click("[data-place=profiles]")
        page.click(line(pid))
        seen(page)
        n = len(posts)
        page.click(OPEN)
        until(page, lambda: "colours" in waiting(), 30)
        quiet(page)
        both[pid] = {k: (d.get("effect"), d.get("brightness")) for k, d in drafts(n).items()}, waiting()
        for b in ("colours", "lighting"):
            panel.board.draft(b, None)
        os.remove(os.path.join(panel.shelf.folder, pid + ".json"))
    panel.board.send("colours", {"colours": {ISO["q"]: "#111111"}, "brightness": 4})
    panel.board.send("lighting", effect)
    panel.board.draft("colours", WHOLE["colours"])
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("couleurs"))
    seen(page)
    n = len(posts)
    page.click(OPEN)
    until(page, lambda: page.evaluate("location.hash").startswith("#editor/"), 40)
    quiet(page)
    check("its colours wait already: that is the change, and nothing is added to it", drafts(n) == {} and waiting() == {"colours"} and page.locator(DIALOG).count() == 0, "%s %s" % (drafts(n), waiting()))
    panel.board.draft("colours", None)
    panel.board.send("colours", WHOLE["colours"])
    panel.board.send("lighting", effect)
    check("colours and the mode that shows them: one change, as bright as the mode says; colours and an effect: two", both == {"clair": ({"colours": (None, 5)}, {"colours"}), "deux": ({"colours": (None, 2), "lighting": (3, 1)}, {"colours", "lighting"})}, str(both))
    for pid in ("couleurs", "eteint"):
        os.remove(os.path.join(panel.shelf.folder, pid + ".json"))
    page.click("[data-place=profiles]")

    # ================================================================ applied (board 21)
    panel.board.draft("fnkeys", {"actions": {ISO["f2"]: OFF}})
    panel.board.draft("settings", dict(WHOLE["settings"], sleep=0))
    page.click(line("jeu"))
    seen(page)
    n, usb_before = len(posts), len(kb.sent)
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said = text(page, DIALOG)
    check("before anything is written: the profile, the question, the keyboard, each block, what it does to them", "jeu du soir" in said.lower() and "Appliquer les 6 blocs ?" in said and "FORGE GK600 TKL · V1.20 " + SENTENCE + "." in said and WARNING in said, said)
    check("what USB says of the lights once more, and that the screen stays as it is", LIGHT in said and "médias TFT restent inchangés" in said)
    check("what waits in these blocks would be lost: it is named, and the user has to say so", "Remplacer aussi mes modifications en attente : Couche Fn · 1, Réglages du clavier · 3" in said and locked(page, YES) and "Coche la case" in said, said)
    page.screenshot(path=os.path.join(out, "x07_waits.png"))
    page.click(YES, force=True)
    page.wait_for_timeout(200)
    asked = verbs(n)
    page.click(NO)
    page.wait_for_timeout(200)
    check("not ticked, or no: nothing is sent", asked == ["profiles/get"] and verbs(n) == ["profiles/get"] and not told(kb, usb_before) and waiting() == {"fnkeys", "settings"}, "%s %s" % (verbs(n), waiting()))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    page.click(DIALOG + " .check")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    sent = bodies(n, "profiles/apply")
    check("ticked: this profile, to the keyboard that was named", sent == [{"id": "jeu", "plug": panel.status()["keyboard"]["plug"]}], str(sent))
    check("the keyboard has it, in the order of MSI's software", told(kb, usb_before) == ["15", "11", "27", "23", "13", "13", "17"] and [words(b, kb.blocks[b]) for b in ("keys", "fnkeys", "lighting", "settings")] == [WHOLE[b] for b in ("keys", "fnkeys", "lighting", "settings")] and words("colours", kb.blocks["colours"]) == WHOLE["colours"]["colours"], str(told(kb, usb_before)))
    check("confirmed: said for a moment, nothing waits any more, and each block says that the keyboard has it", until(page, lambda: "Profil confirmé par le clavier" in text(page, STRIP)) and "Jeu du soir" in text(page, STRIP) and not waiting() and until(page, lambda: rows(page) == dict.fromkeys(NAMES, "sur le clavier")), "%s %s %s" % (text(page, STRIP), waiting(), rows(page)))

    n = len(posts)
    page.click(KEEP)
    ready(page)
    page.fill(DIALOG + " .field", "Relu")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    p = bodies(n, "profiles/save")[0]["profile"]
    check("kept again: the same blocks, setting for setting", {b: p.get(b) for b in WHOLE} == WHOLE, str({b: p.get(b) for b in WHOLE if p.get(b) != WHOLE[b]}))
    os.remove(os.path.join(panel.shelf.folder, "%s.json" % next(x["id"] for x in panel.profiles() if x["name"] == "Relu")))

    # ---- what the profile has not
    put("Un seul", "2026-12-25 12:00", pid="seul", keys={ISO["f7"]: {"type": "macro", "index": 1, "mode": 0, "count": 1}, ISO["f8"]: {"type": "macro", "index": 0, "mode": 0, "count": 1}})
    panel.board.draft("fnkeys", {"actions": {}})
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("seul"))
    seen(page)
    n, usb_before = len(posts), len(kb.sent)
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said = text(page, DIALOG)
    page.screenshot(path=os.path.join(out, "x08_one.png"))
    check("a single block: said as such, without what is about the others", "Appliquer le bloc ?" in said and text(page, YES) == "Appliquer le bloc" and "V1.20 Touches." in said and LIGHT not in said and "Remplacer aussi" not in said and not locked(page, YES), said)
    check("a key that would play a slot without a macro: named, since the firmware does not look", "Macros à vérifier" in said and "F7 :" in said and "F8" not in said, said)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("only this block is written; what waits elsewhere still does", told(kb, usb_before) == ["11"] and waiting() == {"fnkeys"} and words("macros", kb.blocks["macros"])[0], "%s %s" % (told(kb, usb_before), waiting()))
    panel.board.draft("fnkeys", None)
    put("Macros", "2026-12-25 12:30", "macros", pid="macros")
    kb.deaf = ("fnkeys",)
    usb.plug()
    seen(page)
    usb.plug(kb)
    seen(page)
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("macros"))
    n = len(posts)
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said = text(page, DIALOG)
    check("the macros without the keys that play them: these are read first, and what cannot be is said", {p_ for p_ in verbs(n) if p_.endswith("/read")} <= {"features/keys/read", "features/fnkeys/read"} and "features/fnkeys/read" in verbs(n) and "Contenu non vérifié : couche Fn." in said and "F7 :" in said, "%s %s" % (verbs(n), said))
    page.click(NO)
    kb.deaf = ()
    usb.plug()
    seen(page)
    usb.plug(kb)
    seen(page)
    page.evaluate("""() => {
        const real = window.fetch;
        let read;
        const over = new Promise((done) => { read = done; });
        Object.assign(window, { old: 0, again: () => { window.fetch = real; } });
        window.fetch = async (url, options) => {
            const answer = await real(url, options);
            if (url === "/api/features/keys/read") setTimeout(read, 20);
            if (url === "/api/features/keys" && (await answer.clone().json()).state.status === "reading") { window.old += 1; await over; }
            return answer;
        };
    }""")
    asked = threading.Event()
    kb.reading = lambda name: asked.wait(4) if name == "keys" else time.sleep(0.15)
    page.click(APPLY)
    until(page, lambda: page.evaluate("window.old"), 40)
    asked.set()
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said, kb.reading = text(page, DIALOG), None
    check("what the page asked while a layer was read, and that is answered after it, is older: it does not take its place", page.evaluate("window.old") == 1 and "F7 :" in said and "Contenu non vérifié" not in said, "%s %s" % (page.evaluate("window.old"), said))
    page.evaluate("window.again()")
    page.click(NO)

    put("Teintes", "2026-12-25 12:30", pid="teintes", colours=WHOLE["colours"])
    panel.board.draft("lighting", {"effect": 3, "brightness": 1})
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("teintes"))
    seen(page)
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said, wait = text(page, DIALOG), locked(page, YES)
    page.click(NO)
    check("only colours: they are sent with the mode that shows them, so an effect that waits would be lost: it is named", "Remplacer aussi mes modifications en attente : Éclairage ·" in said and "l’effet global s’arrête" in said and wait, said)
    panel.board.draft("lighting", None)
    os.remove(os.path.join(panel.shelf.folder, "teintes.json"))
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")

    # ---- it stops on the way
    page.click(line("jeu"))
    put("Autre", "2026-12-25 13:00", pid="autre", macros=WHOLE["macros"][:1], keys={}, fnkeys={ISO["f3"]: MUTE}, colours={"colours": {ISO["a"]: "#00ff00"}, "brightness": 1}, settings=dict(WHOLE["settings"], sleep=1))
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("autre"))
    seen(page)
    panel.board.draft("settings", dict(WHOLE["settings"], debounce=5))
    page.click(APPLY)                                      # at once: the page has not been told yet
    until(page, lambda: page.locator(DIALOG).count() == 1)
    check("what another window has just changed is known all the same, and its loss has to be agreed to", until(page, lambda: page.is_visible(DIALOG + " .check")) and locked(page, YES), text(page, DIALOG))
    page.click(DIALOG + " .check")
    kb.refuses = "fnkeys"
    n, usb_before = len(posts), len(kb.sent)
    page.click(YES)
    until(page, lambda: INTERRUPTED in text(page, DIALOG))
    said = text(page, DIALOG)
    page.screenshot(path=os.path.join(out, "x09_interrupted.png"))
    check("the third block is not confirmed: said, with the reason and what to do, and no step is made up", INTERRUPTED in said and "pas été confirmée" in said and text(page, YES) == "Relire le clavier" and told(kb, usb_before)[:3] == ["15", "11", "27"] and "17" not in told(kb, usb_before) and not any("sur le clavier" in v for v in rows(page, DIALOG).values()), said)
    n = len(posts)
    page.click(YES)
    until(page, lambda: "blocs sur" in text(page, DIALOG))
    said = rows(page, DIALOG)
    page.screenshot(path=os.path.join(out, "x10_compared.png"))
    check("read again, only its blocks, and what waits stays", posts[n:] == [("features/%s/read" % b, {"keep": True}) for b in ("macros", "keys", "fnkeys", "colours", "settings")] and waiting() == {"settings"}, "%s %s" % (posts[n:], waiting()))
    check("then each one is compared with what the keyboard has", said[NAMES[0]] == said[NAMES[1]] == "sur le clavier" and said[NAMES[3]] == said[NAMES[5]] == "autre contenu sur le clavier" and re.search(r"[23] blocs sur 5 sont sur le clavier", text(page, DIALOG)) and text(page, YES) == "Appliquer de nouveau", "%s %s" % (said, text(page, DIALOG)))
    another = Keyboard(version=0x0120)
    usb.plug(another)
    until(page, lambda: text(page, YES) == "Relire le clavier", 60)
    said = text(page, DIALOG)
    usb.plug(kb)
    seen(page)
    page.click(YES)
    until(page, lambda: "blocs sur" in text(page, DIALOG))
    check("another keyboard since: what was compared is not about that one, and has to be read again", INTERRUPTED in said and "blocs sur" not in said and not told(another, 0) and text(page, YES) == "Appliquer de nouveau", said)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("applied again: all of it is there", until(page, lambda: set(rows(page).values()) == {"sur le clavier"}) and words("fnkeys", kb.blocks["fnkeys"]) == {ISO["f3"]: MUTE} and not waiting(), str(rows(page)))

    # ---- on a firmware that never gives one of them back
    mute = Keyboard(pid=0x54EB, version=0x0117)
    mute.deaf = ("fnkeys",)
    usb.plug(mute)
    seen(page)
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    mute.refuses = "fnkeys"
    page.click(YES)
    until(page, lambda: INTERRUPTED in text(page, DIALOG))
    page.click(YES)
    until(page, lambda: not locked(page, YES))
    said = rows(page, DIALOG), text(page, YES), text(page, DIALOG)
    check("a firmware that never gives back the block that was interrupted: it is said, the others are compared all the same, and it can be applied again", said[0][NAMES[2]] == "ce firmware ne rend pas ce bloc"
          and said[0][NAMES[0]] == said[0][NAMES[1]] == "sur le clavier" and "2 blocs sur 5 sont sur le clavier" in said[2] and said[1] == "Appliquer de nouveau", str(said))
    page.click(NO)
    usb.plug(kb)
    seen(page)

    # ---- the other ways it can end
    def interrupted(block):
        page.click(APPLY)
        until(page, lambda: page.locator(DIALOG).count() == 1)
        kb.refuses = block
        page.click(YES)
        until(page, lambda: INTERRUPTED in text(page, DIALOG))

    page.click(line("jeu"))
    seen(page)
    interrupted("settings")
    fails.clear()
    page.route("**/api/features/keys/read", once)
    page.click(YES)
    until(page, lambda: fails and not locked(page, YES))
    still = INTERRUPTED in text(page, DIALOG), text(page, YES)
    page.unroute("**/api/features/keys/read")
    check("a block that cannot be read then: nobody knows yet, and it can be tried again", still == (True, "Relire le clavier"), str(still))
    kb.blocks["settings"] = cfg.build_settings(WHOLE["settings"])
    n = len(posts)
    page.click(YES)
    until(page, lambda: "blocs sont sur" in text(page, DIALOG))
    said, word = text(page, DIALOG), text(page, YES)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("the keyboard had all of it after all: it is said, and there is nothing to apply again", "Les 6 blocs sont sur le clavier" in said and word == "Fermer" and "profiles/apply" not in verbs(n) and until(page, lambda: set(rows(page).values()) == {"sur le clavier"}), "%s %s" % (word, said))
    put("Petit", "2026-12-26 10:00", pid="petit", keys=WHOLE["keys"])
    page.click("[data-place=editor]")
    check("over the keyboard: the profile with the most blocks, when it has several of them", until(page, lambda: text(page, CHOOSER) == "Profil · Jeu du soir"), text(page, CHOOSER))
    lists = []
    page.on("request", lambda r: lists.append(r.url) if r.url.endswith("/api/profiles") else None)
    page.wait_for_timeout(1200)
    lists.clear()
    page.wait_for_timeout(3400)
    check("as long as nothing changes, the list is not asked for again and again", lists == [], str(len(lists)))
    put("Petit bureau", "2026-12-27 18:30", pid="petit", keys=WHOLE["keys"], settings=WHOLE["settings"])
    page.click("[data-place=profiles]")
    check("saved again by another window, under the same file: its name, its day and its blocks are the new ones", until(page, lambda: ("Petit bureau", day("27 déc.") + " · 18:30", "2 blocs") in listed(page)) and "Petit" not in [x[0] for x in listed(page)], str(listed(page)))
    os.remove(os.path.join(panel.shelf.folder, "petit.json"))
    page.click("[data-place=editor]")
    put("Cassé", "2026-12-25 13:30", pid="casse", keys={"57": {"type": "key", "code": 0x99}})
    page.click("[data-place=profiles]")
    seen(page)
    page.click(line("casse"))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    usb_before = len(kb.sent)
    page.click(YES)
    until(page, lambda: page.is_visible(DIALOG + " .alert >> nth=0"))
    said, wait = text(page, DIALOG), locked(page, YES)
    page.click(NO)
    check("a profile that makes no sense is refused as a whole: it is said, there is nothing to read again", "n’est pas un profil de clavier valide" in said and INTERRUPTED not in said and wait and not told(kb, usb_before), said)
    os.remove(os.path.join(panel.shelf.folder, "casse.json"))
    panel.add_file("gif", "pluie.gif", GIF)
    page.click(line("autre"))
    seen(page)
    n = len(posts)
    page.evaluate("(() => { const b = document.querySelector('.profiles [data-do=apply]'); b.click(); b.click(); })()")
    until(page, lambda: page.locator(DIALOG).count() == 1)
    page.wait_for_timeout(400)
    once_only = page.locator("dialog").count(), verbs(n).count("profiles/get")
    said = text(page, DIALOG)
    page.click(NO)
    check("clicked twice: one window. A GIF that waits stays where it is, and it is said", once_only == (1, 1) and "Le GIF en attente et les autres médias TFT restent inchangés." in said, "%s %s" % (once_only, said))
    panel.draft("gif", None)
    page.click(DELETE)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    asked = text(page, DIALOG)
    page.keyboard.press("Control+s")
    page.wait_for_timeout(400)
    check("Ctrl + S while something else is asked: nothing more opens", page.locator("dialog").count() == 1 and text(page, DIALOG) == asked)
    page.click(NO)

    # ---- what the page does not know yet
    seen(page)
    n = len(posts)
    panel.board.draft("fnkeys", {"actions": {ISO["f2"]: OFF}})
    page.click(OPEN)
    until(page, lambda: page.locator(DIALOG).count() == 1, 30)
    said = text(page, DIALOG)
    page.click(NO)
    check("changed by another window just before: it is known when the profile is opened, and nothing is read that was read already", "Couche Fn 2 modifications en attente" in said and not [p_ for p_ in verbs(n) if p_.endswith("/read")], "%s %s" % (said, verbs(n)))
    panel.board.draft("fnkeys", None)
    seen(page)
    late = []
    page.route("**/api/features/settings/draft", lambda r: late.append(r))
    page.click("[data-place=settings]")
    page.click("[data-field=no_alt_tab]:visible")
    until(page, lambda: len(late) == 1)
    page.click("[data-place=profiles]")
    page.click(line("jeu"))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    n = len(posts)
    if page.locator(DIALOG + " .check >> visible=true").count():
        page.click(DIALOG + " .check")
    page.click(YES)
    page.wait_for_timeout(400)
    early = "profiles/apply" in verbs(n)
    late[0].continue_()
    done = until(page, lambda: page.locator(DIALOG).count() == 0)
    page.unroute("**/api/features/settings/draft")
    check("a change that is still on its way to the panel goes first: it does not wait on top of the profile afterwards", not early and done and "settings" not in waiting() and words("settings", kb.blocks["settings"]) == WHOLE["settings"], "%s %s %s" % (early, done, waiting()))

    # ---- while it goes on, and what may happen meanwhile
    page.click(line("autre"))
    page.click(line("jeu"))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    end = time.monotonic() + 8

    def hold():
        while kb.slow and time.monotonic() < end:
            time.sleep(0.02)
    kb.slow = hold
    page.click(YES)
    until(page, lambda: "Application en cours" in text(page, DIALOG))
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    page.click(DIALOG + " .icon-button")
    page.wait_for_timeout(200)
    asks = page.evaluate("() => { const e = new Event('beforeunload', { cancelable: true }); dispatchEvent(e); return e.defaultPrevented; }")
    during = page.locator(DIALOG).count(), locked(page, YES), locked(page, NO), asks
    kb.slow = None
    check("while it is written, nothing closes the window, and the browser asks before the page goes", during == (1, True, True, True) and until(page, lambda: page.locator(DIALOG).count() == 0), str(during))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    other = Keyboard(version=0x0122)
    usb.plug(other)
    seen(page)
    said = locked(page, YES), text(page, DIALOG)
    page.click(NO)
    check("another keyboard comes while the user reads: it is not the one that was named, nothing can be sent to it from there", said[0] and "Le clavier a changé" in said[1] and not told(other, 0), str(said))
    usb.plug()
    seen(page)
    check("no keyboard: the button waits, and says why; opening as a draft does not need one", locked(page, APPLY) and text(page, ".profiles .foot .hint") == "Branche un clavier compatible par câble USB." and not locked(page, OPEN), text(page, ".profiles .foot"))
    page.click(line("autre"))
    page.click(OPEN)
    until(page, lambda: len(waiting()) >= 3)
    page.evaluate("location.hash = '#editor/keys/fnkeys'")
    quiet(page)
    check("opened without a keyboard: it waits, and there is nothing to go back to", {"macros", "fnkeys", "settings"} <= waiting() and locked(page, "[data-do=undo]:visible"), str(waiting()))
    for b in BLOCKS:
        panel.board.draft(b, None)
    page.click("[data-place=profiles]")
    page.click(line("jeu"))
    usb.plug(kb)
    seen(page)
    os.remove(os.path.join(panel.shelf.folder, "jeu.json"))
    page.click(APPLY)
    check("deleted meanwhile by another window: said, and the list is right again", until(page, lambda: "n’est plus sur ce PC" in text(page, TOLD)) and until(page, lambda: page.locator(line("jeu")).count() == 0) and page.locator(DIALOG).count() == 0, text(page, TOLD))

    # ================================================================ deleted
    page.click(line("pareil"))
    n, before = len(posts), [x[0] for x in listed(page)]
    page.click(DELETE)
    said = text(page, DIALOG)
    page.click(NO)
    page.wait_for_timeout(200)
    check("deleted only once the user has read its name and its day, and that the keyboard does not change", "Pareil, enregistré le 25/12/2026 10:00." in said and "Seule la copie locale est supprimée" in said and not posts[n:] and [x[0] for x in listed(page)] == before, said)
    page.click(DELETE)
    page.click(YES)
    until(page, lambda: page.locator(line("pareil")).count() == 0)
    check("gone, and the next one is open, with the focus", bodies(n, "profiles/delete") == [{"id": "pareil"}] and [x[0] for x in listed(page)] == [x for x in before if x != "Pareil"] and page.locator(".profiles [aria-current]").count() == 1 and page.evaluate("document.activeElement.getAttribute('aria-current')") == "true", str(listed(page)))

    # ================================================================ from the editor
    clear()
    put("Jeu du soir", "2026-12-24 18:36", *BLOCKS, pid="jeu")
    put("Bureau", "2026-12-23 09:12", "macros", "keys", "fnkeys", "settings", pid="bureau")
    put("Keyboard backup", "2026-12-24 18:08", "keys", pid="backup-20261224-180801", backup=True)
    page.close()
    page = opened("#editor/keys")
    until(page, lambda: text(page, CHOOSER) != "")
    first = text(page, CHOOSER)
    panel.board.read(list(cfg.ORDER), keep=True)
    check("over the keyboard: the profile it has, once all of its blocks were read there; before, nothing is made up", first == "Profils" and until(page, lambda: text(page, CHOOSER) == "Profil · Jeu du soir"), "%s %s" % (first, text(page, CHOOSER)))
    n, usb_before = len(posts), len(kb.sent)
    page.click(CHOOSER)
    items = page.eval_on_selector_all(MENU + " [role=menuitem]", "(all) => all.map((e) => e.textContent)")
    page.screenshot(path=os.path.join(out, "x11_chooser.png"))
    check("it offers the ones of this PC, and all of them", items == ["Jeu du soir", "Bureau", "Tous les profils"] and page.get_attribute(CHOOSER, "aria-expanded") == "true", str(items))
    page.keyboard.press("Escape")
    closed = page.locator(MENU).count() == 0 and page.evaluate("document.activeElement.dataset.do") == "profile"
    page.keyboard.press("Enter")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Enter")
    check("with the keyboard only: one of them opens where they are, and nothing is applied", closed and until(page, lambda: page.evaluate("location.hash") == "#profiles/bureau") and text(page, SIDE + " h2") == "Bureau" and not posts[n:] and len(kb.sent) == usb_before, "%s %s" % (page.evaluate("location.hash"), posts[n:]))
    page.click("[data-place=editor]")
    page.click(CHOOSER)
    page.click(MENU + " [role=menuitem]:last-child")
    check("or all of them", until(page, lambda: page.is_visible("[data-role=mine]")))
    page.click("[data-place=editor]")
    panel.board.send("settings", dict(WHOLE["settings"], sleep=0))
    check("something else was sent since: it is not this profile any more. The one that has fewer blocks is not either", until(page, lambda: text(page, CHOOSER) == "Profils"), text(page, CHOOSER))
    panel.board.send("settings", WHOLE["settings"])
    until(page, lambda: text(page, CHOOSER) == "Profil · Jeu du soir")
    kinds = {}
    for tab in ("keys", "light"):
        page.click("#under-" + tab)
        kinds[tab] = text(page, ".scene [data-do=keep]"), page.locator(".scene [data-do=reread]:visible").get_attribute("title")
    page.click(".scene [data-do=keep]:visible")
    ready(page)
    page.fill(DIALOG + " .field", "Depuis l’éditeur")
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("under the keys and under the lights: keep it on this PC, beside reading it again; the user stays where he is", kinds == dict.fromkeys(("keys", "light"), ("Enregistrer sur ce PC", "Relire le clavier")) and until(page, lambda: "Enregistré sur ce PC" in text(page, STRIP)) and "Depuis l’éditeur" in text(page, STRIP) and page.evaluate("location.hash").startswith("#editor/light"), "%s %s" % (kinds, text(page, STRIP)))
    check("it is the newest one with all of these blocks: it is the one the keyboard has now", until(page, lambda: text(page, CHOOSER) == "Profil · Depuis l’éditeur"), text(page, CHOOSER))

    # ---- Ctrl + S
    page.evaluate("() => { window.kept = []; addEventListener('keydown', (e) => { if (e.key === 's') window.kept.push(e.defaultPrevented); }); }")
    where = {}
    for place in ("#editor/keys", "#editor/screen/theme", "#macros", "#settings/keyboard", "#profiles"):
        page.evaluate("(to) => { location.hash = to; }", place)
        page.wait_for_timeout(250)
        page.keyboard.press("Control+s")
        where[place] = until(page, lambda: page.locator(DIALOG).count() == 1, 20)
        page.keyboard.press("Control+s")                  # a second one on top of the first
        where[place] = where[place] and page.locator(DIALOG).count() == 1
        ready(page)
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
    check("Ctrl + S wherever the user is, one window at a time, and never the browser's own", all(where.values()) and page.evaluate("window.kept").count(False) == 0 and len(page.evaluate("window.kept")) == 10, "%s %s" % (where, page.evaluate("window.kept")))
    page.evaluate("location.hash = '#editor/keys'")
    page.click(".case [data-key=f4]")
    page.select_option(".about .select select", "key")
    page.click("[data-do=hear]")
    n = len(posts)
    page.keyboard.press("Control+s")
    quiet(page)
    check("while a shortcut is being listened to, it is the shortcut", page.locator(DIALOG).count() == 0 and drafts(n)["keys"]["actions"].get(ISO["f4"]) == {"type": "key", "mods": 1, "code": 0x16}, str(posts[n:])[:300])
    page.evaluate("location.hash = '#macros'")
    page.wait_for_timeout(300)
    page.click("[data-do=new]")
    page.click(".sequence [data-do=record]")
    page.keyboard.press("Control+s")
    page.wait_for_timeout(200)
    page.click(".sequence [data-do=stop]")
    steps = [s for s in panel.feature_state("macros")["data"]["macros"][1]["steps"] if s["t"] == "down"] if until(page, lambda: len(panel.feature_state("macros")["data"]["macros"]) > 1 and panel.feature_state("macros")["data"]["macros"][1]) else []
    check("nor while a macro is being recorded: both keys are in it", page.locator(DIALOG).count() == 0 and [s["code"] for s in steps] == [0xE0, 0x16], str(steps))
    for b in ("keys", "macros"):
        panel.board.draft(b, None)
    clear()
    page.close()
    page = opened("#editor/keys")
    until(page, lambda: text(page, CHOOSER) == "Profils")
    page.wait_for_timeout(600)
    page.click(CHOOSER)
    check("no profile at all: straight to the place where they are made", until(page, lambda: page.is_visible("[data-role=mine]")) and page.locator(MENU).count() == 0)
    page.close()

    # ================================================================ many of them: which one is open, and the list that changes
    clear()
    for i in range(8):
        put("Keyboard backup", "2026-10-%02d 08:00" % (i + 1), "keys", pid="old-%d" % i, backup=True)
    page = opened()
    check("only backups: the newest one is open", until(page, lambda: page.evaluate("location.hash") == "#profiles/old-7") and text(page, SIDE + " .eyebrow").upper() == "SAUVEGARDE AUTOMATIQUE / JSON", page.evaluate("location.hash"))
    page.evaluate("location.hash = '#profiles/old-1'")
    check("an older one, by its address: the list goes as far as that one", until(page, lambda: page.locator(line("old-1") + "[aria-current=true]").count() == 1) and page.is_hidden("[data-do=more]") and len(listed(page, "backups")) == 8, str(listed(page, "backups")))
    held = words("keys", kb.blocks["keys"])
    for i in range(10):
        put("Profil %d" % i, "2026-12-%02d 10:00" % (i + 1), pid="p%d" % i, keys=held if i == 4 else {ISO["f%d" % (i + 1)]: OFF})
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    until(page, lambda: len(listed(page)) == 10)
    page.click("[data-place=editor]")
    until(page, lambda: text(page, CHOOSER) == "Profil · Profil 4")
    page.click(CHOOSER)
    until(page, lambda: page.is_visible(MENU))
    items = [re.sub(r"\s+", " ", x).strip() for x in page.locator(MENU + " [role=menuitem]").all_inner_texts()]
    page.keyboard.press("Escape")
    check("the editor offers the eight newest ones, and the way to all of them", items == ["Profil %d" % i for i in range(9, 1, -1)] + ["Tous les profils"], str(items))
    page.close()
    page = opened()
    check("opened without saying which one: the one the keyboard has, even if it is not the newest", until(page, lambda: page.evaluate("location.hash") == "#profiles/p4"), page.evaluate("location.hash"))
    page.evaluate("location.hash = '#profiles/%E0%A4%A'")
    check("an address nobody can read: the same", until(page, lambda: page.evaluate("location.hash") == "#profiles/p4") and not [e for e in errors if "URI" in e], "%s %s" % (page.evaluate("location.hash"), errors[-1:]))
    page.click(OPEN)
    told_ = until(page, lambda: text(page, TOLD) == "Rien à ouvrir : le clavier a déjà ces blocs.")
    page.click(line("p6"))
    after = page.is_hidden(TOLD)
    page.click(line("p4"))
    page.click(OPEN)
    until(page, lambda: page.is_visible(TOLD))
    page.click("[data-place=settings]")
    page.click("[data-place=profiles]")
    check("what was said of one is not said of the next one, nor once the user comes back", told_ and after and page.is_hidden(TOLD), str((told_, after)))
    page.click(line("p6"))
    page.click(DELETE)
    page.click(NO)
    page.wait_for_timeout(200)
    same = page.evaluate("[location.hash, document.activeElement.dataset.do]")
    page.click(DELETE)
    page.click(YES)
    until(page, lambda: page.locator(line("p6")).count() == 0)
    check("no: it is still the one that is open, and the focus is on the button; yes: the one that comes after it in the list takes its place", same == ["#profiles/p6", "delete"] and page.evaluate("[location.hash, document.activeElement.dataset.profile]") == ["#profiles/p5", "p5"], "%s %s" % (same, page.evaluate("location.hash")))
    page.focus(line("p3"))
    put("Renommé", "2026-12-04 10:00", pid="p3", keys={ISO["f4"]: OFF}, fnkeys={ISO["f4"]: OFF})
    put("Tout neuf", "2026-12-26 10:00", pid="neuf", keys={})
    panel.board.draft("settings", dict(WHOLE["settings"], sleep=2))
    check("the list changes under the focus: it stays on the same profile, whose name is the new one", until(page, lambda: listed(page)[0][0] == "Tout neuf") and page.evaluate("document.activeElement.dataset.profile") == "p3" and ("Renommé", day("4 déc.") + " · 10:00", "2 blocs") in listed(page), str(listed(page)[:3]))
    panel.board.draft("settings", None)
    late, gate = [], []
    page.route("**/api/features/*/read", lambda r: r.continue_() if gate else late.append(r))
    page.click(READ)
    until(page, lambda: len(late) == 1)
    page.wait_for_timeout(150)
    during = [locked(page, x) for x in (APPLY, OPEN, EXPORT, DELETE, READ)]
    gate.append("open")
    late[0].continue_()
    done = until(page, lambda: not locked(page, APPLY))
    page.unroute("**/api/features/*/read")
    check("while the keyboard is being read, nothing else can be done with them", during == [True] * 5 and done, str(during))
    put("Rien dedans", "2026-12-26 11:00", pid="rien", colours={"colours": {}, "brightness": 5})
    page.click("[data-place=editor]")
    page.click("[data-place=profiles]")
    page.click(line("rien"))
    check("nothing in it, a file made by hand: it is there, it can only be exported or deleted", listed(page)[0][0] == "Rien dedans" and locked(page, APPLY) and locked(page, OPEN) and not locked(page, DELETE), str(listed(page)[0]))
    page.keyboard.press("Control+Shift+s")
    page.keyboard.press("Control+Alt+s")
    page.wait_for_timeout(300)
    check("Ctrl + Shift + S and Ctrl + Alt + S are not Ctrl + S", page.locator("dialog").count() == 0)
    clear()
    page.close()

    # ================================================================ a screen that waits, narrow windows, English
    put("Jeu du soir", "2026-12-24 18:36", *BLOCKS, pid="jeu")
    put("A very long name, longer than what there is room for in a line", "2026-12-23 09:12", "colours", pid="long")
    panel.board.draft("home", {"item": "x", "name": "moi.png"})
    page = opened("#profiles/long", 1000, 800, "en-GB")
    until(page, lambda: len(listed(page)) == 2)
    check("in English", text(page, ".profiles h1") == "Profiles" and text(page, KEEP) == "Save on this PC" and text(page, ".profiles .head + .lead") == "Each profile contains the keyboard configuration. TFT media stay separate." and listed(page)[0] == ("Jeu du soir", day("24 Dec") + " · 18:36", "6 blocks"), str(listed(page)))
    closed = page.is_hidden(SIDE + " h2")
    page.click(line("jeu"))
    check("narrow: one of them opens over the lists, and the focus goes there", closed and until(page, lambda: page.is_visible(SIDE + " h2")) and "closer" in page.evaluate("document.activeElement.className") and list(rows(page)) == ["Macros", "Keys", "Fn layer", "Per-key colours", "Lighting", "Keyboard settings"], str(rows(page)))
    page.screenshot(path=os.path.join(out, "x12_narrow_en.png"))
    page.click(APPLY)
    until(page, lambda: page.locator(DIALOG).count() == 1)
    said = text(page, DIALOG)
    page.click(YES)
    until(page, lambda: page.locator(DIALOG).count() == 0)
    check("applied from there; what waits for the screen is not touched", "Apply the 6 blocks?" in said and "Macros, keys, Fn layer, per-key colours, lighting and keyboard settings." in said and "TFT media stay unchanged" in said and waiting() == {"home"}, "%s %s" % (said, waiting()))
    page.keyboard.press("Escape")
    check("Escape closes it, and gives the focus back to its line", until(page, lambda: page.is_hidden(SIDE + " h2")) and page.evaluate("document.activeElement.dataset.profile") == "jeu", page.evaluate("document.activeElement.outerHTML")[:150])
    page.close()
    page = opened("#profiles/jeu", 640, 900)
    until(page, lambda: len(listed(page)) == 2)
    wide = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
    page.click(line("long"))
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(out, "x13_tall.png"))
    check("a very narrow one: everything one below the other, and what is open comes into sight", wide[0] <= wide[1] and page.evaluate("(() => { const b = document.querySelector('.profiles .inspector h2').getBoundingClientRect(); return b.top >= 0 && b.bottom <= innerHeight; })()"), str(wide))
    page.close()
    browser.close()

check("no error in the pages", not errors, str(errors)[:500])
check("the fake keyboards never got anything they did not expect", not kb.faults and not other.faults, str((kb.faults[:3], other.faults[:3])))
server.shutdown()
panel.close()

print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
