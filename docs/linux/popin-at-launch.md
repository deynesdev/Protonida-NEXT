# Pop-in at launch: what it is (2026-12-02, read-only, from `bench/sb6-privwine-noplaced-1`)

User: "I see stuff popping in each time we launch the game"; asked whether everything can be pre-warmed.

## Shaders/pipelines: already warm
- Host pipeline library: `loaded=2408 made=3` (make 585 ms each): only 3 pipelines built during a 300 s run.
- Shader cache `~/.cache/protonida-next/shaders` (101 MB) and `pipelines` (241 MB) populated.
- `victory.exe preload` (= `shaders` + `warm` + library) or F1 "PRELOAD SHADERS" would only add those few;
  re-run it after a translator/driver update. Not the cause of the pop-in.

## Textures: the cause
- `VICTORY_SMALL_WHEN_FULL`: **26,764 textures made from their small mip levels first** "for want of room", all grown later
  (blurry first, then sharp = visible pop/sharpen at every launch).
- First serving of indexed textures after load: up to 15-28k textures per 5 s, **5-11 frames late on average, 36-44 at most**
  (objects drawn late or without textures for 2-3 s at ~14 fps).
- Room: texture queue 5487 MB wanted vs a 4386 MB line (90 % of a 4874 MB budget): "no room, new textures wait".
  Card peak 5771 of 6141 MiB in every run.
- Textures come out of the title's memory each launch (the title streams them as the world loads), so they cannot be
  pre-baked to disk like shaders; the levers are room on the card and first-upload speed.

## Possible levers (not tested)
- Settings that free VRAM (lower render resolution, DLSS) give textures room: see the settings sweep
  (`docs/settings-sweep-2026-12-02.md`) for VRAM per config.
- Existing switches: `VICTORY_TEXTURE_FIRST_UPLOAD_MB` / `VICTORY_TEXTURE_FIRST_UPLOAD_WINDOW_MB` (first-upload budget),
  `VICTORY_TEXTURE_ROOM_PERCENT` (play sets 86, 80 with frame generation), `VICTORY_SMALL_WHEN_FULL`.
- A "hold the loading screen until the texture queue is drained" switch does not exist; would be new code.
