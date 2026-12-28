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

**A solo character has defeated Innoruuk and reached the ending with cheats disabled.** The run used
scripted controller input, a level 2 memory card from the opening quest and temporary checkpoints for
retries across all five acts. Replaying from the killing blow produced an identical ending checkpoint.
In a separate Act V test, saving in the Plane of Air, restarting, overwriting the slot and restarting
again preserved the character, story progress and unlocked gates.

The [scripted gameplay checks](#gameplay-checks) also completed all 146 steps in one headless process
with Invulnerable and One-hit kill enabled. An uninterrupted run with cheats disabled, hands-on play
and listening checks remain open.

With cheats off, a solo character took damage, died, respawned and completed the first quest across two
memory-card saves and restarts. Parties of two, three and four local players also completed the quest.
Every character gained XP, reached level 2 and received the next quest in Greater Faydark.

Separate tests loaded all 63 warp destinations with a live player and 3D draws, exercised one quest sequence in each
later act and checked independent movement with two to four virtual controllers in Kelethin.

Everything runs native, with no emulated GS, VU or IOP hardware and nothing read from GS, GIF or VIF packets.

| Layer | State |
|---|---|
| Disc extraction, both layers | ✅ |
| EE code recompiled | ✅ |
| Start-up, memory card, multitap, the front-end, into a hub level | ✅ |
| VU0 programs as native C++ | ✅ All 1,536 sampled bone matrices matched PCSX2 in both floating-point and fixed-point form. |
| The disc's sound modules as native code over native libsd | 🔧 The mixer starts around 18 seconds into the Kelethin route. A 222-second stereo capture measured -20 to -30 dBFS without clipping. The libsd mode and parameter calls (32 and 33) matched PCSX2 for modes 3, 7 and 8. BozoEngine 0.7.63 corrects which reverb modes retain delay and feedback for export 23. Listening checks remain open. |
| A window held to real time | 🔧 runs at 60 frames a second, into the hub level Kelethin |
| Frame loop on the PC clock, no vblank pacing | 🔧 frames held to the PC clock; the game's vblank waits are still there |
| Textures: native decoder reading the disc image's `.TEX` files at run time | 🔧 all 650,820 decode; drawn on the level's geometry |
| 3D: native meshes | 🔧 level geometry lit by the level's point lights (torch pools on the floors), scenery models and lit, skinned characters with their equipment and particle sprites (torch fire, embers, glows) draw with the game's camera, spark lines and web strands, heat haze, glow halos, spell glows (healing shafts, the recall column) and weapon trails included, character shadows and environment-mapped surfaces, water tiles and floor decals (blood pools, splats, scorch marks) |
| 2D, menus and HUD | 🔧 the game's sprite and font calls drawn natively, menus, dialogs, slider and highlight boxes, cinematic letterbox bars and screen fades show, and the automap (full screen and corner), with its fog of war, markers and icons |
| Cutscenes and movies | 🔧 The game renders campaign cutscenes in real time. The ending played with stereo audio in a capture. The separate online-mode promo remains untested. |
| Window | 🔧 OpenGL kept the simulation near 60 frames/s at one checkpoint in each act. Tests also recorded occasional long frames and audio underruns, particularly under CPU load. Frame pacing on a physical display still needs testing. |
| Widescreen | 🔧 The Video tab's Widescreen option shows more of the world at 16:9 and keeps the HUD centred at 4:3 (`CON_WIDESCREEN=1` headless). Checked at [one checkpoint in each act](docs/RELEASE_CHECKLIST.md#five-act-window-check) and across save-state loads. |
| Windows build | 🔧 Windows CI compiles the game sources against a stand-in for the code generated from the disc. Under Wine, the packaged Windows kit built `norrath.exe` offline from the USA disc and the launcher started it. The llvm-mingw cross-build also reached Kelethin under Wine with the same headless memory image as Linux. A native Windows playthrough is still pending. |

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

- Linux (developed on Arch). Windows is the goal: its build runs under Wine, and has not been tried on Windows itself yet.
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

For the window, configure with `-DCON_WINDOW=ON` and build `norrath` on Windows or `con` on Linux. It takes `--iso`, or `disc.iso` beside the ELF.

The run prints what the game logs and why it stopped. Without input it stays in the start-up screens; `--pad-script`
takes a frame-keyed script (`frame:BUTTON/frames`, with upper-case button names, such as `300:START/8`).

`scripts/con_build.py` does all of it in one go from the disc image: it checks the disc, copies the IOP modules,
generates and compiles the code and stages the game (`con`, `norrath.exe` on Windows) with the ELF and `disc.iso`
in a game folder:

```bash
python3 scripts/con_build.py --disc "/path/to/Champions of Norrath (USA).iso" --out build/release --no-kit
```

The CoN Launcher (`launcher/`, SDL3 and Dear ImGui) drives that script from a window: it checks the disc, shows the
build's progress, starts the game and edits its settings. It is meant for the release packages that
`scripts/make_build_kit.py` and `scripts/make_release.py` put together; no release has been published yet
(`docs/RELEASE_CHECKLIST.md`, `CHANGELOG.md`).

## Save states

In the window, F5 saves, F7 loads and F6 picks the slot (BozoEngine's save states). The runners take
`--save-state file --save-state-at n` and `--load-state file [--load-state-at n]`; a state loads only into the same build.
`con-headless --dump-ram file@frame` writes the EE RAM at a frame end: a state saved at frame 9500 of the Kelethin route
and loaded in a new process, or in the middle of a run, gives the same RAM at frame 10500 as the run that never stopped.
Loading a state keeps your current widescreen setting. If the aspect changed, the game recalculates the camera's
clipping planes from the saved field of view.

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

## Driving a run from a script

`con-headless --drive` steps the game on commands read from its standard input, one a line, and answers each with a
line starting with `@ ` on its standard output. It is how the test routes play the game.

| Command | Answer | What it does |
|---|---|---|
| `pad PLAYER BUTTONS LX LY RX RY` | `ok` | Holds a pad state: button bits in hexadecimal, sticks 0 to 255 (128 is the centre) |
| `run N` | `frame F` | Runs N game frames |
| `r ADDRESS LENGTH` | hexadecimal bytes | Reads the EE RAM (hexadecimal address and length) |
| `w ADDRESS BYTES` | `ok` | Writes hexadecimal bytes to the EE RAM |
| `save PATH`, `load PATH` | `state ok ...` | A save state, taken or loaded at the next frame end |
| `stat` | `frame F batches3d N batches2d M loop NAME` | The frame and what the renderer last drew |
| `dump PATH` | `ok` | Writes the whole EE RAM (32 MB) to a file |
| `call ADDRESS [ARGUMENT]...` | `result V0 F0` | Calls one of the game's functions at the next frame end: hexadecimal integers, `fNUMBER` floats, `@BYTES` structures passed by address |
| `quit` | `bye` | Ends the run |

Separate function addresses and their arguments with `;` to run multiple calls at the same frame end.
The reply contains one pair of results per call in order, with `none 0` for an unknown address. The Python client
in `tools/drive/con_drive.py` provides `Game.calls` for a batch and `Game.call` for one function.

### Gameplay checks

The Python routes use the headless build, the US disc, and `readelf` on PATH. The bot reads the live game state,
queries the game's route and floor functions, and sends controller input. Keep checkpoints and RAM dumps local.
Use a fresh directory per build and run Python with assertions enabled.

```sh
export CON_DRIVE_EXE=build/bozo/con-headless CON_DRIVE_ELF=game/SLUS_205.65 CON_DRIVE_ISO=game/disc.iso
python3 tools/drive/routes/act1.py build/act1
python3 tools/drive/routes/act1.py build/act1 --from 20 --to 22 --survey
```

Act I starts a new character at step 0 and checks for control in Gnomehub with Act II active at step 32. It uses
Invulnerable and One-hit kill. Each completed step saves a checkpoint. The range is inclusive and `--from N`
loads the checkpoint for step N-1. Generated layouts and nearby loot can change a run. If a step fails, the route
saves `failed.state` and reports the frame and position. Use `--survey` to print the quests, exits, triggers and
characters at the end of a successful run.

`act2.py` to `act5.py` take the same options. Step 0 of each loads the last checkpoint of the act before it, which has
to be in the same directory. `campaign.py` runs all 146 steps in one process with the same cheats. It numbers
steps from 0 to 145 across the five acts and uses its own `campaign_` checkpoints. Allow about 5.2 GiB for these
files. The bot retries a stalled step up to twice from its current position. Only an explicit restart with
`--from` loads a campaign checkpoint. The final step checks both the ending flag (`sawFinal2`) and the end
of the campaign (`whichAct == -2`) after leaving the last battle.

```sh
python3 tools/drive/routes/campaign.py build/campaign
```

Pass `--no-cheats` to an act or campaign run to disable all seven cheat settings, including those inherited from
the environment. This mode keeps its checkpoints and logs under `normal/` in the chosen directory. Use the same
flag when resuming. Normal combat can kill the character and roll back quest progress. The bot does not guarantee
a complete playthrough in this mode.

For normal combat, card saves and local co-op, give each run a new directory. The script disables the cheat
switches, starts at the title screen and refuses an existing output directory.

```sh
python3 tools/drive/routes/playcheck.py build/solo
python3 tools/drive/routes/playcheck.py build/party2 --players 2
python3 tools/drive/routes/playcheck.py build/party3 --players 3
python3 tools/drive/routes/playcheck.py build/party4 --players 4
```

Solo play checks damage, death and respawn with an active quest. It saves at a save point, copies the card
folder to another profile and launches the game again. After loading through the title menu it finishes the
quest, overwrites the slot and loads it in a third process. Both loads compare the character name, level, XP,
gold, maximum health, area, quest log and story flags. The game then enters Greater Faydark and takes the next
quest. This exercises the port's folder cards. Keep your own saves separate.

The co-op runs steer each follower around bends using the leader's recent positions. They check the first
quest, XP and the next quest on every character. These checks use virtual controllers.

Run the independent movement, warp and quest checks separately.

```sh
python3 tools/drive/routes/coop.py build/coop --players 4
python3 tools/drive/routes/levels.py build/act1/act1_00_new_game.state build/levels --save
python3 tools/drive/routes/quests.py build/levels
```

- `coop.py` boots with two, three or four virtual pads. It creates a party and checks that moving each stick moves
  only the corresponding character in Kelethin.
- `levels.py` starts each warp destination independently from the Kelethin checkpoint. It checks the destination,
  live player and 3D draw count after loading. `--save` keeps an arrival checkpoint for each level.
- `quests.py` uses four of those checkpoints for separate checks in Acts II to V. It accepts a quest in Gnomehub,
  leaves the island caves for the beach, takes Gol's quest, then breaks the five seals and returns to the Plane of Air.
  These checks use the same cheats as Act I and take a few minutes. `campaign.py` is the check of continuous progress.

For a shorter run, pass `--levels gnomehub islcaves_rondo elfhub hate3` to `levels.py` or select a subset with
`--levels` on both commands.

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
| `recomplauncher.json` | The launcher manifest: disc check, start command, saves and settings |
| `cmake/bozo_engine.json` | The BozoEngine release the build downloads into `BozoEngine/` |
| `CMakeLists.txt`, `cmake/bozo.cmake` | Generate the game's code and link it with `runtime/` |
| `bozo/` | The runners (`con_headless.cpp`, `con_window.cpp`) and the texture check (`con_tex_check.cpp`) |
| `recomp/` | Functions left as stubs for the overrides (`con_stubs.txt`) |
| `runtime/` | The game's overrides, native graphics list, VU0 programs, sound wiring, texture decoder, native 2D and world drawing |
| `tests/` | Disc-free tests for texture decoding, water simulation, VU0 bone matrix rounding, gameplay tooling and release tools |
| `tools/` | Override list and IOP module image generators, the stand-in for the generated code in a build without the disc (`con_functions_stub.py`), the Python texture decoder (`con_tex.py`), the drive client, game-state reader, bot and gameplay routes (`drive/`) |
| `launcher/` | The CoN Launcher: disc check, build progress, Play and settings |
| `scripts/` | Disc extraction, the remote build, `con_build.py`, the build kit, the release packages and their updates |
| `game/`, `build/` | Created by the steps above, ignored by git: disc files, generated C++, builds |

Everything derived from the game (disc files, generated code, builds, logs) stays outside this repository.
Never commit or redistribute it.

## Credits

- **The Bozos**: boubou666 and Arzaroth ([RecompWatcher](https://thebozos.github.io/RecompWatcher/) shows our projects).
- [BozoEngine](https://github.com/TheBozos/BozoEngine), The Bozos' MIT recompiler and native runtime, this port's engine.
- [PS2Recomp](https://github.com/ran-j/PS2Recomp) by ran-j and contributors (GPL-3.0), on which the port's first bring-up was built.
- The [Return to Arms research](https://github.com/Open-Champions/champions-return-to-arms-re) (MIT) for the engine's file formats.
- *Champions of Norrath* © Sony Online Entertainment, developed by Snowblind Studios. This is an unofficial fan project, not affiliated with or endorsed by them.
