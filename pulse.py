"""Tag negative reviews by theme, flag weekly spikes, and build the dashboard.

Usage: python pulse.py APPID [--name "Game Name"]
Uses the trained model if data/APPID_model.joblib exists, otherwise the keyword baseline.
Writes docs/index.html (GitHub Pages serves the docs/ folder).
"""
import argparse
import html
import json
from pathlib import Path

import joblib
import pandas as pd
import plotly.graph_objects as go

from common import DATA, THEMES, keyword_tags, load_reviews, model_path, patches_path
from train import MIN_POSITIVES

WINDOW, K, MIN_COUNT, MIN_TOTAL, FLOOR = 6, 3.0, 10, 50, 0.01
COLORS = dict(zip(THEMES, ["#e4572e", "#2e86ab", "#a23b72", "#f1a208", "#3b8f3e"]))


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("appid", type=int)
    ap.add_argument("--name", default=None)
    a = ap.parse_args()
    name = a.name or f"App {a.appid}"

    df = pd.DataFrame(load_reviews(a.appid))
    df["date"] = pd.to_datetime(df["ts"], unit="s")
    df["week"] = df["date"].dt.to_period("W-SUN").dt.start_time
    neg = df[~df["voted_up"]].copy()

    mp = model_path(a.appid)
    metrics_file = DATA / f"{a.appid}_metrics.json"
    metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() and mp.exists() else None
    kw = pd.DataFrame([keyword_tags(t) for t in neg["text"]], index=neg.index, columns=THEMES)
    if mp.exists():
        neg[THEMES] = pd.DataFrame(joblib.load(mp).predict(neg["text"]), index=neg.index, columns=THEMES)
        method = "trained classifier (TF-IDF + keyword features, logistic regression)"
        weak = [t for t in THEMES if metrics and metrics["model"][t]["positives"] < MIN_POSITIVES]
        if weak:
            neg[weak] = kw[weak]  # too few labels to learn these; keywords are better than all-zero
            method += f"; keywords for {', '.join(weak)} (too few labels)"
    else:
        neg[THEMES], method = kw, "keyword baseline (no trained model yet)"

    weekly = neg.groupby("week")[THEMES].sum().reindex(sorted(df["week"].unique()), fill_value=0)
    weekly["total"] = df.groupby("week").size()
    weekly["negative"] = df[~df["voted_up"]].groupby("week").size().reindex(weekly.index, fill_value=0)

    patches = pd.read_csv(patches_path(a.appid), parse_dates=["date"]) if patches_path(a.appid).exists() else pd.DataFrame(columns=["date", "title"])

    fig = go.Figure()
    spikes = []
    for t in THEMES:
        share = (weekly[t] / weekly["total"]).tolist()
        flags = detect_spikes(share, weekly[t].tolist(), weekly["total"].tolist())
        fig.add_scatter(x=weekly.index, y=[s * 100 for s in share], name=t, mode="lines+markers",
                        line=dict(color=COLORS[t], width=2), customdata=weekly[t],
                        hovertemplate=f"{t}: %{{y:.1f}}% of reviews (%{{customdata}} mentions)<extra></extra>")
        for wk, s, f in zip(weekly.index, share, flags):
            if not f:
                continue
            near = patches[(patches["date"] >= wk - pd.Timedelta(days=7)) & (patches["date"] < wk + pd.Timedelta(days=7))]
            hits = neg[(neg["week"] == wk) & (neg[t] == 1)].sort_values("votes_up", ascending=False).head(3)
            spikes.append(dict(theme=t, week=wk, share=s, count=int(weekly.loc[wk, t]),
                               patch="; ".join(near["title"]) or "none within a week",
                               snippets=[x[:300] for x in hits["text"]]))
            fig.add_scatter(x=[wk], y=[s * 100], mode="markers", showlegend=False, hoverinfo="skip",
                            marker=dict(size=16, color="rgba(0,0,0,0)", line=dict(color="red", width=3)))

    for _, p in patches.iterrows():
        fig.add_vline(x=p["date"], line=dict(color="gray", dash="dot", width=1))
    if len(patches):
        top = max(1, (weekly[THEMES].div(weekly["total"], axis=0).max().max()) * 100)
        fig.add_scatter(x=patches["date"], y=[top * 1.05] * len(patches), mode="markers", name="patch",
                        marker=dict(symbol="triangle-down", color="gray", size=10),
                        hovertext=patches["title"], hovertemplate="%{x|%b %d}: %{hovertext}<extra></extra>")
    fig.update_layout(title=f"{name}: negative-review issue themes per week", yaxis_title="% of all reviews that week",
                      template="plotly_white", hovermode="x unified", height=520, legend=dict(orientation="h", y=-0.15))

    write_html(name, fig, spikes, method, metrics, len(df), len(neg))
    print(f"{len(df)} reviews, {len(neg)} negative, {len(spikes)} spikes flagged using {method}.")
    for s in spikes:
        print(f"  {s['week']:%Y-%m-%d}  {s['theme']:<12} {s['share']:.1%} ({s['count']} mentions)  patch: {s['patch']}")


def write_html(name, fig, spikes, method, metrics, n, n_neg):
    e = html.escape
    rows = "".join(
        f"<tr><td>{s['week']:%b %d, %Y}</td><td><b style='color:{COLORS[s['theme']]}'>{s['theme']}</b></td>"
        f"<td>{s['share']:.1%} ({s['count']})</td><td>{e(s['patch'])}</td>"
        f"<td>{''.join(f'<blockquote>{e(x)}</blockquote>' for x in s['snippets'])}</td></tr>"
        for s in spikes) or "<tr><td colspan=5>No spikes passed the thresholds.</td></tr>"
    mtable = ""
    if metrics:
        kb = metrics["keyword_baseline"]
        mrows = "".join(
            f"<tr><td>{t}</td><td>{m['precision']} / {m['recall']} / {m['f1']}</td>"
            f"<td>{kb[t]['precision']} / {kb[t]['recall']} / {kb[t]['f1']}</td><td>{m['positives']}"
            f"{' (too few to score)' if m['positives'] < MIN_POSITIVES else ''}</td></tr>"
            for t, m in metrics["model"].items())
        mtable = (f"<h2>Classifier accuracy</h2><p>5-fold cross-validation on {metrics['n_labeled']} hand-labeled negative reviews. "
                  f"Macro F1: model {metrics['model_macro_f1']}, keyword baseline {metrics['keyword_baseline_macro_f1']}.</p>"
                  f"<table><tr><th>Theme</th><th>Model P / R / F1</th><th>Keywords P / R / F1</th><th>Labeled positives</th></tr>{mrows}</table>")
    out = Path(__file__).parent / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>PatchPulse: {e(name)}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1000px;margin:auto;padding:16px;color:#222;background:#fff}}
table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #ddd;padding:8px;text-align:left;vertical-align:top}}
blockquote{{margin:4px 0;padding:4px 8px;border-left:3px solid #ccc;color:#555;font-size:.9em}}.note{{color:#666;font-size:.9em}}</style>
</head><body><h1>PatchPulse: {e(name)}</h1>
<p class="note">{n} Steam reviews, {n_neg} negative. Themes tagged by {e(method)}. Gray triangles mark patches.</p>
{fig.to_html(full_html=False, include_plotlyjs="cdn")}
<h2>Flagged spikes</h2><table><tr><th>Week</th><th>Theme</th><th>Share (mentions)</th><th>Patch nearby</th><th>Top reviews</th></tr>{rows}</table>
{mtable}
<h2>Method and limits</h2><p class="note">A week is flagged when a theme's share of all reviews exceeds the median of the
previous {WINDOW} weeks by {K:g} robust deviations (scaled MAD, floor {FLOOR:.0%}), with at least {MIN_COUNT} mentions and
{MIN_TOTAL} reviews that week. A spike near a patch is a lead to investigate, not proof the patch caused it. Review bombs,
sales and news coverage also move these numbers. Only English reviews are included.</p></body></html>""")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
