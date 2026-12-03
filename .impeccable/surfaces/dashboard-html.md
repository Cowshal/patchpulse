---
version: 1
slug: "dashboard-html"
primary_target: "dashboard.html"
related_targets: ["site.html"]
---

# PatchPulse dashboard and website

Scope: `dashboard.html` (every game's dashboard, including the public Helldivers 2 copy in `docs/index.html`) and `site.html` (local search and progress pages). Mode: Operate.
Audience: recruiters from namuduri.com, studio community/live-ops staff, players. Job: see which complaint jumped after which patch, how far, and read the reviews behind it; record a verdict.
Constraints: one self-contained HTML file per page; no server for the dashboard; all text in via textContent; verdicts stay in localStorage.

## Direction contract

THESIS: Each flagged week is called like a broadcast stat moment: one announced number, the patch beside it, the reviews underneath. Refuses the grey KPI-card analytics dashboard.
OWN-WORLD: Deep stadium navy shell (#0E1A3A ground, #142350 panels, hairline #26335C grid), bone text #F4F6FB, secondary #A9B6DA. Each theme wears a team colour: crash #FF5A4E, performance #2EC4B6, controls #9BE15D, balance #7A8CFF, anti-cheat #FF7AB6. Gold #FFC233 is reserved for flags and the selected patch. Saira Condensed for numerals and headings, Figtree for text. Square-ish panels, 4px radius.
STORY: The visitor reads the biggest flag first, sees every theme that week on a scoreboard, scans the weekly chart by theme, reads the quoted reviews, then confirms or dismisses the flag and checks the method.
FIRST VIEWPORT: Top bar (brand, game, date range, "Check another game" when served). Below it, full width, the reader panel: the share at display size, theme and week, "was" median, patch, and a gold "Flag n of N" line. Under the reader a 12-column grid: theme scoreboard (4 cols, ranked rows with team-colour bars, share numerals, point change) beside the weekly chart (8 cols) with theme tabs. Primary action Confirm spike sits at the reader's right end.
FORM: Broadcast Stat Overlay, candidate 3 of 7 on my ordered list (seed:710689284fc9463b). Signature move: the reader panel led by one broadcast numeral (the gold-block lower-third was dropped on 2026-12-03 because it read as an ad). Raises: flags carried by form (taller doubled marks) not colour alone; gold reserved; hairline 12-column registration; review quotes reflow in whole cards.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
