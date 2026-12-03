"""PatchPulse website: search a Steam game, read its recent reviews, show the spike dashboard.

Run: .venv/bin/python app.py, then open http://localhost:5050
A game's first check downloads its reviews (a couple of minutes); the result is kept for a day.
"""
import json
import re
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_file

from common import DATA
from fetch import fetch_patches, fetch_reviews, get_json
from pulse import build_report, render_page

DAYS, MAX_REVIEWS, MIN_REVIEWS = 120, 20_000, 50
FRESH_FOR, ERROR_FOR, MAX_JOBS = 24 * 3600, 600, 20
CACHE = DATA / "web"
PAGE = Path(__file__).parent / "site.html"
STORE = "https://store.steampowered.com/api"

app = Flask(__name__)
jobs, lock = {}, threading.Lock()
slots = threading.BoundedSemaphore(2)  # at most 2 games downloading at once; Steam rate-limits keyless calls


def cache_file(appid):
    return CACHE / f"{appid}.json"


def cached(appid):
    f = cache_file(appid)
    if f.exists() and time.time() - f.stat().st_mtime < FRESH_FOR:
        return json.loads(f.read_text())


def game_name(appid):
    d = get_json(STORE + "/appdetails", {"appids": appid, "filters": "basic"}) or {}
    d = d.get(str(appid)) or {}
    if not d.get("success"):
        raise LookupError("Steam has no store page for that game.")
    return d["data"]["name"]


STEAM_LINK = re.compile(r"^(\d{1,10})$|(?:store\.steampowered\.com|steamcommunity\.com)/app/(\d{1,10})\b|^steam://\w+/(\d{1,10})\b")


def steam_id(text):
    """The app ID in a bare number, a Steam store or community link, or a steam:// link; else None."""
    m = STEAM_LINK.search(text.strip())
    appid = int(next(g for g in m.groups() if g)) if m else 0
    return appid or None


def prune_jobs():
    """Drop failed checks once they may be retried, so random IDs can't fill memory."""
    now = time.time()
    for appid in [a for a, j in jobs.items() if j["state"] == "error" and now - j["at"] > ERROR_FOR]:
        del jobs[appid]


def run(appid):
    job = jobs[appid]
    try:
        with slots:
            job["state"] = "reading"
            job["name"] = name = game_name(appid)
            reviews = fetch_reviews(appid, DAYS, MAX_REVIEWS, lambda n, ts: job.update(n=n, oldest=ts))
            if len(reviews) < MIN_REVIEWS:
                raise LookupError(f"{name} has {len(reviews)} Steam reviews in the last {DAYS} days. "
                                  f"PatchPulse needs at least {MIN_REVIEWS} to find a spike.")
            patches = fetch_patches(appid, DAYS)
        note = ". Patch dates are guessed from announcement titles and were not checked by hand"
        if len(reviews) >= MAX_REVIEWS:
            note += f". Only the newest {MAX_REVIEWS:,} reviews were read"
        data = build_report(appid, name, reviews, patches, note)
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = cache_file(appid).with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False))
        tmp.replace(cache_file(appid))  # atomic, so a reader never sees half a file
        with lock:
            jobs.pop(appid, None)
    except LookupError as e:
        job.update(state="error", error=str(e))
    except Exception:
        app.logger.exception("check failed for %s", appid)
        job.update(state="error", error="Steam didn't answer. Try again in a minute.")


def start(appid, retry):
    with lock:
        prune_jobs()
        job = jobs.get(appid)
        if job and not (job["state"] == "error" and (retry or time.time() - job["at"] > ERROR_FOR)):
            return
        busy = sum(j["state"] != "error" for j in jobs.values()) >= MAX_JOBS
        jobs[appid] = {"state": "queued", "n": 0, "oldest": None, "name": None, "at": time.time()}
        if busy:
            jobs[appid].update(state="error", error="Too many games are being checked right now. Try again in a few minutes.")
            return
    threading.Thread(target=run, args=(appid,), daemon=True).start()


@app.get("/")
def home():
    return send_file(PAGE)


@app.get("/game/<int:appid>")
def game(appid):
    data = cached(appid)
    if data:
        return render_page(data, f"PatchPulse: {data['game']}", home="/")
    start(appid, retry="retry" in request.args)
    return send_file(PAGE)  # the page sees /game/<id> in its URL and shows progress


@app.get("/api/status/<int:appid>")
def status(appid):
    if cached(appid):
        return {"state": "done"}
    job = jobs.get(appid)
    if not job:
        return {"state": "missing"}
    return {**{k: job.get(k) for k in ("state", "n", "oldest", "name", "error")}, "days": DAYS, "max": MAX_REVIEWS}


@app.get("/api/search")
def search():
    q = request.args.get("q", "").strip()[:300]
    appid = steam_id(q)
    if appid:
        try:
            return jsonify([{"id": appid, "name": game_name(appid), "img": None}])
        except LookupError:
            return jsonify(error=f"No Steam game has the ID {appid}. Check the number or search by name."), 404
        except Exception:
            return jsonify(error="Steam didn't answer. Try again."), 502
    q = q[:100]
    if len(q) < 2:
        return jsonify([])
    try:
        items = get_json(STORE + "/storesearch/", {"term": q, "l": "english", "cc": "US"}).get("items", [])
    except Exception:
        return jsonify(error="Steam search didn't answer. Try again."), 502
    return jsonify([{"id": i["id"], "name": i["name"], "img": i.get("tiny_image")} for i in items if i.get("type") == "app"])


@app.get("/api/recent")
def recent():
    files = sorted(CACHE.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)[:8] if CACHE.exists() else []
    out = []
    for f in files:
        d = json.loads(f.read_text())
        out.append({"id": d["appid"], "name": d["game"], "spikes": len(d["spikes"]), "at": f.stat().st_mtime})
    return jsonify(out)


if __name__ == "__main__":
    app.run(port=5050, threaded=True)
