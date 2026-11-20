#!/usr/bin/env bash
#
# check_getter_reachability.sh — is every public getter the driver exposes
# actually READ by something in this tree?
#
# *** WHY THIS EXISTS: A GETTER NOTHING CALLS IS AN UNREADABLE INSTRUMENT. ***
# Consider a getter such as getRxTimeoutCount() that is made an acceptance
# criterion ("It must read 0.") while NOTHING IN THE TREE CALLS IT -- not a suite,
# not a utility, not an example. The criterion is unreadable by any vehicle that
# exists, so a run could neither satisfy nor violate it, and the only correct
# report is UNMET rather than met.
#
# That is a recurring shape: the unread counter reported as 0, and the health
# gate that could never report illness.
# A check that cannot fail has verified nothing. An acceptance criterion whose
# INSTRUMENT HAS NO CALLER is the same defect one layer up.
#
# WHAT IT CHECKS. Every `PUB get*()` / `PUB *Warnings()`-style accessor the
# driver exposes is matched against call sites across the whole tree. A getter
# with zero callers is not automatically a defect -- it may be a deliberate
# public API for a USER's program, which is the whole point of a driver. So the
# output separates two populations and says which is which:
#
#   UNREAD  -- no caller anywhere. Fine for a user-facing API; NOT fine the
#              moment anything asks a run to assert on it.
#   READ    -- has at least one caller, named.
#
# It is deliberately ADVISORY and never fails a build. The judgement "should
# this one have a reader?" belongs to a person. What the script removes is the
# possibility of NOT KNOWING -- which is exactly what went wrong.
#
# SCOPE IS COMPUTED, not listed: the getters come from the driver's own PUB
# lines, the call sites from every .spin2 in the tree except the driver itself
# and the frozen v161 archive copy. A getter added tomorrow is covered tomorrow.
#
# Usage:  tools/check_getter_reachability.sh [--unread-only]

set -uo pipefail

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DRIVER="src/micro_sd_fat32_fs.spin2"
[[ -f "$DRIVER" ]] || { echo -e "${RED}Driver not found -- nothing checked.${NC}"; exit 2; }

UNREAD_ONLY=0
[[ "${1:-}" == "--unread-only" ]] && UNREAD_ONLY=1

echo -e "${CYAN}Getter reachability -- can anything in this tree READ what the driver reports?${NC}"

# ---- the getters, from the driver's own PUB lines ----------------------------
mapfile -t GETTERS < <(grep -oE '^PUB +(get|debugGet)[A-Za-z0-9_]+' "$DRIVER" \
                       | awk '{print $2}' | sort -u)

if [[ "${#GETTERS[@]}" -eq 0 ]]; then
    echo -e "  ${RED}No getters parsed from $DRIVER -- the derivation FAILED.${NC}"
    echo    "  That is not 'nothing to check'. Fix it before trusting a clean run."
    exit 2
fi

# ---- the call sites: every .spin2 EXCEPT the driver and the frozen archive ---
# The tree to search is the source-SHA scope (lib_scope.sh), not a list spelled here.
. "$ROOT/tools/lib_scope.sh" && scope_load "$ROOT" || {
    echo -e "  ${RED}The source-SHA scope is unreadable -- nothing checked.${NC}"; exit 2; }
mapfile -t VEHICLES < <(find "${SOURCE_SCOPE[@]}" -name '*.spin2' \
                        ! -path "$DRIVER" \
                        ! -name 'micro_sd_fat32_fs_v161.spin2' 2>/dev/null | sort)

echo "  scope: ${#GETTERS[@]} public getter(s) in the driver, ${#VEHICLES[@]} vehicle(s) searched"
echo ""

unread=0
read_ok=0
: > /tmp/.getter_unread.$$

for g in "${GETTERS[@]}"; do
    # a CALL is "<something>.<getter>" -- the object-reference form. The driver's
    # own internal uses are excluded by construction: it is not in VEHICLES.
    callers=$(grep -lE "\.${g}[[:space:]]*\(" "${VEHICLES[@]}" 2>/dev/null | wc -l | tr -d ' ')
    if [[ "$callers" -eq 0 ]]; then
        printf "  ${YELLOW}UNREAD${NC}  %-34s no caller anywhere in the tree\n" "$g"
        echo "$g" >> /tmp/.getter_unread.$$
        unread=$((unread + 1))
    else
        read_ok=$((read_ok + 1))
        if [[ "$UNREAD_ONLY" -eq 0 ]]; then
            who=$(grep -lE "\.${g}[[:space:]]*\(" "${VEHICLES[@]}" 2>/dev/null \
                  | sed 's|.*/||' | head -3 | tr '\n' ' ')
            printf "  ${GREEN}READ${NC}    %-34s %s%s\n" "$g" "$who" \
                   "$([[ "$callers" -gt 3 ]] && echo "(+$((callers - 3)) more)")"
        fi
    fi
done
rm -f /tmp/.getter_unread.$$

echo ""
echo -e "  ${CYAN}$read_ok read by something, $unread unread.${NC}"
echo ""
echo -e "  ${YELLOW}UNREAD is not automatically a defect${NC} -- a driver may expose a getter purely"
echo    "  for a user's own program, and several here are exactly that."
echo -e "  ${RED}It IS a defect the moment a run sheet, a release gate or a test asserts on one.${NC}"
echo    "  An acceptance criterion whose instrument has no caller cannot fail, and a check"
echo    "  that cannot fail has verified nothing. Before writing \"it must read N\" into any"
echo    "  run sheet, confirm the getter appears in the READ list above."
exit 0
