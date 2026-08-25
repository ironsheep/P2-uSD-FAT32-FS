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
