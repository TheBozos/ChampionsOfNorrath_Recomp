<img src="docs/branding/norrath_banner.png" alt="Champions of Norrath, native PC port by The Bozos" width="100%">

<div align="center">

# ChampionsOfNorrath_Recomp

**A native Linux and Windows port of *Champions of Norrath: Realms of EverQuest* (NTSC-U, `SLUS-20565`), made by statically recompiling the game's PlayStation 2 code to C++.**<br>
Not an emulator: the game's own MIPS R5900 code, rebuilt as a native program, drawing and playing sound natively.

![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-1b8cff)
![Compiler](https://img.shields.io/badge/compiler-Clang-1b8cff)
![Based on](https://img.shields.io/badge/based%20on-BozoEngine-17a35b)
![Status](https://img.shields.io/badge/status-bring--up-c0392b)

</div>

> [!IMPORTANT]
> No game files are included: no ELF, IRX modules, level archives, or code generated from them.
> You need **your own copy** of the North American release, PS2 ID **`SLUS-20565`**. The port is built against that disc's executable:
>
> | File | SHA-1 |
> |---|---|
> | `SLUS_205.65` | `89fc400cf533d3eacca4264c8c315ad30d9fd735` |

## Status

**Bring-up. It draws the game natively, headless and in a window.** With a scripted pad it goes through the start-up
screens, character creation and the cutscenes into Kelethin and the levels (45 levels warped to and drawn with no
fault). It has not been played by hand yet, and the sound has not been listened to.

Everything runs native, with no emulated GS, VU or IOP hardware and nothing read from GS, GIF or VIF packets.

| Layer | State |
|---|---|
| Disc extraction, both layers | ✅ |
| EE code recompiled | ✅ |
| Start-up, memory card, multitap, the front-end, into a hub level | ✅ |
| VU0 programs as native C++ | ✅ (no reference run to compare against) |
| The disc's sound modules as native code over native libsd | 🔧 the mixer makes sound from about 18 s in a run; a 222 s capture of the Kelethin route measures -20 to -30 dBFS, no clipping, real stereo and a full spectrum; nobody has listened to it yet |
| A window held to real time | 🔧 runs at 60 frames a second, into the hub level Kelethin |
| Frame loop on the PC clock, no vblank pacing | 🔧 frames held to the PC clock; the game's vblank waits are still there |
| Textures: native decoder reading the disc image's `.TEX` files at run time | 🔧 all 650,820 decode; drawn on the level's geometry |
| 3D: native meshes | 🔧 level geometry lit by the level's point lights (torch pools on the floors), scenery models and lit, skinned characters with their equipment and particle sprites (torch fire, embers, glows) draw with the game's camera, spark lines and web strands, heat haze, glow halos, spell glows (healing shafts, the recall column) and weapon trails included, character shadows and environment-mapped surfaces, water tiles and floor decals (blood pools, splats, scorch marks) |
| 2D, menus and HUD | 🔧 the game's sprite and font calls drawn natively, menus, dialogs, slider and highlight boxes, cinematic letterbox bars and screen fades show, and the automap (full screen and corner), with its fog of war, markers and icons |
| Movies | ✅ none needed: the game's cutscenes run in its engine, and its only movie is an online-mode promo |
| Window | 🔧 runs on a desktop GPU (OpenGL) at 60 game frames a second through character creation, cutscenes and Kelethin; not played by hand yet |
| Widescreen | 🔧 the Video tab's Widescreen (16:9) widens the game's frustum and draws the 3D across the picture, the HUD kept 4:3 in the middle (`CON_WIDESCREEN=1` headless); checked on software renders of a Kelethin frame, not yet in a window |
| Windows build | 🔧 CI builds the engine and CoN's tests on Windows (MSYS2 UCRT64); the game itself not built there yet |

✅ works · 🔧 in progress · ⏳ not reached yet

## Goal

A fully playable *Champions of Norrath* as a native executable, single player and local co-op (multitap), from the
opening movie to the end of the campaign, at the original frame rate. Accuracy first; once it is solid, widescreen and
higher internal resolution. Online play is out of scope.

## How it works

```
disc ELF ──► bozo-recomp (the ELF's own symbol table) ──► C++ in the build tree
disc IRX ──► BozoEngine tools/native_irx ─────────────► C++ in the build tree
                                                              │
   BozoEngine: native kernel · native Sony libraries · native libsd ─┼─► con-headless
   runtime/:   CoN's overrides, native VU0 programs, sound wiring ───┘
```

- The ELF keeps its symbol table (about 21,000 symbols), so the functions are named from the start.
- `bozo-recomp` turns the game's code into C++. BozoEngine answers Sony's libraries natively by name.
- Instructions that only reach graphics hardware are listed in `runtime/con_graphics.cpp` and replaced before they
  run; retired graphics registers fault if anything else reaches them.
- SDRDRV, LIBSD and HELLO are translated from your disc at build time and run on BozoEngine's compiled-library host.

The engine is [TheBozos/BozoEngine](https://github.com/TheBozos/BozoEngine), the release `cmake/bozo_engine.json` pins:
the configure step downloads it, checks its SHA-256 and unpacks it into `BozoEngine/`. `-DBOZO_ENGINE_DIR=<checkout>`
builds on a BozoEngine checkout instead. Fixes made for this port that are not specific to the game go there.

## Requirements

- Linux (developed on Arch). Windows is the goal, but not tried yet.
- CMake 3.21+, Ninja, Clang or GCC with C++20, Python 3
- FFmpeg development libraries for BozoEngine's movie decoder (`BOZO_FFMPEG_ROOT` names a folder of them)
- Your own copy of `SLUS-20565` as a disc image

## Build and run

```bash
git clone https://github.com/TheBozos/ChampionsOfNorrath_Recomp.git
cd ChampionsOfNorrath_Recomp
scripts/extract_iso.sh "/path/to/Champions of Norrath (USA).iso"   # disc files, both layers -> game/
cmake -S . -B build/bozo -G Ninja -DCON_ELF="$PWD/game/SLUS_205.65" -DBOZO_BUILD_TOOLS=OFF
cmake --build build/bozo --target con-headless
build/bozo/con-headless --elf game/SLUS_205.65 --iso game/disc.iso --frames 3000 --print
```

For the window, configure with `-DCON_WINDOW=ON` and build the `con` target. It takes `--iso`, or `disc.iso` beside the ELF.

The run prints what the game logs and why it stopped. Without input it stays in the start-up screens; `--pad-script`
takes a frame-keyed script (`frame:BUTTON/frames`, with upper-case button names, such as `300:START/8`).

## Save states

In the window, F5 saves, F7 loads and F6 picks the slot (BozoEngine's save states). The runners take
`--save-state file --save-state-at n` and `--load-state file [--load-state-at n]`; a state loads only into the same build.
`con-headless --dump-ram file@frame` writes the EE RAM at a frame end: a state saved at frame 9500 of the Kelethin route
and loaded in a new process, or in the middle of a run, gives the same RAM at frame 10500 as the run that never stopped.

## Cheats

The window's settings (F2) have a Cheats tab, and both runners read the same switches from the environment at launch.
They are never saved.

| Cheat | Variable | What it does |
|---|---|---|
| Invulnerable | `CON_INVULNERABLE=1` | The game's own god mode (`cheatInvulnerability`): no damage, falls included |
| Debug pause menu | `CON_DEBUG_MENU=1` | The developers' pause menu (Start+L2+R2): level warp, invulnerability |
| One-hit kill | `CON_ONE_HIT_KILL=1` | A monster a player hits dies of it (the monsters' common hurt, `msg_hurt__8Creature`) |
| Infinite mana | `CON_INFINITE_MANA=1` (or `13`: players 1 and 3) | Mana held at its maximum |
| Gold | `CON_GOLD=<n>` | Added to every player once a game is under way |
| Experience | `CON_EXPERIENCE=<n>` | Given to every player through the game's own level-ups |
| Level warp | `CON_WARP=<level>[@frame]` | The game's own level change, to one of the 63 levels of its warp list |

`CON_CHEATS_LOG=1` prints what they change and the first player's level, health, mana and gold when they move.

`scripts/remote_bozo_build.sh` builds on another x86-64 Linux machine over ssh (`REMOTE_HOST`, default `stallman`) and
copies the program back.

## Disc facts

| | |
|---|---|
| Boot ELF | `SLUS_205.65`, entry `0x100008`, with its symbol table; code also in a `.srs` segment at `0x1000000` |
| Video mode | NTSC (`SYSTEM.CNF` `VER = 1.02`) |
| Disc | DVD9: the second layer is a volume of its own, 103 of the 744 files (levels in `BG/DATA`) are only there |
| IOP modules | `MODULES/*.IRX` and `BG/0MOD/*.IRX`: LIBSD, SDRDRV, SNDDRV, PADMAN, MTAPMAN, MCMAN, MCSERV, SIO2MAN, CDVDSTM, and the network and USB stacks |
| IOP image | `BG/0MOD/IOPRP280.IMG` |
| Data | `BG/DATA/*.GOB`, `.TEX`, `.VAT`, `.LMP` (levels), `DATA/`, `DATA2/` (UI, fonts, strings); `NTGUI2.ELF` is the network setup program |

## Repository layout

| Path | Contents |
|---|---|
| `cmake/bozo_engine.json` | The BozoEngine release the build downloads into `BozoEngine/` |
| `CMakeLists.txt`, `cmake/bozo.cmake` | Generate the game's code and link it with `runtime/` |
| `bozo/` | The runners (`con_headless.cpp`, `con_window.cpp`) and the texture check (`con_tex_check.cpp`) |
| `recomp/` | Functions left as stubs for the overrides (`con_stubs.txt`) |
| `runtime/` | The game's overrides, native graphics list, VU0 programs, sound wiring, texture decoder, native 2D and world drawing |
| `tests/` | The texture decoder on synthetic cells, no game data (`con-textures-tests`) |
| `tools/` | Override list and IOP module image generators, the Python texture decoder (`con_tex.py`) |
| `scripts/` | Disc extraction and the remote build |
| `game/`, `build/` | Created by the steps above, ignored by git: disc files, generated C++, builds |

Everything derived from the game (disc files, generated code, builds, logs) stays outside this repository.
Never commit or redistribute it.

## Credits

- **The Bozos**: boubou666 and Arzaroth ([RecompWatcher](https://thebozos.github.io/RecompWatcher/) shows our projects).
- [BozoEngine](https://github.com/TheBozos/BozoEngine), The Bozos' MIT recompiler and native runtime, this port's engine.
- [PS2Recomp](https://github.com/ran-j/PS2Recomp) by ran-j and contributors (GPL-3.0), on which the port's first bring-up was built.
- The [Return to Arms research](https://github.com/Open-Champions/champions-return-to-arms-re) (MIT) for the engine's file formats.
- *Champions of Norrath* © Sony Online Entertainment, developed by Snowblind Studios. This is an unofficial fan project, not affiliated with or endorsed by them.
