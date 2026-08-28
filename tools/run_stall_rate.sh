#!/usr/bin/env bash
# run_stall_rate.sh -- UNATTENDED overnight harness: measure the STALL RATE of the
# four intermittent suites on ONE seated card.  No card swap, ever.
#
# WHY THIS SHAPE.  The arm-2 defect is INTERMITTENT (D1: read_write timed out at
# 91 s and 300 s, then passed 49/0 in 66 s).  For an intermittent fault the
# governing number is the RATE, and no single run can produce it -- only
# repetition can.  Repetition is also the one thing that costs the operator
# nothing, because it needs no card change: it runs at dinner or overnight.
#
# BUDGETS ARE MEASURED, NOT GUESSED.  Sized from 430 archived runs, per suite:
#   suite         worst HEALTHY duration   worst HEALTHY silence   budget here
#   read_write            104.9 s                  25.2 s            150 s
#   seek                   27.1 s                  24.3 s             60 s
#   multicog                3.2 s                   1.2 s             45 s
#   cogcwd                  4.7 s                   1.2 s             45 s
# A stall therefore costs ~45-150 s instead of the 300-1800 s spent so far, so a
# night yields roughly 100-200 cycles rather than a dozen.
#
# ⛔ NO FORMAT BETWEEN CYCLES, deliberately.  D2 cell (a) already proved a
# freshly-formatted volume stalls, so accumulated state is not required; keeping
# every cycle identical is what makes the resulting rate a clean number.
#
# Usage:  ./run_stall_rate.sh [cycles]        (default: run until stopped)
#         Ctrl-C is safe -- the tally file is written after every single run.

set -u
cd "$(dirname "$0")" || exit 1

CYCLES="${1:-0}"                       # 0 = until stopped
STAMP=$(date +%y%m%d-%H%M%S)
TALLY="logs/stall_rate_${ARM_LABEL}_${STAMP}.tsv"
BATON=".claude/baton-round-16"
BATON_SH="$HOME/.claude/skills/dual-agent-handoff/references/baton.sh"

# suite:budget -- see the table above. Overridable on the command line so a limb can
# use the SHARPEST probes rather than the broadest set: on 2026-08-27 the observed
# failure rates were multicog 3/4, cogcwd 2/3, read_write 4/5, and the first two also
# carry the shortest budgets, so they yield the most information per minute.
if [ "$#" -gt 0 ]; then
    SUITES=("$@")
else
    SUITES=(
        "SD_RT_multicog_tests:45"
        "SD_RT_cogcwd_tests:45"
    )
fi

printf 'cycle\tsuite\toutcome\telapsed_s\tbinary_log\tlast_test\tlog\n' > "$TALLY"
echo "stall-rate harness -- arm: $ARM_LABEL -- tally: $TALLY"
echo "card must NOT be changed for the duration of this run."

beat() {
    [ -x "$BATON_SH" ] || return 0
    [ -f "../$BATON" ] && "$BATON_SH" beat "../$BATON" bench "$1" >/dev/null 2>&1
}

cycle=0
while :; do
    cycle=$((cycle + 1))
    [ "$CYCLES" -gt 0 ] && [ "$cycle" -gt "$CYCLES" ] && break

    for entry in "${SUITES[@]}"; do
        suite="${entry%%:*}"; budget="${entry##*:}"
        beat "stall-rate cycle $cycle: $suite (budget ${budget}s)"

        t0=$(date +%s)
        ./run_test.sh "../src/regression-tests/${suite}.spin2" -t "$budget" >/dev/null 2>&1
        rc=$?
        el=$(( $(date +%s) - t0 ))

        log=$(ls -t "logs/${suite}_"*.log 2>/dev/null | head -1)
        outcome="unknown"; last="-"; bin="-"
        if [ -n "$log" ] && [ -f "$log" ]; then
            if grep -aq 'Shutdown initiated: End marker detected' "$log"; then
                outcome="PASS"
            elif grep -aq 'Shutdown initiated: Timeout' "$log"; then
                outcome="STALL"
            else
                outcome="INFRA"          # download/compile failure -- NOT a stall
            fi
            # last test line seen before the end: names where it stopped
            last=$(grep -a '\* Test #' "$log" | tail -1 | sed 's/.*\* Test #/#/' | cut -c1-46)
            [ -z "$last" ] && last="(no test scored)"
            # D3, free: does the transcript go binary, and does it track the stall?
            # A log with NULs reads as EMPTY to macOS grep, so this is also a guard
            # against believing a silent log.
            # ⛔ NOT grep for a NUL: bash strips \000 from a command substitution, so
            # the pattern becomes empty and matches EVERY file.  Compare the byte
            # count with and without NULs instead -- portable, and it cannot silently
            # succeed.
            raw=$(wc -c < "$log")
            stripped=$(LC_ALL=C tr -d '\000' < "$log" | wc -c)
            if [ "$raw" -ne "$stripped" ]; then bin="BINARY"; else bin="clean"; fi
        fi

        printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' \
               "$cycle" "$suite" "$outcome" "$el" "$bin" "$last" "$(basename "${log:-none}")" >> "$TALLY"
        echo "  cycle $cycle  $suite  $outcome  ${el}s  $last"
    done

    # running tally after every cycle, so an interrupted run is still a result
    echo "--- after cycle $cycle: outcome counts, and BINARY-log counts ---"
    awk -F'\t' 'NR>1 {n[$2"  "$3]++; if ($5=="BINARY") b[$2]++}
                 END {for (k in n) printf "  %-46s %s\n", k, n[k];
                      for (k in b) printf "  [binary transcript] %-27s %s\n", k, b[k]}' "$TALLY" | sort
done

echo "done. tally: $TALLY"
