<div align="center">

# Protonida-NEXT

**An Xbox Series title, run natively on Linux: Wine + `vkd3d-proton` + NVIDIA DLSS, tuned for 6 GB RTX laptops.**

[![Platform](https://img.shields.io/badge/Platform-Linux%20·%20Wine%20·%20vkd3d--proton-informational?style=flat-square&logo=linux&logoColor=white)](#installation-guide)
[![GPU](https://img.shields.io/badge/Target-NVIDIA%20RTX%20(6%20GB%20laptop%20first)-76B900?style=flat-square&logo=nvidia&logoColor=white)](#what-is-measured-today)
[![DLSS](https://img.shields.io/badge/DLSS-works%20under%20Wine-76B900?style=flat-square&logo=nvidia&logoColor=white)](#dlss-under-wine)
[![Rust](https://img.shields.io/badge/Built%20with-Rust-orange?style=flat-square&logo=rust)](https://www.rust-lang.org/)
[![License](https://img.shields.io/badge/License-GPL--3.0--or--later-blue?style=flat-square)](LICENSE)

*No CPU emulation · measured, not guessed · one-click launcher · rejected experiments are published too*

</div>

---

## What this project is for

**Protonida-NEXT exists to make one thing true: the Xbox Series build of a big open-world game plays well on an ordinary Linux gaming laptop.**

The title's own x86-64 code runs natively under Wine (nothing is emulated). Its console shaders are recompiled to DXIL, and the graphics calls go to `vkd3d-proton` (D3D12 on Vulkan). The runtime that does this is `victory.exe`; Protonida-NEXT is that runtime **plus everything needed to make it work well on Linux and NVIDIA**: the Wine setup, a patched `wineserver`, a working DLSS route, a launcher, and a body of measurements that says what helps and what does not.

**The aim:** Series S picture quality at a steady 30 fps on a 6 GB RTX 4050 Laptop. That is the hardware this is tuned and measured on: if it works there, it works on anything bigger. **Today it runs at about 16-18 fps. It is playable-ish, not finished** (see [what is measured today](#what-is-measured-today)).

> **No game files, keys, dumps or assets are in this repository.** You need your own legally obtained copy of the title. Not affiliated with or endorsed by the title's developer or publisher, NVIDIA, Microsoft or Sony. See [docs/asset-policy.md](docs/asset-policy.md).

## What makes it special

| | |
|---|---|
| 🐧 **Linux-first** | The upstream runtime is written for Windows; here the target is **Fedora + Wine + NVIDIA**, with a tested install path, a Linux launcher and Linux-specific fixes. |
| 🎮 **DLSS under Wine** | NVIDIA DLSS Super Resolution runs through Streamline on Linux ([how](#dlss-under-wine)). The best balance found is **960x540 rendered, 1920x1080 shown** at about 60 ms/frame. |
| ⚡ **A patched `wineserver`** | The title maps ~29,000 memory views; stock Wine scans them linearly on every call. Indexing them by address cut CPU prep from ~950 ms to ~74 ms per frame ([details](#the-patched-wineserver)). Without it the game is unusable. |
| 🖱️ **One-click launcher** | A GTK4 launcher for the game's own F1 graphics menu, with a **"Best for this laptop"** button that applies the measured best settings. |
| 📏 **Everything measured, negatives included** | A 14-configuration settings sweep with screenshots, and write-ups of experiments that did **not** pay off, so nobody repeats them. See [docs/linux](docs/linux/). |
| 🎛️ **Controllers** | DualShock 4 and DualSense are read straight from HID, over USB **or Bluetooth**, with rumble ([controller notes](#controllers)). |

## What is measured today

One machine: **Fedora 44** (Linux 7.2), Ryzen 5 7535HS, 30 GB RAM, **RTX 4050 Laptop 6 GB** (driver 580.196.07), **Wine 11.21 Staging**, `vkd3d-proton` 3.2-dev (`71cae09`), 2026-12-02. Open world, release build, Series S profile unless stated.

| Setting | Frame time | fps | Picture |
|---|---|---|---|
| Series S, 720p, no DLSS *(v0.4.0, shaders preloaded, 3 runs)* | 64-74 ms p50 | 13.5-15.6 | clean, soft |
| **Series S, 540p → 1080p, DLSS Performance** *(launcher default; v0.4.0, preloaded, 2 runs)* | **60.5-62.3 ms** | **16.1-16.5** | clean, a little crisper (2026-12-02: 59.8 and 63.7 ms: unchanged) |
| Series X, 1080p-1440p, no DLSS | 117 ms | 8.6 | sharpest that still runs |
| Series X + DLSS Quality *(2026-12-03, 7 runs, before the 0.4.0 version bump)* | 105-305 ms p50 | 3-9.5 | starts and runs; no corrupted textures in any screenshot (2026-12-02: rainbow textures); **one device loss in 7 runs** and a 3 fps run: it sits at the 6 GB limit, avoid for play |
| Any ray tracing | seconds per frame | 0.2-2 | broken picture; unplayable |

Where the time goes (Series S + DLSS): **CPU "preparing" ~38-42 ms** (host copies ~18 ms), **copy-back 11-24 ms**, **GPU only 0.4-4 ms**. The GPU is nearly idle: the remaining gap to 30 fps is CPU-side memory work, and that is where the next work goes. Full table and screenshots: [docs/linux/settings-sweep.md](docs/linux/settings-sweep.md). The launcher check: [docs/linux/launcher-best-check.md](docs/linux/launcher-best-check.md).

**Known problems**
- Not yet 30 fps. Frame pacing is CPU-bound.
- Textures pop in for the first moments after launch (VRAM pressure, not shaders): [docs/linux/popin-at-launch.md](docs/linux/popin-at-launch.md).
- Frame generation is not available under Wine (the launcher passes `--no-framegen-ready`).
- The game waits at its title screen for Enter on first start.
- PlayStation button icons are **not** drawn yet (the game ships Xbox prompts; see the [roadmap](#roadmap)).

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
    L["protonida-launcher.py<br/>F1 settings, Best preset"] --> B
```

---

## Installation guide

Written for **Fedora**, which is what it is tested on. Other distributions work the same way; package names differ. The prefix step (7) was re-run while writing this guide; the build and DLSS steps are the recipe used on the maintainer's machine.

### 0. What you need

- An **NVIDIA RTX** card with Vulkan (6 GB or more; driver 580 or newer, tested with 580.196.07).
- **Wine 11.x Staging** (tested 11.21) with `/dev/ntsync` available (Linux 6.14 or newer).
- **32 GB RAM recommended.** The launcher caps the game at 20 GB.
- **Your own dump** of the title's Xbox Series build v1.0.2.1, containing `game_scarlett_master.exe`.
- About 20 GB of disk for toolchains, caches and the build.

### 1. Install the packages

```bash
sudo dnf install wine winetricks git meson ninja-build clang lld glslang \
    python3-gobject gtk4 rpm-build dnf-plugins-core curl unzip
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh   # Rust, if you do not have it
```

Check that `/dev/ntsync` exists (`ls /dev/ntsync`); if not, `sudo modprobe ntsync`.

### 2. Get the code and the base folder

```bash
git clone https://github.com/deynesdev/Protonida-NEXT.git
cd Protonida-NEXT
mkdir -p ~/.local/share/protonida-next        # everything the launcher needs lives here
```

### 3. Build the toolchain and `victory.exe`

Download an [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) release (tested: `llvm-mingw-20261117-ucrt-ubuntu-22.04-x86_64`) and unpack it as `~/.local/share/protonida-next/llvm-mingw`. The game runtime needs its `libunwind.dll` at run time, and Rust needs its linker.

```bash
export PATH="$HOME/.local/share/protonida-next/llvm-mingw/bin:$PATH"
rustup target add x86_64-pc-windows-gnullvm
cargo build --release --locked --target x86_64-pc-windows-gnullvm -p victory
```

The binary is `target/x86_64-pc-windows-gnullvm/release/victory.exe` (it keeps the name `victory.exe`). `error: linker 'x86_64-w64-mingw32-clang' not found` means llvm-mingw is not on `PATH`.

### 4. The shader compiler (DXC)

Download Microsoft's [DirectXShaderCompiler](https://github.com/microsoft/DirectXShaderCompiler/releases) release (tested `dxc_2026_09_29`, 1.9.2609.5) and copy **`bin/x64/dxcompiler.dll` and `bin/x64/dxil.dll` next to `victory.exe`**:

```bash
cp /path/to/dxc/bin/x64/dxcompiler.dll /path/to/dxc/bin/x64/dxil.dll target/x86_64-pc-windows-gnullvm/release/
```

### 5. `vkd3d-proton` newer than 3.1

`vkd3d-proton` 3.1 crashes on one of the title's compute shaders (its legacy structurizer dereferences a null block). Use a build of the master branch from commit **`71cae09`** or newer. Build it with the same llvm-mingw. First the cross file:

```ini
# cross-win64.txt (replace /home/you with your home folder)
[binaries]
c = '/home/you/.local/share/protonida-next/llvm-mingw/bin/x86_64-w64-mingw32-clang'
cpp = '/home/you/.local/share/protonida-next/llvm-mingw/bin/x86_64-w64-mingw32-clang++'
ar = '/home/you/.local/share/protonida-next/llvm-mingw/bin/x86_64-w64-mingw32-ar'
strip = '/home/you/.local/share/protonida-next/llvm-mingw/bin/x86_64-w64-mingw32-strip'
widl = '/home/you/.local/share/protonida-next/llvm-mingw/bin/x86_64-w64-mingw32-widl'

[properties]
needs_exe_wrapper = true

[host_machine]
system = 'windows'
cpu_family = 'x86_64'
cpu = 'x86_64'
endian = 'little'
```

Then build and install the two DLLs where the launcher looks:

```bash
git clone --recurse-submodules https://github.com/HansKristian-Work/vkd3d-proton.git
cd vkd3d-proton && git checkout 71cae09
meson setup --cross-file /path/to/cross-win64.txt --buildtype release --strip build
ninja -C build
mkdir -p ~/.local/share/protonida-next/vkd3d
cp build/libs/d3d12/d3d12.dll build/libs/d3d12core/d3d12core.dll ~/.local/share/protonida-next/vkd3d/
cd ..
```

If `vkd3d-proton` has a tagged release newer than 3.1 by the time you read this, its `d3d12.dll` and `d3d12core.dll` work too.

### 6. The patched `wineserver` (required)

```bash
scripts/build-wineserver.sh
```

On Fedora the script downloads the source RPM of your installed Wine, applies [`native/wineserver/index-views-by-address.patch`](native/wineserver/index-views-by-address.patch), builds only the server and installs it to `~/.local/share/protonida-next/wineserver-runtime/server/wineserver`. On other systems pass your prepared Wine source: `WINE_SRC=/path/to/wine-src scripts/build-wineserver.sh`. The server must come from the **same Wine source as the Wine you run**.

### 7. The Wine prefix

```bash
export WINEPREFIX=~/.local/share/protonida-next/prefix WINEARCH=win64
WINEDLLOVERRIDES='mscoree,mshtml=d' wineboot -u
winetricks -q d3dcompiler_47          # the launcher refuses to start without it
```

The launcher copies `d3d12.dll` and `d3d12core.dll` from step 5 into the prefix by itself, and starts the patched `wineserver` for the prefix before every launch.

### 8. DLSS (optional, recommended)

Nothing from NVIDIA is shipped in this repository.

1. **Streamline 2.14.16** from [NVIDIA-RTX/Streamline releases](https://github.com/NVIDIA-RTX/Streamline/releases): put its `bin/x64` files (`sl.interposer.dll`, `sl.common.dll`, `sl.dlss.dll`, `nvngx_dlss.dll`, ...) into `~/.local/share/protonida-next/nvidia-sdk/Streamline/bin/x64`.
2. **dxvk-nvapi**: `nvapi64.dll` and `nvofapi64.dll` from a Proton build (`.../Proton 11.0/files/lib/wine/nvapi/x86_64-windows`, or GE-Proton) into `~/.local/share/protonida-next/nvapi`. The launcher also looks in the default Steam Proton 11.0 folder.
3. **The driver's own Wine NGX files** `nvngx.dll` and `_nvngx.dll` in `/usr/lib64/nvidia/wine` (shipped by the NVIDIA driver packages; check with `ls /usr/lib64/nvidia/wine`).

On start the launcher copies the DLLs into the prefix, adds the `NGXCore` registry key and sets `DXVK_ENABLE_NVAPI=1`. The DLSS row in the launcher stays disabled until the files are found.

### 9. Launch

```bash
/usr/bin/python3 scripts/protonida-launcher.py
```

Use the **system** Python (it has the GTK 4 bindings; a Homebrew or conda `python3` does not). Set *Game exe* in **Paths** to your `game_scarlett_master.exe`, press **Best for this laptop**, then **Save** and **Launch**.

To add it to your app menu:

```bash
sed "s|@REPO@|$PWD|" packaging/protonida-next.desktop > ~/.local/share/applications/protonida-next.desktop
```

On first start it builds shaders for a while, and the game waits at its title screen: press Enter. **Stop** ends the whole game process group. Logs and the game's own settings file are in `~/.local/share/protonida-next/home`.

### Controllers

DualShock 4 and DualSense (and the DS4 wireless adapter) are read directly from HID, over USB or **Bluetooth**, including rumble; other pads work as XInput or generic HID. Pair a DS4 with `bluetoothctl` (hold **PS + Share** until the light bar flashes, then `pair`, `trust`, `connect`). The kernel's `hid_playstation` driver exposes it and the game's HID reader opens `/dev/hidraw*`. If the pad is not seen, check that its `/dev/hidraw*` node is readable by your user. This reader is inherited from upstream and has **not yet been verified here in a play session**. Prompts in the game are Xbox-style for now.

### Troubleshooting

| Symptom | Likely cause |
|---|---|
| `A game is already running` | another `victory.exe` process; check `pgrep -af victory.exe` |
| `dxcompiler.dll missing` | step 4: the DXC pair must sit next to `victory.exe` |
| `d3dcompiler_47.dll missing in the prefix` | step 7 `winetricks` |
| about 1 fps, wineserver at 80 % CPU | a stock `wineserver` is running; `readlink /proc/$(pgrep -x wineserver)/exe` must show the patched one |
| DLSS row greyed out | step 8 files missing |
| Crash at a compute shader on start | `vkd3d-proton` 3.1: use `71cae09` or newer (step 5) |
| Device lost after minutes | VRAM full on 6 GB cards: close other GPU programs; Series X + DLSS peaks at ~5.8 GB of the 6 GB and lost the device once in 7 runs |

More: [docs/troubleshooting.md](docs/troubleshooting.md) and [docs/linux-proton.md](docs/linux-proton.md) (the upstream's own Linux notes).

---

## Under the hood

### DLSS under Wine
Streamline cannot see the NVIDIA GPU unless DXVK's nvapi layer and NVIDIA's NGX files are in the prefix and `DXVK_ENABLE_NVAPI=1` is set (otherwise it reports "no supported adapter, driver 0.0.0"). The launcher does all of that. Result: the title renders 960x540 and DLSS Performance outputs 1920x1080.

### The patched wineserver
The title maps its memory in 64 KiB pages, one Wine view each (~29,000). Stock `wineserver` scans every view of the process on each map and unmap (about 1 ms a call) and the game waits on it. The patch indexes views in a red-black tree keyed by address: CPU preparing per frame 950 ms → 74 ms, wineserver CPU 0.85 → 0.05 core (RTX 4050 Laptop, Wine 11.21, 2026-11-29). It is a patch to Wine, under Wine's LGPL-2.1-or-later.

### Measured and rejected
Negative results matter as much as wins. Tried, measured and left out: barrier narrowing, guard-hot hysteresis, a placed Vulkan memory map in a patched Wine (no gain beyond noise), and reordering block-fate sweeps. The headline: **the GPU is not the bottleneck; CPU-side memory work is.**

## Roadmap

- [ ] Reach a steady 30 fps (heap-aware dirty-range narrowing to cut host copies and copy-back).
- [ ] **PlayStation button icons** (✕ ○ □ △) instead of Xbox prompts, by redrawing the title's icon movie.
- [ ] Verify and document DualShock 4 / DualSense over Bluetooth in a real play session.
- [ ] A prebuilt Linux release (build script and checksums).
- [x] Series X + DLSS texture corruption: not seen after the 2026-12-03 SandBar merge (7 runs, [details](docs/linux/merge-2026-12-03.md)); still slow and not stable on 6 GB.

## Versioning and releases

- **Versions are SemVer, tagged `vMAJOR.MINOR.PATCH`** (for example `v0.4.0`): PATCH for fixes, MINOR for new features or a merge of upstream VIctory-SandBar, MAJOR when the Linux setup or settings change incompatibly. The workspace version in `Cargo.toml` is the tag's number, so the binary reports the version of the release it belongs to. No date tags.
- **A release is the tested binary.** Build it from the tagged commit, run the checks below on that build, and package it (`victory.exe`, the DXC pair, launcher, wineserver patch, notes and a SHA-256 file). Nothing from the game and no NVIDIA SDK goes in.
- **A good update is pushed to git automatically.** An update counts as good when all of these hold on the final tree: it builds (release, `x86_64-pc-windows-gnullvm`), clippy is clean, the new and touched tests pass, a Series S run in the open world has no device loss and no slowdown beyond noise against the last release, and the save was restored identical after the run. Then it is pushed to a branch and opened as a pull request; `main` and the release tag follow once CI is green. A change that fails any of these is not pushed; the reason goes in the commit notes or `docs/linux`.
- **Numbers in this README come from runs on the tree that is released**, with the run count named. A result that varied between runs is written as a range, with failures counted (Series X + DLSS is an example), and never as its best run.

## Contributing

Issues and pull requests are welcome at [deynesdev/Protonida-NEXT](https://github.com/deynesdev/Protonida-NEXT). The rule is evidence: say what you measured, on what, and how. The upstream's contributor notes are kept in [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md); they refer to the upstream repository. Much of the code in this tree was written with [Claude Code](https://claude.com/claude-code).

---

## Special thanks and credits

Protonida-NEXT is the **Linux, Wine and NVIDIA** layer on a large body of other people's work. What is ours: the Linux run recipe and its install path, the patched `wineserver` and its build script, the DLSS-under-Wine setup, the launcher (`scripts/protonida-launcher.py`), the Wine-specific benchmarking and the settings sweep, the `BEST` preset, and the documentation of what helps and what does not. Everything else below is the work of the people named; the history of the tree is kept so each change stays attributed to its author.

**The base this repository is built on**
- **[SandBar-developer/VIctory-SandBar](https://github.com/SandBar-developer/VIctory-SandBar)**: the runtime this repository starts from, including its memory model (the title's memory in the card's memory over resizable BAR), the F1 settings menu, DLSS/Streamline integration, the pipeline library and the ambient-lighting work. Protonida-NEXT tracks it and merges from it.
- **[Marvisak/VIctory](https://github.com/Marvisak/VIctory)** and its contributors: the loader, the runtime services, the Direct3D 12 back end and the shader recompiler. Everything here exists because of it.
- **[readmet3xt-lab/foxhound](https://github.com/readmet3xt-lab/foxhound)**: the base SandBar was rebuilt on, and through it the forks below.
- **[trustno1-coder/VIctory-NVIDIA](https://github.com/trustno1-coder/VIctory-NVIDIA)** (via SandBar): the NVIDIA line this tree continues, including DLSS Super Resolution through NVIDIA Streamline.

**Forks whose work is carried in the tree** (via SandBar, as its own credits list them)
- **[fxceless/victory-fork](https://github.com/fxceless/victory-fork)**: shader, renderer, memory and descriptor-heap changes credited in the source comments (BC7 rotation, `v_mad_legacy_f32`, SDWA sign extension, the DirectStorage face fix and more).
- **[avatarmanz/VIctory-7900XTX](https://github.com/avatarmanz/VIctory-7900XTX)**: renderer ports and the NVIDIA Wave32 work.
- **[Belobug/VIctory-Belobug-AMD](https://github.com/Belobug/VIctory-Belobug-AMD)**: descriptor-heap record switches, the frame-rate switch and the texture-queue work, ported by hand.
- **[codec-d/cool_fox](https://github.com/codec-d/cool_fox)**, **[DexNom/VIctory](https://github.com/DexNom/VIctory)**, **Leonida**, **Kelvaroq's fork**, **Neptune**, **xcl**: the work foxhound's README names.
- **[FrancescoGelosoEterea/VIscosity](https://github.com/FrancescoGelosoEterea/VIscosity)** (by marquezini): the DualShock 4 HID reading and the Bluetooth rumble reports.
- **[lobomfz/VIctory-xmem](https://github.com/lobomfz/VIctory-xmem)**: the idea of sharing the title's memory by residency instead of copies. No code of it is used.

**For the Linux side**
- **[ProjectLeonida/mandy](https://github.com/ProjectLeonida/mandy)**: a sister Linux effort whose runs and public issue tracker we compared against; our `vkd3d-proton` 3.1 crash analysis was shared back there.
- **lobomfz/VIctory-xmem** and **BrayanOfficiel/VIctory-linux**: patches carrying the same wineserver view-index idea, which we cross-checked ours against.
- **[HansKristian-Work/vkd3d-proton](https://github.com/HansKristian-Work/vkd3d-proton)**: D3D12 on Vulkan; none of this runs without it.
- **[The Wine project](https://www.winehq.org/)**, Wine-Staging and the Fedora Wine packagers: the patched `wineserver` is a patch to Wine.
- **[dxvk-nvapi](https://github.com/jp7677/dxvk-nvapi)** and **Valve's Proton**: the nvapi layer that makes DLSS visible to the game under Wine.
- **NVIDIA**: Streamline, DLSS and Reflex are NVIDIA's, loaded at run time from files you supply.
- **[mstorsjo/llvm-mingw](https://github.com/mstorsjo/llvm-mingw)** and **Microsoft's DirectXShaderCompiler**: the toolchain and the shader compiler.
- **[DueTonight](https://github.com/DueTonight)** and **[mikan123pro](https://github.com/mikan123pro)**: testing save sharing for the upstream.

The earlier [Protonida](https://github.com/deynesdev/Protonida) experiment (a different base) took ideas and code from several of the forks above and from XaviFortes/VIctory-RDNA, LoverCatys/ruff-lab, TaynanGT/Vice-Tay and realblastex/flamingo; where that work is re-used here it keeps its credit in the notes.

What this tree carries from earlier forks, in detail: [docs/findings.md](docs/findings.md#what-victory-sandbar-carries-from-earlier-victory-forks). The upstream README is kept as [docs/README-sandbar-upstream.md](docs/README-sandbar-upstream.md).

## License

GPL-3.0-or-later, as VIctory and foxhound. See [LICENSE](LICENSE); the one file that is not covered is named in [docs/asset-policy.md](docs/asset-policy.md). The `wineserver` patch is under Wine's LGPL-2.1-or-later. NVIDIA's, AMD's and Microsoft's files are theirs and are not shipped here.
