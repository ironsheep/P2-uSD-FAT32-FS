#!/usr/bin/env bash
# lib_verdict.sh -- how a captured P2 log becomes a verdict, defined once.
#
# Sourced by run_test.sh (one run: failure markers, hang kind, completion, exit code), by
# run_regression.sh (one suite's row from its log, and the sweep's final verdict), by
# run_apparatus.sh (one apparatus probe's log against its .expect), and by
# check_runner_verdicts.sh, which feeds canned logs through these same functions. Nothing
# here touches hardware. Only rr_final_verdict prints a report; rv_expect_get and _rv_words
# print the value they return, for $(...).
#
# Kept bash 3.2 clean for macOS: no mapfile, no readarray, no ${var,,}, no declare -A.
# Safe under `set -e`: every command that may legitimately fail is guarded.
#
# ---------------------------------------------------------------------------------------
# run_test.sh EXIT CODES -- the one definition. run_test.sh's header and usage repeat it.
# ---------------------------------------------------------------------------------------
#   0   PASSED: the run reached END_SESSION, its log was read, and the log carries no
#       failure marker (see rv_scan_markers). Nothing else returns 0.
#   1   compilation failed
#   2   the binary never reached the P2: no log written for this run carries END_SESSION
#   3   timeout: END_SESSION was not seen within -t seconds
#   4   ran to completion with no failure marker, but pnut-term-ts exited non-zero (a
#       terminal anomaly, not a result)
#   5   ran to completion and did NOT pass: a failure marker is in the log, or the log could
#       not be read. A run that is both this and a terminal anomaly returns 5, and the
#       console says the terminal also exited non-zero.
#   64  usage or installation error: bad arguments, not run from tools/, or this file
#       missing. Nothing was compiled or downloaded.
#
# A reader that wants "the run happened and its log is the evidence" accepts 0, 4 and 5.
# A vehicle that judges its own log (format, identify, audit, fsck) accepts 0 and 5; see
# rv_vehicle_completed.

RV_EXIT_PASS=0
RV_EXIT_COMPILE=1
RV_EXIT_NO_DOWNLOAD=2
RV_EXIT_TIMEOUT=3
RV_EXIT_TERMINAL_ANOMALY=4
RV_EXIT_NOT_PASSED=5
RV_EXIT_USAGE=64

# *** EVERY NUMBER PARSED OUT OF A P2 LOG IS UNDERSCORE-GROUPED. ***
# Spin2's udec_() prints 1024 as "1_024" and 4294967295 as "4_294_967_295". A capture of
# [0-9]+ stops at the first underscore and silently yields the leading group, which went
# unnoticed for as long as every value stayed under 1000.
#
# Two consequences:
#   - a suite-cog column reporting "128 of 1 longs, -127 spare", because 1_024 parsed
#     as 1. A spare-longs count that cannot exist is at least loud.
#   - the QUIET one: a corrupted ledger printing "Fail: 4_294_967_295", which parses
#     as 4. An impossible number that would have screamed corruption is silently rendered
#     as a plausible small failure count. That is a false green in the direction that
#     matters, in the instrument used to hunt exactly that corruption.
#
# Capture [0-9_]+ and pass it through here. Do not go back to [0-9]+.
_ungroup() { echo "${1//_/}"; }

# pnut-term-ts writes a per-line timestamp and can split a logical line mid-word, so no
# marker is reliably greppable in the raw log. Strip timestamps/CRs/NULs, join everything,
# then re-split on "Cog" boundaries to rebuild logical lines.
_clean_log() {   # _clean_log <logfile>
    sed -E 's/^\[[-0-9T:.]+\] //' "$1" | tr -d '\r\0' | tr -d '\n' | sed $'s/Cog/\\\nCog/g'
}

_latest_log() {  # _latest_log <basename> -> path of newest matching log in $LOG_DIR, or empty
    ls -t "$LOG_DIR/${1}_"*.log 2>/dev/null | head -1
}

# ---------------------------------------------------------------------------------------
# FAILURE MARKERS (run_test.sh)
# ---------------------------------------------------------------------------------------
# END_SESSION appearing is not a claim that the run passed: it says the run COMPLETED, not
# that the tool was satisfied. A benchmark run that logged 15 errors and emitted zero catalog
# rows would otherwise be reported green. So the log is scanned for markers that mean a tool
# reported trouble, and the scan has two modes, chosen by whether the log carries the
# regression framework's totals line ("* <n> Tests - Pass: <p>, Fail: <f>").
#
# FRAMEWORK MODE -- the log has a totals line, so the program is a regression suite and the
# framework's own verdict lines are the evidence. Only those are matched, each anchored to the
# start of a cog's message (a timestamp, "Cog<n>", spaces, then the framework's own words):
#   "-> FAIL", "-> <WORD> FAIL"   a failed test (and "-> GUARD FAIL", a guard breach)
#   "-> Sub-FAIL"                 a failed sub-check
#   "SETUP FAILED"                requireSetup(): dependent tests are skipped, which is the
#                                 most expensive one to miss, because skipped tests still
#                                 count as not-failed
#   "* BAD TEST COUNTS"           tests counted and never scored, or scored twice
#   "* <n> Tests - ... Fail: <k>" a totals line whose failure count is not zero
#   "* HANG SIGNATURE: "          the observer (C) or the suite cog (D) named a hang
#   "STACK GUARD VIOLATION"       the driver's checkStackGuard() found a byte of the worker's
#                                 stack guard changed (micro_sd_fat32_fs.spin2, checkStackGuard()).
#                                 It is the driver's line, not the framework's, but it prints only
#                                 on a broken guard, from the calling cog, so it is anchored the
#                                 same way. A suite that scores every test PASS can still carry
#                                 it: the guard is checked after each command, and only the
#                                 command's status says so, which a test may not read
# The words a suite prints about the subject -- "ERROR:", "MISMATCH", "FATAL" -- are NOT
# matched in this mode. The format suite drives the formatter's refusal paths on purpose, and
# each refusal prints "ERROR: ..." while the test that provoked it passes. A scan that read
# those lines reported an 80 pass, 0 fail run as one that did not pass: the instrument was
# steerable by text its subject legitimately prints. A suite's real failure always reaches
# one of the framework lines above, so nothing is lost.
#
# PROSE MODE -- no totals line: a diagnostic or a utility vehicle, which has no verdict line
# of its own, or a suite that died before its totals. Its words are the only evidence, so the
# whole vocabulary is matched, anywhere on a line. And when the framework DID start tests
# ("* Test #<n>:") but never printed its totals, that is itself one marker: the suite did not
# finish, and a run that did not finish has not passed.
#
# The "-> " arm is written as a class rather than as alternatives, so a future "-> XYZ FAIL"
# is caught the day it is added. It cannot match "Fail: 0" in the framework's summary: that
# is mixed case and carries no arrow, and the grep is case-sensitive.
#
# `grep -c` PRINTS "0" and EXITS 1 when nothing matches, so the count is read from its output
# and never from a fallback (a `|| echo 0` once left the two-line string "0\n0" and broke the
# arithmetic on exactly the clean runs). A log that cannot be read is "not scanned", its own
# outcome, never "scanned, clean".
RV_TOTALS_TEXT='Tests - Pass:'
RV_FRAMEWORK_PATTERN='(^|[]] )Cog[0-7] +(-> ([A-Z]+ )*FAIL|-> Sub-FAIL|SETUP FAILED|\* +BAD TEST COUNTS|\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [1-9]|\* HANG SIGNATURE: |STACK GUARD VIOLATION)'
RV_PROSE_PATTERN='-> ([A-Z]+ )*FAIL|Sub-FAIL|SETUP FAILED|WRITE_ERR|CONFIRMED WRITE CORRUPTION|FATAL|ERROR:|MISMATCH|Cannot initialize|BAD TEST COUNTS|STACK GUARD VIOLATION|Cog[0-7] +\* HANG SIGNATURE: '
RV_TEST_START_PATTERN='(^|[]] )Cog[0-7] +\* Test #[0-9_]+: '

# rv_scan_markers <log>
# Sets RV_ERR_SCANNED (1 = the log was read), RV_ERR_COUNT (marker lines, plus one when a
# suite started tests and printed no totals), RV_ERR_MODE (framework | prose), RV_ERR_PATTERN
# (the pattern used, so a display grep reads the same one) and RV_NO_TOTALS (1 = that extra
# marker was counted).
rv_scan_markers() {
    local log="$1"
    RV_ERR_COUNT=0
    RV_ERR_SCANNED=0
    RV_ERR_MODE=""
    RV_ERR_PATTERN=""
    RV_NO_TOTALS=0
    [[ -n "$log" && -r "$log" ]] || return 0
    if LC_ALL=C grep -aqF -- "$RV_TOTALS_TEXT" "$log" 2>/dev/null; then
        RV_ERR_MODE="framework"
        RV_ERR_PATTERN="$RV_FRAMEWORK_PATTERN"
    else
        RV_ERR_MODE="prose"
        RV_ERR_PATTERN="$RV_PROSE_PATTERN"
    fi
    RV_ERR_COUNT=$(LC_ALL=C grep -acE -- "$RV_ERR_PATTERN" "$log" 2>/dev/null)
    # Anything non-numeric means grep itself failed, not that the log was clean.
    case "$RV_ERR_COUNT" in
        ''|*[!0-9]*) RV_ERR_COUNT=0; return 0 ;;
    esac
    RV_ERR_SCANNED=1
    if [[ "$RV_ERR_MODE" == "prose" ]] && LC_ALL=C grep -aqE -- "$RV_TEST_START_PATTERN" "$log" 2>/dev/null; then
        RV_NO_TOTALS=1
        RV_ERR_COUNT=$((RV_ERR_COUNT + 1))
    fi
    return 0
}

# ---------------------------------------------------------------------------------------
# NOT RUN TESTS (run_test.sh, run_regression.sh, run_apparatus.sh)
# ---------------------------------------------------------------------------------------
# A test the framework marked NOT RUN (isp_rt_utilities recordNotRun()) could not run because
# the card under test lacks a capability it needs. It is neither a pass nor a failure, so it
# never changes an exit code or a row's state -- and it is never silent: run_test.sh prints the
# count and the tests, the sweep's row carries "<n> not run", and the sweep's verdict lists every
# one by suite. ShowTestEndCounts() prints one line for them before the totals:
#     * NOT RUN: <n> (test #<a> <b> ...)        the first eight test numbers
#     * NOT RUN: <n> (test #<a> ... and more)   more than it lists
# The numbers are a debugger long array (udec_long_array_), so they are separated by spaces;
# the pattern also takes commas. The runners' own phrase, below, separates them with ", ".
#     * NOT RUN: <n>                            none of them numbered inside the identity map
# Each marked test also prints "-> NOT RUN: <reason>" under its own header. Neither line is a
# failure marker: the framework pattern above matches no "NOT RUN" text.
RV_NOT_RUN_PATTERN='Cog[0-7] +\* NOT RUN: [0-9_]+( \(test #[0-9_, ]+( and more)?\))?'
RV_NOT_RUN_TEST_PATTERN='^Cog[0-7] +-> NOT RUN: '

# rv_not_run_text <clean log text> -- reads the NOT RUN line from _clean_log output. Sets
# RV_NOT_RUN_COUNT (0 when there is no such line), RV_NOT_RUN_TESTS (the numbers it lists,
# ascending, one space between; can be fewer than the count) and RV_NOT_RUN_MORE (1 when the
# line says "and more"). A log with no totals line -- a suite that hung or died -- has no NOT RUN
# line either, so its "-> NOT RUN:" lines are counted instead, and no numbers are given.
rv_not_run_text() {
    local line n count_re='NOT RUN: ([0-9_]+)' list_re='\(test #([0-9_, ]+)'
    RV_NOT_RUN_COUNT=0
    RV_NOT_RUN_TESTS=""
    RV_NOT_RUN_MORE=0
    if ! printf '%s\n' "$1" | LC_ALL=C grep -aqF -- "$RV_TOTALS_TEXT"; then
        n=$(printf '%s\n' "$1" | LC_ALL=C grep -acE -- "$RV_NOT_RUN_TEST_PATTERN" || true)
        [[ "$n" =~ ^[0-9]+$ ]] && RV_NOT_RUN_COUNT=$n
        return 0
    fi
    line=$(printf '%s\n' "$1" | LC_ALL=C grep -aoE -- "$RV_NOT_RUN_PATTERN" | tail -1)
    [[ -n "$line" ]] || return 0
    if [[ "$line" =~ $count_re ]]; then
        RV_NOT_RUN_COUNT=$(_ungroup "${BASH_REMATCH[1]}")
    fi
    if [[ "$line" =~ $list_re ]]; then
        RV_NOT_RUN_TESTS=$(_rv_words "$(_ungroup "${BASH_REMATCH[1]//,/ }")")
    fi
    case "$line" in *"and more)"*) RV_NOT_RUN_MORE=1 ;; esac
    return 0
}

# rv_not_run <log> -- rv_not_run_text on a log file; a log that cannot be read has none.
rv_not_run() {
    RV_NOT_RUN_COUNT=0
    RV_NOT_RUN_TESTS=""
    RV_NOT_RUN_MORE=0
    [[ -n "$1" && -r "$1" ]] || return 0
    rv_not_run_text "$(_clean_log "$1")"
}

# rv_not_run_phrase -- prints the words both runners use for what rv_not_run* found, e.g.
# "2 not run (test #2, 7)", or nothing when the count is 0.
rv_not_run_phrase() {
    local tests
    [[ "$RV_NOT_RUN_COUNT" -gt 0 ]] || return 0
    if [[ -n "$RV_NOT_RUN_TESTS" ]]; then
        tests="${RV_NOT_RUN_TESTS// /, }"
        [[ "$RV_NOT_RUN_MORE" -eq 1 ]] && tests="$tests and more"
        printf '%s not run (test #%s)' "$RV_NOT_RUN_COUNT" "$tests"
    else
        printf '%s not run' "$RV_NOT_RUN_COUNT"
    fi
}

# ---------------------------------------------------------------------------------------
# HANG SIGNATURE (run_test.sh) -- WHICH KIND OF HANG, NAMED FROM THE LOG
# ---------------------------------------------------------------------------------------
# A timeout used to end as one red line and nothing else, so three different failures were
# the same silence. They are told apart here, after run_test.sh's sanitizer has made the log
# text (control bytes are '~' then, 1:1). The verdict is appended to the log itself as well
# as printed (rv_record_hang): run_regression.sh discards run_test.sh's console, and a
# verdict that lives only on a console scrolls away while the log is what gets read.
#
#   A channel-dead  the observer's own tick lines stopped before the timeout: cog 0 fell
#                   silent too, so the debug channel (or every printing cog) died.
#                   raw_bytes counts the non-text bytes after the last clean line.
#   B suite-silent  the ticks ran to the end while the suite printed nothing.
#   C worker-wiped  a tick read the worker as "never ran" after a tick had read it as
#                   running, or a STACK GUARD VIOLATION printed an all-zero end mark.
#   ?               a timeout with no observer ticks at all, or a log that cannot be read.
# The observer names C itself and ends the run (see isp_rt_utilities reportHangSignature()),
# and in a memory-watch build the suite cog names D; when such a line is present it is the
# verdict, and this classifier does not second-guess it. The observer's "SUITE STALL" line is
# only a note (a long legitimate driver call looks the same), so B is decided here.
#
# The tick period is isp_rt_utilities PROGRESS_MS (5 s); ticks are "running" when the last
# one is within two periods, plus slack, of the timeout. Plain awk, bash 3.2 and BSD awk
# clean: string matching by index(), no regex escapes that differ by awk.
RV_TICK_STALE_SECS=12
RV_HANG_AWK='
function secs(line) {
    if (substr(line, 1, 1) != "[" || substr(line, 12, 1) != "T" || substr(line, 25, 1) != "]") return -1
    return substr(line, 13, 2) * 3600 + substr(line, 16, 2) * 60 + substr(line, 19, 6)
}
function since(later, earlier,   d) {
    if (later < 0 || earlier < 0) return -1
    d = later - earlier
    if (d < 0) d += 86400
    return int(d)
}
BEGIN { lastTickTs = -1; lastSuiteTs = -1; timeoutTs = -1; rawAfter = 0 }
{
    ts = secs($0)
    cog = ""
    if (ts >= 0 && substr($0, 26, 4) == " Cog" && substr($0, 30, 1) ~ /[0-7]/) cog = substr($0, 30, 1)
    # Raw bytes are counted on timestamped lines only: the lines run_test.sh appends
    # (the sanitizer note quotes a literal tilde) carry no timestamp.
    if (ts >= 0) {
        tmp = $0
        raw = gsub(/[^ -}\t\r]/, "", tmp)
        if (cog != "" && raw == 0) rawAfter = 0
        else rawAfter += raw
    }
    if (cog != "" && index($0, "HANG SIGNATURE: ") > 0) obsSig = substr($0, index($0, "HANG SIGNATURE: ") + 16)
    if (index($0, "[SYSTEM] Timeout expired") > 0) { timedOut = 1; timeoutTs = ts }
    if (cog == "0" && index($0, "* SUITE STACK: t=") > 0) {
        ticks++
        lastTickTs = ts
        lastTickWall = substr($0, 13, 12)
        if (match($0, /t=[0-9_]+s/)) lastTickT = substr($0, RSTART + 2, RLENGTH - 3)
        w = ""
        i = index($0, "| worker=")
        if (i > 0) { w = substr($0, i + 9); j = index(w, " clkfreq="); if (j > 0) w = substr(w, 1, j - 1) }
        lastWorker = w
        split(w, parts, " ")
        wd = parts[1]
        gsub(/_/, "", wd)
        if (wd ~ /^[0-9]+$/) workerSeen = 1
        else if (wd == "-1" && workerSeen) wipedByTicks = 1
    } else if (cog != "" && cog != "0") lastSuiteTs = ts
    i = index($0, "* Test #")
    if (i > 0) {
        t = substr($0, i + 7)
        if (t ~ /^#[0-9_]+: /) { sub(/: /, " ", t); gsub(/"/, "", t); lastTest = substr(t, 1, 70); garbled = 0 }
        else garbled = 1
    }
    if (index($0, "STACK GUARD VIOLATION") > 0 && index($0, "end_mark=$0000_0000") > 0) guardZero = 1
}
END {
    if (obsSig != "") { print "OBSERVER " obsSig; exit }
    if (!timedOut) exit
    tickSilent = since(timeoutTs, lastTickTs)
    if (ticks == 0) tickState = "none"
    else if (tickSilent >= 0 && tickSilent <= stale) tickState = "running"
    else tickState = "stopped"
    common = "last_tick=" (ticks ? "t" lastTickT "s@" lastTickWall : "none") " ticks_silent=" tickSilent "s suite_silent=" since(timeoutTs, lastSuiteTs) "s raw_bytes=" rawAfter " last_test=\"" (lastTest != "" ? lastTest : "none") "\"" (garbled ? " garbled_header=yes" : "") " worker=\"" lastWorker "\""
    if (wipedByTicks || guardZero) print "C worker-wiped evidence=" (wipedByTicks ? "ticks" : "guard-zero-end-mark") " ticks=" tickState " " common
    else if (tickState == "none") print "? unclassified no-observer-ticks " common
    else if (tickState == "stopped") print "A channel-dead " common
    else print "B suite-silent " common
}
'

RV_HANG_SRC_PROGRAM="the program itself (C: the observer on cog 0; D: the suite cog)"
RV_HANG_SRC_RUNNER="run_test.sh, from the log"

# rv_classify_hang <log> <pnut-term-ts exit>
# Sets RV_HANG_SIG (empty when there was no hang) and RV_HANG_SRC (who named it).
rv_classify_hang() {
    local log="$1" pnut_exit="$2" hang=""
    RV_HANG_SIG=""
    RV_HANG_SRC=""
    if [[ -n "$log" && -r "$log" ]]; then
        hang=$(LC_ALL=C awk -v stale="$RV_TICK_STALE_SECS" "$RV_HANG_AWK" "$log" 2>/dev/null) || hang=""
        case "$hang" in
            "OBSERVER "*) RV_HANG_SIG="${hang#OBSERVER }"; RV_HANG_SRC="$RV_HANG_SRC_PROGRAM" ;;
            "")           ;;
            *)            RV_HANG_SIG="$hang"; RV_HANG_SRC="$RV_HANG_SRC_RUNNER" ;;
        esac
    fi
    # A timeout the classifier could not read is still a hang, and says so rather than nothing.
    if [[ -z "$RV_HANG_SIG" && "$pnut_exit" -eq 124 ]]; then
        RV_HANG_SIG="? unclassified log-unreadable"
        RV_HANG_SRC="$RV_HANG_SRC_RUNNER"
    fi
    return 0
}

# rv_record_hang <log>
# Appends run_test.sh's own classification to the log, where run_regression.sh reads it.
# A line the program printed itself is already there and is not repeated.
rv_record_hang() {
    local log="$1"
    if [[ -n "$RV_HANG_SIG" && "$RV_HANG_SRC" == run_test.sh* && -n "$log" && -f "$log" ]]; then
        echo "[SYSTEM] run_test.sh HANG SIGNATURE: ${RV_HANG_SIG}" >> "$log"
    fi
    return 0
}

# ---------------------------------------------------------------------------------------
# COMPLETION EVIDENCE (run_test.sh) -- did a run whose terminal exited non-zero happen?
# ---------------------------------------------------------------------------------------
# pnut-term-ts v1.0.3 exits 1 after runs it has itself just declared complete, on about half
# of consecutive attempts on one suite. The evidence that a run HAPPENED is in the log, not
# in the exit status: a log written for THIS run (run_test.sh selects it by mtime) that
# carries END_SESSION. END_SESSION is the program's own declaration that it reached the end,
# and the last thing every program here prints, suite and diagnostic alike. A totals line is
# corroboration where a suite offers it, never the requirement: no diagnostic prints one, so
# requiring it would report every diagnostic as "never downloaded" -- a false RED.
#
# *** THE BANNER SAYS "END_SESSION" TOO. *** pnut-term-ts prints
#     End Markers: "END_SESSION", "DEBUG_END_SESSION"
# in its header BEFORE it has downloaded anything, so a bare grep would say "it ran" about a
# failed download -- a false GREEN. The banner LINE is excluded rather than the detection
# line matched, because the detection wording is version-dependent (v1.0.3 "Initiating
# shutdown: End marker detected", v1.0.4 'End marker "END_SESSION" detected - initiating
# shutdown') while the banner label has been stable.
#
# rv_completion <log> -- sets RV_RAN_TO_COMPLETION and RV_TOTALS_SEEN (true | false).
rv_completion() {
    local log="$1"
    RV_RAN_TO_COMPLETION=false
    RV_TOTALS_SEEN=false
    if [[ -n "$log" && -f "$log" ]]; then
        if grep -av 'End Markers:' "$log" | grep -aq "END_SESSION"; then
            RV_RAN_TO_COMPLETION=true
            if grep -aqF -- "$RV_TOTALS_TEXT" "$log"; then
                RV_TOTALS_SEEN=true
            fi
        fi
    fi
    return 0
}

# rv_rt_exit <pnut-term-ts exit>
# The exit code run_test.sh returns once the compile succeeded, from the terminal's status and
# what rv_scan_markers and rv_completion found. Sets RV_EXIT.
#
# *** 2 MEANS "THE BINARY NEVER REACHED THE P2". *** It is never asserted from an unknown
# terminal status alone: only when no log for this run carries END_SESSION.
rv_rt_exit() {
    local pnut_exit="$1" clean=false
    if [[ "$RV_ERR_SCANNED" -eq 1 && "$RV_ERR_COUNT" -eq 0 ]]; then
        clean=true
    fi
    case "$pnut_exit" in
        0)
            if [[ "$clean" == true ]]; then RV_EXIT=$RV_EXIT_PASS; else RV_EXIT=$RV_EXIT_NOT_PASSED; fi
            ;;
        124)
            RV_EXIT=$RV_EXIT_TIMEOUT
            ;;
        *)
            if [[ "$RV_RAN_TO_COMPLETION" == true ]]; then
                if [[ "$clean" == true ]]; then RV_EXIT=$RV_EXIT_TERMINAL_ANOMALY; else RV_EXIT=$RV_EXIT_NOT_PASSED; fi
            else
                RV_EXIT=$RV_EXIT_NO_DOWNLOAD
            fi
            ;;
    esac
    return 0
}

# rv_vehicle_completed <run_test.sh exit>
# True when a utility vehicle run through run_test.sh (format, identify, audit, fsck) reached
# its END_SESSION with a log to judge: 0, or 5 -- a vehicle reporting what it found prints the
# words the prose scan matches ("ERROR:" from an audit that found damage), and the caller's
# own reading of the vehicle's log is the verdict. 4 is not accepted here.
rv_vehicle_completed() {
    [[ "$1" -eq $RV_EXIT_PASS || "$1" -eq $RV_EXIT_NOT_PASSED ]]
}

# ---------------------------------------------------------------------------------------
# ONE SUITE'S ROW (run_regression.sh)
# ---------------------------------------------------------------------------------------
# The framework's per-test score lines, read from _clean_log output (logical lines that
# start "Cog<n>"; trailing text from a non-Cog line may be glued after them). The suite's own
# prose ("-> PASS: All 4_096 bytes verified", "-> FAIL: ...") is excluded by the character
# after the word, and "-> Sub-FAIL" and "-> GUARD FAIL" are not test scores.
RR_TEST_PASS_PATTERN='^Cog[0-7] +-> pass([^A-Za-z:]|$)'
RR_TEST_FAIL_PATTERN='^Cog[0-7] +-> FAIL([^A-Za-z:]|$)'
RR_TEST_RESCORE_PATTERN='^Cog[0-7] +-> FAIL \(test #[0-9_]+ re-scored'

# rr_count_test_lines -- counts the per-test score lines in $CLEAN_LOG.
# Sets RR_LINE_PASS and RR_LINE_FAIL. A re-score line moves one pass to the failures. (A
# "-> NOT RUN:" line is neither; rv_not_run_text counts those.)
rr_count_test_lines() {
    local p f r
    p=$(printf '%s\n' "$CLEAN_LOG" | LC_ALL=C grep -acE -- "$RR_TEST_PASS_PATTERN" || true)
    f=$(printf '%s\n' "$CLEAN_LOG" | LC_ALL=C grep -acE -- "$RR_TEST_FAIL_PATTERN" || true)
    r=$(printf '%s\n' "$CLEAN_LOG" | LC_ALL=C grep -acE -- "$RR_TEST_RESCORE_PATTERN" || true)
    [[ "$p" =~ ^[0-9]+$ ]] || p=0
    [[ "$f" =~ ^[0-9]+$ ]] || f=0
    [[ "$r" =~ ^[0-9]+$ ]] || r=0
    p=$((p - r))
    [[ $p -ge 0 ]] || p=0
    RR_LINE_PASS=$p
    RR_LINE_FAIL=$f
    return 0
}

# rr_score_suite <log or ""> <run_test.sh exit> <suite basename>
# Reads only the log it is given (the caller binds it to THIS run). Sets:
#   CLEAN_LOG SUITE_PASS SUITE_FAIL SUMMARY_FOUND BAD_COUNTS HANG_SIG SUITE_STATE SUITE_REASON
#   RR_TERMINAL_ANOMALY  true when the suite RAN while pnut-term-ts exited non-zero (exit 4)
#   RR_COUNTED_FROM_TESTS  true when the counts are the per-test lines, not a totals line
#   RR_HANG_LINE         "<suite>: <signature>" for the sweep's HANG SIGNATURES block, or ""
#   RR_NOT_RUN           tests the suite marked NOT RUN (rv_not_run_text: its NOT RUN line, or its
#                        "-> NOT RUN:" lines when there is no totals line); never changes SUITE_STATE
#   RR_NOT_RUN_NOTE      rv_not_run_phrase for the row ("2 not run (test #2, 7)"), or ""
#   RR_NOT_RUN_LINE      "<suite>: <note>" for the sweep's NOT RUN block, or ""
#
# Outcomes:
#   infra -- the suite never executed (run_test.sh exit 2; the caller has already retried)
#   fail  -- it executed and reported failures, timed out or crashed, produced no parseable
#            totals line (no-summary), its framework flagged inconsistent bookkeeping
#            (count-mismatch), run_test.sh found failure markers (exit 5), or it hung
#   ok    -- executed, zero failures, totals parsed, counts consistent
# SILENCE IS NEVER SUCCESS: a suite that fails mount, bails, and prints only END_SESSION
# scores fail/no-summary, never ok 0/0.
#
# A SUITE WITH NO TOTALS LINE IS COUNTED FROM ITS PER-TEST LINES. A suite that hangs prints no
# totals, and its row used to read 0 pass, 0 fail while the log held the FAIL lines of the
# tests that had already run -- the row hid exactly the failures a reader needed. The row now
# carries what the log scored, and says where the numbers came from.
rr_score_suite() {
    local log="$1" run_exit="$2" name="$3" summary_line hang_short
    CLEAN_LOG=""
    SUITE_PASS=0
    SUITE_FAIL=0
    SUMMARY_FOUND=false
    BAD_COUNTS=false
    HANG_SIG=""
    SUITE_STATE="ok"
    SUITE_REASON=""
    RR_TERMINAL_ANOMALY=false
    RR_COUNTED_FROM_TESTS=false
    RR_HANG_LINE=""
    RR_NOT_RUN=0
    RR_NOT_RUN_NOTE=""
    RR_NOT_RUN_LINE=""
    RV_NOT_RUN_COUNT=0
    RV_NOT_RUN_TESTS=""
    RV_NOT_RUN_MORE=0

    if [[ -n "$log" ]]; then
        # pnut-term-ts timestamps can split summary lines mid-word.
        CLEAN_LOG=$(_clean_log "$log")

        # Try ALL COGS line first (multi-cog tests), then regular summary
        summary_line=$(echo "$CLEAN_LOG" | grep -a "ALL COGS.*Tests - Pass:" 2>/dev/null | tail -1)
        if [[ -z "$summary_line" ]]; then
            summary_line=$(echo "$CLEAN_LOG" | grep -a "Tests - Pass:" 2>/dev/null | tail -1)
        fi

        if [[ -n "$summary_line" ]]; then
            SUITE_PASS=$(_ungroup "$(echo "$summary_line" | sed -E 's/.*Pass: *([0-9_]+).*/\1/')")
            SUITE_FAIL=$(_ungroup "$(echo "$summary_line" | sed -E 's/.*Fail: *([0-9_]+).*/\1/')")
            SUMMARY_FOUND=true
        fi

        # The framework prints "BAD TEST COUNTS" when its own bookkeeping shows
        # tests that were counted but never scored (or scored extra) -- a suite
        # whose totals line balances can still be hiding vanished tests.
        if echo "$CLEAN_LOG" | grep -qa "BAD TEST COUNTS"; then
            BAD_COUNTS=true
        fi

        # Which KIND of hang, when the suite hung: one "HANG SIGNATURE:" line, written into
        # this log by the observer on cog 0 (C), the suite cog (D), or run_test.sh on a
        # timeout (A, B, C). Read from the raw log, not CLEAN_LOG: run_test.sh's line has no
        # "Cog" prefix and CLEAN_LOG would glue it onto the line before it.
        HANG_SIG=$(grep -a "HANG SIGNATURE: " "$log" 2>/dev/null | tail -1 | tr -d '\r' | sed 's/.*HANG SIGNATURE: //')

        if [[ "$SUMMARY_FOUND" == false && "$run_exit" -ne 2 ]]; then
            rr_count_test_lines
            if [[ $((RR_LINE_PASS + RR_LINE_FAIL)) -gt 0 ]]; then
                SUITE_PASS=$RR_LINE_PASS
                SUITE_FAIL=$RR_LINE_FAIL
                RR_COUNTED_FROM_TESTS=true
            fi
        fi
        rv_not_run_text "$CLEAN_LOG"
        RR_NOT_RUN=$RV_NOT_RUN_COUNT
        RR_NOT_RUN_NOTE="$(rv_not_run_phrase)"
        if [[ -n "$RR_NOT_RUN_NOTE" ]]; then
            RR_NOT_RUN_LINE="${name}: ${RR_NOT_RUN_NOTE}"
        fi
    fi

    if [[ "$run_exit" -eq 4 ]]; then
        # run_test.sh exit 4: pnut-term-ts exited non-zero, but this run's log carries
        # END_SESSION and no failure marker, so the suite RAN. Score it on its result -- the
        # anomaly is in the terminal, not the subject. Falls through to the normal checks
        # below, exactly like exit 0.
        SUITE_REASON="terminal exit anomaly (pnut-term-ts non-zero on a completed run)"
        RR_TERMINAL_ANOMALY=true
    fi
    if [[ "$run_exit" -eq 2 ]]; then
        SUITE_STATE="infra"
        # run_test.sh exit 2 means "the binary never reached the P2". If a log from THIS
        # run nevertheless carries a complete totals line, those two statements cannot
        # both be true -- the download-success detection misfired on a suite that ran.
        #
        # DO NOT silently resolve this in either direction. Trusting the exit code
        # discards a real result; trusting the log masks a real download failure. Name
        # the contradiction and let a human route it. Counts are still withheld (infra
        # contributes nothing), so the TOTAL goes visibly SHORT rather than quietly full.
        if [[ "$SUMMARY_FOUND" == true ]]; then
            SUITE_REASON="CONTRADICTION: exit 2 (never downloaded) but this run's log shows ${SUITE_PASS} pass / ${SUITE_FAIL} fail"
        fi
    elif [[ "$SUMMARY_FOUND" == false && ( "$run_exit" -eq 0 || "$run_exit" -eq 4 || "$run_exit" -eq 5 ) ]]; then
        SUITE_STATE="fail"
        SUITE_REASON="no-summary"
    elif [[ "$BAD_COUNTS" == true ]]; then
        SUITE_STATE="fail"
        SUITE_REASON="count-mismatch"
    elif [[ ( "$run_exit" -ne 0 && "$run_exit" -ne 4 ) || "$SUITE_FAIL" -gt 0 ]]; then
        SUITE_STATE="fail"
        if [[ "$run_exit" -eq 5 && "$SUITE_FAIL" -eq 0 ]]; then
            SUITE_REASON="run_test.sh found failure markers (exit 5)"
        fi
    fi

    if [[ "$RR_COUNTED_FROM_TESTS" == true ]]; then
        SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }counted from per-test lines, no totals line"
    fi

    # A classified hang is a failure whatever else the log says, and its kind rides in the
    # reason: the letter, its name and the test it stopped in. The full line is repeated in
    # the HANG SIGNATURES block at the end.
    if [[ -n "$HANG_SIG" && "$SUITE_STATE" != "infra" ]]; then
        SUITE_STATE="fail"
        # last_test is a quoted "#<n> <title>" from run_test.sh, a bare number from the observer.
        hang_short=$(echo "$HANG_SIG" | sed -E 's/^([^ ]+ [^ ]+).*(last_test=("[^"]*"|[^ ]*)).*/\1 \2/')
        SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }HANG ${hang_short}"
        RR_HANG_LINE="${name}: ${HANG_SIG}"
    fi
    return 0
}

# ---------------------------------------------------------------------------------------
# AN APPARATUS PROBE'S LOG AGAINST ITS .expect (run_apparatus.sh)
# ---------------------------------------------------------------------------------------
# A probe (src/regression-tests/apparatus/) does one thing on purpose, and its .expect file
# states exactly what its log must then hold. "key=value" lines, '#' starts a comment line:
#   rt_exit         run_test.sh's exit code (the codes at the top of this file)       REQUIRED
#   totals          the last totals line without its "* ", e.g. "5 Tests - Pass: 2, Fail: 3",
#                   numbers ungrouped; "none" when the log must carry no totals line  REQUIRED
#   bad_counts      present | absent: the framework's BAD TEST COUNTS line             REQUIRED
#   scored_nothing  the test numbers on the SCORED NOTHING line, ascending, space
#                   separated; empty when the log must carry no such line              REQUIRED
#   hang            the letter of the last HANG SIGNATURE line, or "none"              REQUIRED
#   failed_tests    the test numbers whose own score line reads FAIL, ascending; a re-scored
#                   test counts as failed. Optional: when absent it is not compared
#   not_run         the test numbers on the "* NOT RUN:" line, ascending, space separated;
#                   empty when the log must carry no such line. Optional: when absent it is
#                   not compared
#   lines           text each of which must appear in the log, '|' separated. Optional
# A required key that is not stated is a mismatch: an expectation that says nothing certifies
# nothing. Other keys (run_apparatus.sh's source, defines, timeout) are not read here.
#
# Every fact is read the way the runners read it: totals, BAD TEST COUNTS, SCORED NOTHING, score
# lines and the lines= text from _clean_log output (logical lines rebuilt on "Cog"), the hang
# from the raw log, where run_test.sh appends its own line.
RV_PROBE_KEYS_REQUIRED="rt_exit totals bad_counts scored_nothing hang"

# rv_expect_get <expect file> <key> -- prints the value; returns 1 when the key is absent.
rv_expect_get() {
    local line
    [[ -r "$1" ]] || return 1
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%$'\r'}"
        case "$line" in
            "#"*) ;;
            "$2="*) printf '%s' "${line#*=}"; return 0 ;;
        esac
    done < "$1"
    return 1
}

# _rv_words <text> -- the text's words separated by one space, nothing before or after.
_rv_words() {
    local -a words
    read -r -a words <<< "$1" || true
    printf '%s' "${words[*]}"
}

# The test numbers whose own score line reads FAIL, from _clean_log output. A plain FAIL line is
# charged to the last "* Test #<n>:" header before it; a re-score line names its test. Prints
# the numbers ascending, one space between, unique.
RV_FAILED_AWK='
{
    i = index($0, "* Test #")
    if (i > 0) {
        t = substr($0, i + 8)
        if (match(t, /^[0-9_]+/)) { cur = substr(t, 1, RLENGTH); gsub(/_/, "", cur) }
    }
    if ($0 ~ /^Cog[0-7] +-> FAIL \(test #[0-9_]+ re-scored/) {
        t = substr($0, index($0, "(test #") + 7)
        if (match(t, /^[0-9_]+/)) { n = substr(t, 1, RLENGTH); gsub(/_/, "", n); if (!(n in seen)) { seen[n] = 1; print n } }
    } else if ($0 ~ /^Cog[0-7] +-> FAIL([^A-Za-z:]|$)/ && cur != "") {
        if (!(cur in seen)) { seen[cur] = 1; print cur }
    }
}
'

# rv_probe_facts <log> -- what a probe's log holds. Sets RV_P_TOTALS ("none" when absent),
# RV_P_BAD (present | absent), RV_P_NOTHING, RV_P_FAILED (numbers, ascending), RV_P_NOT_RUN
# (the numbers on the NOT RUN line), RV_P_HANG (a letter, or "none") and RV_P_CLEAN (the
# _clean_log text the others came from).
rv_probe_facts() {
    local log="$1" line
    RV_P_TOTALS="none"
    RV_P_BAD="absent"
    RV_P_NOTHING=""
    RV_P_FAILED=""
    RV_P_NOT_RUN=""
    RV_P_HANG="none"
    RV_P_CLEAN=""
    [[ -n "$log" && -r "$log" ]] || return 0
    RV_P_CLEAN=$(_clean_log "$log")
    rv_not_run_text "$RV_P_CLEAN"
    RV_P_NOT_RUN="$RV_NOT_RUN_TESTS"
    line=$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aoE '\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [0-9_]+' | tail -1)
    if [[ -n "$line" ]]; then
        line="${line#\* }"
        RV_P_TOTALS="${line//_/}"
    fi
    if printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aqF -- 'BAD TEST COUNTS'; then
        RV_P_BAD="present"
    fi
    line=$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aoE 'SCORED NOTHING: test #[0-9_, ]+' | tail -1)
    if [[ -n "$line" ]]; then
        line="${line#SCORED NOTHING: test #}"
        line="${line//_/}"
        RV_P_NOTHING=$(_rv_words "${line//,/ }")
    fi
    RV_P_FAILED=$(_rv_words "$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C awk "$RV_FAILED_AWK" 2>/dev/null | LC_ALL=C sort -n | tr '\n' ' ')")
    line=$(LC_ALL=C grep -a "HANG SIGNATURE: " "$log" 2>/dev/null | tail -1 | tr -d '\r' | sed 's/.*HANG SIGNATURE: //')
    if [[ -n "$line" ]]; then
        RV_P_HANG="${line%% *}"
    fi
    return 0
}

# rv_compare_expect <log or ""> <expect file> <run_test.sh exit>
# Compares one probe run with its .expect. Sets RV_CMP_DIFF (empty on a match, else every
# disagreement as "<key>: got [..] expected [..]", '; ' separated) and RV_CMP_GOT (what the run
# showed, one line). Returns 0 on a match, 1 otherwise. A run with no readable log never matches.
rv_compare_expect() {
    local log="$1" exp="$2" got_exit="$3" key want got needle
    local -a needles
    RV_CMP_DIFF=""
    RV_CMP_GOT=""
    if [[ ! -r "$exp" ]]; then
        RV_CMP_DIFF="cannot read the expectation $exp"
        return 1
    fi
    for key in $RV_PROBE_KEYS_REQUIRED; do
        if ! rv_expect_get "$exp" "$key" >/dev/null; then
            RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }$key: not stated"
        fi
    done
    if [[ -z "$log" || ! -r "$log" ]]; then
        RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }no log for this run"
        RV_CMP_GOT="run_test.sh exit $got_exit, no log"
        return 1
    fi
    rv_probe_facts "$log"
    for key in rt_exit totals bad_counts scored_nothing failed_tests not_run hang; do
        want="$(rv_expect_get "$exp" "$key")" || continue
        case "$key" in
            rt_exit)        got="$got_exit" ;;
            totals)         got="$RV_P_TOTALS"; want="${want//_/}" ;;
            bad_counts)     got="$RV_P_BAD" ;;
            scored_nothing) got="$RV_P_NOTHING"; want="$(_rv_words "$want")" ;;
            failed_tests)   got="$RV_P_FAILED"; want="$(_rv_words "$want")" ;;
            not_run)        got="$RV_P_NOT_RUN"; want="$(_rv_words "$want")" ;;
            hang)           got="$RV_P_HANG" ;;
        esac
        if [[ "$got" != "$want" ]]; then
            RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }$key: got [$got] expected [$want]"
        fi
    done
    if want="$(rv_expect_get "$exp" lines)"; then
        IFS='|' read -r -a needles <<< "$want" || true
        for needle in "${needles[@]}"; do
            [[ -n "$needle" ]] || continue
            if ! printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aqF -- "$needle"; then
                RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }lines: not found [$needle]"
            fi
        done
    fi
    RV_CMP_GOT="run_test.sh exit $got_exit, totals [$RV_P_TOTALS], BAD TEST COUNTS $RV_P_BAD, scored nothing [$RV_P_NOTHING], failed [$RV_P_FAILED], not run [$RV_P_NOT_RUN], hang $RV_P_HANG"
    [[ -z "$RV_CMP_DIFF" ]]
}

# ---------------------------------------------------------------------------------------
# THE SWEEP'S FINAL VERDICT (run_regression.sh)
# ---------------------------------------------------------------------------------------
# rr_final_verdict -- prints the verdict block and returns 0 only when every suite ran and
# passed and the card ends healthy; anything short of that returns 1. Each condition is
# reported separately so the cause is explicit. Reads the sweep's globals:
#   REFORMAT_FAILED FAILED_SUITES[] STOP_ON_FAILURE FAILED_SUITE SUITE_NUM TOTAL_SUITES
#   AUDIT_FAILED_SUITES[] HANG_LINES[] TERMINAL_ANOMALIES[] INFRA_SUITES[] CLOSING_AUDIT_FAIL
#   AUDIT_LOG PREFLIGHT_FSCK_FAIL CARD_LEFT_DIRTY FROM_SUITE SUITES_RUN START_INDEX PREFLIGHT
#   NOT_RUN_LINES[] (may be unset) PLANTED_REFORMATS[] (may be unset)
# and the colour variables, which may be empty.
#
# NOT RUN NEVER DECIDES THE VERDICT AND IS NEVER LEFT OUT OF IT. Every suite that marked a test
# NOT RUN is listed, with the tests, whatever the outcome, and a passing sweep says how many
# tests went unproven in its result line, so a certification states what it did not prove on
# this card.
rr_final_verdict() {
    local run_ok=true f _h _s _n _nr_total=0

    if [[ "$REFORMAT_FAILED" == true ]]; then
        echo -e "  ${RED}ABORTED: card reformat failed — see the block above.${NC}"
        echo -e "  ${YELLOW}The card is in an unknown state; results after this point are void.${NC}"
        run_ok=false
    fi

    if [[ ${#FAILED_SUITES[@]} -gt 0 ]]; then
        if [[ "$STOP_ON_FAILURE" == true ]]; then
            echo -e "  ${RED}STOPPED: $FAILED_SUITE failed (suite $SUITE_NUM of $TOTAL_SUITES)${NC}"
        else
            echo -e "  ${RED}FAILED SUITES (${#FAILED_SUITES[@]}):${NC}"
            for f in "${FAILED_SUITES[@]}"; do
                echo -e "    ${RED}- $f${NC}  ($(_latest_log "$f"))"
            done
        fi
        if [[ ${#AUDIT_FAILED_SUITES[@]} -gt 0 ]]; then
            echo -e "  ${RED}OF WHICH THE CARD AUDIT FAILED AFTER (${#AUDIT_FAILED_SUITES[@]}) — each one's reason line names the audit log:${NC}"
            for f in "${AUDIT_FAILED_SUITES[@]}"; do
                echo -e "    ${RED}- $f${NC}"
            done
        fi
        if [[ ${#HANG_LINES[@]} -gt 0 ]]; then
            echo -e "  ${RED}HANG SIGNATURES (${#HANG_LINES[@]}) — A channel-dead, B suite-silent, C worker-wiped, D observer-frozen:${NC}"
            for _h in "${HANG_LINES[@]}"; do
                echo -e "    ${RED}- ${_h}${NC}"
            done
        fi
        run_ok=false
    fi

    if [[ ${#TERMINAL_ANOMALIES[@]} -gt 0 ]]; then
        echo -e "  ${YELLOW}TERMINAL EXIT ANOMALIES (${#TERMINAL_ANOMALIES[@]}) — these suites RAN and their${NC}"
        echo -e "  ${YELLOW}results ARE counted; pnut-term-ts exited non-zero on a completed run.${NC}"
        echo -e "  ${YELLOW}A tool defect, not a driver or test result (punch-listed 2026-08-24):${NC}"
        for _s in "${TERMINAL_ANOMALIES[@]}"; do echo -e "  ${YELLOW}  - ${_s}${NC}"; done
        echo ""
    fi

    if [[ ${#INFRA_SUITES[@]} -gt 0 ]]; then
        echo -e "  ${YELLOW}INFRASTRUCTURE FAILURES (${#INFRA_SUITES[@]}) — suite never executed,${NC}"
        echo -e "  ${YELLOW}retried once and still failed to download. NOT a driver result:${NC}"
        for f in "${INFRA_SUITES[@]}"; do
            echo -e "    ${YELLOW}- $f${NC}"
        done
        echo -e "  ${CYAN}Re-run just these: ./run_regression.sh --from <name>${NC}"
        run_ok=false
    fi

    if [[ "$CLOSING_AUDIT_FAIL" == true ]]; then
        echo -e "  ${RED}CLOSING AUDIT FAILED — the sweep left the card unhealthy.${NC}"
        echo -e "  ${CYAN}Audit log: ${AUDIT_LOG}${NC}"
        echo -e "  ${YELLOW}Treat as a hard blocker: on a fixed driver the sweep must end clean.${NC}"
        run_ok=false
    fi

    if [[ "$PREFLIGHT_FSCK_FAIL" == true ]]; then
        echo -e "  ${YELLOW}Note: the sweep-start card check did not come back clean — fsck failed,${NC}"
        echo -e "  ${YELLOW}could not fully repair, or the read-only audit found issues. Pre-existing,${NC}"
        echo -e "  ${YELLOW}informational.${NC}"
    fi

    if [[ "$CARD_LEFT_DIRTY" == true ]]; then
        echo ""
        echo -e "  ${YELLOW}$FAILED_SUITE is destructive — the card was left as-is so you can${NC}"
        echo -e "  ${YELLOW}inspect the damage (e.g. run the SD FAT32 audit).${NC}"
        echo -e "  ${CYAN}When done: ./run_regression.sh --reformat-only${NC}"
    fi

    if [[ ${#PLANTED_REFORMATS[@]} -gt 0 ]]; then
        echo -e "  ${YELLOW}CARD REFORMATTED AFTER A HUNG SUITE THAT PLANTS DAMAGE (${#PLANTED_REFORMATS[@]}) — its damage could not be put back:${NC}"
        for _s in "${PLANTED_REFORMATS[@]}"; do echo -e "    ${YELLOW}- ${_s}${NC}"; done
    fi

    if [[ ${#NOT_RUN_LINES[@]} -gt 0 ]]; then
        for _n in "${NOT_RUN_LINES[@]}"; do
            [[ "$_n" =~ :\ ([0-9]+)\ not\ run ]] && _nr_total=$((_nr_total + BASH_REMATCH[1]))
        done
        echo -e "  ${YELLOW}NOT RUN (${_nr_total} test(s) in ${#NOT_RUN_LINES[@]} suite(s)) — this card lacks what they need; neither passed nor failed, and NOT proven on this card:${NC}"
        for _n in "${NOT_RUN_LINES[@]}"; do
            echo -e "    ${YELLOW}- ${_n}${NC}"
        done
    fi

    if [[ "$run_ok" == false ]]; then
        echo ""
        return 1
    fi

    _s=""
    if [[ $_nr_total -gt 0 ]]; then
        _s=", ${_nr_total} test(s) NOT RUN"
    fi
    if [[ -n "$FROM_SUITE" ]]; then
        echo -e "  ${GREEN}Result: ALL $SUITES_RUN SUITES PASSED (resumed from #$((START_INDEX + 1)))${_s}${NC}"
    else
        echo -e "  ${GREEN}Result: ALL $TOTAL_SUITES SUITES PASSED${_s}${NC}"
    fi
    if [[ "$PREFLIGHT" == true && "$CLOSING_AUDIT_FAIL" == false ]]; then
        echo -e "  ${GREEN}Card health: closing audit clean.${NC}"
    fi
    echo ""
    return 0
}
