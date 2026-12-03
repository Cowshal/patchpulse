"""Tag negative reviews by theme, flag weekly spikes, and build the dashboard.

Usage: python pulse.py APPID [--name "Game Name"]
Uses the trained model if data/APPID_model.joblib exists, otherwise the keyword baseline.
Writes docs/index.html (GitHub Pages serves the docs/ folder) from the dashboard.html template.
"""
import argparse
import html
import json
import math
import re
from pathlib import Path

import joblib
import pandas as pd

from common import DATA, THEMES, keyword_tags, load_reviews, model_path, patches_path
from train import MIN_POSITIVES

WINDOW, K, MIN_COUNT, MIN_TOTAL, FLOOR = 6, 3.0, 10, 50, 0.01
LABELS = {  # theme id -> (label, short label at the end of its chart line)
    "crash": ("Crash and launch", "Crash"),
    "performance": ("Performance", "Performance"),
    "controls": ("Controls", "Controls"),
    "balance": ("Balance", "Balance"),
    "anticheat": ("Anti-cheat and mods", "Anti-cheat"),
}
TEMPLATE = Path(__file__).parent / "dashboard.html"
OUT = Path(__file__).parent / "docs" / "index.html"


def detect_spikes(share, count, total):
    """Flag week i when its share is far above the median of the previous WINDOW weeks.

    Robust: uses median + K * scaled MAD (floored at FLOOR), and needs enough reviews.
    """
    flags = []
    for i in range(len(share)):
        past = pd.Series(share[max(0, i - WINDOW):i])
        if len(past) < 3 or count[i] < MIN_COUNT or total[i] < MIN_TOTAL:
            flags.append(False)
            continue
        med = past.median()
        mad = 1.4826 * (past - med).abs().median()
        flags.append(bool(share[i] > med + K * max(mad, FLOOR)))
    return flags


def day(d):
    return f"{d:%b} {d.day}"


def and_list(items):
    """["a", "b", "c"] -> "a, b and c"."""
    return " and ".join(filter(None, [", ".join(items[:-1]), items[-1]])) if items else ""


def shorten(text, width=220):
    """Collapse whitespace; past `width` characters, cut at the last space and add "…". web/pulse.js matches this."""
    text = " ".join(text.split())
    if len(text) <= width:
        return text
    cut = text[:width - 1]
    space = cut.rfind(" ")
    return (cut[:space] if space > 0 else cut).rstrip() + "…"


def patch_label(title, date):
    """"Version 20261015 Patch Notes" -> "20261015", "Patch 7.2.0" -> "7.2.0", anything else -> its date."""
    m = re.search(r"\bversion\s+([\w.]+)|\b(\d+\.\d+(?:\.\d+)?)\b", title, re.I)
    return (m.group(1) or m.group(2)) if m else day(date)


def render_page(data, title, home=None):
    """Fill the template. JSON is made safe to sit inside <script>: no '<' survives, so review text can't close the tag."""
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    rows = "".join(
        f"<li>{html.escape(s['what'])}: {s['share']:.1f}%, was {s['base']:.1f}%</li>" for s in data["spikes"]
    ) or "<li>No spikes flagged in this window.</li>"
    page = TEMPLATE.read_text()
    link = f'<a class="home" href="{html.escape(home)}">Check another game</a>' if home else ""
    return page.replace("{{HOME}}", link).replace("{{TITLE}}", html.escape(title)).replace("{{NOSCRIPT_ROWS}}", rows).replace("{{DATA_JSON}}", payload)


def build_report(appid, name, reviews, patches, method_note=""):
    """Turn reviews (dicts from fetch_reviews) and patches ([(YYYY-MM-DD, title)]) into the dashboard's data."""
    if not reviews:
        raise ValueError("no reviews")
    df = pd.DataFrame(reviews)
    df["date"] = pd.to_datetime(df["ts"], unit="s")
    df["week"] = df["date"].dt.to_period("W-SUN").dt.start_time
    neg = df[~df["voted_up"]].copy()

    mp = model_path(appid)
    metrics_file = DATA / f"{appid}_metrics.json"
    metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() and mp.exists() else None
    kw = pd.DataFrame([keyword_tags(t) for t in neg["text"]], index=neg.index, columns=THEMES)
    if mp.exists() and len(neg):
        neg[THEMES] = pd.DataFrame(joblib.load(mp).predict(neg["text"]), index=neg.index, columns=THEMES)
        method = "a trained classifier (TF-IDF plus keyword features, logistic regression)"
        weak = [t for t in THEMES if metrics and metrics["model"][t]["positives"] < MIN_POSITIVES]
        if weak:
            neg[weak] = kw[weak]  # too few labels to learn these; keywords are better than all-zero
            method += f", with keywords for {', '.join(weak)} (too few labels)"
    else:
        neg[THEMES], method = kw, "keyword rules (no trained model for this game)"
        metrics = None

    weeks = sorted(df["week"].unique())
    weekly = neg.groupby("week")[THEMES].sum().reindex(weeks, fill_value=0)
    totals = df.groupby("week").size().reindex(weeks, fill_value=0)

    patches = pd.DataFrame(patches, columns=["date", "title"])
    patches["date"] = pd.to_datetime(patches["date"])

    series, baselines, spikes = {}, {}, []
    for t in THEMES:
        share = (weekly[t] / totals).tolist()
        series[t] = [round(s * 100, 2) for s in share]
        baselines[t] = [round(pd.Series(series[t][max(0, i - WINDOW):i]).median(), 2) if i else 0.0 for i in range(len(weeks))]
        for i, flag in enumerate(detect_spikes(share, weekly[t].tolist(), totals.tolist())):
            if not flag:
                continue
            wk = weeks[i]
            near = patches[(patches["date"] >= wk - pd.Timedelta(days=7)) & (patches["date"] < wk + pd.Timedelta(days=7))]
            hits = neg[(neg["week"] == wk) & (neg[t] == 1)].sort_values("votes_up", ascending=False, kind="stable").head(2)
            spikes.append({
                "id": f"{t}-{i}", "theme": t, "w": i, "share": series[t][i], "base": baselines[t][i],
                "mentions": int(weekly.loc[wk, t]), "what": f"{LABELS[t][0]}, week of {day(wk)}",
                "patches": and_list([patch_label(x, d) for x, d in zip(near["title"], near["date"])]),
                "quotes": [shorten(x) for x in hits["text"]],
            })

    return {
        "game": name, "appid": appid, "method": method + method_note,
        "range": [f"{day(df['date'].min())}, {df['date'].min().year}", f"{day(df['date'].max())}, {df['date'].max().year}"],
        "n_reviews": len(df), "n_negative": len(neg),
        "week_labels": [day(w) for w in weeks], "totals": totals.tolist(),
        "themes": [{"id": t, "label": LABELS[t][0], "short": LABELS[t][1]} for t in THEMES],
        "series": series, "baselines": baselines, "spikes": spikes,
        "y_max": max(10, math.ceil(max(max(v) for v in series.values()) / 10) * 10),
        "patches": [{"pos": (p["date"] - weeks[0]).days / 7, "label": patch_label(p["title"], p["date"]), "title": p["title"], "date": f"{p['date']:%Y-%m-%d}"}
                    for _, p in patches.iterrows()],
        "metrics": metrics and {"model_f1": metrics["model_macro_f1"], "keyword_f1": metrics["keyword_baseline_macro_f1"], "n_labeled": metrics["n_labeled"]},
        "rule": {"window": WINDOW, "k": K, "min_count": MIN_COUNT, "min_total": MIN_TOTAL},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("appid", type=int)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    pp = patches_path(a.appid)
    patches = pd.read_csv(pp, dtype=str)[["date", "title"]].values.tolist() if pp.exists() else []
    data = build_report(a.appid, a.name or f"App {a.appid}", load_reviews(a.appid), patches)
    OUT.parent.mkdir(exist_ok=True)
    # The published example links to the live checker and to its PatchPraise sibling on namuduri.com.
    data["copy"] = {"sibling": ["See what went right", "https://namuduri.com/patchpraise/"]}
    OUT.write_text(render_page(data, f"PatchPulse: {data['game']}", home="https://namuduri.com/patchpulse/check/"))
    print(f"Wrote {OUT}")
    print(f"{data['n_reviews']} reviews, {data['n_negative']} negative, {len(data['spikes'])} spikes flagged using {data['method']}.")
    for s in data["spikes"]:
        print(f"  {data['week_labels'][s['w']]:<7} {s['theme']:<12} {s['share']:.1f}% ({s['mentions']} mentions)  patch: {s['patches'] or 'none within a week'}")


if __name__ == "__main__":
    main()
