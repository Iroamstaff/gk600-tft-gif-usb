#!/usr/bin/env python3
"""
test_windows.py - what the panel asks of Windows when the user clicks, how it stops, and how a newer version takes its place:
the shortcut on the desktop, the folder that is opened, the closing, the ZIP put over an older folder, the tool that rehearses all
of it (try_update.py), and the window the panel gets. Without a keyboard, without the network and without a browser.

The shortcut itself is written by Windows, and so are the windows: these checks (W4, part of W8) only run there, or in Wine. They
write in a temporary folder, never on the real desktop; W8 opens a few small windows, and closes them.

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
      and started == {'subprocess.Popen([browser, "--app=" + url, "--window-size=1180,860"])'} and set(re.findall(r"^(?:from|import) (\S+)", code, re.M)) == {"contextlib", "ctypes", "os", "threading", "time", "uuid", "..core"}, str(started))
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
    check("W4 from a folder with accents and spaces too", os.path.samefile(made["target"], os.path.join(odd, "GK600-Panel.bat")), str(made))      # Windows gives the long name back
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

# ---------------------------------------------------------------- W8 the window of the panel, and the black one
places = ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")
kept = {n: os.environ.get(n) for n in places}
real = P.subprocess.Popen, P.webbrowser.open, W.browser
url, size = "http://127.0.0.1:47600/", "--window-size=1180,860"
opened = []


def opens(edge, mine, works=True):
    """What the panel starts, with Edge on this PC or not, and with that browser as the user's."""
    def start(command, **k):
        opened.append(command)
        if not works:
            raise OSError("no")
    base = os.path.join(work, "programs" if edge else "none")
    for n in places:
        os.environ[n] = base
    opened.clear()
    P.subprocess.Popen, P.webbrowser.open, W.browser = start, lambda u: opened.append(("tab", u)), lambda: mine
    P.open_page(url)
    return list(opened)


edge = os.path.join(work, "programs", "Microsoft", "Edge", "Application", "msedge.exe")
os.makedirs(os.path.dirname(edge))
open(edge, "wb").close()
chrome, other = os.path.join(work, "Google", "Chrome.EXE"), os.path.join(work, "Mozilla Firefox", "firefox.exe")
got = opens(True, chrome)
check("W8 Edge is there: a window of its own, as before", got == [[edge, "--app=" + url, size]], str(got))
got = opens(False, chrome)
check("W8 no Edge, and Chrome is the user's browser: a window of its own too", got == [[chrome, "--app=" + url, size]], str(got))
got = [opens(False, other), opens(False, "")]
check("W8 another browser, or Windows does not say: a tab, nothing is started", got == [[("tab", url)]] * 2, str(got))
got = opens(False, chrome, works=False)
check("W8 it does not start: a tab", got == [[chrome, "--app=" + url, size], ("tab", url)], str(got))
P.subprocess.Popen, P.webbrowser.open, W.browser = real
for n, v in kept.items():
    os.environ.pop(n, None)
    if v is not None:
        os.environ[n] = v
with open(P.__file__, encoding="utf-8") as f:
    source = f.read()
check("W8 the black window: the one of the launcher, by its title, and only when the panel stopped without an error", b"title " + P.CONSOLE.encode() in held(REPO, "panneau/GK600-Panel.bat")
      and re.findall(r"^.*close_console.*$", source, re.M) == ["        windows.close_console(CONSOLE)                  # after an error, it stays: it says what happened"] and "    if code == 0:\n        windows.close_console(CONSOLE)" in source)

if os.name == "nt":
    mine = W.browser()
    check("W8 Windows says which program opens the web, or nothing", mine == "" or os.path.isfile(mine), mine)
    u = W._user32()
    u.CreateWindowExW.restype = u.GetForegroundWindow.restype = ctypes.c_void_p
    u.CreateWindowExW.argtypes = (ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint) + (ctypes.c_int,) * 4 + (ctypes.c_void_p,) * 4
    u.DestroyWindow.argtypes = (ctypes.c_void_p,)
    two = [u.CreateWindowExW(0, "Static", title, 0x10CF0000, 40, 40, 300, 200, None, None, None, None) for title in ("GK600 test, folder A", "GK600 test, folder B")]

    def order():
        return [two.index(w) for w, _ in W._windows("Static") if w in two]

    front, first = u.GetForegroundWindow(), order()
    W._over(two[0])
    then = order()
    W._over(two[1])
    check("W8 a window goes over the others, and the keyboard stays where it was", sorted(first) == [0, 1] and (then, order()) == ([0, 1], [1, 0]) and u.GetForegroundWindow() == front, str((first, then, order(), front, u.GetForegroundWindow())))
    explorer, W.EXPLORER, wait, W.OPEN_ALREADY = W.EXPLORER, "Static", W.OPEN_ALREADY, 2
    others = {w for w, _ in W._windows("Static")} - set(two)
    W._bring(others | {two[1]}, "nothing")
    new = order()
    W._bring(others | set(two), "folder B")
    check("W8 the folder that was just opened is the one; if it was open already, the one of that name", (new, order()) == ([0, 1], [1, 0]), str((new, order())))
    W.EXPLORER, W.OPEN_ALREADY = explorer, wait
    [u.DestroyWindow(w) for w in two]

    # like the launcher: a black window with a title, the panel in it, then something that lasts (here a few seconds, there a key)
    seen, said = os.path.join(work, "seen.txt"), os.path.join(work, "said.txt")
    with open(os.path.join(work, "in_console.py"), "w", encoding="utf-8") as f:
        f.write("""import ctypes, sys
sys.path.insert(0, %r)
from gk600.app import windows as W
k = ctypes.WinDLL("kernel32")
k.GetConsoleWindow.restype = ctypes.c_void_p
with open(%r, "w", encoding="utf-8") as f:
    f.write(W._named(W._user32(), k.GetConsoleWindow())[0])
done = W.close_console(sys.argv[1])                        # when it closes, this program goes with it
with open(%r, "w", encoding="utf-8") as f:
    f.write(str(done))
""" % (REPO, seen, said))

    def black(title, show):
        """(the class of the black window, what close_console() answered, whether that window is still there)"""
        bat = os.path.join(work, "black.bat")
        with open(bat, "w", encoding="ascii") as f:
            f.write('@echo off\ntitle %s\n"%s" -I "%s" "%s"\nping -n 5 127.0.0.1 >nul\nexit 0\n' % (P.CONSOLE, sys.executable, os.path.join(work, "in_console.py"), title))
        for path in (seen, said):
            if os.path.exists(path):
                os.remove(path)
        look = subprocess.STARTUPINFO()
        look.dwFlags, look.wShowWindow = subprocess.STARTF_USESHOWWINDOW, show
        p = subprocess.Popen([bat], creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=look)
        for _ in range(100):
            if os.path.exists(said) or p.poll() is not None:
                break
            time.sleep(0.1)
        time.sleep(1.5)
        stays = p.poll() is None
        p.wait(20)
        return tuple(held(work, os.path.basename(path)).decode() if os.path.exists(path) else None for path in (seen, said)) + (stays,)

    got = black(P.CONSOLE, 7)
    if got[0] == "ConsoleWindowClass":
        check("W8 the black window that the shortcut left in the taskbar closes with the panel: nothing waits for a key", got[1] != "False" and not got[2], str(got))
        got = black("another program", 7), black(P.CONSOLE, 4)
        check("W8 another program's window, or one that can be seen: it stays", [x[1:] for x in got] == [("False", True)] * 2, str(got))
    else:
        print("----  W8 the black window: Wine's is another one  %s" % (got,))
else:
    check("W8 elsewhere there is nothing to close, and nothing to say about a browser", W.close_console(P.CONSOLE) is False and W.browser() == "")
    print("----  W8 the windows themselves: only on Windows, or in Wine")

shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
