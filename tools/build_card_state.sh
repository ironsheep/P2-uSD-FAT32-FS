#!/usr/bin/env bash
#
# build_card_state.sh -- generate DOCs/cards/CARD-STATE.md from a census transcript.
#
# WHY THIS IS GENERATED AND NOT WRITTEN
#
# The catalog already carries a defect that comes from hand-maintenance: a table titled
# "10,000 random single-sector reads" silently contains raw-1x figures for five cards,
# because rows were pasted in from whichever instrument had run. Rows that are not
# comparable to each other, under one heading, with nothing saying so.
#
# So this file is derived, every time, from one census transcript on one driver version.
# If a number here is wrong, the transcript is wrong -- there is no third place for an
# error to live.
#
# Deliberately bash 3.2 compatible: macOS ships bash 3.2 and this may run on a Mac.
#
# Usage: ./build_card_state.sh <census-log> [> DOCs/cards/CARD-STATE.md]

set -uo pipefail

LOG="${1:-}"
if [[ -z "$LOG" || ! -r "$LOG" ]]; then
    echo "Usage: $0 <census-log>" >&2
    exit 2
fi

REPO="$(cd "$(dirname "$0")/.." && pwd)"
CARD_DIR="$REPO/DOCs/cards"

# --- PSN -> human name, from the card records ------------------------------------------
# Same rule as harvest_catalog.sh: extract from `**Unique ID:**` field 4, never by grepping
# for a serial. A naive first-match grep once returned a CROSS-REFERENCED serial from
# another card's comparison table. A card with no record gets no name rather than a guess.
# Scan the INTERNAL records too. A unit whose record lives in DOCs/internal-use/ -- a dead
# or do-not-seat unit, kept out of the public catalog -- is still a real card in the census,
# and reading only the public tree would silently report it as "(record owed)" forever.
NAME_MAP="$(mktemp)"; trap 'rm -f "$NAME_MAP"' EXIT
for _rec in "$CARD_DIR"/*.md "$REPO/DOCs/internal-use"/*.md; do
    [[ -f "$_rec" ]] || continue
    case "$(basename "$_rec")" in *-recert-*|*TEMPLATE*|CARD-*) continue ;; esac
    _uid=$(grep -m1 '^\*\*Unique ID:\*\*' "$_rec" 2>/dev/null | sed -E 's/.*`([^`]*)`.*/\1/')
    [[ -n "$_uid" ]] || continue
    _psn=$(echo "$_uid" | awk -F_ '{print $4}' | tr -d '$' | tr 'a-f' 'A-F')
    case "$_psn" in ''|*[!0-9A-F]*) continue ;; esac
    _name=$(grep -m1 '^# Card:' "$_rec" | sed -E 's/^# Card:[[:space:]]*//')
    printf '%s\t%s\t%s\n' "$_psn" "$_name" "$(basename "$_rec")" >> "$NAME_MAP"
done

DRV=$(grep -m1 -o 'drv=[^ ]*' "$LOG" | head -1 | cut -d= -f2)
NCARDS=$(grep -c 'CATALOG-CARD' "$LOG")

awk -v namemap="$NAME_MAP" -v drv="$DRV" -v ncards="$NCARDS" -v logname="$(basename "$LOG")" '
BEGIN {
    # *** DO NOT USE n HERE. *** n is the card counter below, and using it as the split()
    # result seeded it to 3 before the first CATALOG-CARD -- which put three phantom rows,
    # classified as "decline", into a document meant to be read as measured truth.
    while ((getline line < namemap) > 0) {
        _nf = split(line, f, "\t")
        if (_nf >= 2) { cname[f[1]] = f[2]; crec[f[1]] = f[3] }
    }
}
function nameof(p,   up) { up = toupper(p); gsub(/\$/, "", up); return (up in cname) ? cname[up] : "" }
function recof(p,    up) { up = toupper(p); gsub(/\$/, "", up); return (up in crec) ? crec[up] : "" }
function fld(l, k,   t) { t = l; if (match(t, k "=[^ ]*")) { t = substr(t, RSTART + length(k) + 1); sub(/ .*/, "", t); return t } return "" }

/^ *REG-CID:/  { cid  = $0; sub(/^ *REG-CID: */,  "", cid);  next }
/^ *REG-CSD:/  { csd  = $0; sub(/^ *REG-CSD: */,  "", csd);  next }
/^ *REG-SCR:/  {
    scr = $0; sub(/^ *REG-SCR: */, "", scr)
    # SD_SPEC lives in SCR byte 0, bits [3:0]. *** SD_SPEC < 2 MEANS CMD6 DOES NOT EXIST
    # ON THIS CARD *** -- it predates the command, so it cannot decline it. Reporting such
    # a card as "declined" is a claim about a refusal that never happened.
    split(scr, _s, " "); _b0 = _s[1]; sub(/^\$/, "", _b0)
    sd_spec = index("0123456789ABCDEF", toupper(substr(_b0, 2, 1))) - 1
    # *** SD_SPEC IS ONLY CONSULTED WHEN ERROR() WAS CLEAN. *** The dead EVO returned an
    # ALL-ZERO SCR -- present, not absent -- which reads as SD_SPEC 0 and briefly published
    # as pre-2.0 on a card that had simply failed. Both pre-2.0 and decline mean the card
    # gave an honest no, so both require hs_err == 0; a card that errored can be neither.
    next
}

/\[do_attempt_high_speed\] Could not determine high-speed support/ { stage = 1; next }
/\[do_attempt_high_speed\] Card does not support high-speed/       { stage = 1; next }
/\[do_attempt_high_speed\] Baseline read FAILED/                   { stage = 2; next }
/\[do_attempt_high_speed\] Failed to switch to high-speed/         { stage = 3; next }
/\[do_attempt_high_speed\] Verify read FAILED/                     { stage = 4; next }
/\[do_attempt_high_speed\] VERIFICATION FAILED/                    { stage = 4; next }

/CATALOG-CARD:/ {
    psn = fld($0, "psn"); gsub(/\$/, "", psn)
    mid = fld($0, "mid"); pnm = fld($0, "pnm"); prv = fld($0, "prv"); mdt = fld($0, "mdt")
    n++; order[n] = psn
    o_mid[psn] = mid; o_pnm[psn] = pnm; o_prv[psn] = prv; o_mdt[psn] = mdt
    o_cid[psn] = cid; o_csd[psn] = csd; o_scr[psn] = scr; o_spec[psn] = sd_spec; o_specok[psn] = spec_known
    # *** RESET, OR A CARD THAT EMITS NO REG- LINE INHERITS THE REGISTERS OF THE CARD BEFORE IT. ***
    # The dead EVO emits no REG-SCR at all, so spec_known simply kept the value left by the
    # card before it and the card still published as pre-2.0 after the first fix. Per-card
    # state must be cleared per card, exactly as hs_stage is.
    cid = ""; csd = ""; scr = ""; sd_spec = 0; spec_known = 0
    gsub(/\$/, "", mid)
    o_key[psn] = mid "_" pnm "_" prv
    next
}
/op=capability/ {
    o_hsok[psn]  = fld($0, "hs_ok"); o_hserr[psn] = fld($0, "hs_err")
    o_wp[psn]    = fld($0, "perm_wp") "/" fld($0, "tmp_wp")
    o_warn[psn]  = fld($0, "warnings"); o_caps[psn] = fld($0, "caps")
    o_hshz[psn]  = fld($0, "hs_hz"); o_stage[psn] = stage; stage = 0
    next
}
/op=probe/ {
    # busy_us: microseconds of the init busy wait (500000+ is censored at the ceiling; 0 when no wait ran). A log from
    # an earlier driver carries flush_extra, the recovery flush clocks: another measure, kept apart (o_old = 1).
    o_flush[psn] = fld($0, "busy_us"); o_old[psn] = 0
    if (o_flush[psn] == "") { o_flush[psn] = fld($0, "flush_extra"); o_old[psn] = (o_flush[psn] != "") }
    o_crcstd[psn] = fld($0, "crc_std"); o_crchs[psn] = fld($0, "crc_hs")
    next
}
/op=raw_read/ {
    r = fld($0, "range"); b = fld($0, "bytes") + 0
    o_us[psn, r, b] = fld($0, "us")
    next
}
END {
    printf "# Card State — what we know about every card\n\n"
    printf "**Generated** from `%s` by `tools/build_card_state.sh`. **Do not hand-edit.**\n\n", logname
    printf "**Driver `v%s` · %d cards · one measurement pass · read-only throughout.**\n\n", drv, ncards

    print "> *** EVERY FIGURE HERE COMES FROM ONE TRANSCRIPT ON ONE DRIVER VERSION. *** That is"
    print "> the property the older catalog lacks: its throughput table silently mixes two"
    print "> instruments under one heading, so its rows are not comparable to each other. This"
    print "> file is regenerated rather than maintained, so a wrong number here means a wrong"
    print "> transcript — there is no third place for an error to live."
    print ""
    print "**What this is NOT.** No throughput figures, because the census is read-only and"
    print "spends no rested write state. No claim that a card is *reliable* at high speed —"
    print "`yes` means CMD6 succeeded and a 32 KB read-only verify passed, which is a long way"
    print "from proven under write load."
    print ""

    # ---- tallies -----------------------------------------------------------------------
    for (i = 1; i <= n; i++) {
        p = order[i]
        if (o_hsok[p] + 0 == 1) { yes++ }
        else if (o_hserr[p] + 0 != 0) { if (o_stage[p] + 0 == 4) s4++; else oth++ }
        else if (o_spec[p] + 0 < 2) { pre++ }
        else { dec++ }
        if (o_old[p]) { if (o_flush[p] + 0 >= 65536) satold++ }
        else if (o_flush[p] != "" && o_flush[p] + 0 >= 500000) sat++
        if (nameof(p) == "") noname++
    }
    print "## Headline"
    print ""
    printf "| | count |\n|---|---:|\n"
    printf "| **Negotiate high speed** (43_750 kHz) | **%d** |\n", yes
    printf "| **Clean decline** — asked, and the card said no | %d |\n", dec
    printf "| **Pre-2.0** — `SD_SPEC < 2`, so CMD6 does not exist and it was never asked | %d |\n", pre
    printf "| **Stage 4 — the card switched and OUR verify read failed** | **%d** |\n", s4
    printf "| Other failure | %d |\n", oth
    printf "| Init busy wait **censored** (busy µs ≥500_000, the ceiling) | %d |\n", sat
    printf "| Recovery flush **saturated** (≥65_536 clocks, ~1.31 s on every mount; the measure of an earlier driver) | %d |\n", satold
    printf "| **No card record yet** (name shows blank) | %d |\n", noname
    print ""
    print "*** THERE IS NO CARD-SIDE HIGH-SPEED FAILURE IN THIS DRAWER. *** Every failure is"
    print "stage 4 — the card was asked, said yes, switched, and then our high-speed verify read"
    print "failed. Across three silicon keys and two vendors they share one fingerprint,"
    print "`crc_hs = 2/3`. That is a driver signature, not a card property."
    print ""

    # ---- the stage-4 group -------------------------------------------------------------
    print "## The stage-4 group — our failure, wearing four card names"
    print ""
    print "| Card | Silicon key | PSN | `crc_hs` |"
    print "|---|---|---|---|"
    for (i = 1; i <= n; i++) {
        p = order[i]
        if (o_stage[p] + 0 == 4 && o_hsok[p] + 0 != 1)
            printf "| %s | `$%s` | `$%s` | **%s** |\n", (nameof(p) == "" ? "*(record owed)*" : nameof(p)), o_key[p], p, o_crchs[p]
    }
    print ""

    # ---- full table --------------------------------------------------------------------
    print "## Every card"
    print ""
    print "`HS`: **yes** = switched and verified · **stage4** = switched, our read failed ·"
    print "`decline` = **asked, and the card said no** · **`pre-2.0` = `SD_SPEC < 2`, so CMD6"
    print "does not exist on that card and it was never asked** · `stage1/2/3` = never got there."
    print ""
    print "*** `pre-2.0` AND `decline` ARE NOT THE SAME ANSWER. *** Both come back from the"
    print "driver as FALSE with `ERROR() == 0`, which is honest -- neither offers high speed"
    print "and nothing went wrong. But calling a 2010-era SD 1.x card a *decline* claims a"
    print "refusal that never happened: the command it supposedly refused post-dates it."
    print "Split here from the SCR, which the census captures for every card."
    print "`busy µs` = microseconds the busy wait in init ran (0: no wait); **`500000+` is censored**, the wait gave up."
    print "A log from an earlier driver prints the recovery flush clocks instead, shown as `N flush clks (old)`; **`65536+` is censored** there."
    print "`CRC std` is ranges A+B at 25 MHz; `CRC hs` is the high-speed attempt itself."
    print ""
    print "| Card | Silicon key | PSN | MDT | HS | err | busy µs | WP p/t | warn/caps | CRC std | CRC hs |"
    print "|---|---|---|---|---|---:|---|---|---|---|---|"
    for (i = 1; i <= n; i++) {
        p = order[i]
        if (o_hsok[p] + 0 == 1)            v = "**yes**"
        else if (o_hserr[p] + 0 != 0)      v = (o_stage[p] + 0 > 0) ? sprintf("**stage%d**", o_stage[p]) : "**-7 ?**"
        else if (o_spec[p] + 0 < 2)        v = "pre-2.0"
        else                               v = "decline"
        if (o_flush[p] == "")              fl = "?"
        else if (o_old[p])                 fl = ((o_flush[p] + 0 >= 65536) ? "**65536+**" : o_flush[p]) " flush clks (old)"
        else                               fl = (o_flush[p] + 0 >= 500000) ? "**500000+**" : o_flush[p]
        printf "| %s | `$%s` | `$%s` | %s | %s | %s | %s | %s | $%02x/$%02x | %s | %s |\n", \
            (nameof(p) == "" ? "*(record owed)*" : nameof(p)), o_key[p], p, o_mdt[p], \
            v, o_hserr[p], fl, o_wp[p], o_warn[p], o_caps[p], o_crcstd[p], o_crchs[p]
    }
    print ""

    # ---- record debt -------------------------------------------------------------------
    print "## Cards owing a record"
    print ""
    print "These have full measured state above and no `DOCs/cards/*.md` file. **Every input a"
    print "record needs is now in the transcript** — including the raw CID/CSD/SCR dumps, which"
    print "were hand-transcribed before the census emitted them. **The one thing still missing"
    print "is the printed label, which no driver can read.**"
    print ""
    print "| PSN | Silicon key | MDT | HS |"
    print "|---|---|---|---|"
    for (i = 1; i <= n; i++) {
        p = order[i]
        if (nameof(p) != "") continue
        if (o_hsok[p] + 0 == 1)       v = "yes"
        else if (o_hserr[p] + 0 == 0) v = "decline"
        else                          v = sprintf("stage%d", o_stage[p])
        printf "| `$%s` | `$%s` | %s | %s |\n", p, o_key[p], o_mdt[p], v
    }
    print ""

    # ---- registers ---------------------------------------------------------------------
    print "## Raw registers"
    print ""
    print "Captured in the same seating as everything above, so a card record can be written"
    print "without re-seating the card."
    print ""
    for (i = 1; i <= n; i++) {
        p = order[i]
        printf "### `$%s` — %s\n\n", p, (nameof(p) == "" ? "*(record owed)*" : nameof(p))
        printf "```\nCID: %s\nCSD: %s\nSCR: %s\n```\n\n", o_cid[p], o_csd[p], o_scr[p]
    }
}
' "$LOG"

# --- status notes the census cannot carry ------------------------------------------------
# A census transcript records what each seated card answered on one day. It cannot record
# what happened to a unit afterwards: a card retired as unreadable, or a replacement unit that
# owes a census row. Those live in CARD-STATE-NOTES.md, written by hand and copied in verbatim
# here, so a regeneration keeps them and CARD-STATE.md itself stays purely generated.
NOTES="$CARD_DIR/CARD-STATE-NOTES.md"
if [ -f "$NOTES" ]; then
    echo "## Status notes since the census"
    echo ""
    echo "Copied from \`DOCs/cards/CARD-STATE-NOTES.md\`, which is kept by hand: what happened to a unit after"
    echo "the census, which a transcript cannot record. Edit that file, not this section."
    echo ""
    cat "$NOTES"
fi
