#!/usr/bin/env bash
#
# check_punch_list.sh — make the punch list countable, and say what the count MEANS.
#
# WHY THIS EXISTS. On 2026-09-02 the list held 116 items across 7 835 lines, of which
# 15 were marked resolved and 94 carried no status at all. A backlog whose closure rate
# cannot be computed has stopped being a backlog and become an archive — and the release
# gate in CLAUDE.md ("every user-affecting item is either fixed or explicitly accepted in
# writing") cannot be executed against an archive, because executing it means enumerating
# the items, and enumerating them meant re-reading the whole document. This project
# already has the rule that catches that shape: a hand-maintained scope certifies only
# history. The punch list was a hand-maintained scope.
#
# THE CONTRACT. Every item heading is followed by exactly one status line:
#
#     `STATUS: OPEN | user-affecting: yes | strand: error-reporting`
#
#   STATUS           OPEN | DONE | PARKED | DECLINED
#   user-affecting   yes | no      — the release gate's own classification
#   strand           which limb of the current push it belongs to, or outside-push,
#                    or n/a when the item is closed or not user-affecting
#
# ⛔ AN ITEM WITHOUT ONE IS A FINDING NOBODY CAN COUNT, which is how the pile grew
# invisible in the first place. That is the one thing this script fails on.
#
# ⭐⭐ WHAT AN ITEM HEADING IS, AND WHY THIS PARAGRAPH EXISTS (2026-09-03). The first
# version of this script scanned `^## ` and nothing else, and its header said so -- so it
# reported "116 items" and was RIGHT ABOUT WHAT IT LOOKED AT and wrong about the document.
# The list also carries a lettered appendix, `### (a)` .. `### (w)`, 23 items at the time
# of writing, several of them OPEN and user-affecting -- (w), the metadata-floor
# misdiagnosis, among them. NONE of those was counted, so the cap verdict was computed
# over 84 percent of the backlog and read as though it were all of it.
#
# THIS IS THE PROJECT'S OWN RULE BITING THE GATE THAT WAS WRITTEN TO ENFORCE IT: a
# hand-maintained scope certifies only history. The scope is now COMPUTED from the
# document's own shape -- every `^## ` heading, plus every `^### (x)` lettered heading --
# so an appendix that grows a new letter is counted the day it appears rather than the day
# somebody remembers to widen a regex.
#
# HTML detail blocks are skipped. The list archives an item's original text inside one
# (item (v) keeps its as-filed entry that way), and an archived copy of an item is not a
# second item. It carries the same letter, and counting it would double-count the item and
# then demand a status line on a historical record.
#
# ⛔ THE OPEN/CLOSE TAGS ARE ANCHORED TO COLUMN 1, and that is load-bearing rather than
# tidy. The unanchored first draft matched the tag NAMED IN PROSE -- in the very punch-list
# entry that records this script's scope fix -- and the census silently fell from 139 items
# to 2, reporting "VERDICT: clear" with a straight face. A detector that reads a document
# must not be steerable by that document's own description of the detector.
#
# THE CAP. Stephen set a work-in-progress cap of 10 open user-affecting findings
# (2026-09-02). Above it, the next session opens with burn-down before new work. The cap
# is deliberately uncomfortable: small enough to bite within a session or two, large
# enough that one honest audit does not trip it immediately and train everyone to ignore
# it. ⭐ THIS SCRIPT RENDERS THE VERDICT RATHER THAN PRINTING THE NUMBER AND LEAVING THE
# JUDGEMENT TO THE READER -- that is the whole point of it, and it is Stephen's explicit
# instruction: interpret the trend, do not make him hold tracking state in his head.
#
# Exit 1 when an item has no status line (the contract is broken and the count is a lie).
# Exit 0 otherwise, INCLUDING over the cap -- being over the cap is a finding to act on,
# not a broken build. Run it from tools/.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
LIST="$ROOT/DOCs/Plans/PUNCH-LIST.md"

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

CAP=10

[[ -f "$LIST" ]] || { echo "punch list not found: $LIST"; exit 1; }

# The status line must be the line immediately after the heading. Anchoring on
# "STATUS: <one of the four words> |" and not merely on the word STATUS matters: the
# list contains prose that legitimately quotes `STATUS: CLEAN` from a tool transcript,
# and a looser pattern counts that as an item and reports a number that is wrong.
awk '
    function statusword(line,   m) {
        if (match(line, /STATUS: [A-Z]+/)) return substr(line, RSTART + 8, RLENGTH - 8)
        return "(none)"
    }
    /^<details>/  { det = 1 }
    /^<\/details>/ { det = 0; next }
    det == 1 { next }
    /^## / || /^### \([a-z]\)/ { items++; want = 1; head = $0; headline = NR; next }
    want == 1 {
        if ($0 ~ /^`STATUS: (OPEN|DONE|PARKED|DECLINED) \|/) {
            have++
            if ($0 ~ /STATUS: OPEN/)     open++
            if ($0 ~ /STATUS: DONE/)     done++
            if ($0 ~ /STATUS: PARKED/)   parked++
            if ($0 ~ /STATUS: DECLINED/) declined++
            if ($0 ~ /STATUS: OPEN/ && $0 ~ /user-affecting: yes/) {
                ua++
                if (match($0, /strand: [a-z-]+/))
                    s[substr($0, RSTART + 8, RLENGTH - 8)]++
                # closes-by: what KIND of work closes this. Absent is reported as
                # unclassified, never silently folded into a bucket -- a missing
                # triage must not read as a triaged one.
                if (match($0, /closes-by: [a-z]+/))
                    cb[substr($0, RSTART + 11, RLENGTH - 11)]++
                else
                    cbnone[++ncb] = headline
            }
            # STATUS-MIRROR marks in the heading must agree with the STATUS line.
            # Emphasis marks are unconstrained and are not examined.
            if (head ~ /✅/ && $0 !~ /STATUS: DONE/)     mism[++nmm] = headline "\t✅ over " statusword($0)
            if (head ~ /⏸/  && $0 !~ /STATUS: PARKED/)  mism[++nmm] = headline "\t⏸ over " statusword($0)
        } else {
            missing[++nm] = NR - 1
        }
        want = 0
        next
    }
    END {
        printf "items\t%d\nhave\t%d\nopen\t%d\ndone\t%d\nparked\t%d\ndeclined\t%d\nua\t%d\n",
               items, have, open, done, parked, declined, ua
        for (k in s) printf "strand\t%s\t%d\n", k, s[k]
        for (i = 1; i <= nm; i++) printf "missing\t%d\n", missing[i]
        for (k in cb) printf "closesby\t%s\t%d\n", k, cb[k]
        for (i = 1; i <= ncb; i++) printf "cbnone\t%d\n", cbnone[i]
        for (i = 1; i <= nmm; i++) printf "mism\t%s\n", mism[i]
    }
' "$LIST" > /tmp/punch_check.$$ 2>/dev/null

get() { awk -v k="$1" '$1 == k { print $2; exit }' /tmp/punch_check.$$; }

ITEMS=$(get items); HAVE=$(get have); OPEN=$(get open); DONE=$(get done)
PARKED=$(get parked); DECLINED=$(get declined); UA=$(get ua)
: "${ITEMS:=0}" "${HAVE:=0}" "${OPEN:=0}" "${DONE:=0}" "${PARKED:=0}" "${DECLINED:=0}" "${UA:=0}"

echo ""
echo -e "${CYAN}Punch-list audit — ${ITEMS} item(s)${NC}"
echo ""

rc=0
MISSING=$(awk '$1 == "missing" { print $2 }' /tmp/punch_check.$$)
if [[ -n "$MISSING" ]]; then
    n=$(echo "$MISSING" | wc -l | tr -d ' ')
    echo -e "  ${RED}${n} item(s) carry no STATUS line — the count below is a floor, not a total${NC}"
    for ln in $MISSING; do printf "    ${RED}%s:%s${NC}\n" "DOCs/Plans/PUNCH-LIST.md" "$ln"; done
    echo ""
    rc=1
fi

printf "  open %-4s done %-4s parked %-4s declined %-4s\n" "$OPEN" "$DONE" "$PARKED" "$DECLINED"
if [[ "$ITEMS" -gt 0 ]]; then
    closed=$(( DONE + DECLINED ))
    printf "  closure rate: %d%% (%d of %d ever closed)\n" $(( closed * 100 / ITEMS )) "$closed" "$ITEMS"
fi
echo ""

echo -e "  ${CYAN}Open and user-affecting: ${UA}   (cap ${CAP})${NC}"
awk '$1 == "strand" { printf "    %-18s %s\n", $2, $3 }' /tmp/punch_check.$$
echo ""

# ---- what KIND of work closes them. The cap mixes three burn-down paths; this splits them. ----
CB_FIX=$(awk '$1=="closesby" && $2=="fix" { print $3 }' /tmp/punch_check.$$); : "${CB_FIX:=0}"
CB_MEAS=$(awk '$1=="closesby" && $2=="measurement" { print $3 }' /tmp/punch_check.$$); : "${CB_MEAS:=0}"
CB_RULE=$(awk '$1=="closesby" && $2=="ruling" { print $3 }' /tmp/punch_check.$$); : "${CB_RULE:=0}"
CB_UNK=$(awk '$1=="closesby" && $2=="unknown" { print $3 }' /tmp/punch_check.$$); : "${CB_UNK:=0}"
CB_NONE=$(awk '$1=="cbnone"' /tmp/punch_check.$$ | wc -l | tr -d ' ')
echo -e "  ${CYAN}Closes by:${NC}"
printf "    %-18s %s   <- the container can close these NOW\n" "fix" "$CB_FIX"
printf "    %-18s %s   <- blocked on the bench\n" "measurement" "$CB_MEAS"
printf "    %-18s %s   <- blocked on Stephen\n" "ruling" "$CB_RULE"
printf "    %-18s %s\n" "unknown" "$CB_UNK"
if [[ "$CB_NONE" -gt 0 ]]; then
    echo -e "    ${RED}unclassified       ${CB_NONE}   <- NO closes-by field; the split above is a floor${NC}"
    awk '$1=="cbnone" { printf "      DOCs/Plans/PUNCH-LIST.md:%s\n", $2 }' /tmp/punch_check.$$
    rc=1
fi
echo ""

# ---- heading status-mirror marks vs the STATUS line ----
MM=$(awk '$1=="mism"' /tmp/punch_check.$$ | wc -l | tr -d ' ')
if [[ "$MM" -gt 0 ]]; then
    echo -e "  ${RED}${MM} heading(s) carry a status-mirror mark that disagrees with the STATUS line${NC}"
    echo    "    A reader believes the heading; the gate believes the STATUS line. Make them agree."
    awk -F'\t' '$1=="mism" { printf "    DOCs/Plans/PUNCH-LIST.md:%s  %s\n", $2, $3 }' /tmp/punch_check.$$
    echo ""
    rc=1
fi

# ---- the verdict. Not the number: the verdict. ----
if [[ "$UA" -eq 0 ]]; then
    echo -e "  ${GREEN}VERDICT: clear. No user-affecting finding is outstanding.${NC}"
elif [[ "$UA" -le "$CAP" ]]; then
    echo -e "  ${GREEN}VERDICT: within cap. Carry on with planned work; close these as they are touched.${NC}"
else
    over=$(( UA - CAP ))
    echo -e "  ${YELLOW}VERDICT: OVER CAP by ${over}. The next session opens with burn-down, not new work.${NC}"
    if [[ "$CB_FIX" -gt 0 || "$CB_MEAS" -gt 0 || "$CB_RULE" -gt 0 ]]; then
        echo -e "           ${YELLOW}Of the ${UA}: ${CB_FIX} closable HERE, ${CB_MEAS} need the bench, ${CB_RULE} need a ruling.${NC}"
        echo    "           Burn down the 'fix' set -- the other two are not yours to close, and"
        echo    "           counting them against the cap is what makes this number look immovable."
    fi
    echo    "           This is the rule biting as designed, not a build failure. Pick from the"
    echo    "           strand with the most items -- they share context, so they close cheaper"
    echo    "           together than scattered."
fi
echo ""

rm -f /tmp/punch_check.$$
exit $rc
