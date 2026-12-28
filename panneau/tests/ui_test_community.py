#!/usr/bin/env python3
"""
ui_test_community.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright): one gallery, with
its GIFs, its boot animations and its themes. The filters, "Install" that goes as far as the draft and no further, what waits
there and is not replaced without a word, what is kept on this PC. What is looked at each time: what the user sees, what the
panel asked the Internet, and what the keyboard received. The themes: ui_test_gallery.py. On a fake keyboard and a gallery
kept in a folder: no hardware, no MSI file, no network.

Usage:  python ui_test_community.py <out dir> [chrome]
"""

import datetime
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image, ImageDraw  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
work = tempfile.mkdtemp(prefix="gk600_community_")
errors, results, asked, posts, gets = [], [], [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def opened(where="", width=1180, height=860, locale="fr-FR"):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append(r.url.split("/api/", 1)[1]) if r.method == "POST" and "/api/bye" not in r.url else gets.append(r.url.split("/api/", 1)[1]) if "/api/" in r.url else None)
    page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(test, tries=150):
    for _ in range(tries):
        if test():
            return True
        page.wait_for_timeout(100)
    return False


def says(selector):
    return re.sub(r"\s+", " ", page.inner_text(selector)).strip()


def picture(name, wait=300):
    page.wait_for_timeout(wait)
    page.screenshot(path=os.path.join(out, name + ".png"))


def shown(what="shared"):
    """The entries of the list that is on the page, with what their button says."""
    return page.evaluate("(a) => [...document.querySelectorAll(`[${a}]`)].filter((e) => e.offsetParent).map((e) => [e.getAttribute(a), e.querySelector('[data-do=install]').innerText.trim()])", "data-" + what)


def pick(kind):
    page.click(".filter label:has(input[value=%s])" % kind)


def draft(name):
    s = panel.feature_state(name)
    return s["prepared"]["name"] if s["pending"] and s["prepared"] else None


def focus():
    return page.evaluate("(() => { const e = document.activeElement; const row = e.closest('[data-entry]'); return [row ? row.dataset.entry : '', e.dataset.do || e.id || e.value || e.tagName]; })()")


# ---------------------------------------------------------------- a gallery in a folder, and what is in it
shelf = os.path.join(work, "community-themes")
shutil.copytree(os.path.join(REPO, "community-themes"), shelf)
os.makedirs(os.path.join(work, "panneau"))
for n in ("gk600_theme.py", "gk600_clock.py", "themes"):
    src = os.path.join(REPO, "panneau", n)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(work, "panneau", n))
shutil.copytree(os.path.join(REPO, "gk600"), os.path.join(work, "gk600"))
kb = fake.FakeKeyboard(clock=True)
kb.set_time(datetime.datetime.now())
usb, panel, server = fake.new_panel(kb, thread=True)
network = {"on": True, "altered": None, "gate": None}       # gate: an Event, when a file has to be waited for


def fetch(url, limit):
    name = url[len(P.COMMUNITY_BASE):]
    asked.append(name)
    if not network["on"]:
        raise OSError("no network")
    if network["gate"] and name.endswith((".gif", ".zip")):
        network["gate"].wait(20)
    with open(os.path.join(shelf, *name.split("/")), "rb") as f:
        data = f.read(limit)
    return data[:-1] + b"?" if name == network["altered"] else data


panel.fetch = fetch


def film(name, frames, draw, ms=60):
    ims = []
    for i in range(frames):
        im = Image.new("RGB", (160, 96), (9, 11, 26))
        draw(ImageDraw.Draw(im), i)
        ims.append(im)
    path = os.path.join(work, name)
    ims[0].save(path, "GIF", save_all=True, append_images=ims[1:], duration=ms, loop=0)
    return path


def rain(d, i):
    for x in range(0, 160, 8):
        y = (x * 37 + i * 8) % 120 - 12
        d.line([x, y, x - 3, y + 11], fill=(90, 200, 255) if x % 16 else (255, 90, 200))
    d.rectangle([0, 84, 160, 96], fill=(24, 18, 48))


def ring(d, i):
    r = min(i, 30)
    d.ellipse([80 - r, 48 - r, 80 + r, 48 + r], outline=(255, min(255, 90 + 4 * i), 60), width=3)


def publish(path, kind, eid, name, fr=None, *more):
    subprocess.run([sys.executable, "-I", os.path.join(shelf, "add_theme.py"), path, "--type", kind] + (["--id", eid, "--name", name, "--author", "Camille"] + (["--name-fr", fr] if fr else []) if kind != "theme" else []) + list(more), check=True, capture_output=True)


def change(edit):
    path = os.path.join(shelf, "index.json")
    with open(path, encoding="utf-8") as f:
        index = json.load(f)
    edit(index["items"])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(index, f)


z = zipfile.ZipFile(io.BytesIO(panel.export_theme("sakura")))
pond = os.path.join(work, "pond.gk600theme.zip")
with zipfile.ZipFile(pond, "w", zipfile.ZIP_DEFLATED) as o:
    for n in z.namelist():
        o.writestr(n, z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), id="pond", name={"fr": "Étang", "en": "Pond"}, author={"name": "Mina"})))
ODD = "<b>Pluie</b> & néon"
publish(pond, "theme", "pond", "")
publish(film("rain.gif", 24, rain), "gif", "neon-rain", "Neon rain", ODD, "--description-fr", "La pluie sur une ville endormie.")
publish(film("ring.gif", 20, ring), "gif", "ring", "Ring", "Anneau")
publish(film("ready.gif", 40, ring), "boot", "ready", "Ready", "Prêt", "--version", "2")
publish(film("spark.gif", 30, rain), "boot", "spark", "Spark", "Étincelle")
change(lambda items: items.extend([{"id": "future-home", "type": "home", "name": {"fr": "Accueil du futur"}}, {"id": "future-profile", "type": "profile"}, {"id": "no-type", "name": {"fr": "Sans type"}}]))

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ============================================================ the lists and their filters
    page = opened("#editor/screen/theme/local")
    page.wait_for_selector("[data-theme]", timeout=15000)
    check("E11 opened on this PC: the themes, no list of the community, nothing asked to the Internet", page.locator("[data-theme]").count() == 6 and not shown("clip") and not asked and page.is_hidden("[data-do=refresh]"), str(asked))
    quiet = list(kb.sent)
    page.click("#themes-shared")
    until(lambda: len(shown()) == 5)
    check("E11 the community, all of it: three types in one list, each one says its own", [x for x, _ in shown()] == ["neon-rain", "pond", "ready", "ring", "spark"]
          and [says("[data-shared=%s] .chip" % x) for x in ("neon-rain", "pond", "ready")] == ["GIF", "Thème", "Démarrage"], str(shown()))
    check("E11 a type this panel does not know: nobody is told of it", "futur" not in says(".instead:visible") and "Sans type" not in says(".instead:visible"))
    check("E11 what others wrote is text, whatever it holds", ODD in says("[data-shared=neon-rain]") and page.locator("[data-shared] b").count() == 0)
    check("E11 a picture each", until(lambda: page.evaluate("(() => { const all = [...document.querySelectorAll('[data-shared] .thumb img')]; return all.length === 5 && all.every((i) => i.naturalWidth === 488 && !i.hidden); })()")))
    picture("e01_all")
    views = page.evaluate("Object.fromEntries([...document.querySelectorAll('[data-shared]')].map((e) => [e.dataset.shared, getComputedStyle(e.querySelector('.thumb img')).getPropertyValue('--view').trim()]))")
    check("E11 of its three views, the middle of a GIF, the end of a startup, a menu of a theme", views == {"neon-rain": "1", "ring": "1", "ready": "2", "spark": "2", "pond": "1"}, str(views))
    for kind, only in (("gif", ["neon-rain", "ring"]), ("boot", ["ready", "spark"]), ("theme", ["pond"])):
        pick(kind)
        check("E11 the filter %s: these ones only, and the address says it" % kind, [x for x, _ in shown()] == only and page.url.endswith("#editor/screen/theme/shared-" + kind) and page.is_checked(".filter input[value=%s]" % kind), "%s %s" % (shown(), page.url))
    pick("all")
    check("E11 all of them again: the shortest address", page.url.endswith("#editor/screen/theme/shared") and len(shown()) == 5, page.url)
    pick("gif")
    page.focus(".filter input[value=gif]")
    page.keyboard.press("ArrowRight")
    check("E11 with the arrows too, and the focus stays on the filter", page.url.endswith("shared-boot") and focus()[1] == "boot", str((page.url, focus())))
    page.click("#themes-local")
    check("E11 from one tab to the other, the filter stays: none of these on this PC yet, and the way to find some", page.url.endswith("local-boot") and "Aucun démarrage de la communauté sur ce PC" in says(".instead:visible") and page.is_hidden("[data-theme=studio]"), says(".instead:visible"))
    page.click("[data-do=browse]")
    check("E11 that way", page.url.endswith("shared-boot") and [x for x, _ in shown()] == ["ready", "spark"])
    check("E11 a filter is not a request: the list was read once, no file was downloaded", asked.count("index.json") == 1 and not [a for a in asked if a.endswith((".gif", ".zip"))], str(asked))
    lists, pictures = gets.count("community"), [g for g in gets if g.startswith("community/preview/")]
    check("E11 nor does the page ask the panel again: the list each time it is opened, and each picture once", lists == 2 and len(pictures) == len(set(pictures)) == 5, "%s %s" % (lists, pictures))

    # ============================================================ a GIF, as far as the draft
    pick("gif")
    posts[:] = []
    network["gate"] = threading.Event()
    page.click("[data-shared=neon-rain] [data-do=install]")
    until(lambda: dict(shown())["neon-rain"].startswith("Installation"))
    during = dict(shown()), [page.get_attribute(x, "aria-disabled") for x in ("[data-shared=neon-rain] [data-do=install]", "[data-shared=ring] [data-do=install]", "[data-do=refresh]")]
    page.evaluate("document.querySelector('[data-shared=ring] [data-do=install]').click()")
    page.wait_for_timeout(150)
    network["gate"].set()
    network["gate"] = None
    check("E12 one at a time: while it is downloaded, its button says so, and nothing else can be asked", during == ({"neon-rain": "Installation…", "ring": "Installer"}, ["true"] * 3), str(during))
    check("E12 installed: it is in the draft, and its button leads to it", until(lambda: dict(shown()).get("neon-rain") == "Voir le GIF") and "Dans le brouillon" in says("[data-shared=neon-rain]") and draft("gif") == ODD, str(shown()))
    check("E12 one request for it, and none to send anything", posts == ["community/install"], str(posts))
    check("E12 the focus is still on the same button", focus() == ["gif-neon-rain", "install"], str(focus()))
    check("E12 one change waits, and the draft beside the list has it", says(".strip strong") == "1 modification en attente" and "GIF · " + ODD in says("[data-feature=theme]"), says("[data-feature=theme]"))
    check("E12 the preview of the theme is not touched, nothing is prepared for the screen", panel.feature_state("theme")["prepared"] is None)
    picture("e02_installed")
    page.click("[data-shared=neon-rain] [data-do=install]")
    page.wait_for_selector(".player:visible", timeout=15000)
    check("E12 its tab: the GIF under its name, playing, ready to be sent by another click", page.url.endswith("#editor/screen/gif") and says("[data-feature=gif] .name") == ODD and "24 / 255" in says("[data-feature=gif]") and page.get_attribute(".foot:visible [data-do=send]", "aria-disabled") == "false")
    check("E12 nothing went to the keyboard", kb.sent == quiet, str(kb.sent[len(quiet):]))
    page.click("[data-feature=gif] [data-do=gallery]")
    check("E12 from this tab to the shared GIFs, in one click", page.url.endswith("shared-gif") and [x for x, _ in shown()] == ["neon-rain", "ring"])
    page.click(".instead:visible .back")
    check("E12 and back to it", page.url.endswith("#editor/screen/gif") and page.is_visible(".case") and focus()[1] == "sub-gif", str((page.url, focus())))

    # ============================================================ something waits already
    page.click("[data-feature=gif] [data-do=gallery]")
    asked[:], held = [], panel.feature_state("gif")["prepared"]["item"]
    page.click("[data-shared=ring] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    check("E13 a GIF waits: he is asked, with both names, and nothing is downloaded yet", "« %s » attend déjà dans le brouillon. « Anneau » prendrait sa place." % ODD in says("dialog[open]") and "Rien n’est envoyé au clavier" in says("dialog[open]")
          and not [a for a in asked if a.endswith(".gif")], says("dialog[open]"))
    picture("e03_waits")
    page.keyboard.press("Escape")
    check("E13 no: nothing changed", until(lambda: dict(shown())["ring"] == "Installer") and draft("gif") == ODD and not [a for a in asked if a.endswith(".gif")])
    panel.add_file("gif", "ailleurs.gif", open(film("ailleurs.gif", 6, ring), "rb").read())
    page.click("[data-shared=ring] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    check("E13 another window has just put another one there: it is the one that is named", "« ailleurs.gif » attend déjà" in says("dialog[open]"), says("dialog[open]"))
    page.click("dialog[open] [data-do=no]")
    panel.load_clip("gif", "neon-rain", True, "fr")
    until(lambda: dict(shown())["neon-rain"] == "Voir le GIF")
    held = panel.feature_state("gif")["prepared"]["item"]
    page.click("[data-shared=ring] [data-do=install]")
    page.click("dialog[open] [data-do=other]")
    check("E13 installed without loading it: on this PC, and the draft is the same", until(lambda: dict(shown())["ring"] == "Charger") and panel.feature_state("gif")["prepared"]["item"] == held, str(shown()))
    page.click("[data-shared=ring] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    check("E13 loaded from this PC: the same question, without a third way", page.locator("dialog[open] [data-do=other]").count() == 0)
    page.click("dialog[open] [data-do=yes]")
    check("E13 yes: it takes its place", until(lambda: dict(shown())["ring"] == "Voir le GIF") and draft("gif") == "Anneau" and dict(shown())["neon-rain"] == "Charger", str(shown()))

    # ============================================================ a boot animation, with a theme that waits
    page.click(".instead:visible .back")
    page.click("[data-tab=theme]")
    page.click("[data-theme=studio]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    page.click("[data-tab=boot]")
    page.click("[data-feature=boot] [data-do=gallery]:visible")
    check("E14 from the tab of the startup to the shared ones", page.url.endswith("shared-boot") and [x for x, _ in shown()] == ["ready", "spark"])
    n = len(posts)
    page.click("[data-shared=ready] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    check("E14 the startup of the theme waits: he is asked, and told what stays", "Le démarrage du thème Studio attend dans le brouillon" in says("dialog[open]") and "sans changer le reste du thème" in says("dialog[open]"), says("dialog[open]"))
    page.click("dialog[open] [data-do=other]")
    parts = lambda: (panel.feature_state("theme")["prepared"] or {}).get("parts", {})  # noqa: E731
    until(lambda: dict(shown())["ready"] == "Charger")
    page.wait_for_timeout(1200)
    check("E14 only installed: the startup of the theme stays in the draft, which is not prepared again", parts()["boot"] == {"from": "theme", "name": "Studio"} and dict(shown())["ready"] == "Charger" and posts[n:] == ["community/install"] * 2, "%s %s" % (parts(), posts[n:]))
    page.click("[data-shared=ready] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    page.click("dialog[open] [data-do=yes]")
    check("E14 yes: only the startup of the draft is another one", until(lambda: parts().get("boot") == {"from": "file", "name": "Prêt"}) and parts()["theme"] == {"from": "theme", "name": "Studio"} and until(lambda: dict(shown())["ready"] == "Voir le démarrage"), str(parts()))
    picture("e04_boot")
    panel.prepare_screen(theme="studio", lang="fr", boot="theme")
    out_ = until(lambda: dict(shown())["ready"] == "Charger"), panel.feature_state("boot")["prepared"] is not None
    panel.prepare_screen(theme="studio", lang="fr", boot="file")
    check("E14 left out of the draft, it is still ready there, but it does not wait: its line says so; then it is back", out_ == (True, True) and until(lambda: dict(shown())["ready"] == "Voir le démarrage"), str((out_, shown())))
    page.click("[data-do=local]")
    page.wait_for_selector(".player:visible", timeout=15000)
    check("E14 back to the draft: the tab of the startup, from the file", page.url.endswith("#editor/screen/boot") and page.is_checked("[data-feature=boot] input[value=file]") and says("[data-feature=boot] .name") == "Prêt")
    check("E14 it still has a way to the gallery there", page.get_attribute("[data-feature=boot] [data-do=gallery]:visible", "aria-label") == "Galerie")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    page.click("[data-do=review]")
    page.wait_for_selector("text=Brouillon d’écran", timeout=8000)
    check("E14 the draft shows both before anything is sent", "Studio" in says("main") and "Prêt" in says("main"))
    picture("e05_review")
    check("E14 still nothing on the keyboard", kb.sent == quiet and not kb.faults, str(kb.sent[len(quiet):]))

    # ============================================================ on this PC
    page.goto("http://127.0.0.1:%d/#editor/screen/theme/local" % server.port)
    page.reload()
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    until(lambda: len(shown("clip")) == 3)
    check("E15 loaded again: the themes of this PC, then what came from the community", page.locator("[data-theme]:visible").count() == 6 and [x for x, _ in shown("clip")] == ["neon-rain", "ring", "ready"] and [e.inner_text() for e in page.locator(".instead:visible [role=tabpanel] h2:visible").all() if e.inner_text() in ("Thèmes", "GIF", "Démarrage")] == ["Thèmes", "GIF", "Démarrage"], str(shown("clip")))
    check("E15 the page remembers nothing: what is in the draft comes from the panel", dict(shown("clip")) == {"neon-rain": "Charger", "ring": "Voir le GIF", "ready": "Voir le démarrage"}, str(shown("clip")))
    check("E15 with how long each one lasts on the screen", "24 images en 1,4 s" in says("[data-clip=neon-rain]") and "Par Camille" in says("[data-clip=neon-rain]"), says("[data-clip=neon-rain]"))
    network["on"] = False
    pick("gif")
    check("E15 the filter works there too", page.url.endswith("local-gif") and [x for x, _ in shown("clip")] == ["neon-rain", "ring"] and page.is_hidden("[data-theme=studio]"))
    page.click("[data-clip=neon-rain] [data-do=install]")
    page.click("dialog[open] [data-do=yes]")
    check("E15 loaded without the Internet", until(lambda: draft("gif") == ODD) and until(lambda: dict(shown("clip"))["neon-rain"] == "Voir le GIF"), str(shown("clip")))
    panel.draft("gif", None)
    check("E15 another window takes it out of the draft: its line says so", until(lambda: dict(shown("clip"))["neon-rain"] == "Charger") and page.locator("[data-clip=neon-rain] [data-role=in-draft]").count() == 0, str(shown("clip")))
    page.click("[data-clip=neon-rain] [data-do=install]")
    until(lambda: dict(shown("clip"))["neon-rain"] == "Voir le GIF")
    picture("e06_local")
    page.click("[data-clip=neon-rain] [data-do=remove]")
    check("E15 taken off this PC: asked first, by its name, and what becomes of the draft is said", ODD in says("dialog[open]") and "Il reste dans le brouillon" in says("dialog[open]"), says("dialog[open]"))
    page.click("dialog[open] [data-do=no]")
    check("E15 no: it is still there, and the focus is where it was", until(lambda: focus() == ["gif-neon-rain", "remove"]) and [x for x, _ in shown("clip")] == ["neon-rain", "ring"], str(focus()))
    page.click("[data-clip=neon-rain] [data-do=remove]")
    page.click("dialog[open] [data-do=yes]")
    check("E15 yes: gone from this PC, and it still waits in the draft", until(lambda: [x for x, _ in shown("clip")] == ["ring"]) and draft("gif") == ODD and [x["id"] for x in panel.clips.all()] == ["ring", "ready"], str(shown("clip")))
    check("E15 the focus did not fall off the page", focus()[1] == "gif", str(focus()))
    page.click("[data-clip=ring] [data-do=remove]")
    check("E15 the other one is not in the draft: nothing is said of it", "brouillon" not in says("dialog[open]"), says("dialog[open]"))
    page.click("dialog[open] [data-do=yes]")
    check("E15 the last one: the way to the community is there again", until(lambda: "Aucun GIF de la communauté sur ce PC" in says(".instead:visible")))

    # ============================================================ out of reach, refused, updated
    page.click("[data-do=browse]")
    page.click("[data-do=refresh]")
    page.wait_for_selector("[data-role=offline]", timeout=15000)
    offline = says(".instead:visible")
    check("E16 out of reach: what can still be done, for this type", all(x in offline for x in ("Galerie injoignable", "Réessayer", "Voir sur ce PC", "Utiliser mon fichier")) and "archive" not in offline, offline)
    picture("e07_offline")
    page.click("[data-do=own]")
    check("E16 a file of this PC is chosen in its own tab", page.url.endswith("#editor/screen/gif"))
    network["on"], network["altered"] = True, "ring/ring.gif"
    page.click("[data-feature=gif] [data-do=drop]")
    page.click("dialog[open] [data-do=yes]")
    until(lambda: draft("gif") is None)
    page.click("[data-feature=gif] [data-do=gallery]")
    until(lambda: len(shown()) == 2)
    page.click("[data-shared=ring] [data-do=install]")
    check("E16 not the file that was announced: said on its own line, nothing is kept, nothing is loaded", until(lambda: "diffère de celui annoncé" in says("[data-shared=ring]")) and "Rien n’a changé sur ce PC" in says("[data-shared=ring]") and "diffère" not in says("[data-shared=neon-rain]")
          and [x["id"] for x in panel.clips.all()] == ["ready"] and draft("gif") is None, says("[data-shared=ring]"))
    network["altered"] = None
    wide = os.path.join(shelf, "ring", "ring.gif")
    with open(wide, "rb") as f:
        good = f.read()
    b = io.BytesIO()
    Image.new("RGB", (320, 96)).save(b, "GIF")
    with open(wide, "wb") as f:
        f.write(b.getvalue())
    before = {}

    def announce(items):
        e = next(x for x in items if x["id"] == "ring")
        before.update(e)
        e.update(size=len(b.getvalue()), sha256=P.sharing.sha256(b.getvalue()))
    change(announce)
    page.click("[data-do=refresh]")
    until(lambda: asked[-1] != "index.json" and page.get_attribute("[data-do=refresh]", "aria-disabled") == "false")
    page.click("[data-shared=ring] [data-do=install]")
    check("E16 a GIF of another size: the checks refuse it, and the page says so", until(lambda: "ne passe pas les contrôles" in says("[data-shared=ring]")) and [x["id"] for x in panel.clips.all()] == ["ready"], says("[data-shared=ring]"))
    picture("e08_refused")
    page.route("**/api/community/preview/ring*", lambda r: r.fulfill(status=404, body=""))
    with open(wide, "wb") as f:
        f.write(good)
    change(lambda items: next(x for x in items if x["id"] == "ring").update(before))
    page.click("[data-do=refresh]")
    until(lambda: "contrôles" not in says("[data-shared=ring]") and page.get_attribute("[data-do=refresh]", "aria-disabled") == "false")
    page.click("[data-shared=ring] [data-do=install]")
    until(lambda: dict(shown())["ring"] == "Voir le GIF")
    publish(film("ring2.gif", 12, rain), "gif", "ring", "Ring", None, "--version", "2")
    page.click("[data-do=refresh]")
    check("E16 a newer version is offered", until(lambda: dict(shown())["ring"] == "Mettre à jour") and "v2" in says("[data-shared=ring]"), str(shown()))
    check("E16 its picture cannot be had: said in its place, and it is asked for again the next time", until(lambda: "Aperçu indisponible" in says("[data-shared=ring] .thumb")), says("[data-shared=ring]"))
    page.unroute("**/api/community/preview/ring*")
    pick("all")
    check("E16 then it is there", until(lambda: page.evaluate("(() => { const i = document.querySelector('[data-shared=ring] .thumb img'); return !i.hidden && i.naturalWidth === 488; })()")))
    page.click("[data-shared=pond] [data-do=install]")
    until(lambda: dict(shown())["pond"] == "Voir sur ce PC")
    page.click("[data-shared=pond] [data-do=install]")
    page.wait_for_selector("[data-theme=pond]", timeout=8000)
    until(lambda: any(g.startswith("theme/preview/pond") for g in gets))
    with zipfile.ZipFile(io.BytesIO(panel.export_theme("neon"))) as z, zipfile.ZipFile(pond, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            o.writestr(n, z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), id="pond", name={"fr": "Étang", "en": "Pond"}, author={"name": "Mina"}, version=2)))
    publish(pond, "theme", "pond", "")
    page.click("#themes-shared")
    page.click("[data-do=refresh]")
    until(lambda: dict(shown())["pond"] == "Mettre à jour")
    n = sum(g.startswith("theme/preview/pond") for g in gets)
    page.click("[data-shared=pond] [data-do=install]")
    page.click("dialog[open] [data-do=yes]")
    until(lambda: dict(shown())["pond"] == "Voir sur ce PC")
    page.click("[data-shared=pond] [data-do=install]")
    check("E16 a theme with a newer version: it takes the place of the other one once the user agrees, and its picture on this PC is the new one", until(lambda: sum(g.startswith("theme/preview/pond") for g in gets) == n + 1), str((n, gets[-6:])))
    page.click("#themes-shared")
    pick("gif")
    page.click("[data-shared=ring] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=8000)
    check("E16 the older one waits in the draft: he is asked there too", "« Anneau » attend déjà dans le brouillon" in says("dialog[open]"), says("dialog[open]"))
    page.click("dialog[open] [data-do=yes]")
    check("E16 yes: the newer one, on this PC and in the draft", until(lambda: dict(shown())["ring"] == "Voir le GIF") and panel.feature_state("gif")["prepared"]["info"]["frames"] == 12 and [x["version"] for x in panel.clips.all() if x["id"] == "ring"] == ["2"])
    change(lambda items: items.__delitem__(slice(None)))
    page.click("[data-do=refresh]")
    check("E16 nothing of this type: it is said", until(lambda: "Aucun GIF publié pour le moment" in says(".instead:visible")))
    page.close()

    # ============================================================ sizes, and the other language
    publish(film("rain.gif", 24, rain), "gif", "neon-rain", "Neon rain", "Pluie néon sur une très grande ville endormie", "--description-fr", "Une phrase assez longue pour prendre deux lignes dans une fenêtre étroite, et montrer que rien ne déborde.")
    publish(film("ready.gif", 40, ring), "boot", "ready", "Ready", "Prêt", "--version", "2")
    panel.gallery.list = None
    for width in (1180, 1119, 839, 500):
        page = opened("#editor/screen/theme/shared", width)
        until(lambda: len(shown()) == 2)
        page.wait_for_timeout(300)
        over = page.evaluate("""() => { const out = []; for (const card of document.querySelectorAll('.instead:not([hidden]) .shared')) { if (!card.offsetParent) continue; const c = card.getBoundingClientRect();
            const boxes = [...card.querySelectorAll('.thumb, h2, .chip, .help, .btn, .icon-button, .measure')].filter((e) => e.offsetParent && !e.closest('.thumb') || e.matches('.thumb')).map((e) => [e.className || e.tagName, e.getBoundingClientRect()]);
            for (const [n, r] of boxes) if (r.right > c.right + 1 || r.left < c.left - 1 || r.bottom > c.bottom + 1) out.push([n, 'out']);
            const b = card.querySelector('.btn').getBoundingClientRect(); for (const [n, r] of boxes) if (!/btn/.test(n) && r.right > b.left && r.left < b.right && r.bottom > b.top && r.top < b.bottom) out.push([n, 'under the button']); }
            return out.concat(document.documentElement.scrollWidth > innerWidth ? ['the page scrolls sideways'] : []); }""")
        check("E17 %d px wide: every card is whole, nothing is over anything else" % width, not over, str(over[:4]))
        picture("e09_%d" % width)
        page.close()
    change(lambda items: next(x for x in items if x["id"] == "ready").update(name={"fr": "Prêt"}))
    panel.gallery.list = None
    page = opened("#editor/screen/theme/shared-boot", locale="en-US")
    until(lambda: len(shown()) == 1)
    check("E17 without a name in this language, the one it has", says("[data-shared=ready] h2") == "Prêt", says("[data-shared=ready]"))
    check("E17 in English, opened by its address", [x for x, _ in shown()] == ["ready"] and "Community" in says("#themes-shared") and "Startup" in says(".filter"), says(".instead:visible"))
    page.close()
    browser.close()

check("E18 all this time, not one byte of the gallery went to the keyboard", kb.sent == quiet and not kb.faults, str(kb.sent[len(quiet):][:6]))
check("E18 no error in the browser", not errors, str(errors[:3]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
