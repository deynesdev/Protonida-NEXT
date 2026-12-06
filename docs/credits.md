# Credits

Protonida-NEXT is the **Linux, Wine and NVIDIA** layer on a large body of other people's work. What is ours: the Linux run recipe and its install path, the patched `wineserver` and its build script, the DLSS-under-Wine setup, the launcher (`scripts/protonida-launcher.py`), the Wine-specific benchmarking and the settings sweep, the Optimised Settings preset, and the documentation of what helps and what does not. Everything else below is the work of the people named; the history of the tree is kept so each change stays attributed to its author.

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
- **xiaohu-fork** (`GPL-3.0-or-later`): `land_clash` / `VICTORY_LAND_TITLE_WINS` clash detection and title-wins landing/relay merge, `VICTORY_VT_WRITE_WAIT` virtual-texture writer PSO wait, and `VICTORY_WINDOWS_UNPOOLED` window buffer isolation.
- **larp-fork** (`GPL-3.0-or-later`): `VICTORY_CONST_ALIGN_256` 256-byte constant buffer upload alignment patches in `victory-game` / `victory`, and `VICTORY_TEXTURE_DROP` streamed mip-band hook (`tex_stream_band_from_thresholds`) in `victory-loader` / `victory-game` / `victory`.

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

What this tree carries from earlier forks, in detail: [docs/findings.md](findings.md#what-victory-sandbar-carries-from-earlier-victory-forks). The upstream README is kept as [docs/README-sandbar-upstream.md](README-sandbar-upstream.md).
