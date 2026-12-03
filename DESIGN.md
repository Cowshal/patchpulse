# PatchPulse design

Direction: **Broadcast Stat Overlay**. The dashboard reads like a sports broadcast's stat graphics: a navy studio ground, condensed numerals, and a lower-third slab that wipes in when a flagged week is picked.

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

Gold is never decoration. If something is gold, it is a flag or the patch being read.

## Type

- **Saira Condensed** 600/700/800: display, headings, all numerals, labels in caps.
- **Figtree** 400 to 700: body text, quotes, table cells.

Both load from Google Fonts.

## Layout

- One 12-column board with hairline gaps (`line`). Sections span 4, 8 or 12.
- `main.wrap` is a grid with a 28px gap.
- Below 1040px every cell spans the full width; below 640px the slab stacks and drops its cut corners.

## Signature parts

- **Slab** (`#reader`): a gold FLAG block beside a bone card, both cut with `clip-path` polygons. It wipes in with `clip-path: inset()` over 460ms when a flag is picked. Reduced motion turns the wipe off.
- **Flags by form**: a flagged week is drawn as a doubled, taller mark, so it reads without colour.
- **Quotes**: whole cards that reflow, never cut mid-quote.
- **Search slab** (`site.html`): the same gold label plus bone field, used for the game input.

## Rules

- Text goes into the DOM through `textContent` only.
- Verdicts stay in `localStorage` under `patchpulse-verdicts-<appid>`.
- The page works without JavaScript through the `noscript` list of flagged weeks.
