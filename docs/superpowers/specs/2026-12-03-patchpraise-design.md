# PatchPraise: design

PatchPraise is PatchPulse's little brother. PatchPulse shows a team which update made players angry.
PatchPraise shows the opposite: which updates players loved, and which fixes worked. Teams can then
repeat what went right.

## Intent

The user wants a sibling to PatchPulse that "functionally does the same thing" but finds "where
developers are improving or doing well so that for future endeavours they know what to replicate".
It is a portfolio piece on namuduri.com, next to PatchPulse, meant to impress people and work for any
Steam game right away.

## Goals

- Any Steam game, checked from the browser, free. Same search as PatchPulse (name, app ID, store link).
- Two kinds of flags on one dashboard:
  - **Loved**: in a week near a patch, the share of reviews that praise a theme jumps.
  - **Fixed**: in a week after a patch, a PatchPulse complaint theme falls well below its recent level.
- Each flag shows the patch near it and the actual reviews, like PatchPulse.
- A finished example: Helldivers 2, the same data as PatchPulse's example.

## Non-goals

- No Python pipeline, trained model or hand labels. PatchPulse needed Python to train its model;
  PatchPraise uses keyword rules only, in the browser.
- No new Steam requests and no change to the Worker relay.
- No server-side storage. Results stay in the visitor's browser, as in PatchPulse.

## Anti-goals

- Praise flags that are just noise. "Fun with friends" is in a fifth of all positive reviews every week. A
  flag must be a real change near a patch, or the page tells teams to copy the wrong thing.
- Claiming the patch caused the change. Like PatchPulse, a flag is a lead, not proof.
- Doubling the maintenance work. A fix to the shared parts must reach both products.
- Spending money.

## Constraints

- Cloudflare free plan: 100k Worker requests a day, shared with PatchPulse. One review download must
  serve both products.
- Same review window and limits as PatchPulse: English reviews, last 120 days, up to 20,000.
- The site's look: PatchPulse's dark dashboard. PatchPraise gets its own name, accent and mark.

## Approaches

- **A. A "Complaints | Wins" tab inside PatchPulse.** Least code, but it isn't its own product.
- **B. A sibling with shared parts.** Its own name, page and look. It reuses the relay, the review
  download, the spike rule, patch matching and the dashboard. **Picked by the user.**
- **C. A separate copy of PatchPulse.** Most independent, but every fix would have to be made twice. Dropped.

## Design

### Analysis (in `web/pulse.js`, shared)

`buildPraise(appid, name, reviews, patches)` sits next to `buildReport` and reuses its helpers: weeks,
medians, `detectSpikes`, `patchLabel`, `andList` and `shorten`.

- **Praise themes** are tagged on positive reviews only, by keyword rules. Starting set (the builder
  refines it against real reviews):
  - new content (warbond, new weapons, missions, update, content, features)
  - runs better (fixed, smooth, optimized, stable, performance improved, no more crashes)
  - developers listening (devs, developers, studio name, listen, communication, roadmap)
  - balance and feel (buffs, balance, feels great, gameplay, combat)
  - playing together (friends, squad, co-op)
- **Loved flags**: `detectSpikes` on each praise theme's weekly share of all reviews, with the same
  rule as PatchPulse (6-week median, 3 robust deviations, at least 10 mentions and 50 reviews).
- **Fixed flags**: a complaint theme, tagged with PatchPulse's own keywords, whose weekly share falls 3
  robust deviations below its 6-week median. *Builder's call:* to keep tiny themes from "dropping",
  require that median to be at least 3% and the theme to have had at least 10 mentions in the
  weeks before. A drop right after a spike is the "fix worked" case. The scale and floor are the
  same as for rises.
- Patches are matched to a flag the same way as in PatchPulse: within 7 days of its week. A flag with
  no patch nearby is still shown, and says so.
- The report has the same shape as PatchPulse's, plus `kind` on each flag (`loved` or `fixed`) and
  two theme groups.

### Dashboard (shared `dashboard.html`)

*Builder's call:* PatchPraise uses one template with PatchPulse, not a copy. The words that differ
come from the report (`D.copy`), as do the accent colour and the product name. The differing words
are headings, "up from" or "down from", the empty state and the facts row. This way a fix reaches
both products.

- The flag list holds both kinds, each tagged Loved or Fixed. They are sorted by how far each moved
  from its median.
- The chart has a "Loved | Fixed" switch: praise themes for Loved, complaint themes for Fixed. Ten
  lines at once would be unreadable.
- The reader shows the flag's share against its median, the patch near it, and the top two reviews
  by helpfulness votes.
- *Builder's call:* the accent is green, in place of PatchPulse's gold, for "went right". PatchPraise
  gets its own small mark, so the two products read as siblings.

### Pages and check flow

- `namuduri.com/patchpraise/` is the Helldivers 2 example. It is generated by `node` from the local
  `data/553850_*` files with a small script.
- `namuduri.com/patchpraise/check/` is the same `web/check.html`. It picks its product from the path.
  One review download builds both reports and caches both. A game checked in one product opens
  instantly in the other.
- Each dashboard links to its sibling for the same game ("See what players complained about" and
  "See what went right").
- On the namuduri.com home page, the PatchPulse section gets one line introducing its little brother,
  and the nav gets a PatchPraise link.

### Checks

- Tests in `test_pulse.py`, run through `node` like the parity test:
  - made-up reviews with a praise jump give one Loved flag
  - a complaint spike that falls back gives one Fixed flag
  - a theme with a tiny median gives no Fixed flag
  - keyword cases for each praise theme
- An audit like PatchPulse's: read 8 random tagged reviews per Loved flag on Helldivers 2. Fix keyword
  bugs it finds, and write the precision into the README.
- In the browser: the example, a live check, the cross-links, the cache shared between products, and
  phone layout.

## Left to the builder

The final praise keyword lists, the exact green, the mark, the wording of each label, and the README
section.
