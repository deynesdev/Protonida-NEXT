# Launcher style

One rule: **the same kind of thing always looks the same.** Every button, chip, tab and one-line field is a full pill; every panel has the same corner radius; nothing in the window is sized, rounded or coloured by a number typed next to the widget.

The numbers live in one table, `STYLE` in `scripts/protonida-launcher.py`, and `build_css()` makes the whole stylesheet from it. `python3 scripts/protonida-launcher.py --check-style` fails if the stylesheet holds any pixel size, spacing, colour or line width that `STYLE` does not, so run it before every launcher change.

The direction is a game-launcher layout (full-bleed scene, floating icon rail, floating pill chips, one huge name, pill buttons) in a Vice City / Leonida night: deep violet, hot pink, sunset orange, cyan.

## Shape

| Token | px | Used for |
| --- | --- | --- |
| `r_pill` | fully round | every button (Play, Customize, Stop, Preload only, Save), chip, rail icon, window button, drop-down, one-line entry, progress bar, tooltip, scroll handle |
| `r_panel` | 24 | cards, the side rail, pop-overs, the log and switch text areas (a pill cannot hold several lines), the window itself |
| `r_mark` | 6 | check marks, menu rows |

A button is never square and never rounded by anything but `r_pill`. If a control needs another radius, add a token and a row here first.

## Size and spacing

- Control heights: `h_sm` 32 (secondary actions, window buttons), `h_md` 40 (the default: buttons, drop-downs, entries), `h_lg` 48 (Play, Customize, Stop and the rail's icons). Buttons that sit side by side share a height.
- Spacing is a 4 px grid: 4, 8, 12, 16, 24, 40. Pages pad 24 × 40, cards 16 × 24, rows 8 apart inside a card, cards 16 apart.
- Line widths: `w_line` 1 (borders), `w_focus` 2 (focus ring).

## Type

Montserrat if installed (the heavy name and the wide buttons are made for it), then Cantarell, then the system sans.

| Token | px | Used for |
| --- | --- | --- |
| `hero` | 76, black, tracked | the one big name (PROTONIDA) on the Play page |
| `section` | 20 | headings |
| `lead` | 16 | the one-line summary of the next start |
| `body` | 14 | buttons (large), everything else |
| `secondary` | 13 | row labels, buttons |
| `caption` | 12 | chips, hints, small buttons |
| `group` | 11, uppercase, tracked | the label above a card |

Buttons are uppercase and tracked; everything else is sentence case.

## Colour

- Night: `ground` `#0d0716`; panels are translucent violet (`glass` over the scene, `panel` for cards and text areas that must be readable).
- **Hot pink (`accent`)**: Play, "Optimised Settings", the current page in the rail, the check mark and the progress bar. Nothing else.
- **Cyan** is a ready or running dot, **sunset orange** a preloading dot, **red (`bad`)** Stop and errors.
- Text is white with 74 % and 52 % steps.

## The scene

`draw_scene` draws the backdrop from nothing but shapes (sky gradient, stars, striped sun, two skylines, sea with the sun's reflection, palm silhouettes), always the same. Its colours are the `SCENE` table. **Nothing from the game is used, stored or shipped** (the asset policy). To use your own picture instead, put its path under Paths → Background image; it is read from your disk and never copied into the repository.

## States

The chip at the top left says what the launcher is doing: **Ready**, **Starting**, **Running**, **Preloading** or an error (**Not started**, **Ended (exit n)**); its dot takes the colour above. The chip beside it shows the shader cache size (or "empty"). The line under the buttons says why. While shaders are made the bar is real, on the Play and Shaders pages: it is read from the runtime's own progress lines, says which of the two steps it is in (1 shaders, 2 pipelines), the percentage, the counts, and about how long is left (not before 3 % and 20 s, since an earlier guess is noise); it pulses only until the first line arrives. `python3 scripts/protonida-launcher.py --self-test` checks the parser against those lines.

## Pages

The rail's icons, top to bottom: Play (the hero), Graphics (the F1 menu's settings, Optimised Settings, Save, extra switches), Shaders, Paths, Log.

**Shaders** shows the cache folder, what it holds (shaders, pipelines, translated title), when anything in it last changed, and the last preload made from this launcher; it has the real progress bar, **Preload all shaders**, **Open folder** and **Clear shader cache** (asks first; it runs the runtime's own `clear-shaders`, which keeps saves, settings and the translated title).

## Not done yet

A first-run check that names what is missing, an icon of its own, a light theme (not planned: the look is night only). Track UI in `PLAN.md`.
