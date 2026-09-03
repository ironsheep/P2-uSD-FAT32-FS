#!/usr/bin/env bash
#
# check_plan_progress.sh -- how many bench crossings since the PLAN last advanced.
#
# WHY THIS EXISTS, AND IT IS THE SAME ARGUMENT check_punch_list.sh MADE. On 2026-09-02 the
# backlog was uncountable, so nobody could act on its trend; it was instrumented and closure
# went 18% -> 29% within two days, because a rendered verdict changes what a session does.
# THE PLAN WAS NEVER INSTRUMENTED, and by 2026-09-03 it had drifted exactly the way the
# backlog had: five bench crossings, ~25 hardware runs, and ZERO of the four-wire campaign
# tasks (#133/#134/#135) advanced. Not one crossing commit named a plan item. Work flows to
# what is measured.
#
# ⛔ THE ASYMMETRY THIS CORRECTS. Every standing rule in this project pushes work TOWARD
# findings: three dispositions at discovery, you-touched-it-you-own-it is absolute, no user
# defect ships silently, latent defects fixed immediately, and a WIP cap whose own verdict
# says "the session opens with burn-down, NOT new work". Each is right. Together they mean a
# finding outranks the plan structurally, every time, and nothing anywhere pushes back. This
# is the push-back, and it is deliberately a VERDICT rather than a veto -- a finding that
# genuinely blocks the plan should still win, it just has to be said out loud.
#
# THE CONTRACT. Every crossing commit -- subject beginning "Crossing N:" -- carries a trailer:
#
#     Plan-Item: #133
#     Plan-Item: none -- <why this crossing carries no plan work>
#
# The reason on a `none` is mandatory. An unexplained `none` is how five crossings went by.
# ⭐ THE TRAILER IS IN GIT, NOT A LEDGER, so it cannot drift and needs no maintenance: the
# crossing commit is already written at exactly the moment the bench's next hours are being
# allocated, which is the only moment the question can still change the answer.
#
# Exit 1 when the newest crossing has NO trailer (the contract is broken and the count is a
# lie). Exit 0 otherwise, INCLUDING a bad streak -- a streak is a finding to act on, not a
# broken build. Run it from tools/.

set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; BOLD=$'\033[1m'; NC=$'\033[0m'

STREAK_LIMIT=2          # crossings without a plan item before the verdict turns
LOOKBACK=40             # crossings to consider

# Newest first. A crossing is a commit whose SUBJECT starts "Crossing N:".
mapfile_compat() { while IFS= read -r __l; do printf '%s\n' "$__l"; done; }
CROSSINGS=$(git -C "$ROOT" log --format='%h%x1f%s%x1f%b%x1e' | tr -d '\n' | tr '\036' '\n' \
            | grep -iE '^[0-9a-f]+'$'\x1f''Crossing [0-9]' | head -n "$LOOKBACK")

if [[ -z "$CROSSINGS" ]]; then
    echo ""
    echo -e "${RED}No crossing commits found -- REFUSING.${NC}"
    echo "  A subject beginning \"Crossing N:\" is how a crossing is identified."
    echo "  Discovering nothing is not the same as a clean result."
    exit 2
fi

echo ""
echo -e "${CYAN}Plan progress -- crossings since a plan item advanced${NC}"
echo ""

streak=0; total=0; withitem=0; newest_missing=0; first=1
while IFS=$'\x1f' read -r sha subject body; do
    [[ -z "$sha" ]] && continue
    total=$((total + 1))
    item=$(printf '%s' "$body" | grep -iE '^Plan-Item:' | head -1 | sed 's/^[Pp]lan-[Ii]tem:[[:space:]]*//')
    if [[ -z "$item" ]]; then
        [[ $first -eq 1 ]] && newest_missing=1
        printf "  ${RED}%-9s %-52s no Plan-Item trailer${NC}\n" "$sha" "$(printf '%.52s' "$subject")"
        [[ $streak -ge 0 ]] && streak=$((streak + 1))
    elif [[ "$item" =~ ^[Nn]one ]]; then
        printf "  ${YELLOW}%-9s %-52s %s${NC}\n" "$sha" "$(printf '%.52s' "$subject")" "$(printf '%.34s' "$item")"
        streak=$((streak + 1))
    else
        withitem=$((withitem + 1))
        printf "  ${GREEN}%-9s %-52s %s${NC}\n" "$sha" "$(printf '%.52s' "$subject")" "$(printf '%.34s' "$item")"
        break        # newest-first: the streak ends at the first crossing that carried one
    fi
    first=0
done <<< "$CROSSINGS"

echo ""
echo -e "  crossings inspected ${BOLD}${total}${NC}   consecutive without a plan item ${BOLD}${streak}${NC}   (limit ${STREAK_LIMIT})"
echo ""

rc=0
if [[ $newest_missing -eq 1 ]]; then
    echo -e "  ${RED}The newest crossing carries no Plan-Item trailer, so this count is a floor.${NC}"
    echo    "  Add one to the crossing commit: a task id, or \"none -- <reason>\"."
    rc=1
fi

if [[ $streak -eq 0 ]]; then
    echo -e "  ${GREEN}VERDICT: on plan. The last crossing carried plan work.${NC}"
elif [[ $streak -le $STREAK_LIMIT ]]; then
    echo -e "  ${GREEN}VERDICT: within tolerance. ${streak} crossing(s) of findings work is normal;${NC}"
    echo    "           the next sheet should carry a plan item."
else
    echo -e "  ${YELLOW}VERDICT: OFF PLAN for ${streak} crossings. The next sheet leads with a plan item.${NC}"
    echo    "           This is the counterweight biting, not a build failure. Every other standing"
    echo    "           rule in this project pushes work toward findings; nothing else pushes back."
    echo    "           ⭐ Before requesting a run, check whether an artifact on disk already answers"
    echo    "           it -- tools/cap_measure.py over an existing .cap closed #133 for free."
fi
echo ""
exit $rc
