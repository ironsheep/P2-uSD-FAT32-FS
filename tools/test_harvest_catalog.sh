#!/bin/bash
#
# test_harvest_catalog.sh -- the catalog harvester's rules, proved on fixture logs, no hardware.
#
# Usage:  tools/test_harvest_catalog.sh
#         HARVEST=<path to a harvest_catalog.sh> tools/test_harvest_catalog.sh    (to run another copy)
#
# It writes fixture logs into a scratch directory (under TMPDIR), each line carrying the timestamp and
# cog prefix a real capture has, runs the harvester on them, and checks its exit status, its tables
# and its notes. Every refusal the harvester makes has a case here that fails when the refusal is
# taken out. Cases:
#   - a census block with no census CATALOG-CARD of its own is refused with a note that names no card:
#     in a new log, after a CLOCK: line, and after a verdict whose next CLOCK: is lost
#   - a census block left open at the end of a log is refused there, not run on into the next log
#   - a capability row is skipped as an orphan, not keyed on the card before it, in a new log, after
#     a CLOCK: line and after a verdict
#   - a block never spans two cards: a census line that cannot belong to the open block refuses the
#     harvest and names its file and line. A CLOCK: line while the block has no verdict; a REG-SCR,
#     CARD-DRV or HS-VERIFY-SECTOR line after the line the census prints after it; a second capability
#     row, a second census CATALOG-CARD, a second STOP; a line after CENSUS-NOINIT, and CENSUS-NOINIT
#     anywhere but straight after CLOCK:; a line of another card= (one card's CATALOG-CARD and
#     capability row beside the next card's probe row, reads and STOP); a census block whose CLOCK:
#     line is lost
#   - a census line cut in capture (it does not end in card=<n>) is refused: a probe row cut inside
#     crc_post, a capability row cut inside caps, a CATALOG-CARD cut inside spi_hz (its rows are
#     orphans), a raw read row, and a CLOCK:, CARD-DRV, HS-VERIFY-SECTOR, STOP and cid=unread line
#   - a census CATALOG-CARD that is not whole refuses its block and its rows are orphans: cut at psn,
#     cut inside the mdt month, and with the stretch after the month lost; a PNM that holds "psn="
#     does not supply the PSN
#   - the verdict and STOP refusals: a BROKEN verdict, no STOP line, a STOP that lacks status,
#     crc_on_after_stop or hs_active_after_stop, a STOP with each of them bad; cid=unread with a BROKEN
#     verdict (its rows are orphans) and with "instrument ok"
#   - the HS cell: SD_SPEC 2 with err=0 is a decline; a valid SCR with SD_SPEC 0 is no-cmd6; an
#     all-zero REG-SCR, a damaged one, no REG-SCR line, and one whose SD_BUS_WIDTHS lacks bit 0 or
#     bit 2 are unknown; none of them is a decline; an err=0 row without hs_asked is **?**, never a
#     decline; an error with no stage line shows its own code (**<err> stage?**, **<err> untraced?**)
#   - a card censused twice is shown from its latest vouched run whole (by timestamp, whatever the
#     input order), nothing of the earlier run fills a field the latest lost, and a note names the
#     run it superseded; a card whose runs are mixed, with and without a timestamp, is refused
#   - a raw read that failed (ok=0) or whose row is lost shows -, never its time or 0, and takes no
#     part in a shift; a lost capability row shows warn/caps as -, not $00
#   - a census card that ends with no census CATALOG-CARD or row is named in a note (a BROKEN verdict
#     of a card that did not initialize, an "instrument ok" whose card lines were lost, a block with
#     no verdict, a census log of a CLOCK: line and a verdict alone); another program's verdict,
#     SD_card_identify's, SD_capacity_check's or SD_hs_load_arm's, is not
#   - the refusals outside the census: a field that is not a plain integer (and a CRC half that is
#     not), no CATALOG-CARD line, two driver versions, CENSUS-TRUNCATED in a current log, an arm=0 row
#     whose features= says DEBUG, every row of an unrecognised instrument; --capability is not refused
#     for a census block, and a harvest with the census table is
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
# TS is the timestamp each line carries; a case that orders two runs of one card sets it. CN is the
# card= the census lines end in, the card's number in its run; a case of two cards in one run sets it.
TS_DEFAULT='2026-11-21T10:00:00.000'
TS="$TS_DEFAULT"
CN=1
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
    L "CARD-DRV: sectors=62333952 max_hz=50000000 read_to_ms=100 erase_sectors=8192 csd_parsed=1 card=$CN"
    L "MBR-READ: status=0"
    L "HS-VERIFY-SECTOR: lba=0 distinct_bytes=40 card=$CN"
    [ "$psn" = NONE ] || L "CATALOG-CARD: tool=card_census drv=1.9.0 mid=\$03 pnm=SD32G prv=8.0 psn=\$$psn mdt=2024/5 sysclk=320000000 spi_hz=25000000 card=$CN"
    L "$CAP_ROW warnings=$warn caps=0 card=$CN"
    L "CATALOG-ROW: instr=census op=probe miso_held=0 cmd0_resp=1 flush_extra=0 crc_std=0/0 crc_hs=0/0 crc_post=0/0 card=$CN"
    for r in A B C; do
        L "CATALOG-ROW: instr=census op=raw_read range=$r bytes=512 us=900 ok=1 card=$CN"
        L "CATALOG-ROW: instr=census op=raw_read range=$r bytes=32768 us=5000 ok=1 card=$CN"
    done
    L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=$CN"
}
clock() { L "CLOCK: 320000000 card=$CN"; }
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

# refused <name> <reason> <log...>: the harvest of the logs is refused, and the refusal says the reason
refused() {
    local name="$1" why="$2"; shift 2
    run "$name" "$@"
    expect_eq "$name: refused" "$RC" 1
    expect_has "$name: the refusal says why" "$ERR" "$why"
}

# --- a good block is harvested (the control) ------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; } > "$W/good.log"
run good "$W/good.log"
expect_eq "good block: exit" "$RC" 0
expect_has "good block: card in the table" "$OUT" "_11111111_202405"
expect_has "good block: SD_SPEC 2, err=0 is a decline" "$(row_of _11111111_202405)" "| decline |"
expect_has "good block: its read times" "$(timing_row)" "| 900/900/900 | +0.0% | +0.0% | 5000/5000/5000 |"
expect_lacks "good block: no superseded note" "$ERR" "vouched runs"
expect_lacks "good block: no note of a census card missing" "$ERR" "ended with no census"

# --- a block without its own CATALOG-CARD, in a new log --------------------------------------------
{ card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/cardless.log"
run newfile "$W/good.log" "$W/cardless.log"
expect_eq "cardless block in a new log: refused" "$RC" 1
expect_has "cardless block in a new log: the refusal names no card" "$ERR" "cardless.log: census card (no census CATALOG-CARD line)"

# --- a block without its own CATALOG-CARD, after a CLOCK: line in the same log ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; clock; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/clock.log"
refused clock "census rows with no census CATALOG-CARD line" "$W/clock.log"
expect_has "cardless block after CLOCK: the refusal names no card" "$ERR" "census card (no census CATALOG-CARD line)"

# --- a block without its own CATALOG-CARD after a verdict, its CLOCK: line lost ---------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; card_lines NONE "$SCR_SPEC2" 7; ok_verdict; } > "$W/verdict.log"
refused verdict "census rows with no census CATALOG-CARD line" "$W/verdict.log"
expect_has "cardless block after a verdict: the refusal names no card" "$ERR" "census card (no census CATALOG-CARD line)"

# --- a block left open at the end of a log does not run on into the next ---------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; } > "$W/open1.log"
{ clock; card_lines 12121212 "$SCR_SPEC2"; ok_verdict; } > "$W/open2.log"
run open "$W/open1.log" "$W/open2.log"
expect_eq "open block at the end of a log: refused" "$RC" 1
expect_has "open block at the end of a log: refused there" "$ERR" "open1.log: census card \$03_SD32G_8.0_11111111_202405: no verdict line"
expect_lacks "open block at the end of a log: the next log is its own block" "$ERR" "open2.log"

# --- a capability row is never keyed on the card before it ------------------------------------------
{ L "$SPEED_CARD"; L "$SPEED_ROW"; } > "$W/speed.log"
{ L "$SPEED_ROW"; } > "$W/rowonly.log"
run rowonly --capability "$W/speed.log" "$W/rowonly.log"
expect_has "capability row in a new log with no CATALOG-CARD: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"
expect_has "capability row in a new log with no CATALOG-CARD: the card before it is tabulated" "$OUT" "Card capability (random access)"

{ L "$SPEED_CARD"; L "$SPEED_ROW"; L "CLOCK: 320000000"; L "$SPEED_ROW"; } > "$W/rowclock.log"
run rowclock --capability "$W/rowclock.log"
expect_has "capability row after a CLOCK: line: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"

{ L "$SPEED_CARD"; L "$SPEED_ROW"; ok_verdict; L "$SPEED_ROW"; } > "$W/rowverdict.log"
run rowverdict --capability "$W/rowverdict.log"
expect_has "capability row after a verdict: skipped as an orphan" "$ERR" "1 CATALOG-ROW line(s)"

# --- a block never spans two cards ------------------------------------------------------------------
# The continuous build: card 1 lost its verdict and card 2 its CLOCK:, CATALOG-CARD and rows. Card 2's
# REG-SCR, CARD-DRV, HS-VERIFY-SECTOR and STOP survive, and must not be read into card 1's block.
{ clock; card_lines 11111111 "$SCR_SPEC2"
  CN=2; L "REG-SCR: $SCR_SPEC0"
  L "CARD-DRV: unknown sectors=0 max_hz=unknown read_to_ms=unknown erase_sectors=unknown csd_parsed=0 probe_status=-6 card=$CN"
  L "HS-VERIFY-SECTOR: lba=0 distinct_bytes=1 card=$CN"
  L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=$CN"
  ok_verdict; CN=1; } > "$W/span_a.log"
refused span_a "the REG-SCR line at $W/span_a.log:16 is one the census prints before the STOP line" "$W/span_a.log"
expect_has "next card's lines after STOP: a block boundary was lost" "$ERR" "a block boundary was lost"

# One loss from card 1's probe row through card 2's capability row: every op is there once, in print
# order, so only card= tells the two cards apart.
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed -n '1,/op=capability/p'
  CN=2; card_lines 22222222 "$SCR_SPEC2" | sed -n '/op=probe/,$p'
  ok_verdict; CN=1; } > "$W/span_b.log"
refused span_b "the probe row line at $W/span_b.log:8 is of census card=2, and the block is of card=1" "$W/span_b.log"

# The same card number on both sides of a lost boundary (the program restarted mid-capture, or two
# one-shot runs in one file): the print order alone must refuse each kind the harvest reads.
{ clock; card_lines 11111111 "$SCR_SPEC2"; L "REG-SCR: $SCR_SPEC0"; ok_verdict; } > "$W/late_scr.log"
refused late_scr "the REG-SCR line at $W/late_scr.log:16 is one the census prints before the STOP line" "$W/late_scr.log"

{ clock; card_lines 11111111 "$SCR_SPEC2" | sed -n '1,/CATALOG-CARD/p'
  L "CARD-DRV: unknown sectors=0 max_hz=unknown read_to_ms=unknown erase_sectors=unknown csd_parsed=0 probe_status=-6 card=$CN"
  card_lines 11111111 "$SCR_SPEC2" | sed -n '/op=capability/,$p'; ok_verdict; } > "$W/late_drv.log"
refused late_drv "the CARD-DRV line at $W/late_drv.log:7 is one the census prints before the CATALOG-CARD line" "$W/late_drv.log"

{ clock; card_lines 11111111 "$SCR_SPEC2" | sed -n '1,/op=capability/p'
  L "HS-VERIFY-SECTOR: lba=0 distinct_bytes=1 card=$CN"
  card_lines 11111111 "$SCR_SPEC2" | sed -n '/op=probe/,$p'; ok_verdict; } > "$W/late_hsv.log"
refused late_hsv "the HS-VERIFY-SECTOR line at $W/late_hsv.log:8 is one the census prints before the capability row line" "$W/late_hsv.log"

# a bad STOP, then a good one: the second must not stand for the first
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/STOP: status=0 /STOP: status=-1 /'
  L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=$CN"; ok_verdict; } > "$W/two_stop.log"
refused two_stop "a second STOP line in one census block, at $W/two_stop.log:16" "$W/two_stop.log"

# a second capability row in one block, straight after the first
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed '/op=capability/{p;s/warnings=0/warnings=7/;}'; ok_verdict; } > "$W/dup.log"
refused dup "a second capability row line in one census block" "$W/dup.log"

# a second census CATALOG-CARD in one block, straight after the first
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed '/CATALOG-CARD/{p;s/psn=\$11111111/psn=$12121212/;}'; ok_verdict; } > "$W/two_card.log"
refused two_card "a second CATALOG-CARD line in one census block, at $W/two_card.log:7" "$W/two_card.log"

# a CLOCK: line while the block has no verdict
{ clock; card_lines 11111111 "$SCR_SPEC2"; clock; card_lines 12121212 "$SCR_SPEC2"; ok_verdict; } > "$W/two_clock.log"
refused two_clock "the CLOCK: line at $W/two_clock.log:16 starts the next card while this block has no verdict" "$W/two_clock.log"
expect_has "CLOCK: with a block open: the open block is named" "$ERR" "census card \$03_SD32G_8.0_11111111_202405"

# CENSUS-NOINIT anywhere but straight after CLOCK:, and a census line after it
{ clock; card_lines 11111111 "$SCR_SPEC2"; L "CENSUS-NOINIT: status=-20 probe=stale"; ok_verdict; } > "$W/late_noinit.log"
refused late_noinit "the CENSUS-NOINIT line at $W/late_noinit.log:16 is not straight after the CLOCK: line" "$W/late_noinit.log"
{ clock; L "CENSUS-NOINIT: status=-20 probe=stale"; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; } > "$W/after_noinit.log"
refused after_noinit "the REG-SCR line at $W/after_noinit.log:3 follows CENSUS-NOINIT" "$W/after_noinit.log"

# a census block whose CLOCK: line is lost, after a block that ended well
{ clock; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; card_lines 12121212 "$SCR_SPEC2"; ok_verdict; } > "$W/noclock.log"
refused noclock "its CLOCK: line is lost" "$W/noclock.log"
expect_has "a block with no CLOCK: line: the card is named" "$ERR" "census card \$03_SD32G_8.0_12121212_202405"

# --- a census line cut in capture ------------------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/crc_post=0\/0 card=1$/crc_post=12\/1/'; ok_verdict; } > "$W/cut_probe.log"
refused cut_probe "the probe row line at $W/cut_probe.log:8 does not end in card=<n>" "$W/cut_probe.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/caps=0 card=1$/caps=1/'; ok_verdict; } > "$W/cut_caps.log"
refused cut_caps "the capability row line at $W/cut_caps.log:7 does not end in card=<n>" "$W/cut_caps.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/spi_hz=25000000 card=1$/spi_hz=2500/'; ok_verdict; } > "$W/cut_spi.log"
refused cut_spi "the CATALOG-CARD line at $W/cut_spi.log:6 does not end in card=<n>" "$W/cut_spi.log"
expect_has "CATALOG-CARD cut inside spi_hz: its rows are orphans, not keyed" "$ERR" "note: 8 CATALOG-ROW line(s)"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/range=B bytes=32768 us=5000 ok=1 card=1$/range=B bytes=32768 us=5000 ok=1/'; ok_verdict; } > "$W/cut_read.log"
refused cut_read "the raw_read range=B bytes=32768 row line at $W/cut_read.log:12 does not end in card=<n>" "$W/cut_read.log"
{ L "CLOCK: 3200"; card_lines 11111111 "$SCR_SPEC2"; ok_verdict; } > "$W/cut_clock.log"
refused cut_clock "the CLOCK: line at $W/cut_clock.log:1 does not end in card=<n>" "$W/cut_clock.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/csd_parsed=1 card=1$/csd_parsed=1/'; ok_verdict; } > "$W/cut_drv.log"
refused cut_drv "the CARD-DRV line at $W/cut_drv.log:3 does not end in card=<n>" "$W/cut_drv.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/distinct_bytes=40 card=1$/distinct_bytes=4/'; ok_verdict; } > "$W/cut_hsv.log"
refused cut_hsv "the HS-VERIFY-SECTOR line at $W/cut_hsv.log:5 does not end in card=<n>" "$W/cut_hsv.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/hs_active_after_stop=0 card=1$/hs_active_after_stop=0/'; ok_verdict; } > "$W/cut_stop.log"
refused cut_stop "the STOP line at $W/cut_stop.log:15 does not end in card=<n>" "$W/cut_stop.log"

# --- a census CATALOG-CARD that is not whole ------------------------------------------------------
# Cut at psn: the refusal names no card, and the rows are skipped as orphans, never keyed on the cut
# card (the orphan note is printed before the refusal ends the harvest).
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/psn=\$11111111 mdt=2024\/5 .*/psn=$111/'; ok_verdict; } > "$W/cut.log"
run cut "$W/good.log" "$W/cut.log"
expect_eq "cut CATALOG-CARD: refused" "$RC" 1
expect_has "cut CATALOG-CARD: the refusal says why" "$ERR" "is not whole"
expect_has "cut CATALOG-CARD: the refusal names no card" "$ERR" "census card (CATALOG-CARD line not whole)"
expect_has "cut CATALOG-CARD: its rows are orphans, not keyed" "$ERR" "note: 8 CATALOG-ROW line(s)"

# Cut inside the mdt month, "mdt=2024/1" of a November card: the month has the form of a month
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/mdt=2024\/5 .*/mdt=2024\/1/'; ok_verdict; } > "$W/cut_mdt.log"
refused cut_mdt "is not whole" "$W/cut_mdt.log"
expect_has "CATALOG-CARD cut inside the month: its rows are orphans" "$ERR" "note: 8 CATALOG-ROW line(s)"
# ... and with only the stretch after the month lost, so the line still ends in card=
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/mdt=2024\/5 sysclk=320000000 spi_hz=25000000 card=1/mdt=2024\/1 card=1/'; ok_verdict; } > "$W/drop_mdt.log"
refused drop_mdt "is not whole" "$W/drop_mdt.log"
expect_has "CATALOG-CARD that lost what follows the month: its rows are orphans" "$ERR" "note: 8 CATALOG-ROW line(s)"

# --- a PNM that holds "psn=" does not supply the PSN ------------------------------------------------
{ clock; card_lines 12345678 "$SCR_SPEC2" | sed 's/pnm=SD32G/pnm=psn=1/'; ok_verdict; } > "$W/pnm.log"
run pnm "$W/pnm.log"
expect_eq "PNM holding psn=: exit" "$RC" 0
expect_has "PNM holding psn=: the PSN is the psn field" "$OUT" "_12345678_202405"

# --- the verdict and the STOP line ------------------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2"; L "instrument BROKEN: the CID or the SCR could not be read"; } > "$W/broken.log"
refused broken "its verdict at $W/broken.log:16 is \"instrument BROKEN: the CID or the SCR could not be read\"" "$W/broken.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | grep -v 'STOP:'; ok_verdict; } > "$W/nostop.log"
refused nostop "no STOP line" "$W/nostop.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/ hs_active_after_stop=0//'; ok_verdict; } > "$W/stopfield.log"
refused stopfield "the STOP line lacks status, crc_on_after_stop or hs_active_after_stop" "$W/stopfield.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/ crc_on_after_stop=0//'; ok_verdict; } > "$W/stopfield_crc.log"
refused stopfield_crc "the STOP line lacks status, crc_on_after_stop or hs_active_after_stop" "$W/stopfield_crc.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/STOP: status=0 /STOP: status= /'; ok_verdict; } > "$W/stopfield_status.log"
refused stopfield_status "the STOP line lacks status, crc_on_after_stop or hs_active_after_stop" "$W/stopfield_status.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/STOP: status=0 /STOP: status=-1 /'; ok_verdict; } > "$W/stopstatus.log"
refused stopstatus "stop() handed the card back badly: status=-1 crc_on_after_stop=0 hs_active_after_stop=0" "$W/stopstatus.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/crc_on_after_stop=0/crc_on_after_stop=1/'; ok_verdict; } > "$W/stopcrc.log"
refused stopcrc "stop() handed the card back badly: status=0 crc_on_after_stop=1 hs_active_after_stop=0" "$W/stopcrc.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/hs_active_after_stop=0/hs_active_after_stop=1/'; ok_verdict; } > "$W/stophs.log"
refused stophs "stop() handed the card back badly: status=0 crc_on_after_stop=0 hs_active_after_stop=1" "$W/stophs.log"

# cid=unread: the census prints a BROKEN verdict, and the rows are orphans
UNREAD='CATALOG-CARD: tool=card_census drv=1.9.0 cid=unread sysclk=320000000 spi_hz=25000000 card=1'
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed "s/CATALOG-CARD: .*/$UNREAD/"; L "instrument BROKEN: the CID or the SCR could not be read"; } > "$W/unread.log"
refused unread "census card (CID unread): its verdict" "$W/unread.log"
expect_has "cid=unread: its rows are orphans" "$ERR" "note: 8 CATALOG-ROW line(s)"
# ... and the same with "instrument ok", which no census prints after an unread CID
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed "s/CATALOG-CARD: .*/$UNREAD/"; ok_verdict; } > "$W/unread_ok.log"
refused unread_ok "its CATALOG-CARD says cid=unread, so it names no card, and yet its verdict" "$W/unread_ok.log"
# ... and a cid=unread line cut in capture
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed "s/CATALOG-CARD: .*/${UNREAD% card=1}/"; ok_verdict; } > "$W/unread_cut.log"
refused unread_cut "the CATALOG-CARD line at $W/unread_cut.log:6 does not end in card=<n>" "$W/unread_cut.log"

# --- the HS cell: a valid SCR with SD_SPEC 0 is no-cmd6; an SCR not read, damaged or failing the
# SD_BUS_WIDTHS check (bits 0 and 2, which every card that meets the specification sets) is unknown;
# none of them is a decline ---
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

# ... and an error with no stage line shows the code the row holds, never another
{ clock; card_lines 91000000 "$SCR_SPEC2" | sed 's/hs_err=0 /hs_err=-6 /; s/hs_traced=1 /hs_traced=0 /'; ok_verdict
  clock; card_lines 92000000 "$SCR_SPEC2" | sed 's/hs_err=0 /hs_err=-6 /'; ok_verdict; } > "$W/nostage.log"
run nostage "$W/nostage.log"
expect_eq "an error with no stage line: exit" "$RC" 0
expect_has "an untraced build's error: its own code, stage unknown" "$(row_of _91000000_202405)" "| **-6 stage?** |"
expect_has "a traced build's error with no stage line: its own code" "$(row_of _92000000_202405)" "| **-6 untraced?** |"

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

# ... and a card whose runs are mixed, with a timestamp and without, cannot be put in order: runs at
# 11:00, with none, and at 09:00, in that input order, would otherwise show the 09:00 run
TS='2026-11-21T11:00:00.000'
{ clock; card_lines 11111111 "$SCR_SPEC2" 1; ok_verdict; } > "$W/mixed_a.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" 2 | sed '/CATALOG-CARD/s/^\[[^]]*\] //'; ok_verdict; } > "$W/mixed_b.log"
TS='2026-11-21T09:00:00.000'
{ clock; card_lines 11111111 "$SCR_SPEC2" 3; ok_verdict; } > "$W/mixed_c.log"
TS="$TS_DEFAULT"
refused mixed "its vouched runs cannot be put in order" "$W/mixed_a.log" "$W/mixed_b.log" "$W/mixed_c.log"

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

# --- a census card that ends with no census CATALOG-CARD or row is named; another program's verdict is not
{ clock; L "CENSUS-NOINIT: status=-20 miso_held=1 cmd0_resp=0 flush_extra=0"
  L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=$CN"
  L "instrument BROKEN: the card did not initialize, so the census did not run"; } > "$W/noinit.log"
run noinit "$W/good.log" "$W/noinit.log"
expect_eq "census card that did not initialize: not refused" "$RC" 0
expect_has "census card that did not initialize: named in a note" "$ERR" "census card(s) ended with no census CATALOG-CARD or row"
expect_has "census card that did not initialize: its log, line and verdict" "$ERR" "noinit.log:4: instrument BROKEN: the card did not initialize"

{ clock; L "REG-SCR: $SCR_SPEC2"
  L "CARD-DRV: sectors=62333952 max_hz=50000000 read_to_ms=100 erase_sectors=8192 csd_parsed=1 card=$CN"
  L "STOP: status=0 crc_on_after_stop=0 hs_active_after_stop=0 card=$CN"; ok_verdict; } > "$W/lostcard.log"
{ clock; L "CENSUS-NOINIT: status=-20 probe=stale"; } > "$W/noinit_open.log"
run lostcard "$W/good.log" "$W/lostcard.log" "$W/noinit_open.log"
expect_eq "census card with its card lines lost, and one with no verdict: not refused" "$RC" 0
expect_has "an instrument ok whose card lines were lost: named in a note" "$ERR" "lostcard.log:5: instrument ok"
expect_has "a census block with no verdict and no card: named by where it began" "$ERR" "noinit_open.log:1: no verdict line before the log ends"

{ L "CLOCK: 320000000"; L "REG-SCR: $SCR_SPEC2"
  L "CATALOG-CARD: tool=card_identify drv=1.9.0 mid=\$03 pnm=SD32G prv=8.0 psn=\$11111111 mdt=2024/5 sysclk=320000000 spi_hz=25000000"
  L "STOP: status=0 crc_on_after_stop=0"
  L "instrument BROKEN: clock is not the one this program asks for"; } > "$W/identify.log"
{ L "CLOCK: 320000000"; L "instrument BROKEN: a probe read failed 5"; } > "$W/capacity.log"
{ L "CLOCK: 320000000"; L "CARD: psn=00000F14 build=sd+raw+speed"
  L "[do_attempt_high_speed] Baseline read FAILED"
  L "HS-NEGOTIATE: ok=0 err=-6 active=0 spi_hz=25000000"
  L "instrument BROKEN: high speed was not negotiated"; } > "$W/loadarm.log"
run others "$W/good.log" "$W/identify.log" "$W/capacity.log" "$W/loadarm.log"
expect_eq "other programs' BROKEN verdicts: not refused" "$RC" 0
expect_lacks "other programs' BROKEN verdicts: not named as census cards" "$ERR" "ended with no census"
expect_lacks "SD_card_identify's verdict: not named" "$ERR" "identify.log"
expect_lacks "SD_capacity_check's verdict: not named" "$ERR" "capacity.log"
expect_lacks "SD_hs_load_arm's verdict: not named" "$ERR" "loadarm.log"
expect_has "other programs' logs beside it: the census card is still tabulated" "$OUT" "_11111111_202405"

# a census log that kept only its CLOCK: line and its verdict is still the census's: its card= says so
{ clock; ok_verdict; } > "$W/clockonly.log"
run clockonly "$W/good.log" "$W/clockonly.log"
expect_eq "a census log of a CLOCK: line and a verdict: not refused" "$RC" 0
expect_has "a census log of a CLOCK: line and a verdict: named in a note" "$ERR" "clockonly.log:2: instrument ok"

# --- the refusals outside the census -----------------------------------------------------------------
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/warnings=0 /warnings=2_5 /'; ok_verdict; } > "$W/grouped.log"
refused grouped "field warnings=\"2_5\" is not a plain integer" "$W/grouped.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/crc_std=0\/0/crc_std=1x\/0/'; ok_verdict; } > "$W/crchalf.log"
refused crchalf "its half \"1x\" is not a plain integer" "$W/crchalf.log"
{ clock; card_lines 11111111 "$SCR_SPEC2" | sed 's/crc_hs=0\/0/crc_hs=0\/0\/3/'; ok_verdict; } > "$W/crcthree.log"
refused crcthree "field crc_hs=\"0/0/3\" is not a pair of plain integers" "$W/crcthree.log"

refused nocard "No CATALOG-CARD lines found. Were these" "$W/noinit.log"
old_log > "$W/SD_card_census_260824-101010.log"
refused oldonly "No CATALOG-CARD lines found outside the skipped census logs" "$W/SD_card_census_260824-101010.log"

{ L "${SPEED_CARD/drv=1.9.0/drv=1.8.0}"; L "$SPEED_ROW"; } > "$W/speed18.log"
refused versions "rows span 2 driver versions" "$W/good.log" "$W/speed18.log"

{ clock; card_lines 11111111 "$SCR_SPEC2"; L "CENSUS-TRUNCATED: a machine line hit the 256-byte cap"; ok_verdict; } > "$W/trunc.log"
refused trunc "1 machine line(s) reported themselves TRUNCATED" "$W/good.log" "$W/trunc.log"

{ L "$SPEED_CARD"; L "${SPEED_ROW/features=0/features=64}"; } > "$W/armdebug.log"
refused armdebug "1 row(s) label themselves arm=0 (CATALOG) while features= says" "$W/armdebug.log"

{ L "$SPEED_CARD"; L "CATALOG-ROW: instr=bogus op=x kbps=1"; } > "$W/bogus.log"
refused bogus "every row carried an unrecognised instrument" "$W/bogus.log"

# --capability is not refused for a census block the census did not vouch for; a harvest with the
# census table is
run caponly --capability "$W/speed.log" "$W/broken.log"
expect_eq "--capability beside a refused census block: exit" "$RC" 0
expect_has "--capability beside a refused census block: the capability table" "$OUT" "Card capability (random access)"
refused capall "census card block(s) the census did not vouch for" "$W/speed.log" "$W/broken.log"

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
refused unended "no verdict line" "$W/unended.log"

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
