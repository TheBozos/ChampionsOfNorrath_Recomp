# Release checklist

Use a scratch user folder for every automated run. Keep game data and generated code out of Git and release zips.
A successful build is not a publication: this checklist records what was actually verified, and the owner publishes the
draft by hand.

No version has been released. Keep these boxes open until the release candidate itself passes each check.
Use the [gameplay checks](../README.md#gameplay-checks) for solo combat, local co-op and card saves, then
load the copied card in each packaged game. Check that the selected character appears in the expected area.

## Source and CI

- [ ] BozoEngine is a release of the engine, pinned by version and SHA-256 in `cmake/bozo_engine.json`.
- [ ] CI passes on Windows and Linux: CoN's tests, the launcher and the release tools' tests.
- [ ] CHANGELOG.md has a section for the version (`make_release.py --check-changelog --version x.y.z`).
- [ ] The tagged release build (`v*` tag, `.github/workflows/release.yml`) passes and leaves a draft.

## Game

- [ ] Build each European disc in turn in the same install. Check SLES-52325 in French and German and SLES-52373 in Spanish.
      Start a new character, reach Kelethin, move, open the map and reload a quick save. Verify that changing discs keeps the other slots intact.
- [ ] The Windows build of the game (`norrath.exe`) built and run from the USA disc.
- [ ] Record the window from a cold start. Check the legal screen before the Sony logo for shifted
  rows and a seam between the two halves. It can last a single display frame on a fast PC.
- [ ] Played by hand from the title screen into a level, with sound listened to.
- [ ] Watch an in-engine cutscene and listen for missing audio, dropouts and sync drift.
- [ ] [Check the disc for the online promo](#online-promo). If present, verify picture and sound separately.
- [ ] F2 Controls / Video / Cheats, save-state keys and fullscreen switching on the final package.
- [ ] Existing memory cards read and written.
- [ ] Use a copy of a late-game card. Save at a save point, restart, load, overwrite the slot and
  restart again. Compare the area, level, XP, gold, active quests and unlocked gates after each load.
  Keep the original card untouched. A save state bypasses the card load path.
- [ ] Open the inventory with Select. Compare the weapons and armor tabs with the same class and gear on
  a console or PCSX2. Check the item pictures, selection outline and tooltip in both aspect settings.
- [ ] Move the inventory cursor from an armor item to empty space and across the character stats.
  Check that the arrow and its shadow stay distinct and the rows line up without stripes.
- [ ] Unequip and re-equip a weapon. Check that the character on the pedestal changes with it, the menu
  closes to a clear gameplay view, and reopening it still shows the correct equipment.
- [ ] In Kelethin, cycle the map with R3. Check that the paths stay connected as the camera turns, both
  on the minimap and on the full map.
- [ ] Walk down the steps from the portal and past the save pillar. Watch each crystal cross the top of
  the screen. Check for strips of sky across the crystals or hut roofs and for shadows several steps below the player.
- [ ] In Faydark, draw two fire beetles toward the rocks. Check that overlapping fire lights brighten the
  ground without opening black patches around the rocks or at the edge of the screen.

### Online promo

The USA executable references `movies\eqoa.pss`. Neither layer of the tested US disc contained that file.
To repeat the check from the repository root with BozoEngine available, set `ISO` to the disc image path and run

```sh
python3 - "$ISO" <<'PY'
import sys
from BozoEngine.tools.native_pack.ps2_disc import Disc

disc = Disc(sys.argv[1])
try:
    print(disc.boot_elf(), len(disc.volumes), 'volumes')
    print('Promo present:', disc.find('MOVIES/EQOA.PSS') is not None)
    print('PSS files:', [e.path for e in disc.entries() if e.path.upper().endswith('.PSS')])
finally:
    disc.close()
PY
```

Confirm `SLUS_205.65` and two volumes. If the lookup is false and the PSS list is empty, record promo
playback as **not applicable** for that image. Investigate other results before closing the check.
The Snowblind logo and the in-engine campaign cutscenes are separate checks.

## Packages

- [ ] `ChampionsOfNorrath_Recomp-<version>.zip` contains one `ChampionsOfNorrath_Recomp/` folder.
- [ ] The player zip passes `make_release.py --verify-zip` and its SHA-256 check. It contains no game file.
- [ ] The corresponding-source zip and the licences accompany the release.
- [ ] Extract the player zip, then build from the USA disc with only its bundled kit, offline.
- [ ] After a successful launcher self-test, repeat it in the same scratch user folder with a missing
  disc path. Expect exit code 1 and `FAIL disc check` in the new log. The launcher must stop before
  `build started` even though the previous disc is still available.
- [ ] Test a path with spaces/non-ASCII, cancellation/resume, Play and restart, and a disc image on another drive (the
  game folder then keeps a copy of it).
- [ ] With an older playable build present, start `--selftest <iso> --shots <scratch>` on an update that
  requires recompilation. Click Stop during compilation. Expect exit code 1, a stopped build in
  `selftest.log` and no game launch. On a fresh copy, add `--cancel` and let the launcher stop and
  resume automatically. Check that the log shows the resume before Play and both processes exit with code 0.
- [ ] `ChampionsOfNorrath_Recomp-<version>-linux.tar.gz` contains one `ChampionsOfNorrath_Recomp/` folder with
  `con-launcher` (0755), passes `make_release.py --verify-zip` and its SHA-256 check, and contains no game file.
- [ ] Linux: extract the archive, then build from the USA disc with the system's toolchain and the archive's kit; the
  launcher's selftest drives the build, Play and close. Check both the launcher exit status and the game's
  exit code in `selftest.log`. Repeat with the prepared game to catch shutdown races.

## Clean-PC and player acceptance

- [ ] On a fresh standard-user Windows installation: SmartScreen/Mark of the Web, Defender, no MSYS2/Python/git
  installed.
- [ ] A gamepad and 150%/200% display scaling checked on real hardware.
- [ ] In Settings, choose windowed mode and 2x texture upscaling. At the smallest window size,
  scroll to the update toggle, change it and restore its value. Check that the footer stays clear
  of the controls and switching back to Play shows the top of the panel. Repeat in French.
- [ ] Remaining limitations are recorded in the release notes before publication.

The development PC can verify the build-kit flow in a VM and under Proton, but cannot prove the fresh-OS, SmartScreen or
real high-DPI checks by itself.

## Five-act window check

Keep the output of the uninterrupted [campaign run](../README.md#gameplay-checks), including `run/drive.log`.
Use the checkpoint frame recorded in the log. The window runner counts from boot even when loading a state.
For each step below, run both aspect settings with the same window size and render scale.

| Step | Checkpoint | Things to look for |
|---|---|---|
| 01 | `kelethin_guard` | Bridges, lamps, player shadow and talk prompt |
| 40 | `gnomehub_lava` | Lava, rock edges and area title |
| 89 | `desert_temple` | Lit stonework and room boundaries |
| 110 | `elfhub_gol` | Firelight and talk prompt |
| 140 | `hate4_barrier` | Spell effects and remaining seals counter |

For example, from the repository root with the Linux window build and the gameplay checks' environment:

```sh
set -eu
campaign=build/campaign
for step in 01 40 89 110 140; do
    set -- "$campaign"/campaign_"$step"_*.state
    test "$#" -eq 1 && test -f "$1" || exit 1
    frame=$(grep -F "/$(basename "$1") (frame " "$campaign/run/drive.log" | sed -E 's/.*frame ([0-9]+),.*/\1/')
    test -n "$frame"
    for aspect in off 16:9; do
        dir=$(mktemp -d)
        printf '[video]\nwidescreen=%s\npause_in_background=off\n' "$aspect" > "$dir/video.ini"
        echo "$step $aspect $dir"
        PS2X_USER_DIR="$dir" build/bozo/con --elf "$CON_DRIVE_ELF" --iso "$CON_DRIVE_ISO" \
            --load-state "$1" --width 1280 --height 720 --no-vsync --no-sound \
            --capture-dir "$dir" --capture-frames "$((frame + 38))" --quit-after "$((frame + 600))" \
            > "$dir/game.log" 2>&1
    done
done
```

Check the actual capture dimensions. A tiling window manager can resize the window. At 16:9 the view should
extend on both sides while the interface stays in the central 4:3 region. Compare the game rate, presentation
rate and intervals over 20 ms separately. Exclude the first timing sample from steady-state measurements
because it includes the capture. Repeat on the target display with the player's usual sync settings before
judging smoothness.
