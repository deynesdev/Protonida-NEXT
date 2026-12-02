# Launcher `BEST` check (2026-12-02, run `bench/launcher-best-1`)

Why: the updated launcher (`scripts/protonida-launcher.py`, `BEST` = Series S 540 + DLSS performance, nvapi env) had only been dry-run.
Test: the launcher's own `preflight`/`prepare`/command via `bench/launcher-best-test.py` (no GUI), using
`default_config()` (new `BEST`, NOT the saved user config), Enter taps injected, 200 s, saves backed up and restored
(identical, `save-check.txt`). Nothing in the saved launcher config was touched.

Result:
- Starts and reaches the open world; no device loss (0 matches); settings file written as intended (series-s, 540, DLSS performance, RT off).
- Streamline loads under Wine, "DLSS on, scene at the performance scale (0.5)" in the log.
- Frame rate late in the run: 15.8-17.9 fps, 55.8-63.4 ms/frame (prepare ~38-42 ms, copy back 11-24 ms, GPU 0.4-3.9 ms), 4.4k draws.
  Consistent with the sweep's 59.8/63.7 ms p50. Picture not inspected this run.
- Streamline OTA/NGX updater warnings in the log are harmless (no downloads, as designed).

Not covered: the GTK GUI itself and the "Best for this laptop" button (needs the user at the screen), a picture check.
Next: the user presses "Best for this laptop" and Save in the launcher; then the remaining performance lever is CPU prepare/copy-back
(opportunities.md row 4: heap-aware dirty narrowing, design work, Opus high, fresh session).
