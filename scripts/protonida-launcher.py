#!/usr/bin/python3
"""Protonida-NEXT launcher (Linux/Wine, NVIDIA).

Starts `victory.exe play` under Wine (own prefix, the
patched wineserver, vkd3d-proton, a memory cap), and writes the game's
own F1 settings file (`victory-settings.txt` in VICTORY_HOME) first, so graphics
can be chosen here or in game with F1.

`--write-settings-only` writes the settings file from the saved config and exits.
"""
from __future__ import annotations

import filecmp
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[1]
BASE = HOME / ".local" / "share" / "protonida-next"
CONFIG = HOME / ".config" / "protonida-next" / "launcher.json"
SETTINGS_NAME = "victory-settings.txt"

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
    ("Light estimate", "VICTORY_AMBIENT", [("0.8", "0.8"), ("1", "1"), ("0.5", "0.5"), ("", "Off")]),
    ("Fog cap", "VICTORY_AMBIENT_AIR", [("1", "1"), ("1.5", "1.5"), ("2", "2"), ("", "None")]),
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
# Measured best on this laptop (docs/settings-sweep-2026-12-02.md): Series S, DLSS performance (960x540 to 1920x1080),
# RT off: 59.8 / 63.7 ms p50 vs 66.4 / 83.8 with DLSS off (720), clean picture. Series X with DLSS corrupted textures on 2026-12-02 (not seen after the 2026-12-03 merge, but 6-8 fps).
# Without DLSS (no Streamline or nvapi) write_settings turns DLSS off and the game falls back to 1280x720.
BEST = {
    "VICTORY_MENU_PRESET": "custom", "VICTORY_MENU_CONSOLE": "series-s", "VICTORY_MENU_S_RES": "540", "VICTORY_MENU_RES": "1080to1440",
    "VICTORY_MENU_DLSS": "performance", "VICTORY_MENU_RT": "off", "VICTORY_AMBIENT": "0.8", "VICTORY_AMBIENT_AIR": "1", "VICTORY_SHADOW_LIFT": "0",
    "VICTORY_PAINTED_EVERY": "", "VICTORY_LEAVE_OUT": "", "VICTORY_VRAM_BUDGET_MB": "", "VICTORY_MENU_FPS": "1000",
    "VICTORY_FPS_LINE": "1", "VICTORY_FULLSCREEN": "",
}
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
]


def cache_is_empty(cfg: dict) -> bool:
    """True when the shader cache holds nothing yet: a first start would build every shader while the game runs."""
    try:
        return not any(Path(cfg["cache_dir"]).iterdir())
    except OSError:
        return True


def default_config() -> dict:
    cfg = {k: v for k, _, v in PATHS}
    cfg.update(BEST)
    cfg["extra_sets"] = ""
    cfg["preload_first"] = cache_is_empty(cfg)
    return cfg


def load_config() -> dict:
    cfg = default_config()
    try:
        cfg.update(json.loads(CONFIG.read_text()))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2))


def wine_path(p: str) -> str:
    return "Z:" + str(p).replace("/", "\\")


def has_streamline(cfg: dict) -> bool:
    roots = [Path(cfg["runtime"]).parent / "nvidia-sdk", Path(cfg["xcl_home"]) / "nvidia-sdk"]
    for root in roots:
        if root.is_dir():
            for dirpath, dirs, files in os.walk(root):
                if "sl.interposer.dll" in files:
                    return True
                if len(Path(dirpath).relative_to(root).parts) >= 4:
                    dirs.clear()
    return False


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
    cmd += ["play", wine_path(cfg["game_exe"]), "--dlss", "off", "--no-framegen-ready", "--set", "VICTORY_SKIP_BINK=1"]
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


def run_gui() -> None:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import GLib, Gtk

    class Window(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title="Protonida-NEXT")
            self.set_default_size(720, 860)
            self.cfg = load_config()
            self.proc = None
            self.applying = False
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            for side in ("top", "bottom", "start", "end"):
                getattr(box, f"set_margin_{side}")(14)
            scroll = Gtk.ScrolledWindow(vexpand=True)
            scroll.set_child(box)
            self.set_child(scroll)

            frame = Gtk.Frame(label="Graphics (the game's F1 menu; F1 in game changes them too)")
            grid = Gtk.Grid(column_spacing=12, row_spacing=8)
            for side in ("top", "bottom", "start", "end"):
                getattr(grid, f"set_margin_{side}")(10)
            frame.set_child(grid)
            box.append(frame)
            self.drops = {}
            for i, (label, key, choices) in enumerate(ROWS):
                drop = Gtk.DropDown.new_from_strings([c[1] for c in choices])
                drop.set_hexpand(True)
                drop.connect("notify::selected", self.on_row, key)
                grid.attach(Gtk.Label(label=label, xalign=0), 0, i, 1, 1)
                grid.attach(drop, 1, i, 1, 1)
                self.drops[key] = drop
            self.streamline = dlss_ready(self.cfg)
            note = "Texture and foliage detail are fixed by the console profile in this build (no separate setting)."
            if not self.streamline:
                self.drops["VICTORY_MENU_DLSS"].set_sensitive(False)
                note += "\nDLSS: needs the Streamline SDK beside victory.exe and Proton 11.0's nvapi (Steam) here (stays off)."
            else:
                note += "\nDLSS: use it with Series S (render size picks the mode). Series X with DLSS is slow (3-9 fps) and lost the device once in 7 runs here (textures corrupted before 2026-12-03)."
            grid.attach(Gtk.Label(label=note, xalign=0, wrap=True), 0, len(ROWS), 2, 1)

            box.append(Gtk.Label(label="Extra --set switches (VAR=value per line)", xalign=0))
            self.extra = Gtk.TextView(monospace=True)
            self.extra.set_size_request(-1, 60)
            box.append(self.extra)

            paths = Gtk.Expander(label="Paths")
            pgrid = Gtk.Grid(column_spacing=12, row_spacing=6)
            self.entries = {}
            for i, (key, label, _) in enumerate(PATHS):
                entry = Gtk.Entry(hexpand=True)
                pgrid.attach(Gtk.Label(label=label, xalign=0), 0, i, 1, 1)
                pgrid.attach(entry, 1, i, 1, 1)
                self.entries[key] = entry
            paths.set_child(pgrid)
            box.append(paths)

            self.preload_first = Gtk.CheckButton(
                label="Make every shader before the game starts (about 20 minutes; do it on a first start and after an update)")
            box.append(self.preload_first)
            buttons = Gtk.Box(spacing=8)
            self.run_btns = []
            for label, handler in (("Best for this laptop", self.on_best), ("Save", self.on_save),
                                   ("Launch", self.on_launch), ("Preload only", self.on_preload), ("Stop", self.on_stop)):
                b = Gtk.Button(label=label)
                b.connect("clicked", handler)
                buttons.append(b)
                if label in ("Launch", "Preload only"):
                    self.run_btns.append(b)
            box.append(buttons)
            self.status = Gtk.Label(label="Ready.", xalign=0, wrap=True)
            box.append(self.status)
            self.log = Gtk.TextView(editable=False, monospace=True, vexpand=True)
            self.log.set_size_request(-1, 220)
            box.append(self.log)
            self.lines = []
            self.apply(self.cfg)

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
            self.applying = False

        def collect(self):
            for _, key, choices in ROWS:
                self.cfg[key] = choices[self.drops[key].get_selected()][0]
            for key, entry in self.entries.items():
                self.cfg[key] = entry.get_text().strip()
            buf = self.extra.get_buffer()
            self.cfg["extra_sets"] = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
            self.cfg["preload_first"] = self.preload_first.get_active()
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

        def on_best(self, _b):
            cfg = self.collect()
            cfg.update(BEST)
            self.apply(cfg)
            self.status.set_label("Best measured settings for this laptop selected (Save or Launch to keep them).")

        def on_save(self, _b):
            save_config(self.collect())
            path = write_settings(self.cfg)
            self.status.set_label(f"Saved. Settings file: {path}")

        def on_launch(self, _b):
            self.start("preload-play" if self.collect().get("preload_first") else "play")

        def on_preload(self, _b):
            self.start("preload")

        def start(self, mode):
            cfg = self.collect()
            save_config(cfg)
            why = preflight(cfg)
            if why:
                self.status.set_label(f"Not started: {why}")
                return
            cmd, env = prepare(cfg, mode)
            for b in self.run_btns:
                b.set_sensitive(False)
            self.status.set_label("Making every shader (about 20 minutes; Stop keeps what is done)…" if mode != "play"
                                  else "Starting… (first frames after ~30-45 s)")
            self.proc = start_and_watch(cmd, env, lambda l: GLib.idle_add(self.on_line, l),
                                        lambda c: GLib.idle_add(self.on_exit, c))

        def on_line(self, line):
            self.lines.append(line.rstrip("\n"))
            del self.lines[:-2000]
            self.log.get_buffer().set_text("\n".join(self.lines[-300:]))
            if "fps," in line:
                self.status.set_label(line.split("victory_gpu::host: ")[-1][:160])
            return False

        def on_exit(self, code):
            self.proc = None
            for b in self.run_btns:
                b.set_sensitive(True)
            self.status.set_label(f"Ended (exit {code}).")
            return False

        def on_stop(self, _b):
            if self.proc:
                stop_group(self.proc)
            subprocess.run([self.cfg["wineserver"], "-k"], env={**os.environ, "WINEPREFIX": self.cfg["prefix"]},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.status.set_label("Stopped.")

    app = Gtk.Application(application_id="dev.protonida.NextLauncher")
    app.connect("activate", lambda a: Window(a).present())
    app.run([sys.argv[0]])


def main() -> None:
    if "--write-settings-only" in sys.argv:
        print(write_settings(load_config()))
        return
    run_gui()


if __name__ == "__main__":
    main()
