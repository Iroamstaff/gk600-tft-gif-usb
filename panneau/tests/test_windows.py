#!/usr/bin/env python3
"""
test_windows.py - what the panel asks of Windows when the user clicks, how it stops, and how a newer version takes its place:
the shortcut on the desktop, the folder that is opened, the closing, the ZIP put over an older folder, and the tool that rehearses
all of it (try_update.py). Without a keyboard, without the network and without a browser.

The shortcut itself is written by Windows: these checks (W4) only run there, or in Wine. They write in a temporary folder, never
on the real desktop.

Usage:  python -I test_windows.py
"""

import ctypes
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
import try_update as T  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import page as pages, windows as W  # noqa: E402

results = []
work = tempfile.mkdtemp(prefix="gk600_windows_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def ask(server, method, path, token=True, **headers):
    """(status, answer), or None when nobody answers."""
    k = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    h = dict({"Host": "127.0.0.1:%d" % server.port}, **headers)
    if token:
        h["X-Token"] = server.token if token is True else token
    try:
        k.request(method, path, headers=h)
        r = k.getresponse()
        got = r.read()
        return r.status, json.loads(got) if r.getheader("Content-Type", "").startswith("application/json") else got
    except OSError:
        return None
    finally:
        k.close()


def held(folder, name):
    with open(os.path.join(folder, name), "rb") as f:
        return f.read()


def written(folder):
    return {os.path.relpath(os.path.join(d, n), folder).replace(os.sep, "/") for d, _, names in os.walk(folder) for n in names}


# ---------------------------------------------------------------- W1 three clicks, and nobody else's
kb = fake.FakeKeyboard()
usb, panel, server = fake.new_panel(kb)
ROUTES = ("/api/shortcut", "/api/update/folder", "/api/close")
asked = []
real = W.HERE, W.shortcut, W.show
W.shortcut, W.show = lambda *a: asked.append(a) or False, lambda *a: asked.append(a)
refused = [ask(server, "POST", p, token)[0] for p in ROUTES for token in (False, "x" * 32)] + [
    ask(server, "POST", p, **h)[0] for p in ROUTES for h in ({"Origin": "https://example.org"}, {"Host": "example.org"})]
check("W1 without the key of the session, or from another website: refused, and nothing is done", refused == [403] * 12 and not asked and not server.leaving, str(refused))
check("W1 a GET never does any of it", [ask(server, "GET", p)[0] for p in ROUTES] == [404] * 3 and not asked and not server.leaving)

# ---------------------------------------------------------------- W2 what is asked
r = ask(server, "POST", "/api/shortcut")
check("W2 the shortcut starts the launcher itself, with the panel's icon: both are there", r == (200, {"ok": True, "again": False}) and asked == [(os.path.join(REPO, "panneau", "GK600-Panel.bat"), os.path.join(REPO, "gk600", "app", "web", "gk600.ico"))]
      and all(os.path.isfile(p) for p in asked[0]), str((r, asked)))
W.shortcut = lambda *a: True
check("W2 there was one already: said", ask(server, "POST", "/api/shortcut") == (200, {"ok": True, "again": True}))
asked.clear()
r = ask(server, "POST", "/api/update/folder")
status = ask(server, "GET", "/api/status")[1]
check("W2 the folder that opens is the one that holds panneau/: what is in the ZIP goes there, not in a folder of its own", r == (200, {"ok": True}) and asked == [(REPO,)] and os.path.isfile(os.path.join(asked[0][0], "panneau", "GK600-Panel.bat"))
      and status["update"]["folder"] == REPO, str((r, asked, status["update"])))
check("W2 the log says it, without the name of the user that a path holds", any("shortcut on the desktop: made" in x for x in panel.lines) and any("folder was opened" in x for x in panel.lines) and not any(REPO in x for x in panel.lines), str(panel.lines[-4:]))


def no(*a):
    raise core.CoreError("the shortcut was not made: no", "shortcut")


W.shortcut = no
r = ask(server, "POST", "/api/shortcut")
check("W2 Windows says no: a code, not a crash", r[0] == 400 and r[1]["error"] == "shortcut", str(r))
W.HERE, W.shortcut, W.show = real
check("W2 the page knows whether this is Windows", status["windows"] is (os.name == "nt"))
if os.name != "nt":
    got = [ask(server, "POST", p) for p in ROUTES[:2]]
    check("W2 elsewhere: refused, with a sentence of its own", [(s, d["error"]) for s, d in got] == [(400, "windows_only")] * 2, str(got))

# ---------------------------------------------------------------- W3 how it is made
with open(W.__file__, encoding="utf-8") as f:
    source = f.read()
code = re.sub(r'""".*?"""|#[^\n]*', "", source, flags=re.S)
with open(P.__file__, encoding="utf-8") as f:
    started = set(re.findall(r"subprocess\.\w+\([^\n]*", f.read()))
check("W3 no PowerShell, no script host, no other program: Windows' own functions only", not re.search(r"powershell|wscript|cscript|subprocess|os\.system|popen|\bcmd\b|\.vbs|\.exe", code, re.I)
      and started == {'subprocess.Popen([edge, "--app=" + url, "--window-size=1180,860"])'} and set(re.findall(r"^(?:from|import) (\S+)", code, re.M)) == {"contextlib", "ctypes", "os", "uuid", "..core"}, str(started))
check("W3 no shortcut in the repository", not [n for n in written(REPO) if n.lower().endswith(".lnk") and not n.startswith(".git/")])

# ---------------------------------------------------------------- W4 the shortcut itself, read again by Windows
if os.name == "nt":
    def read_link(path):
        """What Windows understands of a shortcut."""
        text, number, pointer = ctypes.c_wchar_p, ctypes.c_int, ctypes.c_void_p
        out, value = {}, ctypes.c_int(-1)
        with W._com():
            found, other = pointer(), pointer()
            ctypes.oledll.ole32.CoCreateInstance(ctypes.byref(W._guid(W.SHELL_LINK)), None, W.IN_PROCESS, ctypes.byref(W._guid(W.I_LINK)), ctypes.byref(found))
            with W._held(found) as made:
                W._call(made, W.QUERY_INTERFACE, (pointer, ctypes.byref(W._guid(W.I_FILE))), (pointer, ctypes.byref(other)))
                with W._held(other) as file:
                    W._call(file, 5, (text, path), (number, 0))                                # IPersistFile::Load
                for name, index in (("description", 6), ("folder", 8), ("arguments", 10)):
                    b = ctypes.create_unicode_buffer(1024)
                    W._call(made, index, (text, b), (number, 1024))
                    out[name] = b.value
                b = ctypes.create_unicode_buffer(1024)
                W._call(made, 3, (text, b), (number, 1024), (pointer, None), (number, 4))         # GetPath, as it was given
                out["target"] = b.value
                b = ctypes.create_unicode_buffer(1024)
                W._call(made, 16, (text, b), (number, 1024), (pointer, ctypes.byref(value)))
                out["icon"] = (b.value, value.value)
        with open(path, "rb") as f:                        # ShowCommand, in the header of the file ([MS-SHLLINK] 2.1)
            out["show"] = int.from_bytes(f.read()[0x3C:0x40], "little")
        return out

    here = W.desktop()
    check("W4 Windows says where the desktop is", bool(here) and os.path.isdir(here), str(here))
    desk = os.path.join(work, "Bureau d’Élodie")                                              # a name like any other
    os.makedirs(desk)
    find, W.desktop = W.desktop, lambda: desk
    first, again = W.shortcut(P.LAUNCHER, pages.ICON), W.shortcut(P.LAUNCHER, pages.ICON)
    made = read_link(os.path.join(desk, "GK600 Panel.lnk"))
    check("W4 one file on the desktop, whatever its path; the second time, the same one is written again", (first, again) == (False, True) and os.listdir(desk) == ["GK600 Panel.lnk"], str((first, again, os.listdir(desk))))
    check("W4 it starts the launcher, in its folder, and nothing is added to it", os.path.normcase(made["target"]) == os.path.normcase(P.LAUNCHER) and os.path.normcase(made["folder"]) == os.path.normcase(P.HERE) and made["arguments"] == "", str(made))
    check("W4 with the panel's icon, its black window in the taskbar", os.path.normcase(made["icon"][0]) == os.path.normcase(pages.ICON) and made["icon"][1] == 0 and made["show"] == 7 and made["description"] == "GK600 Panel", str(made))
    odd = os.path.join(work, "Téléchargements & co", "panneau")
    os.makedirs(odd)
    shutil.copy(P.LAUNCHER, odd)
    W.shortcut(os.path.join(odd, "GK600-Panel.bat"), pages.ICON)
    made = read_link(os.path.join(desk, "GK600 Panel.lnk"))
    check("W4 from a folder with accents and spaces too", os.path.normcase(made["target"]) == os.path.normcase(os.path.join(odd, "GK600-Panel.bat")), str(made))
    W.desktop = lambda: os.path.join(work, "gone")
    wrong = []
    for call in (lambda: W.shortcut(P.LAUNCHER, pages.ICON), lambda: W.show(os.path.join(work, "gone"))):
        try:
            call()
            wrong.append("nothing")
        except core.CoreError as e:
            wrong.append(e.code)
    check("W4 a desktop that cannot be written, a folder that is not there: each its own code", wrong == ["shortcut", "folder"], str(wrong))
    W.desktop = find
    done = []
    ts = [threading.Thread(target=lambda i=i: done.append(W.link(os.path.join(work, "%d.lnk" % i), P.LAUNCHER, pages.ICON))) for i in range(8)]
    [t.start() for t in ts], [t.join() for t in ts]
    check("W4 from any thread, several at once: each request has its own", len(done) == 8 and all(read_link(os.path.join(work, "%d.lnk" % i))["show"] == 7 for i in range(8)))
else:
    print("----  W4 the shortcut itself: only on Windows, or in Wine")

# ---------------------------------------------------------------- W5 the panel stops
panel.job = P.Job("repair", None)
r = ask(server, "POST", "/api/close")
check("W5 not in the middle of a long write: refused, and everything goes on", r[0] == 400 and r[1]["error"] == "busy" and not server.leaving and ask(server, "GET", "/api/status")[0] == 200, str(r))
panel.job.state = "done"
quiet = len(kb.sent)
dog = threading.Thread(target=P.watchdog, args=(server,))
dog.start()
time.sleep(0.2)
check("W5 as long as nobody asks, it stays", dog.is_alive() and ask(server, "GET", "/api/ping")[0] == 200)
r, t0 = ask(server, "POST", "/api/close"), time.time()
after = [ask(server, m, p) for m, p in (("GET", "/api/status"), ("POST", "/api/job"), ("GET", "/api/ping"), ("GET", "/"))]
check("W5 closed: the page has its answer, and nothing new can begin", r == (200, {"ok": True}) and all(a is None or a[0] == 503 and a[1]["error"] == "offline" for a in after), str((r, after)))
dog.join(5)
server.server_close()
check("W5 then nobody answers any more, a second or two later", not dog.is_alive() and time.time() - t0 < 4 and ask(server, "GET", "/api/ping") is None, "%.1f s" % (time.time() - t0))
check("W5 not a word to the keyboard, and the log says who closed it", len(kb.sent) == quiet and any("closed by the user" in x for x in panel.lines), str(panel.lines[-2:]))
panel.close()

runner = os.path.join(work, "run.py")
with open(runner, "w", encoding="utf-8") as f:
    f.write("""import os, sys, time
sys.path.insert(0, %r)
import fake_keyboard as fake, gk600_panel as P
kb, real = fake.FakeKeyboard(), P.Panel
def made():
    p = real(fake.FakeUsb(kb), %r, reference=fake.REFERENCE)
    p.log_file = os.devnull
    return p
P.Panel, P.already_running, P.make_server = made, lambda port: False, lambda panel: P.Server(panel, 0)
P.open_page = lambda url: print("PAGE", url, flush=True)
P.fetch_latest = lambda: 1 / 0
sys.exit(P.main())
""" % (HERE, os.path.join(work, "state")))
run = subprocess.Popen([sys.executable, "-I", runner], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
lines = []
for line in run.stdout:
    lines.append(line.rstrip())
    if line.startswith("PAGE"):
        break
port = int(re.search(r":(\d+)/", lines[-1]).group(1))
k = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
k.request("GET", "/")
token = re.search(r'"token": "([\w-]+)"', k.getresponse().read().decode("utf-8")).group(1)
k.close()
r = ask(type("S", (), {"port": port, "token": token}), "POST", "/api/close")
try:
    rest = run.communicate(timeout=20)[0]
except subprocess.TimeoutExpired:
    run.kill()
    rest = "never stopped"
check("W5 the whole program: it ends by itself, without an error, and its black window says what comes next", r == (200, {"ok": True}) and run.returncode == 0 and "Panel stopped." in rest and "GK600-Panel.zip" in rest and REPO in rest and "Traceback" not in rest, str((r, run.returncode, rest)))

# ---------------------------------------------------------------- W6 a newer version over an older one
names = T.release_files(REPO)
git = shutil.which("git") if os.path.isdir(os.path.join(REPO, ".git")) else None
if git:
    known = subprocess.run([git, "-C", REPO, "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True).stdout.decode("utf-8").split("\0")[:-1]
    check("W6 what a release holds, as git understands .gitignore", sorted(known) == names, str(sorted(set(known) ^ set(names))[:6]))
archive = os.path.join(work, "GK600-Panel.zip")
T.make_zip(archive, REPO)                                  # like git archive, without --prefix
z = zipfile.ZipFile(archive)
top = {n.split("/")[0] for n in names}
check("W6 the ZIP holds panneau/ and gk600/ directly: no folder around them", z.namelist() == names and {"panneau", "gk600", "restauration", "README.md"} <= top and "panneau/GK600-Panel.bat" in names, str(sorted(top)))
mine = [n for n in names if n.startswith(("panneau/state/", "restauration/runtime/")) or n.endswith((".bin", ".exe", ".lnk", ".pyc")) or n == "panneau/gk600_panel.log"]
check("W6 nothing in it that belongs to the user, or that was downloaded at the first start", not mine, str(mine))
folder = os.path.join(work, "GK600-Panel-v1.1.3")          # an older one, whatever its name
z.extractall(folder)
for n in ("gk600/app/web/shell.js", "panneau/gk600_panel.py", "README.md"):
    with open(os.path.join(folder, n), "w", encoding="utf-8") as f:
        f.write("older")
os.remove(os.path.join(folder, "gk600", "app", "windows.py"))
kept = {"panneau/state/state.json": b'{"keyboard": "x"}', "panneau/state/profiles/jeu.json": b'{"format": "gk600-profile"}', "panneau/state/themes/mine/theme.json": b"{}", "panneau/state/clips/gif/rain/rain.gif": b"GIF89a",
        "panneau/gk600_panel.log": b"2026-12-27", "restauration/runtime/python/python.exe": b"MZ", "restauration/Forge gk600 tkl wireless.bin": b"\0" * 16}
for n, data in kept.items():
    os.makedirs(os.path.dirname(os.path.join(folder, n)), exist_ok=True)
    with open(os.path.join(folder, n), "wb") as f:
        f.write(data)
z.extractall(folder)
differ = [n for n in names if held(folder, n) != z.read(n)]
lost = [n for n, data in kept.items() if held(folder, n) != data]
check("W6 put over an older folder: every file is the new one, and there is no second folder", not differ and written(folder) == set(names) | set(kept), str(differ[:5]))
check("W6 profiles, names, themes, GIFs, log, Python and backup: all still there, untouched", not lost, str(lost))
z.close()

# ---------------------------------------------------------------- W7 the trial of an update (try_update.py), on a copy
trial = os.path.join(work, "trial")
os.makedirs(trial)
copy, newer = T.prepare(trial, 12345)
known = json.loads(held(copy, "panneau/state/state.json"))
check("W7 the next number, and a copy that thinks it is out", newer == "v2.0.1" and P.version_tuple(newer) > P.version_tuple(P.RELEASE) and known["update"]["latest"]["tag"] == newer and known["update"]["enabled"] and time.time() - known["update"]["checked"] < 60, str(known.get("update")))
before = held(copy, "panneau/state/state.json")
check("W7 in the copy, the ZIP comes from this PC; the real one is left alone", b'"http://127.0.0.1:12345" + ZIP' in held(copy, "gk600/app/web/update.js") and b"app.repo + ZIP" in held(REPO, "gk600/app/web/update.js"))
with zipfile.ZipFile(os.path.join(trial, "GK600-Panel.zip")) as z:
    z.extractall(copy)
check("W7 updated: the next number, its news, the address of GitHub again, and what the user has", json.loads(held(copy, T.NEWS))["release"] == newer and held(copy, "gk600/app/web/update.js") == held(REPO, "gk600/app/web/update.js") and held(copy, "panneau/state/state.json") == before)
run = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import gk600_panel as P; print(P.__version__, P.RELEASE)", os.path.join(copy, "panneau")], capture_output=True, text=True)
check("W7 and it starts with it", run.stdout.split() == [newer[1:], newer], run.stdout + run.stderr[-300:])

shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
