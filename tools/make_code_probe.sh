#!/bin/sh
# make_code_probe.sh -- write a driver from <sha> with N inert, never-called PRI methods
# inserted BEFORE cmdWithCRC, to shift CODE position without changing any behaviour.
#
# WHY THIS EXISTS, AND WHY THE DAT PROBE COULD NOT DO IT.
# make_layout_probe.sh pads a DAT array. A DAT pad shifts only the DAT items declared after
# it -- IT CANNOT MOVE CODE. So it can never test whether the POSITION of the code block
# added by 8163827 is what matters. This probe moves code and only code.
#
# THE LADDER THIS COMPLETES (bench, 2026-08-30, error_injection, same cap/card/reformat):
#   25db225            62_085  PASS 36/0
#   25db225 +36 DAT    62_121  PASS 36/0
#   8163827  (HEAD)    62_121  TIMEOUT at test 27, RUNAWAY DIGITS      (signature class A)
#   8163827 +36 DAT    62_157  TIMEOUT at test 15, SILENT, no runaway  (signature class B)
#
# ⭐ The last row is the finding: a DAT shift RELOCATED the failure twelve tests earlier and
# CHANGED ITS SIGNATURE CLASS. Position participates in the symptom. And one code state
# produced BOTH catalogued classes under two layouts -- which is why they may be one
# mechanism at two positions rather than two mechanisms.
#
# WHAT THIS PROBE ASKS: does shifting CODE alone, with no new logic anywhere, reproduce the
# failure on a driver known to pass? If padding 25db225's code makes it fail, then the
# CONTENT of 8163827's block is irrelevant and only its POSITION ever mattered.
#
# The inserted methods are never called from anywhere. They are not dead-stripped by
# pnut-ts -- verify that yourself by watching the image size grow, which is the point.
#
# ⛔ PORTABILITY, LEARNED THE HARD WAY: this runs on BOTH the Linux container and the macOS
#    bench. No `sed -i` (BSD requires a suffix argument), POSIX BRE only, and the EFFECT is
#    checked rather than the precondition -- an earlier probe validated its anchor, silently
#    edited nothing, and voided a bench run.
#
# Usage:  tools/make_code_probe.sh <sha> <count>
#         tools/make_code_probe.sh 25db225 3
#
# Restore with: git checkout HEAD -- src/micro_sd_fat32_fs.spin2
set -e

SHA="${1:?usage: make_code_probe.sh <sha> <count>}"
CNT="${2:?usage: make_code_probe.sh <sha> <count>}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DRV="$ROOT/src/micro_sd_fat32_fs.spin2"
TMP="$DRV.codeprobe.$$"
PADS="$DRV.pads.$$"

bail() {
    rm -f "$TMP" "$PADS"
    git -C "$ROOT" checkout HEAD -- src/micro_sd_fat32_fs.spin2 2>/dev/null || true
    echo "PROBE ABORTED -- src/micro_sd_fat32_fs.spin2 restored to HEAD."
    exit 1
}

git -C "$ROOT" show "$SHA:src/micro_sd_fat32_fs.spin2" > "$DRV" || bail

# Build the pad text: N never-called methods, each doing enough to resist any folding.
: > "$PADS"
i=0
while [ "$i" -lt "$CNT" ]; do
    cat >> "$PADS" <<PADEOF
PRI layoutProbePad${i}(seed) : result
' INERT LAYOUT PROBE -- never called from anywhere. Exists only to occupy code space so
' that everything after it moves. Delete with: git checkout HEAD -- src/micro_sd_fat32_fs.spin2
  result := seed + ${i}
  result := result << 1
  result := result ^ \$5A5A

PADEOF
    i=$((i + 1))
done

# Insert before cmdWithCRC's definition. POSIX awk, no sed -i, no GNU extensions.
awk -v padfile="$PADS" '
    /^PRI cmdWithCRC\(/ && !done {
        while ((getline line < padfile) > 0) print line
        close(padfile)
        done = 1
    }
    { print }
' "$DRV" > "$TMP" || bail

# THE EFFECT CHECK -- not "was the anchor there", but "did the file change".
if cmp -s "$DRV" "$TMP"; then
    echo "REFUSING: insertion changed NOTHING. The 'PRI cmdWithCRC(' anchor may have moved."
    bail
fi

mv "$TMP" "$DRV"
rm -f "$PADS"

if [ "$(grep -c '^PRI layoutProbePad' "$DRV")" -ne "$CNT" ]; then
    echo "REFUSING: expected $CNT pad methods, found $(grep -c '^PRI layoutProbePad' "$DRV")."
    bail
fi

echo "driver = $SHA with $CNT inert never-called methods inserted before cmdWithCRC"
grep -n '^PRI layoutProbePad' "$DRV"
echo
echo "VERIFY BEFORE YOU TRUST THE RUN:"
echo "  git diff --numstat $SHA -- src/micro_sd_fat32_fs.spin2   # must show insertions only"
echo "  the built TEST image must be LARGER than the unpadded build of $SHA"
echo
echo "restore with: git checkout HEAD -- src/micro_sd_fat32_fs.spin2"
