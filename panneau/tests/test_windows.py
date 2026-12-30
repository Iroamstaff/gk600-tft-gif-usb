#!/usr/bin/env python3
"""
test_windows.py - what the panel asks of Windows when the user clicks, how it starts and stops, and how a newer version takes its place:
the shortcut on the desktop, the folder that is opened, the closing, a second start, the ZIP put over an older folder, the tool that
rehearses all of it (try_update.py), the window the panel gets, and what a panel that was cut short leaves in TEMP. Then the panel
without its window, as long as a live feature is turned on: the icon beside the clock, its menu, how it ends. Without a keyboard,
without the network and without a browser.

The shortcut itself is written by Windows, and so are the windows: these checks (W4, part of W8, W11) only run there, or in Wine. They
write in a temporary folder, never on the real desktop; W8 opens a few small windows, and closes them; W11 puts an icon beside the
clock for a few seconds.

Usage:  python -I test_windows.py
"""

import contextlib
import ctypes
import http.client
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import fake_ff13 as mod  # noqa: E402
import fake_keyboard as fake  # noqa: E402
import gk600_panel as P  # noqa: E402
import try_update as T  # noqa: E402
from gk600 import core  # noqa: E402
from gk600.app import page as pages, windows as W  # noqa: E402
from gk600.features.audio import feature as audio, sensor  # noqa: E402

results = []
work = tempfile.mkdtemp(prefix="gk600_windows_")


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""), flush=True)


def ask(server, method, path, token=True, body=None, **headers):
    """(status, answer), or None when nobody answers."""
    k = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    h = dict({"Host": "127.0.0.1:%d" % server.port}, **headers)
    if token:
        h["X-Token"] = server.token if token is True else token
    try:
        k.request(method, path, body, headers=h)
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
check("W2 the log says it, without the name of the user that a path holds", [x[9:] for x in panel.lines if "keyboard" not in x] == ["shortcut on the desktop: made", "shortcut on the desktop: written again", "the panel's folder was opened, for an update"] and not any(REPO in x for x in panel.lines), str(panel.lines[-4:]))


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
gone = []
for token, h in ((server.token, {"Origin": "https://example.org"}), (server.token, {"Host": "example.org"}), ("x" * 32, {}), ("", {}), ("é" * 32, {}), (server.token, {})):
    said = ask(server, "POST", "/api/bye", False, token.encode("utf-8"), **h)
    gone.append((said[0], server.bye_at is not None))
back = ask(server, "GET", "/api/status", False)[0], server.bye_at is not None, ask(server, "GET", "/api/status")[0], server.bye_at is None
check("W5 the page says that it is closed, with its key and from here; one that comes back (F5) is there again", gone == [(204, False)] * 5 + [(204, True)] and back == (403, True, 200, True), str((gone, back)))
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



def stops(bye=None, seen=0, leaving=False, busy=0, lasts=400, icon=None):
    """The second at which the panel stops by itself, on a clock that nobody waits for; None: not in that time. bye: when its page said
    that it was closed; seen: when it was last heard; busy: a long write goes on until then; icon: there is one beside the clock until then."""
    class Enough(Exception):
        pass

    now, stopped = [0], []

    def sleep(s):
        now[0] += s
        if now[0] > lasts:
            raise Enough

    job = type("Job", (), {"active": property(lambda _: now[0] < busy)})()
    P.time = types.SimpleNamespace(**dict(vars(time), sleep=sleep, monotonic=lambda: now[0]))
    try:
        P.watchdog(types.SimpleNamespace(panel=types.SimpleNamespace(job=job if busy else None), leaving=leaving, bye_at=bye, last_seen=seen, shutdown=lambda: stopped.append(now[0])),
                   *[lambda: now[0] < icon] * (icon is not None))
    except Enough:
        pass
    finally:
        P.time = time
    return stopped[0] if stopped else None


got = stops(bye=10, seen=10), stops(seen=20), stops(seen=20, lasts=320), stops(leaving=True)
check("W5 its page is closed: a few seconds, in case it comes back; no page at all: five minutes; asked: at once", got == (17, 321, None, 1), str(got))
got = stops(bye=10, seen=10, busy=50), stops(leaving=True, busy=50), stops(busy=390), stops(busy=500)
check("W5 never in the middle of a long write, whatever happens to its page; afterwards, yes", got == (50, 50, 390, None), str(got))

usb, panel, server = fake.new_panel(fake.FakeKeyboard())


def answered(*parts):
    """What the panel makes of a program that answers this to its question, piece by piece."""
    with socket.create_server(("127.0.0.1", 0)) as there:
        def speak():
            k = there.accept()[0]
            try:
                k.recv(1000)
                for part in parts:
                    k.sendall(part)
                    time.sleep(0.2)
            except OSError:                                # nobody listens any more
                pass
            k.close()

        t = threading.Thread(target=speak)
        t.start()
        said = P.already_running(there.getsockname()[1])
        t.join(10)
        return said


head = b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n\r\n"
got = P.already_running(server.port), answered(head, b'{"app": "gk600-panel"}'), answered(head + b"something else")
check("W5 a panel that runs is known, even when its answer comes in two pieces; another program is not one", got == (True, True, False), str(got))
other = socket.create_server(("127.0.0.1", 0))             # a program that listens, and says nothing
port, t0 = other.getsockname()[1], time.time()
got = P.already_running(port), P.make_server(panel, port)
check("W5 the port is taken by something else, even silent: another one", got[0] is False and time.time() - t0 < 5 and got[1].port != port and got[1].port > 1023 and got[1].panel is panel, str((got[0], got[1].port, port)))
got[1].server_close()
other.close()
with socket.create_server(("127.0.0.1", 0)) as other:      # one that nobody used: what was just closed stays taken for a while
    port = other.getsockname()[1]
got = P.already_running(port), P.make_server(panel, port)
check("W5 nobody there: its own port", got[0] is False and got[1].port == port, str((got[0], got[1].port, port)))
got[1].server_close()
real, pages_open, out = (P.Panel, P.already_running, P.open_page), [], io.StringIO()
P.Panel, P.already_running, P.open_page = None, lambda port: port == P.PORT, pages_open.append
with contextlib.redirect_stdout(out):
    code = P.main()
P.Panel, P.already_running, P.open_page = real
check("W5 started a second time: the page of the one that runs, and no second panel", code == 0 and pages_open == ["http://127.0.0.1:47600/"] and "already running" in out.getvalue(), str((code, pages_open, out.getvalue())))
r = ask(server, "POST", "/api/features/settings/read", body="{}")
server.shutdown()
server.server_close()
held_open = [w.closed for w in usb.watches]
panel.close()
check("W5 closed, it lets go of the keyboard it had read", r[0] == 200 and held_open == [False] and usb.watches[0].closed, str((r, held_open, [w.closed for w in usb.watches])))

runner = os.path.join(work, "run.py")                      # the whole program, on a fake keyboard. TEMP, for it, is the folder given: it cleans up there
with open(runner, "w", encoding="utf-8") as f:
    f.write("""import os, sys, tempfile, time
sys.path.insert(0, %r)
import fake_ff13, fake_keyboard as fake, gk600_panel as P
kb, real = fake_ff13.Modified() if "live" in sys.argv else fake.FakeKeyboard(version=0x0117, clock=True), P.Panel
tempfile.tempdir, P.windows.HERE = sys.argv[1], True
P.windows.when_closed, P.windows.language = lambda fn: None, lambda: "fr"
def made():
    p = real(fake.FakeUsb(kb), %r, reference=fake.REFERENCE)
    p.log_file = os.devnull
    return p
P.Panel, P.already_running, P.make_server = made, lambda port: False, lambda panel: P.Server(panel, 0)
P.open_page = lambda url: print("PAGE", url, flush=True)
P.fetch_latest = lambda: 1 / 0


class Icon:                                                # stands for the one beside the clock. "quit" on its input: the user clicks on that
    def __init__(self, icon, title, menu, choose, ending):
        self.shown, self.choose = True, choose
        P.threading.Thread(target=self.hears, daemon=True).start()
        print("ICON", flush=True)

    def hears(self):
        for line in sys.stdin:
            self.choose(line.strip())

    def tell(self):
        pass

    def close(self, wait=0.0):
        if self.shown:
            print("ICON GONE, band %%s" %% kb.mic, flush=True)
        self.shown = False


from gk600.features.audio import feature, sensor


class Sound:                                               # a microphone, open
    read, close = lambda self: sensor.Reading(1, "x", 40, False), lambda self: None


P.windows.Tray, feature.follow = Icon, Sound
code = P.main()
print("CODE", code, "band", getattr(kb, "mic", 0), flush=True)
sys.exit(code)
""" % (HERE, os.path.join(work, "state")))


def program(place, *more):
    """(the program, once its page is there; what its page would ask it with, and what its black window said until then)"""
    run, said = subprocess.Popen([sys.executable, "-I", runner, place, *more], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8"), []
    for line in run.stdout:
        said.append(line)
        if line.startswith("PAGE"):
            break
    port = int(re.search(r":(\d+)/", said[-1]).group(1))
    k = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    k.request("GET", "/")
    token = re.search(r'"token": "([\w-]+)"', k.getresponse().read().decode("utf-8")).group(1)
    k.close()
    return run, type("S", (), {"port": port, "token": token, "said": "".join(said[:-1])})


def finished(run):
    """What it still said."""
    try:
        return run.communicate(timeout=20)[0]
    except subprocess.TimeoutExpired:
        run.kill()
        return "never stopped"


def soon(test):
    for _ in range(100):
        if test():
            return True
        time.sleep(0.1)
    return False


alone = os.path.join(work, "alone")
os.makedirs(alone)
run, there = program(alone)
address = "http://127.0.0.1:%d/" % there.port
found = soon(lambda: ask(there, "GET", "/api/status")[1]["keyboard"])
log = lambda: [x[9:] for x in ask(there, "GET", "/api/log")[1]["lines"]]  # noqa: E731
by_itself = soon(lambda: "new version check failed (ignored): division by zero" in log() and any(x.startswith("clock: ") for x in log()))
check("W5 the whole program: its black window says where the page is and has to stay open; by itself, it greets its keyboard and asks once about a newer version", found and by_itself and "GK600 panel %s: %s" % (P.__version__, address) in there.said
      and "Garde cette fenêtre ouverte" in there.said and "Keep this window open" in there.said and "panel %s started on %s" % (P.__version__, address) in log() and sum("new version" in x for x in log()) == 1, str((found, there.said, log())))
r = ask(there, "POST", "/api/close")
rest = finished(run)
check("W5 the whole program: it ends by itself, without an error, and its black window says what comes next", r == (200, {"ok": True}) and run.returncode == 0 and "CODE 0" in rest and "Panel stopped." in rest and "GK600-Panel.zip" in rest and REPO in rest and "Traceback" not in rest, str((r, run.returncode, rest)))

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

real = W._windows, W._over, W.time, W._com, W.HERE, getattr(os, "startfile", None)


def brought(before, name, *shown):
    """(the window that is put over the others, after how long). before: the ones that were there; shown: what there is to see each time
    it looks, and so on: [(window, title)], the one in front first."""
    waited, put = [0], []
    W._windows, W._over = lambda kind: shown[min(waited[0], len(shown)) - 1] if kind == "CabinetWClass" else None, put.append
    W.time = types.SimpleNamespace(sleep=lambda s: waited.__setitem__(0, waited[0] + round(s * 10)))
    W._bring(set(before), name)
    return put, waited[0] / 10


old = [(1, "Images"), (2, "GK600-Panel-v2.0.0"), (3, "GK600-Panel-v2.0.0 (1)")]
got = brought([1, 2, 3], "GK600-Panel-v2.0.0", old, old, [(9, "Explorateur de fichiers")] + old, old)
check("W8 the folder's window goes over the others as soon as it is there, whatever its title is by then", got == ([9], 0.3), str(got))
got = brought([1, 2, 3], "GK600-Panel-v2.0.0", old), brought([1, 2, 3], "GK600-Panel-v2.0.0", [old[0], old[2], old[1]])
check("W8 it was open already: no other window comes, and after a second and a half it is the one of that name, the one in front if there are two", got == (([2], 1.6), ([3], 1.6)), str(got))
got = brought([1], "GK600-Panel-v2.0.0", old[:1]), brought([], "GK600-Panel-v2.0.0", [])
check("W8 nothing comes in five seconds: nothing is moved", got == (([], 5.0), ([], 5.0)), str(got))
done, W._com, W.HERE = [], contextlib.nullcontext, True
os.startfile = lambda path: done.append(path)              # only Windows has it
W._windows, W._over, W.time = lambda kind: old[:2] if not done else [(9, "")] + old[:2], lambda window: done.append((window, threading.current_thread().daemon)), types.SimpleNamespace(sleep=lambda s: None)
W.show(os.path.join(work, "GK600 Panel"))
for _ in range(50):
    if len(done) > 1:
        break
    time.sleep(0.1)
check("W8 the folder is opened as a folder: a program of that name beside it cannot start instead; the panel does not wait for its window", done == [os.path.join(work, "GK600 Panel") + os.sep, (9, True)], str(done))
W._windows, W._over, W.time, W._com, W.HERE = real[:5]
if real[5]:
    os.startfile = real[5]
else:
    del os.startfile

if os.name == "nt":
    mine, wine = W.browser(), hasattr(ctypes.WinDLL("ntdll"), "wine_get_version")
    check("W8 Windows says which program opens the web, or nothing", mine.lower().endswith("winebrowser.exe") if wine else mine == "" or os.path.isfile(mine), mine)
    u = W._user32()
    u.CreateWindowExW.restype = u.GetForegroundWindow.restype = ctypes.c_void_p
    u.CreateWindowExW.argtypes = (ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint) + (ctypes.c_int,) * 4 + (ctypes.c_void_p,) * 4
    u.DestroyWindow.argtypes = (ctypes.c_void_p,)
    u.GetWindowRect.argtypes = (ctypes.c_void_p,) * 2
    made = [u.CreateWindowExW(0, kind, "GK600 test, " + title, look, 40, 40, 300, 200, None, None, None, None) for kind, title, look in (
        ("Static", "folder A", 0x10CF0000), ("Static", "folder B", 0x10CF0000), ("Static", "hidden", 0x00CF0000), ("Button", "of another class", 0x10CF0000))]
    two = made[:2]

    def order():
        return [two.index(w) for w, _ in W._windows("Static") if w in two]

    def places():
        r = (ctypes.c_int * 4)()
        return [u.GetWindowRect(w, r) and list(r) for w in two]

    titles = sorted(title for _, title in W._windows("Static") if title.startswith("GK600 test"))
    check("W8 the windows of a class: the ones that can be seen, with their titles", titles == ["GK600 test, folder A", "GK600 test, folder B"], str(titles))
    front, first, where = u.GetForegroundWindow(), order(), places()
    W._over(two[0])
    then = order()
    W._over(two[1])
    check("W8 a window goes over the others, where it is and as it is, and the keyboard stays where it was", sorted(first) == [0, 1] and (then, order()) == ([0, 1], [1, 0]) and places() == where and u.GetForegroundWindow() == front,
          str((first, then, order(), where, places(), front, u.GetForegroundWindow())))
    explorer, W.EXPLORER, wait, W.OPEN_ALREADY = W.EXPLORER, "Static", W.OPEN_ALREADY, 2
    others = {w for w, _ in W._windows("Static")} - set(two)
    W._bring(others | {two[1]}, "nothing")
    new = order()
    W._bring(others | set(two), "folder B")
    check("W8 the folder that was just opened is the one; if it was open already, the one of that name", (new, order()) == ([0, 1], [1, 0]), str((new, order())))
    W.EXPLORER, W.OPEN_ALREADY = explorer, wait
    [u.DestroyWindow(w) for w in made]

    # like the launcher: a black window with a title, the panel in it, then something that lasts (here a few seconds, there a key)
    seen, said = os.path.join(work, "seen.txt"), os.path.join(work, "said.txt")
    with open(os.path.join(work, "in_console.py"), "w", encoding="utf-8") as f:
        f.write("""import ctypes, sys
sys.path.insert(0, %r)
from gk600.app import windows as W
k = ctypes.WinDLL("kernel32")
k.GetConsoleWindow.restype = ctypes.c_void_p
W.CONSOLE = sys.argv[2]
with open(%r, "w", encoding="utf-8") as f:
    f.write(W._named(W._user32(), k.GetConsoleWindow())[0])
done = W.close_console(sys.argv[1])                        # when it closes, this program goes with it
with open(%r, "w", encoding="utf-8") as f:
    f.write(str(done))
""" % (REPO, seen, said))

    def black(title, show, kind=W.CONSOLE):
        """(the class of the black window, what close_console() answered, whether that window is still there)"""
        bat = os.path.join(work, "black.bat")
        with open(bat, "w", encoding="ascii") as f:
            f.write('@echo off\ntitle %s\n"%s" -I "%s" "%s" "%s"\nping -n 5 127.0.0.1 >nul\nexit 0\n' % (P.CONSOLE, sys.executable, os.path.join(work, "in_console.py"), title, kind))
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
    elif wine:                                             # its black window is of another class, and stays as long as a program runs in it
        got = got, black(P.CONSOLE, 7, got[0]), black("another program", 7, got[0]), black(P.CONSOLE, 4, got[0])
        check("W8 a black window like the launcher's, in the taskbar, is asked to close; one of another class or title, or one that can be seen, is not", [x[1] for x in got] == ["False", "True", "False", "False"], str(got))
    else:
        print("----  W8 the black window: not the one of the launcher on this PC  %s" % (got,))
else:
    check("W8 elsewhere there is nothing to close, and nothing to say about a browser", W.close_console(P.CONSOLE) is False and W.browser() == "")
    print("----  W8 the windows themselves: only on Windows, or in Wine")

# ---------------------------------------------------------------- W9 what a panel leaves in TEMP
place, usual = os.path.join(work, "temp"), tempfile.tempdir
os.makedirs(place)


def left():
    return sorted(n for n in os.listdir(place) if n.startswith(P.WORK))


cut, _ = program(place)
one = left()
cut.kill()                                                 # what Windows does when its black window is closed
cut.communicate()
after = left()
again, there = program(place)
check("W9 a panel that is cut short cannot delete its folder; the next one does", len(one) == 1 and after == one and soon(lambda: len(left()) == 1 and left() != one), str((one, after, left())))
ask(there, "POST", "/api/close")
finished(again)
check("W9 one that is closed leaves nothing", left() == [], str(left()))

tempfile.tempdir = place
usb, live, server = fake.new_panel(fake.FakeKeyboard())    # it is running, and Windows knows it: a file of its folder is open
tempfile.tempdir = usual
mine, remove = left(), os.remove
for name, held_open, age in (("dead", True, 0), ("older", False, 2 * P.OLD_S), ("begins", False, 0)):
    folder = os.path.join(place, P.WORK + name)
    os.makedirs(os.path.join(folder, "deeper"))
    for n in ("a.gif",) + (P.IN_USE,) * held_open:
        open(os.path.join(folder, n), "wb").close()
    os.utime(folder, (time.time() - age,) * 2)
os.makedirs(os.path.join(place, "gk600_theirs"))           # somebody else's, and old: never
os.utime(os.path.join(place, "gk600_theirs"), (time.time() - 9 * P.OLD_S,) * 2)
open(os.path.join(place, P.WORK + "file"), "wb").close()


def as_windows(path, **more):
    if path == live._in_use.name:
        raise PermissionError(13, "in use", path)
    remove(path, **more)


here, there = W.HERE, len(os.listdir(place))
W.HERE, tempfile.tempdir = False, place
second = P.Panel(fake.FakeUsb(), os.path.join(work, "second"), reference=fake.REFERENCE)
second.log_file = os.devnull
second.sweep()
nothing = len(os.listdir(place)) == there + 1 and not second.lines
W.HERE, os.remove = True, remove if os.name == "nt" else as_windows
second.sweep()
W.HERE, os.remove, tempfile.tempdir = here, remove, usual
kept = sorted(n for n in os.listdir(place) if not n.startswith("gk600_state_"))
check("W9 only what is ours, and dead: not its own folder, nor the one of a panel that runs or that is just starting, nor anything else", len(mine) == 1 and kept == sorted(mine + [os.path.basename(second.work), P.WORK + "file", P.WORK + "begins", "gk600_theirs"])
      and all(os.path.isfile(os.path.join(p.work, P.IN_USE)) for p in (live, second)), str(kept))
check("W9 the log says how many; elsewhere than on Windows, nothing is looked at", nothing and [x[9:] for x in second.lines] == ["2 working folders of a panel that was cut short: deleted"], str(second.lines))
second.close()
server.shutdown()
server.server_close()
live.close()

# ---------------------------------------------------------------- W10 the panel without its window
FF13 = {"enabled": True, "show_volume": False}


class Icon:
    """Stands for windows.Tray: what the panel asks of it, and nothing on the screen."""
    made = []

    def __init__(self, icon, title, menu, choose, ending):
        self.icon, self.title, self.menu, self.choose, self.ending = icon, title, menu, choose, ending
        self.shown, self.told, self.closed = True, 0, False
        Icon.made.append(self)

    def tell(self):
        self.told += 1

    def close(self, wait=0.0):
        self.shown, self.closed = False, True


class Sound:
    """Stands for the sound of this PC: a microphone, open."""

    def read(self):
        return sensor.Reading(1, "speakers", 40, False)

    def close(self):
        pass


def background(kb, here=True, **given):
    """(usb, panel, server, what was opened), a panel whose icon is not a real one. The language of Windows is French here."""
    done = []
    W.language, audio.follow = lambda: "fr", Sound
    usb, panel, server = fake.new_panel(kb, thread=True, **given)
    soon(lambda: not panel.session.asking("base"))
    panel.background.make = Icon if here else None
    panel.background.start(lambda: done.append("open"), lambda: server.leave(update=False))
    Icon.made.clear()
    return usb, panel, server, done


def over(panel, server):
    server.shutdown()
    server.server_close()
    panel.close()


language, closed, W.when_closed = W.language, W.when_closed, lambda fn: guards.append(fn)
guards = []
kb = mod.Modified()
usb, panel, server, done = background(kb)
fresh = panel.background.icon, panel.background.stays, ask(server, "GET", "/api/status")[1]["background"], [t.name for t in threading.enumerate() if t.name.startswith(("tray", "live"))]
got = stops(bye=10, seen=10, icon=0), stops(seen=20, icon=0), stops(bye=10, seen=10)
check("W10 no live feature is turned on: no icon, no thread, and the panel stops as version 2.0.0 does", fresh == (None, False, {"on": False, "paused": False, "tray": False, "lang": "fr"}, []) and not guards and got == (17, 321, 17), str((fresh, got)))
r = ask(server, "POST", "/api/features/audio/set", body=json.dumps({"data": FF13}))
icon = panel.background.icon
check("W10 one is turned on: the icon is there, with the panel's picture and its words in French", r[0] == 200 and len(Icon.made) == 1 and icon.icon == pages.ICON and os.path.isfile(icon.icon) and icon.title() == "GK600 Panel\nWidgets actifs sur l’écran du clavier"
      and icon.menu() == [("open", "Ouvrir le panneau", True), None, ("pause", "Mettre les widgets en pause", True), None, ("quit", "Quitter", True)] and ask(server, "GET", "/api/status")[1]["background"] == {"on": True, "paused": False, "tray": True, "lang": "fr"}, str(icon and icon.menu()))
check("W10 ... and the black window, closed by hand, does not leave ON AIR behind", guards == [panel.background.finish] and icon.ending == panel.background.finish)
got = stops(bye=10, seen=10, icon=500), stops(seen=20, icon=500), stops(leaving=True, icon=500), stops(bye=10, seen=10, busy=30, icon=500)
check("W10 as long as it is there, a page that is closed does not stop the panel; the user does", got == (None, None, 1, None), str(got))
got = stops(bye=10, seen=10, icon=100), stops(seen=10, icon=350), stops(seen=340, icon=350, lasts=500)
check("W10 it goes: a page that was closed long ago has a few seconds from then on; one that is open, as long as before", got == (106, 356, None), str(got))
soon(lambda: kb.mic == 1)
on, told = kb.mic, icon.told
icon.choose("pause")
paused = soon(lambda: kb.mic == 0), panel.background.info()["paused"], icon.title().split("\n")[1], icon.menu()[2], icon.told > told, panel.background.stays
icon.choose("pause")
check("W10 paused from its menu: the band goes, the icon stays and says so; then it comes back", on == 1 and paused == (True, True, "Widgets en pause", ("pause", "Reprendre les widgets", True), True, True) and soon(lambda: kb.mic == 1) and not panel.board.widgets.paused, str((on, paused)))
icon.choose("open")
panel.session.task, was = P.Job("repair", None), done[:]
grey = icon.menu()[-1]
icon.choose("quit")
check("W10 a click opens the window; no way out in the middle of a long write", was == ["open"] and grey == ("quit", "Quitter", False) and not server.leaving and any("the icon beside the clock: a long write" in x for x in panel.lines), str((was, grey, panel.lines[-1])))
panel.session.task = None
icon.choose("nothing")                                     # whatever happens in it, the icon stays
r = [ask(server, "POST", "/api/background", body=json.dumps(b)) for b in ({"lang": "en"}, {"lang": "de"}, {"paused": 1}, {"paused": "x"}, {})]
english = icon.menu()[0][1], icon.title()
kept = json.load(open(panel.state.path, encoding="utf-8"))
check("W10 the page says which language it speaks: kept, and the menu speaks it too. Anything else is refused", [x[0] for x in r] == [200, 400, 400, 400, 200] and english == ("Open the panel", "GK600 Panel\nWidgets on the keyboard’s screen") and kept["background"] == {"lang": "en"} and any("internal error" in x for x in panel.lines), str((r, english)))
refused = [ask(server, "POST", "/api/background", token, **h)[0] for token, h in ((False, {}), ("x" * 32, {}), (True, {"Origin": "https://example.org"}), (True, {"Host": "example.org"}))]
check("W10 never without the key of the session, nor from another website, nor by a GET", refused == [403] * 4 and ask(server, "GET", "/api/background")[0] == 404, str(refused))
panel.board.set("audio", {"enabled": False})
check("W10 turned off: the icon goes at once, and nothing is waited for any more", icon.closed and panel.background.icon is None and not panel.background.stays and guards[-1] is None and soon(lambda: kb.mic == 0))
panel.board.set("audio", {"enabled": True})
again = panel.background.icon
usb.plug(fake.FakeKeyboard(version=0x0120))
panel.session.look()
gone = soon(lambda: again.closed)
usb.plug()
panel.session.look()
none = soon(lambda: panel.background.stays)
usb.plug(kb)
panel.session.look()
check("W10 a GK600 as MSI sells it is on the cable: nothing to show, no icon; no keyboard for now: it waits for it", again is not icon and gone and none and soon(lambda: kb.mic == 1) and panel.background.stays)
again = panel.background.icon
again.shown = False
check("W10 the taskbar does not take it: nobody could close such a panel, so it does not stay", not panel.background.stays)
again.shown = True
again.choose("quit")
check("W10 Quit: the panel is closed, and this is not for an update", server.leaving and not server.update and panel.lines[-1].endswith("closed by the user") and ask(server, "GET", "/api/status")[0] == 503)
over(panel, server)
check("W10 ... the band and the icon are gone", kb.mic == 0 and again.closed and not kb.faults, str(kb.faults))
usb, panel, server, done = background(mod.Modified(), here=False)
panel.board.set("audio", {"enabled": True})
check("W10 on another system there is no icon: the band works as long as the window is open", panel.background.icon is None and not panel.background.stays and soon(lambda: usb.plugged[0].mic == 1))
over(panel, server)
usb, panel, server, done = background(mod.Modified())
panel.board.set("audio", {"enabled": True})
soon(lambda: usb.plugged[0].mic == 1)
panel.background.finish()                                  # what Windows calls when the black window is closed
check("W10 the black window is closed by hand: the band, the icon and the working folder go before Windows ends the program", usb.plugged[0].mic == 0 and Icon.made[-1].closed and not os.path.exists(panel.work))
over(panel, server)

real, brought, opened_pages = (W.front, P.open_page), [], []
usb, panel, server = fake.new_panel(fake.FakeKeyboard())
W.front, P.open_page = lambda titles: brought.append(titles) or there_is[0], opened_pages.append
got = []
for there_is, bye, heard in (([True], None, 1), ([False], None, 1), ([True], 1.0, 1), ([True], None, 80)):
    brought.clear(), opened_pages.clear()
    server.bye_at, server.last_seen = bye, time.monotonic() - heard
    P.show_page(server)
    got.append((len(brought), opened_pages[:]))
W.front, P.open_page = real
url = ["http://127.0.0.1:%d/" % server.port]
check("W10 the window that is open comes to the front; there is none, or its page has not been heard for a while: a new one", got == [(1, []), (1, url), (0, url), (0, url)], str(got))
check("W10 it is found by its title, in both interfaces", b"document.title = `" + P.TITLES[0].encode() in held(REPO, "gk600/app/web/shell.js") and b'document.title = "' + P.TITLES[1].encode() in held(REPO, "panneau/web/index.html"))
server.shutdown()
server.server_close()
panel.close()
W.language, W.when_closed = language, closed

place = os.path.join(work, "stays")
os.makedirs(place)


def live(there, **data):
    return soon(lambda: ask(there, "GET", "/api/status")[1]["features"]["audio"]["status"] in ("off", "running", "paused")) and ask(there, "POST", "/api/features/audio/set", body=json.dumps({"data": data}))[0]


def shut(there):
    """Its window is closed."""
    k = http.client.HTTPConnection("127.0.0.1", there.port, timeout=10)
    k.request("POST", "/api/bye", there.token, {"Host": "127.0.0.1:%d" % there.port})
    k.getresponse().read()
    k.close()


run, there = program(place, "live")
codes = live(there, enabled=True)
shut(there)
time.sleep(9)
stays = run.poll()
run.stdin.write("quit\n")
run.stdin.flush()
t0, rest = time.time(), finished(run)
check("W10 the whole program: its window is closed, it stays; Quit: it ends without an error, says nothing of an update, and leaves nothing", codes == 200 and stays is None and time.time() - t0 < 6 and run.returncode == 0 and "ICON\n" in rest and "ICON GONE, band 0" in rest and "CODE 0 band 0" in rest
      and "Panel stopped." in rest and "GK600-Panel.zip" not in rest and "Traceback" not in rest and os.listdir(place) == [], str((codes, stays, run.returncode, rest, os.listdir(place))))
run, there = program(place, "live")                        # started again: it remembers that the feature is on
first = soon(lambda: ask(there, "GET", "/api/status")[1]["background"]["tray"])
shut(there)
time.sleep(1)
off = live(there, enabled=False)
shut(there)
t0, rest = time.time(), finished(run)
took = time.time() - t0
check("W10 the whole program, started again: the icon is there at once; the feature is turned off with the window closed: it ends by itself a few seconds later", first and off == 200 and 4 < took < 10 and run.returncode == 0 and "ICON GONE" in rest and "Traceback" not in rest and os.listdir(place) == [], str((first, off, took, rest)))

# ---------------------------------------------------------------- W11 the icon itself
if os.name == "nt":
    chosen, words = [], ["GK600 Panel\ntest"]
    items = [("open", "Ouvrir", True), None, ("quit", "Quitter", False)]
    icon = W.Tray(pages.ICON, lambda: words[0], lambda: items, chosen.append, lambda: chosen.append("ending"))
    there = soon(lambda: icon.shown)
    u = W._user32()
    u.IsWindow.argtypes, window = (ctypes.c_void_p,), icon._window
    check("W11 the icon is beside the clock, with the panel's picture", there and bool(icon._picture) and u.IsWindow(window) and not u.IsWindowVisible(window))

    def touch(what, x=10, y=10):
        """What the taskbar tells its window when the user does that on the icon."""
        u.PostMessageW(window, W.TOUCHED, ctypes.c_void_p(x | y << 16), ctypes.c_void_p(what | 1 << 16))

    for what in (W.CHOSEN, W.CHOSEN, W.TWICE):
        touch(what)
    time.sleep(0.5)
    twice = chosen[:]
    time.sleep(1.2)
    touch(W.BY_KEY)
    time.sleep(0.5)
    check("W11 a double click chooses the first entry once; the keyboard does it too", (twice, chosen) == (["open"], ["open"] * 2), str((twice, chosen)))
    touch(W.ASKED, 200, 200)
    menu = soon(lambda: W._windows("#32768"))
    u.PostMessageW(window, 0x1F, None, None)               # WM_CANCELMODE: as if the user had clicked elsewhere
    check("W11 a right click opens its menu; closed without a choice, nothing is done", menu and soon(lambda: not W._windows("#32768")) and len(chosen) == 2, str(chosen))
    words[0] = "x" * 300                                   # longer than what Windows takes
    icon.tell()
    u.PostMessageW(window, u.RegisterWindowMessageW("TaskbarCreated"), None, None)
    time.sleep(0.5)
    check("W11 the taskbar starts again: the icon is put back", icon.shown and icon._thread.is_alive())
    t0 = time.time()
    icon.close(5)
    check("W11 closed: gone, with its window and its thread", not icon.shown and not icon._thread.is_alive() and not u.IsWindow(window) and time.time() - t0 < 3)
    many = [W.Tray(pages.ICON, lambda: "x", lambda: items, chosen.append, None) for _ in range(5)]
    [x.close() for x in many]
    [x._thread.join(10) for x in many]
    check("W11 turned on and off quickly: none is left", not any(x.shown or x._thread.is_alive() for x in many))
    u.CreateWindowExW.restype = ctypes.c_void_p
    u.CreateWindowExW.argtypes = (ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint) + (ctypes.c_int,) * 4 + (ctypes.c_void_p,) * 4
    u.DestroyWindow.argtypes = (ctypes.c_void_p,)
    page = u.CreateWindowExW(0, "Static", "GK600 · Essai", 0x10CF0000, 60, 60, 300, 200, None, None, None, None)
    u.ShowWindow(page, 6)                                  # SW_MINIMIZE
    low = bool(u.IsIconic(page))
    got = W.front(("GK600 · Essai",)), bool(u.IsIconic(page)), W.front(("GK600 · autre",))
    u.DestroyWindow(page)
    check("W11 the window of the panel is found by the beginning of its title, and comes out of the taskbar", low and got == (True, False, False), str((low, got)))
    check("W11 Windows says which language this user speaks", W.language() in ("fr", "en"))
    heard = []
    W.when_closed(lambda: heard.append(1))
    known = W._heard[-1]
    said = known(0), known(2), heard[:]
    W.when_closed(None)
    check("W11 the end of the black window is heard, and Ctrl + C stays what it was", said == (0, 1, [1]), str(said))
else:
    icon = W.when_closed(lambda: None), W.front(("GK600",)), W.language()
    check("W11 elsewhere: nothing to hear, no window to find, English", icon == (None, False, "en"))
    print("----  W11 the icon itself: only on Windows, or in Wine")

shutil.rmtree(work, ignore_errors=True)
print("\n%d/%d checks passed" % (sum(results), len(results)))
sys.exit(0 if all(results) else 1)
