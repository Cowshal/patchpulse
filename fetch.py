"""Download recent English Steam reviews and candidate patch dates for one game.

Usage: python fetch.py APPID [--days 120] [--max 20000]
Writes data/APPID_reviews.jsonl (cache) and data/APPID_patches.csv (edit by hand).
"""
import argparse
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from common import DATA, patches_path, reviews_path

API = "https://api.steampowered.com"
# Steam retired store.steampowered.com/appreviews on 2026-10-22; this is its replacement.
REVIEWS = API + "/IUserReviewsService/GetAppReviews/v1/"
NEWS = API + "/ISteamNews/GetNewsForApp/v2/"
PATCH_TITLE = re.compile(r"patch|update|hotfix|\b\d+\.\d+", re.I)


def get_json(url, params, deadline=45, tries=4):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params), headers={"User-Agent": "patchpulse"})
    for attempt in range(tries):
        try:
            start = time.monotonic()
            with urllib.request.urlopen(req, timeout=20) as r:
                # timeout= only fires after 20 s of silence; Steam sometimes trickles bytes for 15+ minutes,
                # so also cap the whole answer at `deadline` seconds.
                body = bytearray()
                while chunk := r.read1(65536):
                    body += chunk
                    if time.monotonic() - start > deadline:
                        raise TimeoutError(f"no full answer within {deadline} s")
            return json.loads(body)
        except Exception as e:
            if attempt == tries - 1:
                raise
            print(f"  retry after error: {e}")
            time.sleep(5 * (attempt + 1))


def fetch_reviews(appid, days, max_reviews, on_page=lambda n, ts: print(f"  {n} reviews, oldest {datetime.fromtimestamp(ts):%Y-%m-%d}")):
    cutoff = time.time() - days * 86400
    cursor, out, seen = "*", [], set()
    while len(out) < max_reviews:
        # filter 1 = newest first. purchase_type 1 = every review; the default counts Steam purchases only,
        # which is zero for free-to-play games like Marvel Rivals (2 = non-Steam purchases only).
        q = {"appid": appid, "num_per_page": 100, "filter": 1, "purchase_type": 1, "cursor": cursor}
        resp = get_json(REVIEWS, {"input_json": json.dumps(q)})["response"]
        batch = resp.get("reviews", [])
        if not batch:
            break
        before = len(out)
        for r in batch:
            if r["timestamp_created"] < cutoff:
                return out
            if r["recommendationid"] in seen:
                continue
            seen.add(r["recommendationid"])
            # Keep no account identifiers.
            out.append({
                "id": r["recommendationid"],
                "ts": r["timestamp_created"],
                "voted_up": r["voted_up"],
                "votes_up": r.get("votes_up", 0),
                "playtime_h": round(r["author"].get("playtime_at_review", 0) / 60, 1),
                "text": r["review"],
            })
        if len(out) == before or resp.get("cursor") in (None, cursor):
            break  # Steam can repeat old pages under new cursors; without this the loop never ends
        cursor = resp["cursor"]
        if out:
            on_page(len(out), out[-1]["ts"])
        time.sleep(1)  # be polite; the API is keyless and rate-limited
    return out


def fetch_patches(appid, days):
    cutoff = time.time() - days * 86400
    items = get_json(NEWS, {"appid": appid, "count": 100, "feeds": "steam_community_announcements"})["appnews"]["newsitems"]
    return sorted(
        (datetime.fromtimestamp(n["date"], timezone.utc).strftime("%Y-%m-%d"), n["title"])
        for n in items if n["date"] >= cutoff and PATCH_TITLE.search(n["title"])
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("appid", type=int)
    ap.add_argument("--days", type=int, default=120)
    ap.add_argument("--max", type=int, default=20000)
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)

    print(f"Fetching reviews for {a.appid} (last {a.days} days)...")
    reviews = fetch_reviews(a.appid, a.days, a.max)
    with open(reviews_path(a.appid), "w") as f:
        for r in reviews:
            f.write(json.dumps(r) + "\n")
    print(f"Saved {len(reviews)} reviews to {reviews_path(a.appid)}")

    p = patches_path(a.appid)
    if p.exists():
        print(f"Kept your existing {p} (delete it to re-detect patches)")
    else:
        patches = fetch_patches(a.appid, a.days)
        with open(p, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["date", "title"])
            w.writerows(sorted(patches))
        print(f"Saved {len(patches)} candidate patches to {p}. Check them against official patch notes.")


if __name__ == "__main__":
    main()
