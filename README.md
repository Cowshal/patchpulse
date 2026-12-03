# PatchPulse

Spot which player problems spike after a game update. PatchPulse tags negative Steam reviews
by issue theme (crash, performance, controls, balance, anti-cheat), tracks each theme week by
week, and flags unusual jumps near patch dates, with the actual reviews one click away.

## Results: Helldivers 2, Jul 24 to Nov 21, 2026

- **18,903** English Steam reviews analyzed, 9,507 of them negative. These were reviews from
  Steam purchases only; `fetch.py` now counts every purchase type (free-to-play games have
  no Steam-purchase reviews at all), so a fresh fetch finds more.
- **11 weekly spikes** flagged across 4 themes, all starting the week of patch **7.2.0**
  (Oct 20, 2026), the patch that switched the game to Easy Anti-Cheat.
- The biggest: **47%** of all reviews that week complained about the new anti-cheat or the
  loss of mods, up from 2-4% in the weeks before. Crash and launch-failure complaints rose
  from about 2% to a peak of 15.5%.
- Review volume jumped about 7x that week (roughly 550 a week before, 3,984 that week), and
  every flagged theme stayed above its old level for the following four weeks.
- **Anti-cheat was not one of the planned themes.** Labeling showed it was the dominant
  complaint, and the original keyword rules were counting much of it as "balance". The theme
  was added after that.

### Classifier accuracy (5-fold cross-validation, 200 labeled negative reviews)

| Theme | Model P / R / F1 | Keywords P / R / F1 | Labeled positives |
|---|---|---|---|
| crash | 0.72 / 0.62 / **0.67** | 0.71 / 0.54 / 0.61 | 50 |
| performance | 0.72 / 0.95 / 0.82 | 0.72 / 0.95 / 0.82 | 19 |
| balance | 0.55 / 0.65 / 0.60 | 0.55 / 0.65 / 0.60 | 26 |
| anticheat | 0.79 / 0.94 / 0.86 | 0.79 / 0.95 / 0.86 | 79 |
| controls | too few to score | | 1 |

Macro F1: **0.737** model vs 0.722 keyword baseline. Plain TF-IDF + logistic regression scored
only 0.39, because 200 labels are too few for it to learn from words alone. Feeding the keyword
hits in as extra features fixed that. Most of the gain is on crash; for performance and balance
the model makes the same calls as the keywords.

The 200 labels were an AI-assisted first pass (made with Claude), following written rules:
launch failures count as crash; grind and currency complaints are not balance; mod bans and
Easy Anti-Cheat are anticheat.

## Validation

**Patch dates.** All 9 patches in `data/553850_patches.csv` (7.0.0 to 7.2.3) were checked
against the official patch notes in the game's Steam announcements. No patch in the window was
missing. One duplicate (the 7.0.0 launch post) was removed. The 7.2.0 notes confirm it
introduced Easy Anti-Cheat, and 7.2.1 and 7.2.3 were hotfixes for crashes and cosmetic mods.

**Spike audit.** 8 random tagged reviews were read for each of the 12 spikes flagged before the
fixes below (96 reviews):

| Theme | Correct tags |
|---|---|
| crash | 21 / 24 |
| performance | 17 / 24 |
| balance | 21 / 24 |
| anticheat | 21 / 24 |
| **total** | **80 / 96 (83%)** |

The audit found two keyword bugs, now fixed and covered by tests:
- `lag` matched inside "flag", "flagship", "flagrantly" and "plaguing". That caused 5 of the
  7 performance errors. It now matches whole words only.
- `grind` was counted as balance, but those reviews were about earning currency. It was
  removed.

After the fixes, performance precision rose from 0.64 to 0.72 and one weak performance spike
(Nov 2) dropped out, leaving 11.

Every spike is a real change in what players wrote about. They all follow one event, so they
are not independent findings. A spike near a patch is a lead, not proof the patch caused it.

## Website

**Check any game: [namuduri.com/patchpulse/check/](https://namuduri.com/patchpulse/check/).** Search by
name, Steam app ID (`553850`) or store link; Enter opens the top match. The page reads up to 20,000
English reviews from the last 120 days straight from Steam, runs the analysis in your browser and
shows the dashboard. A big game takes a few minutes; a progress line shows how far back it has read.
Results stay in your browser for a day, and each flag has its own link (`#flag-anticheat-12`), so one
spike can be shared. The finished Helldivers 2 example is at
[namuduri.com/patchpulse/](https://namuduri.com/patchpulse/).

How it runs, for free:
- Steam's APIs can't be called from another site's page, so a small Cloudflare Worker on
  namuduri.com relays four read-only Steam requests (reviews, news, app details, store search) and
  passes back only the fields PatchPulse uses, with no account IDs. It caches Steam's answers at the
  edge, so repeat checks are fast and don't hit Steam's rate limit. The Worker lives in the site's
  own repo.
- `web/pulse.js` is the analysis ported from `pulse.build_report`, line for line. `test_pulse.py`
  checks that both give the same report, on made-up reviews and on the full Helldivers 2 sample.
- `web/check.html` is the search and progress page; it fills `dashboard.html` with the report.
- `web/publish.sh <site folder>` copies the example dashboard, the template, `pulse.js` and the
  check page into the site.

The public checker differs from the scripts below in two ways:
- Games without hand labels are tagged with the keyword rules, not the trained model. Those
  scored 0.722 macro F1 on Helldivers 2 labels, against 0.737 for the model.
- Patch dates are guessed from announcement titles and not checked by hand. Each dashboard
  says so.

### Run the site on your own machine

```bash
.venv/bin/python app.py   # then open http://localhost:5050
```

This Flask version does the same thing on your computer, reading Steam from Python. Results are kept
for a day in `data/web/`, and two games are read at a time so Steam's rate limit isn't hit. It runs
on Flask's built-in server, which is fine locally but not for public hosting.

## PatchPraise, the little brother

PatchPulse shows which update made players angry. **PatchPraise** shows what went right, so a team knows
what to repeat: [namuduri.com/patchpraise/](https://namuduri.com/patchpraise/) (example) and
[namuduri.com/patchpraise/check/](https://namuduri.com/patchpraise/check/) (any game). Both run on the
same review download, so a game checked in one opens instantly in the other.

It flags two things:
- **Loved**: a praise theme's share of that week's *positive* reviews beats its 6-week median by 3 robust
  deviations, with at least 10 mentions. Themes: new content, runs better, developers listening,
  balance and feel, playing together. Positive reviews are the base, because a flood of negative
  reviews would otherwise hide all praise.
- **Fixed**: the first week a PatchPulse complaint theme falls to half or less of a spike flagged in
  the 6 weeks before, and at least 3 points below it.

**Helldivers 2, Jul 24 to Nov 21, 2026:** anti-cheat and mod complaints fell from 48% of all reviews to
22% the week of hotfix **7.2.3**, which restored cosmetic mods. They were still far above the 2-4% of
before 7.2.0. No praise theme jumped in this window. It was a hard window for the game, and the page
says so: one flag, not a list of wins.

**Keyword audit**: 8 random tagged positive reviews per theme, read by hand.

| Theme | Correct tags |
|---|---|
| New content | 6 / 8 (after widening it; it first tagged only 11 reviews) |
| Runs better | 7 / 8 |
| Developers listening | 5 / 8 before the fix below |
| Balance and feel | 7 / 8 |
| Playing together | 8 / 8 (on bare words like "friends"; now needs praise wording, see below) |

The audit found that wishes were read as praise ("hope Arrowhead will fix it and listen to the
community"). "Listen to" now does not count after will, and, should, please and similar words. This is covered by
tests. Bare topic words ("devs", "new content") were dropped early, because positive reviews in a bad
week often say things like "the devs ruined it, still fun".

A final review found "playing together" still matched bare words ("friends", "squad"), which caught
"my friends quit because of the patch". It now needs praise wording ("fun with friends", "great co-op").
That removed a weak Loved flag on Helldivers 2.

Limits: praise keywords are short and English only, so quiet games may flag nothing. Each group has
its own chart scale. A flag near a patch is a lead, not proof the patch caused it.

## Run it

```bash
uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt
.venv/bin/python fetch.py 553850 --days 120   # reviews + candidate patch dates
.venv/bin/python label.py 553850 --n 200      # label a random sample (resumable)
.venv/bin/python train.py 553850              # cross-validate + save model
.venv/bin/python pulse.py 553850 --name "Helldivers 2"   # writes docs/index.html
.venv/bin/python test_pulse.py
```

Find a game's app id in its Steam store URL: `store.steampowered.com/app/<APPID>/...`.

If the folder is synced by iCloud (Desktop or Documents on a Mac), create the venv as
`.venv.nosync` and link `.venv` to it, so iCloud doesn't try to upload it:
`uv venv --python 3.12 .venv.nosync && ln -s .venv.nosync .venv`.

After `fetch.py`, open `data/<APPID>_patches.csv` and check the dates against the official
patch notes. Remove news posts that are not patches; add any that are missing.

## How it works

1. **Data**: English reviews from Steam's `IUserReviewsService/GetAppReviews` API (Valve retired
   the old `appreviews` endpoint on 2026-10-22). Patch dates come from the game's Steam news
   feed. Account IDs are dropped at download time.
2. **Classifier**: TF-IDF (1-2 word n-grams) combined with keyword-match features, then one
   logistic regression per theme. Scored with 5-fold cross-validation against keywords alone.
   Themes with under 5 labeled examples fall back to keywords.
3. **Spike detector**: a theme's weekly share of all reviews is flagged when it exceeds the
   median of the previous 6 weeks by 3 robust deviations (scaled MAD), with at least 10 mentions
   and 50 reviews that week.
4. **Dashboard**: `pulse.py` fills the `dashboard.html` template with the week-by-week data as
   JSON and writes one static page to `docs/`, ready for GitHub Pages. No chart library: the
   chart is plain SVG drawn by a small script. Pick a spike to see its share against the
   baseline, the patches near it and what players wrote. Then confirm it or mark it a false
   alarm. Verdicts are saved in your browser only. The design follows the
   [Hallmark](https://github.com/Nutlope/hallmark) rules and its Console theme (dark graphite;
   amber marks your actions, blue marks measurements).

## Limits

- A spike near a patch is a lead, not proof the patch caused it. Review bombing, sales and
  news coverage also move the numbers.
- Only English reviews are counted.
- 200 labels is a small set, so per-theme scores are noisy.
- "Controls" appeared in only 1 of 200 labeled reviews, so its numbers come from keywords only.
