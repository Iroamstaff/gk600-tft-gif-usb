#!/usr/bin/env python3
"""
test_update.py - the new-version check and the "What's new" window, without a keyboard and without
the network: GitHub's answer is replaced by a function of the test.

Usage:  python -I test_update.py
"""

import http.client
import json
import os
import sys
import tempfile
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.normpath(os.path.join(HERE, ".."))
RESTO = os.path.normpath(os.path.join(PANEL, "..", "restauration"))
for p in (HERE, PANEL, RESTO):
    sys.path.insert(0, p)

import gk600_panel as P  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  [%s]" % detail) if detail and not ok else ""))


class NoKeyboard:
    def keyboards(self):
        return []

    def conflicts(self):
        return []


def new_panel(state_dir=None, data=None):
    state_dir = state_dir or tempfile.mkdtemp(prefix="gk600_upd_")
    if data is not None:
        with open(os.path.join(state_dir, "state.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)
    panel = P.Panel(NoKeyboard(), state_dir=state_dir, reference=b"")
    server = P.Server(panel, 0)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    return panel, server, state_dir


def req(server, method, path, obj=None):
    c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=30)
    h = {"Host": "127.0.0.1:%d" % server.port, "X-Token": server.token, "Content-Type": "application/json"}
    c.request(method, path, body=json.dumps(obj).encode() if obj is not None else None, headers=h)
    r = c.getresponse()
    data = json.loads(r.read())
    c.close()
    return r.status, data


def release(tag):
    return lambda: {"tag": tag, "url": P.REPO + "/releases/tag/" + tag, "name": "GK600 Panel " + tag}


t0 = time.time()
cur = P.version_tuple(P.RELEASE)

# ---------------------------------------------------------------- V1 version numbers
check("V1 version numbers: v1.2.3, 1.10 > 1.9, junk refused",
      P.version_tuple("v1.2.3") == (1, 2, 3, 0) and P.version_tuple("1.10") > P.version_tuple("1.9")
      and P.version_tuple("v1.2.3-beta") is None and P.version_tuple("") is None and P.version_tuple(None) is None
      and [P.version_tuple(t) for t in ("2", "V1.2.3.4", "1.2.3.4.5", "v1.9999", "v1.10000", "v1..2")] == [(2, 0, 0, 0), (1, 2, 3, 4), None, (1, 9999, 0, 0), None, None])

# ---------------------------------------------------------------- V2 a first start: nothing shown
panel, server, sd = new_panel()
_, st = req(server, "GET", "/api/status")
check("V2 fresh install: no update banner, no 'What's new', check on by default",
      st["update"]["available"] is False and st["update"]["enabled"] is True and st["news"] is None
      and st["update"]["current"] == P.RELEASE)

# ---------------------------------------------------------------- V3 a newer release
newer = "v%d.%d.%d" % (cur[0], cur[1] + 1, 0)
calls = []


def fetch_newer():
    calls.append(1)
    return release(newer)()


ran = panel.check_update(now=1000.0, fetch=fetch_newer)
_, st = req(server, "GET", "/api/status")
u = st["update"]
check("V3 newer release on GitHub: banner data with its tag and its page",
      ran and u["available"] and u["tag"] == newer and u["url"] == P.REPO + "/releases/tag/" + newer)
check("V3 the check is written in the panel log", any("latest release " + newer in x for x in panel.lines))
ran2 = panel.check_update(now=1000.0 + 3600, fetch=fetch_newer)
ran3 = panel.check_update(now=1000.0 + P.UPDATE_EVERY_S + 1, fetch=fetch_newer)
check("V4 at most once a day: a second check within 24 h asks nothing, the next day asks again",
      not ran2 and ran3 and len(calls) == 2)

# ---------------------------------------------------------------- V5 same or older
for tag, name in ((P.RELEASE, "same"), ("v0.9.0", "older")):
    panel.check_update(force=True, fetch=release(tag))
    _, st = req(server, "GET", "/api/status")
    check("V5 %s version on GitHub: no banner" % name, st["update"]["available"] is False and st["update"]["tag"] is None)


# ---------------------------------------------------------------- V6 failures never show
def boom():
    raise OSError("no network")


panel.check_update(force=True, fetch=release(newer))
ok_before = req(server, "GET", "/api/status")[1]["update"]["available"]
panel.check_update(force=True, fetch=boom)
_, st = req(server, "GET", "/api/status")
check("V6 no network: no error, the last known answer is kept, the failure is only logged",
      ok_before and st["update"]["available"] and any("check failed (ignored)" in x for x in panel.lines))


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self, n=-1):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


seen = {}


def fake_urlopen(request, timeout=None):
    seen["url"], seen["ua"], seen["timeout"] = request.full_url, request.get_header("User-agent"), timeout
    seen["data"] = request.data
    return FakeResponse(seen["answer"])


saved = urllib.request.urlopen
try:
    urllib.request.urlopen = fake_urlopen
    seen["answer"] = json.dumps({"tag_name": newer, "html_url": P.REPO + "/releases/tag/" + newer,
                                 "name": "x"}).encode()
    good = P.fetch_latest()
    check("V7 the request: GET to GitHub's 'latest release' address only, no data sent, 5 s timeout",
          seen["url"] == P.RELEASES_API and seen["data"] is None and seen["timeout"] == 5
          and seen["ua"].startswith("GK600Panel/") and good["tag"] == newer)
    bad = []
    for answer in ({"tag_name": newer, "html_url": "https://evil.example/download"},
                   {"tag_name": "latest!", "html_url": P.REPO + "/releases/tag/x"}, "not json"):
        seen["answer"] = (json.dumps(answer) if isinstance(answer, dict) else answer).encode()
        try:
            P.fetch_latest()
            bad.append(False)
        except Exception:
            bad.append(True)
    check("V7 an answer with a link outside this repository's releases, or a bad tag, is refused", all(bad))
finally:
    urllib.request.urlopen = saved

# ---------------------------------------------------------------- V8 later, off
panel.check_update(force=True, fetch=release(newer))
st_, r = req(server, "POST", "/api/update", {"dismiss": newer})
check("V8 'Later': this version's banner goes away", st_ == 200 and r["update"]["available"] is False)
newest = "v%d.%d.%d" % (cur[0], cur[1] + 2, 0)
panel.check_update(force=True, fetch=release(newest))
check("V8 ...but the next version shows again", req(server, "GET", "/api/status")[1]["update"]["tag"] == newest
      and req(server, "GET", "/api/status")[1]["update"]["available"])
st_, r = req(server, "POST", "/api/update", {"enabled": False})
n = len(calls)
ran = panel.check_update(force=True, fetch=fetch_newer)
check("V9 turned off in About: no banner, and no request at all, even forced",
      st_ == 200 and r["update"]["enabled"] is False and r["update"]["available"] is False and not ran and len(calls) == n)
server.shutdown()
check("V9 the setting is kept for the next start",
      json.load(open(os.path.join(sd, "state.json"), encoding="utf-8"))["update"]["enabled"] is False)

# ---------------------------------------------------------------- V10 what's new
panel, server, sd = new_panel(data={"gif": {"name": "x.gif", "time": "2026-12-01 10:00"}})
_, st = req(server, "GET", "/api/status")
check("V10 panel used before (state from an older version): 'What's new' for this version",
      st["news"] == P.RELEASE)
st_, _ = req(server, "POST", "/api/news/seen", {})
_, st = req(server, "GET", "/api/status")
server.shutdown()
check("V10 closed: not shown again", st_ == 200 and st["news"] is None)
panel, server, sd = new_panel(state_dir=sd)
_, st = req(server, "GET", "/api/status")
server.shutdown()
check("V10 ...even after a restart", st["news"] is None)

print("\n%d/%d passed in %.1f s" % (sum(results), len(results), time.time() - t0))
sys.exit(0 if all(results) else 1)
