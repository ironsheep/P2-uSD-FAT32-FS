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
#   retry             an arm whose run exits 2 with no log or an incomplete download is run once more
#                     with the identical command, and the comparison is made after the retry, on the
#                     retry's exit; a partial run (exit 2, download complete) is compared as it stands
#                     and run once; two exits of 2 that are not partial runs run it twice only, leave
#                     it no result and no comparison; any other exit runs once; the retry runs the
#                     identical argument vector; the unit returns 0 and carries nothing from one arm
#                     to the next; and run_apparatus.sh itself, copied into a temp tree with a
#                     run_test.sh that never downloads, reports the arm DOWNLOAD-FAILED, never
#                     MATCH, counts it in its own word and exits 1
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

# download retry: an exit of 2 has three causes. A run that never downloaded (no log, or a log with no
# completed download) is run once more with the identical command and the retry's exit is the arm's;
# a partial run (a completed download, a log that stops short) is a result and is run once. The
# fake arm runs through app_arm_run, the unit the run loop calls, with rv_compare_expect replaced by
# a stub that records how many attempts had been made when the comparison was made.
# fake_arm <count file> <dir> <rc:kind>... -- attempt n exits with the rc of its n-th spec after
# printing a "Log file:" line for a log of that kind: none (no log line), nodl (a log with no
# completed download) or dl (a log with one).
FAKE="$W/fake_arm.sh"
printf '%s\n' '#!/bin/bash' \
    'n=$(cat "$1" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$1"' \
    'dir="$2"; shift 2' \
    'i=1; for spec in "$@"; do' \
    '    if [[ $i -eq $n ]]; then' \
    '        rc="${spec%%:*}"; kind="${spec##*:}"; echo "attempt $n"' \
    '        case "$kind" in' \
    '            nodl) echo "[t] Compiling" > "$dir/attempt$n.log"; echo "Log file: $dir/attempt$n.log" ;;' \
    '            dl) printf "%s\n" "[t] Download completed successfully" "[t] Cog1 started" > "$dir/attempt$n.log"; echo "Log file: $dir/attempt$n.log" ;;' \
    '        esac' \
    '        exit "$rc"' \
    '    fi' \
    '    i=$((i + 1))' \
    'done' \
    'exit 0' > "$FAKE"
CNT="$W/count"
COMPARE_N=0; COMPARE_AT=""; COMPARE_RC=""
rv_compare_expect() {   # the stub: what the comparison saw
    COMPARE_N=$((COMPARE_N + 1)); COMPARE_AT="$(cat "$CNT")"; COMPARE_RC="$3"
    RV_CMP_DIFF=""; RV_CMP_GOT="stub"
    return 0
}
retry_case() {   # retry_case <rc:kind>...: runs the fake arm through app_arm_run with a fresh count
    rm -f "$CNT" "$W/arm.console" "$W/arm.console.first-attempt" "$W"/attempt*.log
    COMPARE_N=0; COMPARE_AT=""; COMPARE_RC=""
    app_arm_run fake "$W/arm.console" "$W/none.expect" bash "$FAKE" "$CNT" "$W" "$@" >"$W/arm.out"
}
retry_case 2:none 0:dl
expect_eq "retry: a run with no log then a success runs the arm twice" "$(cat "$CNT")" "2"
expect_eq "retry: the retry's exit is the arm's" "$APP_RC" "0"
expect_eq "retry: the retry is reported" "$APP_RETRIED" "1"
expect_eq "retry: the cause is named" "$APP_FIRST_CAUSE" "no-log"
expect_has "retry: the retry's console is the arm's" "$(cat "$W/arm.console")" "attempt 2"
expect_has "retry: the first attempt's console is kept" "$(cat "$W/arm.console.first-attempt")" "attempt 1"
expect_eq "retry: the comparison is made once, after the retry" "$COMPARE_N:$COMPARE_AT:$COMPARE_RC" "1:2:0"
expect_has "retry: the RETRIED line names the cause" "$(cat "$W/arm.out")" "RETRIED  fake: the first run exited 2 (no-log"
retry_case 2:nodl 0:dl
expect_eq "retry: a download that did not complete is retried" "$(cat "$CNT")" "2"
expect_eq "retry: its cause is named" "$APP_FIRST_CAUSE" "download-incomplete"
expect_eq "retry: its comparison is made after the retry" "$COMPARE_N:$COMPARE_AT:$COMPARE_RC" "1:2:0"
expect_eq "retry: the first attempt's log is kept" "$APP_FIRST_LOG" "$W/attempt1.log"
expect_has "retry: the RETRIED line names the first attempt's log" "$(cat "$W/arm.out")" "its log $W/attempt1.log"
retry_case 2:nodl 5:dl
expect_eq "retry: a retry that ran and did not pass is that result, exit 5" "$APP_RC" "5"
expect_eq "retry: it is compared with its exit" "$COMPARE_N:$COMPARE_AT:$COMPARE_RC" "1:2:5"
retry_case 2:dl 0:dl
expect_eq "retry: a partial run is run once" "$(cat "$CNT")" "1"
expect_eq "retry: a partial run is not marked retried" "$APP_RETRIED" "0"
expect_eq "retry: a partial run keeps exit 2 and is compared as it stands" "$APP_RC:$COMPARE_N:$COMPARE_AT:$COMPARE_RC" "2:1:1:2"
expect_eq "retry: a partial run is a result, not a download failure" "$APP_NO_RESULT" "0"
retry_case 2:nodl 2:dl
expect_eq "retry: a retry that is a partial run is a result" "$APP_NO_RESULT:$COMPARE_N:$COMPARE_RC" "0:1:2"
retry_case 2:nodl 2:nodl
expect_eq "retry: two download failures run the arm twice and no more" "$(cat "$CNT")" "2"
expect_eq "retry: two download failures leave exit 2 and no result" "$APP_RC:$APP_NO_RESULT" "2:1"
expect_eq "retry: an arm with no result is not compared" "$COMPARE_N" "0"
expect_has "retry: it is reported as DOWNLOAD-FAILED" "$(cat "$W/arm.out")" "DOWNLOAD-FAILED fake"
retry_case 2:none 2:none
expect_eq "retry: two runs with no log are no result" "$APP_NO_RESULT:$COMPARE_N" "1:0"
retry_case 0:dl
expect_eq "retry: a passing arm runs once" "$(cat "$CNT")" "1"
expect_eq "retry: a passing arm is not marked retried" "$APP_RETRIED" "0"
retry_case 5:dl
expect_eq "retry: a result that is not an exit 2 is not retried" "$(cat "$CNT")" "1"
expect_eq "retry: its exit is kept and compared" "$APP_RC:$COMPARE_N:$COMPARE_RC" "5:1:5"
# The unit's own status and what it carries from one arm to the next. app_run_cmd returns 0 on every
# path (a retry that is a partial run ends on a failed test, which would otherwise be its status).
rm -f "$CNT" "$W/arm.console" "$W/arm.console.first-attempt" "$W"/attempt*.log
app_run_cmd "$W/arm.console" bash "$FAKE" "$CNT" "$W" 2:nodl 2:dl >/dev/null
expect_eq "retry: app_run_cmd returns 0 after a retry that was a partial run" "$?" "0"
retry_case 2:nodl 0:dl
expect_eq "retry: the first arm's first attempt log is set" "$APP_FIRST_LOG" "$W/attempt1.log"
retry_case 0:dl
expect_eq "retry: the next arm starts with no first-attempt log, cause or retry" \
    "[$APP_FIRST_LOG][$APP_FIRST_CAUSE][$APP_RETRIED][$APP_NO_RESULT]" "[][][0][0]"
# The retry runs the identical argument vector: a recording command sees both attempts.
CALLS="$W/calls.txt"
printf '%s\n' '#!/bin/bash' 'printf "%s|" "$@" >> "$CALLS_FILE"; echo >> "$CALLS_FILE"' 'exit 2' > "$W/record_arm.sh"
rm -f "$CALLS" "$W/arm.console" "$W/arm.console.first-attempt"
CALLS_FILE="$CALLS" app_run_cmd "$W/arm.console" bash "$W/record_arm.sh" ../x/Arm.spin2 -t 60 -D "A B" -D C >/dev/null
expect_eq "retry: the retry is run (two attempts)" "$(wc -l < "$CALLS" | tr -d ' ')" "2"
expect_eq "retry: both attempts ran the identical argument vector" \
    "$(sed -n 1p "$CALLS")" "$(sed -n 2p "$CALLS")"
expect_has "retry: that vector is the command's, whole" "$(sed -n 2p "$CALLS")" "../x/Arm.spin2|-t|60|-D|A B|-D|C|"

# The run loop itself: run_apparatus.sh is copied into a temp tree with a run_test.sh that never
# reaches the P2 (exit 2, no "Log file:" line), and run on the one arm. The arm has no result: it is
# DOWNLOAD-FAILED, counted in its own word, never MATCH and never matched, and the run is not green.
LOOP="$W/loop"
mkdir -p "$LOOP/tools" "$LOOP/src/regression-tests/apparatus" || exit 2
cp "$HERE/run_apparatus.sh" "$HERE/lib_verdict.sh" "$LOOP/tools/" || exit 2
printf '%s\n' '#!/bin/bash' 'echo "$*" >> calls.txt' 'exit "${FAKE_RC:-2}"' > "$LOOP/tools/run_test.sh"
chmod +x "$LOOP/tools/run_test.sh"
printf '%s\n' 'source=loopfake.spin2' 'totals=1/1/0' > "$LOOP/src/regression-tests/apparatus/loopfake.expect"
printf '%s\n' 'PUB main()' > "$LOOP/src/regression-tests/apparatus/loopfake.spin2"
loop_run() {   # loop_run <exit of the fake run_test.sh> -- the loop's output, its exit and the calls it made
    rm -f "$LOOP/tools/calls.txt"
    LOOP_OUT="$( (cd "$LOOP/tools" && FAKE_RC="$1" bash ./run_apparatus.sh --only loopfake) 2>&1 )"
    LOOP_RC=$?
    LOOP_CALLS="$(wc -l < "$LOOP/tools/calls.txt" 2>/dev/null | tr -d ' ')"
}
loop_run 2
expect_has "retry loop: an arm that never downloaded is reported DOWNLOAD-FAILED" "$LOOP_OUT" "DOWNLOAD-FAILED loopfake"
expect_lacks "retry loop: and never as MATCH" "$LOOP_OUT" "MATCH    loopfake"
expect_lacks "retry loop: nor as MISMATCH" "$LOOP_OUT" "MISMATCH loopfake"
expect_has "retry loop: the summary counts it in its own word and no match" "$LOOP_OUT" "1 run(s), 0 matched, "
expect_has "retry loop: the summary names the download failure" "$LOOP_OUT" "1 download-failed"
expect_eq "retry loop: the arm is run twice, the retry included" "$LOOP_CALLS" "2"
expect_eq "retry loop: the run is not green (exit 1)" "$LOOP_RC" "1"
loop_run 5
expect_lacks "retry loop: an exit that is not 2 is no download failure" "$LOOP_OUT" "DOWNLOAD-FAILED"
expect_eq "retry loop: and is run once" "$LOOP_CALLS" "1"

# portability: bash 3.2 lacks these; this test must hold none
BANNED='declare -'"A|mapfile|readarray|\\$\\{[A-Za-z_0-9]+(,,|\\^\\^|@L|@U)|<\\(|&>>|\\|&"
hits=$(grep -nE "$BANNED" "$HERE/test_run_apparatus_checks.sh" | grep -v 'BANNED=' | grep -v '^[0-9]*:#' || true)
if [ -z "$hits" ]; then ok; else bad "portability: test_run_apparatus_checks.sh holds a construct bash 3.2 lacks: $hits"; fi

echo "test_run_apparatus_checks: $PASS checks passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
