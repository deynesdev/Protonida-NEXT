# Launcher style

![The launcher's Play page](launcher.png)

The launcher is a GNOME app made with **libadwaita** (1.4 or newer, through PyGObject): a rounded Adwaita window, a sidebar of pages, boxed lists, pill buttons and toasts. It follows the system's light or dark style, accent colour and high contrast, because almost every colour and size comes from Adwaita itself.

The few looks Adwaita does not give live in one table, `STYLE` in `scripts/protonida-launcher.py`, and `build_css()` makes the launcher's small stylesheet from it. `python3 scripts/protonida-launcher.py --check-style` fails if that stylesheet holds any pixel size or colour that `STYLE` does not, so run it before every launcher change.

## What comes from Adwaita

- **Window**: `Adw.ApplicationWindow` (rounded corners, client-side decorations), `Adw.OverlaySplitView` like GNOME Settings: a sidebar listing the pages top to bottom (the launcher's state at its foot), the page on the right under its own header bar.
- **Buttons**: the main actions are pills: Play (sunset gradient), Customize, Stop (night violet), Preload All Shaders, Clear Shader Cache. Row actions (Apply, Preload, Save) are standard buttons.
- **Settings**: `Adw.PreferencesPage` and groups; each graphics setting is an `Adw.ComboRow`, each path an `Adw.EntryRow`, each start option an `Adw.SwitchRow`.
- **Messages**: Save and Optimised Settings also show a toast; clearing the shader cache asks with an `Adw.AlertDialog` (`Adw.MessageDialog` before libadwaita 1.5).

## STYLE

| Token | Value | Used for |
| --- | --- | --- |
| `r_card` | 12 | the Play page's banner (Adwaita's card radius) |
| `h_banner` | 300 | the banner's height |
| `hero`, `font_hero`, `track_hero` | 60, Montserrat then Cantarell, 2 | the big name PROTONIDA on the banner |
| `tag`, `track_wide` | 12, 1.6 | the line above the name |
| `on_banner`, `shade_top`, `shade_bottom` | white, a shade to 62 % black | banner text, and the shade that keeps it readable over any picture |
| `dot`, `r_round` | 8, round | the state dot at the foot of the sidebar |
| `w_sidebar` | 210 | the sidebar's width |
| `w_action`, `h_action`, `action_text` | 220, 52, 17 | the Play / Stop button (one size, so the swap moves nothing) |
| `play_from`, `play_to`, `stop_from`, `stop_to`, `on_action` | sunset orange to pink, night violet, white | Play (the sunset) and Stop (the night sky), taken from the banner; other buttons are stock Adwaita |
| `s6` … `s36` | Adwaita's 6 px grid | margins and spacing |

State colours are Adwaita's named colours: the dot is `@success_color` when ready or running, `@warning_color` while preloading, `@error_color` after an error.

## The scene

`draw_scene` draws the banner from nothing but shapes (sky gradient, stars, striped sun, two skylines, sea with the sun's reflection, palm silhouettes), always the same. Its colours are the `SCENE` table. **Nothing from the game is used, stored or shipped** (the asset policy). To use your own picture instead, put its path under Paths → Background image; it is read from your disk and never copied into the repository.

## States

The foot of the sidebar shows what the launcher is doing: **Ready**, **Starting**, **Running**, **Preloading** or an error (**Not started**, **Ended (exit n)**), with the dot's colour above. The line under the buttons says why. While shaders are made the bar is real, on the Play and Shaders pages: it is read from the runtime's own progress lines, says which of the two steps it is in (1 shaders, 2 pipelines), the percentage, the counts, and about how long is left; it pulses only until the first line arrives. `python3 scripts/protonida-launcher.py --self-test` checks the parser against those lines.

## Pages

**Play** (banner; one big Play button in the middle that turns into Stop while the game or a preload runs, also when the game was started before the launcher opened; Customize under it; start options, shader cache size), **Graphics** (Optimised Settings, the F1 menu's settings, extra `--set` switches), **Shaders** (cache folder with an open button, what it holds, when it last changed, the last preload; Preload All Shaders and Clear Shader Cache), **Paths**, **Log**. Save in the header bar keeps the graphics settings and paths and writes the game's settings file.
