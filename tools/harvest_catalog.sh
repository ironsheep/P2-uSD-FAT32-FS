#!/usr/bin/env bash
#
# harvest_catalog.sh — turn sweep transcripts into catalog table rows.
#
# WHY THIS EXISTS. Catalog numbers were transcribed from transcripts by hand for
# the project's whole history, and the documents show what that produces: three
# different row labels across eras for the same measurement, and six cards whose
# measured data never reached the summary table at all. Both instruments now emit
# fixed-shape CATALOG-CARD / CATALOG-ROW lines; this reads them back.
#
# The two tables are NEVER merged. SD_speed_characterize measures the CARD (random
# single-sector reads, which pay full internal seek latency on every operation and
# spread cards ~38x); SD_performance_benchmark measures the DRIVER (sequential and
# file traffic, where the bus does the limiting and cards nearly converge). A row
# from one compared against a row from the other shows a large gain or loss that is
# purely an instrument change. That confusion is exactly what the old single mixed
# table caused, and keeping them apart is the whole point of the two-table format.
#
# Usage:
#   ./harvest_catalog.sh logs/*.log            # every table the logs hold: census, capability, throughput
#   ./harvest_catalog.sh --census logs/*.log
#   ./harvest_catalog.sh --capability logs/*.log
#   ./harvest_catalog.sh --throughput logs/*.log
#
# Some sets of logs are refused, by design (exit 1, no table):
#   - rows from two driver versions;
#   - a field that is not a plain integer;
#   - a machine line that reported itself truncated (CENSUS-TRUNCATED), outside a skipped archive log;
#   - an arm=0 (CATALOG) capability row whose features= says SD_INCLUDE_DEBUG is compiled in;
#   - no CATALOG-CARD line at all, or rows that all carry an unrecognised instrument;
#   - a census block the census did not vouch for, one whose lines are not one card's in the order
#     the census prints them, one holding a census line cut in capture, or a card whose vouched runs
#     cannot be put in order (see the census section in the awk program), but only by a harvest
#     that includes the census table: --capability and --throughput are not refused for one.
# A census log from before the census printed a verdict is skipped by name with a note, never
# refused and never harvested: nothing in it says whether the census vouched for its rows. It is
# recognised by the form of its era (below), never by what it lacks alone.
#
# A card censused more than once gets its census row from one whole run, the latest that the
# census vouched for, and a note names the runs it superseded. Nothing of an earlier run fills in
# a field the latest one lost: a lost field reads as missing.
#
# Output is GitHub-flavoured Markdown, ready to paste under the matching heading
# in DOCs/cards/CARD-CATALOG.md. It prints the driver version banner separately and
# refuses to emit a mixed-version table -- a table whose rows came from two drivers
# cannot state its provenance in one banner, which is the format's core promise.
#
# Deliberately bash 3.2 compatible: macOS ships bash 3.2 and this runs at the bench.

set -uo pipefail

WANT_CAPABILITY=1
WANT_THROUGHPUT=1
WANT_CENSUS=1

case "${1:-}" in
    --capability) WANT_CAPABILITY=1; WANT_THROUGHPUT=0; WANT_CENSUS=0; shift ;;
    --throughput) WANT_CAPABILITY=0; WANT_THROUGHPUT=1; WANT_CENSUS=0; shift ;;
    --census)     WANT_CAPABILITY=0; WANT_THROUGHPUT=0; WANT_CENSUS=1; shift ;;
    -h|--help)
        echo "Usage: $0 [--capability|--throughput|--census] <log>..."
        exit 0 ;;
esac

if [[ $# -eq 0 ]]; then
    echo "Usage: $0 [--capability|--throughput|--census] <log>..." >&2
    exit 2
fi

# --- PSN -> human card name -------------------------------------------------
# The harvested tables were keyed on silicon and PSN alone, which is correct and
# unreadable: "$AD_USD00_2.0_35841E2E_202312" tells you nothing about which card is on
# the bench. Named in four consecutive bench hand-backs as blocking Phase 4.
#
# The name comes from the card records, because it cannot come from the card: as
# CARD-LABELS.md states, NO FIELD READABLE FROM A CARD IDENTIFIES ITS LABEL -- the
# relationship between printed label and silicon is many-to-many in both directions in
# this drawer. So the record is the only authority, and a card with no record gets no
# name rather than a guessed one.
#
# *** EXTRACT THE PSN FROM `**Unique ID:**`, NEVER BY GREPPING FOR A SERIAL. *** A naive
# first-match grep was tried once and returned a CROSS-REFERENCED serial from another
# card's comparison table (gigastone-astc-64gb: own PSN 00000F14, grep returned
# $0001_B9D5). Unique ID is MID_PNM_PRV_PSN_MDT, so the PSN is field 4.
CARD_DIR="$(cd "$(dirname "$0")/.." && pwd)/DOCs/cards"
NAME_MAP="$(mktemp)"
OLD_CENSUS="$(mktemp)"
CENSUS_LOGS="$(mktemp)"
trap 'rm -f "$NAME_MAP" "$OLD_CENSUS" "$CENSUS_LOGS"' EXIT
if [[ -d "$CARD_DIR" ]]; then
    for _rec in "$CARD_DIR"/*.md; do
        [[ -f "$_rec" ]] || continue
        case "$(basename "$_rec")" in
            # A re-certification record is the SAME physical unit measured later -- a
            # different axis, not a second card. It legitimately shares a PSN, so it must
            # not look like the collision check below.
            *-recert-*) continue ;;
            # The template's placeholder PSN would otherwise enter the map as a card.
            *TEMPLATE*|*template*) continue ;;
        esac
        _uid=$(grep -m1 '^\*\*Unique ID:\*\*' "$_rec" | sed -E 's/.*`([^`]*)`.*/\1/')
        [[ -n "$_uid" ]] || continue
        _psn=$(echo "$_uid" | awk -F_ '{print $4}' | tr -d '$' | tr 'a-f' 'A-F')
        [[ -n "$_psn" ]] || continue
        case "$_psn" in *[!0-9A-F]*) continue ;; esac      # placeholders like [SEriAl]
        _name=$(grep -m1 '^# Card:' "$_rec" | sed -E 's/^# Card:[[:space:]]*//')
        [[ -n "$_name" ]] || _name=$(basename "$_rec" .md)
        printf '%s\t%s\t%s\n' "$_psn" "$_name" "$(basename "$_rec")" >> "$NAME_MAP"
    done

    # *** DUPLICATE-PSN CHECK -- FREE, AND WE HAVE BEEN WATCHING FOR THIS. ***
    # The roster is KEYED on PSN, so permission is a PSN question. If two DIFFERENT
    # physical units ever share one, PSN stops being a unique key and every card in that
    # pair needs a second discriminator (capacity, MDT, measured behaviour). Plausible and
    # never yet observed: several units here carry naive-counter-shaped serials
    # ($0000_01C7, $0000_01C9, $0000_01F4, $0000_03FB). A pair bought together and
    # manufactured consecutively is the likeliest population to trip it.
    # This is a FINDING, not tidy-up -- so it is loud, and it does not guess which name wins.
    _dupes=$(cut -f1 "$NAME_MAP" | sort | uniq -d)
    if [[ -n "$_dupes" ]]; then
        echo "" >&2
        echo "*** DUPLICATE PSN ACROSS DISTINCT CARD RECORDS ***" >&2
        echo "PSN is the roster key. Two units sharing one means it is no longer unique," >&2
        echo "and both need a second discriminator before either can be trusted." >&2
        for _d in $_dupes; do
            echo "  PSN \$$_d:" >&2
            awk -F'\t' -v d="$_d" '$1 == d' "$NAME_MAP" | while IFS=$'\t' read -r _p _n _f; do
                echo "      $_f  ->  $_n" >&2
            done
        done
        echo "" >&2
    fi
fi

# --- census logs from before the census printed a verdict ---------------------------------------
# The census printed no CLOCK:, STOP or verdict line before the verdict was added, and its
# capability row then went straight from hs_ok to hs_err (hs_asked was added after the verdict,
# so a capability row that carries it is of the current era; the 2026-08-24 archive in tools/logs
# is all of the old form). A log is of the old era only
# when it SHOWS that form: a census capability row "op=capability hs_ok=<n> hs_err=", no census
# capability row with hs_asked=, and none of the lines the census has printed since (CLOCK:, STOP,
# the verdict). Its rows were never vouched for, so they are not harvested; and refusing the whole
# harvest over it would make every set of logs that includes the archive unharvestable. So such a
# log is named here and the awk program skips its census lines, CATALOG-CARD and CENSUS-TRUNCATED
# included (its driver version takes no part in the one-version check).
#
# ABSENCE ALONE NEVER MAKES A LOG AN ARCHIVE LOG. A current census log that lost its CLOCK:, STOP
# and verdict lines in capture, or whose capability row was lost with them, does not show the old
# form; it is judged as a current log, and its open block refuses the harvest.
for _log in "$@"; do
    [[ -f "$_log" ]] || continue
    if grep -Eq 'instr=census op=capability hs_ok=[^ ]+ hs_err=' "$_log" && \
       ! grep -Eq 'instr=census op=capability .*hs_asked=' "$_log" && \
       ! grep -Eq '(^|[[:space:]])(CLOCK: [0-9]|STOP: status=|instrument (ok|BROKEN))' "$_log"; then
        printf '%s\n' "$_log" >> "$OLD_CENSUS"
    fi
done

# --- which logs are the census's -----------------------------------------------------------------
# SD_card_identify prints CLOCK:, REG-SCR and STOP lines, SD_capacity_check and SD_hs_load_arm print
# CLOCK: lines, any program that negotiates high speed in a build with SD_DBG_HSPEED carries the
# driver's high-speed trace, and they and many other programs (the regression suites, the probes)
# print an "instrument ok" or "instrument BROKEN" verdict, so none of those lines says that the
# census printed it. A log is a census log when it
# holds a line that only the census prints: CARD-DRV:, HS-VERIFY-SECTOR:, CENSUS-NOINIT:,
# CENSUS-TRUNCATED:, a CATALOG-CARD of tool=card_census, a CATALOG-ROW of instr=census, a STOP line
# with hs_active_after_stop=, or a CLOCK: or STOP line that ends in card=<n>. The census rules of the
# awk program act in a census log only; another program's lines there take no part in a census
# block, and its verdict is never counted as a census card's.
for _log in "$@"; do
    [[ -f "$_log" ]] || continue
    if grep -Eq '(^|[[:space:]])(CARD-DRV:|HS-VERIFY-SECTOR:|CENSUS-NOINIT:|CENSUS-TRUNCATED:)|tool=card_census|instr=census|hs_active_after_stop=|(^|[[:space:]])(CLOCK: [0-9]+|STOP: status=.*) card=[0-9]' "$_log"; then
        printf '%s\n' "$_log" >> "$CENSUS_LOGS"
    fi
done

awk -v want_cap="$WANT_CAPABILITY" -v want_thr="$WANT_THROUGHPUT" -v want_cen="$WANT_CENSUS" -v namemap="$NAME_MAP" -v oldcensus="$OLD_CENSUS" -v censuslogs="$CENSUS_LOGS" '
BEGIN {
    # PSN -> name, loaded from the card records. A PSN with no record resolves to "-"
    # rather than to a guess: an unnamed row is a record we owe, and it should read that
    # way instead of quietly inheriting the name of a neighbouring row.
    if (namemap != "") {
        while ((getline _line < namemap) > 0) {
            # PSN <TAB> name <TAB> source-file. Take field 2 only -- the filename is
            # carried for the duplicate-PSN report, not for display.
            _n = split(_line, _f, "\t")
            if (_n >= 2) cardname[_f[1]] = _f[2]
        }
        close(namemap)
    }
    # The census logs the shell named as from before the census verdict, one path a line.
    if (oldcensus != "") {
        while ((getline _line < oldcensus) > 0) old_census[_line] = 1
        close(oldcensus)
    }
    # The census logs the shell named (a line only the census prints is in them), one path a line.
    if (censuslogs != "") {
        while ((getline _line < censuslogs) > 0) census_log[_line] = 1
        close(censuslogs)
    }
    # Where each census line the harvest reads stands in the order the census prints one card (see
    # the census section below). The driver trace may print several lines; every other kind, one.
    S_CLOCK = 1; S_SCR = 2; S_DRV = 3; S_HSV = 4; S_TRACE = 5; S_CARD = 6
    S_CAP = 7; S_PROBE = 8; S_STOP = 15
    read_slot["A_512"] = 9;  read_slot["A_32768"] = 10
    read_slot["B_512"] = 11; read_slot["B_32768"] = 12
    read_slot["C_512"] = 13; read_slot["C_32768"] = 14
    # Every value a census block carries from its rows into the table, by name: the capability row
    # (with the high-speed stage the trace gave before it), the probe row, and the six raw reads.
    n_cen_fields = split("hs_ok hs_asked hs_err hs_active hs_traced hs_hz perm_wp tmp_wp warnings caps stage switched " \
                         "miso resp flush crcRstd crcMstd crcRhs crcMhs crcRpost crcMpost", cen_fields, " ")
    n_reads = split("A_512 A_32768 B_512 B_32768 C_512 C_32768", read_names, " ")
    for (_i = 1; _i <= n_reads; _i++) {
        cen_fields[++n_cen_fields] = "us_" read_names[_i]
        cen_fields[++n_cen_fields] = "ok_" read_names[_i]
    }
}

function nameof(psn_hex,    up) {
    up = toupper(psn_hex)
    gsub(/\$/, "", up)
    return (up in cardname) ? cardname[up] : "-"
}

function rate(lo, hi) {
    # One run prints a number; several print the RANGE they spanned. Never an
    # average -- see the aggregation comment above. A range that collapses to one
    # value is printed as that value, so a stable measurement reads cleanly.
    if (lo == hi) return sprintf("%d KB/s", lo)
    return sprintf("%d-%d KB/s", lo, hi)
}

function crcstate(prev, raw) {
    # Combine one row`s crc_val into the running state for this cell.
    #
    # THREE STATES, NOT TWO, AND THE DISTINCTION MATTERS. A missing field means the
    # log predates the CRC emitters and says NOTHING about CRC health. A
    # crc_val of 0 means the driver skipped validation entirely -- the counterfeit
    # asdfg class sends idle filler in the CRC slot -- so that card scores zero
    # retries BY CONSTRUCTION, not by health. Rendering either of those as "0" would
    # let the catalog claim clean CRC integrity for cards we know were never checked.
    # Precedence is absent > off > on: the least-informative row governs the cell.
    if (prev == "absent" || raw == "") return "absent"
    if (prev == "off" || raw == "0")   return "off"
    return "on"
}

function crccell(state, r, m) {
    # Render the CRC health cell. A mismatch is bolded because a mismatch is the
    # attention-worthy event; retries alone mean the recovery path did its job.
    if (state == "" || state == "absent") return "--"
    if (state == "off")                   return "n/a"
    if (m > 0)                            return sprintf("**%d r / %d m**", r, m)
    if (r > 0)                            return sprintf("%d r", r)
    return "clean"
}

function field(line, name,   rest) {
    # Extract "name=value" from a CATALOG-* line. Values never contain spaces.
    #
    # The name must start a field (a space or tab before it), so a value that holds "name=" is
    # never read as that field: a census PNM may be any five printable non-space bytes, "psn=1"
    # among them, and an unanchored match would take its PSN from the PNM. The same anchor keeps
    # one name from matching the tail of another (us inside mean_us, status inside probe_status).
    if (match(line, "(^|[ \t])" name "=[^ ]+") == 0) return ""
    rest = substr(line, RSTART, RLENGTH)
    if (rest ~ /^[ \t]/) rest = substr(rest, 2)
    return substr(rest, length(name) + 2)
}

function numfield(line, name,   raw) {
    # A numeric field, validated before it is trusted.
    #
    # WHY THIS EXISTS. debug()`s formatters digit-group longs for human eyes, so
    # emitters that print through them can produce "kbps=2_500", "sysclk=350_000_000".
    # awk`s implicit "+0" parses "2_500" as 2 and "350_000_000" as 350 -- so a whole
    # swept catalog would carry numbers silently truncated to their leading digits,
    # with nothing anywhere looking wrong. A grouped value is a hard error rather than
    # a quiet miscount, which keeps any old log or any future regression of the same
    # kind from slipping through.
    raw = field(line, name)
    if (raw == "") return ""
    if (raw !~ /^-?[0-9]+$/) {
        printf "REFUSING: field %s=\"%s\" is not a plain integer.\n", name, raw > "/dev/stderr"
        print  "  Digit-grouped or sigil-doubled values silently truncate when parsed." > "/dev/stderr"
        print  "  This log predates the 2026-08-19 emitter fix -- re-run the instrument." > "/dev/stderr"
        bad_numeric = 1
        return ""
    }
    return raw + 0
}

# A census CRC count pair, <retries>/<mismatches>, into the block`s values rkey and mkey. Each half
# is validated as numfield() validates a field, and refuses the harvest the same way: a half that is
# not a plain integer ("1x", "-") is not a count. A pair the row lacks, or a half of one, is held as
# missing.
function crc_pair(name, rkey, mkey,    raw, n, c, i) {
    raw = field($0, name)
    n = (raw == "") ? 0 : split(raw, c, "/")
    if (n > 2) {
        printf "REFUSING: field %s=\"%s\" is not a pair of plain integers.\n", name, raw > "/dev/stderr"
        bad_numeric = 1
        n = 0
    }
    for (i = 1; i <= n; i++) {
        if (c[i] != "" && c[i] !~ /^-?[0-9]+$/) {
            printf "REFUSING: field %s=\"%s\": its half \"%s\" is not a plain integer.\n", name, raw, c[i] > "/dev/stderr"
            bad_numeric = 1
            c[i] = ""
        }
    }
    blk_val[rkey] = (n >= 1) ? c[1] : ""
    blk_val[mkey] = (n >= 2) ? c[2] : ""
}

# ---- A CENSUS CARD IS HARVESTED ONLY FROM A BLOCK THE CENSUS VOUCHED FOR ---------------
#
# These rules act in a census log only (the shell names them, above). There the lines of one card
# form a block, which a CLOCK: line opens and the verdict ("instrument ok" or "instrument BROKEN:
# <reason>") closes. The census prints one card in a fixed order, and the harvest reads these of
# its lines, in that order:
#
#   CLOCK:, REG-SCR, CARD-DRV, HS-VERIFY-SECTOR, the driver high-speed trace (any number of lines),
#   CATALOG-CARD, the capability row, the probe row, the raw reads A 512, A 32768, B 512, B 32768,
#   C 512 and C 32768, STOP, the verdict
#
# Any of them may be missing (a register the census could not read, a line lost in capture). A
# card that did not initialize prints CENSUS-NOINIT straight after its CLOCK:, then STOP and its
# verdict; the continuous build also prints CENSUS-NOINIT between cards, outside every block, while
# it waits for one, and that line belongs to no block.
#
# *** A BLOCK NEVER SPANS TWO CARDS. *** While a block is open, a line that cannot belong to it
# REFUSES THE WHOLE HARVEST, naming the file and line, and is never read into it:
#   - a CLOCK: line, which starts the next card while this block has no verdict;
#   - a line the census prints earlier in that order than one the block already holds (a REG-SCR,
#     CARD-DRV or HS-VERIFY-SECTOR after the CATALOG-CARD, say, or anything but the verdict after
#     STOP), or a second line of a kind the census prints once (a second capability row, a second
#     STOP); and, after CENSUS-NOINIT, any line but STOP;
#   - a line whose card= is not the block`s. The census ends CLOCK:, CARD-DRV, HS-VERIFY-SECTOR,
#     CATALOG-CARD, every census row and STOP with card=<n>, the card`s number in its run, so
#     two cards whose lines survive in print order (one card`s CATALOG-CARD and capability row,
#     then, past a lost stretch, the next card`s probe row, reads and STOP) are told apart.
# Such a line then opens a block of its own. A block with census rows whose CLOCK: line is lost is
# refused at its verdict too: nothing shows where its card began. REG-SCR (printed by the register
# emitter the instruments share), the driver trace and the verdict carry no card=, so they are
# placed by the print order alone: a verdict is taken as the verdict of the block whose STOP line
# it follows.
#
# *** A CUT LINE IS REFUSED. *** A line of the kinds that end in card= that does not end in
# card=<n> was cut in capture, and a value cut short reads as a smaller one ("caps=1" of
# "caps=17", "crc_post=12/1" of "12/10"); it refuses the harvest and nothing of it is read. A
# census CATALOG-CARD whose identity is not whole refuses it too (census_id_whole()).
#
# A block that holds a census CATALOG-CARD or census row is judged at its verdict, as
# catalog_generate.py judges a census transcript: the verdict must be "instrument ok", and the
# STOP line must be there with status=0, crc_on_after_stop=0 and hs_active_after_stop=0, each a
# plain integer (an absent field is not a 0). A census block that fails any of these, or that
# ends without a verdict (at the next card, the next log or the end of input), REFUSES THE WHOLE
# HARVEST, as a CENSUS-TRUNCATED line does: its rows would otherwise be tabulated as if the
# instrument had vouched for them. A census block that ends holding neither (a card that did not
# initialize, or one whose CATALOG-CARD and census rows were all lost) has nothing to refuse, but
# its card is missing from the table, so it is named in a note rather than passed in silence.
#
# *** A CENSUS ROW IS FILED ONLY UNDER THE CATALOG-CARD OF ITS OWN BLOCK. *** The card key (card,
# silicon, bare_psn) is cleared at every new log, every CLOCK: line and every verdict, and a census
# row in a block that has no census CATALOG-CARD line of its own refuses the harvest. The verdict
# judges the instrument, not the transport: a CATALOG-CARD line lost in capture is invisible to
# it, and a row that borrowed the last card seen would publish the results of one card under the
# identity of another. The rows that follow a CATALOG-CARD with cid=unread or one that is not whole
# are skipped as orphans.
#
# The block also carries what the capability row needs and does not hold: SD_SPEC from the
# REG-SCR bytes, the HS-VERIFY-SECTOR count, and the csd_parsed of CARD-DRV, all printed before the
# CATALOG-CARD line.
#
# *** ONE CARD, ONE WHOLE RUN. *** The rows of a block are held with the block and reach the census
# table only at a verdict that vouches for it. A card censused in several blocks (re-seated in the
# continuous build, or in two logs) is shown from the latest vouched block alone: latest by the
# timestamp on its CATALOG-CARD line when every vouched run of the card carries one, and by input
# order when none does or two are equal. A card whose vouched runs are mixed, some with a timestamp
# and some without, cannot be put in order, and refuses the harvest. Its fields are never merged
# with those of another run, since a row built from two seatings would set the A-to-B control of
# one beside the B-to-C shift of another. A field or row the latest run lost reads as missing ("-",
# or "**?**" in the HS cell), never as the value an earlier run had, and a note names every run it
# superseded.

function census_reset() {
    blk_open = 0; blk_clock = 0; blk_slot = 0; blk_kind = ""; blk_no = ""; blk_noinit = 0; blk_start = ""
    blk_census = 0; blk_card = ""; blk_file = ""; blk_has_card = 0; blk_cardless_said = 0
    blk_refused = 0; blk_bad_id = 0; blk_where = ""; blk_when = ""; blk_silicon = ""; blk_psn = ""
    blk_spec = ""; blk_distinct = ""; blk_csd = ""; blk_probe = ""
    blk_stop = 0; blk_stop_status = ""; blk_stop_crc = ""; blk_stop_hs = ""
    hs_stage = 0; hs_switched = 0
    split("", blk_val)
}

function key_clear() {
    card = ""; silicon = ""; bare_psn = ""
}

function census_open(clocked) {
    blk_open = 1; blk_clock = clocked; blk_file = FILENAME; blk_start = FILENAME ":" FNR
}

function census_refuse(why,    who) {
    if (blk_card != "")   who = blk_card
    else if (blk_bad_id)  who = "(CATALOG-CARD line not whole)"
    else if (blk_has_card) who = "(CID unread)"
    else                  who = "(no census CATALOG-CARD line)"
    blk_refused = 1
    census_refusals++
    census_refusal[census_refusals] = sprintf("%s: census card %s: %s", blk_file, who, why)
}

# A line that cannot belong to the open block refuses it, whatever it holds, and the block ends there.
function census_break(why) {
    census_refuse(why ": a block boundary was lost, so the lines of two cards could be read as one")
    census_reset(); key_clear()
}

# The end of a block with no verdict: at a new log and at the end of input.
function census_end() {
    if (blk_open) {
        if (blk_census) census_refuse("no verdict line: the census did not run to its end (its block began at " blk_start ")")
        else            cen_nocard[++cen_nocard_n] = blk_start ": no verdict line before the log ends"
    }
    census_reset()
}

# The card= a census line ends in, or "" when it does not end in one.
function census_tag(    s) {
    if (match($0, / card=[0-9]+[ \t\r]*$/) == 0) return ""
    s = substr($0, RSTART + 6, RLENGTH - 6)
    gsub(/[ \t\r]/, "", s)
    return s + 0
}

# Place one census line in the open block, by the census print order and its card=, opening a block
# when none is open (or when the open one cannot hold the line, which census_break() refuses). Kind
# names the line in a refusal; again is 1 for the trace, of which the census prints several; tagged
# is 1 for the kinds that end in card=. Returns 0 for a tagged line that does not end in card=<n>
# (the caller refuses it as cut, with census_cut(), and reads nothing of it), else 1.
function census_line(slot, kind, again, tagged,    t, here) {
    here = FILENAME ":" FNR
    t = tagged ? census_tag() : ""
    if (blk_open) {
        if (slot == S_CLOCK)
            census_break("the CLOCK: line at " here " starts the next card while this block has no verdict")
        else if (blk_noinit && slot != S_STOP)
            census_break("the " kind " line at " here " follows CENSUS-NOINIT, after which the census prints only STOP and the verdict")
        else if (slot == blk_slot && !again)
            census_break("a second " kind " line in one census block, at " here)
        else if (slot < blk_slot)
            census_break("the " kind " line at " here " is one the census prints before the " blk_kind " line the block holds")
        else if (t != "" && blk_no != "" && t != blk_no)
            census_break(sprintf("the %s line at %s is of census card=%d, and the block is of card=%d", kind, here, t, blk_no))
    }
    if (!blk_open) census_open(slot == S_CLOCK)
    blk_slot = slot; blk_kind = kind
    if (!tagged) return 1
    if (t == "") return 0
    if (blk_no == "") blk_no = t
    return 1
}

function census_cut(kind) {
    census_refuse("the " kind " line at " FILENAME ":" FNR " does not end in card=<n>, so it was cut in capture and a value in it may read as a smaller one (or a census older than this harvester printed it)")
}

# The identity of a census CATALOG-CARD, whole, in the form the census prints it (isp_mem_strings
# writes hex in upper case and %d with no leading zero):
#   drv=%s (not empty)   mid=$%.2x (two hex digits)   pnm=%s (five bytes, each $21 to $7E)
#   prv=%d.%d (each 0 to 15)   psn=$%.8x (eight hex digits)   mdt=%d/%d (a year of 2000 to 2255, a
#   month of 0 to 15)   sysclk=%d spi_hz=%d (each a plain integer)
# A field is whole when it has that form and the field the census prints after it is there. A line
# cut inside a field leaves a prefix of it, and a prefix can have the form of the field ("mdt=2024/1"
# of "mdt=2024/11"), so sysclk= and spi_hz= must be there as plain integers: they show that mdt was
# printed to its end. That spi_hz was is shown by the card= the line ends in (census_line()).
function census_id_whole(    md) {
    if (field($0, "drv") == "") return 0
    if (mid !~ /^\$[0-9A-F][0-9A-F]$/) return 0
    if (length(pnm) != 5 || pnm !~ /^[!-~]+$/) return 0
    if (prv !~ /^([0-9]|1[0-5])\.([0-9]|1[0-5])$/) return 0
    if (psn !~ /^\$[0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F][0-9A-F]$/) return 0
    if (mdt !~ /^2[0-2][0-9][0-9]\/([0-9]|1[0-5])$/) return 0
    split(mdt, md, "/")
    if (md[1] + 0 > 2255) return 0
    if (field($0, "sysclk") !~ /^[0-9]+$/ || field($0, "spi_hz") !~ /^[0-9]+$/) return 0
    return 1
}

function census_superseded(k, where) {
    cen_sup[k] = (cen_sup[k] == "") ? where : cen_sup[k] ", " where
    cen_nsup[k]++
}

# File the block that has just been vouched for under its card, replacing every field of an
# earlier run of that card, or, when this block is the older one, only naming it as superseded.
function census_commit(    k, i, nm) {
    k = blk_card
    if (blk_when == "") cen_unstamped[k]++
    else                cen_stamped[k]++
    if (cen_unstamped[k] > 0 && cen_stamped[k] > 0 && !(k in cen_mixed_said)) {
        cen_mixed_said[k] = 1
        census_refuse("its vouched runs cannot be put in order: some of their CATALOG-CARD lines carry a timestamp and some do not (this one, at " blk_where ", " (blk_when == "" ? "does not" : "does") ")")
    }
    if (k in cen_seen) {
        if (blk_when != "" && cen_when[k] != "" && blk_when < cen_when[k]) {
            census_superseded(k, blk_where)
            return
        }
        census_superseded(k, cen_where[k])
    } else {
        cen_seen[k] = 1
        cen_order[++cen_n] = k
    }
    cen_where[k]    = blk_where
    cen_when[k]     = blk_when
    cen_silicon[k]  = blk_silicon
    cen_psn[k]      = blk_psn
    cen_spec[k]     = blk_spec
    cen_distinct[k] = blk_distinct
    cen_csd[k]      = blk_csd
    cen_probe[k]    = blk_probe
    for (i = 1; i <= n_cen_fields; i++) {
        nm = cen_fields[i]
        cen_val[k SUBSEP nm] = (nm in blk_val) ? blk_val[nm] : ""
    }
}

# A census value of the run shown, or "" when that run did not carry it
function cv(k, nm) {
    return cen_val[k SUBSEP nm]
}

function dash(v) {
    return (v == "") ? "-" : v
}

function hex2(v) {
    return (v == "") ? "-" : sprintf("$%02x", v)
}

# A raw read time that may be published: the row was there, it said ok=1, and it carried us=.
# A read that failed (ok=0) took a time, but it is not a read time; a lost row has no time at all.
function readtime(k, r, b,    us, okv) {
    us  = cv(k, "us_" r "_" b)
    okv = cv(k, "ok_" r "_" b)
    if (us == "" || okv == "" || okv + 0 != 1) return ""
    return us + 0
}

function shift(from, to) {
    if (from == "" || to == "" || from + 0 <= 0) return "-"
    return sprintf("%+.1f%%", (to - from) * 100.0 / from)
}

function hexval(c) {
    return index("0123456789abcdef", tolower(c)) - 1
}

# A census block never runs on into the next log, and no row of a log is keyed on a card from the
# log before it. A log named as from before the census verdict is counted here, for the note at the end.
FNR == 1 {
    census_end(); key_clear()
    in_cen = (FILENAME in census_log) && !(FILENAME in old_census)
    if (FILENAME in old_census) old_census_order[++old_census_n] = FILENAME
}

/(^|[ \t])CLOCK: [0-9]/ {
    key_clear()
    if (in_cen) {
        if (!census_line(S_CLOCK, "CLOCK:", 0, 1)) census_cut("CLOCK:")
    }
    next
}

# A card that did not initialize: straight after its CLOCK: line, and then only STOP and the verdict.
# With no block open it is the continuous build waiting for a card, and belongs to no block.
/(^|[ \t])CENSUS-NOINIT:/ {
    if (in_cen && blk_open) {
        if (blk_slot != S_CLOCK)
            census_break("the CENSUS-NOINIT line at " FILENAME ":" FNR " is not straight after the CLOCK: line of the block, where the census prints it")
        else {
            blk_noinit = 1; blk_kind = "CENSUS-NOINIT"
        }
    }
    next
}

# SD_SPEC is SCR bits [59:56], the low nibble of byte 0. It is taken only from a valid SCR: eight
# $xx tokens whose SD_BUS_WIDTHS (bits [51:48], the low nibble of byte 1) has bits 0 and 2 set,
# since an SD card supports 1-bit and 4-bit buses and "shall set at least bits 0 and 2" (Physical
# Layer 5.6, SD_BUS_WIDTHS). An SCR that fails that check, an all-zero one included, is not a
# register the specification allows (a failed or misdelivered read, or a card that does not meet
# it), and gives no SD_SPEC. The table treats a valid SCR with SD_SPEC 0 as sent no CMD6, and an SCR
# not read, damaged or failing the check as unknown; neither is ever a decline (see the HS cell below).
/(^|[ \t])REG-SCR:/ {
    if (!in_cen) next
    census_line(S_SCR, "REG-SCR", 0, 0)
    _rest = substr($0, index($0, "REG-SCR:") + 8)
    gsub(/\r/, "", _rest)
    _n = split(_rest, _tok, " ")
    _cnt = 0
    for (_i = 1; _i <= _n; _i++) {
        if (_tok[_i] !~ /^\$[0-9A-Fa-f][0-9A-Fa-f]$/) { _cnt = -1; break }
        _cnt++
    }
    _widths = (_cnt == 8) ? hexval(substr(_tok[2], 3, 1)) : 0
    blk_spec = (_cnt == 8 && _widths % 2 == 1 && int(_widths / 4) % 2 == 1) ? hexval(substr(_tok[1], 3, 1)) : ""
    next
}

/(^|[ \t])HS-VERIFY-SECTOR:/ {
    if (!in_cen) next
    if (!census_line(S_HSV, "HS-VERIFY-SECTOR", 0, 1)) { census_cut("HS-VERIFY-SECTOR"); next }
    blk_distinct = numfield($0, "distinct_bytes")
    next
}

/(^|[ \t])CARD-DRV:/ {
    if (!in_cen) next
    if (!census_line(S_DRV, "CARD-DRV", 0, 1)) { census_cut("CARD-DRV"); next }
    blk_csd = field($0, "csd_parsed")
    blk_probe = field($0, "probe_status")
    next
}

/(^|[ \t])STOP: status=/ {
    if (!in_cen) next
    if (!census_line(S_STOP, "STOP", 0, 1)) { census_cut("STOP"); next }
    blk_stop        = 1
    blk_stop_status = numfield($0, "status")
    blk_stop_crc    = numfield($0, "crc_on_after_stop")
    blk_stop_hs     = numfield($0, "hs_active_after_stop")
    next
}

# A vouched block is filed here, and only here. A census verdict that closes a block holding no
# census CATALOG-CARD or row, or that follows no block at all, is named in a note: its card is not
# in the table. Only a census log is judged here; another program`s verdict only clears the key.
/(^|[ \t])instrument (ok|BROKEN)/ {
    if (!in_cen) { key_clear(); next }
    _vok = ($0 ~ /instrument ok[ \t\r]*$/)
    _why = substr($0, index($0, "instrument "))
    gsub(/\r/, "", _why)
    _here = FILENAME ":" FNR
    if (blk_census) {
        if (!_vok) {
            census_refuse("its verdict at " _here " is \"" _why "\", not \"instrument ok\"")
        } else if (!blk_clock) {
            census_refuse("its CLOCK: line is lost, so nothing shows where its card began (verdict at " _here ")")
        } else if (!blk_stop) {
            census_refuse("no STOP line: the hand-back of the settings of the card is not shown (verdict at " _here ")")
        } else if (blk_stop_status == "" || blk_stop_crc == "" || blk_stop_hs == "") {
            census_refuse("the STOP line lacks status, crc_on_after_stop or hs_active_after_stop (verdict at " _here ")")
        } else if (blk_stop_status != 0 || blk_stop_crc != 0 || blk_stop_hs != 0) {
            census_refuse(sprintf("stop() handed the card back badly: status=%d crc_on_after_stop=%d hs_active_after_stop=%d (verdict at %s)", \
                blk_stop_status, blk_stop_crc, blk_stop_hs, _here))
        } else if (blk_refused) {
            # refused already, for the reason recorded
        } else if (blk_card == "") {
            # A census whose CID could not be read prints a BROKEN verdict, so this transcript is not one it printed.
            census_refuse("its CATALOG-CARD says cid=unread, so it names no card, and yet its verdict at " _here " is \"instrument ok\"")
        } else {
            census_commit()
        }
    } else {
        cen_nocard[++cen_nocard_n] = _here ": " _why
    }
    census_reset(); key_clear()
    next
}

/CATALOG-CARD:/ {
    drv     = field($0, "drv")
    mid     = field($0, "mid")
    pnm     = field($0, "pnm")
    prv     = field($0, "prv")
    psn     = field($0, "psn")
    mdt     = field($0, "mdt")
    sysclk  = field($0, "sysclk")
    tool    = field($0, "tool")
    if (tool == "card_census" && (FILENAME in old_census)) next     # nothing of that log is harvested
    versions[drv] = 1

    # A census card is the CATALOG-CARD of the block its verdict judges (a second one in a block is
    # refused by census_line()). One whose CID could not be read prints cid=unread and no
    # mid/pnm/prv/psn/mdt, so nothing may be keyed on those empty fields: its rows are skipped as
    # orphans (and its verdict, BROKEN for an unread CID, refuses the harvest). One whose identity is
    # not whole, or that does not end in card=, refuses its block, and its rows are orphans too.
    if (tool == "card_census") {
        _tagok = census_line(S_CARD, "CATALOG-CARD", 0, 1)
        blk_census = 1
        blk_has_card = 1
        blk_where = FILENAME ":" FNR
        blk_when = (match($0, /^\[[0-9][0-9-]*T[0-9:.]+\]/) > 0) ? substr($0, RSTART + 1, RLENGTH - 2) : ""
        if (field($0, "cid") == "unread") {
            if (!_tagok) census_cut("CATALOG-CARD")
            key_clear()
            next
        }
        if (!census_id_whole()) {
            blk_bad_id = 1
            census_refuse(sprintf("the CATALOG-CARD line at %s:%d is not whole (mid=%s pnm=%s prv=%s psn=%s mdt=%s sysclk=%s spi_hz=%s): a line cut in capture would key its rows on a card that does not exist", \
                FILENAME, FNR, mid, pnm, prv, psn, mdt, sysclk, field($0, "spi_hz")))
            key_clear()
            next
        }
        if (!_tagok) {
            blk_bad_id = 1
            census_cut("CATALOG-CARD")
            key_clear()
            next
        }
    }
    if (field($0, "cid") == "unread") {
        key_clear()
        next
    }

    # CANONICAL KEY FORM.
    #
    # The silicon key keeps the MID as HEX, not a brand name. Mapping MID to a
    # manufacturer is not a function: $9F appears in this project drawer as both a
    # Silicon Power and a Gigastone-branded card, and brand does not predict
    # controller in general -- Gigastone-branded cards here carry three different
    # MIDs. A hex MID is ground truth and always unambiguous; the friendly name is
    # decoration the catalog adds, from a mapping it owns in one place.
    #
    # The Card ID follows the catalog convention: no inner $ sigil, and the
    # manufacture date as YYYYMM with a zero-padded month.
    bare_psn = psn; sub(/^\$/, "", bare_psn)
    split(mdt, mdt_parts, "/")
    mdt_compact = mdt_parts[1] sprintf("%02d", mdt_parts[2])

    silicon = mid "_" pnm "_" prv
    card    = silicon "_" bare_psn "_" mdt_compact
    if (tool == "card_census") { blk_card = card; blk_silicon = silicon; blk_psn = bare_psn }

    next
}

# ---- HIGH-SPEED STAGE, RECOVERED FROM THE DRIVER TRACE --------------------------------
#
# *** hs_active CANNOT IDENTIFY STAGE 4. *** Stage 4 IS the fallback to 25 MHz, so by the
# time attemptHighSpeed() returns, isHighSpeedActive() is already 0 -- the pair we wanted
# to key on is made contradictory by the fallback and can never occur. Keying on it would
# publish a card that was asked, said yes, switched, and whose verify read then failed
# as "could not be asked".
#
# The driver NAMES each failing exit on DEBUG[CH_HSPEED], so the stage is read from the
# trace rather than inferred. These lines appear before the CATALOG-ROW for the same card.
# Requires the census to be built -D SD_DBG_HSPEED; the row carries hs_traced to say so. Read in a
# census log only, and placed in its block by the print order (the trace carries no card=).
function census_trace(stage, switched) {
    if (!in_cen) return
    census_line(S_TRACE, "driver high-speed trace", 1, 0)
    if (stage) hs_stage = stage
    if (switched) hs_switched = 1
}
/\[do_attempt_high_speed\] Could not determine high-speed support/ { census_trace(1, 0); next }
/\[do_attempt_high_speed\] Card does not support high-speed/       { census_trace(1, 0); next }
/\[do_attempt_high_speed\] Baseline read FAILED/                   { census_trace(2, 0); next }
/\[do_attempt_high_speed\] Failed to switch to high-speed/         { census_trace(3, 0); next }
/\[applyHighSpeed\] Successfully switched to high-speed mode/      { census_trace(0, 1); next }
/\[do_attempt_high_speed\] Verify read FAILED/                     { census_trace(4, 0); next }
/\[do_attempt_high_speed\] VERIFICATION FAILED/                    { census_trace(4, 0); next }

# The vehicle reports its own truncation. A silently short CATALOG-ROW is worse than a
# missing one -- a cut-off "crc_std=12" is indistinguishable from a measured "crc_std=1" --
# so this is FATAL, not a warning. (A capability row cut off at 199 of 200 characters is the case.)
# A skipped archive log is the exception: nothing of it is harvested, so nothing of it can refuse.
/CENSUS-TRUNCATED:/ { if (!(FILENAME in old_census)) truncated++; next }

/CATALOG-ROW:/ {
    instr = field($0, "instr")
    if (instr == "census") {
        if (FILENAME in old_census) { old_census_rows++; next }
        # Where the row stands in the print order of the census. A row of an op this file does not
        # know takes no part in a block and is counted as unrecognised.
        op = field($0, "op")
        if (op == "capability")      { _slot = S_CAP;   _kind = "capability row" }
        else if (op == "probe")      { _slot = S_PROBE; _kind = "probe row" }
        else if (op == "raw_read") {
            _rn = field($0, "range") "_" numfield($0, "bytes")
            if (!(_rn in read_slot)) {
                unknown_op[instr "/raw_read range=" field($0, "range") " bytes=" field($0, "bytes")]++
                next
            }
            _slot = read_slot[_rn]; _kind = "raw_read range=" field($0, "range") " bytes=" field($0, "bytes") " row"
        } else {
            unknown_op[instr "/" op]++
            next
        }
        if (!census_line(_slot, _kind, 0, 1)) { census_cut(_kind); next }
        blk_census = 1
        # A census row is placed only by the census CATALOG-CARD of its own block, never by the last
        # card seen. Without one the block is refused, and its verdict is still judged.
        if (!blk_has_card) {
            if (!blk_cardless_said)
                census_refuse("census rows with no census CATALOG-CARD line in their block, so no card they belong to is shown")
            blk_cardless_said = 1
            next
        }
    }
    if (card == "") { orphans++; next }

    if (instr == "random_access") {
        # WHICH ARM PRODUCED THIS ROW. SD_speed_characterize builds one arm now:
        # arm=0 CATALOG (no DEBUG/INSTRUMENT -- the driver a user runs). arm=1 is
        # OVERSPEED, an arm the program no longer has (it clocked the card above the SD
        # ceiling of the SD specification); archived logs still carry it. Its build
        # (-D OVERSPEED_ARM) pulled DEBUG through INSTRUMENT and added thirteen
        # statements to readSector timed windows, measured at several hundred sysclks
        # per sector. Those two throughputs are NOT the same measurement.
        #
        # ⛔ A MISSING arm= IS "UNKNOWN", NEVER 0. A log taken before the field existed
        # was the contaminated build -- so defaulting a missing field to 0 would
        # relabel such logs as clean. That is the discovery-failure-renders-as-a-zero
        # trap, and it is why the arm joins the KEY: a clean row
        # and a contaminated row for the same card at the same landed clock must not
        # merge into one kbps range.
        arm = field($0, "arm")
        if (arm == "")       arm_label = "UNKNOWN"
        else if (arm == "0") arm_label = "CATALOG"
        else if (arm == "1") arm_label = "OVERSPEED"
        else                 arm_label = "BAD:" arm
        if (arm_label != "CATALOG") nonclean_rows++
        if (arm_label == "UNKNOWN") unknown_rows++

        # *** CROSS-CHECK arm= AGAINST WHAT THE DRIVER SAYS IT COMPILED. ***
        # arm= is what the VEHICLE believes it built -- CATALOG_ARM is a constant 0 now
        # (the arm=1 value exists only in archived logs), which restates what the vehicle
        # believes about how the driver was configured. features= is
        # the driver reporting what it ACTUALLY compiled, resolved after its own implication
        # block (sd.compiledFeatures(), core tier). Bit 6 is SD_INCLUDE_DEBUG, and DEBUG is
        # what puts thirteen statements inside the timed windows of readSector.
        #
        # So a CATALOG row MUST have bit 6 clear. If it does not, the vehicle labelled a
        # contaminated build clean -- which a -D SD_INCLUDE_DEBUG on the compile line or a
        # change to the implication rules of the driver would both produce, and which arm= alone
        # cannot see. The throughput on that row is not the shipped one however it is
        # labelled, so this is FATAL rather than a warning: the same standing this file
        # already gives CENSUS-TRUNCATED, and for the same reason.
        #
        # ⛔ A MISSING features= IS NOT A FAILURE. A log from before the field existed
        # lacks it, and absence must not be read as "bit 6 clear" -- that is the
        # discovery-failure-renders-as-a-zero trap the arm= block above is written against.
        # Absent means unverified, and unverified is counted, not failed.
        feat = field($0, "features")
        if (feat == "") {
            unverified_arm_rows++
        } else {
            feat_n = feat + 0
            if (arm_label == "CATALOG" && int(feat_n / 64) % 2 == 1) {
                arm_conflicts++
                arm_conflict_card[arm_conflicts] = card
                arm_conflict_feat[arm_conflicts] = feat_n
            }
        }

        # Keyed by card AND landed clock AND ARM: SD_speed_characterize walks a speed
        # ladder, so one card legitimately produces several rows in one run.
        key = card SUBSEP numfield($0, "landed_hz") SUBSEP arm_label
        cap_arm[key] = arm_label
        kbps = numfield($0, "kbps") + 0
        if (!(key in cap_seen)) {
            cap_seen[key] = 1
            cap_order[++cap_n] = key
            cap_lo[key] = kbps
            cap_hi[key] = kbps
        } else {
            if (kbps < cap_lo[key]) cap_lo[key] = kbps
            if (kbps > cap_hi[key]) cap_hi[key] = kbps
        }
        cap_runs[key]++
        cap_card[key]    = card
        cap_silicon[key] = silicon
        cap_psn[key]     = bare_psn
        cap_mean[key]    = numfield($0, "mean_us")
        cap_min[key]     = numfield($0, "min_us")
        cap_max[key]     = numfield($0, "max_us")
        cap_landed[key]  = numfield($0, "landed_hz")
        cap_iters[key]   = numfield($0, "iters")
        # Counts SUM across repeat runs -- they are events, not rates, so a range
        # would be meaningless where a total is exactly what the reader wants.
        cap_crcr[key]   += numfield($0, "crc_retries") + 0
        cap_crcm[key]   += numfield($0, "crc_mismatch") + 0
        cap_crcv[key]    = crcstate(cap_crcv[key], field($0, "crc_val"))
    } else if (instr == "throughput") {
        key = card SUBSEP field($0, "op") SUBSEP numfield($0, "bytes")
        kbps = numfield($0, "kbps") + 0
        if (!(key in thr_seen)) {
            thr_seen[key] = 1
            thr_order[++thr_n] = key
            thr_lo[key] = kbps
            thr_hi[key] = kbps
        } else {
            # REPEAT RUNS AGGREGATE AS A RANGE, NEVER AN AVERAGE.
            #
            # One physical card has been measured moving up to 3x between rounds.
            # An average over runs would report a single confident number for a
            # measurement that is not stable, and hide the very dispersion the
            # repeat run was performed to expose. Overwriting silently -- which
            # this script did before repeat runs existed -- would be worse still:
            # it would report the LAST run as if it were the only one.
            if (kbps < thr_lo[key]) thr_lo[key] = kbps
            if (kbps > thr_hi[key]) thr_hi[key] = kbps
        }
        thr_runs[key]++
        thr_card[key]    = card
        thr_silicon[key] = silicon
        thr_psn[key]     = bare_psn
        thr_op[key]      = field($0, "op")
        thr_bytes[key]   = numfield($0, "bytes")
        thr_avg[key]     = numfield($0, "avg_us")
        thr_pct[key]     = numfield($0, "pct_bus")
        thr_lim[key]     = field($0, "limiter")
        thr_spi[key]     = numfield($0, "spi_hz")
        thr_crcr[key]   += numfield($0, "crc_retries") + 0
        thr_crcm[key]   += numfield($0, "crc_mismatch") + 0
        thr_crcv[key]    = crcstate(thr_crcv[key], field($0, "crc_val"))
    } else if (instr == "census") {
        # The row is in its place in the block, which has its own CATALOG-CARD (all checked above).
        # The values are held with the block; its verdict decides whether they reach the table.
        if (op == "capability") {
            blk_val["hs_ok"]     = numfield($0, "hs_ok")
            blk_val["hs_asked"]  = numfield($0, "hs_asked")
            blk_val["hs_err"]    = numfield($0, "hs_err")
            blk_val["hs_active"] = numfield($0, "hs_active")
            blk_val["hs_traced"] = numfield($0, "hs_traced")
            blk_val["hs_hz"]     = numfield($0, "hs_hz")
            blk_val["perm_wp"]   = numfield($0, "perm_wp")
            blk_val["tmp_wp"]    = numfield($0, "tmp_wp")
            blk_val["warnings"]  = numfield($0, "warnings")
            blk_val["caps"]      = numfield($0, "caps")
            blk_val["stage"]     = hs_stage
            blk_val["switched"]  = hs_switched
            # Reset per-card so the next card in a looping census cannot inherit this one (the
            # block reset at CLOCK: and at the verdict does it too).
            hs_stage = 0; hs_switched = 0
        } else if (op == "probe") {
            # SPLIT OFF THE CAPABILITY ROW. Carried together they measured 199
            # of 200 characters and the last field was cut off mid-value -- and the
            # truncation moved the wrong way, since busy_us reaches six digits and
            # warnings/caps are non-zero on exactly the cards worth cataloguing.
            blk_val["miso"] = numfield($0, "miso_held")
            blk_val["resp"] = numfield($0, "cmd0_resp")
            # busy_us: getLastInitProbe() >> 8, the microseconds the busy check in init waited
            # with the card selected and the line held at $00. The check runs only after a CMD0
            # that was not answered idle, so a card that answers its first CMD0 reads 0.
            # *** 500000 IS A CENSORED VALUE, NOT A MEASUREMENT. *** It is the
            # driver INIT_BUSY_CEILING_MS (500 ms) -- the wait gave up, so the true figure is "at least
            # this", and rendering a bare number invites reading it as one.
            # A log from a driver before the busy check carries flush_extra= instead: recovery
            # flush clocks, a different measure in a different unit. It is not read into this
            # column, which then renders "-" for that log.
            _fl = numfield($0, "busy_us")
            blk_val["flush"] = (_fl != "" && _fl >= 500000) ? "500000+" : _fl
            # A crc_std, crc_hs or crc_post the row lacks, or half of one, is held as missing and
            # renders as "-" rather than a bare "/", which reads like a measured zero.
            crc_pair("crc_std",  "crcRstd",  "crcMstd")
            crc_pair("crc_hs",   "crcRhs",   "crcMhs")
            crc_pair("crc_post", "crcRpost", "crcMpost")
        } else {
            # A raw read (the only other op that reaches here). ok= is kept with the time: a read
            # that failed took a time that is not a read time.
            blk_val["us_" _rn] = numfield($0, "us")
            blk_val["ok_" _rn] = numfield($0, "ok")
        }
    } else {
        # *** NO SILENT DROPS. ***
        # An unrecognised instr= that fell through every branch would be discarded
        # with no counter and no message, so a whole sweep could emit good
        # rows, harvest to an empty table, and exit 0. That is a false green in the one
        # instrument whose job is to prevent them.
        unknown_instr[instr]++
    }
    next
}

END {
    census_end()                             # the last census block, judged like the others
    if (old_census_n > 0) {
        printf "note: %d census log(s) predate the census verdict (capability rows of that era, with no hs_asked, and no CLOCK:, STOP or verdict line), so nothing in them\n", old_census_n > "/dev/stderr"
        printf "      shows the census vouched for its rows; their census lines (%d row(s)) were skipped, not harvested:\n", old_census_rows > "/dev/stderr"
        for (oc = 1; oc <= old_census_n; oc++)
            printf "        %s\n", old_census_order[oc] > "/dev/stderr"
        print "" > "/dev/stderr"
    }
    if (bad_numeric) {
        print "" > "/dev/stderr"
        print "No table emitted: at least one numeric field could not be trusted." > "/dev/stderr"
        exit 1
    }
    nver = 0
    for (v in versions) { nver++; onever = v }
    if (nver == 0) {
        if (old_census_n > 0)
            print "No CATALOG-CARD lines found outside the skipped census logs named above." > "/dev/stderr"
        else
            print "No CATALOG-CARD lines found. Were these logs produced by an instrument that emits them?" > "/dev/stderr"
        exit 1
    }
    if (nver > 1) {
        printf "REFUSING: rows span %d driver versions:", nver > "/dev/stderr"
        for (v in versions) printf " %s", v > "/dev/stderr"
        print "" > "/dev/stderr"
        print "A pristine table states ONE driver version in its banner. Re-sweep on one driver, or harvest each separately." > "/dev/stderr"
        exit 1
    }
    if (orphans > 0)
        printf "note: %d CATALOG-ROW line(s) had no CATALOG-CARD before them in their own log (since its last CLOCK: line or verdict), or followed a census CATALOG-CARD with cid=unread or one that was not whole or did not end in card=, and were skipped\n\n", orphans > "/dev/stderr"

    if (truncated > 0) {
        printf "REFUSING: %d machine line(s) reported themselves TRUNCATED.\n", truncated > "/dev/stderr"
        print "Those rows are incomplete, and a cut-off number reads as a smaller one." > "/dev/stderr"
        print "Re-run the census; do not harvest this transcript." > "/dev/stderr"
        exit 1
    }

    # *** A CENSUS BLOCK THE CENSUS DID NOT VOUCH FOR IS FATAL. *** Same standing as
    # CENSUS-TRUNCATED, and judged as catalog_generate.py judges a census: a BROKEN verdict, a
    # missing verdict, or a STOP line that is absent or shows a card handed back with CRC
    # checking or high speed still on means the rows of that card are not the measurement
    # they claim to be.
    if (want_cen && census_refusals > 0) {
        printf "REFUSING: %d census card block(s) the census did not vouch for:\n", census_refusals > "/dev/stderr"
        for (cr = 1; cr <= census_refusals; cr++)
            printf "  %s\n", census_refusal[cr] > "/dev/stderr"
        print "Re-run the census on those cards, or harvest without their logs." > "/dev/stderr"
        exit 1
    }

    # *** A ROW THAT CALLS ITSELF CLEAN ON A DEBUG BUILD IS FATAL. ***
    # arm= is what the vehicle believes; features= is the driver reporting what it actually
    # compiled. When they disagree, the LABEL is wrong and the throughput belongs to a build
    # with thirteen extra statements inside the timed windows of readSector (several hundred
    # sysclks per sector). Harvesting it would publish a contaminated number as the shipped
    # figure, through a route arm= alone cannot see. Same standing as CENSUS-TRUNCATED above, and for the same reason: a wrong
    # number is worse than a missing one.
    if (arm_conflicts > 0) {
        printf "REFUSING: %d row(s) label themselves arm=0 (CATALOG) while features= says\n", arm_conflicts > "/dev/stderr"
        print  "          SD_INCLUDE_DEBUG (bit 6) IS COMPILED IN." > "/dev/stderr"
        for (ac = 1; ac <= arm_conflicts; ac++)
            printf "            %s  features=%d\n", arm_conflict_card[ac], arm_conflict_feat[ac] > "/dev/stderr"
        print  "The vehicle believes it built the clean arm and the driver disagrees. Either a" > "/dev/stderr"
        print  "-D added SD_INCLUDE_DEBUG on the compile line, or the implication rules" > "/dev/stderr"
        print  "rules changed under CATALOG_ARM. Fix the build; do not harvest this transcript." > "/dev/stderr"
        exit 1
    }

    # UNVERIFIED ARM. Counted, never failed -- absence of features= means the log predates
    # the field, not that bit 6 is clear. Reading absence as "clean" is the
    # discovery-failure-renders-as-a-zero trap, and it would relabel the whole archive.
    if (unverified_arm_rows > 0) {
        printf "note: %d row(s) carry no features= field, so arm= is UNVERIFIED there\n", unverified_arm_rows > "/dev/stderr"
        print  "      (logged before 2026-09-06). Absent is not the same as clean.\n" > "/dev/stderr"
    }

    # ARM PROVENANCE. Not fatal -- the archive holds overspeed sweeps from the arm
    # since removed, and the historical archive is worth reading. But a capability table
    # that silently mixes arms would misreport throughput, so the mixture is named
    # here and in the table itself.
    if (nonclean_rows > 0) {
        printf "WARNING: %d capability row(s) did NOT come from the CATALOG arm.\n", nonclean_rows > "/dev/stderr"
        if (unknown_rows > 0) {
            printf "         %d of those carry NO arm= field at all (logged before 2026-09-05).\n", unknown_rows > "/dev/stderr"
            print  "         Those predate the two-arm split, so every one of them is a" > "/dev/stderr"
            print  "         SD_INCLUDE_DEBUG build: its throughput describes a driver" > "/dev/stderr"
            print  "         SLOWER than the one we ship. They are labelled UNKNOWN, never" > "/dev/stderr"
            print  "         CATALOG, because a missing measurement must not read as a clean one." > "/dev/stderr"
        }
        print  "         Rows are keyed by arm, so nothing was merged across arms." > "/dev/stderr"
        print  "         Do not quote a non-CATALOG row as a shipped card capability." > "/dev/stderr"
        print  "" > "/dev/stderr"
    }

    n_unknown = 0
    for (u in unknown_instr) {
        printf "WARNING: %d row(s) carried an unrecognised instr=%s and were NOT harvested\n", unknown_instr[u], u > "/dev/stderr"
        n_unknown += unknown_instr[u]
    }
    for (u in unknown_op) {
        printf "WARNING: %d row(s) carried an unrecognised op for %s and were NOT harvested\n", unknown_op[u], u > "/dev/stderr"
        n_unknown += unknown_op[u]
    }
    if (n_unknown > 0 && cap_n == 0 && thr_n == 0 && cen_n == 0) {
        print "" > "/dev/stderr"
        print "No table emitted: every row carried an unrecognised instrument." > "/dev/stderr"
        exit 1
    }

    print "**All figures measured on driver v" onever ".**"
    print ""

    if (want_cen && cen_n > 0) {
        # CARD-DRV csd_parsed=0 is the canary catalog_generate.py raises: the size probe did not show
        # that the driver held a size from the CSD of this card, so the clock, timeout and erase
        # size the driver kept may not be those of this card. Named, not fatal: the table holds
        # none of them.
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            if (cen_csd[k] != "" && cen_csd[k] != "1")
                printf "note: census card %s: CARD-DRV csd_parsed=%s (probe_status=%s): the values the driver kept may not be those of this card\n", \
                    k, cen_csd[k], (cen_probe[k] == "" ? "absent" : cen_probe[k]) > "/dev/stderr"
        }
        # A card censused more than once is shown from its latest vouched run, whole; the runs it
        # superseded are named, so a reader knows the table row is one seating of several.
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            if (cen_nsup[k] > 0)
                printf "note: census card %s was censused in %d vouched runs: the table shows the latest, %s, whole; nothing of the %d it superseded is in it: %s\n", \
                    k, cen_nsup[k] + 1, cen_where[k], cen_nsup[k], cen_sup[k] > "/dev/stderr"
        }
        # A read time that is not published is named with its reason: a lost row, a row with no
        # ok= field, or a read that failed. None of them is a 0 or a read time.
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            _lost = ""
            for (j = 1; j <= n_reads; j++) {
                _rn = read_names[j]
                if (cv(k, "us_" _rn) == "")      _what = "lost (no row or no us=)"
                else if (cv(k, "ok_" _rn) == "") _what = "unconfirmed (no ok=)"
                else if (cv(k, "ok_" _rn) + 0 != 1) _what = "failed (ok=" cv(k, "ok_" _rn) ")"
                else continue
                _r = _rn; sub(/_/, "/", _r)
                _lost = _lost (_lost == "" ? "" : ", ") _r " " _what
            }
            if (_lost != "")
                printf "note: census card %s: read time(s) shown as -, not as read times: %s\n", k, _lost > "/dev/stderr"
        }
    }
    if (want_cen && cen_nocard_n > 0) {
        printf "note: %d census card(s) ended with no census CATALOG-CARD or row, so they are not in the census table (a card that did not initialize, or one whose CATALOG-CARD and census rows were all lost); each is named by its census verdict, or by where its block began when it has none:\n", cen_nocard_n > "/dev/stderr"
        for (i = 1; i <= cen_nocard_n; i++)
            printf "        %s\n", cen_nocard[i] > "/dev/stderr"
    }
    if (want_cen && cen_n > 0) {
        print "### Card capability census (read-only)"
        print ""
        print "Measured, not claimed. A CSD TRAN_SPEED figure does not predict this: every"
        print "Lexar in this drawer declares 25 MHz and one of them negotiates 43_750 kHz"
        print "anyway. HS is what the card and this driver actually did together."
        print ""
        print "HS values: **yes** switch and verify both passed, over a verify sector holding at"
        print "least two byte values. **unverified** it switched, but the verify sector shows"
        print "nothing (one byte value, or no HS-VERIFY-SECTOR line). **decline** the card was"
        print "asked, its SCR says SD_SPEC 1 or above, and it refused CMD6 cleanly, err=0."
        print "**no-cmd6** its valid SCR says SD_SPEC 0, so the driver sent it no CMD6 and it never"
        print "said no. **unknown** the census holds no valid REG-SCR (not read, damaged, or its"
        print "SD_BUS_WIDTHS lacks bit 0 or bit 2, which every card that meets the specification"
        print "sets; an all-zero SCR fails that), so the SD_SPEC of the card is not shown; never"
        print "under decline or no-cmd6."
        print "**not asked** the census did not ask (warning $20 or HS_NEVER)."
        print "**stage4** the card switched and OUR verify read failed -- a driver-side"
        print "candidate. **stage1/2/3** it never got there. **<err> stage?** (<err> is the err"
        print "column) means the census was built without -D SD_DBG_HSPEED so the stage is"
        print "UNKNOWN, which is NOT the same claim as never-asked. **<err> untraced?** means it"
        print "was built with it and no stage line of the trace reached the transcript."
        print "**disagree** the capability row contradicts itself (hs_ok"
        print "and hs_active differ, or hs_ok=1 with a non-zero err). **?** the run shown has no"
        print "capability row, or one without hs_ok or hs_err, or an err=0 row that would read as a"
        print "decline without hs_asked=1 to show the card was asked."
        print ""
        print "Each card is shown from one whole census run, the latest the census vouched for. A"
        print "value that run did not carry reads as -, never as 0 and never as the value of another run."
        print ""
        print "The stage is read from the driver CH_HSPEED trace, not inferred: hs_active"
        print "cannot identify stage 4, because stage 4 IS the fallback and high speed is"
        print "already off by the time attemptHighSpeed() returns."
        print ""
        print "CRC is three separate windows, because one delta spanning all of them"
        print "conflates a FAILED high-speed verify with standard-speed bus margin: a stage-4"
        print "card published 2/3 that way where the benchmark measured 0/0 on the same"
        print "card at the same clock. std = ranges A and B at 25 MHz. hs = the high-speed"
        print "attempt itself. post = range C afterwards."
        print ""
        print "busy us = microseconds the busy check in init waited for a held-low line (it runs only"
        print "after a CMD0 not answered idle); **500000+** is censored, the wait reached its ceiling."
        print ""
        print "| Card | Silicon key | Card ID | HS | at | err | WP perm/tmp | warn/caps | miso/resp/busy us | CRC std | CRC hs | CRC post |"
        print "|---|---|---|---|---|---|---|---|---|---|---|---|"
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            # ORDER MATTERS, AND NONE OF THESE GUESS. For err=0 the order is the one
            # classify_hs() in catalog_generate.py reads the census in. err=0 is a decline only for a
            # card that was asked and whose valid SCR says SD_SPEC 1 or above: hs_asked=0 was sent
            # nothing, and a valid SCR with SD_SPEC 0 was sent no CMD6. A card whose REG-SCR was
            # not read, is damaged, or fails the SD_BUS_WIDTHS check (an all-zero one does) is
            # unknown: nothing shows the SD_SPEC of the card, so it is neither decline nor no-cmd6.
            # A decline also needs hs_asked=1: a row without the field does not show that the card
            # was asked, so it is **?**, as classify_hs() will not call it a decline.
            # Everything else that failed needs the stage, and where the stage
            # is not available the honest answer is UNKNOWN -- never "could not be asked", which
            # is a claim. An absent field is never read as a 0.
            hsok = cv(k, "hs_ok"); hserr = cv(k, "hs_err"); hsact = cv(k, "hs_active"); hsasked = cv(k, "hs_asked")
            stage = cv(k, "stage") + 0
            if (hsok == "" || hserr == "")                         verdict = "**?**"
            else if (hsact != "" && hsact + 0 != hsok + 0)        verdict = "**disagree**"
            else if (hsok + 0 == 1 && hserr + 0 != 0)             verdict = "**disagree**"
            else if (hsok + 0 == 1)
                verdict = (cen_distinct[k] != "" && cen_distinct[k] + 0 >= 2) ? "**yes**" : "**unverified**"
            else if (hserr + 0 == 0 && hsasked != "" && hsasked + 0 == 0) verdict = "not asked"
            else if (hserr + 0 == 0 && cen_spec[k] == "")         verdict = "unknown"
            else if (hserr + 0 == 0 && cen_spec[k] + 0 == 0)      verdict = "no-cmd6"
            else if (hserr + 0 == 0 && hsasked != "" && hsasked + 0 == 1) verdict = "decline"
            else if (hserr + 0 == 0)              verdict = "**?**"
            else if (stage == 4)                  verdict = "**stage4**"
            else if (stage == 3)                  verdict = "stage3 switch"
            else if (stage == 2)                  verdict = "stage2 baseline"
            else if (stage == 1)                  verdict = "stage1 probe"
            else if (cv(k, "hs_traced") + 0 != 1) verdict = "**" hserr " stage?**"
            else                                  verdict = "**" hserr " untraced?**"
            at = (hsok + 0 == 1 && cv(k, "hs_hz") != "") ? sprintf("%d kHz", cv(k, "hs_hz") / 1000) : "-"
            printf "| %s | `%s` | `%s` | %s | %s | %s | %s/%s | %s/%s | %s/%s/%s | %s/%s | %s/%s | %s/%s |\n", \
                nameof(cen_psn[k]), cen_silicon[k], k, verdict, at, dash(hserr), \
                dash(cv(k, "perm_wp")), dash(cv(k, "tmp_wp")), hex2(cv(k, "warnings")), hex2(cv(k, "caps")), \
                dash(cv(k, "miso")), dash(cv(k, "resp")), dash(cv(k, "flush")), \
                dash(cv(k, "crcRstd")), dash(cv(k, "crcMstd")), dash(cv(k, "crcRhs")), dash(cv(k, "crcMhs")), \
                dash(cv(k, "crcRpost")), dash(cv(k, "crcMpost"))
        }
        print ""
        print "#### Read timing, three cold ranges -- A to B is the CONTROL"
        print ""
        print "A to B has NOTHING between the two reads, so it is the run-to-run floor for"
        print "that card. B to C carries the high-speed attempt. **A B-to-C shift only means"
        print "something if it exceeds A-to-B.** Without that control the tool would"
        print "manufacture the displacement it exists to measure."
        print ""
        print "*** THE 512B CONTROL IS ENORMOUS AND THAT IS THE POINT OF SHOWING IT. ***"
        print "On the shake-out card a single-sector read moved -49.5% between two cold"
        print "ranges with NOTHING in between, while 32K moved -0.8%. So a 512B B-to-C"
        print "shift is not evidence of anything on its own, and this table shows both"
        print "control limbs rather than only the 32K one, so nobody reads single-sector"
        print "noise as displacement. Judge each size against ITS OWN control."
        print ""
        print "A time shows as - when its read failed (ok=0) or its row is missing: the time a failed"
        print "read took is not a read time, and a missing one is not 0. A shift needs both of its times."
        print ""
        print "| Card | 512B A/B/C us | 512B A-to-B | 512B B-to-C | 32K A/B/C us | 32K A-to-B | 32K B-to-C |"
        print "|---|---|---|---|---|---|---|"
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            a32 = readtime(k, "A", 32768)
            b32 = readtime(k, "B", 32768)
            c32 = readtime(k, "C", 32768)
            a5 = readtime(k, "A", 512)
            b5 = readtime(k, "B", 512)
            c5 = readtime(k, "C", 512)
            printf "| %s | %s/%s/%s | %s | %s | %s/%s/%s | %s | %s |\n", \
                nameof(cen_psn[k]), dash(a5), dash(b5), dash(c5), shift(a5, b5), shift(b5, c5), \
                dash(a32), dash(b32), dash(c32), shift(a32, b32), shift(b32, c32)
        }
        print ""
    }

    if (want_cap && cap_n > 0) {
        print "### Card capability (random access)"
        print ""
        print "Single-sector reads at random offsets. This is a property of the CARD:"
        print "every read pays the controller full internal seek latency, which is why"
        print "these figures spread widely across cards."
        print ""
        print "The **Arm** column says which build produced the row. Only `CATALOG` is the"
        print "shipped driver throughput. `OVERSPEED` (an arm since removed, found only in"
        print "archived logs) compiled SD_INCLUDE_DEBUG into"
        print "readSector timed windows, and `UNKNOWN` means the log predates the split"
        print "(2026-09-05) and is therefore also a DEBUG build. Do not quote a non-CATALOG"
        print "row as a card capability."
        print ""
        print "| Card | Silicon key | Card ID | Arm | Reads | Landed clock | Throughput | Runs | Mean latency | Min | Max | CRC |"
        print "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"
        for (i = 1; i <= cap_n; i++) {
            k = cap_order[i]
            printf "| %s | `%s` | `%s` | %s | %s | %.2f MHz | **%s** | %d | %s us | %s us | %s us | %s |\n", \
                nameof(cap_psn[k]), cap_silicon[k], cap_card[k], cap_arm[k], cap_iters[k], cap_landed[k] / 1000000, \
                rate(cap_lo[k], cap_hi[k]), cap_runs[k], cap_mean[k], cap_min[k], cap_max[k], \
                crccell(cap_crcv[k], cap_crcr[k], cap_crcm[k])
        }
        print ""
    }

    if (want_thr && thr_n > 0) {
        print "### Driver throughput by traffic type"
        print ""
        print "What an application actually gets from this driver. Limiter attribution"
        print "belongs on THIS table only: the random-access metric above is card-bound"
        print "for every card by construction, so it would carry one constant answer."
        print ""
        print "| Card | Silicon key | Card ID | Traffic | Bytes | SPI | Throughput | Runs | % of bus | Limiter | CRC |"
        print "|---|---|---|---|---:|---:|---:|---:|---:|---|---:|"
        for (i = 1; i <= thr_n; i++) {
            k = thr_order[i]
            printf "| %s | `%s` | `%s` | %s | %s | %.2f MHz | **%s** | %d | %s%% | %s | %s |\n", \
                nameof(thr_psn[k]), thr_silicon[k], thr_card[k], thr_op[k], thr_bytes[k], thr_spi[k] / 1000000, \
                rate(thr_lo[k], thr_hi[k]), thr_runs[k], thr_pct[k], thr_lim[k], \
                crccell(thr_crcv[k], thr_crcr[k], thr_crcm[k])
        }
        print ""
    }

    # Census rows count here too. Testing only cap_n and thr_n would let a
    # pure-census harvest print a full table underneath the words "No CATALOG-ROW lines
    # found" -- a message contradicting the output directly below it.
    if (cap_n == 0 && thr_n == 0 && cen_n == 0)
        print "No CATALOG-ROW lines found in these logs." > "/dev/stderr"
}
' "$@"
