# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/). A release's section is the release notes' "What's new" and the launcher's.

## [Unreleased]

### Added

- Build from the European DVDs SLES-52325 (English, French, German) and SLES-52373 (English, Spanish).
  Each uses its own language menu, PAL display settings and quick-save slots.

## [0.1.0]

You need your own USA disc image (SLUS-20565) and an OpenGL 3.3 driver. The launcher builds the game locally.
Back up existing memory cards before upgrading. Use in-game saves to carry progress between builds.

An automated solo run reached the ending with cheats disabled and temporary checkpoint retries.
Two to four virtual players completed the opening quest together.

### Added
- The game's EE code recompiled to C++ on BozoEngine, every Sony library answered natively, and the disc's sound
  modules (SDRDRV, LIBSD, HELLO) translated at build time and run natively: no emulated GS, VU or IOP hardware, nothing
  read from GS, GIF or VIF packets.
- The game in a window held to the PC's clock at 60 frames a second, through the start-up screens, character creation,
  cutscenes and into Kelethin; the game's random numbers seeded from the real-time clock.
- Textures decoded at run time from the disc image's `.TEX` files (all 650,820 decode): no texture pack to build.
- 3D drawn natively from the game's own data: level geometry lit by the level's lights, scenery models, characters with
  their equipment, character lighting and shadows, environment-mapped surfaces, water tiles, floor decals, glow halos,
  sky domes and the background layer.
- Effects drawn natively: particle sprites, line particles, face sprites, weapon trails, spark lines and web strands,
  heat haze, screen fades and flashes, the level's clear colour.
- 2D drawn natively: the game's sprites and font, menus, dialogs, the HUD, untextured boxes and the automap (full
  screen and corner) with its fog of war, markers and icons.
- The game renders campaign cutscenes in real time. BozoEngine handles prerecorded movies separately.
  The executable references an online promo (`movies\eqoa.pss`) that was absent from the tested US disc.
- Save states: F5 saves, F7 loads and F6 picks the slot in the window; `--save-state`, `--load-state` and `--dump-ram`
  on the runners.
- Cheats: a Cheats tab in the settings window (F2) and the `CON_*` launch switches (invulnerable, the developers' pause
  menu, infinite mana, gold, experience, level warp).
- CoN Launcher (`con-launcher` on Linux): checks your disc image, builds the game from it on your PC
  (`scripts/con_build.py`, keeping the image as `game/disc.iso`), starts it, checks for updates and installs them; the
  build kit, release and update tools and the release workflow (a draft release on a `v*` tag only).
- `con-headless --drive`: a run stepped from a script (pad states, frames, memory, save states, calls of the game's
  own functions), its Python client and a reader of the game's state (objects, players, story flags, dialogs).
- Scripted gameplay checks for the story from a new game to the ending (Acts I to V, in one run or act by act), two
  to four local players, all 63 warp destinations and selected quests in Acts II to V.
- CI: CoN's tests, the launcher and the release tools' tests on Linux and Windows, and every source of the game
  itself compiled on both (`con_compile_check`, against a stand-in for the code generated from the disc).

### Fixed
- The game shows the opening legal screen from the player's executable while loading. Large 32-bit
  textures now decode across packet boundaries without shifting rows.
- The launcher now distinguishes a failed disc check from an invalid image. If the check fails,
  the self-test stops before it can build from a previously selected disc.
- Long launcher panels scroll above the footer so the last Settings controls remain reachable.
- The inventory shows item pictures, the green selection outline and the equipped character on the pedestal.
- The inventory cursor and its shadow no longer appear striped.
- Memory card saves could leave an empty slot and icon files. Saving, overwriting and loading a character now
  work across restarts. Windows builds also preserve slot names when reopening a folder card on a mapped
  drive under Wine.
- Windows disc builds now keep the drive letter in audio module paths and use `norrath` for the CMake target,
  avoiding a reserved device name in the build directory.
- The launcher's self-test asks the game to close once. Repeated close requests could interrupt a clean
  shutdown and report exit code 143 on Linux.
- Building the game no longer runs out of memory on a PC with many processor threads: it starts at most one compile
  job per GiB of available memory.
- Stopping a rebuild during the launcher self-test now fails the test. Previously it could run the
  older executable and report success.
- Timer events could interrupt game functions called by the automap, cheats and widescreen view and crash the game.
  These calls now use a copy of the processor context.
- Fire glows draw behind the flames so the translucent glow no longer dims the bright centre.
- Timed controller presses release the same pad that received the input.
- Water levels no longer abort (the water simulation is stepped natively).
- Random maps load (the game's `sqrt` uses its software doubles).
- Sound effects: the reverb's echo and delay settings are kept for the echo and delay modes only, as the console's
  library does (BozoEngine 0.7.63).
- The sound recovers from a long frame over the next few instead of in one jump (BozoEngine 0.7.102).
- A burst of sound, such as the one at start-up, no longer leaves the output close to running dry for the next
  seconds, where a slightly late frame could be heard as a gap (BozoEngine 0.7.123).

### Changed
- The build now uses BozoEngine 0.7.123. The settings window (F2) can be moved and resized, and save states can be
  deleted from it.

### Known issues
- Occasional frame hitches and audio underruns were recorded, especially under CPU load.
- Linux detected an Xbox 360 controller as player 1. Physical button input, display timing, sound quality
  and extended local co-op still need hands-on checks.
- A Windows 11 VM loaded an Act V save using Mesa software rendering. The VM's default graphics driver
  lacked the required OpenGL support. Gameplay on a clean Windows PC remains unverified.
