#!/usr/bin/env bash
# Extracts the files of your own Champions of Norrath disc image into game/, both layers of the
# dual-layer DVD, with BozoEngine/tools/native_pack/ps2_disc.py, and links the image there as disc.iso: the game reads its level
# folders by sector number.
# Usage: scripts/extract_iso.sh <image.iso>
source "$(dirname "$0")/common.sh"
[ $# -eq 1 ] && [ -f "$1" ] || { echo "usage: $0 <image.iso>"; exit 1; }
python3 -I "$ROOT/scripts/con_build.py" --check --disc "$1"
boot=$(python3 "$ROOT/BozoEngine/tools/native_pack/ps2_disc.py" boot "$1")
mkdir -p "$GAME_DIR"
python3 "$ROOT/BozoEngine/tools/native_pack/ps2_disc.py" extract "$1" "$GAME_DIR"
[ -f "$GAME_DIR/$boot" ] || { echo "missing extracted $boot"; exit 1; }
ln -sfn "$(realpath "$1")" "$GAME_DIR/disc.iso"
echo "Disc files in $GAME_DIR, configure with -DCON_ELF=$GAME_DIR/$boot"
