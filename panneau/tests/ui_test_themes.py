#!/usr/bin/env python3
"""
ui_test_themes.py - the Themes tab in a real browser (headless Chrome, Playwright) against the
emulated keyboard: gallery, preview, menu language, the theme job (GIF, restart, write), the badge,
the notes in the other tabs, English. Saves screenshots.

Usage:  python -I ui_test_themes.py <frieren_v117.bin> "<Forge gk600 tkl wireless.bin>" <out dir> [chrome]
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO, os.path.join(RESTO, "tests")):
    sys.path.insert(0, p)

from playwright.sync_api import sync_playwright  # noqa: E402
import emu_backend  # noqa: E402

fw_path, dump_path, out = sys.argv[1:4]
chrome = sys.argv[4] if len(sys.argv) > 4 else "/usr/bin/google-chrome"
os.makedirs(out, exist_ok=True)
emu_backend.fw = open(fw_path, "rb").read()
emu_backend.ref = open(dump_path, "rb").read()
emu, backend, panel, server = emu_backend.new_panel(thread=True)
url = "http://127.0.0.1:%d/?ui=1" % server.port
errors, results = [], []


def check(name, ok):
    results.append(ok)
    print("%s  %s" % ("PASS" if ok else "FAIL", name), flush=True)


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=chrome, headless=True)
    page = browser.new_page(viewport={"width": 1280, "height": 900}, locale="fr-FR")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    shot = lambda n: page.screenshot(path=os.path.join(out, n + ".png"), full_page=True)  # noqa: E731

    page.goto(url)
    page.wait_for_function("document.querySelector('#pill-text').textContent.includes('V1.20')", timeout=15000)
    page.click('#nav button[data-tab="themes"]')
    check("Themes tab in the Screen group, French title", page.inner_text("#title") == "Thèmes de l'écran")
    page.wait_for_function("document.querySelectorAll('#theme-list .tcard img').length === 6 && "
                           "Array.from(document.querySelectorAll('#theme-list .tcard img')).every(i => i.naturalWidth === 488)",
                           timeout=15000)
    names = page.eval_on_selector_all("#theme-list .tname", "els => els.map(e => e.textContent)")
    check("gallery: Atome, Grimoire, Néon, Sakura, Studio and Terminal, with their previews", names == ["Atome", "Grimoire", "Néon", "Sakura", "Studio", "Terminal"])
    check("Apply disabled until a theme is chosen", page.is_disabled("#theme-go"))
    shot("t01_gallery")

    page.click("#theme-list .tcard >> text=Néon")
    page.wait_for_selector("#theme-screen img", timeout=60000)
    facts = page.inner_text("#theme-facts")
    check("Néon chosen: home-screen preview, pages and time listed, Apply enabled",
          "Pages" in facts and "Temps d'écriture" in facts and page.inner_text("#theme-title") == "Néon"
          and not page.is_disabled("#theme-go"))
    check("menus in the panel's language by default (Français)",
          page.get_attribute('#theme-lang button[data-tl="fr"]', "class") == "on")
    shot("t02_neon")

    pages_full = page.inner_text("#theme-facts")
    page.uncheck("#theme-gif")
    page.wait_for_function("!document.querySelector('#theme-facts').innerText.includes('%s')"
                           % pages_full.split("\n")[1], timeout=60000)
    page.wait_for_selector("#theme-screen img", timeout=60000)
    check("unticking the GIF prepares the theme again, with fewer pages",
          page.inner_text("#theme-facts") != pages_full)
    page.check("#theme-gif")
    page.wait_for_function("document.querySelector('#theme-facts').innerText.includes('%s')"
                           % pages_full.split("\n")[1], timeout=60000)
    for box in ("#theme-boot", "#theme-gif", "#theme-gif", "#theme-boot"):     # quick changes, no waiting
        page.click(box)
    page.wait_for_function("document.querySelector('#theme-facts').innerText.includes('%s') && "
                           "!document.querySelector('#theme-go').disabled" % pages_full.split("\n")[1], timeout=60000)
    check("quick changes: prepared one after the other, the last choice wins (full theme again)",
          page.inner_text("#theme-facts") == pages_full and page.is_checked("#theme-boot") and page.is_checked("#theme-gif"))

    page.click("#theme-list .tcard >> text=Grimoire")
    page.click('#theme-lang button[data-tl="en"]')
    page.wait_for_function("document.querySelector('#theme-title').textContent === 'Grimoire'", timeout=10000)
    page.wait_for_selector("#theme-screen img", timeout=60000)
    page.wait_for_function("!document.querySelector('#theme-go').disabled", timeout=60000)
    check("Grimoire with English menus chosen", page.get_attribute('#theme-lang button[data-tl="en"]', "class") == "on")
    shot("t03_grimoire_en")

    page.click("#theme-go")
    page.wait_for_selector("#overlay:not(.hidden)", timeout=10000)
    page.wait_for_function("document.querySelector('#job-steps').innerText.includes('Envoyer le GIF du thème')", timeout=30000)
    check("job window: Grimoire, the GIF step first, then the restart", page.inner_text("#job-title") == "Thème Grimoire"
          and page.inner_text("#job-steps").split("\n")[1].startswith("Envoyer le GIF du thème"))
    page.wait_for_function("document.querySelector('#job-howto').innerText.includes('Envoi du GIF')", timeout=60000)
    check("while the GIF goes: progress bar, no cancel button", page.is_visible("#job-progress")
          and not page.is_visible("#job-cancel"))
    shot("t04_job_gif")
    page.wait_for_function("document.querySelector('#job-howto').innerText.includes('Redémarre le clavier')", timeout=300000)
    check("then the restart is asked for, with the GIF step ticked",
          page.eval_on_selector("#job-steps li", "li => li.className") == "ok")
    shot("t05_job_restart")
    backend.present = False
    page.wait_for_function("document.querySelector('#job-howto').innerText.includes('Clavier débranché')", timeout=30000)
    backend.present = True
    page.wait_for_selector("#job-result.result.ok", timeout=600000)
    done = page.inner_text("#job-result")
    check("done: style message, boot animation and GIF hints", "style Grimoire" in done
          and "animation de démarrage" in done and "GIF du thème" in done)
    steps = page.eval_on_selector_all("#job-steps li", "l => l.map((li) => li.lastChild.textContent)")
    info = panel.job.item["info"]
    check("each step had its own count of pages, all sent", steps[0] == "Envoyer le GIF du thème · %d / %d pages" % ((info["gif_pages"],) * 2)
          and steps[3] == "Écrire · %d / %d pages" % ((info["screen_pages"],) * 2) and len(steps) == 5)
    shot("t06_job_done")
    page.click("#job-close")

    page.wait_for_function("document.querySelector('#theme-list').innerText.includes('sur le clavier')", timeout=10000)
    check("gallery: Grimoire marked as on the keyboard",
          "sur le clavier" in page.inner_text("#theme-list .tcard.on") or
          "sur le clavier" in page.eval_on_selector_all("#theme-list .tcard", "c => c[0].innerText"))
    shot("t07_badge")
    page.click('#nav button[data-tab="home"]')
    check("home picture tab: the theme is kept", page.is_visible("#home-theme-note")
          and "Thème Grimoire sur le clavier" in page.inner_text("#home-theme-note"))
    page.click('#nav button[data-tab="boot"]')
    check("boot animation tab: home picture = the theme's", "celle du thème Grimoire" in page.inner_text("#keep-home-text"))

    page.click('.lang button[data-lang="en"]')
    page.click('#nav button[data-tab="themes"]')
    check("English: title, descriptions and badge", page.inner_text("#title") == "Screen themes"
          and "fairy-tale" in page.inner_text("#theme-list") and "on the keyboard" in page.inner_text("#theme-list"))
    shot("t08_english")
    check("no JavaScript error in the page", not errors)
    if errors:
        print("\n".join(errors[:10]))
    browser.close()

server.shutdown()
server.server_close()
panel.close()
print("%d/%d passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
