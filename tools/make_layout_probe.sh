#!/bin/sh
# make_layout_probe.sh -- write a driver from <sha> with N inert padding bytes added.
#
# WHY THIS EXISTS. The bisect of 2026-08-30 pinned SD_RT_error_injection_tests' runaway
# timeout to commit 8163827, whose only driver change is a #ifdef SD_INCLUDE_TEST_HOOKS
# block inside cmdWithCRC. That block CANNOT EXECUTE in error_injection: the suite never
# calls setTestForceR1(), so test_force_r1_count is 0 for the whole run. Measured, not
# assumed -- and the DEBUG data is byte-identical across the step, so the debug-string cap
# is not involved either. What DID change is 36 bytes of code.
#
# So the hypothesis is LAYOUT SENSITIVITY -- a latent defect whose blast radius moves with
# the position of everything after it. This script tests that without changing any logic:
# it grows one DAT buffer by N bytes that are never read or written. Every access to `buf`
# is bounded by SECTOR_SIZE.
#
# ⛔⛔ THIS SCRIPT FAILED SILENTLY ON ITS FIRST USE AND VOIDED A BENCH RUN (2026-08-30).
#     Four defects, all fixed here, and every one is worth remembering:
#
#  1. GNU-ONLY sed. It used `sed -i -E`. The container is Linux (GNU sed); THE BENCH IS
#     macOS (BSD sed), where -i REQUIRES an argument, so -E was eaten as the backup suffix
#     and the expression fell back to BRE, where \1 has no group. It errored and changed
#     nothing. *** ANYTHING IN tools/ RUNS ON BOTH SIDES. *** Use POSIX BRE and never -i.
#  2. THE GUARD VALIDATED THE ANCHOR AND NOTHING VALIDATED THE EFFECT. The anchor check
#     used `grep -qE`, matched correctly, and refused nothing -- while the edit that
#     followed did nothing at all. A precondition check is not an outcome check, and this
#     is the same family as a health check that cannot report ill health.
#  3. NO RESTORE ON THE FAILURE PATH. It left src/ modified on disk for the bench to clean.
#  4. ITS SUCCESS CRITERION NAMED THE WRONG ARTIFACT -- no-debug sizes, while the bench
#     builds the test image WITH debug. A criterion the operator cannot evaluate is not a
#     criterion.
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
TMP="$DRV.probe.$$"

# Restore on ANY exit that is not a clean success. Defect 3.
bail() {
    rm -f "$TMP"
    git -C "$ROOT" checkout HEAD -- src/micro_sd_fat32_fs.spin2 2>/dev/null || true
    echo "PROBE ABORTED -- src/micro_sd_fat32_fs.spin2 restored to HEAD."
    exit 1
}

git -C "$ROOT" show "$SHA:src/micro_sd_fat32_fs.spin2" > "$DRV" || bail

# POSIX BRE, no -i, output to a temp file. Defect 1.
# The anchor is column-aligned: 8 spaces, buf, many spaces, BYTE, spaces, 0[SECTOR_SIZE].
sed "s/^\(        buf  *BYTE  *0\[\)SECTOR_SIZE\(\]\)/\1SECTOR_SIZE + ${PAD}\2/" \
    "$DRV" > "$TMP" || bail

# *** THE EFFECT CHECK. Defect 2. *** Not "was the anchor there" -- "did the file change".
if cmp -s "$DRV" "$TMP"; then
    echo "REFUSING: the substitution changed NOTHING."
    echo "  The anchor may have moved, or sed may have failed without saying so."
    echo "  A silent no-op here returns a CLEAN NEGATIVE that means the opposite of what"
    echo "  it looks like -- which is exactly how this script voided a bench run once."
    bail
fi

mv "$TMP" "$DRV"

# Belt and braces: the marker must be readable in the file we just wrote.
if ! grep -q "SECTOR_SIZE + ${PAD}" "$DRV"; then
    echo "REFUSING: file changed but the pad marker is absent -- do not trust this build."
    bail
fi

echo "driver = $SHA with $PAD inert pad bytes on 'buf'"
grep -n "SECTOR_SIZE + ${PAD}" "$DRV"
echo
echo "VERIFY BEFORE YOU TRUST THE RUN -- both must hold:"
echo "  git diff --numstat $SHA -- src/micro_sd_fat32_fs.spin2   # must show 1 changed line"
echo "  the built TEST image must be the WITH-DEBUG size, not the no-debug size"
echo
echo "restore with: git checkout HEAD -- src/micro_sd_fat32_fs.spin2"
