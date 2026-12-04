# Graphics settings sweep, Protonida-NEXT (2026-12-02)

> Paths such as `bench/...` and run names point at the maintainer's private benchmark folder, which is not part of this repository; the tables and conclusions are the result. Note: the sweep was run on the exe built from SandBar `deynes/best` (`07255e11`); this repository is built from SandBar `main` plus the Linux work, see the README.

The question: which F1-menu configuration gives the best balance of speed and picture on this laptop?
Setup: RTX 4050 Laptop (6 GB), system Wine 11.21 Staging (no private Wine, no `WINE_VK_PLACED_MAP`), release exe `07255e11`.

**Answer (updated after DLSS was fixed, see "DLSS fixed" below): Series S with DLSS performance (render 960x540,
output 1920x1080) is the best balance.** It measured 59.8 / 63.7 ms p50 against 66.4 / 83.8 ms for `BEST`, with the
same picture or slightly crisper and no artifacts. It needs the nvapi setup in the launcher, so a launcher change is
**proposed, not made**. Without DLSS every Series S configuration is CPU-bound and within noise of `BEST`. Series X costs
+50 to +110 ms per frame, and Series X with DLSS corrupts textures. Ray tracing runs at 0.2 to 2 fps and breaks the picture.
In the first 14 runs DLSS never ran (Streamline could not see the driver). The table below is from those runs.

## Method

- Harness: `bench/settings-sweep/sweep.sh` wraps `bench/m2-1/sandbar-run.sh`. Each config's menu rows go into the run's
  own `VICTORY_HOME/victory-settings.txt` (`bench/settings-sweep/cfg/<config>.txt`). In `play.rs` `settings()`, the
  `VICTORY_MENU_*` rows are read only from that file, not from `--set`, and the saved rows override the harness's
  `--series-s --dlss off`. `--no-framegen-ready` stays on, as in the launcher.
- Save: today's live save was copied to `bench/settings-sweep/save-before` before the first run and restored before
  every run, so all configs start from the same save. It was restored again at the end (`diff -r` identical). Each run's
  autosave is in `bench/sweep-<config>/save-after`. The old baselines `nb1-1` / `sb3-fates-off-2` (~5876 draws) are
  **not comparable** (save drift, per the SB6 session). Today's reference is `sb6-privwine-noplaced-1`: 74.2 ms p50,
  4426 draws.
- Runs: `DUR=200`, one run per config. Stats come from `mandy-ws-stats.py` through `bench/settings-sweep/stats.py`,
  which drops rows after 180 s. The window is 100-180 s: about 16 rows, 5 s apart.
- Screenshot: one per config, at 188 s, so it falls after the stats window and cannot stall a counted frame (the rule
  "never mix picture and speed" is kept). Full size is `bench/settings-sweep/shots/<config>-full.png` (1920x1133 window),
  640 px wide is `<config>.png`.
- Noise: n = 1, and the p90 rests on about 16 rows. The Series S configs below spread over 66-76 ms. Earlier same-config
  runs differed by 2-3 ms, and today's reference is 74.2 ms. Treat Series S differences under about 8 ms as noise.
- VRAM peak is 5764-5771 MiB in every run: the budget fills the card whatever the settings, so VRAM peak does not
  separate the configs.
- No device loss in any of the 14 runs (0 `887A0005` / device-removed lines).

## Results

prep / gpu / back = median ms of preparing / on the GPU / copying back (from the frame lines).

| config | menu rows (custom unless named) | fps p50 | frame p50 / p90 ms | prep / gpu / back | VRAM peak MiB | draws | device lost | picture | screenshot |
|---|---|---|---|---|---|---|---|---|---|
| **best** (launcher `BEST`) | Series S 720, DLSS off, RT off, light 0.8, fog 1 | **15.1** | **66.4 / 84.5** | 46.2 / 2.8 / 15.2 | 5771 | 4539 | no | Reference. Clean 720 picture with warm window light, soft but no artifacts, all objects present. | `shots/best.png` |
| s720-lean (Ultra preset without DLSS) | best minus light, fog, specular and water light, heat haze left out, 6 GB / 1.5 GB card budget | 14.2 | 70.1 / 85.6 | 47.4 / 3.5 / 19.8 | 5771 | 4536 | no | Same sharpness. Darker, harder shadows (no light estimate), slightly flatter. A worse picture for no gain. | `shots/s720-lean.png` |
| s720-painted4 | best + repainted textures every 4 frames | 13.2 | 75.5 / 93.0 | 45.3 / 2.5 / 21.2 | 5771 | 4470 | no | Same as best at this view. No visible gain. | `shots/s720-painted4.png` |
| dl-ultra (preset ultra) | Series S 540, DLSS perf (not running), everything off | 14.4 | 69.2 / 80.7 | 42.4 / 3.1 / 14.9 | 5771 | 4507 | no | Like s720-lean: darker and flatter lighting. Sharpness at the 720 level. | `shots/dl-ultra.png` |
| dl-low | Series S 540, DLSS perf (not running) | 13.7 | 72.9 / 87.2 | 45.7 / 5.2 / 22.5 | 5771 | 4571 | no | Slightly softer than best (yard and fence are blurrier). | `shots/dl-low.png` |
| dl-s626 | Series S 626, DLSS balanced (not running) | 13.1 | 76.2 / 91.4 | 42.5 / 3.8 / 20.5 | 5771 | 4508 | no | Close to best, a little softer. | `shots/dl-s626.png` |
| dl-medium (preset medium) | Series S 720, DLSS quality (not running) | 14.7 | 68.2 / 84.1 | 46.7 / 3.8 / 14.9 | 5771 | 4508 | no | **Artifact:** the left half of the window view is washed out white (tower and yard gone). Seen in one shot, may be transient. | `shots/dl-medium.png` |
| x1080 | Series X 1080 to 1440, DLSS off | 8.6 | 116.8 / 127.6 | 63.5 / 11.0 / 31.0 | 5771 | 5000 | no | Visibly sharper: finer fence mesh, yard figures readable. The best picture that still runs. | `shots/x1080.png` |
| dl-high (preset high) | Series X 1080 to 1440, DLSS quality (not running) | 7.1 | 140.8 / 180.7 | 48.6 / 41.6 / 50.6 | 5771 | 4994 | no | Between best and x1080, softer than x1080. Slower than x1080 for a worse picture. | `shots/dl-high.png` |
| x1440 | Series X 1440, DLSS off | 5.7 | 175.9 / 221.6 | 78.8 / 50.2 / 68.8 | 5771 | 4971 | no | Sharpest (yard figures clear), otherwise the same as x1080. | `shots/x1440.png` |
| s720-rtsw | best + RT software | 0.3 | 3372 / 14296 | 149 / 98 / 49 | 5764 | 2364 | no | **Broken:** pale, washed-out, posterized flat colours. The game is far behind (still in a cutscene at 188 s). Unplayable. | `shots/s720-rtsw.png` |
| s720-rthw | best + RT hardware | 0.2 | 4274 / 9770 | 200 / 36 / 68 | 5771 | 1769 | no | **Broken:** same washed-out, posterized look, still in a cutscene. Unplayable. | `shots/s720-rthw.png` |
| dl-veryhigh (preset very high) | Series X 1440, DLAA (not running), RT software | 0.3 | 3270 / 16259 | 247 / 54 / 227 | 5769 | 4020 | no | **Wrong lighting:** green tint on the walls, dark and blotchy. Unplayable. | `shots/dl-veryhigh.png` |
| dl-max (preset max) | Series X 4K, DLAA (not running), RT hardware, repainted every 4 | 2.0 | 506.6 / 745.3 | 389 / 98 / 353 | 5770 | 6068 | no | Very dark, crushed shadows, harsh contrast. Unplayable. | `shots/dl-max.png` |

- Montage of all 14 screenshots: `bench/settings-sweep/montage.png`.
- Full-size crops of the window view (sharpness check): `bench/settings-sweep/crops.png`.

## DLSS: requested but never running (important)

Streamline 2.14.16 loads from `release/nvidia-sdk/Streamline/bin/x64`, but every `dl-*` run logs
`DLSS Super Resolution is not supported here: no supported adapter found (6) ... driver 0.0.0 (needs 512.15.0)`
and `Ignoring plugin 'sl.dlss'`. Under Wine, Streamline cannot see NVIDIA's driver. The prefix has no `nvapi64.dll`
(dxvk-nvapi) and no `nvngx.dll`, although the driver ships `/usr/lib64/nvidia/wine/nvngx.dll`.
So the `dl-*` rows measure "DLSS mode chosen, no upscaler". The smaller Series S sizes then only soften the picture,
and none of them is faster.

The launcher's DLSS row turns on when `sl.interposer.dll` exists, which is true now. A user who picks DLSS in the launcher
gets a softer picture, or the dl-medium washout, and no speed-up.

## DLSS fixed (same day, later): retest of 2 DLSS configs

What was missing: NVIDIA's nvapi, which Wine does not have, and NGX. Done the way Proton 11.0 does it, with no download:

- Into `~/.local/share/sandbar/prefix/drive_c/windows/system32`, copied:
  - `nvapi64.dll` and `nvofapi64.dll` (dxvk-nvapi `proton-11.0-2e`, from the Steam install `Proton 11.0/files/lib/wine/nvapi/x86_64-windows`);
  - `nvngx.dll` and `_nvngx.dll` (from the driver, `/usr/lib64/nvidia/wine`).
- Registry: `HKLM\SOFTWARE\NVIDIA Corporation\Global\NGXCore` `FullPath=C:\Windows\System32`. The `system.reg` backup is
  `bench/settings-sweep/system.reg.before-ngxcore`.
- Per run, environment only (`bench/settings-sweep/sandbar-run-dlss.sh`, a copy of `sandbar-run.sh`):
  `WINEDLLOVERRIDES` gains `nvapi64,nvofapi64=n`, plus `DXVK_ENABLE_NVAPI=1` and
  `NVIDIA_WINE_DLL_DIR=/usr/lib64/nvidia/wine`. The prefix's `dxgi.dll` is already DXVK's (Fedora `wine-dxvk-dxgi` 2.7.1).
- Undo: delete the 4 DLLs and the registry key. The changes are listed in `bench/settings-sweep/prefix-changes.txt`.
- Result: `DLSS Super Resolution is supported on this GPU (driver 580.99)`, NGX 310.9.16. About 1 DLSS upscaling per
  frame, 0 failed. Without the nvapi env (the launcher today) DXVK hides the NVIDIA GPU and DLSS stays off.
  The first check without the registry key failed with "Missing NGX context".

| run | config | DLSS ran | fps p50 | frame p50 / p90 ms | prep / gpu / back | draws | device lost | picture |
|---|---|---|---|---|---|---|---|---|
| sweep-best (above) | Series S 720, DLSS off | - | 15.1 | 66.4 / 84.5 | 46.2 / 2.8 / 15.2 | 4539 | no | reference |
| **sweep-best-r2** | same, repeat (nvapi DLLs now in the prefix, not enabled) | - | 11.9 | 83.8 / 92.7 | 48.0 / 3.4 / 19.8 | 4481 | no | same as best |
| **sweep-dl-low** | Series S, DLSS performance 960x540 to 1920x1080 | yes | **16.8** | **59.8 / 77.0** | 41.2 / 1.4 / 15.8 | 4499 | no | Clean, as sharp as best or a little crisper (hair, fence). No artifacts. |
| **sweep-dl-low-r2** | same, repeat | yes | **15.7** | **63.7 / 76.6** | 42.5 / 2.4 / 15.5 | 4497 | no | Clean (`shots/dl-low-r2.png`). |
| sweep-dl-high | Series X 1080 to 1440, DLSS quality 1706x960 to 2560x1440 | yes | 5.8 | 172.9 / 222.1 | 106.9 / 19.1 / 75.6 | 5134 | no | **Broken:** the bunk is covered in corrupted rainbow textures, and an orange glitch strip runs on the window frame. Slower than DLSS off (140.8) and than native x1080 (116.8). |

- Series S with DLSS performance beat `BEST` in both pairs: p50 -6.6 and -20.1 ms, p90 -7.5 and -16.1 ms. `BEST` itself
  spread over 66-84 ms. Its gain comes from less preparing and copying back, about 4-6 ms. It is the only config that beat
  `BEST` twice. n = 2 each, so the size of the gain is uncertain (about 5-20 %), but the direction held both times.
- Whether the nvapi DLLs in `system32` (loaded but disabled without `DXVK_ENABLE_NVAPI`) slowed `best-r2` is not known;
  `best-r2` is within the range seen today (74.2 for the SB6 reference).
- Old no-DLSS runs were kept as `bench/sweep-dl-low-nodlss`, `bench/sweep-dl-high-nodlss`
  (`shots/*-nodlss*.png`). Pictures: `montage-dlss.png`, `crops-dlss.png`, `montage-r2.png`.

## Recommendation (first sweep, before the DLSS fix; superseded where it disagrees with the update above)

1. **Best balance: the launcher's `BEST`, unchanged** (Series S, 720, DLSS off, RT off, light 0.8, fog 1). It was the
   fastest config in the sweep (66.4 ms p50, n = 1, within noise of the other Series S configs), with a clean picture.
   Cheaper rows (lean, ultra) do not speed it up: the frame is CPU work (prep ~45 ms + copy back ~15-20 ms;
   GPU ~3 ms). They only make the lighting worse.
2. **Picture first: Series X 1080 to 1440, DLSS off.** Clearly sharper, at 8.6 fps instead of 15. Usable only if the
   CPU-side work gets much faster.
3. **Avoid:** any ray tracing (0.2-2 fps and a broken picture), and the DLSS rows until DLSS really runs. The
   very high and max presets are unplayable.

## Launcher updated (user said yes, 2026-12-02)

`protonida/scripts/sandbar-launcher.py` (the old copy is `bench/settings-sweep/sandbar-launcher.py.before-dlss`):
- `BEST` is now Series S, render size 540, DLSS performance, RT off.
- Every launch adds `nvapi64,nvofapi64=n`, `DXVK_ENABLE_NVAPI=1` and `NVIDIA_WINE_DLL_DIR`.
- `setup_nvapi()` copies the 4 DLLs into the prefix when they are missing or changed, and adds the NGXCore key once.
- The DLSS row is enabled only when Streamline and nvapi are both present (`dlss_ready`); otherwise it is forced off and
  the game falls back to 720.
- The UI note says to use DLSS with Series S.
- Checked with a dry run of `prepare()` (side effects stubbed): the env and settings file are as in `sandbar-run-dlss.sh`.
  It has not been launched from the GUI yet.
- The user's saved launcher config (`~/.config/protonida/sandbar-launcher.json`) still holds the old 720 / DLSS off and was
  not changed. "Best for this laptop" then Save applies the new `BEST`.

## Proposals before the user's answer (historical)

- Launcher (`sandbar-launcher.py`):
  - Add `nvapi64,nvofapi64=n` to `WINEDLLOVERRIDES`, plus `DXVK_ENABLE_NVAPI=1` and
    `NVIDIA_WINE_DLL_DIR=/usr/lib64/nvidia/wine`, so the DLSS row really works.
  - Change `BEST` to Series S, render size 540, DLSS performance.
  - Optionally, warn about or block DLSS on Series X (texture corruption seen in `dl-high`).
- If not taken: keep `BEST` as is. Then the launcher's DLSS row does nothing useful (no nvapi env), so it should be
  forced off or labelled.
- The prefix keeps the 4 DLLs and the NGXCore key either way. They are inert without `DXVK_ENABLE_NVAPI=1`;
  `prefix-changes.txt` says how to undo them.

## Files

`bench/settings-sweep/` (`sweep.sh`, `stats.py`, `cfg/*.txt`, `summary.txt`, `shots/`, `montage.png`, `crops.png`,
`save-before/`); runs in `bench/sweep-<config>/`.
