#!/usr/bin/python3
"""Protonida-NEXT launcher (Linux/Wine, NVIDIA).

Starts `victory.exe play` under Wine (own prefix, the
patched wineserver, vkd3d-proton, a memory cap), and writes the game's
own F1 settings file (`sandbar-settings.txt` in VICTORY_HOME, the one `victory play`
reads) first, so graphics can be chosen here or in game with F1. What F1 saved there is read
back when the launcher starts, so the next launch does not undo it.

`--write-settings-only` writes the settings file from the saved config and exits.
"""
from __future__ import annotations

import filecmp
import json
import os
import shutil
import subprocess
import sys
import re
import threading
import time
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[1]
BASE = HOME / ".local" / "share" / "protonida-next"
CONFIG = HOME / ".config" / "protonida-next" / "launcher.json"
# The file `victory play` reads at every start and the F1 menu saves to (apps/victory/src/play.rs, home/"sandbar-settings.txt").
# Until 2026-12-04 the launcher wrote "victory-settings.txt", which nothing reads, so its settings never reached the game.
SETTINGS_NAME = "sandbar-settings.txt"

# Where the launcher lists its pages (Start → Misc → Layout); the first is the default.
LAYOUTS = [("tabs", "Tabs across the top"), ("sidebar", "Sidebar (like GNOME Settings)")]

# The few looks libadwaita does not give (the home screen and its opening, the big name, Play and Stop, the state dot) come from this one table
# (build_css); everything else is stock Adwaita: its colours, rounded window, header bar, boxed lists and pill buttons.
# docs/linux/launcher-style.md describes the same table. Change a look here, nowhere else.
STYLE = {
    # Fully round (the state dot).
    "r_round": 999,
    # Spacing, Adwaita's 6 px grid.
    "s6": 6, "s12": 12, "s18": 18, "s24": 24, "s36": 36,
    # The name on the home screen, the line above it, the state dot.
    "hero": 60, "tag": 12, "dot": 8,
    # The Play / Stop button: one size, so swapping them does not move anything.
    "w_action": 220, "h_action": 52, "action_text": 17,
    # The sidebar listing the pages (the Sidebar layout).
    "w_sidebar": 210,
    # Home screen: what the scene fades up from, the window's border and shadow before they appear, the rise of the name and buttons, and how long each step of the
    # opening takes (scene, then frame, then the rest), in ms.
    "black": "#000000", "frame_off": "rgba(255,255,255,0)", "rise": 24,
    "t_scene": 900, "t_frame": 700, "t_ui": 650, "d_frame": 500, "d_ui": 1000,
    "home_pad": 48, "status_on_scene": "rgba(255,255,255,0.78)",
    "font_hero": "Montserrat, Cantarell, sans-serif",
    "track_hero": 2, "track_wide": 1.6,
    # Text on the scene, and the shade under it so it stays readable over any picture.
    "on_banner": "#ffffff", "shade_top": "rgba(0,0,0,0)", "shade_bottom": "rgba(0,0,0,0.62)",
    # Play and Stop take the scene's colours: the sunset (orange to coral) and the night sky (violet).
    "play_from": "#ff7f2a", "play_to": "#e8407a", "stop_from": "#3b0e5e", "stop_to": "#6b1f8a", "on_action": "#ffffff",
}

# The scene behind the window is drawn by draw_scene (nothing from the game is used or stored). Its colours:
SCENE = {
    "sky": ["#10062a", "#3b0e5e", "#b8287a", "#ff6f5e"], "sun": ["#ffe27a", "#ff7a8a", "#ff3d9a"],
    "far": "#2e0f52", "near": "#170727", "sea": ["#2b0b4c", "#0a0414"], "palm": "#08020f", "glow": "#ff3d9a",
}

# (label, key, [(value, label), ...]); the first choice is the default.
ROWS = [
    ("Preset", "VICTORY_MENU_PRESET", [("custom", "Custom"), ("ultra", "Ultra performance (worst picture)"), ("low", "Low"),
                                        ("medium", "Medium"), ("high", "High"), ("veryhigh", "Very high"), ("max", "Max (highest quality)")]),
    ("Console profile", "VICTORY_MENU_CONSOLE", [("series-s", "Series S (faster, recommended)"), ("series-x", "Series X")]),
    ("Series S render size", "VICTORY_MENU_S_RES", [("720", "1280x720 (the game)"), ("626", "1113x626"), ("540", "960x540"), ("360", "640x360")]),
    ("Series X resolution", "VICTORY_MENU_RES", [("1080to1440", "1920x1080 to 2560x1440"), ("1440", "2560x1440"), ("4k", "3840x2160")]),
    ("DLSS", "VICTORY_MENU_DLSS", [("off", "Off"), ("quality", "Quality"), ("balanced", "Balanced"), ("performance", "Performance"),
                                   ("ultraperformance", "Ultra performance"), ("dlaa", "DLAA")]),
    ("Ray tracing", "VICTORY_MENU_RT", [("off", "Off"), ("software", "Software"), ("hardware", "Hardware")]),
    ("Light estimate", "VICTORY_AMBIENT", [("0.8", "0.8"), ("1", "1.0"), ("0.5", "0.5"), ("", "Off")]),
    ("Fog cap", "VICTORY_AMBIENT_AIR", [("1", "1.0"), ("1.5", "1.5"), ("2", "2.0"), ("", "None")]),
    ("Gray shadow lift", "VICTORY_SHADOW_LIFT", [("0", "Off"), ("0.03", "10%"), ("0.06", "20%"), ("0.09", "30%"), ("0.15", "50%"), ("0.3", "100%")]),
    ("Repainted textures", "VICTORY_PAINTED_EVERY", [("", "Off"), ("4", "Every 4 frames"), ("1", "Every frame")]),
    ("Heat haze / decal defrag", "VICTORY_LEAVE_OUT", [("", "Run both"), ("731a39171b568298", "Heat haze left out"),
                                                       ("02384a60fda6f2d0,731a39171b568298", "Both left out")]),
    ("Video memory limit", "VICTORY_VRAM_BUDGET_MB", [("", "Auto"), ("4096", "4 GB"), ("6144", "6 GB"), ("8192", "8 GB")]),
    ("Frame rate cap", "VICTORY_MENU_FPS", [("1000", "None"), ("60", "60"), ("30", "30 (the game)")]),
    ("FPS at the top", "VICTORY_FPS_LINE", [("1", "On"), ("0", "Off")]),
    ("Fullscreen (no border)", "VICTORY_FULLSCREEN", [("", "Off"), ("1", "On")]),
]
KEYS = [key for _, key, _ in ROWS]
PRESET_ROWS = ["VICTORY_MENU_CONSOLE", "VICTORY_MENU_S_RES", "VICTORY_MENU_RES", "VICTORY_MENU_DLSS", "VICTORY_MENU_RT",
               "VICTORY_AMBIENT", "VICTORY_AMBIENT_AIR", "VICTORY_PAINTED_EVERY"]
# The game's own table (crates/victory-gpu/src/host/menu.rs, PRESETS).
PRESETS = {
    "ultra": ["series-s", "540", "1080to1440", "performance", "off", "", "", ""],
    "low": ["series-s", "540", "1080to1440", "performance", "off", "0.8", "1", ""],
    "medium": ["series-s", "720", "1080to1440", "quality", "off", "0.8", "1", ""],
    "high": ["series-x", "720", "1080to1440", "quality", "off", "0.8", "1", ""],
    "veryhigh": ["series-x", "720", "1440", "dlaa", "software", "0.8", "1", ""],
    "max": ["series-x", "720", "4k", "dlaa", "hardware", "0.8", "1", "4"],
}
# Measured best on the reference laptop (RTX 4050 Laptop 6 GB, Ryzen 5 7535HS, 30 GB, on AC; docs/linux/settings-sweep.md):
# Series S, DLSS performance (960x540 to 1920x1080), RT off: 59.8 / 63.7 ms p50 vs 66.4 / 83.8 with DLSS off (720), clean
# picture. Series X with DLSS corrupted textures on 2026-12-02 (not seen after the 2026-12-03 merge, but 6-8 fps).
# Without DLSS (no Streamline or nvapi) write_settings turns DLSS off and the game falls back to 1280x720.
# optimised_settings starts from this and changes only what the detected hardware calls for.
MEASURED_BEST = {
    "VICTORY_MENU_PRESET": "custom", "VICTORY_MENU_CONSOLE": "series-s", "VICTORY_MENU_S_RES": "540", "VICTORY_MENU_RES": "1080to1440",
    "VICTORY_MENU_DLSS": "performance", "VICTORY_MENU_RT": "off", "VICTORY_AMBIENT": "0.8", "VICTORY_AMBIENT_AIR": "1", "VICTORY_SHADOW_LIFT": "0",
    "VICTORY_PAINTED_EVERY": "", "VICTORY_LEAVE_OUT": "", "VICTORY_VRAM_BUDGET_MB": "", "VICTORY_MENU_FPS": "1000",
    "VICTORY_FPS_LINE": "1", "VICTORY_FULLSCREEN": "",
}


def _read(path: str) -> str:
    try:
        return Path(path).read_text(errors="replace").strip()
    except OSError:
        return ""


def detect_hardware() -> dict:
    """What optimised_settings needs to know about this machine. Every field may be missing (None) when it cannot be read;
    nothing here needs root or extra packages (nvidia-smi comes with the NVIDIA driver)."""
    hw = {"cpu": None, "threads": os.cpu_count(), "cpu_max_ghz": None, "ram_gb": None,
          "gpu": None, "nvidia": False, "rtx": False, "vram_gb": None, "laptop": False, "on_battery": False}
    for line in _read("/proc/cpuinfo").splitlines():
        if line.startswith("model name"):
            hw["cpu"] = line.split(":", 1)[1].strip()
            break
    khz = _read("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq")
    if khz.isdigit():
        hw["cpu_max_ghz"] = round(int(khz) / 1e6, 1)
    m = re.search(r"MemTotal:\s+(\d+) kB", _read("/proc/meminfo"))
    if m:
        hw["ram_gb"] = round(int(m.group(1)) / 1024 / 1024)
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5).stdout.strip().splitlines()
        if out:
            name, mib = [x.strip() for x in out[0].rsplit(",", 1)]
            hw.update(gpu=name, nvidia=True, rtx="RTX" in name.upper(), vram_gb=round(int(mib) / 1024))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    if hw["gpu"] is None:  # no NVIDIA driver tools: the vendor of the first display device tells at least who made it
        for card in sorted(Path("/sys/class/drm").glob("card?/device/vendor")):
            hw["gpu"] = {"0x10de": "NVIDIA (no nvidia-smi)", "0x1002": "AMD", "0x8086": "Intel"}.get(_read(str(card)), "unknown")
            hw["nvidia"] = hw["gpu"].startswith("NVIDIA")
            break
    supplies = list(Path("/sys/class/power_supply").glob("*"))
    batteries = [p for p in supplies if _read(str(p / "type")) == "Battery" and _read(str(p / "scope")) != "Device"]
    mains = [p for p in supplies if _read(str(p / "type")) == "Mains"]
    hw["laptop"] = bool(batteries)
    if batteries:
        hw["on_battery"] = (any(_read(str(p / "online")) == "0" for p in mains) if mains
                            else any(_read(str(p / "status")) == "Discharging" for p in batteries))
    return hw


def describe_hardware(hw: dict) -> str:
    parts = [hw["cpu"] or "unknown CPU"]
    if hw["threads"]:
        parts[0] += f" ({hw['threads']} threads)"
    parts.append((hw["gpu"] or "unknown GPU") + (f" {hw['vram_gb']} GB" if hw["vram_gb"] else ""))
    if hw["ram_gb"]:
        parts.append(f"{hw['ram_gb']} GB RAM")
    if hw["laptop"]:
        parts.append("on battery" if hw["on_battery"] else "plugged in")
    return " · ".join(parts)


def optimised_settings(hw: dict, dlss: bool) -> tuple[dict, list[str]]:
    """The Optimised Settings preset: MEASURED_BEST, changed for the hardware `hw` (detect_hardware) and whether DLSS can run.
    Returns the settings and one plain line per change, for the launcher to show.

    The game is CPU-bound on one submitting thread (docs/findings.md), so graphics settings move the frame time little;
    the rules mostly keep weaker machines out of trouble (video memory, RAM, battery). Rules marked GUESS were not measured:
    only the reference laptop was."""
    cfg = dict(MEASURED_BEST)
    why = []
    if not (dlss and hw["rtx"]):
        # Measured: Series S 720 with DLSS off is the old BEST, 66.4 ms p50 on the reference laptop.
        cfg.update(VICTORY_MENU_DLSS="off", VICTORY_MENU_S_RES="720")
        why.append("DLSS off, Series S at 1280x720: " + ("no RTX card found." if not hw["rtx"] else "Streamline or nvapi is missing."))
    else:
        why.append("Series S 960x540 with DLSS performance: the measured best on an RTX laptop.")
    # Video memory stays at Auto on every card: under Wine Auto keeps 2 GB free on <= 6.5 GB cards
    # (4 GB on a 6 GB card) or 1.5 GB / an eighth on >= 8 GB cards, which a fixed limit here would only get wrong.
    if hw["vram_gb"] is not None and hw["vram_gb"] < 6:
        # GUESS: the heat haze costs video memory a card under 6 GB is short of.
        cfg["VICTORY_LEAVE_OUT"] = "731a39171b568298"
        why.append(f"Heat haze left out: only {hw['vram_gb']} GB on the card (a guess, not measured).")
    if hw["ram_gb"] is not None and hw["ram_gb"] < 24:
        # GUESS: the game ran well under the 20 GB cap on 30 GB; below 24 GB keep 6 GB for the desktop and Wine.
        cfg["memory_max_gb"] = str(max(8, hw["ram_gb"] - 6))
        why.append(f"Memory cap {cfg['memory_max_gb']} GB: {hw['ram_gb']} GB RAM (a guess, not measured).")
        if hw["ram_gb"] < 16:
            why.append("Under 16 GB RAM the game may not start or may stutter (a guess).")
    if hw["on_battery"]:
        # GUESS: on battery the CPU clocks down, and the CPU is what limits the game. A 30 fps cap costs nothing at today's
        # speed and lets the CPU rest on easy frames. (Leaving light and fog out gave no gain on AC, sweep row s720-lean.)
        cfg["VICTORY_MENU_FPS"] = "30"
        why.append("On battery: 30 fps cap to save power. Plug in for the best speed (a guess, not measured).")
    if hw["threads"] is not None and hw["threads"] < 8:
        why.append(f"Only {hw['threads']} CPU threads: expect a lower frame rate than the reference laptop's 12 (no setting fixes this).")
    return cfg, why


PATHS = [
    ("runtime", "victory.exe", str(REPO / "target/x86_64-pc-windows-gnullvm/release/victory.exe")),
    ("game_exe", "Game exe", ""),
    ("prefix", "Wine prefix", str(BASE / "prefix")),
    ("wineserver", "Patched wineserver", str(BASE / "wineserver-runtime/server/wineserver")),
    ("vkd3d_dir", "vkd3d-proton DLLs", str(BASE / "vkd3d")),
    ("data_dir", "Game data (saves)", str(BASE / "data")),
    ("cache_dir", "Shader cache", str(HOME / ".cache/protonida-next/shaders")),
    ("home_dir", "VICTORY_HOME (settings, logs)", str(BASE / "home")),
    ("xcl_home", "Protonida-NEXT home (llvm-mingw, nvidia-sdk)", str(BASE)),
    ("memory_max_gb", "Memory cap (GB)", "20"),
    ("background", "Background image (optional, your own file)", ""),
]


def cache_is_empty(cfg: dict) -> bool:
    """True when the shader cache holds nothing yet: a first start would build every shader while the game runs."""
    try:
        return not any(Path(cfg["cache_dir"]).iterdir())
    except OSError:
        return True


def shaders_ready(cfg: dict) -> bool:
    """True only when translated shaders exist and (if a pipeline book is present) compiled host pipelines exist."""
    cache = Path(cfg["cache_dir"])
    shaders = cache / "shaders"
    has_shader = False
    try:
        for _root, _dirs, files in os.walk(shaders):
            if files:
                has_shader = True
                break
    except OSError:
        return False
    if not has_shader:
        return False
    pipelines = cache / "pipelines"
    if (pipelines / "known-pipelines.bin").is_file():
        try:
            for root, _dirs, files in os.walk(pipelines):
                for name in files:
                    if name.startswith("host-pipelines.bin") and Path(root, name).stat().st_size > 0:
                        return True
        except OSError:
            return False
        return False
    return True


def dir_size_gb(path: str) -> float:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total / 1e9


def default_config() -> dict:
    cfg = {k: v for k, _, v in PATHS}
    hw = detect_hardware()
    hw["on_battery"] = False  # a first start on battery should not keep the battery settings for good
    cfg.update(optimised_settings(hw, dlss_ready(cfg))[0])
    cfg["extra_sets"] = ""
    cfg["preload_first"] = not shaders_ready(cfg)
    cfg["skip_intro"] = False
    return cfg


def load_config() -> dict:
    cfg = default_config()
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except (OSError, ValueError):
        pass
    cfg.update(read_settings(cfg))
    return cfg


def read_settings(cfg: dict) -> dict:
    """The launcher's keys as the game's settings file holds them: F1 saves there, so it is newer than launcher.json.
    Only values the Graphics page can show are taken."""
    try:
        text = (Path(cfg["home_dir"]) / SETTINGS_NAME).read_text(errors="replace")
    except OSError:
        return {}
    return parse_settings(text)


def parse_settings(text: str) -> dict:
    choices = {key: {c[0] for c in options} for _, key, options in ROWS}
    got = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if sep and key in choices and value in choices[key]:
            got[key] = value
    return got


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))


def wine_path(p: str) -> str:
    return "Z:" + str(p).replace("/", "\\")


def streamline_dir(cfg: dict) -> Path | None:
    """The folder holding NVIDIA's Streamline DLLs (sl.interposer.dll), or None. The runtime looks only in
    VICTORY_STREAMLINE_DIR, <VICTORY_HOME>/nvidia-sdk/Streamline/bin/x64 and beside victory.exe (play.rs, streamline_dir),
    so prepare passes this folder in VICTORY_STREAMLINE_DIR: without it the game turned DLSS off (laptop, 2026-12-04)."""
    roots = [Path(cfg["runtime"]).parent / "nvidia-sdk", Path(cfg["xcl_home"]) / "nvidia-sdk"]
    for root in roots:
        if root.is_dir():
            for dirpath, dirs, files in os.walk(root):
                if "sl.interposer.dll" in files:
                    return Path(dirpath)
                if len(Path(dirpath).relative_to(root).parts) >= 4:
                    dirs.clear()
    return None


def has_streamline(cfg: dict) -> bool:
    return streamline_dir(cfg) is not None


# DLSS under Wine needs NVIDIA's nvapi (dxvk-nvapi, as Proton ships it) and NGX (the driver's own Wine DLLs) in the
# prefix, the NGXCore registry key, and DXVK_ENABLE_NVAPI=1 (else DXVK hides the NVIDIA GPU and Streamline reports
# "no supported adapter, driver 0.0.0"). Verified 2026-12-02 (bench/settings-sweep, sweep-dl-low).
NVAPI_DIRS = [BASE / "nvapi", HOME / ".local/share/Steam/steamapps/common/Proton 11.0/files/lib/wine/nvapi/x86_64-windows"]
NVIDIA_WINE_DIR = Path("/usr/lib64/nvidia/wine")
NVAPI_DLLS = ("nvapi64.dll", "nvofapi64.dll")
NGX_DLLS = ("nvngx.dll", "_nvngx.dll")
NGX_KEY = r"HKLM\SOFTWARE\NVIDIA Corporation\Global\NGXCore"


def nvapi_sources() -> dict[str, Path]:
    """Where each nvapi/NGX DLL is copied from (only those that exist)."""
    found = {}
    for dll in NVAPI_DLLS:
        for d in NVAPI_DIRS:
            if (d / dll).is_file():
                found[dll] = d / dll
                break
    for dll in NGX_DLLS:
        if (NVIDIA_WINE_DIR / dll).is_file():
            found[dll] = NVIDIA_WINE_DIR / dll
    return found


def has_nvapi(cfg: dict) -> bool:
    sys32 = Path(cfg["prefix"]) / "drive_c/windows/system32"
    have = nvapi_sources()
    return all(dll in have or (sys32 / dll).is_file() for dll in ("nvapi64.dll", *NGX_DLLS))


def dlss_ready(cfg: dict) -> bool:
    return has_streamline(cfg) and has_nvapi(cfg)


def setup_nvapi(cfg: dict, env: dict) -> None:
    """Copies the nvapi/NGX DLLs into the prefix when missing or changed and adds the NGXCore key once."""
    sys32 = Path(cfg["prefix"]) / "drive_c/windows/system32"
    for dll, src in nvapi_sources().items():
        dst = sys32 / dll
        if not (dst.is_file() and filecmp.cmp(src, dst, shallow=False)):
            shutil.copy2(src, dst)
    try:
        has_key = "NGXCore" in (Path(cfg["prefix"]) / "system.reg").read_text(errors="replace")
    except OSError:
        has_key = False
    if not has_key:
        subprocess.run(["wine", "reg", "add", NGX_KEY, "/v", "FullPath", "/t", "REG_SZ", "/d", r"C:\Windows\System32", "/f"],
                       env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def write_settings(cfg: dict) -> Path:
    """Replaces the launcher's keys in the game's settings file, keeps every other line."""
    path = Path(cfg["home_dir"]) / SETTINGS_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    values = {k: cfg.get(k, "") for k in KEYS}
    if not dlss_ready(cfg):
        values["VICTORY_MENU_DLSS"] = "off"
    lines, seen = [], set()
    if path.exists():
        for line in path.read_text(errors="replace").splitlines():
            key = line.split("=", 1)[0].strip()
            if key in values:
                if key not in seen:
                    lines.append(f"{key}={values[key]}")
                    seen.add(key)
            else:
                lines.append(line)
    lines += [f"{k}={v}" for k, v in values.items() if k not in seen]
    path.write_text("\r\n".join(lines) + "\r\n")
    return path


def preflight(cfg: dict) -> str | None:
    """Why a launch cannot start, or None."""
    if subprocess.run(["pgrep", "-f", r"[v]ictory\.exe|[l]eonida\.exe"], capture_output=True).returncode == 0:
        return "A game is already running."
    runtime = Path(cfg["runtime"])
    if not runtime.is_file():
        return f"Runtime not found: {runtime}"
    if not Path(cfg["game_exe"]).is_file():
        return "Game exe not set or missing (Paths)."
    for dll in ("dxcompiler.dll", "dxil.dll"):
        if not (runtime.parent / dll).is_file():
            return f"{dll} missing beside the runtime (copy the DXC pair next to victory.exe)."
    if not (Path(cfg["prefix"]) / "drive_c/windows/system32/d3dcompiler_47.dll").is_file():
        return "d3dcompiler_47.dll missing in the prefix's system32."
    if not Path(cfg["wineserver"]).is_file():
        return f"Patched wineserver not found: {cfg['wineserver']}"
    return None


def driver_cache_env(cache_dir: str) -> dict[str, str]:
    """NVIDIA Vulkan and vkd3d-proton shader cache defaults kept inside cache_dir so other apps cannot evict them."""
    root = Path(cache_dir)
    return {
        "__GL_SHADER_DISK_CACHE": "1",
        "__GL_SHADER_DISK_CACHE_PATH": str(root / "nvidia"),
        "__GL_SHADER_DISK_CACHE_SIZE": "10737418240",
        "__GL_SHADER_DISK_CACHE_SKIP_CLEANUP": "1",
        "VKD3D_SHADER_CACHE_PATH": str(root / "vkd3d"),
    }


def vkd3d_nvidia_env() -> dict[str, str]:
    """vkd3d-proton defaults for NVIDIA Linux (docs/linux-proton.md):
    - VK_NV_raw_access_chains triggers Xid 13 MMU faults (Marvisak/VIctory#542).
    - VK_EXT_descriptor_heap triggers Xid 31 GPCCLIENT_GCC faults on NVIDIA 620+ (vkd3d-proton#3197).
    """
    return {
        "VKD3D_CONFIG": "no_descriptor_heap",
        "VKD3D_DISABLE_EXTENSIONS": "VK_NV_raw_access_chains",
    }


def prepare(cfg: dict, mode: str = "play") -> tuple[list[str], dict]:
    """Makes the folders, wineserver and DLLs ready; returns the command and environment.

    `mode`: "play" starts the game, "preload-play" makes every shader first (`play --preload`, about 20 minutes),
    "preload" only makes the shaders (`victory.exe preload`, for the night before).
    """
    for d in ("home_dir", "cache_dir"):
        Path(cfg[d]).mkdir(parents=True, exist_ok=True)
    data = Path(cfg["data_dir"])
    env = dict(os.environ)
    env.update({
        "WINEPREFIX": cfg["prefix"], "WINEARCH": "win64", "WINEDEBUG": "-all",
        "__NV_PRIME_RENDER_OFFLOAD": "1", "__VK_LAYER_NV_optimus": "NVIDIA_only", "VKD3D_FILTER_DEVICE_NAME": "NVIDIA",
        "WINEPATH": wine_path(cfg["xcl_home"] + "/llvm-mingw/x86_64-w64-mingw32/bin"),
        "WINEDLLOVERRIDES": "d3d12,d3d12core=n;d3dcompiler_47=n,b;nvapi64,nvofapi64=n",
        "DXVK_ENABLE_NVAPI": "1", "NVIDIA_WINE_DLL_DIR": str(NVIDIA_WINE_DIR),
        "VICTORY_HOME": wine_path(cfg["home_dir"]), "VICTORY_DATA_DIR": wine_path(cfg["data_dir"]),
        "VICTORY_CACHE_DIR": wine_path(cfg["cache_dir"]), "VICTORY_GAME_DIR": wine_path(str(Path(cfg["game_exe"]).parent)),
        "VICTORY_LOG": "info",
    })
    # Wine 11.22+: fencing [4 GiB, 128 GiB) turns it into AREA_RESERVED on VirtualFree,
    # which alloc_reserved_area (>= 4 GiB) and alloc_free_area both skip -> 16 GiB OOM.
    env.setdefault("VICTORY_FENCE_DLSS_START", "0")
    cache_env = driver_cache_env(cfg["cache_dir"])
    for key in ("__GL_SHADER_DISK_CACHE_PATH", "VKD3D_SHADER_CACHE_PATH"):
        Path(env.get(key) or cache_env[key]).mkdir(parents=True, exist_ok=True)
    for key, val in cache_env.items():
        env.setdefault(key, val)
    for key, val in vkd3d_nvidia_env().items():
        env.setdefault(key, val)
    sl_dir = streamline_dir(cfg)
    if sl_dir is not None and not os.environ.get("VICTORY_STREAMLINE_DIR"):
        env["VICTORY_STREAMLINE_DIR"] = wine_path(str(sl_dir))
    if not prefix_server_running(cfg["prefix"]):
        subprocess.Popen([cfg["wineserver"], "-p"], cwd="/", env={**os.environ, "WINEPREFIX": cfg["prefix"]},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        time.sleep(1)
    sys32 = Path(cfg["prefix"]) / "drive_c/windows/system32"
    for dll in ("d3d12.dll", "d3d12core.dll"):
        src, dst = Path(cfg["vkd3d_dir"]) / dll, sys32 / dll
        if src.is_file() and not (dst.is_file() and filecmp.cmp(src, dst, shallow=False)):
            shutil.copy2(src, dst)
    if has_streamline(cfg):
        setup_nvapi(cfg, env)
    write_settings(cfg)
    cmd = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={cfg['memory_max_gb']}G", "-p", "MemorySwapMax=0", "wine", cfg["runtime"]]
    if mode == "preload":
        return cmd + ["preload", wine_path(str(Path(cfg["game_exe"]).parent))], env
    cmd += ["play", wine_path(cfg["game_exe"]), "--dlss", "off", "--no-framegen-ready",
            # Wine 11.22: fencing [4 GiB, 128 GiB) turns the window into AREA_RESERVED,
            # where alloc_reserved_area refuses >= 4 GiB and alloc_free_area skips it.
            "--set", "VICTORY_FENCE_DLSS_START=0"]
    if cfg.get("skip_intro"):
        # `intro`, not `1`: `1` also skips movies shown during play, and the title then waits on the skipped movie and
        # freezes (crates/victory-hle/src/modules/bink.rs). `intro` skips only the movies before the world is first drawn.
        cmd += ["--set", "VICTORY_SKIP_BINK=intro"]
    if mode == "preload-play":
        cmd.append("--preload")
    for line in cfg.get("extra_sets", "").splitlines():
        if "=" in line.strip():
            cmd += ["--set", line.strip()]
    return cmd, env


def prefix_server_running(prefix: str) -> bool:
    for pid in subprocess.run(["pgrep", "-x", "wineserver"], capture_output=True, text=True).stdout.split():
        try:
            if f"WINEPREFIX={prefix}".encode() in Path(f"/proc/{pid}/environ").read_bytes().split(b"\0"):
                return True
        except OSError:
            pass
    return False


def start_and_watch(cmd, env, on_line, on_exit) -> subprocess.Popen:
    """Starts `cmd` in its own process group; waits on the process, not its output
    (wineserver inherits the pipe and outlives the game)."""
    proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            errors="replace", start_new_session=True)
    threading.Thread(target=lambda: [on_line(line) for line in proc.stdout], daemon=True).start()
    threading.Thread(target=lambda: on_exit(proc.wait()), daemon=True).start()
    return proc


def stop_group(proc: subprocess.Popen, grace: float = 5.0) -> None:
    import signal
    try:
        pgid = os.getpgid(proc.pid)
    except ProcessLookupError:
        return
    for sig in (signal.SIGCONT, signal.SIGTERM):
        try:
            os.killpg(pgid, sig)
        except ProcessLookupError:
            return

    def kill_later() -> None:
        try:
            proc.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(pgid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    threading.Thread(target=kill_later, daemon=True).start()


def build_css() -> str:
    """The launcher's own stylesheet on top of Adwaita, made from STYLE only (colours of state come from Adwaita's
    named colours, so they follow light, dark and high contrast). docs/linux/launcher-style.md is the written form."""
    t = STYLE
    return f"""
.hero {{ font-family: {t['font_hero']}; font-size: {t['hero']}px; font-weight: 900; letter-spacing: {t['track_hero']}px; }}
.hero-tag {{ font-size: {t['tag']}px; font-weight: 700; letter-spacing: {t['track_wide']}px; }}
.dot {{ min-width: {t['dot']}px; min-height: {t['dot']}px; border-radius: {t['r_round']}px; background: alpha(currentColor, 0.4); }}
.dot.ready, .dot.running {{ background: @success_color; }}
.dot.preloading {{ background: @warning_color; }}
.dot.bad {{ background: @error_color; }}
button.play, button.stop {{ background-color: transparent; color: {t['on_action']}; font-size: {t['action_text']}px; font-weight: 800; }}
button.play {{ background-image: linear-gradient(135deg, {t['play_from']}, {t['play_to']}); }}
button.stop {{ background-image: linear-gradient(135deg, {t['stop_from']}, {t['stop_to']}); }}
button.play:hover, button.stop:hover {{ filter: brightness(1.1); }}
button.play:active, button.stop:active {{ filter: brightness(0.9); }}
.home {{ background: {t['black']}; }}
.home-scene {{ opacity: 0; transition: opacity {t['t_scene']}ms ease-out; }}
.home-shade {{ background-image: linear-gradient(180deg, {t['shade_top']}, {t['shade_bottom']}); opacity: 0; transition: opacity {t['t_scene']}ms ease-out; }}
window {{ transition: outline-color {t['t_frame']}ms ease-out, box-shadow {t['t_frame']}ms ease-out; }}
window.opening {{ outline-color: {t['frame_off']}; box-shadow: none; }}
.home-ui {{ opacity: 0; transform: translateY({t['rise']}px); transition: opacity {t['t_ui']}ms ease-out {t['d_ui']}ms, transform {t['t_ui']}ms ease-out {t['d_ui']}ms; }}
.home.shown .home-scene, .home.shown .home-shade, .home.shown .home-ui {{ opacity: 1; }}
.home.shown .home-ui {{ transform: none; }}
.home headerbar {{ background: transparent; box-shadow: none; color: {t['on_banner']}; }}
.home-text {{ padding: {t['home_pad']}px; color: {t['on_banner']}; }}
.home-status {{ color: {t['status_on_scene']}; }}
button.home-link {{ color: {t['on_banner']}; margin-top: {t['s6']}px; }}
.log-view {{ padding: {t['s12']}px; background: transparent; }}
"""


def _rgb(h: str) -> tuple:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def draw_scene(cr, w: float, h: float) -> None:
    """A Vice City sunset drawn from nothing but shapes: sky, striped sun, skyline, sea, palms. Deterministic."""
    import math
    import random
    import cairo
    rnd = random.Random(6)
    horizon = h * 0.66
    sky = cairo.LinearGradient(0, 0, 0, horizon)
    for pos, col in zip((0, 0.45, 0.78, 1), SCENE["sky"]):
        sky.add_color_stop_rgb(pos, *_rgb(col))
    cr.set_source(sky)
    cr.rectangle(0, 0, w, horizon)
    cr.fill()
    for _ in range(70):
        cr.set_source_rgba(1, 1, 1, rnd.uniform(0.15, 0.6))
        cr.arc(rnd.uniform(0, w), rnd.uniform(0, horizon * 0.5), rnd.uniform(0.5, 1.4), 0, 2 * math.pi)
        cr.fill()
    # The sun, with the bars cut out of its lower half.
    cx, cy, r = w * 0.70, horizon - min(w, h) * 0.10, min(w, h) * 0.24
    cr.push_group()
    sun = cairo.LinearGradient(0, cy - r, 0, cy + r)
    for pos, col in zip((0, 0.5, 1), SCENE["sun"]):
        sun.add_color_stop_rgb(pos, *_rgb(col))
    cr.set_source(sun)
    cr.arc(cx, cy, r, 0, 2 * math.pi)
    cr.fill()
    cr.set_operator(cairo.OPERATOR_DEST_OUT)
    for i in range(7):
        y = cy - r * 0.30 + i * r * 0.14
        cr.rectangle(cx - r, y, 2 * r, r * (0.02 + i * 0.016))
        cr.fill()
    cr.pop_group_to_source()
    cr.paint()
    # Two layers of skyline.
    for colour, top, lo, hi in ((SCENE["far"], 0.06, 14, 34), (SCENE["near"], 0.11, 22, 56)):
        cr.set_source_rgb(*_rgb(colour))
        x = -10.0
        while x < w:
            bw, bh = rnd.uniform(lo, hi), rnd.uniform(0.02, top) * h
            cr.rectangle(x, horizon - bh, bw, bh + 2)
            if rnd.random() < 0.18:
                cr.rectangle(x + bw / 2 - 1, horizon - bh - rnd.uniform(8, 26), 2, 30)
            cr.fill()
            x += bw + rnd.uniform(0, 6)
    # Sea, with the sun's reflection.
    sea = cairo.LinearGradient(0, horizon, 0, h)
    sea.add_color_stop_rgb(0, *_rgb(SCENE["sea"][0]))
    sea.add_color_stop_rgb(1, *_rgb(SCENE["sea"][1]))
    cr.set_source(sea)
    cr.rectangle(0, horizon, w, h - horizon)
    cr.fill()
    gr, gg, gb = _rgb(SCENE["glow"])
    for i in range(14):
        y = horizon + 6 + i * i * 1.6
        half = r * (0.9 - i * 0.045)
        if half <= 0 or y > h:
            break
        cr.set_source_rgba(gr, gg, gb, 0.5 - i * 0.03)
        cr.rectangle(cx - half, y, 2 * half, 2 + i * 0.5)
        cr.fill()

    def palm(x: float, base: float, height: float, lean: float) -> None:
        cr.set_source_rgb(*_rgb(SCENE["palm"]))
        top = (x + lean, base - height)
        cr.move_to(x - 7, base)
        cr.curve_to(x - 5, base - height * 0.5, x + lean * 0.4 - 3, base - height * 0.8, top[0] - 2, top[1])
        cr.line_to(top[0] + 2, top[1])
        cr.curve_to(x + lean * 0.4 + 3, base - height * 0.8, x + 5, base - height * 0.5, x + 7, base)
        cr.close_path()
        cr.fill()
        reach = height * 0.42
        for ang in (-170, -145, -118, -90, -62, -35, -10, 15, 160):
            a = math.radians(ang)
            ex, ey = top[0] + math.cos(a) * reach, top[1] + math.sin(a) * reach * 0.7 + reach * 0.35
            c1 = (top[0] + math.cos(a) * reach * 0.5, top[1] + math.sin(a) * reach * 0.7 - reach * 0.3)
            c2 = (top[0] + math.cos(a) * reach * 0.85, top[1] + math.sin(a) * reach * 0.7 - reach * 0.1)
            cr.move_to(*top)
            cr.curve_to(*c1, *c2, ex, ey)
            cr.curve_to(c2[0], c2[1] + reach * 0.12, c1[0], c1[1] + reach * 0.1, *top)
            cr.fill()

    palm(w * 0.955, h * 1.02, h * 0.60, -w * 0.035)
    palm(w * 0.905, h * 1.02, h * 0.40, w * 0.02)


SHADER_LINE = re.compile(r"(\d+) shaders in the cache, file (\d+) of (\d+) \((\d+) %, (\d+) % of bytes\), (\d+) s")
LIBRARY_LINE = re.compile(r"(\d+) of (\d+) in the library, (\d+) s")
WARM_LINE = re.compile(r"^\s*(\d+) of (\d+), (\d+) s\s*$")
DONE_LINE = re.compile(r"Shaders preloaded in ([\d.]+) min")


def parse_progress(line: str):
    """What a preload line says, as (step, fraction, seconds, detail), or None.

    The runtime prints two kinds: translating the title's shaders (step 1, by bytes read) and making
    pipelines (step 2, `n of total`). Lines are `println!`ed in apps/victory/src/translate.rs and warm.rs."""
    m = SHADER_LINE.search(line)
    if m:
        n, f, total, _pct, bytes_pct, secs = (int(g) for g in m.groups())
        return 1, min(bytes_pct / 100, 1.0), secs, f"{n:,} shaders made, file {f} of {total:,}"
    m = LIBRARY_LINE.search(line) or WARM_LINE.search(line)
    if m:
        n, total, secs = (int(g) for g in m.groups())
        return 2, min(n / max(total, 1), 1.0), secs, f"{n:,} of {total:,} pipelines"
    return None


def time_left(fraction: float, secs: float) -> str:
    """A rough 'time left' for the current step from how long its share took; '' until there is enough to go on."""
    if fraction < 0.03 or secs < 20:
        return ""
    left = secs * (1 - fraction) / fraction
    if left < 60:
        return "less than a minute left"
    return f"about {round(left / 60)} min left"


def progress_text(step: int, fraction: float, secs: float, detail: str) -> str:
    name = "Shaders" if step == 1 else "Pipelines"
    parts = [f"Step {step} of 2 · {name} {fraction * 100:.0f} %", detail, time_left(fraction, secs)]
    return " · ".join(p for p in parts if p)


def cache_report(path: str) -> dict:
    """Size of the shader cache folder, by top-level folder, and when anything in it last changed."""
    sizes: dict = {}
    newest = 0.0
    try:
        entries = list(Path(path).iterdir())
    except OSError:
        return {"sizes": {}, "total": 0, "newest": 0.0}
    for entry in entries:
        total = 0
        files = [entry] if entry.is_file() else [Path(d) / f for d, _, fs in os.walk(entry) for f in fs]
        for f in files:
            try:
                st = f.lstat()
            except OSError:
                continue
            total += st.st_size
            newest = max(newest, st.st_mtime)
        sizes[entry.name] = total
    return {"sizes": sizes, "total": sum(sizes.values()), "newest": newest}


def clear_cache(cfg: dict) -> tuple:
    """Runs the runtime's own `clear-shaders` (it deletes the translated shaders and the pipelines made of them, and
    keeps the translated title, saves and settings). Returns (ok, its last relevant line)."""
    why = preflight(cfg)
    if why:
        return False, why
    import tempfile
    _cmd, env = prepare(cfg, "play")
    # Into a file, not a pipe: Wine's background server inherits a pipe and would keep it open after the command ends.
    with tempfile.TemporaryFile("w+") as out:
        done = subprocess.run(["wine", cfg["runtime"], "clear-shaders"], env=env, stdout=out, stderr=subprocess.STDOUT, timeout=300)
        out.seek(0)
        lines = [l for l in out.read().splitlines() if "cleared" in l.lower() or "freed" in l.lower() or "error" in l.lower()]
    return done.returncode == 0, (lines[-1] if lines else f"exit {done.returncode}")


def self_test() -> int:
    """`--self-test`: the progress parser against the lines the runtime's own tests print."""
    got = parse_progress("25000 shaders in the cache, file 812 of 2410 (33 %, 41 % of bytes), 173 s")
    assert got == (1, 0.41, 173, "25,000 shaders made, file 812 of 2,410"), got
    assert parse_progress("4000 of 12000 in the library, 90 s")[:3] == (2, 4000 / 12000, 90)
    assert parse_progress("2000 of 8000, 45 s")[:3] == (2, 0.25, 45)
    assert parse_progress("warm-up      3000 shaders so far, 20 s") is None
    assert parse_progress("INFO vkd3d: 5 of 10 something else") is None
    assert time_left(0.5, 600) == "about 10 min left" and time_left(0.01, 600) == "" and time_left(0.99, 600) == "less than a minute left"
    assert DONE_LINE.search("Shaders preloaded in 21.4 min. Starting the game.").group(1) == "21.4"
    ref = {"cpu": "AMD Ryzen 5 7535HS", "threads": 12, "cpu_max_ghz": 4.6, "ram_gb": 30, "gpu": "NVIDIA GeForce RTX 4050 Laptop GPU",
           "nvidia": True, "rtx": True, "vram_gb": 6, "laptop": True, "on_battery": False}
    assert optimised_settings(ref, True)[0] == MEASURED_BEST  # the reference laptop gets exactly what was measured
    got = optimised_settings(ref, False)[0]
    assert got["VICTORY_MENU_DLSS"] == "off" and got["VICTORY_MENU_S_RES"] == "720"
    weak = dict(ref, gpu="AMD", nvidia=False, rtx=False, vram_gb=4, ram_gb=16, threads=6, on_battery=True)
    got, why = optimised_settings(weak, True)
    assert got["VICTORY_MENU_DLSS"] == "off" and got["VICTORY_VRAM_BUDGET_MB"] == "" and got["memory_max_gb"] == "10"
    assert got["VICTORY_MENU_FPS"] == "30" and len(why) == 5, why
    unknown = {k: None for k in ref} | {"nvidia": False, "rtx": False, "laptop": False, "on_battery": False}
    assert optimised_settings(unknown, True)[0]["VICTORY_MENU_DLSS"] == "off"
    assert describe_hardware(unknown) == "unknown CPU · unknown GPU"
    detect_hardware()  # must not raise on any machine
    assert SETTINGS_NAME == "sandbar-settings.txt"  # the file victory play reads (play.rs)
    got = parse_settings("VICTORY_MENU_CONSOLE=series-x\r\nVICTORY_MENU_DLSS=bogus\r\nVICTORY_PAD_BUTTONS=x\r\n# note\r\nVICTORY_AMBIENT=\r\n")
    assert got == {"VICTORY_MENU_CONSOLE": "series-x", "VICTORY_AMBIENT": ""}, got
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        sl = Path(tmp) / "xcl/nvidia-sdk/streamline-v2.14.16/bin/x64"
        sl.mkdir(parents=True)
        (sl / "sl.interposer.dll").write_bytes(b"")
        probe = {"runtime": f"{tmp}/none/victory.exe", "xcl_home": f"{tmp}/xcl"}
        assert streamline_dir(probe) == sl and wine_path(str(sl)).endswith("\\bin\\x64")
        assert streamline_dir({"runtime": f"{tmp}/none/victory.exe", "xcl_home": f"{tmp}/none"}) is None
        cdir = Path(tmp) / "cache"
        assert not shaders_ready({"cache_dir": str(cdir)})
        (cdir / "shaders/00").mkdir(parents=True)
        (cdir / "shaders/00/a.bin").write_bytes(b"x")
        assert shaders_ready({"cache_dir": str(cdir)})
        (cdir / "pipelines/adapters/gpu0").mkdir(parents=True)
        (cdir / "pipelines/known-pipelines.bin").write_bytes(b"1234")
        assert not shaders_ready({"cache_dir": str(cdir)})
        (cdir / "pipelines/adapters/gpu0/host-pipelines.bin").write_bytes(b"1234")
        assert shaders_ready({"cache_dir": str(cdir)})
        dcache = driver_cache_env(str(cdir))
        assert dcache["__GL_SHADER_DISK_CACHE"] == "1"
        assert dcache["__GL_SHADER_DISK_CACHE_PATH"] == str(cdir / "nvidia")
        assert dcache["__GL_SHADER_DISK_CACHE_SIZE"] == "10737418240"
        assert dcache["__GL_SHADER_DISK_CACHE_SKIP_CLEANUP"] == "1"
        assert dcache["VKD3D_SHADER_CACHE_PATH"] == str(cdir / "vkd3d")
        assert vkd3d_nvidia_env() == {
            "VKD3D_CONFIG": "no_descriptor_heap",
            "VKD3D_DISABLE_EXTENSIONS": "VK_NV_raw_access_chains",
        }
    print("self-test ok")
    return 0


def preset_summary(cfg: dict) -> str:
    """One line for the Play page: what a start would run, from the settings on the Graphics page."""
    def label(key: str) -> str:
        for _, k, choices in ROWS:
            if k == key:
                return dict(choices).get(cfg.get(key, ""), cfg.get(key, "")).split(" (")[0]
        return ""
    console = label("VICTORY_MENU_CONSOLE")
    size = label("VICTORY_MENU_S_RES") if cfg.get("VICTORY_MENU_CONSOLE") == "series-s" else label("VICTORY_MENU_RES")
    return f"{console} · {size} · DLSS {label('VICTORY_MENU_DLSS').lower()} · ray tracing {label('VICTORY_MENU_RT').lower()}"


def version() -> str:
    try:
        for line in (REPO / "Cargo.toml").read_text().splitlines():
            if line.startswith("version"):
                return "v" + line.split('"')[1]
    except (OSError, IndexError):
        pass
    m = re.search(r"protonida-next-(\d+\.\d+\.\d+)", str(load_config().get("runtime", "")))
    return "v" + m.group(1) if m else ""


def run_gui() -> None:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    try:
        gi.require_version("Adw", "1")
        from gi.repository import Adw
    except (ValueError, ImportError):
        sys.exit("The launcher needs libadwaita 1.4 or newer for PyGObject (Fedora: sudo dnf install libadwaita; "
                 "Debian/Ubuntu: sudo apt install gir1.2-adw-1).")
    from gi.repository import Gdk, GLib, GObject, Gtk

    def css_class(widget, *names):
        for n in names:
            widget.add_css_class(n)
        return widget

    def pill(label, *classes, handler=None):
        b = css_class(Gtk.Button(label=label, valign=Gtk.Align.CENTER), "pill", *classes)
        if handler:
            b.connect("clicked", handler)
        return b

    def small(label, *classes, handler=None):
        b = css_class(Gtk.Button(label=label, valign=Gtk.Align.CENTER), *classes)
        if handler:
            b.connect("clicked", handler)
        return b

    def info_row(title):
        """A boxed-list row whose subtitle is the value (plain text: paths may hold '&' or '<')."""
        row = Adw.ActionRow(title=title, use_markup=False)
        row.set_subtitle_selectable(True)
        css_class(row, "property")
        return row

    def group(title="", description="", *children, suffix=None):
        g = Adw.PreferencesGroup(title=title, description=description)
        for c in children:
            g.add(c)
        if suffix:
            g.set_header_suffix(suffix)
        return g

    def prefs_page(*groups):
        p = Adw.PreferencesPage()
        for g in groups:
            p.add(g)
        return p

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title="Protonida-NEXT")
            self.set_default_size(1000, 760)
            self.cfg = load_config()
            self.proc = None
            self.applying = False
            self.pulse_id = 0
            self.mode, self.recorded, self.began, self.cache_total = None, False, 0.0, 0
            provider = Gtk.CssProvider()
            provider.load_from_string(build_css())
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

            # Two views, cross-faded: the home screen (the retrowave scene, the name, Play and Customize) and the app (the
            # pages: Start, Graphics, Shaders, Paths, Log), reached with Customize. The app's pages are tabs across the top
            # by default, or a sidebar like GNOME Settings (Start → Misc → Layout, read when the launcher opens).
            self.dots, self.state_labels, self.actions = [], [], []
            self.top = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350)
            self.toasts = Adw.ToastOverlay(child=self.top)
            self.set_content(self.toasts)
            self.stack = Adw.ViewStack(vexpand=True)
            sidebar_layout = self.cfg.get("layout") == "sidebar"

            def state_box(**kw):
                box = Gtk.Box(spacing=STYLE["s6"], valign=Gtk.Align.CENTER, **kw)
                dot = css_class(Gtk.Box(valign=Gtk.Align.CENTER), "dot", "ready")
                label = css_class(Gtk.Label(label="Ready", xalign=0), "caption-heading")
                box.append(dot)
                box.append(label)
                self.dots.append(dot)
                self.state_labels.append(label)
                return box

            def action_stack():
                """Play and Stop share one spot: Stop takes Play's place while the game (or a preload) runs."""
                play_btn = pill("Play", "play", handler=self.on_launch)
                stop_btn = pill("Stop", "stop", handler=self.on_stop)
                s = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, halign=Gtk.Align.CENTER)
                for name, b in (("play", play_btn), ("stop", stop_btn)):
                    b.set_valign(Gtk.Align.FILL)
                    s.add_named(b, name)
                s.set_size_request(STYLE["w_action"], STYLE["h_action"])
                self.actions.append(s)
                return s, play_btn

            def home_button():
                b = css_class(Gtk.Button(icon_name="go-home-symbolic", tooltip_text="Home"), "flat")
                b.connect("clicked", lambda _b: self.top.set_visible_child_name("home"))
                return b

            self.save_btn = small("Save", handler=self.on_save)
            self.save_btn.set_tooltip_text("Keep the graphics settings and paths, and write the game's settings file")
            if sidebar_layout:
                self.sidebar = css_class(Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, vexpand=True), "navigation-sidebar")
                self.sidebar.connect("row-selected", lambda _l, row: row and self.stack.set_visible_child_name(row.page))
                side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                side.append(self.sidebar)
                side.append(state_box(margin_start=STYLE["s18"], margin_end=STYLE["s18"], margin_bottom=STYLE["s18"]))
                side_view = Adw.ToolbarView(content=side)
                side_header = Adw.HeaderBar(show_end_title_buttons=False,
                                            title_widget=Adw.WindowTitle(title="Protonida", subtitle=version()))
                side_header.pack_start(home_button())
                side_view.add_top_bar(side_header)
                self.page_title = Adw.WindowTitle(title="Start")
                header = Adw.HeaderBar(show_start_title_buttons=False, title_widget=self.page_title)
                header.pack_end(self.save_btn)
                view = Adw.ToolbarView(content=self.stack)
                view.add_top_bar(header)
                app_view = Adw.OverlaySplitView(sidebar=side_view, content=view, min_sidebar_width=STYLE["w_sidebar"],
                                                max_sidebar_width=STYLE["w_sidebar"])
            else:
                self.sidebar, self.page_title = None, None
                header = Adw.HeaderBar(title_widget=Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE))
                header.pack_start(home_button())
                header.pack_start(state_box(margin_start=STYLE["s6"]))
                header.pack_end(self.save_btn)
                app_view = Adw.ToolbarView(content=self.stack)
                app_view.add_top_bar(header)
            self.stack.connect("notify::visible-child-name", lambda *_: self.on_page())

            # Home: the scene fills the window (or your own picture, set under Paths); on opening it fades up from black, then
            # the window's border appears, then the name and the buttons rise into place (build_css: .home.shown, window.opening).
            self.home = css_class(Gtk.Overlay(), "home")
            self.scene = css_class(Gtk.DrawingArea(hexpand=True, vexpand=True), "home-scene")
            self.scene.set_draw_func(lambda _a, cr, w, h: draw_scene(cr, w, h))
            self.picture = css_class(Gtk.Picture(hexpand=True, vexpand=True, content_fit=Gtk.ContentFit.COVER, visible=False), "home-scene")
            self.home.set_child(self.scene)
            self.home.add_overlay(self.picture)
            shade = css_class(Gtk.Box(), "home-shade")
            shade.set_can_target(False)
            self.home.add_overlay(shade)
            home_header = css_class(Adw.HeaderBar(show_title=False), "flat", "home-ui")
            home_header.pack_start(state_box(margin_start=STYLE["s12"]))
            home_bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.START)
            home_bar.append(home_header)
            self.home.add_overlay(home_bar)
            hero = css_class(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.END, halign=Gtk.Align.START),
                             "home-ui", "home-text")
            hero.append(css_class(Gtk.Label(label=f"NEXT · XBOX SERIES ON LINUX · {version()}".strip(" ·"), xalign=0), "hero-tag"))
            hero.append(css_class(Gtk.Label(label="PROTONIDA", xalign=0), "hero"))
            self.summary = Gtk.Label(label="", xalign=0, wrap=True)
            hero.append(self.summary)
            home_action, self.play_btn = action_stack()
            home_action.set_halign(Gtk.Align.START)
            home_action.set_margin_top(STYLE["s24"])
            customize = css_class(Gtk.Button(label="Customize", halign=Gtk.Align.START), "flat", "pill", "home-link")
            customize.set_size_request(STYLE["w_action"], -1)
            customize.connect("clicked", lambda _b: self.open_app("start"))
            self.progress3 = Gtk.ProgressBar(visible=False, margin_top=STYLE["s12"])
            self.progress3.set_size_request(STYLE["w_action"], -1)
            self.progress3.set_halign(Gtk.Align.START)
            self.home_status = css_class(Gtk.Label(xalign=0, wrap=True, max_width_chars=60, margin_top=STYLE["s6"]), "home-status")
            for w in (home_action, customize, self.progress3, self.home_status):
                hero.append(w)
            self.home.add_overlay(hero)
            self.top.add_named(self.home, "home")
            self.top.add_named(app_view, "app")

            # Start: what a start does (status, Play / Stop, start options) and Misc.
            start_action, start_play = action_stack()
            self.progress = Gtk.ProgressBar(visible=False, hexpand=True)
            self.status = css_class(Gtk.Label(label="Ready. Settings apply on the next start; shaders are made once and kept.",
                                              wrap=True, justify=Gtk.Justification.CENTER), "dim-label")
            self.status.bind_property("label", self.home_status, "label", GObject.BindingFlags.SYNC_CREATE)
            self.preload_first = Adw.SwitchRow(title="Make every shader before the game starts", subtitle="About 20 minutes, once")
            self.skip_intro = Adw.SwitchRow(title="Skip the intro movies", subtitle="Movies during play still run")
            preload_row = Adw.ActionRow(title="Preload only", subtitle="Make the shaders now, without starting the game")
            self.preload_btn = small("Preload", handler=self.on_preload)
            preload_row.add_suffix(self.preload_btn)
            self.cache_label = info_row("Shader cache")
            self.cache_label.set_subtitle("…")
            self.layout_row = Adw.ComboRow(title="Layout", subtitle="Where the pages are listed; used from the next opening",
                                           model=Gtk.StringList.new([label for _, label in LAYOUTS]))
            self.layout_row.set_selected(next((i for i, (v, _) in enumerate(LAYOUTS) if v == self.cfg.get("layout")), 0))
            self.run_btns = [self.play_btn, start_play, self.preload_btn]
            play = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=STYLE["s24"])
            for w in (start_action, self.progress, self.status,
                      group("Start", "", self.preload_first, self.skip_intro, preload_row, self.cache_label),
                      group("Misc", "", self.layout_row)):
                play.append(w)
            clamp = Adw.Clamp(maximum_size=900, child=play, margin_top=STYLE["s24"], margin_bottom=STYLE["s24"],
                              margin_start=STYLE["s12"], margin_end=STYLE["s12"])
            self.stack.add_titled_with_icon(Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER),
                                            "start", "Start", "media-playback-start-symbolic")

            # Graphics: Optimised Settings first, then the F1 menu's rows, then extra switches.
            self.hw = detect_hardware()
            self.hw_label = Adw.ActionRow(title="Optimised Settings", subtitle="This machine: " + describe_hardware(self.hw), use_markup=False)
            self.hw_label.add_suffix(small("Apply", "suggested-action", handler=self.on_optimised))
            self.drops = {}
            rows = []
            for label, key, choices in ROWS:
                drop = Adw.ComboRow(title=label, model=Gtk.StringList.new([c[1] for c in choices]))
                drop.connect("notify::selected", self.on_row, key)
                rows.append(drop)
                self.drops[key] = drop
            self.streamline = dlss_ready(self.cfg)
            note = "Texture and foliage detail are fixed by the console profile in this build (no separate setting)."
            if not self.streamline:
                self.drops["VICTORY_MENU_DLSS"].set_sensitive(False)
                note += "\nDLSS: needs the Streamline SDK beside victory.exe and Proton 11.0's nvapi (Steam) here (stays off)."
            else:
                note += "\nDLSS: use it with Series S (render size picks the mode). Series X with DLSS is slow (3-9 fps) and lost the device once in 7 runs here (textures corrupted before 2026-12-03)."
            note_label = css_class(Gtk.Label(label=note, xalign=0, wrap=True, margin_top=STYLE["s12"]), "caption", "dim-label")
            self.extra = css_class(Gtk.TextView(monospace=True, wrap_mode=Gtk.WrapMode.CHAR), "log-view")
            extra_box = css_class(Gtk.ScrolledWindow(child=self.extra, min_content_height=88), "card")
            self.stack.add_titled_with_icon(prefs_page(
                group("Recommended", "Picks settings from this machine's processor, graphics card, memory and power.", self.hw_label),
                group("Graphics", "The game's F1 menu changes these too.", *rows, note_label),
                group("Extra --set switches", "VAR=value, one per line.", extra_box)),
                "graphics", "Graphics", "preferences-desktop-display-symbolic")

            # Shaders: what the cache holds, and what can be done with it.
            self.cache_where, self.cache_size, self.cache_when, self.cache_last = (
                info_row(n) for n in ("Folder", "Holds", "Last written", "Last preload here"))
            open_btn = css_class(Gtk.Button(icon_name="folder-open-symbolic", tooltip_text="Open folder", valign=Gtk.Align.CENTER), "flat")
            open_btn.connect("clicked", self.on_open_cache)
            self.cache_where.add_suffix(open_btn)
            self.progress2 = Gtk.ProgressBar(visible=False, hexpand=True)
            self.progress_text2 = css_class(Gtk.Label(label="", xalign=0, wrap=True), "dim-label")
            self.preload_all = pill("Preload All Shaders", "suggested-action", handler=self.on_preload)
            self.clear_btn = pill("Clear Shader Cache", "destructive-action", handler=self.on_clear)
            self.run_btns += [self.preload_all, self.clear_btn]
            sbuttons = Gtk.Box(spacing=STYLE["s12"], margin_top=STYLE["s12"])
            sbuttons.append(self.preload_all)
            sbuttons.append(self.clear_btn)
            pbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=STYLE["s12"])
            for w in (self.progress2, self.progress_text2, sbuttons):
                pbox.append(w)
            self.stack.add_titled_with_icon(prefs_page(
                group("Shader cache", "", self.cache_where, self.cache_size, self.cache_when, self.cache_last),
                group("Preload", "Preload makes every shader and pipeline once, so the game does not stop to build them (about 20 "
                      "minutes; stopping keeps what is done). Clearing deletes the shaders and pipelines only; saves, settings and "
                      "the translated title stay.", pbox)),
                "shaders", "Shaders", "drive-harddisk-symbolic")

            # Paths
            self.entries = {}
            prow = []
            for key, label, _ in PATHS:
                entry = Adw.EntryRow(title=label, use_markup=False)
                prow.append(entry)
                self.entries[key] = entry
            self.stack.add_titled_with_icon(prefs_page(group("Where things are", "Save keeps them.", *prow)),
                                            "paths", "Paths", "folder-symbolic")

            # Log
            self.log = css_class(Gtk.TextView(editable=False, monospace=True, cursor_visible=False), "log-view")
            log_scroll = css_class(Gtk.ScrolledWindow(child=self.log, vexpand=True), "card")
            log_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=STYLE["s12"], margin_top=STYLE["s24"],
                              margin_bottom=STYLE["s24"], margin_start=STYLE["s24"], margin_end=STYLE["s24"])
            log_box.append(css_class(Gtk.Label(label="Output of the running game", xalign=0), "heading"))
            log_box.append(log_scroll)
            self.stack.add_titled_with_icon(log_box, "log", "Log", "utilities-terminal-symbolic")

            self.lines = []
            self.apply(self.cfg)
            if self.sidebar:
                for name in ("start", "graphics", "shaders", "paths", "log"):
                    pg = self.stack.get_page(self.stack.get_child_by_name(name))
                    box = Gtk.Box(spacing=STYLE["s12"], margin_top=STYLE["s6"], margin_bottom=STYLE["s6"])
                    box.append(Gtk.Image(icon_name=pg.get_icon_name()))
                    box.append(Gtk.Label(label=pg.get_title(), xalign=0))
                    row = Gtk.ListBoxRow(child=box)
                    row.page = name
                    self.sidebar.append(row)
            self.stack.set_visible_child_name("start")
            self.on_page()
            self.top.set_visible_child_name("home")
            # The opening: the scene fades up from black, then the window's own border and shadow (held back by
            # .opening) fade in, then the name and buttons rise.
            self.add_css_class("opening")
            def opening():
                self.home.add_css_class("shown")
                GLib.timeout_add(STYLE["d_frame"], lambda: self.remove_css_class("opening"))
                return False
            self.connect("map", lambda *_: GLib.timeout_add(60, opening))
            self.refresh_cache()
            if prefix_server_running(self.cfg["prefix"]):  # a game started before this window opened can still be stopped
                self.show_running(True)
                self.set_state("running", "Running")
            self.play_btn.grab_focus()

        def on_page(self):
            """Keeps the sidebar's selection and the header's title on the page shown (Customize jumps to Graphics)."""
            name = self.stack.get_visible_child_name()
            if not self.sidebar:
                return
            self.page_title.set_title(self.stack.get_page(self.stack.get_visible_child()).get_title())
            row = next((r for r in self.sidebar if getattr(r, "page", None) == name), None)
            if row and self.sidebar.get_selected_row() is not row:
                self.sidebar.select_row(row)

        def open_app(self, page):
            self.stack.set_visible_child_name(page)
            self.top.set_visible_child_name("app")

        def show_running(self, running):
            for s in self.actions:
                s.set_visible_child_name("stop" if running else "play")

        def toast(self, text):
            self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text), timeout=3))

        def refresh_cache(self):
            """Reads the cache folder off the main thread (it is a few GB in many files), then shows it."""
            cache = self.cfg["cache_dir"]
            self.cache_where.set_subtitle(cache)
            def work():
                GLib.idle_add(self.show_cache, cache_report(cache))
            threading.Thread(target=work, daemon=True).start()

        def show_cache(self, rep):
            self.cache_total = rep["total"]
            cache_text = "Empty" if not rep["total"] else f"{rep['total'] / 1e9:.1f} GB"
            if not shaders_ready(self.cfg):
                cache_text += " — shaders must compile before Play"
            self.cache_label.set_subtitle(cache_text)
            parts = [f"{n} {sz / 1e9:.1f} GB" for n, sz in sorted(rep["sizes"].items(), key=lambda kv: -kv[1]) if sz >= 5e6]
            self.cache_size.set_subtitle(f"{rep['total'] / 1e9:.1f} GB  ({', '.join(parts)})" if parts else "Nothing yet")
            self.cache_when.set_subtitle(time.strftime("%b %d, %H:%M", time.localtime(rep["newest"])) if rep["newest"] else "—")
            last = self.cfg.get("last_preload")
            self.cache_last.set_subtitle(
                f"{time.strftime('%b %d, %H:%M', time.localtime(last['at']))} · {last['version']} · {last['minutes']} min"
                if last else "None from this launcher yet")
            return False

        def on_open_cache(self, _b):
            subprocess.Popen(["xdg-open", self.cfg["cache_dir"]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

        def on_clear(self, _b):
            heading = "Clear the shader cache?"
            body = (f"This deletes the translated shaders and pipelines ({getattr(self, 'cache_total', 0) / 1e9:.1f} GB held now). "
                    "The next start makes them again, about 20 minutes with a preload. Saves, settings and the translated title are kept.")
            if hasattr(Adw, "AlertDialog"):  # libadwaita 1.5+
                dialog = Adw.AlertDialog(heading=heading, body=body)
                dialog.add_response("cancel", "Cancel")
                dialog.add_response("clear", "Clear Shader Cache")
                dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)
                dialog.set_default_response("cancel")
                dialog.set_close_response("cancel")
                dialog.connect("response", lambda _d, r: r == "clear" and self.do_clear())
                dialog.present(self)
            else:
                dialog = Adw.MessageDialog(transient_for=self, heading=heading, body=body)
                dialog.add_response("cancel", "Cancel")
                dialog.add_response("clear", "Clear Shader Cache")
                dialog.set_response_appearance("clear", Adw.ResponseAppearance.DESTRUCTIVE)
                dialog.set_default_response("cancel")
                dialog.set_close_response("cancel")
                dialog.connect("response", lambda _d, r: r == "clear" and self.do_clear())
                dialog.present()

        def do_clear(self):
            self.status.set_label("Clearing the shader cache…")
            self.progress_text2.set_label("Clearing the shader cache…")
            cfg = dict(self.collect())
            def work():
                ok, text = clear_cache(cfg)
                GLib.idle_add(self.after_clear, ok, text)
            threading.Thread(target=work, daemon=True).start()

        def after_clear(self, ok, text):
            self.status.set_label(text)
            self.progress_text2.set_label(text)
            self.toast(text)
            self.refresh_cache()
            return False

        def record_preload(self, minutes):
            self.cfg["last_preload"] = {"at": time.time(), "version": version(), "minutes": round(minutes, 1)}
            save_config(self.cfg)

        def show_progress(self, fraction, text):
            """A real bar and its words on the Play page and the Shaders page; `fraction` None: busy, no count yet."""
            for bar in (self.progress, self.progress2, self.progress3):
                bar.set_visible(True)
            for label in (self.status, self.progress_text2):
                label.set_label(text)
            if fraction is None:
                if not self.pulse_id:
                    self.pulse_id = GLib.timeout_add(120, lambda: [b.pulse() for b in (self.progress, self.progress2, self.progress3)] and True)
            else:
                self.stop_pulse(hide=False)
                for bar in (self.progress, self.progress2, self.progress3):
                    bar.set_fraction(fraction)

        # --- state shown to the player -------------------------------------------------
        def set_state(self, name: str, text: str):
            for dot in self.dots:
                for c in ("ready", "running", "preloading", "bad"):
                    dot.remove_css_class(c)
                dot.add_css_class(name)
            for label in self.state_labels:
                label.set_label(text)

        def stop_pulse(self, hide=True):
            if self.pulse_id:
                GLib.source_remove(self.pulse_id)
                self.pulse_id = 0
            if hide:
                for bar in (self.progress, self.progress2, self.progress3):
                    bar.set_visible(False)

        def update_background(self):
            path = str(self.cfg.get("background", "")).strip()
            if path and Path(path).is_file():
                self.picture.set_filename(path)
                self.picture.set_visible(True)
            else:
                self.picture.set_visible(False)

        def refresh_summary(self):
            self.summary.set_label(preset_summary(self.collect()))

        # --- settings <-> widgets -------------------------------------------------------
        def apply(self, cfg):
            self.applying = True
            for _, key, choices in ROWS:
                values = [c[0] for c in choices]
                value = cfg.get(key, values[0])
                self.drops[key].set_selected(values.index(value) if value in values else 0)
            for key, entry in self.entries.items():
                entry.set_text(str(cfg.get(key, "")))
            self.extra.get_buffer().set_text(cfg.get("extra_sets", ""))
            self.preload_first.set_active(bool(cfg.get("preload_first", False)))
            self.skip_intro.set_active(bool(cfg.get("skip_intro", False)))
            self.applying = False
            self.refresh_summary()
            self.update_background()

        def collect(self):
            for _, key, choices in ROWS:
                self.cfg[key] = choices[self.drops[key].get_selected()][0]
            for key, entry in self.entries.items():
                self.cfg[key] = entry.get_text().strip()
            buf = self.extra.get_buffer()
            self.cfg["extra_sets"] = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
            self.cfg["preload_first"] = self.preload_first.get_active()
            self.cfg["skip_intro"] = self.skip_intro.get_active()
            self.cfg["layout"] = LAYOUTS[self.layout_row.get_selected()][0]
            return self.cfg

        def on_row(self, drop, _pspec, key):
            if self.applying:
                return
            cfg = self.collect()
            if key == "VICTORY_MENU_PRESET":
                preset = cfg[key]
                if preset in PRESETS:
                    cfg.update(dict(zip(PRESET_ROWS, PRESETS[preset])))
                    if not self.streamline:
                        cfg["VICTORY_MENU_DLSS"] = "off"
                    self.apply(cfg)
            elif cfg["VICTORY_MENU_PRESET"] != "custom":
                cfg["VICTORY_MENU_PRESET"] = "custom"
                self.apply(cfg)
            self.refresh_summary()

        def on_optimised(self, _b):
            self.hw = detect_hardware()  # again: the charger may have been plugged in or out since the window opened
            cfg = self.collect()
            settings, why = optimised_settings(self.hw, self.streamline)
            cfg.update(settings)
            self.apply(cfg)
            self.hw_label.set_subtitle("\n".join(["This machine: " + describe_hardware(self.hw)] + why))
            self.status.set_label("Optimised Settings selected for this machine (Save or Play to keep them).")
            self.toast("Optimised Settings selected. Save or Play to keep them.")

        def on_save(self, _b):
            save_config(self.collect())
            path = write_settings(self.cfg)
            self.update_background()
            self.status.set_label(f"Saved. Settings file: {path}")
            self.toast("Saved")

        # --- running ---------------------------------------------------------------------
        def on_launch(self, _b):
            cfg = self.collect()
            self.start("preload-play" if cfg.get("preload_first") or not shaders_ready(cfg) else "play")

        def on_preload(self, _b):
            self.start("preload")

        def start(self, mode):
            cfg = self.collect()
            save_config(cfg)
            why = preflight(cfg)
            if why:
                self.status.set_label(f"Not started: {why}")
                self.set_state("bad", "Not started")
                return
            cmd, env = prepare(cfg, mode)
            for b in self.run_btns:
                b.set_sensitive(False)
            if mode == "play":
                self.status.set_label("Starting… (first frames after ~30-45 s)")
                self.set_state("running", "Starting")
            else:
                self.set_state("preloading", "Preloading")
                self.show_progress(None, "Starting the preload… (Stop keeps what is done)")
            self.mode, self.began = mode, time.monotonic()
            self.show_running(True)
            self.proc = start_and_watch(cmd, env, lambda l: GLib.idle_add(self.on_line, l),
                                        lambda c: GLib.idle_add(self.on_exit, c))

        def on_line(self, line):
            self.lines.append(line.rstrip("\n"))
            del self.lines[:-2000]
            self.log.get_buffer().set_text("\n".join(self.lines[-300:]))
            if self.mode in ("preload", "preload-play"):
                got = parse_progress(line)
                if got:
                    self.show_progress(got[1], progress_text(*got))
                done = DONE_LINE.search(line)
                if done:
                    self.record_preload(float(done.group(1)))
                    self.recorded = True
            if "fps," in line:
                self.status.set_label(line.split("victory_gpu::host: ")[-1][:160])
                self.stop_pulse()
                self.set_state("running", "Running")
            return False

        def on_exit(self, code):
            self.proc = None
            self.stop_pulse()
            if self.mode == "preload" and code == 0 and not self.recorded:
                self.record_preload((time.monotonic() - self.began) / 60)
            self.mode, self.recorded = None, False
            self.show_running(False)
            for b in self.run_btns:
                b.set_sensitive(True)
            self.status.set_label(f"Ended (exit {code}).")
            self.progress_text2.set_label("")
            self.refresh_cache()
            self.set_state("ready" if code == 0 else "bad", "Ready" if code == 0 else f"Ended (exit {code})")
            return False

        def on_stop(self, _b):
            if self.proc:
                stop_group(self.proc)
            subprocess.run([self.cfg["wineserver"], "-k"], env={**os.environ, "WINEPREFIX": self.cfg["prefix"]},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.status.set_label("Stopped.")
            if not self.proc:  # nothing of ours to wait for (a game started elsewhere): back to Play now
                self.show_running(False)
                self.set_state("ready", "Ready")

    app = Adw.Application(application_id="dev.protonida.NextLauncher")
    app.connect("activate", lambda a: Window(a).present())
    app.run([sys.argv[0]])


def check_style() -> int:
    """`--check-style`: fails if the stylesheet has a number or colour that STYLE does not hold, so the look cannot drift."""
    css = build_css()
    known = {str(v) for v in STYLE.values() if isinstance(v, (int, float))}
    bad = [m for m in re.findall(r"(?<![\w.#])(\d+(?:\.\d+)?)px", css) if m not in known]
    colours = {v.lower() for v in STYLE.values() if isinstance(v, str)}
    bad += [m for m in re.findall(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)", css) if m.lower() not in colours]
    for b in bad:
        print(f"style value not in STYLE: {b}")
    print("style ok" if not bad else f"{len(bad)} stray value(s)")
    return 1 if bad else 0


def main() -> None:
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    if "--check-style" in sys.argv:
        sys.exit(check_style())
    if "--write-settings-only" in sys.argv:
        print(write_settings(load_config()))
        return
    run_gui()


if __name__ == "__main__":
    main()
