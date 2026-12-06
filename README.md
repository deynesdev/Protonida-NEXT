<div align="center">

# Protonida-NEXT

**Run an Xbox Series game on Linux through Wine: the title's own x86-64 code executes natively (no CPU emulation), with D3D12 on Vulkan via `vkd3d-proton` and optional NVIDIA DLSS. Tuned and measured on a 6 GB RTX 4050 Laptop.**

[![Platform](https://img.shields.io/badge/Platform-Linux%20·%20Wine%20·%20vkd3d--proton-informational?style=flat-square&logo=linux&logoColor=white)](docs/installation.md)
[![Status](https://img.shields.io/badge/Status-experimental%20·%20~20%20fps-orange?style=flat-square)](#project-status)
[![GPU](https://img.shields.io/badge/Tested-RTX%204050%20Laptop%206%20GB-76B900?style=flat-square&logo=nvidia&logoColor=white)](#what-is-measured-today)
[![DLSS](https://img.shields.io/badge/DLSS-works%20under%20Wine-76B900?style=flat-square&logo=nvidia&logoColor=white)](#dlss-under-wine)
[![Rust](https://img.shields.io/badge/Built%20with-Rust-orange?style=flat-square&logo=rust)](https://www.rust-lang.org/)
[![License](https://img.shields.io/badge/License-GPL--3.0--or--later-blue?style=flat-square)](LICENSE)

</div>

---

## Contents

- [Project status](#project-status)
- [What this project is for](#what-this-project-is-for)
- [What makes it special](#what-makes-it-special)
- [How it works](#how-it-works)
- [What is measured today](#what-is-measured-today)
- [Installation](#installation)
- [Controllers](#controllers)
- [Troubleshooting](#troubleshooting)
- [Under the hood](#under-the-hood)
- [Roadmap](#roadmap)
- [Versioning and releases](#versioning-and-releases)
- [Contributing](#contributing)
- [Credits](#credits)
- [License](#license)

## Project status

| | Status |
|---|---|
| Current performance | **19.9-20.4 fps**, about 50 ms a frame (v0.5.0, Series S, 540p → 1080p with DLSS Performance) |
| Target | Steady 30 fps |
| Tested GPU | RTX 4050 Laptop, 6 GB (one machine) |
| Tested OS | Fedora 44 (Linux 7.2); other distributions unverified |
| Rendering | D3D12 through `vkd3d-proton` (Vulkan) |
| DLSS Super Resolution | **Verified** under Wine (benchmark runs) |
| Frame generation | **Unavailable** under Wine |
| Ray tracing | **Unavailable** in practice (0.2-2 fps, broken picture) |
| Series X profile | **Experimental** (3-9.5 fps with DLSS, one device loss in 7 runs) |
| Controllers | DualShock 4: **Verified** (button mapping is correct, rumble works as intended). DualSense: **Implemented**, same HID reader, not separately verified |
| Installation | Manual source build (the *launcher* is one-click; the install is not) |
| Maturity | Experimental |

**This is an active research project, not a finished compatibility layer.** Performance and compatibility claims come from testing on one machine. Other GPUs, vendors, drivers and VRAM sizes are not assumed to work and must be verified independently.

Labels used in this document: **Verified** = tested in an actual game session or benchmark run · **Implemented** = in the code, not fully tested here · **Experimental** = works only under limited conditions · **Unavailable** = not implemented or known not to work.

## What this project is for

**Protonida-NEXT exists to make one thing true: the Xbox Series build of a big open-world game plays well on an ordinary Linux gaming laptop.**

The title's own x86-64 code runs natively under Wine: there is **no CPU emulation**, but this is not a native Linux port either. The runtime (`victory.exe`) still provides the console's services (high-level emulation of the console OS and APIs), recompiles the console shaders to DXIL, and sends the graphics calls to `vkd3d-proton` (D3D12 on Vulkan). Protonida-NEXT is that runtime **plus what is needed to make it work on Linux and NVIDIA**: the Wine setup, a patched `wineserver`, a working DLSS route, a launcher, and a body of measurements that says what helps and what does not.

**The aim:** Series S picture quality at a steady 30 fps on a 6 GB RTX 4050 Laptop, the project's primary low-end performance target. **Today it runs at about 20 fps: playable-ish, not finished** (see [what is measured today](#what-is-measured-today)). Results on other hardware are not assumed.

> **No game files, keys, dumps or assets are in this repository.** You need your own legally obtained copy of the title. Not affiliated with or endorsed by the title's developer or publisher, NVIDIA, Microsoft or Sony. See [docs/asset-policy.md](docs/asset-policy.md).

## What makes it special

| | |
|---|---|
| 🐧 **Linux-first** | The upstream runtime is written for Windows; here the target is **Fedora + Wine + NVIDIA**, with a tested install path, a Linux launcher and Linux-specific fixes. |
| 🎮 **DLSS under Wine** *(Verified)* | NVIDIA DLSS Super Resolution runs through Streamline on Linux ([how](#dlss-under-wine)). The best balance found is **960x540 rendered, 1920x1080 shown** at about 60 ms/frame. |
| ⚡ **A patched `wineserver`** *(Verified)* | The title maps ~29,000 memory views; stock Wine scans them linearly on every call. Indexing them by address cut CPU prep from ~950 ms to ~74 ms per frame in an A/B of the same older build ([details](#the-patched-wineserver)). Without it the game is unusable. |
| 🖱️ **One-click launcher** | A GTK4 launcher for the game's own F1 graphics menu, with an **"Optimised Settings"** button that reads this machine's CPU, GPU, RAM and power state and picks settings for it, starting from the measured best on the reference laptop. It launches the game in one click; it does **not** install anything ([installation](docs/installation.md)). |
| 📏 **Everything measured, negatives included** | A 14-configuration settings sweep with screenshots, and write-ups of experiments that did **not** pay off. See [docs/linux](docs/linux/). |
| 🎛️ **Controllers** | DualShock 4 is read straight from HID, over USB or Bluetooth, with rumble, and is **verified** in play. DualSense uses the same reader ([controller notes](#controllers)). |

## How it works

```mermaid
flowchart LR
    A["Title's own x64 code<br/>runs natively"] -->|Wine| B["victory.exe<br/>runtime + HLE services"]
    B --> C["Console shaders<br/>recompiled to DXIL"]
    C --> D["vkd3d-proton<br/>D3D12 on Vulkan"]
    D --> E["NVIDIA GPU"]
    B -.->|"Streamline + dxvk-nvapi"| F["DLSS upscale<br/>540p to 1080p"]
    F --> E
    B <-->|"patched wineserver<br/>views indexed by address"| G["Wine server"]
    L["protonida-launcher.py<br/>F1 settings, Optimised preset"] --> B
```

## What is measured today

**Setup.** One machine: **Fedora 44** (Linux 7.2), Ryzen 5 7535HS, 30 GB RAM, **RTX 4050 Laptop 6 GB** (driver 580.196.07), **Wine 11.21 Staging**, `vkd3d-proton` 3.2-dev (`71cae09`), 2026-12-02. Open world, release build, Series S profile unless stated.

**Method.** Same save restored before every run; shaders preloaded first so the run measures the game, not shader building; frame time is the **p50 over a window late in a 200 s run** (about 16 frame lines, 5 s apart), taken from the runtime's own frame log. Runs per row are named below; a single run is noise-limited to roughly 8 ms. Details: [docs/linux/settings-sweep.md](docs/linux/settings-sweep.md).

| Setting | Frame time | fps | Picture |
|---|---|---|---|
| **Series S, 540p → 1080p, DLSS Performance** *(launcher Optimised Settings; v0.5.0 release tarball, preloaded, 2 runs, 2026-12-04, [notes](docs/releases/v0.5.0.md))* | **49.1-50.3 ms** | **19.9-20.4** | clean, a little crisper |
| Series S, 720p, no DLSS *(v0.5.0, copy-back classes on, 2026-12-04)* | 60.4-63.5 ms p50 | 15.7-16.6 | clean, soft |
| Series S, 540p → 1080p, DLSS Performance *(v0.4.0, preloaded, 2 runs)* | 60.5-62.3 ms | 16.1-16.5 | before the launcher's settings and DLSS reached the game (#18) |
| Series X, 1080p-1440p, no DLSS | 117 ms | 8.6 | sharpest that still runs |
| Series X + DLSS Quality *(2026-12-03, 7 runs, before the 0.4.0 version bump)* | 105-305 ms p50 | 3-9.5 | **Experimental.** Starts and runs; no corrupted textures in any screenshot (2026-12-02: rainbow textures); **one device loss in 7 runs** and a 3 fps run: it sits at the 6 GB limit, avoid for play |
| Any ray tracing | seconds per frame | 0.2-2 | **Unavailable** in practice: broken picture |

### How the frame time adds up

Per-frame stages from the runtime's frame log, Series S + DLSS, v0.5.0 nightly `a690864` (2026-12-04, three intervals between 150 and 230 s of one run: 47.9-53.0 ms per frame):

| Stage | Median | Note |
|---|---|---|
| CPU "preparing" | ~34-38 ms | includes the host copies (13-17 ms, about 20 MB a frame) |
| Copy-back | 3.8-4.9 ms | after the GPU work (classes on); was 11-24 ms before copy-back classes (#20) |
| GPU | 0.7-1.7 ms | nearly idle |

Inside preparing (about 36 ms), the biggest parts are front refreshes (~10.6-12 ms), mirror sends (~7.5 ms), the step walk (~5 ms), write-watch (~4.8 ms) and the last flush plus heap waits (~5 ms). The next step is a breakdown of the mirror sends.

The stage medians are separate columns of the frame log, so they do not have to sum to the frame time exactly. In these runs the GPU is nearly idle and the remaining gap to 30 fps is CPU-side memory work; that is where the next work goes.

**These ~34-38 ms are not a continuation of the "950 ms → 74 ms" figure.** That pair is a stock-vs-patched `wineserver` A/B on an **older build** of the same effort (2026-11-29, different scenario and settings; its frame median was 220 ms). Today's figure is a later build with other settings. The two should not be read as one progression, and no claim is made about how much of the difference between 74 and ~36 ms comes from which change.

The full settings table and screenshots: [docs/linux/settings-sweep.md](docs/linux/settings-sweep.md). The launcher check: [docs/linux/launcher-best-check.md](docs/linux/launcher-best-check.md).

**Known problems**
- Not yet 30 fps. Frame pacing is CPU-bound.
- Textures pop in for the first moments after launch (VRAM pressure, not shaders): [docs/linux/popin-at-launch.md](docs/linux/popin-at-launch.md).
- Frame generation is **Unavailable** under Wine (the launcher passes `--no-framegen-ready`).
- PlayStation button icons are **not** drawn yet (the game ships Xbox prompts; see the [roadmap](#roadmap)).

## Installation

**Supported and tested: Fedora 44 only; other distributions are unverified.** There is **no one-click installation**: you build a small development environment (`victory.exe`, DXC DLLs, `vkd3d-proton`, a patched Wine server, a Wine prefix, optional NVIDIA DLSS files). What *is* one-click is the **launcher**, once that is done. Full step-by-step guide: **[docs/installation.md](docs/installation.md)**.

**You need** (minimum / tested versions are in the guide): an NVIDIA RTX with Vulkan and 6 GB or more (driver 580+), Wine 11.x **Staging** with `/dev/ntsync`, 32 GB RAM recommended, about 20 GB of disk, and **your own dump** of the title's Xbox Series build v1.0.2.1 (`game_scarlett_master.exe`).

**Overview**
1. Install packages and check `wine --version` reports 11.x Staging.
2. Clone this repository and make `~/.local/share/protonida-next`.
3. Build `victory.exe` with llvm-mingw (`cargo build --release --locked --target x86_64-pc-windows-gnullvm -p victory`).
4. Put Microsoft's `dxcompiler.dll` and `dxil.dll` next to it.
5. Build `vkd3d-proton` at commit `71cae09` or newer (with submodules).
6. Build the patched `wineserver` (`scripts/build-wineserver.sh`).
7. Create the Wine prefix.
8. Optional: add the NVIDIA DLSS files (Streamline, dxvk-nvapi, NGX).

**Launch**

```bash
/usr/bin/python3 scripts/protonida-launcher.py
```

Use the **system** Python (it has the GTK 4 bindings). Set *Game exe* in **Paths**, press **Optimised Settings**, then **Save** and **Launch**. On first start it builds shaders for a while. The intro movies play; tick **Skip the intro movies** in the launcher to skip them. See [step 9 of the guide](docs/installation.md#9-launch) for the app-menu entry and log locations.

## Controllers

**DualShock 4: verified in a play session** (buttons map correctly, rumble works). DualSense: implemented, not separately verified. DualShock 4 and DualSense (and the DS4 wireless adapter) are read directly from HID, over USB or Bluetooth, including rumble; other pads work as XInput or generic HID. Pair a DS4 with `bluetoothctl` (hold **PS + Share** until the light bar flashes, then `pair`, `trust`, `connect`). The kernel's `hid_playstation` driver exposes it and the game's HID reader opens `/dev/hidraw*`. If the pad is not seen, check that its `/dev/hidraw*` node is readable by your user. Prompts in the game are Xbox-style for now.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `A game is already running` | another `victory.exe` process; check `pgrep -af victory.exe` |
| `dxcompiler.dll missing` | the DXC pair must sit next to `victory.exe` (installation step 4) |
| `d3dcompiler_47.dll missing in the prefix` | installation step 7 `winetricks` |
| about 1 fps, wineserver at 80 % CPU | a stock `wineserver` is running; `readlink /proc/$(pgrep -x wineserver)/exe` must show the patched one |
| DLSS row greyed out | installation step 8 files missing |
| Crash at a compute shader on start | `vkd3d-proton` 3.1: use `71cae09` or newer (step 5) |
| Device lost after minutes | VRAM full on 6 GB cards: close other GPU programs; Series X + DLSS peaks at ~5.8 GB of the 6 GB and lost the device once in 7 runs |

More: [docs/troubleshooting.md](docs/troubleshooting.md) and [docs/linux-proton.md](docs/linux-proton.md) (the upstream's own Linux notes).

---

## Under the hood

### DLSS under Wine
Streamline cannot see the NVIDIA GPU unless DXVK's nvapi layer and NVIDIA's NGX files are in the prefix and `DXVK_ENABLE_NVAPI=1` is set (otherwise it reports "no supported adapter, driver 0.0.0"). The launcher does all of that. Result (verified in the runs above): the title renders 960x540 and DLSS Performance outputs 1920x1080.

### The patched wineserver
The title maps its memory in 64 KiB pages, one Wine view each (~29,000). Stock `wineserver` scans every view of the process on each map and unmap (about 1 ms a call) and the game waits on it. The patch indexes views in a red-black tree keyed by address. In an A/B of the **same older build** (stock vs patched server, 2026-11-29, RTX 4050 Laptop, Wine 11.21, 2 patched runs against several stock runs), CPU preparing per frame went from ~950 ms to 74 ms and wineserver CPU from 0.85 to 0.05 core. That is the effect of the patch alone. It is **not** a step in a series with today's ~34-38 ms: that figure is a different, later build and scenario (see [how the frame time adds up](#how-the-frame-time-adds-up)). It is a patch to Wine, under Wine's LGPL-2.1-or-later.

### Measured and rejected
Negative results matter as much as wins. Tried, measured and left out: barrier narrowing, guard-hot hysteresis, a placed Vulkan memory map in a patched Wine (no gain beyond noise), reordering block-fate sweeps, and the four jaxe ports (2026-12-04: p50 64-66 ms with them against 66-68 ms without, inside the noise). Also no gain beyond noise on the reference laptop (2026-12-04): landing one flight at a time (`VICTORY_RELAY_STEP`, #8), a lock-free owned-range check (#9), the faster front pass (`VICTORY_FRONT_FAST`), signalling the title's fence as soon as its bytes land, skipping pages known not written (`VICTORY_STALE_WRITTEN`: half the pages looked at, 19.15 against 19.35 fps), `WC_BAR` off, a 4096 MB video memory cap, a smaller texture budget (`VICTORY_TEXTURE_BUDGET_MB`), more lists in flight before waiting (`VICTORY_LATE_WAIT_LISTS`), and the `performance` CPU governor. The headline: **in these runs the GPU was not the bottleneck; CPU-side memory work was.**

## Roadmap

**Primary goal: a steady 30 fps at Series S quality on the 6 GB RTX 4050 Laptop. Open, and not shown to be reachable on this hardware.** It runs at about 20 fps today (v0.5.0). The GPU is nearly idle; the time goes to CPU-side memory work in preparing (~36 ms of the ~50 ms frame). The leads tried so far (narrowing the heap ranges that are copied, copy-back, relay waiting, finer dirty tracking, and the four ports from the jaxe fork: guard-run batching, page-first fault queries, a root-argument cache, cross-copy; then the relay step, the lock-free owned-range check, the faster front pass, relay-to-signal, stale-written pages, `WC_BAR`, a 4096 MB cap and the texture budget) gave no measurable gain beyond run-to-run noise. Copy-back classes did help: copy-back dropped about 3x, +2-3 fps at 720p without DLSS. What is left is either copying fewer bytes per frame or GPU-side work, and neither is proven to be enough. This section will say so plainly if 30 fps turns out not to be reachable.

- [ ] Reach a steady 30 fps (see above).
- [ ] **PlayStation button icons** (✕ ○ □ △) instead of Xbox prompts, by redrawing the title's icon movie.

**Next leads for 30 fps (from other builds, 2026-12-04).** Ideas taken from other public builds of the same title (the [BuildWatch](https://buildwatch.online/) and [PortWatch Lab](https://portwatch-vi.xyz/lab/) lists) that are not in this tree and not on the tried list above. They are in the order to try them: cheapest and best-evidenced first. Every number below is the other build's own, on other hardware and mostly on Windows; none is measured here yet. A lead is kept only with a measured gain on the reference laptop.

1. [x] ~~**512 title lists in flight before waiting for the card**~~ Tried (`VICTORY_LATE_WAIT_LISTS=512`; the default is 256): no gain beyond noise here. Project Echidna: preparing 37.1 → 33.9 ms, same RAM.
2. [x] ~~**Title processor numbers mapped core by core.**~~ Checked 2026-12-04, does not apply on the reference laptop: its `thread_siblings_list` reads `0-1` (a core's two threads side by side, as on Windows). Source: LINUX-NVIDIA-VI, where Linux put a core's second thread after all the first ones. Worth checking on other CPUs: `/sys/devices/system/cpu/cpu0/topology/thread_siblings_list` reading `0,N` means it applies.
3. [x] ~~**A faster front pass**~~ Tried 2026-12-04: no gain beyond noise here. (`VICTORY_FRONT_FAST`): long copies claimed first, longest first, the rest in blocks counted once a claim. VIvidia: 49.5 → 37.3 ms a frame together with two changes this tree already has; its own share unknown. *Confidence: medium-low.*
4. [x] ~~**Signal the title's fence once the bytes behind it have landed, and cut the guard work in the landing merge.**~~ Tried 2026-12-04 (relay-to-signal): no gain beyond noise here. LINUX-NVIDIA-VI: the title's thread spins on a fence the relay sets only after a whole landing (median 1.1 ms, p90 5.6 ms after the card is done); 13-24 ms of thread time a frame opening and noting write-watch guards. Builds on `VICTORY_RELAY_STEP`. *Confidence: medium-low.*
5. [ ] **Card-owned buffer pieces, brought back on a CPU read fault** (the audit's route E / U2). VIvidia (`VICTORY_GPU_RESIDENT`): 374 compares and ~27 MB of refreshes a frame skipped on an RTX 4090; frames 37-41 → 34-39 ms with a texture setting changed too. Faults cost more under Wine. The largest piece of work here. *Confidence: medium.*
6. [ ] **Audio off the title's threads**: Opus decoding and reverb convolution on workers of their own (ReVIctory `VICTORY_APU_ASYNC`, `VICTORY_DSP_ASYNC`); `apu.rs` decodes in the calling thread. Helps only if those calls sit on the frame's chain: time them first. *Confidence: low-medium.*
7. [ ] **`VKD3D_CONFIG=no_descriptor_heap` as a speed A/B.** LINUX-NVIDIA-VI's best Linux NVIDIA run used it; here it was only checked as a crash fix ("no measurable drop"). One Xid 109 seen with it there. *Confidence: low.*
8. [ ] **Merge the title's split `ExecuteCommandListsX` batches** (VIctory-Hydra, a code patch for v1.0.2.1): fewer submissions, each walking its steps five or six times (audit 4.3). `VICTORY_JOIN_PARTS` covers part of it. No number given. *Confidence: low.*
9. [ ] **Leave the card-only ray-tracing aliasing pool (~2.2 GB) out of the CPU write watch** (VIctory-Hydra `VICTORY_EXP_GPU_ONLY`). Matters only if it is still watched with ray tracing off. No number given. *Confidence: low.*

Not repeated here because this tree already has them: retired objects dropped aside, `VICTORY_PLANE_SAME`, `VICTORY_WC_NO_BACK`, `VICTORY_GPU_RO_SKIP`, the section window and `MAP_LEAN`, in-place reading and soft views, file-backed pages, residency priority, `VICTORY_JOIN_PARTS`. VIctory-xmem's speed comes from a patched AMD driver (RADV) and has no NVIDIA counterpart beyond the placed memory map already tried.

**Done**
- [x] The title's own x86-64 code runs natively under Wine, with D3D12 on Vulkan through `vkd3d-proton`.
- [x] A patched `wineserver` that indexes the title's ~29,000 memory views (CPU prep from ~950 ms to ~74 ms per frame).
- [x] NVIDIA DLSS Super Resolution under Wine (Streamline).
- [x] A one-click launcher with an **Optimised Settings** button that adapts to the hardware, a Shaders page with a real preload progress bar, and a setting to skip the intro movies.
- [x] Copy-back classes (#20): off by default again (chalky faces and black/missing walls on the laptop); opt in with `VICTORY_UNIFIED_BACK=wc,coherent,cpu-only,unknown VICTORY_WC_PIECES=2 VICTORY_WC_NO_BACK_PC=1 VICTORY_WC_NO_BACK_MIN_BYTES=1024`.
- [x] Auto video memory limit (#16, #24): textures finish loading.
- [x] DualShock 4 over USB and Bluetooth, with rumble: verified in play.
- [x] A measured 14-configuration settings sweep, with the rejected experiments published too.
- [x] SandBar and Darner/xmem fixes merged (v0.4.0), including the shader cache and save-game robustness fixes.
- [x] Series X + DLSS texture corruption: not seen after the 2026-12-03 SandBar merge (7 runs, [details](docs/linux/merge-2026-12-03.md)); still slow and not stable on 6 GB.
- [x] A prebuilt Linux release (v0.5.0 tarball with checksum), automatic nightly prereleases from `main`, and a CI that runs in about 11 minutes (the slow exhaustive test runs nightly).

## Versioning and releases

- **Versions are SemVer, tagged `vMAJOR.MINOR.PATCH`** (for example `v0.4.0`): PATCH for fixes, MINOR for new features or a merge of upstream VIctory-SandBar, MAJOR when the Linux setup or settings change incompatibly. The workspace version in `Cargo.toml` is the tag's number, so the binary reports the version of the release it belongs to. No date tags.
- **A release is the tested binary.** Build it from the tagged commit, run the checks below on that build, and package it (`victory.exe`, the DXC pair, launcher, wineserver patch, notes and a SHA-256 file). Nothing from the game and no NVIDIA SDK goes in.
- **A good update is pushed to git automatically.** An update counts as good when all of these hold on the final tree: it builds (release, `x86_64-pc-windows-gnullvm`), clippy is clean, the new and touched tests pass, a Series S run in the open world has no device loss and no slowdown beyond noise against the last release, and the save was restored identical after the run. Then it is pushed to a branch and opened as a pull request; `main` and the release tag follow once CI is green. A change that fails any of these is not pushed; the reason goes in the commit notes or `docs/linux`.
- **Numbers in this README come from runs on the tree that is released**, with the run count named. A result that varied between runs is written as a range, with failures counted (Series X + DLSS is an example), and never as its best run.

- **Nightly builds are automatic and untested.** Every night at about 02:00 Polish time, [a workflow](.github/workflows/nightly-release.yml) checks whether `main` has new changes since the last nightly and whether CI passed on them. If both hold, it builds `victory.exe` (release, `x86_64-pc-windows-gnullvm`), packs it like a release (with the DXC pair and llvm-mingw's `libunwind.dll`), publishes it as the **prerelease [`nightly`](https://github.com/deynesdev/Protonida-NEXT/releases/tag/nightly)** (one rolling tag, replaced each time; the tested `vX.Y.Z` release stays marked Latest) and updates the block below. Nothing new means no build. It can also be started by hand from the Actions tab (Nightly release, Run workflow). A nightly that passed the release checks on hardware becomes the next `vX.Y.Z` unchanged: its notes go in `docs/releases/vX.Y.Z.md`, then [the Release workflow](.github/workflows/release.yml) (Run workflow, with the version and the tested tarball's SHA-256) tags it and publishes it as Latest.

### Latest nightly

<!-- nightly:start -->
**Latest nightly: [2026-12-06, `c58e62f`](https://github.com/deynesdev/Protonida-NEXT/releases/tag/nightly)**, built automatically from `main` after CI passed. Not tested on hardware; the tested release is the latest `vX.Y.Z`. New since the previous nightly or release:

- Update README.md (`bcf2b17`)
- README: current performance (~20 fps) and ideas tried with no gain (#25, `35ca4c1`)
- play: copy-back classes off by default again (opt-in via env) (#26, `e0f0532`)
- fix(window): disable DLSS start window fencing by default under Wine (Wine 11.22) (#27, `1e91892`)
- Port landing clash/title-wins, VT write wait, and unpooled windows from xiaohu-fork (#28, `506f18f`)
- Align transient constant buffer uploads to 256 bytes (#29, `e1b2480`)
- Add VICTORY_TEXTURE_DROP stream-band hook for low-VRAM GPUs (#30, `c58e62f`)
<!-- nightly:end -->

## Contributing

Issues and pull requests are welcome at [deynesdev/Protonida-NEXT](https://github.com/deynesdev/Protonida-NEXT). The rule is evidence: say what you measured, on what, and how. The upstream's contributor notes are kept in [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md); they refer to the upstream repository. Much of the code in this tree was written with [Claude Code](https://claude.com/claude-code).

## Credits

Protonida-NEXT is the **Linux, Wine and NVIDIA** layer on a large body of other people's work. What is ours: the Linux run recipe and its install path, the patched `wineserver` and its build script, the DLSS-under-Wine setup, the launcher, the Wine-specific benchmarking and the settings sweep, the Optimised Settings preset, and the documentation of what helps and what does not. Everything else is the work of the people named in the full list.

Main foundations: **[SandBar-developer/VIctory-SandBar](https://github.com/SandBar-developer/VIctory-SandBar)** (the runtime this tree starts from and merges from), **[Marvisak/VIctory](https://github.com/Marvisak/VIctory)** (the loader, runtime services, D3D12 back end and shader recompiler), **[foxhound](https://github.com/readmet3xt-lab/foxhound)** and **[VIctory-NVIDIA](https://github.com/trustno1-coder/VIctory-NVIDIA)**, plus the forks, the Linux-side projects and the tools this depends on (`vkd3d-proton`, Wine, dxvk-nvapi, Proton, llvm-mingw, DirectXShaderCompiler, NVIDIA's Streamline/DLSS). The history of the tree is kept so each change stays attributed to its author.

**Full attribution: [docs/credits.md](docs/credits.md).**

## License

GPL-3.0-or-later, as VIctory and foxhound. See [LICENSE](LICENSE); the one file that is not covered is named in [docs/asset-policy.md](docs/asset-policy.md). The `wineserver` patch is under Wine's LGPL-2.1-or-later. NVIDIA's, AMD's and Microsoft's files are theirs and are not shipped here.
