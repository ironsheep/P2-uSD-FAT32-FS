#!/bin/bash
#
# test_harvest_catalog.sh -- the catalog harvester's census rules, proved on fixture logs, no hardware.
#
# Usage:  tools/test_harvest_catalog.sh
#         HARVEST=<path to a harvest_catalog.sh> tools/test_harvest_catalog.sh    (to run another copy)
#
# It writes fixture logs into a scratch directory (under TMPDIR), each line carrying the timestamp and
# cog prefix a real capture has, runs the harvester on them, and checks its exit status, its tables
# and its notes. Cases:
#   - a census block with no census CATALOG-CARD of its own is refused with a note that names no card:
#     in a new log, after a CLOCK: line, and after a verdict whose next CLOCK: is lost
#   - a census block left open at the end of a log is refused there, not run on into the next log
#   - a capability row is skipped as an orphan, not keyed on the card before it, in a new log, after
#     a CLOCK: line and after a verdict
#   - a census row repeated within one block (a lost block boundary) is refused
#   - a census CATALOG-CARD that is not whole refuses its block; a PNM that holds "psn=" does not
#     supply the PSN
#   - the HS cell: SD_SPEC 2 with err=0 is a decline; a valid SCR with SD_SPEC 0 is no-cmd6; an
#     all-zero REG-SCR, a damaged one, no REG-SCR line, and one whose SD_BUS_WIDTHS lacks bit 0 or
#     bit 2 are unknown; none of them is a decline; and an err=0 row without hs_asked is **?**,
#     never a decline
#   - a card censused twice is shown from its latest vouched run whole (by timestamp, whatever the
#     input order), nothing of the earlier run fills a field the latest lost, and a note names the
#     run it superseded
#   - a raw read that failed (ok=0) or whose row is lost shows -, never its time or 0, and takes no
#     part in a shift; a lost capability row shows warn/caps as -, not $00
#   - a BROKEN verdict that closes no census block is named in a note
#   - a census log from before the verdict (its capability rows lack hs_asked, and it holds no
#     CLOCK:, STOP or verdict line) is skipped by name with a note, its driver version takes no part
#     in the one-version check, and a CENSUS-TRUNCATED line in it refuses nothing; a newer log that
#     lost its verdict is still refused, and so is one that lost its CLOCK:, STOP and verdict lines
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
# TS is the timestamp each line carries; a case that orders two runs of one card sets it.
TS_DEFAULT='2026-11-21T10:00:00.000'
TS="$TS_DEFAULT"
L() { printf '[%s] Cog0  %s\n' "$TS" "$1"; }

SCR_SPEC2='$02 $35 $80 $00 $00 $00 $00 $00'
SCR_SPEC0='$00 $25 $00 $00 $00 $00 $00 $00'
SCR_ZERO='$00 $00 $00 $00 $00 $00 $00 $00'
SCR_DAMAGED='$02 $3? $80 $00 $00 $00 $00 $00'
SCR_SPEC0_NO4BIT='$00 $21 $00 $00 $00 $00 $00 $00'          # SD_BUS_WIDTHS %0001: bit 2 clear
SCR_SPEC2_NO1BIT='$02 $34 $80 $00 $00 $00 $00 $00'          # SD_BUS_WIDTHS %0100: bit 0 clear

CAP_ROW='CATALOG-ROW: instr=census op=capability hs_ok=0 hs_asked=1 hs_err=0 hs_active=0 hs_traced=1 hs_hz=25000000 perm_wp=0 tmp_wp=0'

# card_lines <psn|NONE> <REG-SCR bytes|NONE> [warnings]: one census card from its REG-SCR line to its
# STOP line, as the one-shot census prints it. NONE leaves the CATALOG-CARD or the REG-SCR line out.
card_lines() {
    local psn="$1" scr="$2" warn="${3:-0}" r
    [ "$scr" = NONE ] || L "REG-SCR: $scr"
    L "CARD-DRV: sectors=62333952 max_hz=50000000 read_to_ms=100 erase_sectors=8192 csd_parsed=1"
    L "MBR-READ: status=0"
    L "HS-VERIFY-SECTOR: lba=0 distinct_bytes=40"
    [ "$psn" = NONE ] || L "CATALOG-CARD: tool=card_census drv=1.9.0 mid=\$03 pnm=SD32G prv=8.0 psn=\$$psn mdt=2024/5 sysclk=320000000 spi_hz=25000000"
    L "$CAP_ROW warnings=$warn caps=0"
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

# A speed_characterize card and one of its rows, for the key-clearing cases.
SPEED_CARD='CATALOG-CARD: tool=speed_characterize drv=1.9.0 mid=$27 pnm=SD16G prv=3.0 psn=$22222222 mdt=2023/7 sysclk=320000000'
SPEED_ROW='CATALOG-ROW: instr=random_access op=random_read_1x512 iters=100 kbps=900 mean_us=500 min_us=400 max_us=600 landed_hz=25000000 arm=0 features=0 crc_val=1 crc_retries=0 crc_mismatch=0'

# run <name> <args...>: run the harvester, leaving its exit status in RC, its tables in OUT, its notes in ERR
run() {
    local name="$1"; shift
    bash "$H" "$@" > "$W/$name.out" 2> "$W/$name.err"
    RC=$?
    OUT="$(cat "$W/$name.out")"
    ERR="$(cat "$W/$name.err")"
}

# row_of <card id fragment>: the census table row holding it
row_of() { printf '%s\n' "$OUT" | grep -F -- "$1" | head -1; }

# timing_row: the first data row of the read-timing table (the cases that read it harvest one card)
timing_row() { printf '%s\n' "$OUT" | sed -n '/^| Card | 512B/{n;n;p;}' | head -1; }

# --- a good block is harvested (the control) ------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; } > "$W/good.log"
run good "$W/good.log"
expect_eq "good block: exit" "$RC" 0
expect_has "good block: card in the table" "$OUT" "_11111111_202405"
expect_has "good block: SD_SPEC 2, err=0 is a decline" "$(row_of _11111111_202405)" "| decline |"
expect_has "good block: its read times" "$(timing_row)" "| 900/900/900 | +0.0% | +0.0% | 5000/5000/5000 |"
expect_lacks "good block: no superseded note" "$ERR" "vouched runs"

# --- a block without its own CATALOG-CARD, in a new log --------------------------------------------
{ card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/cardless.log"
run newfile "$W/good.log" "$W/cardless.log"
expect_eq "cardless block in a new log: refused" "$RC" 1
expect_has "cardless block in a new log: the refusal names no card" "$ERR" "cardless.log: census card (no census CATALOG-CARD line)"

# --- a block without its own CATALOG-CARD, after a CLOCK: line in the same log ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; clock; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/clock.log"
run clock "$W/clock.log"
expect_eq "cardless block after CLOCK: refused" "$RC" 1
expect_has "cardless block after CLOCK: the refusal names no card" "$ERR" "census card (no census CATALOG-CARD line)"

# --- a block without its own CATALOG-CARD after a verdict, its CLOCK: line lost ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/verdict.log"
run verdict "$W/verdict.log"
expect_eq "cardless block after a verdict: refused" "$RC" 1
expect_has "cardless block after a verdict: the refusal names no card" "$ERR" "census card (no census CATALOG-CARD line)"

# --- a block left open at the end of a log does not run on into the next ---------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; } > "$W/open1.log"
{ card_lines 12121212 "$SCR_SPEC2"; ok_verdict; } > "$W/open2.log"
run open "$W/open1.log" "$W/open2.log"
expect_eq "open block at the end of a log: refused" "$RC" 1
expect_has "open block at the end of a log: refused there" "$ERR" "open1.log: census card \$03_SD32G_8.0_11111111_202405: no verdict line"
expect_lacks "open block at the end of a log: the next log is its own block" "$ERR" "a second census CATALOG-CARD"

# --- a capability row is never keyed on the card before it ------------------------------------------
{ L "$SPEED_CARD"; L "$SPEED_ROW"; } > "$W/speed.log"
{ L "$SPEED_ROW"; } > "$W/rowonly.log"
run rowonly --capability "$W/speed.log" "$W/rowonly.log"
expect_has "capability row in a new log with no CATALOG-CARD: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"
expect_has "capability row in a new log with no CATALOG-CARD: the card before it is tabulated" "$OUT" "Card capability (random access)"

{ L "$SPEED_CARD"; L "$SPEED_ROW"; clock; L "$SPEED_ROW"; } > "$W/rowclock.log"
run rowclock --capability "$W/rowclock.log"
expect_has "capability row after a CLOCK: line: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"

{ L "$SPEED_CARD"; L "$SPEED_ROW"; ok_verdict; L "$SPEED_ROW"; } > "$W/rowverdict.log"
run rowverdict --capability "$W/rowverdict.log"
expect_has "capability row after a verdict: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"

# --- a row repeated within one block -------------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; L "$CAP_ROW warnings=7 caps=0"; ok_verdict; } > "$W/dup.log"
run dup "$W/dup.log"
expect_eq "repeated capability row in one block: refused" "$RC" 1
expect_has "repeated capability row in one block: the refusal says why" "$ERR" "a second capability row"

# --- a census CATALOG-CARD that is not whole ------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/psn=\$11111111 mdt=2024\/5 .*/psn=$111/'; ok_verdict; } > "$W/cut.log"
run cut "$W/good.log" "$W/cut.log"
expect_eq "cut CATALOG-CARD: refused" "$RC" 1
expect_has "cut CATALOG-CARD: the refusal says why" "$ERR" "the CATALOG-CARD line is not whole"
expect_lacks "cut CATALOG-CARD: no card is keyed on it" "$OUT" "_111_"

# --- a PNM that holds "psn=" does not supply the PSN ------------------------------------------------
{ clock; card_lines 12345678 "$SCR_SPEC2" | sed 's/pnm=SD32G/pnm=psn=1/'; ok_verdict; } > "$W/pnm.log"
run pnm "$W/pnm.log"
expect_eq "PNM holding psn=: exit" "$RC" 0
expect_has "PNM holding psn=: the PSN is the psn field" "$OUT" "_12345678_202405"

# --- the HS cell: a valid SCR with SD_SPEC 0 is no-cmd6; an SCR not read, damaged or failing the
# SD_BUS_WIDTHS check (bits 0 and 2, which every card sets) is unknown; none of them is a decline ---
{ clock; card_lines 20000000 "$SCR_SPEC0"; ok_verdict
  clock; card_lines 30000000 "$SCR_ZERO"; ok_verdict
  clock; card_lines 40000000 "$SCR_DAMAGED"; ok_verdict
  clock; card_lines 50000000 NONE; ok_verdict
  clock; card_lines 70000000 "$SCR_SPEC0_NO4BIT"; ok_verdict
  clock; card_lines 80000000 "$SCR_SPEC2_NO1BIT"; ok_verdict; } > "$W/spec.log"
run spec "$W/spec.log"
expect_eq "SD_SPEC cases: exit" "$RC" 0
expect_has "valid SCR, SD_SPEC 0: no-cmd6" "$(row_of _20000000_202405)" "| no-cmd6 |"
expect_has "all-zero REG-SCR: unknown" "$(row_of _30000000_202405)" "| unknown |"
expect_has "damaged REG-SCR: unknown" "$(row_of _40000000_202405)" "| unknown |"
expect_has "no REG-SCR line: unknown" "$(row_of _50000000_202405)" "| unknown |"
expect_has "SD_SPEC 0 with SD_BUS_WIDTHS lacking bit 2: unknown" "$(row_of _70000000_202405)" "| unknown |"
expect_has "SD_SPEC 2 with SD_BUS_WIDTHS lacking bit 0: unknown" "$(row_of _80000000_202405)" "| unknown |"
expect_lacks "no card without a valid SCR is a decline" "$(printf '%s\n' "$OUT" | grep -E '_(3|4|5|7|8)0000000_')" "| decline |"

# ... and an err=0 row that does not say the card was asked is not a decline
{ clock; card_lines 60000000 "$SCR_SPEC2" | sed 's/ hs_asked=1//'; ok_verdict; } > "$W/noasked.log"
run noasked "$W/noasked.log"
expect_eq "capability row without hs_asked: exit" "$RC" 0
expect_has "capability row without hs_asked: **?**" "$(row_of _60000000_202405)" "| **?** |"
expect_lacks "capability row without hs_asked: not a decline" "$(row_of _60000000_202405)" "| decline |"

# --- a card censused twice: the latest vouched run, whole --------------------------------------------
# The later run (by timestamp) is given first, lost its probe row and its range A 512 B row, and says
# warnings=0; the earlier run says warnings=7 and has every row.
TS='2026-11-21T11:00:00.000'
{ clock; card_lines 11111111 "$SCR_SPEC2" 0 | grep -v -e 'op=probe' -e 'range=A bytes=512 '; ok_verdict; } > "$W/later.log"
TS='2026-11-21T09:00:00.000'
{ clock; card_lines 11111111 "$SCR_SPEC2" 7; ok_verdict; } > "$W/earlier.log"
TS="$TS_DEFAULT"
run twice "$W/later.log" "$W/earlier.log"
expect_eq "card censused twice: exit" "$RC" 0
expect_eq "card censused twice: one table row" "$(printf '%s\n' "$OUT" | grep -c -F '_11111111_202405')" 1
expect_has "card censused twice: warnings from the latest run" "$(row_of _11111111_202405)" "| \$00/\$00 |"
expect_has "card censused twice: the probe row the latest run lost is missing, not the earlier run's" "$(row_of _11111111_202405)" "| -/-/- | -/- | -/- | -/- |"
expect_has "card censused twice: the read the latest run lost is missing" "$(timing_row)" "| -/900/900 | - | +0.0% |"
expect_has "card censused twice: a note names the run it superseded" "$ERR" "censused in 2 vouched runs"
expect_has "card censused twice: the superseded run is named" "$ERR" "earlier.log:"
expect_has "card censused twice: the run shown is named" "$ERR" "the latest, $W/later.log:"

# ... and with equal timestamps, the later in the input wins
{ clock; card_lines 11111111 "$SCR_SPEC2" 7; ok_verdict; clock; card_lines 11111111 "$SCR_SPEC2" 3; ok_verdict; } > "$W/twice_one.log"
run twice_one "$W/twice_one.log"
expect_has "card censused twice in one log: the later block is shown" "$(row_of _11111111_202405)" "| \$03/\$00 |"
expect_has "card censused twice in one log: a note names the earlier block" "$ERR" "censused in 2 vouched runs"

# --- a failed or lost raw read is missing, never a read time or 0 -----------------------------------
{ clock
  card_lines 11111111 "$SCR_SPEC2" | grep -v -e 'op=capability' -e 'range=B bytes=32768 ' \
      | sed 's/range=A bytes=512 us=900 ok=1/range=A bytes=512 us=777 ok=0/'
  ok_verdict; } > "$W/reads.log"
run reads "$W/reads.log"
expect_eq "failed and lost reads: exit" "$RC" 0
expect_has "a failed read is not a read time" "$(timing_row)" "| -/900/900 | - | +0.0% |"
expect_has "a lost read is not 0" "$(timing_row)" "| 5000/-/5000 | - | - |"
expect_lacks "the failed read's time is not published" "$OUT" "777"
expect_has "failed and lost reads: named in a note" "$ERR" "A/512 failed (ok=0)"
expect_has "failed and lost reads: the lost one named" "$ERR" "B/32768 lost (no row"
expect_has "a lost capability row: HS is **?**" "$(row_of _11111111_202405)" "| **?** |"
expect_has "a lost capability row: warn/caps are missing, not \$00" "$(row_of _11111111_202405)" "| -/- |"

# --- a BROKEN verdict that closes no census block is named ------------------------------------------
{ clock; L "CENSUS-NOINIT: status=-20 miso_held=1 cmd0_resp=0 flush_extra=0"
  L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0"
  L "instrument BROKEN: the card did not initialize, so the census did not run"; } > "$W/noinit.log"
run noinit "$W/good.log" "$W/noinit.log"
expect_eq "BROKEN verdict with no census block: not refused" "$RC" 0
expect_has "BROKEN verdict with no census block: named in a note" "$ERR" "BROKEN verdict(s) closed no census block"
expect_has "BROKEN verdict with no census block: its log and reason" "$ERR" "noinit.log:4: instrument BROKEN: the card did not initialize"

# --- a census log from before the verdict is skipped by name, not refused ---------------------------
old_log > "$W/SD_card_census_260824-163042.log"
run old "$W/good.log" "$W/SD_card_census_260824-163042.log"
expect_eq "pre-verdict census log: the harvest is not refused" "$RC" 0
expect_has "pre-verdict census log: named in a note" "$ERR" "SD_card_census_260824-163042.log"
expect_has "pre-verdict census log: the note says it was skipped" "$ERR" "were skipped"
expect_lacks "pre-verdict census log: its card is not harvested" "$OUT" "_99999999_"
expect_has "pre-verdict census log: the good card still is" "$OUT" "_11111111_202405"
expect_lacks "pre-verdict census log: its driver version is not counted" "$ERR" "driver versions"

# ... a truncation notice in it refuses nothing, since nothing of it is harvested
{ old_log; L "CENSUS-TRUNCATED: a machine line hit the 256-byte cap"; } > "$W/SD_card_census_260824-170000.log"
run oldtrunc "$W/good.log" "$W/SD_card_census_260824-170000.log"
expect_eq "pre-verdict census log with a truncation notice: not refused" "$RC" 0
expect_has "pre-verdict census log with a truncation notice: skipped by name" "$ERR" "SD_card_census_260824-170000.log"

# ... but a newer log that lost its verdict is still refused
{ clock; card_lines 11111111 "$SCR_SPEC2"; } > "$W/unended.log"
run unended "$W/unended.log"
expect_eq "census log with a CLOCK: and no verdict: refused" "$RC" 1
expect_has "census log with a CLOCK: and no verdict: the refusal says why" "$ERR" "no verdict line"

# ... and so is one that lost its CLOCK:, its STOP and its verdict: absence is not the old form
{ card_lines 13131313 "$SCR_SPEC2" | grep -v 'STOP:'; } > "$W/lostall.log"
run lostall "$W/good.log" "$W/lostall.log"
expect_eq "census log with no CLOCK:, STOP or verdict, of the current form: refused" "$RC" 1
expect_has "census log with no CLOCK:, STOP or verdict, of the current form: the refusal says why" "$ERR" "lostall.log: census card \$03_SD32G_8.0_13131313_202405: no verdict line"
expect_lacks "census log with no CLOCK:, STOP or verdict, of the current form: not called an archive log" "$ERR" "predate the census verdict"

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
