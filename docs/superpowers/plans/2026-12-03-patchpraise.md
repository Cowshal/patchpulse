# PatchPraise Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship PatchPraise, PatchPulse's little brother. It flags the weeks players loved an update
(Loved) and the weeks a complaint fell back after a patch (Fixed), for any Steam game, on namuduri.com.

**Architecture:** Add `buildPraise` and its helpers to the shared `web/pulse.js`. Teach the shared
`dashboard.html` to read product wording, accent and theme groups from the report. Make
`web/check.html` build both reports from one review download. Publish the pages to `~/namuduri-site`
under `/patchpraise/`.

**Tech Stack:** Plain JS (ES5 style, matching `pulse.js`), static HTML, Python test runner calling
`node`, a Cloudflare Worker with assets (unchanged).

**Spec:** `docs/superpowers/specs/2026-12-03-patchpraise-design.md`

## Global Constraints

- No new Steam requests and no Worker change. PatchPraise uses `/patchpulse/api/*`.
- Same window and limits as PatchPulse: `DAYS 120`, `MAX_REVIEWS 20000`, `MIN_REVIEWS 50`, English only.
- Same spike rule: `WINDOW 6`, `K 3`, `MIN_COUNT 10`, `MIN_TOTAL 50`, `FLOOR 0.01`.
- Fixed rule: drop below `median - K * max(MAD, FLOOR)`, and only where that median is ≥ 3% and the
  past window had ≥ `MIN_COUNT` mentions in total.
- A patch is near a flag when it falls within ±7 days of the flag's week start, as in PatchPulse.
- PatchPulse output must not change: `buildReport`, its parity test and `docs/index.html` stay as they are.
- Review text reaches the DOM only through `textContent` and `<`-escaped JSON.
- Spend no money: Cloudflare free plan only.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. A game with no praise flags and no fixes. The empty state must say so in PatchPraise words, not "complaints held steady".
2. A Fixed flag whose week has no positive review naming the theme. The quotes panel must say there are none, not render blank.
3. A game checked in PatchPulse before this release. Its cache holds no praise report, so PatchPraise must read reviews again, not crash.
4. A report from older code, without `copy` or `groups`. The dashboard must still render as PatchPulse.
5. A week with zero reviews of a theme after a tiny median, such as 1% falling to 0%. It must not be flagged Fixed.

---

### Task 1: Praise analysis in `web/pulse.js`

**Files:**
- Modify: `web/pulse.js`
- Test: `test_pulse.py` (new section after the parity test)

**Interfaces:**
- Produces:
  - `praiseTags(text) -> number[5]`, ordered `PRAISE = ['content','runs','devs','feel','together']`
  - `detectDrops(share, count, total) -> boolean[]`
  - `buildPraise(appid, name, reviews, patches, methodNote) -> report`. The report has every
    `buildReport` key, plus:
    - `kind: 'praise'`
    - `n_positive`
    - `groups: [{id:'loved', label:'What players loved', themes:[...5 praise ids]}, {id:'fixed', label:'What got fixed', themes:[...5 complaint ids]}]`
    - `copy` (see Task 2)
  - `themes` lists all 10 `{id,label,short,group}`. `series` and `baselines` are keyed by all 10 ids.
  - Each spike has `kind: 'loved'|'fixed'`. Ids are `loved-<theme>-<w>` and `fixed-<theme>-<w>`.
  - `spikes` is sorted by `abs(share - base)`, largest first.
  - `y_max` is computed over all 10 series.

- [ ] **Step 1: Write failing tests**, run through `node -e` like the parity test:
  - `praiseTags("The new warbond is amazing")[0] == 1`
  - `praiseTags("runs so smooth since the patch, crashes fixed")[1] == 1`
  - `praiseTags("Arrowhead actually listened to the community")[2] == 1`
  - `praiseTags("the buffs make every gun feel great")[3] == 1`
  - `praiseTags("best with friends")[4] == 1`
  - `praiseTags("boring")` is all zeros
  - `detectDrops([.15,.14,.16,.15,.15,.15,.05], [30]*7, [200]*7)[-1] is True`
  - `detectDrops([.01,.01,.01,.01,.01,.01,0], [5]*7, [500]*7)[-1] is False` (tiny median, Review Focus 5)
  - On the made-up reviews from the report tests, plus 8 weeks where week 7's positive reviews say
    "the new warbond is great" (40 of 100), `buildPraise` gives exactly one `loved` flag, theme `content`, `patches == "1.2.0"`.
  - Made-up reviews with a crash spike in week 5 that falls back in week 7 give a `fixed` crash flag in week 7.
  - A spike from `buildPraise` on a week with no positive crash-tagged reviews has `quotes == []`.
- [ ] **Step 2: Run `.venv/bin/python test_pulse.py`.** Expected: these new tests fail; every earlier block still prints "passed".
- [ ] **Step 3: Implement.**
  - Praise keywords use `kw()`, so word edges are Unicode-safe. Starting patterns, refined in Task 5:
    - content: `new (content|warbond|weapon|mission|map|mode|enemy|faction)s?|warbonds?|update (is|was) (great|amazing|awesome)|great update|\bdlc\b`
    - runs: `runs? (great|smooth|better|well)|smooth(er)?|optimi[sz]ed|stable|fixed|no more (crash|lag|stutter)|performance (is )?(better|great|improved)`
    - devs: `\bdevs?\b|developers?|arrowhead|listen(s|ed|ing)?|communicat|roadmap|patch notes`
    - feel: `\bbuff(s|ed)?\b|balanced|feels? (great|good|amazing)|gameplay|gunplay|combat`
    - together: `friends?|buddies|squad|co-? ?op|teammates?|randoms`
  - Loved flags: `detectSpikes` over each praise theme's weekly share of all reviews. Count only
    positive reviews toward a theme.
  - Fixed flags: complaint themes tagged with `KEYWORDS` on negative reviews, with the same shares as
    `buildReport`. Flag with `detectDrops`.
  - Quotes: for Loved, the top 2 tagged positive reviews by `votes_up`. For Fixed, the top 2 positive
    reviews that week tagged with that complaint theme ("no more crashes"). Either may be `[]`.
  - `what`: `'<label>, week of <day>'`. `mentions`: that week's count.
  - Refactor shared week and series code out of `buildReport` only if `buildReport`'s parity test
    still passes unchanged.
- [ ] **Step 4: Run the tests.** Expected: all blocks pass, including "web/pulse.js parity tests passed".
- [ ] **Step 5: Commit** `web/pulse.js test_pulse.py` with the message "Add PatchPraise analysis".

### Task 2: Shared template fill, and the dashboard reads praise reports

**Files:**
- Modify: `web/pulse.js` (add `fillTemplate`)
- Modify: `dashboard.html`
- Modify: `web/check.html` (`show` uses `fillTemplate`)
- Test: `test_pulse.py`

**Interfaces:**
- Produces:
  - `fillTemplate(page: string, data: report, homeHtml: string) -> string`. It does exactly what
    `check.html`'s `show` does today. The title prefix is `data.copy.product` or `'PatchPulse'`, and
    the noscript rows use `data.copy.empty` when there are no flags.
  - `report.copy`:
    - `product: 'PatchPraise'`
    - `accent: '#5FD38D'`
    - `flagWord: 'Flag'`
    - `empty: 'Nothing jumped this window'` and `emptyText: 'No praise rose far enough above its 6-week median, and no complaint fell far enough below it, to flag. The chart still shows each theme week by week.'`
    - `fact: ['Positive reviews', n_positive]`
    - `sibling: ['See what players complained about', '/patchpulse/check/?id=<appid>']`
  - A PatchPulse report built in the browser gets `copy = {sibling: ['See what went right', '/patchpraise/check/?id=<appid>']}` only.
- Consumes: Task 1's report fields.

- [ ] **Step 1: Write failing tests**, in node:
  - `fillTemplate('<title>{{TITLE}}</title>{{HOME}}<ul>{{NOSCRIPT_ROWS}}</ul>{{DATA_JSON}}', r, '<a>h</a>')` on a praise report contains `<title>PatchPraise: T</title>` and `<a>h</a>`.
  - A review text `</script><script>alert(1)` in a quote produces no `<script>alert(1)` in the output.
  - With no spikes, the output contains `Nothing jumped this window`.
- [ ] **Step 2: Run the tests.** Expected: they fail with "fillTemplate is not a function".
- [ ] **Step 3: Implement `fillTemplate`, and change `check.html`'s `show` to call it.**
- [ ] **Step 4: Change `dashboard.html`. Missing `copy` and `groups` mean PatchPulse exactly as today (Review Focus 4).**
  - Accent: `copy.accent` sets `--gold` on `:root`. One variable recolours brand, tags and selection.
  - The brand text becomes `copy.product`. A PatchPraise mark replaces the pulse polyline:
    `<polyline points="3,13 9,19 21,6">`, a check.
  - Add theme colours: `--content #F2C14E; --runs #3BB8AC; --devs #8592F2; --feel #EC84B5; --together #94CF68`.
    Complaint themes keep their colours.
  - Groups: a "Loved | Fixed" segmented switch above the chart, with the same tab styles as the
    existing chips and a 40px min height. `S.group` filters the chart lines, chips and the
    week-score bars to that group's themes. Selecting a flag sets `S.group` to the flag's `kind`.
    The default group is the group of the first flag, or `loved` when there are no flags.
  - Reader wording: a `fixed` flag says "down from" in place of "up from". The tag on a Loved or
    Fixed flag shows that word. The empty state uses `copy.empty` and `copy.emptyText` (Review Focus 1).
  - Quotes panel: when `s.quotes` is empty, show "No positive review that week named it." (Review Focus 2).
  - Facts row: the second fact is `copy.fact` when present.
  - Sibling link: when `copy.sibling` is present, add `<a class="home">` next to the existing home link.
- [ ] **Step 5: Run the tests, then regenerate the PatchPulse example and diff it.**
  - Run `.venv/bin/python test_pulse.py` and `.venv/bin/python pulse.py 553850 --name "Helldivers 2"`.
  - Expected: all tests pass. `git diff docs/index.html` shows only the template changes, and the
    `DATA_JSON` is unchanged.
- [ ] **Step 6: Commit** `web/pulse.js dashboard.html web/check.html test_pulse.py docs/index.html` with the message "Let the dashboard show PatchPraise reports".

### Task 3: One check builds both reports

**Files:**
- Modify: `web/check.html`

**Interfaces:**
- Consumes: `PatchPulse.buildReport`, `PatchPulse.buildPraise`, `PatchPulse.fillTemplate`.
- Produces:
  - Cache keys: `patchpulse-report-<id>`, `patchpraise-report-<id>`.
  - Indexes: `patchpulse-checked`, `patchpraise-checked`. Index entries are `{id,name,spikes,at}`.

- [ ] **Step 1: Pick the product from the path.** `/patchpraise/` means PatchPraise; anything else means PatchPulse.
  Set these per product:
  - `document.title`
  - the h1: "What went right after each update?" for PatchPraise
  - the lede
  - the brand mark and name
  - the example link: `/patchpraise/`, "Helldivers 2: what players loved and what got fixed"
  - `gameHref`: the product's own `/check/`
- [ ] **Step 2: Build both reports and cache both.**
  - After `readReviews` and `news`, build both reports and store both reports and both indexes.
  - Show the current product's report.
  - Read the cache for the current product only. A PatchPulse-only cache triggers a fresh read (Review Focus 3).
- [ ] **Step 3: Verify in the browser** at `wrangler dev` (`--compatibility-date 2026-05-22`, port 8787).
  - `/patchpraise/check/?id=2767030` renders a PatchPraise dashboard.
  - The sibling link then opens `/patchpulse/check/?id=2767030` instantly, from the cache.
  - `/patchpraise/check/?q=helldivers` lists matches.
  - `?id=abc` shows the ID error.
- [ ] **Step 4: Commit** `web/check.html` with the message "Check both products from one review download".

### Task 4: Helldivers 2 example and publishing

**Files:**
- Create: `web/example.js`
- Modify: `web/publish.sh`
- Modify: `pulse.py`, in `main()` only

**Interfaces:**
- Produces:
  - `node web/example.js` writes `docs/praise.html` from `data/553850_reviews.jsonl` and
    `data/553850_patches.csv`, using `buildPraise` and `fillTemplate`.
  - The home link is `https://namuduri.com/patchpraise/check/`, "Check another game".
  - `copy.sibling` is `['See what players complained about', 'https://namuduri.com/patchpulse/']`.
  - In `pulse.py main()`, the report gets
    `report["copy"] = {"sibling": ["See what went right", "https://namuduri.com/patchpraise/"]}`
    before `render_page`.

- [ ] **Step 1: Write `web/example.js`, and run it.** Expected: `docs/praise.html` exists, and opening it over `python3 -m http.server` shows flags.
- [ ] **Step 2: Rerun `pulse.py 553850 --name "Helldivers 2"`.** Expected: `docs/index.html` gains only the sibling link and the `copy` key.
- [ ] **Step 3: Extend `publish.sh`.** It also copies `docs/praise.html` to `<site>/patchpraise/index.html`
  and `web/check.html` to `<site>/patchpraise/check/index.html`.
- [ ] **Step 4: Run the tests.** Expected: all pass.
- [ ] **Step 5: Commit** `web/example.js web/publish.sh pulse.py docs/index.html docs/praise.html` with the message "Publish the PatchPraise example".

### Task 5: Keyword audit and README

**Files:**
- Modify: `web/pulse.js` (keywords only), `test_pulse.py`, `README.md`

- [ ] **Step 1: Read 8 random tagged positive reviews per Loved flag on Helldivers 2,** with seed 0, printed
  by a scratch node script. Count the correct tags per theme.
- [ ] **Step 2: Fix the keyword bugs found.** Add one regression test per bug in `test_pulse.py`, in
  the style of the "audit regression tests" block.
- [ ] **Step 3: Rerun `web/example.js` and the tests.** Expected: all pass.
- [ ] **Step 4: Add a README section "PatchPraise, the little brother".**
  - What Loved and Fixed mean.
  - The Helldivers 2 result.
  - The audit table, "Correct tags n / 8 per flag".
  - The limits: share of all reviews, so a flood of negative reviews can make praise look lower;
    and a flag is a lead, not proof.
- [ ] **Step 5: Commit** `web/pulse.js test_pulse.py README.md docs/praise.html` with the message "Audit PatchPraise keywords and document it". Push `feat/console-dashboard` and `feat/console-dashboard:main`.

### Task 6: namuduri.com

**Files:**
- Modify: `~/namuduri-site/site/index.html`
- Publish: `~/namuduri-site/site/patchpraise/*`, via `web/publish.sh ~/namuduri-site/site`

- [ ] **Step 1: Add a nav link "PatchPraise" to `/patchpraise/`, after PatchPulse.** Below the PatchPulse
  "Try it" form, add one line: "Its little brother, **PatchPraise**, finds what went right: the updates
  players loved and the fixes that worked." The PatchPraise name links to `/patchpraise/`.
- [ ] **Step 2: Check at 1440 and 390 in `wrangler dev`.** Expected: no wrap or overlap in the nav, and the line reads under the form.
- [ ] **Step 3: Commit in `~/namuduri-site`, then run `wrangler deploy < /dev/null`.**
- [ ] **Step 4: Verify live.**
  - `https://namuduri.com/patchpraise/` and `/patchpraise/check/` return 200.
  - A full live check of a game renders.
  - The sibling links work both ways.
