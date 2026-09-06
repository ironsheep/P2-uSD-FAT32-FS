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
#   ./harvest_catalog.sh logs/*.log            # both tables, from any set of logs
#   ./harvest_catalog.sh --capability logs/*.log
#   ./harvest_catalog.sh --throughput logs/*.log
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
trap 'rm -f "$NAME_MAP"' EXIT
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

awk -v want_cap="$WANT_CAPABILITY" -v want_thr="$WANT_THROUGHPUT" -v want_cen="$WANT_CENSUS" -v namemap="$NAME_MAP" '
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
    # log predates the 2026-08-22 emitters and says NOTHING about CRC health. A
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

function field(line, name,   m, rest) {
    # Extract "name=value" from a CATALOG-* line. Values never contain spaces.
    if (match(line, name "=[^ ]+") == 0) return ""
    rest = substr(line, RSTART + length(name) + 1, RLENGTH - length(name) - 1)
    return rest
}

function numfield(line, name,   raw) {
    # A numeric field, validated before it is trusted.
    #
    # WHY THIS EXISTS (2026-08-19). The first build of the emitters printed these
    # through debug()`s formatters, which digit-group longs for human eyes:
    # "kbps=2_500", "sysclk=350_000_000". awk`s implicit "+0" parses "2_500" as 2
    # and "350_000_000" as 350 -- so a whole swept catalog would have carried
    # numbers silently truncated to their leading digits, with nothing anywhere
    # looking wrong. A grouped value is now a hard error rather than a quiet
    # miscount: the emitters were fixed, and this makes the fix enforceable
    # against any old log or any future regression of the same kind.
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

/CATALOG-CARD:/ {
    drv     = field($0, "drv")
    mid     = field($0, "mid")
    pnm     = field($0, "pnm")
    prv     = field($0, "prv")
    psn     = field($0, "psn")
    mdt     = field($0, "mdt")
    sysclk  = field($0, "sysclk")
    tool    = field($0, "tool")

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

    versions[drv] = 1
    next
}

# ---- HIGH-SPEED STAGE, RECOVERED FROM THE DRIVER TRACE --------------------------------
#
# *** hs_active CANNOT IDENTIFY STAGE 4. *** Stage 4 IS the fallback to 25 MHz, so by the
# time attemptHighSpeed() returns, isHighSpeedActive() is already 0 -- the pair we wanted
# to key on is made contradictory by the fallback and can never occur. Bench session 32
# caught a card that was asked, said yes, switched, and whose verify read then failed
# being published as "could not be asked".
#
# The driver NAMES each failing exit on DEBUG[CH_HSPEED], so the stage is read from the
# trace rather than inferred. These lines appear before the CATALOG-ROW for the same card.
# Requires the census to be built -D SD_DBG_HSPEED; the row carries hs_traced to say so.
/\[do_attempt_high_speed\] Could not determine high-speed support/ { hs_stage = 1; next }
/\[do_attempt_high_speed\] Card does not support high-speed/       { hs_stage = 1; next }
/\[do_attempt_high_speed\] Baseline read FAILED/                   { hs_stage = 2; next }
/\[do_attempt_high_speed\] Failed to switch to high-speed/         { hs_stage = 3; next }
/\[applyHighSpeed\] Successfully switched to high-speed mode/      { hs_switched = 1; next }
/\[do_attempt_high_speed\] Verify read FAILED/                     { hs_stage = 4; next }
/\[do_attempt_high_speed\] VERIFICATION FAILED/                    { hs_stage = 4; next }

# The vehicle reports its own truncation. A silently short CATALOG-ROW is worse than a
# missing one -- a cut-off "crc_std=12" is indistinguishable from a measured "crc_std=1" --
# so this is FATAL, not a warning. Bench session 33 found the capability row at 199 of 200.
/CENSUS-TRUNCATED:/ { truncated++; next }

/CATALOG-ROW:/ {
    if (card == "") { orphans++; next }
    instr = field($0, "instr")

    if (instr == "random_access") {
        # WHICH ARM PRODUCED THIS ROW (2026-09-05). SD_speed_characterize has two arms:
        # arm=0 CATALOG (no DEBUG/INSTRUMENT -- the driver a user runs) and arm=1
        # OVERSPEED (-D OVERSPEED_ARM, whose INSTRUMENT pulls DEBUG and adds thirteen
        # statements to readSector timed windows; R43 measured R6 +734 sysclks and
        # R12 +952). Those two throughputs are NOT the same measurement.
        #
        # ⛔ A MISSING arm= IS "UNKNOWN", NEVER 0. Every log taken before 2026-09-05
        # predates the field, and every one of those was the contaminated build -- so
        # defaulting a missing field to 0 would relabel the entire historical archive
        # as clean. That is the discovery-failure-renders-as-a-zero trap this project
        # has been bitten by before, and it is why the arm joins the KEY: a clean row
        # and a contaminated row for the same card at the same landed clock must not
        # merge into one kbps range.
        arm = field($0, "arm")
        if (arm == "")       arm_label = "UNKNOWN"
        else if (arm == "0") arm_label = "CATALOG"
        else if (arm == "1") arm_label = "OVERSPEED"
        else                 arm_label = "BAD:" arm
        if (arm_label != "CATALOG") nonclean_rows++
        if (arm_label == "UNKNOWN") unknown_rows++

        # *** CROSS-CHECK arm= AGAINST WHAT THE DRIVER SAYS IT COMPILED (2026-09-06). ***
        # arm= is what the VEHICLE believes it built -- CATALOG_ARM is derived from its own
        # `#ifdef OVERSPEED_ARM`, a restatement of how the driver was configured. features= is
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
        # ⛔ A MISSING features= IS NOT A FAILURE. Every log before 2026-09-06 predates the
        # field, and absence must not be read as "bit 6 clear" -- that is the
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
            # Round 11b measured one physical card moving up to 3x between rounds.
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
        op = field($0, "op")
        if (op == "capability") {
            if (!(card in cen_seen)) { cen_seen[card] = 1; cen_order[++cen_n] = card }
            cen_silicon[card] = silicon
            cen_psn[card]     = bare_psn
            cen_hsok[card]    = numfield($0, "hs_ok")
            cen_hserr[card]   = numfield($0, "hs_err")
            cen_hsact[card]   = numfield($0, "hs_active")
            cen_hshz[card]    = numfield($0, "hs_hz")
            cen_permwp[card]  = numfield($0, "perm_wp")
            cen_tmpwp[card]   = numfield($0, "tmp_wp")
            cen_warn[card]    = numfield($0, "warnings")
            cen_caps[card]    = numfield($0, "caps")
            cen_traced[card]  = numfield($0, "hs_traced")
            cen_stage[card]   = hs_stage
            cen_switched[card] = hs_switched
            # Reset per-card so the next card in a looping census cannot inherit this one.
            hs_stage = 0; hs_switched = 0
        } else if (op == "probe") {
            # SPLIT OFF THE CAPABILITY ROW, 2026-08-24. Carried together they measured 199
            # of 200 characters and the last field was being cut off mid-value -- and the
            # truncation moved the wrong way, since flush_extra reaches 65_536 and
            # warnings/caps are non-zero on exactly the cards worth cataloguing.
            if (!(card in cen_seen)) { cen_seen[card] = 1; cen_order[++cen_n] = card }
            cen_silicon[card] = silicon
            cen_psn[card]     = bare_psn
            cen_miso[card]    = numfield($0, "miso_held")
            cen_resp[card]    = numfield($0, "cmd0_resp")
            # *** 65536 IS A CENSORED VALUE, NOT A MEASUREMENT. *** It is
            # RECOVERY_BUSY_TIMEOUT_CLKS -- the loop gave up, so the true figure is
            # "at least this", and rendering a bare number invites reading it as one.
            cen_flush[card]   = (numfield($0, "flush_extra") + 0 >= 65536) ? "65536+" : numfield($0, "flush_extra")
            # A pre-2026-08-24 census log has no crc_std/hs/post fields. Render those as "-"
            # rather than a bare "/", which reads like a measured zero.
            split(field($0, "crc_std"),  _c, "/"); cen_crcRstd[card]  = (_c[1] == "" ? "-" : _c[1]); cen_crcMstd[card]  = (_c[2] == "" ? "-" : _c[2])
            split(field($0, "crc_hs"),   _c, "/"); cen_crcRhs[card]   = (_c[1] == "" ? "-" : _c[1]); cen_crcMhs[card]   = (_c[2] == "" ? "-" : _c[2])
            split(field($0, "crc_post"), _c, "/"); cen_crcRpost[card] = (_c[1] == "" ? "-" : _c[1]); cen_crcMpost[card] = (_c[2] == "" ? "-" : _c[2])
        } else if (op == "raw_read") {
            rk = card SUBSEP field($0, "range") SUBSEP numfield($0, "bytes")
            cen_us[rk] = numfield($0, "us")
            cen_ok[rk] = numfield($0, "ok")
        } else {
            unknown_op[instr "/" op]++
        }
    } else {
        # *** NO SILENT DROPS. ***
        # Until 2026-08-24 an unrecognised instr= fell through every branch and was
        # discarded with no counter and no message, so a whole sweep could emit good
        # rows, harvest to an empty table, and exit 0. That is a false green in the one
        # instrument whose job is to prevent them, and it is the same defect class as
        # the run_test.sh CR-1/CR-2 and run_regression.sh repairs.
        unknown_instr[instr]++
    }
    next
}

END {
    if (bad_numeric) {
        print "" > "/dev/stderr"
        print "No table emitted: at least one numeric field could not be trusted." > "/dev/stderr"
        exit 1
    }
    nver = 0
    for (v in versions) { nver++; onever = v }
    if (nver == 0) {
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
        printf "note: %d CATALOG-ROW line(s) had no preceding CATALOG-CARD and were skipped\n\n", orphans > "/dev/stderr"

    if (truncated > 0) {
        printf "REFUSING: %d machine line(s) reported themselves TRUNCATED.\n", truncated > "/dev/stderr"
        print "Those rows are incomplete, and a cut-off number reads as a smaller one." > "/dev/stderr"
        print "Re-run the census; do not harvest this transcript." > "/dev/stderr"
        exit 1
    }

    # *** A ROW THAT CALLS ITSELF CLEAN ON A DEBUG BUILD IS FATAL. ***
    # arm= is what the vehicle believes; features= is the driver reporting what it actually
    # compiled. When they disagree, the LABEL is wrong and the throughput belongs to a build
    # with thirteen extra statements inside the timed windows of readSector (R43: R6 +734,
    # R12 +952). Harvesting it would publish a contaminated number as the shipped figure --
    # which is the defect that put punch (u) on the list, arriving through a route arm= alone
    # cannot see. Same standing as CENSUS-TRUNCATED above, and for the same reason: a wrong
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
    # 2026-09-06, not that bit 6 is clear. Reading absence as "clean" is the
    # discovery-failure-renders-as-a-zero trap, and it would relabel the whole archive.
    if (unverified_arm_rows > 0) {
        printf "note: %d row(s) carry no features= field, so arm= is UNVERIFIED there\n", unverified_arm_rows > "/dev/stderr"
        print  "      (logged before 2026-09-06). Absent is not the same as clean.\n" > "/dev/stderr"
    }

    # ARM PROVENANCE. Not fatal -- an overspeed sweep is a legitimate thing to
    # harvest, and the historical archive is worth reading. But a capability table
    # that silently mixes arms is exactly the defect that put punch (u) on the list,
    # so the mixture is named here and in the table itself.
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
        print "### Card capability census (read-only)"
        print ""
        print "Measured, not claimed. A CSD TRAN_SPEED figure does not predict this: every"
        print "Lexar in this drawer declares 25 MHz and one of them negotiates 43_750 kHz"
        print "anyway. HS is what the card and this driver actually did together."
        print ""
        print "HS values: **yes** switch and verify both passed. **decline** the card refused"
        print "CMD6 cleanly, err=0. **stage4** the card switched and OUR verify read failed --"
        print "a driver-side candidate. **stage1/2/3** it never got there. **-7 stage?** means"
        print "the census was built without -D SD_DBG_HSPEED so the stage is UNKNOWN, which is"
        print "NOT the same claim as never-asked."
        print ""
        print "The stage is read from the driver CH_HSPEED trace, not inferred: hs_active"
        print "cannot identify stage 4, because stage 4 IS the fallback and high speed is"
        print "already off by the time attemptHighSpeed() returns."
        print ""
        print "CRC is three separate windows, because one delta spanning all of them"
        print "conflates a FAILED 50 MHz verify with standard-speed bus margin: a stage-4"
        print "card published 2/3 that way where the benchmark measured 0/0 on the same"
        print "card at the same clock. std = ranges A and B at 25 MHz. hs = the high-speed"
        print "attempt itself. post = range C afterwards."
        print ""
        print "| Card | Silicon key | Card ID | HS | at | err | WP perm/tmp | warn/caps | miso/resp/flush | CRC std | CRC hs | CRC post |"
        print "|---|---|---|---|---|---|---|---|---|---|---|---|"
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            # ORDER MATTERS, AND NONE OF THESE GUESS.
            # A clean decline is err=0 and is unambiguous from the row alone. Everything
            # else that failed needs the stage, and where the stage is not available the
            # honest answer is UNKNOWN -- never "could not be asked", which is a claim.
            if (cen_hsok[k] + 0 == 1)             verdict = "**yes**"
            else if (cen_hserr[k] + 0 == 0)       verdict = "decline"
            else if (cen_stage[k] + 0 == 4)       verdict = "**stage4**"
            else if (cen_stage[k] + 0 == 3)       verdict = "stage3 switch"
            else if (cen_stage[k] + 0 == 2)       verdict = "stage2 baseline"
            else if (cen_stage[k] + 0 == 1)       verdict = "stage1 probe"
            else if (cen_traced[k] + 0 != 1)      verdict = "**-7 stage?**"
            else                                  verdict = "**-7 untraced?**"
            at = (cen_hsok[k] + 0 == 1) ? sprintf("%d kHz", cen_hshz[k] / 1000) : "-"
            printf "| %s | `%s` | `%s` | %s | %s | %s | %s/%s | $%02x/$%02x | %s/%s/%s | %s/%s | %s/%s | %s/%s |\n", \
                nameof(cen_psn[k]), cen_silicon[k], k, verdict, at, cen_hserr[k], \
                cen_permwp[k], cen_tmpwp[k], cen_warn[k], cen_caps[k], \
                cen_miso[k], cen_resp[k], cen_flush[k], \
                cen_crcRstd[k], cen_crcMstd[k], cen_crcRhs[k], cen_crcMhs[k], cen_crcRpost[k], cen_crcMpost[k]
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
        print "| Card | 512B A/B/C us | 512B A-to-B | 512B B-to-C | 32K A/B/C us | 32K A-to-B | 32K B-to-C |"
        print "|---|---|---|---|---|---|---|"
        for (i = 1; i <= cen_n; i++) {
            k = cen_order[i]
            a32 = cen_us[k SUBSEP "A" SUBSEP 32768] + 0
            b32 = cen_us[k SUBSEP "B" SUBSEP 32768] + 0
            c32 = cen_us[k SUBSEP "C" SUBSEP 32768] + 0
            a5 = cen_us[k SUBSEP "A" SUBSEP 512] + 0
            b5 = cen_us[k SUBSEP "B" SUBSEP 512] + 0
            c5 = cen_us[k SUBSEP "C" SUBSEP 512] + 0
            ab5 = (a5 > 0) ? sprintf("%+.1f%%", (b5 - a5) * 100.0 / a5) : "-"
            bc5 = (b5 > 0) ? sprintf("%+.1f%%", (c5 - b5) * 100.0 / b5) : "-"
            ab = (a32 > 0) ? sprintf("%+.1f%%", (b32 - a32) * 100.0 / a32) : "-"
            bc = (b32 > 0) ? sprintf("%+.1f%%", (c32 - b32) * 100.0 / b32) : "-"
            printf "| %s | %d/%d/%d | %s | %s | %d/%d/%d | %s | %s |\n", \
                nameof(cen_psn[k]), a5, b5, c5, ab5, bc5, a32, b32, c32, ab, bc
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
        print "shipped driver throughput. `OVERSPEED` compiles SD_INCLUDE_DEBUG into"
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

    # Census rows count here too. Before 2026-08-24 this tested only cap_n and thr_n, so a
    # pure-census harvest printed a full table underneath the words "No CATALOG-ROW lines
    # found" -- a message contradicting the output directly below it.
    if (cap_n == 0 && thr_n == 0 && cen_n == 0)
        print "No CATALOG-ROW lines found in these logs." > "/dev/stderr"
}
' "$@"
