#!/bin/sh
# make_layout_probe.sh -- write a driver from <sha> with N inert padding bytes added.
#
# WHY THIS EXISTS. The bisect of 2026-08-30 pinned SD_RT_error_injection_tests' runaway
# timeout to commit 8163827, whose only driver change is a #ifdef SD_INCLUDE_TEST_HOOKS
# block inside cmdWithCRC. That block CANNOT EXECUTE in error_injection: the suite never
# calls setTestForceR1(), so test_force_r1_count is 0 for the whole run. Measured, not
# assumed -- and the DEBUG data is byte-identical across the step (5157 both sides), so
# the debug-string cap is not involved either.
#
# What DID change is the image size: 56_928 -> 56_964, exactly 36 bytes of code.
#
# So the hypothesis is LAYOUT SENSITIVITY -- a latent defect whose blast radius moves with
# the position of everything after it. This script tests that without changing any logic:
# it grows one DAT buffer by N bytes. Those bytes are never read or written; every access
# to `buf` is bounded by SECTOR_SIZE.
#
#   IF A CLEAN DRIVER BREAKS WHEN PADDED, layout is proven and no amount of reading the
#   suppression block will ever explain anything.
#
# Usage:  tools/make_layout_probe.sh <sha> <pad-bytes>
#         tools/make_layout_probe.sh 25db225 36
#
# Restore with: git checkout HEAD -- src/micro_sd_fat32_fs.spin2
set -e

SHA="${1:?usage: make_layout_probe.sh <sha> <pad-bytes>}"
PAD="${2:?usage: make_layout_probe.sh <sha> <pad-bytes>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DRV="$ROOT/src/micro_sd_fat32_fs.spin2"

# The anchor is the data sector buffer's declaration. Padding it grows the DAT and shifts
# everything declared after it, which is the whole point.
ANCHOR='        buf                                     BYTE    0\[SECTOR_SIZE\]'

git -C "$ROOT" show "$SHA:src/micro_sd_fat32_fs.spin2" > "$DRV"

if ! grep -qE "^        buf +BYTE +0\[SECTOR_SIZE\]" "$DRV"; then
    echo "REFUSING: anchor 'buf BYTE 0[SECTOR_SIZE]' not found in $SHA -- the layout probe"
    echo "would silently pad nothing and the run would look like a clean negative."
    git -C "$ROOT" checkout HEAD -- src/micro_sd_fat32_fs.spin2
    exit 1
fi

sed -i -E "s/^(        buf +BYTE +0\[)SECTOR_SIZE(\])/\1SECTOR_SIZE + $PAD\2/" "$DRV"

echo "driver = $SHA with $PAD inert pad bytes on 'buf'"
grep -nE "^        buf +BYTE" "$DRV"
echo
echo "build and run, then restore with:"
echo "  git checkout HEAD -- src/micro_sd_fat32_fs.spin2"
