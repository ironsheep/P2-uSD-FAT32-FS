#!/usr/bin/env bash
#
# check_instrumentation.sh — report testability code that is living in the
# production driver, and gating that is not real.
#
# WHY THIS EXISTS. Stephen's rule, session 91: "Never, never, never place
# instrumentation in the critical path for timing-sensitive areas. Stage the
# data that you need to learn from that location and then emit it outside of
# the critical path. If you see any shape like that, that has to be eradicated."
# And: "Does testability affect driver performance? Absolutely not."
#
# The four-wire sprint's A0.1 audit could have been a list. A list is true on
# the day it is written, and the driver gets rebuilt after this sprint -- that
# is the whole point. "Do not let any slip by" has to hold THROUGH the rebuild,
# not just up to it. A script re-runs; a list rots.
#
# *** IT MUST FIND THE KNOWN CASES WITHOUT BEING TOLD ABOUT THEM. *** Nothing
# here carries a curated list of findings. Diagnostic variables are recognised
# by the project's own naming convention (diag_*, test_*), and characterization
# flags are derived from the debugSet* setters that write them. A pass that has
# to be told what to find has not verified anything.
#
# It must also DISCRIMINATE: correctly-gated code is reported as clean, so a
# reader can see the check distinguishes rather than flagging everything.
#
# Advisory. It never edits anything. Same family as check_doc_counts.sh and
# check_style.sh. Run it from tools/ or anywhere -- it locates the repo itself.
#
# Usage:  tools/check_instrumentation.sh [--no-build]
#           --no-build   skip check 4 (the size-delta gate), which compiles twice

set -u

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DRIVER="$ROOT/src/micro_sd_fat32_fs.spin2"
DO_BUILD=1
[[ "${1:-}" == "--no-build" ]] && DO_BUILD=0

[[ -f "$DRIVER" ]] || { echo -e "${RED}Driver not found: $DRIVER${NC}"; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# ---------------------------------------------------------------------------
# Gate annotator: for every line, what conditional-compile symbols are active,
# and which method encloses it.
#
# Emits:  lineno | gate-stack (or NONE) | enclosing-method | source
#
# #ifndef pushes "!SYM"; #else flips the top of the stack. That is what lets a
# line inside the #else of an #ifdef be reported as gated on its true condition
# rather than on the symbol that opened the block.
# ---------------------------------------------------------------------------
cat > "$TMP/annot.awk" <<'AWKEOF'
BEGIN { depth = 0; method = "(file-scope)" }
{
    line = $0
    if (line ~ /^[[:space:]]*#ifdef[[:space:]]+/) {
        s = line; sub(/^[[:space:]]*#ifdef[[:space:]]+/, "", s); sub(/[[:space:]].*$/, "", s)
        stack[++depth] = s; print NR "|" join() "|" method "|" line; next
    }
    if (line ~ /^[[:space:]]*#ifndef[[:space:]]+/) {
        s = line; sub(/^[[:space:]]*#ifndef[[:space:]]+/, "", s); sub(/[[:space:]].*$/, "", s)
        stack[++depth] = "!" s; print NR "|" join() "|" method "|" line; next
    }
    if (line ~ /^[[:space:]]*#else/) {
        if (depth > 0) {
            if (substr(stack[depth],1,1) == "!") stack[depth] = substr(stack[depth],2)
            else stack[depth] = "!" stack[depth]
        }
        print NR "|" join() "|" method "|" line; next
    }
    if (line ~ /^[[:space:]]*#endif/) {
        print NR "|" join() "|" method "|" line
        if (depth > 0) depth--
        next
    }
    if (line ~ /^(PUB|PRI)[[:space:]]+/) {
        m = line; sub(/^(PUB|PRI)[[:space:]]+/, "", m); sub(/[(:[:space:]].*$/, "", m); method = m
    }
    print NR "|" join() "|" method "|" line
}
END {
    if (depth != 0) print "0|UNBALANCED|(file-scope)|" depth " unclosed #ifdef at EOF"
}
# *** THE EFFECTIVE GATE IS THE POSITIVE SYMBOLS ONLY, AND THAT IS NOT A
# SIMPLIFICATION -- IT IS THE FIX FOR A FALSE ANSWER IN EVERY RULE BELOW. ***
# A production build defines no SD_INCLUDE_*, so a NEGATED element (`!SYM`, from
# an #ifndef or from the #else arm of an #ifdef) does NOT gate code away: that
# arm is exactly the one production compiles. Reporting such a line as "gated"
# made a production-visible read look invisible, and a production-visible
# diagnostic write look covered. Both directions were wrong and both were live:
# the driver has ~40 such regions, including the streamer's !INSTRUMENT twin and
# the miso_wxpin sampling-mode selection.
#
# So: drop the negated elements. What remains is the conjunction of symbols that
# must be DEFINED for the line to exist; if nothing remains, the line is in the
# production build and reports as NONE. Nesting still works -- [B, !A] is gated
# on B, because B undefined removes the line whatever A does.
function join(   i, out) {
    out = ""
    for (i = 1; i <= depth; i++) {
        if (substr(stack[i], 1, 1) == "!") continue
        out = (out == "") ? stack[i] : out "," stack[i]
    }
    return (out == "") ? "NONE" : out
}
AWKEOF

awk -f "$TMP/annot.awk" "$DRIVER" > "$TMP/annot.txt"

if grep -q "^0|UNBALANCED|" "$TMP/annot.txt"; then
    echo -e "${RED}UNCLASSIFIED -- preprocessor nesting did not balance. Every result below is unsafe.${NC}"
    grep "^0|UNBALANCED|" "$TMP/annot.txt"
    exit 2
fi

echo -e "${CYAN}Instrumentation audit -- $(basename "$DRIVER")${NC}"
echo "  $(wc -l < "$DRIVER") lines, $(grep -cE '^[[:space:]]*#(ifdef|ifndef)' "$DRIVER") conditional-compile blocks"
echo ""

findings=0

# ---------------------------------------------------------------------------
# CHECK 1 -- diagnostic-only writes that are NOT inside any #ifdef.
# These execute in production, on every call, for no production purpose.
# ---------------------------------------------------------------------------
echo -e "${CYAN}1. Diagnostic-only writes outside any conditional compile${NC}"

awk -F'|' '$4 ~ /^[[:space:]]*(diag_|test_)[a-z_0-9]+[[:space:]]*(:=|\+\+|--)/ {
    if ($2 == "NONE") print $3 "|" $1; }' "$TMP/annot.txt" > "$TMP/ungated.txt"

ungated=$(wc -l < "$TMP/ungated.txt" | tr -d ' ')
gated=$(awk -F'|' '$4 ~ /^[[:space:]]*(diag_|test_)[a-z_0-9]+[[:space:]]*(:=|\+\+|--)/ && $2 != "NONE"' "$TMP/annot.txt" | wc -l | tr -d ' ')

if [[ "$ungated" -eq 0 ]]; then
    echo -e "  ${GREEN}None -- every diagnostic-only write is behind a gate.${NC}"
else
    echo -e "  ${RED}$ungated ungated diagnostic write(s), by enclosing method:${NC}"
    cut -d'|' -f1 "$TMP/ungated.txt" | sort | uniq -c | sort -rn | while read -r n m; do
        lines=$(awk -F'|' -v m="$m" '$1==m {printf "%s ", $2}' "$TMP/ungated.txt")
        printf "    %-22s %3d   lines: %s\n" "$m" "$n" "$lines"
    done
    findings=$((findings + ungated))
fi
echo -e "  ${GREEN}(discriminates: $gated diagnostic write(s) correctly gated and not reported)${NC}"
echo ""

# ---------------------------------------------------------------------------
# CHECK 2 -- the half-gated class: setter is gated, the variable's USE is not.
# The gate then hides the API but not the behaviour, which is the worst of both:
# the production build still branches, and nobody can see that it does.
#
# The characterization variables are DERIVED, not listed: each debugSet* method
# names its target in the first assignment of its body.
# ---------------------------------------------------------------------------
echo -e "${CYAN}2. Half-gated: setter behind a gate, use site not${NC}"

awk -F'|' '
    $4 ~ /^PUB[[:space:]]+debugSet/ { inm = 1; g = $2; next }
    inm && $4 ~ /^[[:space:]]*[a-z_][a-z_0-9]*[[:space:]]*:=/ {
        v = $4; sub(/^[[:space:]]*/, "", v); sub(/[[:space:]]*:=.*$/, "", v)
        print v "|" g; inm = 0
    }
    $4 ~ /^(PUB|PRI)[[:space:]]/ && $4 !~ /debugSet/ { inm = 0 }
' "$TMP/annot.txt" | sort -u > "$TMP/charvars.txt"

halfgated=0
clean_gated=0
while IFS='|' read -r var settergate; do
    [[ -z "$var" ]] && continue
    # use sites = reads/branches on the variable OUTSIDE the debugSet* setters
    ungated_uses=$(awk -F'|' -v v="$var" '
        $3 ~ /^debug(Set|Get)/ { next }
        $2 != "NONE" { next }
        {
            src = $4
            sub(/'"'"'.*$/, "", src)                      # strip Spin2 comment
            if (src !~ ("(^|[^a-z_0-9])" v "([^a-z_0-9]|$)")) next
            # a DAT declaration is not a USE: "name  BYTE|WORD|LONG  value"
            if (src ~ ("^[[:space:]]*" v "[[:space:]]+(BYTE|WORD|LONG)[[:space:]]")) next
            c++
        }
        END { print c+0 }' "$TMP/annot.txt")
    if [[ "$settergate" != "NONE" && "$ungated_uses" -gt 0 ]]; then
        printf "    ${RED}%-26s${NC} setter gated on %-24s but %d ungated use site(s)\n" \
               "$var" "$settergate" "$ungated_uses"
        halfgated=$((halfgated + 1))
    elif [[ "$settergate" != "NONE" && "$ungated_uses" -eq 0 ]]; then
        clean_gated=$((clean_gated + 1))
    fi
done < "$TMP/charvars.txt"

if [[ "$halfgated" -eq 0 ]]; then
    echo -e "  ${GREEN}None -- every gated setter's variable is used only under a gate.${NC}"
else
    echo -e "  ${RED}$halfgated variable(s) in the half-gated class.${NC}"
    findings=$((findings + halfgated))
fi
echo -e "  ${GREEN}(discriminates: $clean_gated characterization variable(s) fully gated and not reported)${NC}"
echo ""

# ---------------------------------------------------------------------------
# CHECK 2b -- the INVERSE half-gate: variable WRITTEN ungated, READ only under
# a gate. Check 2 tests one direction only (gated setter, ungated use) and is
# blind to this one.
#
# *** WHY IT IS A DEFECT AND NOT MERELY UNTIDY. *** Production pays for the
# write on every call and can never see the value; only an instrumented build
# can read it. That is instrumentation in the production path wearing a
# production name -- exactly what check 1 catches for diag_-prefixed variables,
# and exactly what check 1 CANNOT catch for anything else. The last_busy_*
# family was a live instance of this shape until 57f4b14.
#
# The candidate set is every DAT declaration, not a list, and the test is a
# COUNT COMPARISON, so a variable that is read anywhere ungated is silent.
# Reported as a finding: at least one ungated write, at least one gated read,
# and ZERO ungated non-DEBUG reads.
# ---------------------------------------------------------------------------
echo -e "${CYAN}2b. Inverse half-gate: written in every build, readable only in a gated one${NC}"

: > "$TMP/inverse.txt"
for v in $(awk -F'|' '$4 ~ /^[[:space:]]+[a-z_][a-z_0-9]*[[:space:]]+(BYTE|WORD|LONG)[[:space:]]/ {
        x=$4; sub(/^[[:space:]]*/,"",x); sub(/[[:space:]].*$/,"",x); print x
    }' "$TMP/annot.txt" | sort -u); do
    read -r uw gr ur <<<"$(awk -F'|' -v v="$v" '
        {
            src = $4
            sub(/'"'"'.*$/, "", src)                      # strip Spin2 comment
            if (src !~ ("(^|[^a-z_0-9])" v "([^a-z_0-9]|$)")) next
            if (src ~ ("^[[:space:]]*" v "[[:space:]]+(BYTE|WORD|LONG)[[:space:]]")) next
            iswrite = (src ~ ("^[[:space:]]*" v "[[:space:]]*(:=|\\+\\+|--)"))
            if ($2 == "NONE") { if (iswrite) uw++; else if (src !~ /DEBUG\[/) ur++ }
            else if (!iswrite) gr++
        }
        END { print uw+0, gr+0, ur+0 }' "$TMP/annot.txt")"
    [[ "$uw" -gt 0 && "$gr" -gt 0 && "$ur" -eq 0 ]] && printf '%s|%s|%s\n' "$v" "$uw" "$gr" >> "$TMP/inverse.txt"
done

inverse=$(wc -l < "$TMP/inverse.txt" | tr -d ' ')
if [[ "$inverse" -eq 0 ]]; then
    echo -e "  ${GREEN}None -- no variable is written in production and read only under a gate.${NC}"
else
    echo -e "  ${RED}$inverse variable(s) in the inverse half-gated class:${NC}"
    while IFS='|' read -r v uw gr; do
        printf "    ${RED}%-26s${NC} %d ungated write(s), read ONLY at %d gated site(s)\n" "$v" "$uw" "$gr"
    done < "$TMP/inverse.txt"
    findings=$((findings + inverse))
fi
echo ""

# ---------------------------------------------------------------------------
# CHECK 3 -- runtime branches on characterization variables, ungated.
# A branch is a BEHAVIOURAL FORK: the driver does one of two different things.
# That is distinct from a knob, which tunes one thing. Forks are A0.3's list.
# ---------------------------------------------------------------------------
echo -e "${CYAN}3. Ungated runtime branches on characterization variables${NC}"

: > "$TMP/forks.txt"
while IFS='|' read -r var _; do
    [[ -z "$var" ]] && continue
    awk -F'|' -v v="$var" '
        $3 ~ /^debug(Set|Get)/ { next }
        $2 != "NONE" { next }
        {
            src = $4
            sub(/'"'"'.*$/, "", src)                      # strip Spin2 comment
            if (src !~ /^[[:space:]]*(if|ifnot|elseif)[[:space:]]/) next
            if (src !~ ("(^|[^a-z_0-9])" v "([^a-z_0-9]|$)")) next
            s = src; sub(/^[[:space:]]*/, "", s); sub(/[[:space:]]+$/, "", s)
            print v "|" $3 "|" $1 "|" substr(s, 1, 58)
        }' "$TMP/annot.txt" >> "$TMP/forks.txt"
done < "$TMP/charvars.txt"

forks=$(wc -l < "$TMP/forks.txt" | tr -d ' ')
if [[ "$forks" -eq 0 ]]; then
    echo -e "  ${GREEN}None -- no production branch selects behaviour on a characterization flag.${NC}"
else
    echo -e "  ${RED}$forks ungated behavioural fork(s):${NC}"
    while IFS='|' read -r v m l src; do
        printf "    ${RED}%-24s${NC} %-16s L%-6s %s\n" "$v" "$m" "$l" "$src"
    done < "$TMP/forks.txt"
    findings=$((findings + forks))
fi
echo ""

# ---------------------------------------------------------------------------
# CHECK 5 -- diag_-named variables that are actually LOAD-BEARING.
#
# *** THIS CHECK EXISTS TO STOP A CATASTROPHIC REPAIR. *** The obvious reading of
# check 1 is "gate the ungated diag_ writes." Four variables used to carry
# production control flow behind a diagnostic name: diag_sent_crc was transmitted
# on the wire (sp_transfer_8(diag_sent_crc >> 8)), diag_calc_crc and diag_recv_crc
# drove the CRC validation branch, and diag_cmd_r1_ms was the timeout-versus-R1-$00
# discriminator read at ungated sites across init, read, write and probe. Gating
# any of them would have broken the driver -- so they were RENAMED instead, to
# crc_sent, crc_calc, crc_recv and cmd_r1_ms, dropping the diag_ prefix that made
# them look safe to gate.
#
# The test is mechanical, not a list: a diagnostic-only variable is READ only by
# gated getters and by DEBUG[] statements. An ungated non-DEBUG[] read means the
# production build depends on the value, so the repair is RENAME, never GATE.
#
# *** FALSE NEGATIVE FIXED 2026-09-04, AND IT WAS HIDING A LIVE INSTANCE. *** The
# candidate set used to be "diag_/test_-named variables that have an UNGATED
# WRITE". That is the wrong precondition: WHERE A VARIABLE IS WRITTEN SAYS
# NOTHING ABOUT WHETHER PRODUCTION READS IT. diag_crc_enabled is written at
# exactly one site, inside #ifdef SD_INCLUDE_INSTRUMENT (setCRCValidation), so it
# never entered the candidate set -- while readSector's CRC-skip predicate reads
# it UNGATED on every sector read. The check reported "None -- every diag_-named
# variable is genuinely diagnostic-only" on a driver where that was false.
#
# The candidate set is now the DAT DECLARATIONS, which is where a variable
# actually exists. A gated write is not an exemption; it is the more dangerous
# shape, because production then runs on the DAT initialiser and only an
# instrumented build can change it.
# ---------------------------------------------------------------------------
echo -e "${CYAN}5. Load-bearing variables wearing a diagnostic name${NC}"

loadbearing=0
for v in $(awk -F'|' '$4 ~ /^[[:space:]]*(diag_|test_)[a-z_0-9]+[[:space:]]+(BYTE|WORD|LONG)[[:space:]]/ {
        x=$4; sub(/^[[:space:]]*/,"",x); sub(/[[:space:]].*$/,"",x); print x
    }' "$TMP/annot.txt" | sort -u); do
    n=$(awk -F'|' -v v="$v" '$2=="NONE" {
        src=$4; sub(/'"'"'.*$/, "", src)
        if (src ~ /DEBUG\[/) next
        if (src !~ ("(^|[^a-z_0-9])" v "([^a-z_0-9]|$)")) next
        if (src ~ ("^[[:space:]]*" v "[[:space:]]*(:=|\\+\\+|--)")) next
        if (src ~ ("^[[:space:]]*" v "[[:space:]]+(BYTE|WORD|LONG)")) next
        c++ } END { print c+0 }' "$TMP/annot.txt")
    if [[ "$n" -gt 0 ]]; then
        printf "    ${RED}%-26s${NC} %d ungated production read(s) -- RENAME, do NOT gate\n" "$v" "$n"
        loadbearing=$((loadbearing + 1))
    fi
done

if [[ "$loadbearing" -eq 0 ]]; then
    echo -e "  ${GREEN}None -- every diag_-named variable is genuinely diagnostic-only.${NC}"
else
    echo -e "  ${YELLOW}$loadbearing variable(s) are production state with a diagnostic name.${NC}"
    echo -e "  ${YELLOW}They are NOT check-1 findings to gate. Renaming them is the repair.${NC}"
fi
echo ""

# ---------------------------------------------------------------------------
# CHECK 4 -- the size-delta gate.
# *** IF THE PRODUCTION AND INSTRUMENTED BUILDS ARE THE SAME SIZE, THE GATING
# IS NOT REAL. *** Proven-capable: DEBUG[] elision shows as ~90 KB vs ~94 KB.
#
# TWO PAIRS, and the second is the one that can actually fail. The first pair
# (core-only vs SD_INCLUDE_ALL) is dominated by RAW/REGISTERS/SPEED/DEBUG, so it
# reports a large delta whatever the newest flag does -- it would have passed
# unchanged if SD_INCLUDE_INSTRUMENT had been minted and then gated nothing at
# all. That is a gate that cannot go red, which is not a gate. The second pair
# holds every other flag fixed and moves ONLY the instrument flag, so its delta
# is the instrument surface and nothing else. A0.4 gate 2 asks for exactly this
# comparison ("compile production and instrumented and diff"); until 2026-08-26
# the heading claimed it and the code did not do it.
# ---------------------------------------------------------------------------
echo -e "${CYAN}4. Size-delta gate -- production vs instrumented${NC}"

if [[ "$DO_BUILD" -eq 0 ]]; then
    echo -e "  ${YELLOW}SKIPPED (--no-build). The gate is unproven in this run.${NC}"
else
    if ! command -v pnut-ts >/dev/null 2>&1; then
        echo -e "  ${YELLOW}UNCLASSIFIED -- pnut-ts not on PATH; cannot prove the gate is real.${NC}"
        echo -e "  ${YELLOW}This is NOT a pass. Re-run where the compiler is installed.${NC}"
    else
        # A minimal fixture, generated here rather than kept in the tree, because
        # every suite in the tree hard-codes its own flag set via #pragma exportdef
        # and so cannot be compiled BOTH ways. The fixture only has to instantiate
        # the driver; the delta is a property of the driver, not of the consumer.
        cat > "$TMP/audit_fixture.spin2" <<'FIXEOF'
CON
    _CLKFREQ = 350_000_000
OBJ
    sd : "micro_sd_fat32_fs"
PUB go()
    sd.mount(60, 59, 58, 61)
    sd.unmount()
FIXEOF
        prod_sz=""; inst_sz=""
        if ( cd "$TMP" && pnut-ts -I "$ROOT/src/" audit_fixture.spin2 >/dev/null 2>&1 ); then
            prod_sz=$(stat -c%s "$TMP/audit_fixture.bin" 2>/dev/null || stat -f%z "$TMP/audit_fixture.bin" 2>/dev/null)
        fi
        if ( cd "$TMP" && pnut-ts -DSD_INCLUDE_ALL -I "$ROOT/src/" audit_fixture.spin2 >/dev/null 2>&1 ); then
            inst_sz=$(stat -c%s "$TMP/audit_fixture.bin" 2>/dev/null || stat -f%z "$TMP/audit_fixture.bin" 2>/dev/null)
        fi
        if [[ -z "$prod_sz" || -z "$inst_sz" ]]; then
            echo -e "  ${YELLOW}UNCLASSIFIED -- one of the two builds produced no binary.${NC}"
            echo -e "  ${YELLOW}Reported rather than dropped: silence must mean checked-and-clean.${NC}"
        elif [[ "$prod_sz" -eq "$inst_sz" ]]; then
            echo -e "  ${RED}IDENTICAL SIZE ($prod_sz bytes) -- THE GATING IS NOT REAL.${NC}"
            findings=$((findings + 1))
        else
            echo -e "  ${GREEN}core-only $prod_sz B vs SD_INCLUDE_ALL $inst_sz B -- delta $((inst_sz - prod_sz)) B. Gating is real.${NC}"
        fi

        # --- pair 2: DEBUG vs DEBUG+INSTRUMENT -- isolates the instrument flag ---
        dbg_sz=""; ins_sz=""
        if ( cd "$TMP" && pnut-ts -DSD_INCLUDE_DEBUG -I "$ROOT/src/" audit_fixture.spin2 >/dev/null 2>&1 ); then
            dbg_sz=$(wc -c < "$TMP/audit_fixture.bin" | tr -d ' ')
        fi
        if ( cd "$TMP" && pnut-ts -DSD_INCLUDE_DEBUG -DSD_INCLUDE_INSTRUMENT -I "$ROOT/src/" audit_fixture.spin2 >/dev/null 2>&1 ); then
            ins_sz=$(wc -c < "$TMP/audit_fixture.bin" | tr -d ' ')
        fi
        if [[ -z "$dbg_sz" || -z "$ins_sz" ]]; then
            echo -e "  ${YELLOW}UNCLASSIFIED -- could not build the DEBUG / DEBUG+INSTRUMENT pair.${NC}"
            echo -e "  ${YELLOW}This is NOT a pass; the instrument flag's own gate is unproven.${NC}"
            findings=$((findings + 1))
        elif [[ "$dbg_sz" -eq "$ins_sz" ]]; then
            echo -e "  ${RED}SD_INCLUDE_INSTRUMENT changes nothing ($dbg_sz bytes both ways)${NC}"
            echo -e "  ${RED}-- THE INSTRUMENT GATE IS NOT REAL.${NC}"
            findings=$((findings + 1))
        else
            echo -e "  ${GREEN}DEBUG $dbg_sz B vs DEBUG+INSTRUMENT $ins_sz B -- delta $((ins_sz - dbg_sz)) B. Instrument gate is real.${NC}"
        fi
    fi
fi
echo ""

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
if [[ "$findings" -eq 0 ]]; then
    echo -e "${GREEN}Clean -- no instrumentation found in the production path.${NC}"
else
    echo -e "${YELLOW}$findings finding(s). Advisory: this script never gates a build.${NC}"
    echo "  Dispositions are keep-and-gate / relocate / remove / promote-to-capability."
    echo "  Every finding gets a line in the A0.1 repair plan, including 'no change needed, here is why'."
fi
