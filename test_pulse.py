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
