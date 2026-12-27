#!/usr/bin/env python3
"""
try_update.py - to try the guided update by hand, from its first click to the new start, before there is a newer version.

It makes, in a temporary folder of this PC:
  GK600-Panel/       a copy of this panel, with what you have in it (panneau/state): this is the one that will be updated
  GK600-Panel.zip    what a release holds: the same panel, with the next number

then starts the copy with its own launcher. All the rest is the real thing: the browser, the download, the Explorer, the files that are
replaced, the new start. Only the address of the ZIP is another one: it comes from this PC, not from GitHub. Your own panel does not
change, nothing is published, and the copy goes away at the end.

Do not make the shortcut of the desktop from the copy: it would lead to a folder that goes away.

Usage:  Essai-mise-a-jour.bat on Windows, once GK600-Panel.bat was started one time; or  python try_update.py
"""

import fnmatch
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.normpath(os.path.join(HERE, "..")))
import gk600_panel as P  # noqa: E402

WHERE = "/releases/latest/download/GK600-Panel.zip"        # the end of the address, in update.js
NEWS = "gk600/app/news.json"


# ---------------------------------------------------------------- what is in a release
def ignored(name, rules):
    """Does .gitignore leave this one out? The last rule that speaks of it wins."""
    out = False
    parts = name.split("/")
    for rule in rules:
        rule, keep = (rule[1:], True) if rule.startswith("!") else (rule, False)
        folder, rule = rule.endswith("/"), rule.rstrip("/")
        if "/" in rule:                                    # from the top of the repository
            hit = name.startswith(rule + "/") if folder else fnmatch.fnmatch(name, rule.replace("**/", "*"))
        else:                                              # at any depth
            hit = any(fnmatch.fnmatch(p, rule) for p in (parts[:-1] if folder else parts))
        out = not keep if hit else out
    return out


def release_files(root):
    """Every file of the repository, as in the ZIP of a release: what .gitignore names is left out."""
    with open(os.path.join(root, ".gitignore"), encoding="utf-8") as f:
        rules = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    out = []
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        out += [os.path.relpath(os.path.join(folder, n), root).replace(os.sep, "/") for n in names if n != ".git"]
    return sorted(n for n in out if not ignored(n, rules))


def make_zip(path, root, change=None):
    """The ZIP of a release: panneau/, gk600/ and the rest directly in it. change: {name: bytes}, instead of what the files hold."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in release_files(root):
            with open(os.path.join(root, n), "rb") as f:
                z.writestr(zipfile.ZipInfo.from_file(os.path.join(root, n), n), (change or {}).get(n) or f.read(), zipfile.ZIP_DEFLATED)


# ---------------------------------------------------------------- the trial
def next_one(tag):
    head, last = tag.rsplit(".", 1)
    return "%s.%d" % (head, int(last) + 1)


def prepare(folder, port):
    """The copy that will be updated, and the ZIP. Returns the copy and the number of the version to come."""
    copy, newer = os.path.join(folder, "GK600-Panel"), next_one(P.RELEASE)
    shutil.copytree(REPO, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "images", "posts", "tests"), copy_function=shutil.copyfile)
    with open(os.path.join(REPO, NEWS), encoding="utf-8") as f:
        news = json.load(f)
    news.update(release=newer, fr=["Version d’essai, faite sur ce PC par try_update.py : si tu lis ceci dans À propos, la mise à jour a marché."] + news["fr"],
                en=["Trial version, made on this PC by try_update.py: if you read this in About, the update worked."] + news["en"])
    make_zip(os.path.join(folder, "GK600-Panel.zip"), REPO, {NEWS: json.dumps(news, ensure_ascii=False, indent=1).encode("utf-8")})

    page = os.path.join(copy, "gk600", "app", "web", "update.js")       # in the copy: the ZIP of this PC, not the one of GitHub
    with open(page, encoding="utf-8") as f:
        code = f.read()
    if code.count("app.repo + ZIP") != 1:
        raise SystemExit("update.js: the address of the ZIP is not where it was")
    with open(page, "w", encoding="utf-8", newline="\n") as f:
        f.write(code.replace("app.repo + ZIP", '"http://127.0.0.1:%d" + ZIP' % port))
    state = os.path.join(copy, "panneau", "state", "state.json")
    os.makedirs(os.path.dirname(state), exist_ok=True)
    try:
        with open(state, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data["seen_release"] = P.RELEASE
    data["update"] = {"enabled": True, "checked": time.time(), "latest": {"tag": newer, "url": "%s/releases/tag/%s" % (P.REPO, newer), "name": "Essai"}}
    with open(state, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return copy, newer


class Gives(http.server.BaseHTTPRequestHandler):
    """The ZIP, at the address of a release, for this PC only."""

    def __init__(self, *args, path_of_zip, **more):
        self.path_of_zip = path_of_zip
        super().__init__(*args, **more)

    def do_GET(self):
        if self.path != WHERE:
            return self.send_error(404)
        size = os.path.getsize(self.path_of_zip)
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Disposition", 'attachment; filename="GK600-Panel.zip"')
        self.send_header("Content-Length", str(size))
        self.end_headers()
        with open(self.path_of_zip, "rb") as f:
            shutil.copyfileobj(f, self.wfile)
        print("GK600-Panel.zip : téléchargé (%d Ko). / downloaded." % (size >> 10), flush=True)

    def log_message(self, fmt, *args):
        pass


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if P.already_running(P.PORT):
        print("Le panneau est ouvert : ferme sa fenêtre, puis relance cet essai.\nThe panel is open: close its window, then start this trial again.")
        return 1
    folder = tempfile.mkdtemp(prefix="gk600_try_update_")
    gives = functools.partial(Gives, path_of_zip=os.path.join(folder, "GK600-Panel.zip"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), gives)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        print("Copie du panneau... / Copying the panel...", flush=True)
        copy, newer = prepare(folder, server.server_address[1])
        launcher = os.path.join(copy, "panneau", "GK600-Panel.bat")
        print("""
La copie s'ouvre (%s). Dans Réglages, À propos : « Mettre à jour », puis suis les trois étapes.
À la fin, relance le panneau depuis le dossier de la copie : À propos doit dire %s, et tes profils doivent être là.
Ne crée pas de raccourci depuis la copie.

The copy opens (%s). In Settings, About: "Update", then follow the three steps.
At the end, start the panel again from the folder of the copy: About must say %s, and your profiles must be there.
Do not make a shortcut from the copy.

%s
""" % (P.__version__, newer[1:], P.__version__, newer[1:], launcher), flush=True)
        if os.name == "nt":
            os.startfile(launcher)
        else:
            subprocess.Popen([sys.executable, os.path.join(copy, "panneau", "gk600_panel.py")])
        input("Quand l'essai est fini et la copie fermée : Entrée, pour l'effacer. / Once the trial is over and the copy closed: Enter, to delete it. ")
        return 0
    finally:
        server.shutdown()
        shutil.rmtree(folder, ignore_errors=True)
        if os.path.isdir(folder):
            print("À effacer à la main : / To delete by hand: %s" % folder)


if __name__ == "__main__":
    sys.exit(main())
