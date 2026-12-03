# Launcher style

One rule: **the same kind of thing always looks the same.** Every button has the same corner radius, every card has the same corner radius, every field has the same height as the buttons beside it. Nothing in the window is sized, rounded or coloured by a number typed next to the widget.

The numbers live in one table, `STYLE` in `scripts/protonida-launcher.py`. `build_css()` makes the whole stylesheet from it. `python3 scripts/protonida-launcher.py --check-style` fails if the stylesheet holds any pixel size or colour that `STYLE` does not, so run it before every launcher change.

The look follows the structure of VILauncher's design notes (a radius scale, three control heights, a 4 px grid, one accent), with our own colour.

## Shape

| Token | px | Used for |
| --- | --- | --- |
| `r_control` | 8 | every button (Play, Stop, Save, Preload only, tabs' hover), drop-down, entry, text field, chip |
| `r_card` | 12 | cards and pop-over menus |
| `r_mark` | 4 | check marks, menu rows |
| `r_pill` | round | progress bars and scroll handles only |

A button is never square and never rounded by anything but `r_control`. If a new control needs a new radius, add a token and a row here first.

## Size and spacing

- Control heights: `h_sm` 32 (secondary actions, header buttons), `h_md` 36 (the default: buttons, drop-downs, entries), `h_lg` 48 (Play and Stop, and the tab strip).
- Spacing is a 4 px grid: 4, 8, 12, 16, 24. Pages pad 24, cards 16, rows 8 apart inside a card, cards 16 apart.
- Primary actions sit side by side at the same height (Play and Stop are both `h_lg`).

## Type

| Token | px | Used for |
| --- | --- | --- |
| `group` | 11, uppercase, tracked | the label above a card |
| `caption` | 12 | hints, chips |
| `secondary` | 13 | row labels |
| `body` | 14 | everything else |
| `lead` | 16 | the Play/Stop label (uppercase, tracked) |
| `section` | 20 | the name in the header, the one-line summary of the next start |
| `title` | 28 | reserved |

Sentence case everywhere, except the group labels and the Play/Stop buttons.

## Colour

Dark graphite and one accent (teal), so the colour means something:

- `ground` `#0f1115`, text `fg` and its 70 % / 50 % steps, fills at 4 / 7 / 11 % white, lines at 8 / 13 % white.
- `accent` (teal) is for the Play button, "Best for this laptop", the check mark, the current tab's underline, the progress bar and the Running / Preloading chip. Not for headings, body text or backgrounds.
- `bad` (red) is for Stop and for an error chip, nothing else.

## States

The chip in the header says what the launcher is doing: **Ready**, **Starting**, **Running**, **Preloading** or an error (**Not started**, **Ended (exit n)**). The line under the Play button says why. While shaders are made the progress bar moves; it is indeterminate until the runtime reports a count.

## Pages

Play (next start, Play/Stop, shaders), Graphics (the F1 menu's settings, Best, Save, extra switches), Paths (where things are), Log (output of the running game).

## Not done yet

Light theme, a determinate preload progress bar, the shader cache's size and age, a first-run check that names what is missing, an icon of its own. These are Track UI steps in `PLAN.md`.
