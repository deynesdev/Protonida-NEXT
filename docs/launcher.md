# Running and building it

Details of the first start, data folders, Steam and building from source.
Moved here from the README. Back to the [README](../README.md).

## The first start

- NVIDIA's DLSS and frame generation files (about 70 MB) are NVIDIA's and are
  not part of this program. Fetch them into your Wine prefix with
  `scripts/get-nvidia-dlss.sh <wine prefix>`; without them the game still runs,
  with its own upscaling and no frame generation.
- Settings, saves, caches, logs and NVIDIA's and AMD's files are kept under
  `%LOCALAPPDATA%\victory` inside the Wine prefix.
- To use another directory, set `VICTORY_HOME` in the environment, then run
  `wine victory.exe config` to check the cache and save directories. Use an
  absolute path outside the repository.
  VIctory creates missing directories. Existing files stay in their original location.
  To keep using existing saves, copy the `data` folder with the game closed or
  point `VICTORY_DATA_DIR` at the existing folder.
- `VICTORY_CACHE_DIR` and `VICTORY_DATA_DIR` each override the corresponding
  `[paths]` entry in `victory.toml`. Those entries take precedence over the
  `cache` and `data` defaults under `VICTORY_HOME`. The Pareto launcher uses
  `cache-pareto` unless `VICTORY_CACHE_DIR` is set. GPU drivers and third-party
  SDKs manage their own internal caches separately.
- You need Windows 10 or 11, 32 GB of RAM or more, an SSD and an NVIDIA
  GeForce RTX card with a recent driver. This repository and its releases
  contain no game files.
- **The first start of each new version makes every shader first.** A new
  `victory.exe`, with DLSS frame generation on, runs at about 14 fps on its first
  start and normally from then on. So the first start translates and builds
  every shader before the game's first frame, says so on the console, and then
  plays at the usual frame rate. It takes a while, and it doesn't happen again
  for that version (a mark is kept in `%LOCALAPPDATA%\victory\warmed`). The
  older behaviour, play ten seconds and start the game again, is still there:
  `--set VICTORY_WARMUP_RESTART=10`.

## Building it

See [docs/linux-proton.md](linux-proton.md) for cross-building `victory.exe` on
Linux and running it under Wine/Proton or with `scripts/protonida-launcher.py`.
The diagnostics build, slower but with more in the log and the F3 panel, adds
`--profile diag --features diagnostics`.

## Starting it through Steam (controller support)

A game started outside Steam gets neither Steam's overlay nor Steam Input,
which is what a Stadia controller needs (over Bluetooth it is a generic HID
pad, not XInput, and Steam Input is what turns it into the virtual Xbox pad the
title reads). Steam starts `victory.exe` itself:

1. Steam, **Games → Add a Non-Steam Game → Browse** → your `victory.exe`
   (`target\release\victory.exe` after a build, or the release's), then
   **Add Selected Programs**. Rename it if you like (right-click, Properties).

2. Right-click it, **Properties → Launch Options**, and put `play` and the path
   of **your own** `game_scarlett_master.exe` there:

   ```
   play "D:\Games\MyDump\game_scarlett_master.exe"
   ```

   Switches go after it as `--set NAME=VALUE`, e.g.
   `play "D:\Games\MyDump\game_scarlett_master.exe" --set VICTORY_AMBIENT=0.8`.
   A `victory.exe` beside `game_scarlett_master.exe` needs no launch options.

3. Controllers: Steam, **Settings → Controller** — turn on **Steam Input for
   Xbox/PlayStation controllers** and **Generic Gamepad Configuration Support**
   (a Stadia controller is a generic pad, so that second one is what makes
   Steam Input answer for it). Start the game from Steam and, in its controller
   settings, pick a gamepad template.

   The game has to be started from Steam for this: Steam Input only reaches a
   game Steam itself started. Pair the controller first (Stadia: hold
   **Stadia** + **Y** until the light flashes; Windows, Settings, Bluetooth),
   and check under Settings → Controller that Steam lists it.

   If nothing answers in the game, start it once with
   `... --set VICTORY_GAMEPAD_LOG=1`: the log
   (`%LOCALAPPDATA%\victory\logs`, the file the console names on its `Log:`
   line) then says, per pad slot, which XInput path answered and what the pad
   sent, or that no pad answered it at all.

   **F1's MOUSE AND KEYBOARD (`VICTORY_MNK=1`) turns the pad reader off
   altogether** — the mouse and the keyboard stand in for the pad instead, and
   then neither the Stadia controller nor Steam Input's virtual pad is read.
   For a controller, switch MOUSE AND KEYBOARD off in F1 (the console line
   `mouse/keyboard on: ...` at the start says when it is on).

- The whole chain is what Steam started (`victory.exe`, the title), so Steam
  counts the game as running and keeps its overlay and Steam Input on it until
  the game window closes.
- **`victory.exe` in your dump's folder instead:** add *that* to Steam with no
  launch options — started with no arguments it plays the title beside it. Its
  F1 menu saves to `%LOCALAPPDATA%\victory\victory-settings.txt`.

## Launching on Linux

Use `scripts/protonida-launcher.py` for a graphical launcher, or run
`wine victory.exe play <path to game_scarlett_master.exe>` directly. Fetch
NVIDIA's DLSS and frame generation files once with
`scripts/get-nvidia-dlss.sh <wine prefix>`. Alt+Enter toggles borderless full
screen; exclusive full screen isn't used. The launcher prints its log path at
startup. Run `wine victory.exe config` to see the active save directory.

If the menu works but loading a scene closes the game, see the
[memory troubleshooting guide](windows-memory.md). It shows how
to check memory on systems with 32 GB of RAM or GPUs with 8 GB of VRAM.
