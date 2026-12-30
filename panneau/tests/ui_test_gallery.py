#!/usr/bin/env python3
"""
ui_test_gallery.py - the interface of step 4 (/) in a real browser (headless Chrome, Playwright), second part: the
themes of this PC, the shared ones, a theme from a file, and the GIF that goes alone. The names A08, A09... are those of
the design specification. What is looked at each time: what the user sees, what the panel asked the Internet, and what the
keyboard received. On a fake keyboard and a gallery kept in a folder: no hardware, no MSI file, no network.

Usage:  python ui_test_gallery.py <out dir> [chrome]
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
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
work = tempfile.mkdtemp(prefix="gk600_gallery_")
errors, results, asked, posts = [], [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def opened(where="", width=1180, height=860, locale="fr-FR", before=""):
    page = browser.new_page(viewport={"width": width, "height": height}, locale=locale, accept_downloads=True)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text else None)
    page.on("request", lambda r: posts.append(r.url.split("/", 3)[3]) if r.method == "POST" and "/api/bye" not in r.url else None)
    if before:
        page.add_init_script(before)
    page.goto("http://127.0.0.1:%d/%s" % (server.port, where))
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    return page


def until(page, test, tries=100):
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


def drawn(page, selector):
    """Every picture there is loaded, and at least one."""
    return page.evaluate("(s) => { const all = [...document.querySelectorAll(s)]; return all.length > 0 && all.every((i) => i.naturalWidth > 0 && !i.hidden); }", selector)


# ---------------------------------------------------------------- a gallery in a folder
gallery = os.path.join(work, "community-themes")
fake.empty_gallery(gallery)
os.makedirs(os.path.join(work, "panneau"))
for n in ("gk600_theme.py", "gk600_clock.py", "themes"):
    src = os.path.join(REPO, "panneau", n)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(work, "panneau", n))
shutil.copytree(os.path.join(REPO, "gk600"), os.path.join(work, "gk600"))
kb = fake.FakeKeyboard(clock=True)
kb.set_time(datetime.datetime.now())
usb, panel, server = fake.new_panel(kb, thread=True)
network = {"on": True, "bad": False, "wait": None}


def fetch(url, limit):
    asked.append(url[len(P.COMMUNITY_BASE):])
    if network["wait"]:
        network["wait"].wait(10)
    if not network["on"]:
        raise OSError("no network")
    with open(os.path.join(gallery, *url[len(P.COMMUNITY_BASE):].split("/")), "rb") as f:
        data = f.read(limit)
    return data + b"x" if network["bad"] and url.endswith(".zip") else data


panel.fetch = fetch

# how the themes are prepared: one after the other, and the last wish
prepared, together, now = [], [], []
real_prepare = panel.prepare_screen


def prepare_screen(**wish):
    now.append(wish)
    together.append(len(now))
    try:
        got = real_prepare(**wish)
        prepared.append((wish["theme"], wish["lang"], wish["boot"] == "theme", got["id"] is not None and panel.items[got["id"]]["stream"] is not None))
        return got
    finally:
        now.pop()


panel.prepare_screen = prepare_screen


def shared(source, file_name, change=None, **meta):
    """A theme file, made from a built-in theme like an author would. change: {file name: its bytes, None to leave it out}."""
    z = zipfile.ZipFile(io.BytesIO(panel.export_theme(source)))
    path = os.path.join(work, file_name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            data = z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), **meta)).encode()
            data = (change or {}).get(n, data)
            if data is not None:
                o.writestr(n, data)
    return path


def publish(path, version):
    subprocess.run([sys.executable, "-I", os.path.join(gallery, "add_theme.py"), path, "--version", version], check=True, capture_output=True)
    panel.gallery.list = None


def gif_file(name, frames, ms=50, size=(160, 96)):
    path = os.path.join(work, name)
    ims = [Image.new("RGB", size, (i % 256, (i * 7) % 256, (i * 31) % 256)) for i in range(frames)]
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=ms, loop=0)
    return path


quiet = len(kb.sent)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)

    # ============================================================ the themes of this PC (board 05)
    page = opened()
    page.click("[data-tab=theme]")
    page.wait_for_selector("[data-theme]", timeout=15000)
    check("G1 the tab of the themes: they take the place of the keyboard, the ones of this PC first", page.is_hidden(".case") and page.locator("[data-theme]").count() == 6
          and page.get_attribute("#themes-local", "aria-selected") == "true" and page.url.endswith("#editor/screen/theme/local"), page.url)
    check("G1 with their names and a picture each", until(page, lambda: drawn(page, "[data-theme] .thumb img"))
          and {"Studio", "Néon", "Sakura", "Grimoire", "Terminal", "Atome"} == {says(page, "[data-theme=%s] strong" % t["id"]) for t in panel.status()["themes"]})
    check("G1 none is chosen, nothing is waiting, nothing was asked to the Internet", page.locator("[data-theme][aria-pressed=true]").count() == 0 and page.is_hidden(".strip")
          and not asked and not prepared, str((asked, prepared)))
    check("G1 the draft cannot be checked yet, and it says why", page.get_attribute("[data-do=review]", "aria-disabled") == "true"
          and "Choisis un thème" in says(page, "#review-why") and page.get_attribute("[data-do=export]", "aria-disabled") == "true")
    check("G1 what can be told of an author's theme: the way to send it, opened by the user only", page.get_attribute(".last a", "href").startswith("https://github.com/Iroamstaff/")
          and page.get_attribute(".last a", "rel") == "noopener noreferrer" and page.get_attribute(".last a", "target") == "_blank")

    page.click("[data-theme=studio]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    check("G2 chosen: prepared once, in the user's language, with its startup, without its GIF", prepared == [("studio", "fr", True, False)], str(prepared))
    check("G2 one change is waiting, and the card says it is the one", says(page, ".strip strong") == "1 modification en attente" and page.locator("[data-theme][aria-pressed=true]").get_attribute("data-theme") == "studio")
    check("G2 beside it: its name, where it comes from, its options", says(page, "[data-feature=theme] h2:visible") == "Studio" and "Intégré" in says(page, "[data-feature=theme] .chip")
          and page.is_checked("[data-feature=theme] input[value=fr]") and page.is_checked("[data-feature=theme] .check input") and page.is_hidden("text=Garder mon accueil"))
    check("G2 the preview is the home screen that will be written", until(page, lambda: page.is_visible(".inspector .tft img") and page.evaluate("document.querySelector('.inspector .tft img').naturalWidth") > 0))
    check("G2 the GIF stays out, it is said", "GIF exclu" in says(page, "#review-why"))
    picture(page, "g01_themes")
    page.click("[data-theme=studio]")
    page.wait_for_timeout(500)
    check("G2 clicked again: it is the one already, nothing is prepared for nothing", len(prepared) == 1 and says(page, "[data-feature=theme] h2:visible") == "Studio", str(prepared))

    # several changes in a row: one preparation at a time, and only the last wish counts
    before = len(prepared)
    page.click("[data-theme=neon]")
    page.click("[data-theme=grimoire]")
    page.click("[data-theme=terminal]")
    page.click("[data-feature=theme] label:has(input[value=en])")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=30000)
    check("A05 four quick changes: never two preparations at once", max(together) == 1, str(together))
    check("A05 and what is ready is the last wish", prepared[-1][:2] == ("terminal", "en") and panel.feature_state("theme")["prepared"]["theme"] == "terminal"
          and panel.feature_state("theme")["prepared"]["options"]["lang"] == "en", str(prepared[before:]))
    check("A05 what was left behind was not prepared for nothing", len(prepared) - before <= 3, str(prepared[before:]))
    check("G2 the page shows it", says(page, "[data-feature=theme] h2:visible") == "Terminal" and page.is_checked("[data-feature=theme] input[value=en]"))
    page.click("[data-feature=theme] .check")
    until(page, lambda: prepared[-1][2] is False)
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    check("G2 without its startup", panel.feature_state("theme")["prepared"]["options"]["boot"] is False and not page.is_checked("[data-feature=theme] .check input"))
    page.click("[data-theme=sakura]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    check("G2 another theme, prepared the way the last one was", prepared[-1] == ("sakura", "en", False, False), str(prepared[-1]))

    page.click("[data-layer=clock]")
    check("G2 the way to the clock of the theme", until(page, lambda: page.get_attribute("#sub-clock", "aria-selected") == "true") and page.is_visible(".case"))
    page.click("[data-tab=theme]")
    page.wait_for_selector("[data-theme]", timeout=5000)
    page.click(".instead:visible .back")
    check("G2 back to the keyboard: the draft is still there, and the focus is on its tab", page.is_visible(".case") and says(page, "[data-feature=theme] h2:visible") == "Sakura"
          and page.evaluate("document.activeElement.id") == "sub-theme" and page.is_visible("[data-do=see]"), page.evaluate("document.activeElement.id"))
    page.click("[data-do=see]")
    check("G2 and to the themes again", page.is_visible("[data-theme=sakura]"))

    # ============================================================ a file (board 34)
    with page.expect_download() as dl:
        page.click("[data-do=export]")
    names = zipfile.ZipFile(dl.value.path()).namelist()
    check("G3 exported: the whole theme, under its name", dl.value.suggested_filename == "sakura.gk600theme.zip" and {"theme.json", "map.json", "atlas_en.png", "home.png"} <= set(names), str(names))

    aurora = shared("neon", "aurora.gk600theme.zip", id="aurora", name={"fr": "Aurore", "en": "Aurora"}, author={"name": "Sam"}, version="1")
    ready = panel.feature_state("theme")["prepared"]["item"]
    page.click("[data-do=import]")
    check("G3 the import: a page of its own, nothing to install yet", page.is_visible("h1:has-text('Importer un thème')") and page.get_attribute("[data-do=install]", "aria-disabled") == "true"
          and page.evaluate("document.activeElement.textContent") == "Importer un thème")
    page.set_input_files("[data-do=file][accept*=zip]", aurora)
    page.wait_for_selector("[data-do=install][aria-disabled=false]", timeout=15000)
    card = says(page, ".instead .card:visible")
    check("G3 checked before it is installed: its name, its author, what it holds", "Aurore" in card and "Par Sam" in card and "aurora" in card and "une horloge de veille" in card
          and not [t for t in panel.status()["themes"] if t["id"] == "aurora"], card)
    page.click("[data-do=install]")
    check("G3 installed on a second click", until(page, lambda: "« Aurore » est installé" in says(page, ".instead .card:visible"))
          and [t["source"] for t in panel.status()["themes"] if t["id"] == "aurora"] == ["user"])
    check("G3 it is not chosen for the user: the draft is the same", panel.feature_state("theme")["prepared"]["item"] == ready)
    page.click("[data-do=local]")
    check("G3 among the themes of this PC, and it says it was installed", until(page, lambda: page.locator("[data-theme=aurora]").count() == 1) and "Installé sur ce PC" in says(page, "[data-theme=aurora]"))

    page.click("[data-do=import]")
    check("A11 opened again: the last file is forgotten", "Aucun fichier choisi" in says(page, ".instead .card:visible"))
    page.set_input_files("[data-do=file][accept*=zip]", shared("neon", "aurora2.gk600theme.zip", id="aurora", name={"fr": "Aurore 2", "en": "Aurora 2"}, version="2"))
    page.wait_for_selector("[data-do=install][aria-disabled=false]", timeout=15000)
    card = says(page, ".instead .card:visible")
    check("A11 the same name as one of this PC: said before, with a way to keep the old one", "Un thème du même nom est déjà là" in card and "« Aurore »" in card and "Exporter d’abord" in card
          and [t["version"] for t in panel.status()["themes"] if t["id"] == "aurora"] == ["1"], card)
    picture(page, "g02_import_replaces")
    with page.expect_download() as dl:
        page.click(".instead .card:visible button:has-text('Exporter')")
    check("A11 the old one, exported", json.loads(zipfile.ZipFile(dl.value.path()).read("theme.json"))["version"] == "1")
    page.click("[data-do=install]")
    until(page, lambda: "est installé" in says(page, ".instead .card:visible"))
    check("A11 replaced after that", [t["version"] for t in panel.status()["themes"] if t["id"] == "aurora"] == ["2"])

    z = zipfile.ZipFile(aurora)
    bad_map = json.loads(z.read("map.json"))
    entry = bad_map["resources"][0] if isinstance(bad_map, dict) and "resources" in bad_map else next(iter(bad_map.values())) if isinstance(bad_map, dict) else bad_map[0]
    key = next(k for k in entry if isinstance(entry[k], int))
    entry[key] += 1
    single = os.path.join(work, "theme.json")
    with open(single, "wb") as f:
        f.write(z.read("theme.json"))
    profile = os.path.join(work, "profil.json")
    with open(profile, "w", encoding="utf-8") as f:
        json.dump({"format": "gk600-profile", "version": 1, "name": "Jeu"}, f)
    nothing = os.path.join(work, "photo.zip")
    with open(nothing, "wb") as f:
        f.write(b"not a zip at all")
    for what, path, words in (("A11 the name of a built-in theme", shared("neon", "studio.gk600theme.zip"), "Ce fichier ne peut pas être installé"),
                              ("A11 a map of the screen that is not the keyboard's", shared("neon", "map.gk600theme.zip", {"map.json": json.dumps(bad_map).encode()}, id="other"), "Ce fichier ne peut pas être installé"),
                              ("A10 a picture that is missing", shared("neon", "less.gk600theme.zip", {"home.png": None}, id="other"), "Ce fichier ne peut pas être installé"),
                              ("G3 not a theme", nothing, "Ce fichier ne peut pas être installé"),
                              ("G3 a profile of the keyboard", profile, "Il s’importe dans Profils")):
        page.set_input_files("[data-do=file][accept*=zip]", path)
        ok = until(page, lambda: words in says(page, ".instead .card:visible"), 80)
        check(what + ": refused, it says why, nothing can be installed", ok and page.get_attribute("[data-do=install]", "aria-disabled") == "true"
              and len(panel.status()["themes"]) == 7, says(page, ".instead .card:visible"))
    page.set_input_files("[data-do=file][accept*=zip]", single)
    until(page, lambda: "Fichier incomplet" in says(page, ".instead .card:visible"))
    card = says(page, ".instead .card:visible")
    check("A10 theme.json alone: the files that are missing are named", all(n in card for n in ("map.json", "home.png", "atlas_en.png")) and page.get_attribute("[data-do=install]", "aria-disabled") == "true"
          and "archive complète" in says(page, "#theme-why"), card)
    picture(page, "g03_theme_json")
    check("A10 the draft is the same after all that", panel.feature_state("theme")["prepared"]["item"] == ready and len(asked) == 0, str(asked))

    # ============================================================ the shared themes (boards 06 and 07)
    page.click(".instead:visible .back")
    odd = "<b>Koï</b> & Cie"
    publish(shared("sakura", "koi.zip", id="koi", name={"fr": odd, "en": "Koi"}, description={"fr": "Un étang calme.", "en": "A quiet pond."}, author={"name": "Mina"}, version="1.0"), "1.0")
    publish(shared("terminal", "minitel.zip", id="minitel", name={"fr": "Minitel", "en": "Minitel"}, author={"name": "Paul"}), "2.1")
    network["on"] = False
    page.click("#themes-shared")
    page.wait_for_selector("[data-role=offline]", timeout=15000)
    check("A10 the gallery is asked for when its tab is opened, not before", len(asked) >= 1 and set(asked) == {"index.json"}, str(asked))
    offline = says(page, ".instead:visible")
    check("A10 no network: said, with what can still be done", "Galerie injoignable" in offline and "Réessayer" in offline and "Voir sur ce PC" in offline and "Choisir une archive" in offline, offline)
    check("A10 the draft is still there, and the way back to it", "Sakura · menus en anglais" in says(page, "[data-feature=theme]") and says(page, "[data-do=local]") == "Revenir au brouillon"
          and says(page, ".strip strong") == "1 modification en attente")
    picture(page, "g04_offline")
    network["on"] = True
    page.click("[data-do=retry]")
    page.wait_for_selector("[data-shared=koi]", timeout=15000)
    row = says(page, "[data-shared=koi]")
    check("G4 the network is back: the list, its authors, versions and sizes", "Par Mina" in row and "v1.0" in row and "Ko" in row and "Un étang calme." in row and page.locator("[data-shared]").count() == 2, row)
    check("G4 what others wrote is text, whatever it holds", odd in row and page.locator("[data-shared] b").count() == 0)
    check("G4 a picture each, asked for one by one", until(page, lambda: drawn(page, "[data-shared] .thumb img")) and any("koi" in a and "zip" not in a for a in asked), str(asked))
    check("G4 nothing was downloaded yet", not [a for a in asked if a.endswith(".zip")])
    picture(page, "g05_shared")
    page.click("[data-shared=koi] [data-do=install]")
    check("G4 installed: the button says where it is now", until(page, lambda: "Voir sur ce PC" in says(page, "[data-shared=koi]")) and [t["id"] for t in panel.status()["themes"] if t["id"] == "koi"] == ["koi"])
    check("G4 it is not chosen, the draft is the same", panel.feature_state("theme")["prepared"]["item"] == ready and "Sakura" in says(page, "[data-feature=theme]"))

    network["bad"] = True
    page.click("[data-shared=minitel] [data-do=install]")
    check("G4 a file that is not the one announced: refused, said on its own line", until(page, lambda: "diffère de celui annoncé" in says(page, "[data-shared=minitel]"))
          and not [t for t in panel.status()["themes"] if t["id"] == "minitel"] and "diffère" not in says(page, "[data-shared=koi]"), says(page, "[data-shared=minitel]"))
    network["bad"] = False

    publish(shared("sakura", "koi2.zip", id="koi", name={"fr": "Koï", "en": "Koi"}, author={"name": "Mina"}, version="2.0"), "2.0")
    page.click("[data-do=refresh]")
    check("G4 a newer version is offered", until(page, lambda: "Mettre à jour" in says(page, "[data-shared=koi]")))
    page.click("[data-shared=koi] [data-do=install]")
    page.wait_for_selector("dialog[open]", timeout=5000)
    check("G4 it replaces the one of this PC: asked first, with a way to keep it", "sera remplacé" in says(page, "dialog[open]") and page.is_visible("dialog[open] [data-do=other]"), says(page, "dialog[open]"))
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    check("G4 no: nothing changed", [t["version"] for t in panel.status()["themes"] if t["id"] == "koi"] == ["1.0"])
    page.click("[data-shared=koi] [data-do=install]")
    page.click("dialog[open] [data-do=yes]")
    check("G4 yes: replaced", until(page, lambda: [t["version"] for t in panel.status()["themes"] if t["id"] == "koi"] == ["2.0"]) and until(page, lambda: "Voir sur ce PC" in says(page, "[data-shared=koi]")))

    index = os.path.join(gallery, "index.json")
    with open(index, encoding="utf-8") as f:
        listing = json.load(f)
    entry = next(e for e in listing["items"] if e["id"] == "koi")
    shutil.copytree(os.path.join(gallery, "koi"), os.path.join(gallery, "studio"))
    entry.update(json.loads(json.dumps(entry).replace('"koi/', '"studio/')), id="studio")
    with open(index, "w", encoding="utf-8") as f:
        json.dump(listing, f)
    page.click("[data-do=refresh]")
    page.wait_for_selector("[data-shared=studio]", timeout=10000)
    check("G4 a name that is a built-in theme's: nothing can be done with it", "Nom réservé à un thème intégré" in says(page, "[data-shared=studio]")
          and page.get_attribute("[data-shared=studio] [data-do=install]", "aria-disabled") == "true")
    with open(index, "w", encoding="utf-8") as f:
        json.dump({"format": 1, "items": []}, f)
    page.click("[data-do=refresh]")
    check("G4 a gallery with nothing in it", until(page, lambda: "Rien n’est publié pour le moment" in says(page, ".instead:visible")))

    # ============================================================ removing one of this PC
    page.click("#themes-local")
    page.click("[data-theme=koi]")
    page.wait_for_selector("[data-do=remove]", timeout=15000)
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    picture(page, "g06_user_theme")
    page.click("[data-do=remove]")
    check("G5 removed from this PC: asked first, by its name, and the draft made of it goes too", "Koï" in says(page, "dialog[open]") and "Le brouillon qui l’utilise sera retiré aussi" in says(page, "dialog[open]")
          and page.is_visible("dialog[open] [data-do=other]"), says(page, "dialog[open]"))
    page.click("dialog[open] [data-do=no]")
    check("G5 no: it is still there", "koi" in [t["id"] for t in panel.status()["themes"]])
    page.click("[data-do=remove]")
    page.click("dialog[open] [data-do=yes]")
    check("G5 yes: gone, with the draft that was made of it", until(page, lambda: page.locator("[data-theme=koi]").count() == 0) and until(page, lambda: page.is_hidden(".strip"))
          and panel.feature_state("theme")["prepared"] is None and says(page, "[data-feature=theme] h2:visible") == "Choisis un thème")
    page.click("[data-theme=studio]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    check("G5 a built-in one cannot be removed", page.locator("[data-do=remove]").count() == 0)
    page.click("[data-feature=theme] [data-do=drop]")
    page.click("dialog[open] [data-do=yes]")
    check("G5 out of the draft: nothing is waiting any more", until(page, lambda: page.is_hidden(".strip")) and not panel.status()["pending"])
    check("G5 all this time, the keyboard was asked for nothing but what it can do, when it arrived, and the clock",
          [s for s in kb.sent if s != "04 CB"] == ["04 CC", "04 CC", "04 18"] and not kb.faults, str(kb.sent))
    page.close()

    # ============================================================ the GIF, alone (boards 04 and 35)
    long_gif, short_gif = gif_file("long.gif", 300), gif_file("court.gif", 24, 100, (320, 120))
    page = opened("#editor/screen/gif")
    check("G6 the GIF has its own tab: a place to drop a file, a button that says what is missing", page.locator(".zone:visible").count() == 1 and page.get_attribute(".foot:visible [data-do=send]", "aria-disabled") == "true"
          and "Choisis d’abord un fichier" in says(page, "#gif-why") and page.is_hidden("[data-do=review]"))
    page.set_input_files("[data-feature=gif] [data-do=file]", short_gif)
    page.wait_for_selector(".player:not([hidden])", timeout=20000)
    check("G6 a file: its name, its pictures counted out of 255, its pages", says(page, "[data-feature=gif] .name") == "court.gif" and "24 / 255" in says(page, "[data-feature=gif]")
          and "pages" in says(page, "[data-feature=gif]"), says(page, "[data-feature=gif]"))
    until(page, lambda: page.locator(".marks canvas").count() == 8)
    check("G6 it plays under the keyboard, eight moments of it are shown", page.locator(".marks canvas").count() == 8 and "24 images encodées" in says(page, ".player") and "/ 2,4 s" in says(page, ".player"), says(page, ".player"))
    page.click(".player [aria-label='Mettre en pause']")
    at = says(page, ".player .measure")
    page.wait_for_timeout(500)
    check("G6 it stops when asked", says(page, ".player .measure") == at and page.is_visible(".player [aria-label='Lire']"))
    page.click(".marks button:nth-child(5)")
    check("G6 and shows the moment that was chosen", says(page, ".player .measure").startswith("1,2 /") and page.get_attribute(".marks button:nth-child(5)", "aria-pressed") == "true", says(page, ".player .measure"))
    big, small = (page.evaluate("(s) => { const c = document.querySelector(s); return [...c.getContext('2d').getImageData(80, 48, 1, 1).data.slice(0, 3)]; }", s) for s in (".inspector .tft canvas", ".key.display canvas"))
    check("G6 the large preview and the small screen show the same picture", big == small and sum(big) > 0, str((big, small)))
    picture(page, "g07_gif")
    item = panel.feature_state("gif")["prepared"]["item"]
    page.click("[data-feature=gif] label:has-text('Remplir')")
    check("G6 cut to fill the screen: made again from the same file", until(page, lambda: (panel.feature_state("gif")["prepared"] or {}).get("item") not in (None, item))
          and panel.feature_state("gif")["prepared"]["options"] == {"fill": True} and says(page, "[data-feature=gif] .name") == "court.gif")
    until(page, lambda: page.get_attribute("[data-feature=gif] [data-do=choose]", "aria-disabled") == "false")
    page.set_input_files("[data-feature=gif] [data-do=file]", long_gif)
    until(page, lambda: "255 / 255" in says(page, "[data-feature=gif]"))
    check("A09 300 pictures: 255 at most, and it is said", "255 / 255" in says(page, "[data-feature=gif]") and "255 images gardées sur 300" in says(page, ".player") and "La durée totale est conservée" in says(page, ".player"), says(page, ".player"))
    check("A09 the next file is prepared like the last one", panel.feature_state("gif")["prepared"]["options"] == {"fill": True} and page.is_checked("[data-feature=gif] input[value=true]"))
    page.set_input_files("[data-feature=gif] [data-do=file]", gif_file("lent.gif", 100, 2000))
    check("A09 a loop the screen cannot hold: both times are said", until(page, lambda: "51 s au lieu de 200 s" in says(page, ".player").replace("51,0", "51").replace("200,0", "200")), says(page, ".player"))
    page.set_input_files("[data-feature=gif] [data-do=file]", long_gif)
    until(page, lambda: says(page, "[data-feature=gif] .name") == "long.gif" and page.get_attribute("[data-feature=gif] [data-do=choose]", "aria-disabled") == "false")
    ready = panel.feature_state("gif")["prepared"]["item"]
    page.set_input_files("[data-feature=gif] [data-do=file]", nothing)
    check("G6 a file that cannot be read: said, and what was ready stays", until(page, lambda: "ne peut pas être lu" in says(page, "[data-feature=gif]")) and panel.feature_state("gif")["prepared"]["item"] == ready
          and says(page, "[data-feature=gif] .name") == "long.gif", says(page, "[data-feature=gif]"))
    picture(page, "g08_gif_long")

    page.click("[data-tab=theme]")
    page.click("[data-theme=studio]")
    page.wait_for_selector("[data-do=review][aria-disabled=false]", timeout=20000)
    theme = panel.feature_state("theme")["prepared"]["item"]
    page.click(".instead:visible .back")
    page.click("[data-tab=gif]")
    before, posts[:] = len(kb.sent), []
    page.dblclick(".foot:visible [data-do=send]")
    page.wait_for_selector("[data-step=gif]", timeout=10000)
    check("A08 the GIF alone: one step, no restart", page.locator(".steps li").count() == 1)
    page.wait_for_selector("[data-step=gif][data-state=done]", timeout=30000)
    until(page, lambda: "Transfert confirmé par le clavier" in says(page, ".now"))
    sent = kb.sent[before:]
    check("A08 on the keyboard: 04 72, and nothing else is written", [s for s in sent if "72" in s] == ["04 72 x%d" % panel.job.snapshot()["total"]] and not [s for s in sent if "38" in s], str(sent))
    check("A22 a double click: one transfer", [p for p in posts if p == "api/job"] == ["api/job"], str(posts))
    check("A08 said to be done, in full words", "Le GIF est sur le clavier" in says(page, ".now") and "GIF envoyé" in says(page, "main"))
    picture(page, "g09_gif_sent")
    check("A08 the draft of the screen was not touched", panel.feature_state("theme")["prepared"]["item"] == theme and panel.status()["pending"] == ["theme"])
    page.click("[data-do=leave]")
    check("G6 back to the editor, on the GIF: nothing of it is waiting any more", page.get_attribute("#sub-gif", "aria-selected") == "true" and page.get_attribute(".foot:visible [data-do=send]", "aria-disabled") == "true")
    page.close()

    # a browser that cannot take a GIF apart, or a user who wants nothing to move
    page = opened("#editor/screen/gif", before="delete window.ImageDecoder;")
    page.set_input_files("[data-feature=gif] [data-do=file]", short_gif)
    check("G7 no way to take it apart: the preview still shows it, without buttons that would do nothing", until(page, lambda: page.is_visible(".inspector .tft img")) and until(page, lambda: "24 / 255" in says(page, "[data-feature=gif]"))
          and page.is_hidden(".player .icon-button") and page.locator(".marks canvas").count() == 0 and "24 images encodées" in says(page, ".player")
          and page.is_visible(".player"))
    page.click("[data-feature=gif] [data-do=drop]")
    page.click("dialog[open] [data-do=yes]")
    check("G7 dropped: the place for a file is back", until(page, lambda: page.locator(".zone:visible").count() == 1) and page.is_hidden(".inspector .tft img"))
    page.close()
    page = browser.new_page(viewport={"width": 1180, "height": 860}, locale="en-GB", reduced_motion="reduce")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto("http://127.0.0.1:%d/#editor/screen/gif" % server.port)
    page.wait_for_selector("html[data-ready]", timeout=20000, state="attached")
    page.evaluate("""async (bytes) => { const t = new DataTransfer(); t.items.add(new File([new Uint8Array(bytes)], "dropped.gif", { type: "image/gif" }));
        const zone = [...document.querySelectorAll(".zone")].find((z) => z.offsetParent); zone.dispatchEvent(new DragEvent("dragover", { dataTransfer: t, bubbles: true, cancelable: true })); zone.dispatchEvent(new DragEvent("drop", { dataTransfer: t, bubbles: true, cancelable: true })); }""", list(open(short_gif, "rb").read()))
    until(page, lambda: page.locator(".marks canvas").count() == 8)
    check("G7 dropped on the page, in English, for a user who wants no movement: it does not play by itself", "24 encoded frames" in says(page, ".player") and says(page, ".player .measure").startswith("0.0 /")
          and page.is_visible(".player [aria-label='Play']") and says(page, "[data-feature=gif] .name") == "dropped.gif", says(page, ".player"))
    page.close()

    # ============================================================ smaller windows
    for width in (1120, 1119, 840, 839, 500):
        page = opened("#editor/screen/theme/local", width=width)
        page.wait_for_selector("[data-theme]", timeout=10000)
        until(page, lambda: drawn(page, "[data-theme] .thumb img"))
        wide = page.evaluate("document.documentElement.scrollWidth")
        cards = page.evaluate("[...document.querySelectorAll('[data-theme]')].every((c) => { const b = c.getBoundingClientRect(); return b.left >= 0 && b.right <= innerWidth && b.width > 160; })")
        check("G8 %d px wide: every card is whole, nothing sticks out" % width, wide <= width and cards, str((wide, cards)))
        picture(page, "g10_themes_%d" % width)
        if width == 1119:
            check("G8 1119 px: the inspector is one click away from the themes too", page.is_visible(".instead:visible .opener") and page.is_hidden("[data-feature=theme] h2:has-text('Studio')"))
            page.click("[data-theme=neon]")
            check("G8 a theme chosen: it opens, with its options", until(page, lambda: page.is_visible("[data-feature=theme] h2:has-text('Néon')")) and until(page, lambda: page.get_attribute("[data-do=review]", "aria-disabled") == "false"))
            page.click(".closer")
            until(page, lambda: page.is_hidden("[data-feature=theme] h2:has-text('Néon')"))
            check("G8 closed: the focus is back on the theme", page.evaluate("document.activeElement.dataset.theme") == "neon")
            page.click(".instead:visible [data-do=import]")
            page.set_input_files("[data-do=file][accept*=zip]", aurora)
            install = page.locator("[data-do=install]:visible")
            check("G8 a file that can be installed: its button comes into view by itself", until(page, lambda: install.count() == 1) and until(page, lambda: (install.bounding_box() or {"x": 9999})["x"] < 1119 - 100), str(install.count()))
        page.close()

    check("G9 no error in the browser", not errors, " | ".join(errors[:4]))
    browser.close()

check("G9 nothing the keyboard did not expect", not kb.faults, str(kb.faults[:4]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
