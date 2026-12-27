#!/usr/bin/env python3
"""
ui_test_shared_themes.py - sharing themes in a real browser (headless Chrome, Playwright): import a
file, the reason shown when it is refused, export, the community gallery, remove. On a fake keyboard
and a gallery kept in a folder: no hardware, no MSI file, no network.

Usage:  python ui_test_shared_themes.py <out dir> [chrome]
"""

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
from playwright.sync_api import sync_playwright  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402

out = sys.argv[1]
chrome = sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
work = tempfile.mkdtemp(prefix="gk600_share_")
errors, results, asked = [], [], []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


# ---------------------------------------------------------------- the page itself: nothing declared twice
page_text = open(P.WEB, encoding="utf-8").read()
script = page_text[page_text.index("<script>"):]
functions = re.findall(r"^(?:async )?function (\w+)\(", script, re.M)
values = re.findall(r"^(?:const|let) (\w+)\b", script, re.M)
ids = re.findall(r'\bid="([\w-]+)"', page_text)
twice = [x for group in (functions, values, ids) for x in sorted({x for x in group if group.count(x) > 1})]
check("Z1 no function, value or element declared twice (JavaScript would keep one without a word)", not twice, str(twice))
table = script[script.index("const T = {"):]
table = table[:table.index("\n};")]
texts = [re.findall(r'(?:^|[\s,{])([a-z_][a-z0-9_]*):\s*["\u201c]', part) for part in
         (table[table.index("fr: {"):table.index("en: {")], table[table.index("en: {"):])]
check("Z1 every text exists in French and in English, once", set(texts[0]) == set(texts[1])
      and len(texts[0]) == len(set(texts[0])) and len(texts[1]) == len(set(texts[1])),
      str(set(texts[0]) ^ set(texts[1])))

# ---------------------------------------------------------------- a gallery in a folder
gallery = os.path.join(work, "community-themes")
shutil.copytree(os.path.join(REPO, "community-themes"), gallery)
os.makedirs(os.path.join(work, "panneau"))
for n in ("gk600_theme.py", "gk600_clock.py", "themes"):
    src = os.path.join(REPO, "panneau", n)
    (shutil.copytree if os.path.isdir(src) else shutil.copy)(src, os.path.join(work, "panneau", n))
shutil.copytree(os.path.join(REPO, "gk600"), os.path.join(work, "gk600"))
kb = fake.FakeKeyboard(clock=True)
usb, panel, server = fake.new_panel(kb, thread=True)


def fetch(url, limit):
    asked.append(url)
    with open(os.path.join(gallery, *url[len(P.COMMUNITY_BASE):].split("/")), "rb") as f:
        return f.read(limit)


panel.fetch = fetch


def shared(source, file_name, **meta):
    """A theme file, made from a built-in theme like an author would."""
    z = zipfile.ZipFile(io.BytesIO(panel.export_theme(source)))
    path = os.path.join(work, file_name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as o:
        for n in z.namelist():
            o.writestr(n, z.read(n) if n != "theme.json" else json.dumps(dict(json.loads(z.read(n)), **meta)))
    return path


def publish(path, version):
    subprocess.run([sys.executable, "-I", os.path.join(gallery, "add_theme.py"), path, "--version", version], check=True, capture_output=True)


aurora = shared("neon", "aurora.gk600theme.zip", id="aurora", name={"fr": "Aurore", "en": "Aurora"}, author={"name": "Sam"}, version="1")
publish(shared("sakura", "koi.zip", id="koi", name={"fr": "Carpe", "en": "Koi"}, author={"name": "Mina"}), "1")
broken = os.path.join(work, "cassé.gk600theme.zip")
with zipfile.ZipFile(aurora) as z, zipfile.ZipFile(broken, "w") as o:
    for n in z.namelist():
        o.writestr(n, z.read(n) if n != "home.png" else z.read("preview_fr.png"))

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)
    page = browser.new_page(viewport={"width": 1180, "height": 860}, locale="fr-FR", accept_downloads=True)
    page.on("pageerror", lambda e: errors.append(str(e)))
    questions = []
    page.on("dialog", lambda d: (questions.append(d.message), d.accept()))
    msg = lambda text, to=20000: page.wait_for_function(  # noqa: E731
        "t => document.querySelector('#theme-msg').textContent.includes(t)", arg=text, timeout=to)
    page.goto("http://127.0.0.1:%d/?ui=1" % server.port)
    page.wait_for_function("document.querySelector('#pill-text').textContent.includes('V1.17')", timeout=15000)
    page.click("nav button[data-tab=themes]")
    page.wait_for_selector("#theme-list .tcard")
    check("Z2 the six built-in themes, and nothing asked to the Internet", page.locator("#theme-list .tcard").count() == 6 and not asked, str(asked))

    page.set_input_files("#theme-import-file", aurora)
    msg("Thème Aurore installé")
    page.wait_for_function("document.querySelector('#theme-title').textContent === 'Aurore'", timeout=15000)
    card = page.inner_text("#theme-list .tcard.on")
    check("Z3 imported: chosen at once, with its author", "Aurore" in card and "Communauté · Sam" in card
          and page.locator("#theme-list .tcard").count() == 7, card)
    page.wait_for_selector("#theme-screen img", timeout=15000)
    page.wait_for_selector("#clock-day img", timeout=15000)
    check("Z3 its clock is offered too, day and night shown", page.is_visible("#clock-row") and page.locator("#clock-dark img").count() == 1)
    page.screenshot(path=os.path.join(out, "z01_imported.png"), full_page=True)

    page.set_input_files("#theme-import-file", broken)
    msg("pas un thème valide")
    said = page.inner_text("#theme-msg")
    check("Z4 refused file: the page says why", "home.png" in said and "160 x 65" in said, said)

    page.click("#theme-list .tcard:has-text('Studio')")
    page.wait_for_function("document.querySelector('#theme-title').textContent === 'Studio'", timeout=15000)
    with page.expect_download() as dl:
        page.click("#theme-export")
    names = zipfile.ZipFile(dl.value.path()).namelist()
    check("Z5 exported: studio.gk600theme.zip, with its clock", dl.value.suggested_filename == "studio.gk600theme.zip"
          and {"theme.json", "clock_fr.dat", "clock_en.dat", "atlas_fr.png"} <= set(names), str(names))
    check("Z5 a built-in theme cannot be removed", page.is_hidden("#theme-remove"))

    page.click("#community-open")
    page.wait_for_selector("#community-list .tcard", timeout=15000)
    page.wait_for_function("document.querySelector('#community-list img')?.src.startsWith('blob:')", timeout=15000)
    card = page.inner_text("#community-list .tcard")
    check("Z6 the gallery lists the shared theme, its author and its picture", "Carpe" in card and "par Mina" in card and "Installer" in card, card)
    page.click("#community-list .tcard button >> text=Installer")
    msg("Thème Carpe installé")
    page.wait_for_function("document.querySelector('#community-list .tcard button')?.textContent === 'Installé'", timeout=15000)
    check("Z6 installed in one click, and chosen", page.inner_text("#theme-title") == "Carpe")
    page.screenshot(path=os.path.join(out, "z02_gallery.png"), full_page=True)
    publish(shared("sakura", "koi2.zip", id="koi", name={"fr": "Carpe", "en": "Koi"}, author={"name": "Mina"}, version="2"), "2")
    panel.gallery.list = None
    page.click("#community-open")
    page.click("#community-open")
    page.wait_for_function("document.querySelector('#community-list .tcard button')?.textContent === 'Mettre à jour'", timeout=15000)
    page.click("#community-list .tcard button")
    msg("remplacé par la nouvelle version")
    check("Z6 a new version is offered and installed", [t["version"] for t in panel.status()["themes"] if t["id"] == "koi"] == ["2"])
    page.click("#community-open")
    check("Z6 the gallery folds away", page.is_hidden("#community"))

    panel.state.data["theme"] = {"id": "koi", "lang": "fr", "name": "Carpe", "active": True}
    page.wait_for_function("document.querySelector('#theme-list .tcard.on')?.textContent.includes('sur le clavier')", timeout=15000)
    page.click("#theme-remove")
    msg("Thème supprimé")
    page.wait_for_function("document.querySelectorAll('#theme-list .tcard').length === 7", timeout=15000)
    check("Z7 removed, after a warning because it is on the keyboard", len(questions) == 1 and "menus d'origine" in questions[0], str(questions))
    page.click(".lang button[data-lang=en]")
    page.wait_for_function("document.querySelector('#community-open').textContent === 'Community themes'", timeout=5000)
    check("Z8 English too", "Aurora" in page.inner_text("#theme-list") and page.inner_text("#theme-import") == "Import a theme…")
    check("Z9 no JavaScript error", not errors, " | ".join(errors[:3]))
    browser.close()

check("Z9 nothing was written to the keyboard", not [x for x in kb.sent if "38" in x or "72" in x] and not kb.faults, str(kb.faults[:3]))
server.shutdown()
panel.close()
shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
