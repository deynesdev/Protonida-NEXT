# Installation

> **Supported and tested: Fedora 44 only.** Other distributions are **unverified**. The steps below rely on Fedora's `dnf`, its Wine source RPM (used by `scripts/build-wineserver.sh`) and NVIDIA's `/usr/lib64/nvidia/wine` path; on another distribution you must adapt each of those yourself.
>
> **There is no one-click installation.** What is one-click is the *launcher* (step 9), once everything below is built. Installing means building a small development environment: `victory.exe`, the DXC DLLs, `vkd3d-proton`, a patched Wine server and a Wine prefix, plus optional NVIDIA DLSS files. The prefix step (7) was re-run while writing this guide; the build and DLSS steps are the recipe used on the maintainer's machine.

## 0. What you need

**Minimum** (what the code requires) and **tested** (what the published numbers used) are listed separately:

| | Minimum | Tested |
|---|---|---|
| GPU | NVIDIA RTX with Vulkan, 6 GB or more | RTX 4050 Laptop 6 GB |
| Driver | 580 or newer | 580.196.07 |
| Wine | 11.x Staging with `/dev/ntsync` (Linux 6.14 or newer) | 11.21 Staging, Linux 7.2 |
| `vkd3d-proton` | commit `71cae09` or newer | `71cae09` |
| llvm-mingw | a recent release | `20261117-ucrt-ubuntu-22.04-x86_64` |
| DXC | a recent release | `dxc_2026_09_29` (1.9.2609.5) |
| Streamline | 2.14.x | 2.14.16 |

Also needed:

- **32 GB RAM recommended.** The launcher caps the game at 20 GB.
- **Your own dump** of the title's Xbox Series build v1.0.2.1, containing `game_scarlett_master.exe`.
- About 20 GB of disk for toolchains, caches and the build.

## 1. Install the packages

```bash
sudo dnf install wine winetricks git meson ninja-build clang lld glslang \
    python3-gobject gtk4 libadwaita rpm-build dnf-plugins-core curl unzip
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh   # Rust, if you do not have it
```

Check the Wine build: `wine --version` must print `wine-11.x (Staging)`. The `wine` package alone does not guarantee that; if it prints something else, install a matching 11.x Staging build before continuing (step 6 builds the server from this same Wine's source).

Check that `/dev/ntsync` exists (`ls /dev/ntsync`); if not, `sudo modprobe ntsync`.

## 2. Get the code and the base folder

```bash
git clone https://github.com/deynesdev/Protonida-NEXT.git
cd Protonida-NEXT
mkdir -p ~/.local/share/protonida-next        # everything the launcher needs lives here
```

## 3. Build the toolchain and `victory.exe`

Download an [llvm-mingw](https://github.com/mstorsjo/llvm-mingw/releases) release (tested: `llvm-mingw-20261117-ucrt-ubuntu-22.04-x86_64`) and unpack it as `~/.local/share/protonida-next/llvm-mingw`. The game runtime needs its `libunwind.dll` at run time, and Rust needs its linker.

```bash
export PATH="$HOME/.local/share/protonida-next/llvm-mingw/bin:$PATH"
rustup target add x86_64-pc-windows-gnullvm
cargo build --release --locked --target x86_64-pc-windows-gnullvm -p victory
```

The binary is `target/x86_64-pc-windows-gnullvm/release/victory.exe` (it keeps the name `victory.exe`). `error: linker 'x86_64-w64-mingw32-clang' not found` means llvm-mingw is not on `PATH`.

## 4. The shader compiler (DXC)

Download Microsoft's [DirectXShaderCompiler](https://github.com/microsoft/DirectXShaderCompiler/releases) release (tested `dxc_2026_09_29`, 1.9.2609.5) and copy **`bin/x64/dxcompiler.dll` and `bin/x64/dxil.dll` next to `victory.exe`**:

```bash
cp /path/to/dxc/bin/x64/dxcompiler.dll /path/to/dxc/bin/x64/dxil.dll target/x86_64-pc-windows-gnullvm/release/
```

## 5. `vkd3d-proton` newer than 3.1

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
git submodule update --init --recursive
meson setup --cross-file /path/to/cross-win64.txt --buildtype release --strip build
ninja -C build
mkdir -p ~/.local/share/protonida-next/vkd3d
cp build/libs/d3d12/d3d12.dll build/libs/d3d12core/d3d12core.dll ~/.local/share/protonida-next/vkd3d/
cd ..
```

If `vkd3d-proton` has a tagged release newer than 3.1 by the time you read this, its `d3d12.dll` and `d3d12core.dll` work too.

## 6. The patched `wineserver` (required)

```bash
scripts/build-wineserver.sh
```

On Fedora the script downloads the source RPM of your installed Wine, applies [`native/wineserver/index-views-by-address.patch`](../native/wineserver/index-views-by-address.patch), builds only the server and installs it to `~/.local/share/protonida-next/wineserver-runtime/server/wineserver`. On other systems pass your prepared Wine source: `WINE_SRC=/path/to/wine-src scripts/build-wineserver.sh`. The server must come from the **same Wine source as the Wine you run**.

## 7. The Wine prefix

```bash
export WINEPREFIX=~/.local/share/protonida-next/prefix WINEARCH=win64
WINEDLLOVERRIDES='mscoree,mshtml=d' wineboot -u
winetricks -q d3dcompiler_47          # the launcher refuses to start without it
```

The launcher copies `d3d12.dll` and `d3d12core.dll` from step 5 into the prefix by itself, and starts the patched `wineserver` for the prefix before every launch.

## 8. DLSS (optional, recommended)

Nothing from NVIDIA is shipped in this repository.

1. **Streamline 2.14.16** from [NVIDIA-RTX/Streamline releases](https://github.com/NVIDIA-RTX/Streamline/releases): put its `bin/x64` files (`sl.interposer.dll`, `sl.common.dll`, `sl.dlss.dll`, `nvngx_dlss.dll`, ...) into `~/.local/share/protonida-next/nvidia-sdk/Streamline/bin/x64`.
2. **dxvk-nvapi**: `nvapi64.dll` and `nvofapi64.dll` from a Proton build (`.../Proton 11.0/files/lib/wine/nvapi/x86_64-windows`, or GE-Proton) into `~/.local/share/protonida-next/nvapi`. The launcher also looks in the default Steam Proton 11.0 folder.
3. **The driver's own Wine NGX files** `nvngx.dll` and `_nvngx.dll` in `/usr/lib64/nvidia/wine` (shipped by the NVIDIA driver packages; check with `ls /usr/lib64/nvidia/wine`).

On start the launcher copies the DLLs into the prefix, adds the `NGXCore` registry key and sets `DXVK_ENABLE_NVAPI=1`. The DLSS row in the launcher stays disabled until the files are found.

## 9. Launch

```bash
/usr/bin/python3 scripts/protonida-launcher.py
```

Use the **system** Python (it has the GTK 4 bindings; a Homebrew or conda `python3` does not). Set *Game exe* in **Paths** to your `game_scarlett_master.exe`, press **Optimised Settings**, then **Save** and **Launch**.

To add it to your app menu:

```bash
sed "s|@REPO@|$PWD|" packaging/protonida-next.desktop > ~/.local/share/applications/protonida-next.desktop
```

On first start it builds shaders for a while. The intro movies play unless **Skip the intro movies** is ticked. **Stop** ends the whole game process group. Logs and the game's own settings file are in `~/.local/share/protonida-next/home`.

## Troubleshooting


| Symptom | Likely cause |
|---|---|
| `A game is already running` | another `victory.exe` process; check `pgrep -af victory.exe` |
| `dxcompiler.dll missing` | step 4: the DXC pair must sit next to `victory.exe` |
| `d3dcompiler_47.dll missing in the prefix` | step 7 `winetricks` |
| about 1 fps, wineserver at 80 % CPU | a stock `wineserver` is running; `readlink /proc/$(pgrep -x wineserver)/exe` must show the patched one |
| DLSS row greyed out | step 8 files missing |
| Crash at a compute shader on start | `vkd3d-proton` 3.1: use `71cae09` or newer (step 5) |
| Device lost after minutes | VRAM full on 6 GB cards: close other GPU programs; Series X + DLSS peaks at ~5.8 GB of the 6 GB and lost the device once in 7 runs |

More: [docs/troubleshooting.md](troubleshooting.md) and [docs/linux-proton.md](linux-proton.md) (the upstream's own Linux notes).
