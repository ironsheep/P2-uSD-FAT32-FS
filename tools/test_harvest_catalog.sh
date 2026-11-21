#!/bin/bash
#
# test_harvest_catalog.sh -- the catalog harvester's census rules, proved on fixture logs, no hardware.
#
# Usage:  tools/test_harvest_catalog.sh
#         HARVEST=<path to a harvest_catalog.sh> tools/test_harvest_catalog.sh    (to run another copy)
#
# It writes fixture logs into a scratch directory (under TMPDIR), each line carrying the timestamp and
# cog prefix a real capture has, runs the harvester on them, and checks its exit status, its table and
# its notes. Cases:
#   - a census block with no census CATALOG-CARD of its own is refused with a note, never filed under
#     the card before it: in a new log, after a CLOCK: line, and after a verdict whose next CLOCK: is lost
#   - a capability row in a new log with no CATALOG-CARD is skipped as an orphan, not keyed on the
#     last log's card
#   - a census row repeated within one block (a lost block boundary) is refused
#   - the HS cell: SD_SPEC 2 with err=0 is a decline; SD_SPEC 0 and an all-zero REG-SCR are no-cmd6;
#     a damaged REG-SCR and no REG-SCR line are unknown; none of them is a decline
#   - a census log from before the verdict (no CLOCK:, STOP or verdict line) is skipped by name with
#     a note, and its driver version takes no part in the one-version check; a newer log that lost its
#     verdict is still refused
#   - every option the -h line names appears in the Usage block of the header
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
H="${HARVEST:-$HERE/harvest_catalog.sh}"
[ -f "$H" ] || { echo "no harvester at $H"; exit 2; }
W="$(mktemp -d "${TMPDIR:-/tmp}/harvest_catalog_test.XXXXXX")" || exit 2
trap 'rm -rf "$W"' EXIT

. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }

# --- fixture lines -------------------------------------------------------------------------------
L() { printf '[2026-11-21T10:00:00.000] Cog0  %s\n' "$1"; }

SCR_SPEC2='$02 $35 $80 $00 $00 $00 $00 $00'
SCR_SPEC0='$00 $25 $00 $00 $00 $00 $00 $00'
SCR_ZERO='$00 $00 $00 $00 $00 $00 $00 $00'
SCR_DAMAGED='$02 $3? $80 $00 $00 $00 $00 $00'

# card_lines <psn|NONE> <REG-SCR bytes|NONE> [warnings]: one census card from its CLOCK: line to its
# STOP line, as the one-shot census prints it. NONE leaves the CATALOG-CARD or the REG-SCR line out.
card_lines() {
    local psn="$1" scr="$2" warn="${3:-0}" r
    [ "$scr" = NONE ] || L "REG-SCR: $scr"
    L "CARD-DRV: sectors=62333952 max_hz=50000000 read_to_ms=100 erase_sectors=8192 csd_parsed=1"
    L "MBR-READ: status=0"
    L "HS-VERIFY-SECTOR: lba=0 distinct_bytes=40"
    [ "$psn" = NONE ] || L "CATALOG-CARD: tool=card_census drv=1.9.0 mid=\$03 pnm=SD32G prv=8.0 psn=\$$psn mdt=2024/5 sysclk=320000000 spi_hz=25000000"
    L "CATALOG-ROW: instr=census op=capability hs_ok=0 hs_asked=1 hs_err=0 hs_active=0 hs_traced=1 hs_hz=25000000 perm_wp=0 tmp_wp=0 warnings=$warn caps=0"
    L "CATALOG-ROW: instr=census op=probe miso_held=0 cmd0_resp=1 flush_extra=0 crc_std=0/0 crc_hs=0/0 crc_post=0/0"
    for r in A B C; do
        L "CATALOG-ROW: instr=census op=raw_read range=$r bytes=512 us=900 ok=1"
        L "CATALOG-ROW: instr=census op=raw_read range=$r bytes=32768 us=5000 ok=1"
    done
    L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0"
}
clock() { L "CLOCK: 320000000"; }
ok_verdict() { L "instrument ok"; }

# A census log from before the verdict existed, in the shape of the 2026-08-24 archive.
old_log() {
    L "REG-SCR: $SCR_SPEC2"
    L "CATALOG-CARD: tool=card_census drv=1.8.0 mid=\$1B pnm=EB1QT prv=3.0 psn=\$99999999 mdt=2020/3 sysclk=350000000 spi_hz=25000000"
    L "CATALOG-ROW: instr=census op=capability hs_ok=0 hs_err=0 hs_active=0 hs_traced=1 hs_hz=25000000 perm_wp=0 tmp_wp=0 warnings=0 caps=0"
    L "CATALOG-ROW: instr=census op=probe miso_held=0 cmd0_resp=1 flush_extra=0 crc_std=0/0 crc_hs=0/0 crc_post=0/0"
    L "CATALOG-ROW: instr=census op=raw_read range=A bytes=512 us=83 ok=1"
}

# run <name> <args...>: run the harvester, leaving its exit status in RC, its table in OUT, its notes in ERR
run() {
    local name="$1"; shift
    bash "$H" "$@" > "$W/$name.out" 2> "$W/$name.err"
    RC=$?
    OUT="$(cat "$W/$name.out")"
    ERR="$(cat "$W/$name.err")"
}

# row_of <card id fragment>: the census table row holding it
row_of() { printf '%s\n' "$OUT" | grep -F -- "$1" | head -1; }

# --- a good block is harvested (the control) ------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; } > "$W/good.log"
run good "$W/good.log"
expect_eq "good block: exit" "$RC" 0
expect_has "good block: card in the table" "$OUT" "_11111111_202405"
expect_has "good block: SD_SPEC 2, err=0 is a decline" "$(row_of _11111111_202405)" "| decline |"

# --- a block without its own CATALOG-CARD, in a new log --------------------------------------------
{ clock; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/cardless.log"
run newfile "$W/good.log" "$W/cardless.log"
expect_eq "cardless block in a new log: refused" "$RC" 1
expect_has "cardless block in a new log: the refusal says why" "$ERR" "no census CATALOG-CARD"
expect_lacks "cardless block in a new log: not filed under the previous card" "$OUT" '$07/$00'

# --- a block without its own CATALOG-CARD, after a CLOCK: line in the same log ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; clock; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/clock.log"
run clock "$W/clock.log"
expect_eq "cardless block after CLOCK: refused" "$RC" 1
expect_has "cardless block after CLOCK: the refusal says why" "$ERR" "no census CATALOG-CARD"
expect_lacks "cardless block after CLOCK: not filed under the previous card" "$OUT" '$07/$00'

# --- a block without its own CATALOG-CARD after a verdict, its CLOCK: line lost ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/verdict.log"
run verdict "$W/verdict.log"
expect_eq "cardless block after a verdict: refused" "$RC" 1
expect_has "cardless block after a verdict: the refusal says why" "$ERR" "no census CATALOG-CARD"
expect_lacks "cardless block after a verdict: not filed under the previous card" "$OUT" '$07/$00'

# --- a non-census row in a new log is not keyed on the last log's card -----------------------------
{ L "CATALOG-ROW: instr=random_access op=random_read_1x512 iters=100 kbps=900 mean_us=500 min_us=400 max_us=600 landed_hz=25000000 arm=0 features=0 crc_val=1 crc_retries=0 crc_mismatch=0"; } > "$W/rowonly.log"
run rowonly --capability "$W/good.log" "$W/rowonly.log"
expect_has "capability row in a new log with no CATALOG-CARD: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"
expect_lacks "capability row in a new log with no CATALOG-CARD: not tabulated" "$OUT" "Card capability (random access)"

# --- a row repeated within one block -------------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; L "CATALOG-ROW: instr=census op=capability hs_ok=0 hs_asked=1 hs_err=0 hs_active=0 hs_traced=1 hs_hz=25000000 perm_wp=0 tmp_wp=0 warnings=7 caps=0"; ok_verdict; } > "$W/dup.log"
run dup "$W/dup.log"
expect_eq "repeated capability row in one block: refused" "$RC" 1
expect_has "repeated capability row in one block: the refusal says why" "$ERR" "a second capability row"

# --- the HS cell: SD_SPEC 0 is no-cmd6, an unreadable SCR is unknown, neither is a decline ---------
{ clock; card_lines 20000000 "$SCR_SPEC0"; ok_verdict
  clock; card_lines 30000000 "$SCR_ZERO"; ok_verdict
  clock; card_lines 40000000 "$SCR_DAMAGED"; ok_verdict
  clock; card_lines 50000000 NONE; ok_verdict; } > "$W/spec.log"
run spec "$W/spec.log"
expect_eq "SD_SPEC cases: exit" "$RC" 0
expect_has "SD_SPEC 0: no-cmd6" "$(row_of _20000000_202405)" "| no-cmd6 |"
expect_has "all-zero REG-SCR: no-cmd6" "$(row_of _30000000_202405)" "| no-cmd6 |"
expect_has "damaged REG-SCR: unknown" "$(row_of _40000000_202405)" "| unknown |"
expect_has "no REG-SCR line: unknown" "$(row_of _50000000_202405)" "| unknown |"
expect_lacks "no card without an SD_SPEC is a decline" "$(printf '%s\n' "$OUT" | grep -E '_(3|4|5)0000000_')" "| decline |"

# --- a census log from before the verdict is skipped by name, not refused ---------------------------
old_log > "$W/SD_card_census_260824-163042.log"
run old "$W/good.log" "$W/SD_card_census_260824-163042.log"
expect_eq "pre-verdict census log: the harvest is not refused" "$RC" 0
expect_has "pre-verdict census log: named in a note" "$ERR" "SD_card_census_260824-163042.log"
expect_has "pre-verdict census log: the note says it was skipped" "$ERR" "were skipped"
expect_lacks "pre-verdict census log: its card is not harvested" "$OUT" "_99999999_"
expect_has "pre-verdict census log: the good card still is" "$OUT" "_11111111_202405"
expect_lacks "pre-verdict census log: its driver version is not counted" "$ERR" "driver versions"

# ... but a newer log that lost its verdict is still refused
{ clock; card_lines 11111111 "$SCR_SPEC2"; } > "$W/unended.log"
run unended "$W/unended.log"
expect_eq "census log with a CLOCK: and no verdict: refused" "$RC" 1
expect_has "census log with a CLOCK: and no verdict: the refusal says why" "$ERR" "no verdict line"

# --- the usage line names every option -------------------------------------------------------------
USAGE_BLOCK="$(sed -n '/^# Usage:/,/^#$/p' "$H")"
HELP="$(bash "$H" -h 2>&1)"
for opt in --census --capability --throughput; do
    expect_has "-h names $opt" "$HELP" "$opt"
    expect_has "the Usage block shows $opt" "$USAGE_BLOCK" "$opt"
done
expect_lacks "the Usage block does not say \"both tables\"" "$USAGE_BLOCK" "both tables"

echo "test_harvest_catalog: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
