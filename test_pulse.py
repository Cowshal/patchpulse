"""Run: python test_pulse.py"""
from common import keyword_tags
from pulse import detect_spikes

# Flat 2% share, then a jump to 10%: only the jump is flagged.
share = [0.02, 0.021, 0.019, 0.02, 0.022, 0.02, 0.10]
assert detect_spikes(share, [20] * 7, [1000] * 7) == [False] * 6 + [True]
# Same jump but too few mentions: not flagged.
assert detect_spikes(share, [5] * 7, [1000] * 7)[-1] is False
# Under 3 weeks of history: never flagged.
assert detect_spikes([0.01, 0.5], [50, 50], [100, 100]) == [False, False]

assert keyword_tags("Game keeps crashing and the FPS is awful") == [1, 1, 0, 0, 0]
assert keyword_tags("They nerfed my favorite gun") == [0, 0, 0, 1, 0]
assert keyword_tags("Easy Anti-Cheat broke my mods") == [0, 0, 0, 0, 1]
print("all tests passed")
# Audit fixes: "lag" inside other words, and grind (a currency complaint) is not balance.
assert keyword_tags("the flagship game is plaguing me")[1] == 0
assert keyword_tags("so laggy since the patch")[1] == 1
assert keyword_tags("grinding super credits for hours")[3] == 0
print("audit regression tests passed")

# The dashboard embeds review text as JSON inside <script>; a review must not be able to close that tag.
from pulse import render_page
evil = "</script><script>alert(1)</script>"
page = render_page({"spikes": [{"what": evil, "share": 1.0, "base": 0.5}], "quote": evil}, "<b>t</b>")
assert "<script>alert(1)" not in page and "alert(1)" in page
assert page.count("</script>") == page.count("<script")  # only the template's own tags close
assert "<title>&lt;b&gt;t&lt;/b&gt;</title>" in page
print("dashboard escaping tests passed")
from pulse import and_list
assert and_list([]) == "" and and_list(["7.2.0"]) == "7.2.0"
assert and_list(["7.2.0", "7.2.1", "7.2.2"]) == "7.2.0, 7.2.1 and 7.2.2"

# build_report end to end on made-up reviews: a crash spike in the week of a patch, no trained model (app id 0).
from datetime import datetime, timedelta
from pulse import build_report
start = datetime(2026, 1, 5)  # a Monday
fake = []
for wk in range(8):
    for i in range(100):
        crash = wk == 7 and i < 40
        ts = (start + timedelta(weeks=wk, hours=i)).timestamp()
        fake.append({"id": f"{wk}-{i}", "ts": ts, "voted_up": not crash and i % 10 != 0, "votes_up": i,
                     "text": "game crashes on launch" if crash else "fun game" if i % 10 else "boring"})
r = build_report(0, "Test game", fake, [("2026-02-23", "Patch 1.2.0")])
assert [s["theme"] for s in r["spikes"]] == ["crash"] and r["spikes"][0]["patches"] == "1.2.0"
assert r["metrics"] is None and r["method"].startswith("keyword rules")
try:
    build_report(0, "Empty", [], [])
    raise AssertionError("expected ValueError")
except ValueError:
    pass
print("report tests passed")

# Website routes that need no network.
from app import app
c = app.test_client()
assert c.get("/api/search?q=a").get_json() == []
assert c.get("/api/status/999999999").get_json() == {"state": "missing"}
assert c.get("/game/abc").status_code == 404
assert b"What did players complain" in c.get("/").data
print("website tests passed")

# A Steam ID or store link in the search box goes straight to that game.
import app as web
assert web.steam_id("553850") == 553850
assert web.steam_id(" https://store.steampowered.com/app/553850/HELLDIVERS_2/ ") == 553850
assert web.steam_id("steamcommunity.com/app/440/reviews") == 440
assert web.steam_id("steam://run/730") == 730
assert web.steam_id("Helldivers 2") is None and web.steam_id("0") is None and web.steam_id("12345678901") is None
real_name = web.game_name
web.game_name = lambda appid: "Team Fortress 2"
assert c.get("/api/search?q=440").get_json() == [{"id": 440, "name": "Team Fortress 2", "img": None}]
def no_game(appid):
    raise LookupError("Steam has no store page for that game.")
web.game_name = no_game
r = c.get("/api/search?q=999999")
assert r.status_code == 404 and "999999" in r.get_json()["error"]
web.game_name = real_name
print("steam id lookup tests passed")

# Failed checks of random IDs must not pile up in memory on a public server.
web.jobs.clear()
web.jobs.update({i: {"state": "error", "at": 0} for i in range(500)})
web.prune_jobs()
assert web.jobs == {}
print("job pruning tests passed")

# Review paging must end when Steam keeps sending the same reviews under fresh cursors.
import itertools
import fetch
page = [{"recommendationid": str(i), "timestamp_created": 2e9, "voted_up": True, "review": "ok", "author": {}} for i in range(100)]
cursors = itertools.count()
real_get_json, real_sleep = fetch.get_json, fetch.time.sleep
fetch.get_json = lambda url, params: {"response": {"reviews": page, "cursor": str(next(cursors))}}
fetch.time.sleep = lambda s: None
assert len(fetch.fetch_reviews(1, 120, 20000, lambda n, ts: None)) == 100 and next(cursors) == 2
fetch.get_json, fetch.time.sleep = real_get_json, real_sleep
print("paging tests passed")

# A server that trickles bytes forever must not hang get_json: the whole answer has a deadline.
import http.server
import threading
import time


class Trickle(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        try:
            for _ in range(50):
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.2)
        except OSError:
            pass

    def log_message(self, *args):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Trickle)
threading.Thread(target=srv.serve_forever, daemon=True).start()
t = time.monotonic()
try:
    real_get_json(f"http://127.0.0.1:{srv.server_port}/", {}, deadline=1, tries=1)
    raise AssertionError("expected TimeoutError")
except TimeoutError:
    assert time.monotonic() - t < 3
srv.shutdown()
print("request deadline tests passed")

from pulse import patch_label
import pandas as pd
d = pd.Timestamp("2026-10-08")
assert patch_label("Marvel Rivals Version 20261015 Patch Notes", d) == "20261015"
assert patch_label("Patch 7.2.0 is live", d) == "7.2.0"
assert patch_label("Dev Vision Vol. 22 | Marvel Rivals", d) == "Oct 8"
print("patch label tests passed")

# web/pulse.js (the public site's in-browser analysis) must give the same report as build_report.
import csv
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
if shutil.which("node"):
    from common import DATA, reviews_path
    cases = [(fake, [("2026-02-23", "Patch 1.2.0")])]
    if reviews_path(553850).exists():  # the full Helldivers 2 sample, when fetched locally
        cases.append(([json.loads(line) for line in open(reviews_path(553850))],
                      [tuple(r) for r in csv.reader(open(DATA / "553850_patches.csv"))][1:]))
    runner = "const p=require(process.argv[1]),i=JSON.parse(require('fs').readFileSync(0));" \
             "process.stdout.write(JSON.stringify(p.buildReport(0,'T',i.reviews,i.patches,'')))"
    for reviews, patches in cases:
        want = build_report(0, "T", reviews, patches)
        with tempfile.TemporaryFile("w+") as f:
            json.dump({"reviews": reviews, "patches": patches}, f)
            f.seek(0)
            got = json.loads(subprocess.run(["node", "-e", runner, str(Path("web/pulse.js").resolve())],
                                            stdin=f, capture_output=True, text=True, check=True).stdout)
        want = json.loads(json.dumps(want))
        for key in want:
            if got[key] != want[key] and isinstance(want[key], dict):
                diff = {t: [(i, a, b) for i, (a, b) in enumerate(zip(got[key][t], want[key][t])) if a != b] for t in want[key]}
                raise AssertionError((key, {t: d for t, d in diff.items() if d}))
            assert got[key] == want[key], (key, str(got[key])[:300], str(want[key])[:300])
    print(f"web/pulse.js parity tests passed ({len(cases)} cases)")

# PatchPraise (web/pulse.js): praise tags, the Fixed rule, and buildPraise on made-up reviews.
def js(expr, data=None):
    """Evaluate expr in node with p = web/pulse.js and d = data; returns the JSON result."""
    code = "const p=require(process.argv[1]),d=JSON.parse(require('fs').readFileSync(0));" \
           f"process.stdout.write(JSON.stringify({expr}))"
    out = subprocess.run(["node", "-e", code, str(Path("web/pulse.js").resolve())], input=json.dumps(data),
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


if shutil.which("node"):
    assert js("p.praiseTags('The new warbond is amazing')")[0] == 1
    assert js("p.praiseTags('runs so smooth since the patch, crashes fixed')")[1] == 1
    assert js("p.praiseTags('Arrowhead actually listened to the community')")[2] == 1
    assert js("p.praiseTags('the buffs make every gun feel great')")[3] == 1
    assert js("p.praiseTags('best with friends')")[4] == 1
    assert js("p.praiseTags('boring')") == [0, 0, 0, 0, 0]
    assert js("p.detectDrops([.01,.01,.01,.01,.15,.14,.05],Array(7).fill(30),Array(7).fill(200))")[-2:] == [None, 4]
    assert js("p.detectDrops([.15,.14,.16,.15,.15,.15,.05],Array(7).fill(30),Array(7).fill(200))")[-1] is None  # no spike first
    assert js("p.detectDrops([.01,.01,.01,.01,.01,.01,0],Array(7).fill(5),Array(7).fill(500))") == [None] * 7

    def week_reviews(wk, text_for):
        out = []
        for i in range(100):
            up, text = text_for(i)
            out.append({"id": f"{wk}-{i}", "ts": (start + timedelta(weeks=wk, hours=i)).timestamp(),
                        "voted_up": up, "votes_up": i, "text": text})
        return out

    plain = lambda i: (i % 10 != 0, "fun game" if i % 10 else "boring")
    loved = [r for wk in range(8) for r in week_reviews(
        wk, lambda i, wk=wk: (True, "the new warbond is great") if wk == 7 and i < 40 else plain(i))]
    r = js("p.buildPraise(0,'T',d,[['2026-02-23','Patch 1.2.0']],'')", loved)
    assert [(s["kind"], s["theme"], s["patches"]) for s in r["spikes"]] == [("loved", "content", "1.2.0")], r["spikes"]
    assert r["kind"] == "praise" and r["n_positive"] > 0 and len(r["themes"]) == 10
    assert [g["id"] for g in r["groups"]] == ["loved", "fixed"]

    # Crash complaints spike to 30% in weeks 4-6, then fall back in week 7.
    crash = lambda wk: (lambda i: (False, "game crashes on launch") if i < 30 else plain(i)) if wk in (4, 5, 6) else plain
    fixed = [r for wk in range(8) for r in week_reviews(wk, crash(wk))]
    r = js("p.buildPraise(0,'T',d,[['2026-02-23','Patch 1.2.0']],'')", fixed)
    got = [(s["kind"], s["theme"], s["w"], s["quotes"]) for s in r["spikes"] if s["kind"] == "fixed"]
    assert got == [("fixed", "crash", 7, [])], got
    assert [s["base"] for s in r["spikes"] if s["kind"] == "fixed"] == [30.0]  # down from the spike  # no positive review that week names crashes
    print("PatchPraise analysis tests passed")

# fillTemplate: the one way both products turn a report into a page.
if shutil.which("node"):
    tpl = "<title>{{TITLE}}</title>{{HOME}}<ul>{{NOSCRIPT_ROWS}}</ul><script>{{DATA_JSON}}</script>"
    r = js("p.buildPraise(0,'T',d,[['2026-02-23','Patch 1.2.0']],'')", loved)
    assert r["copy"]["product"] == "PatchPraise" and r["copy"]["sibling"][1] == "/patchpulse/check/?id=0"
    r["spikes"][0]["quotes"] = ["</script><script>alert(1)</script>"]
    page = js("p.fillTemplate(d.t,d.r,'<a>h</a>')", {"t": tpl, "r": r})
    assert "<title>PatchPraise: T</title>" in page and "<a>h</a>" in page
    assert "<script>alert(1)" not in page
    r["spikes"] = []
    assert "Nothing jumped this window" in js("p.fillTemplate(d.t,d.r,'')", {"t": tpl, "r": r})
    r = js("p.buildReport(0,'T',d,[['2026-02-23','Patch 1.2.0']],'')", fake)
    assert "<title>PatchPulse: T</title>" in js("p.fillTemplate(d.t,d.r,'')", {"t": tpl, "r": r})
    print("template fill tests passed")

# PatchPraise audit fixes: wishes aren't praise; content praise beyond "new X is great".
if shutil.which("node"):
    assert js("p.praiseTags(\"I'm hopeful Arrowhead will fix their game and listen to the community more\")")[2] == 0
    assert js("p.praiseTags('Developers very committed to keeping this game alive, listen to the community well')")[2] == 1
    assert js("p.praiseTags('love the new exosuits')")[0] == 1
    assert js("p.praiseTags('so much content, awesome weapons')")[0] == 1
    print("PatchPraise audit regression tests passed")

# Final review fixes: "playing together" needs praise wording; each group gets its own chart scale.
if shutil.which("node"):
    assert js("p.praiseTags('my friends quit because of the patch')")[4] == 0
    assert js("p.praiseTags('so fun with friends')")[4] == 1 and js("p.praiseTags('best with friends')")[4] == 1
    r = js("p.buildPraise(0,'T',d,[['2026-02-23','Patch 1.2.0']],'')", fixed)
    assert [g["y_max"] for g in r["groups"]] == [10, 30], [g.get("y_max") for g in r["groups"]]
    print("final review fix tests passed")
