#!/bin/bash
#
# test_run_apparatus_checks.sh -- the three keys run_apparatus.sh judges itself after each run
# (host_expect, host_clock and nonce_differs_from, HOW IT JUDGES in its header) each fail when
# what they state does not hold, and hold when it does; and the arms run in one byte order, an arm
# whose nonce is compared with another's coming after it.
#
# Usage:  bash tools/test_run_apparatus_checks.sh
#
# It sources run_apparatus.sh, which then defines app_host_checks(), app_arm_list() and
# app_check_arm_order() and stops before it checks, builds or runs anything, and feeds those
# functions canned logs and .expect files written to a temp directory: the functions the runner
# calls, not a copy of them. Nothing touches the real tree or the hardware.
#
# Cases:
#   wired             run_apparatus.sh's run loop calls app_host_checks on each readable log and
#                     adds what it reports to the arm's disagreements
#   no keys           an .expect that states none of the three keys is not judged, on a log whose
#                     host readings are not empty: nothing reported
#   expect holds      host_expect= of a reason the host gives for the log: nothing reported
#   expect absent     host_expect= of a reason it does not give: "host_expect: not found [...]"
#   expect one of two host_expect= of a reason given and one not: only the one not given is reported
#   clock holds       host_clock= of a clock rule the log breaks: nothing reported
#   clock absent      host_clock= of a rule it does not break: "host_clock: not found [...]"
#   clock one of two  host_clock= of a rule broken and one not: only the one not broken is reported
#   expect not clock  a host_expect= needle is read from the declaration's reasons, not the clock's
#   nonce differs     two logs of different nonces: nothing reported
#   nonce same        two logs of one nonce: "two runs gave the same nonce"
#   nonce split       a nonce line the capture split at a timestamp is read whole
#   nonce not run     the other arm left no .logpath: "did not run before this arm"
#   nonce no log      the other arm's .logpath names no readable log: "ran and left no readable log"
#   nonce missing     this run's log carries no nonce line: "a PER-RUN NONCE line is missing"
#   arm order wired   run_apparatus.sh holds no for loop over a *.expect glob, four loops over the one
#                     arm list, and the order refusal with its exit 2
#   arm order         the arm list is in byte order under a locale whose glob reverses the pair (when
#                     none is installed, the note says only the wiring checks guard it), an arm
#                     compared with an earlier one passes, and one compared with a later
#                     one is refused naming both
#   portability       this test holds none of the constructs bash 3.2 lacks
#
# Bash 3.2 clean.

HERE="$(cd "$(dirname "$0")" && pwd)"
W="$(mktemp -d "${TMPDIR:-/tmp}/run_apparatus_checks_test.XXXXXX")" || { echo "cannot make a temp directory"; exit 2; }
trap 'rm -rf "$W"' EXIT

. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }
. "$HERE/run_apparatus.sh" || { echo "cannot source $HERE/run_apparatus.sh"; exit 2; }
type app_host_checks >/dev/null 2>&1 || { echo "run_apparatus.sh defines no app_host_checks"; exit 2; }

RUN="$W/run"                                            # the run directory, where each arm's .logpath is
mkdir -p "$RUN" || exit 2

# canned_log <file> <transcript line>... -- a log as run_test.sh leaves it: each line behind a
# timestamp, then the BUILD line run_test.sh appends, asking for 320 MHz.
canned_log() {
    local f="$1" l
    shift
    {
        printf '=== Headless Mode Session Started at 2026-11-20T12:00:00.001 ===\n'
        for l in "$@"; do
            printf '[2026-11-20T12:00:01.800] %s\n' "$l"
        done
        printf '[2026-11-20T12:00:02.605] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown\n'
        printf '=== Headless Mode Session Ended at 2026-11-20T12:00:02.630 ===\n'
        printf '[SYSTEM] run_test.sh BUILD clock_hz=320000000 defines=\n'
    } > "$f"
}
# expect_file <file> <key=value line>... -- an .expect holding those lines
expect_file() {
    local f="$1"
    shift
    printf '%s\n' "$@" > "$f"
}
# check <name> <log> <expect> -- runs app_host_checks; sets DIFF
check() {
    app_host_checks "$2" "$3" "$RUN"
    DIFF="$APP_HOST_DIFF"
}
holds() {        # holds <name> <log> <expect>: nothing reported
    check "$@"
    expect_eq "$1" "$DIFF" ""
}
reports() {      # reports <name> <log> <expect> <fragment>: the fragment is reported
    check "$1" "$2" "$3"
    expect_has "$1" "$DIFF" "$4"
}

EXP_REASON='the declaration lost its head'
CLK_REASON='1 clock reading(s) differ from 320000000 Hz, the first clkfreq=320000001 on the CLOCK END line'

# A declaration with no head (an "EXPECT: asserts=" line and no "EXPECT: tests=" line), and a clock
# read at the end one hertz from the one the build asked for: both host readings are not empty.
LOST="$W/lost.log"
canned_log "$LOST" \
    'Cog0  * CLOCK: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' \
    'Cog0  * EXPECT: asserts=1 bare=0' \
    'Cog1  * Test #1: one assertion' \
    'Cog1    an assertion: 7' \
    'Cog1     -> pass [assert]' \
    'Cog0  * CLOCK END: clkfreq=320_000_001 RT_CLKFREQ=320_000_000' \
    'Cog0  * 1 Tests - Pass: 1, Fail: 0'

# The premise every host_expect/host_clock case rests on: the host's own readings of LOST.
rv_scan_markers "$LOST"
expect_has "premise: the declaration reason" "$RV_EXP_WHY" "$EXP_REASON"
expect_has "premise: the clock reason" "$RV_CLK_WHY" "$CLK_REASON"

# wired: the run loop calls the function on each readable log and keeps what it reports.
calls=$(grep -cE '^ +app_host_checks "\$log" "\$exp" "\$OUT_DIR"$' "$HERE/run_apparatus.sh")
expect_eq "wired: app_host_checks is called once in the run loop" "$calls" "1"
kept=$(grep -cF 'diff_extra="${diff_extra}${diff_extra:+; }$APP_HOST_DIFF"' "$HERE/run_apparatus.sh")
expect_eq "wired: what it reports is added to the arm's disagreements" "$kept" "1"

E="$W/case.expect"

expect_file "$E" 'totals=1/1/0' 'lines=COG MAP'
holds "no keys" "$LOST" "$E"

expect_file "$E" "host_expect=$EXP_REASON"
holds "expect holds" "$LOST" "$E"

expect_file "$E" 'host_expect=a reason the host does not give'
reports "expect absent" "$LOST" "$E" "host_expect: not found [a reason the host does not give]"

expect_file "$E" "host_expect=$EXP_REASON|a reason the host does not give"
reports "expect one of two" "$LOST" "$E" "host_expect: not found [a reason the host does not give]"
expect_lacks "expect one of two: the reason given is not reported" "$DIFF" "not found [$EXP_REASON]"

expect_file "$E" "host_clock=$CLK_REASON"
holds "clock holds" "$LOST" "$E"

expect_file "$E" 'host_clock=a clock rule the log does not break'
reports "clock absent" "$LOST" "$E" "host_clock: not found [a clock rule the log does not break]"

expect_file "$E" "host_clock=$CLK_REASON|a clock rule the log does not break"
reports "clock one of two" "$LOST" "$E" "host_clock: not found [a clock rule the log does not break]"
expect_lacks "clock one of two: the rule broken is not reported" "$DIFF" "not found [$CLK_REASON]"

expect_file "$E" "host_expect=$CLK_REASON"
reports "expect not clock" "$LOST" "$E" "host_expect: not found [$CLK_REASON]"

# The nonce: this run's log against the log of the arm named, which the run directory points to.
nonce_log() {    # nonce_log <file> <nonce line, or nothing>
    if [[ -n "$2" ]]; then
        canned_log "$1" 'Cog0  * CLOCK: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' "Cog0  $2" \
            'Cog0  * CLOCK END: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' 'Cog0  * 1 Tests - Pass: 1, Fail: 0'
    else
        canned_log "$1" 'Cog0  * CLOCK: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' \
            'Cog0  * CLOCK END: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' 'Cog0  * 1 Tests - Pass: 1, Fail: 0'
    fi
}
OTHER="$W/other.log"
nonce_log "$OTHER" '* PER-RUN NONCE: $1A2B_3C4D'
printf '%s\n' "$OTHER" > "$RUN/arm_first.logpath"
expect_file "$E" 'nonce_differs_from=arm_first'

nonce_log "$W/differs.log" '* PER-RUN NONCE: $5E6F_7081'
holds "nonce differs" "$W/differs.log" "$E"

nonce_log "$W/same.log" '* PER-RUN NONCE: $1A2B_3C4D'
reports "nonce same" "$W/same.log" "$E" 'two runs gave the same nonce'

# The capture split the line after "NON": the second half is a raw line of its own.
canned_log "$W/split.log" 'Cog0  * CLOCK: clkfreq=320_000_000 RT_CLKFREQ=320_000_000' 'Cog0  * PER-RUN NON' \
    'CE: $1A2B_3C4D' 'Cog0  * 1 Tests - Pass: 1, Fail: 0'
reports "nonce split" "$W/split.log" "$E" "this run's nonce \$1A2B_3C4D is arm_first's"

expect_file "$W/not_run.expect" 'nonce_differs_from=arm_never_run'
reports "nonce not run" "$W/differs.log" "$W/not_run.expect" 'arm_never_run did not run before this arm'

printf '\n' > "$RUN/arm_no_log.logpath"
expect_file "$W/no_log.expect" 'nonce_differs_from=arm_no_log'
reports "nonce no log" "$W/differs.log" "$W/no_log.expect" 'arm_no_log ran and left no readable log'

nonce_log "$W/missing.log" ''
reports "nonce missing" "$W/missing.log" "$E" 'a PER-RUN NONCE line is missing (this run [], arm_first [$1A2B_3C4D])'

# arm order, wired: no loop walks the .expect files by a glob, the five loops that walk the arms
# (roster, keys, build, the sealed-binary preflight, run) walk the one list, and the order refusal exits 2.
globs=$(grep -cE 'for .* in .*\*\.expect' "$HERE/run_apparatus.sh")
expect_eq "arm order wired: no for loop walks a *.expect glob" "$globs" "0"
loops=$(grep -c 'for name in "${APP_ARMS\[@\]}"' "$HERE/run_apparatus.sh")
expect_eq "arm order wired: five loops walk the arm list" "$loops" "5"
refusal=$(grep -A3 'if ! order_msg="$(app_check_arm_order "$APP_REL")"' "$HERE/run_apparatus.sh" | grep -c 'exit 2')
expect_eq "arm order wired: the order refusal exits 2" "$refusal" "1"

# arm order: the arms run in byte order whatever the locale, and an arm compared with another comes
# after it. x_b.expect states nonce_differs_from=x. A shell glob follows the locale's collation,
# which may differ between hosts, so under some locale a glob walks x_b.expect before x.expect, where
# byte order puts x first. The x/x_b pair is a stand-in for the real pair (nonce_rerun and
# nonce_rerun_same): the stand-in reverses under a collation that ignores punctuation and under
# one that puts '_' below '.', the real pair only under the second. Where a locale that reverses
# the pair is installed, the case proves that app_arm_list does not depend on the locale; where
# none is, it says NOT EXERCISED and only the wiring checks above guard the run loops.
ORD="$W/order"
mkdir -p "$ORD" || exit 2
expect_file "$ORD/x.expect" 'totals=1/1/0'
expect_file "$ORD/x_b.expect" 'nonce_differs_from=x'
REVERSING=""
for loc in en_US.utf8 en_US.UTF-8; do
    if [[ "$(LC_ALL=$loc; cd "$ORD" && echo *.expect)" == "x_b.expect x.expect" ]]; then REVERSING="$loc"; break; fi
done
if [[ -z "$REVERSING" ]]; then
    echo "arm order: NOT EXERCISED -- no installed locale here collates x_b.expect before x.expect, so the checks below run under C and only the wiring checks above guard the run loops against a glob"
    REVERSING=C
fi
LC_ALL="$REVERSING" app_arm_list "$ORD"
expect_eq "arm order: byte order under $REVERSING" "${APP_ARMS[*]}" "x x_b"
expect_eq "arm order: the compared arm comes first" "$(app_check_arm_order "$ORD")" ""
expect_eq "arm order: held" "$(app_check_arm_order "$ORD" >/dev/null; echo $?)" "0"
expect_file "$ORD/x.expect" 'nonce_differs_from=x_b'
rm -f "$ORD/x_b.expect"
expect_file "$ORD/x_b.expect" 'totals=1/1/0'
app_arm_list "$ORD"
reports_order="$(app_check_arm_order "$ORD")"
expect_has "arm order: an arm compared with a later one is refused, both named" "$reports_order" "x has nonce_differs_from=x_b, but x_b does not come before x"

# portability: bash 3.2 lacks these; this test must hold none
BANNED='declare -'"A|mapfile|readarray|\\$\\{[A-Za-z_0-9]+(,,|\\^\\^|@L|@U)|<\\(|&>>|\\|&"
hits=$(grep -nE "$BANNED" "$HERE/test_run_apparatus_checks.sh" | grep -v 'BANNED=' | grep -v '^[0-9]*:#' || true)
if [ -z "$hits" ]; then ok; else bad "portability: test_run_apparatus_checks.sh holds a construct bash 3.2 lacks: $hits"; fi

echo "test_run_apparatus_checks: $PASS checks passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
