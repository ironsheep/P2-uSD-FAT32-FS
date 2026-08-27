#!/bin/sh
# check_end_session.sh -- catch a diagnostic whose END_SESSION is unreachable.
#
# WHY THIS EXISTS. Bench session 46 lost a full run to this: a band-report block was
# wrapped in "if not isTooth" by a mechanical re-indent, and the closing waitms/
# END_SESSION were carried INSIDE the conditional. On any periodic result the method
# returned with no marker and run_test.sh sat until timeout -- and every rung on the
# reference card was periodic, so it was 100% of runs.
#
# The trap is that THE TRANSCRIPT LOOKS COMPLETE. All the measurement output is there and
# correct; only the final system line distinguishes a finished run from a killed one. A
# scripted sweep burns a full timeout per invocation while still printing plausible data.
#
# The check: the LAST END_SESSION in a file must sit at method-body indent (4 spaces).
# Deeper than that means it is nested inside a conditional or loop and some path returns
# without it. Not a proof of reachability -- a cheap check for the shape that bit us.
# *** A GATE THAT FINDS NO FILES HAS NOT PASSED; IT HAS NOT RUN. ***
# This script was argument-driven only, so `./check_end_session.sh` with no arguments
# fell straight through the loop and exited 0 having checked nothing -- a permanent
# false green for any caller that invoked it bare. That is the same defect found in
# four other gates on 2026-08-26, and it is why this one was invoked by nothing: it
# could not be used as a standalone gate. It now defaults to finding its own work.
#
# ROOT is overridable ONLY so this refusal can be falsified from an empty directory --
# a guard nobody has watched fail is a guard nobody has tested.
ROOT=${ROOT:-"$(cd "$(dirname "$0")/.." && pwd)"}

if [ $# -eq 0 ]; then
    # Default scope: every .spin2 that HAS an END_SESSION marker. Files without one are
    # libraries and are not in scope -- the "NO END_SESSION AT ALL" arm below stays for
    # explicitly-named files, where absence IS the finding.
    set -- $(find "$ROOT" -name '*.spin2' -type f -exec grep -l 'debug("END_SESSION")' {} \; 2>/dev/null | sort)
    if [ $# -eq 0 ]; then
        echo "REFUSING TO PASS -- found no .spin2 file containing END_SESSION under:" >&2
        echo "  $ROOT" >&2
        echo "" >&2
        echo "This project has many. Finding none means the search is wrong, not that" >&2
        echo "the tree is clean. A gate that checked nothing must not report success." >&2
        exit 2
    fi
fi

status=0
for f in "$@"; do
    line=$(grep -n 'debug("END_SESSION")' "$f" | tail -1)
    [ -z "$line" ] && { printf '%-46s NO END_SESSION AT ALL\n' "$f"; status=1; continue; }
    n=${line%%:*}
    ind=$(sed -n "${n}p" "$f" | sed 's/[^ ].*//' | wc -c)
    ind=$((ind - 1))
    if [ "$ind" -gt 4 ]; then
        printf '%-46s line %-5s indent %-3s NESTED -- some path returns without it\n' "$f" "$n" "$ind"
        status=1
    else
        printf '%-46s line %-5s indent %-3s ok\n' "$f" "$n" "$ind"
    fi
done
exit $status
