# PatchPulse

Spot which player problems spike after a game update. PatchPulse tags negative Steam reviews
by issue theme (crash, performance, controls, balance, anti-cheat), tracks each theme week by
week, and flags unusual jumps near patch dates, with the actual reviews one click away.

## Results: Helldivers 2, Jul 24 to Nov 21, 2026

- **18,903** English Steam reviews analyzed, 9,507 of them negative.
- **12 issue spikes** flagged, all starting the week of patch **7.2.0** (Oct 20, 2026).
- The biggest one: **46%** of all reviews that week complained about the new anti-cheat
  (Easy Anti-Cheat) or the loss of mods, up from 2-4% in the weeks before. Crash and
  launch-failure complaints rose from about 2% to a peak of 16% of reviews.
- Review volume jumped about 7x that week (roughly 550 a week before, 3,984 that week), and
  every flagged theme stayed above its old level for the following four weeks.
- **Anti-cheat was not one of the planned themes.** Labeling showed it was the dominant
  complaint, and the original keyword rules were counting much of it as "balance". The theme
  was added after that.

### Classifier accuracy (5-fold cross-validation, 200 labeled negative reviews)

| Theme | Model P / R / F1 | Keywords P / R / F1 | Labeled positives |
|---|---|---|---|
| crash | 0.74 / 0.62 / **0.67** | 0.71 / 0.54 / 0.61 | 50 |
| performance | 0.64 / 0.95 / 0.77 | 0.64 / 0.95 / 0.77 | 19 |
| balance | 0.53 / 0.69 / 0.60 | 0.53 / 0.69 / 0.60 | 26 |
| anticheat | 0.80 / 0.94 / **0.87** | 0.79 / 0.95 / 0.86 | 79 |
| controls | too few to score | | 1 |

Macro F1: **0.728** model vs 0.710 keyword baseline. Plain TF-IDF + logistic regression scored
only 0.39, because 200 labels are too few for it to learn from words alone. Feeding the keyword
hits in as extra features fixed that.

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
4. **Dashboard**: one static HTML page in `docs/`, ready for GitHub Pages.

## Limits

- A spike near a patch is a lead, not proof the patch caused it. Review bombing, sales and
  news coverage also move the numbers.
- Only English reviews are counted.
- 200 labels is a small set, so per-theme scores are noisy.
- "Controls" appeared in only 1 of 200 labeled reviews, so its numbers come from keywords only.
