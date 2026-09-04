#!/usr/bin/env bash
#
# check_shipped_tiers.sh — does every SHIPPED program declare only flags that are
# shippable?
#
# WHY THIS EXISTS. Seven programs under src/UTILS/ and src/DEMO/ declared
# `#pragma exportdef SD_INCLUDE_ALL` and were therefore built with every
# diagnostic tier the driver has. Two of them are BENCHMARKS: a user runs
# SD_performance_benchmark to find out how fast this driver is on their card,
# and it was measuring a driver carrying ~1_686 sysclks/sector of DEBUG staging
# that a production build compiles out (R43, 2026-09-02) -- about 2.9% on the
# read path at 25 MHz. Output that misdescribes what the shipped code does is
# user-affecting by the CLAUDE.md release gate.
#
# check_instrumentation.sh audits the DRIVER's own staging. Nothing audited its
# CONSUMERS' declarations, which is how six shipped programs came to carry the
# never-shippable TEST_HOOKS tier until f51d415.
#
# *** BOTH INPUTS ARE COMPUTED, NEITHER IS A LIST. ***
#
#   WHAT SHIPS comes from .github/workflows/release.yml's own `cp` lines -- the
#   file that literally decides what a user receives. A new shipped utility is
#   covered the day it is added to the release, with no edit here. The one
#   exclusion is src/regression-tests/, which ships as source for a user to run
#   against their own card and IS the Test tier by definition.
#
#   WHICH FLAGS ARE SHIPPABLE comes from the Category column of the flag table
#   in DOCs/CONDITIONAL-COMPILATION-GUIDE.md -- the same table the punch list
#   classifies by. Application and Utility ship; Diagnostic, Test and All do
#   not. A flag the guide does not classify is reported as UNKNOWN rather than
#   assumed innocent: an unclassified flag cannot be certified shippable.
#
# A hand-maintained list on either side would certify history. This certifies
# the tree.
#
# FALSE-NEGATIVE BEHAVIOUR: if either input cannot be read, the script says so
# and exits non-zero rather than reporting clean. A gate that cannot find its
# own scope has not checked anything.
#
# Advisory. It never edits anything. Same family as check_instrumentation.sh,
# check_doc_counts.sh and check_style.sh.
#
# Usage:  tools/check_shipped_tiers.sh [--verbose]

set -uo pipefail

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERBOSE=0
[[ "${1:-}" == "--verbose" ]] && VERBOSE=1

RELEASE_YML=".github/workflows/release.yml"
GUIDE="DOCs/CONDITIONAL-COMPILATION-GUIDE.md"

for f in "$RELEASE_YML" "$GUIDE"; do
    [[ -f "$f" ]] || { echo -e "${RED}Cannot find $f -- scope is underivable, nothing was checked.${NC}"; exit 2; }
done

echo -e "${CYAN}Shipped-tier audit -- do shipped programs declare only shippable flags?${NC}"

# ---- input 1: WHAT SHIPS, from the release workflow's own copy lines ---------
mapfile -t SHIPPED < <(grep -oE 'cp src/[A-Za-z0-9_/.-]+\.spin2' "$RELEASE_YML" \
                       | sed 's/^cp //' \
                       | grep -v '^src/regression-tests/' \
                       | sort -u)

if [[ "${#SHIPPED[@]}" -eq 0 ]]; then
    echo -e "  ${RED}No shipped .spin2 found in $RELEASE_YML -- the scope derivation FAILED.${NC}"
    echo    "  This is not 'nothing to check'. Fix the derivation before trusting a clean run."
    exit 2
fi

# ---- input 2: WHICH FLAGS SHIP, from the guide's Category column -------------
# ANCHORED TO THE TABLE THAT HAS A "Category" COLUMN, and the column index is
# FOUND, not assumed. The guide holds more than one flag-keyed table -- the
# observe/alter/break table keys on the same flag names and its third column is
# a shippability sentence -- so a bare "row mentioning SD_INCLUDE_*" match reads
# prose as a category. It did exactly that on first run.
declare -A CATEGORY
while IFS='|' read -r flag cat; do
    CATEGORY["$flag"]="$cat"
done < <(awk -F'|' '
    # header row: locate the Category column by NAME
    !col && /^\|/ {
        for (i = 2; i < NF; i++) {
            h = $i; gsub(/[ \t*`]/, "", h)
            if (h == "Category") { col = i }
            if (h == "Flag")     { fcol = i }
        }
        if (col && fcol) next
    }
    col && /^\|/ {
        f = $fcol; gsub(/[ \t*`]/, "", f)
        if (f !~ /^SD_INCLUDE_[A-Z_]+$/) { if (f == "" || f ~ /^-+$/) next; else exit }
        c = $col; gsub(/[ \t*`]/, "", c)
        print f "|" c
        next
    }
    col && !/^\|/ { exit }        # table ended
' "$GUIDE")

if [[ "${#CATEGORY[@]}" -eq 0 ]]; then
    echo -e "  ${RED}No flag categories parsed from $GUIDE -- the tier derivation FAILED.${NC}"
    exit 2
fi

echo "  scope: ${#SHIPPED[@]} shipped program(s) from $RELEASE_YML (regression-tests excluded by tier)"
echo "  tiers: ${#CATEGORY[@]} flag(s) classified in $GUIDE; Application and Utility ship"
echo ""

# ---- the check ---------------------------------------------------------------
findings=0
clean=0
declared_total=0

for file in "${SHIPPED[@]}"; do
    [[ -f "$file" ]] || {
        printf "  ${RED}%-42s${NC} named by release.yml but NOT IN THE TREE\n" "$file"
        findings=$((findings + 1)); continue
    }
    mapfile -t FLAGS < <(grep -oE '^#pragma exportdef +SD_INCLUDE_[A-Z_]+' "$file" \
                         | awk '{print $3}' | sort -u)
    [[ "${#FLAGS[@]}" -eq 0 ]] && continue          # declares nothing: nothing to judge

    bad=""
    for flag in "${FLAGS[@]}"; do
        declared_total=$((declared_total + 1))
        cat="${CATEGORY[$flag]:-}"
        case "$cat" in
            Application|Utility) ;;
            "")                  bad+=" $flag(UNCLASSIFIED)" ;;
            *)                   bad+=" $flag($cat)" ;;
        esac
    done

    if [[ -n "$bad" ]]; then
        printf "  ${RED}%-42s${NC}%s\n" "$file" "$bad"
        findings=$((findings + 1))
    else
        clean=$((clean + 1))
        [[ "$VERBOSE" -eq 1 ]] && printf "  ${GREEN}%-42s${NC} %s\n" "$file" "${FLAGS[*]}"
    fi
done

echo ""
if [[ "$findings" -eq 0 ]]; then
    echo -e "  ${GREEN}Clean -- every shipped program declares only Application/Utility flags.${NC}"
    echo -e "  ${GREEN}(discriminates: $clean program(s) with $declared_total declaration(s) examined and passed)${NC}"
    exit 0
fi

echo -e "  ${RED}$findings shipped program(s) declare a non-shippable flag.${NC}"
echo -e "  ${YELLOW}A Diagnostic or Test flag in a shipped program means the binary a user runs${NC}"
echo -e "  ${YELLOW}is not the binary this project certifies -- and if the program MEASURES${NC}"
echo -e "  ${YELLOW}anything, its numbers describe a driver nobody ships.${NC}"
exit 1
