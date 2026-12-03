# PatchPulse design

Direction: **Broadcast Stat Overlay**. The dashboard borrows a sports broadcast's stat graphics, kept quiet enough for a working tool: a navy ground, condensed numerals for every number, and sentence-case text for everything else.

Applies to `dashboard.html` (rendered into `docs/index.html` by `pulse.py`) and `site.html` (the local Flask search and progress page).

## Colour

| Token | Value | Use |
|---|---|---|
| navy | `#0E1A3A` | page ground |
| panel | `#142350` | cards, board cells |
| panel-2 | `#1B2C63` | raised cells, hover |
| line | `#26335C` | hairline grid |
| line-2 | `#3A4A80` | stronger rules, inactive tracks |
| bone | `#F4F6FB` | slab card, inputs, primary text |
| mist | `#A9B6DA` | secondary text |
| ink-2 | `#4A5683` | text on bone |
| gold | `#FFC233` | flags and the selected patch only |

Theme colours (one per complaint theme): crash `#FF5A4E`, performance `#2EC4B6`, controls `#9BE15D`, balance `#7A8CFF`, anticheat `#FF7AB6`.

Gold is never decoration and never a filled block. It marks flags in small doses: the flag rank, outlined Flag tags, deltas, the flagged week and its patch in the chart, and the search field's focus ring.

## Type

- **Saira Condensed** 600/700: the wordmark and every number (shares, counts, deltas). Numbers are the broadcast voice.
- **Figtree** 400 to 600: headings (sentence case, 600), body text, labels, buttons, table cells.

Both load from Google Fonts.

## Layout

- One 12-column board with hairline gaps (`line`). Sections span 4, 8 or 12.
- `main.wrap` is a grid with a 28px gap.
- Below 1040px every cell spans the full width; below 640px the reader stacks into one column.

## Signature parts

- **Reader** (`#reader`): a panel like the rest of the board, led by the big share number, then the theme and week, the facts, and a gold "Flag n of N" line with the verdict status. Confirm (bone fill) and Mark false alarm (outline) sit on the right. Content fades in over 220ms when a flag is picked; reduced motion turns it off. No filled gold blocks, slanted cuts or drop shadows: those read as an ad banner (user feedback, 2026-12-03).
- **Flags by form**: a flagged week is drawn as a doubled, taller mark, so it reads without colour.
- **Quotes**: whole cards that reflow, never cut mid-quote.
- **Search field** (`site.html`): a plain label above a dark panel input; gold border and ring on focus.

## Rules

- Text goes into the DOM through `textContent` only.
- Verdicts stay in `localStorage` under `patchpulse-verdicts-<appid>`.
- The page works without JavaScript through the `noscript` list of flagged weeks.
