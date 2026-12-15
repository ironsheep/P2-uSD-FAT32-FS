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
#       failure marker (see rv_scan_markers). Nothing else returns 0: a terminal that
#       exits 0 over a log with no END_SESSION is exit 2.
#   1   compilation failed
#   2   the binary never reached the P2: no log written for this run carries END_SESSION.
#       The cause is named (RV_EXIT2_CAUSE): no-log (no log for this run), download-incomplete
#       (a log, and the download never completed: the binary did not reach the P2) or partial-run
#       (the download completed and the log stops short of END_SESSION: the program started and
#       did not finish). The sweep retries the first two once and never the third: a partial run
#       is a red with its cause
#   3   timeout: END_SESSION was not seen within -t seconds, or the silence watchdog stopped
#       the run (a hang signature of kind S says so)
#   4   ran to completion with no failure marker, but pnut-term-ts exited non-zero (a
#       terminal anomaly, not a result)
#   5   ran to completion and did NOT pass: a failure marker is in the log, or the log could
#       not be read. A run that is both this and a terminal anomaly returns 5, and the
#       console says the terminal also exited non-zero.
#   6   REFUSED (--download-only): the seal or the binary is not the one pinned -- the seal's
#       manifest is not the sheet's md5, is dirty, records no single-driver gate, is of another
#       source or the tree's seal scope is not clean, holds no row for the binary, or the binary
#       is not its row's md5 or --expect-md5. Nothing was downloaded. It is decided by files,
#       not by the link, so it is never a transient: no runner retries it, and a sweep scores it
#       a failure with the REFUSED line, which run_test.sh writes to a log of its own
#       (<program>_<time>.log in tools/logs/, named on its "Log file:" line)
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
RV_EXIT_REFUSED=6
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

# pnut-term-ts writes a per-line timestamp and can split a logical line mid-word, and a NUL
# byte can sit inside a word, so no marker is reliably greppable in the raw log. Every verdict
# reads the cleaned text: NULs and CRs deleted first (so the timestamp strip and the joins see
# plain text), timestamps stripped, everything joined, then re-split on "Cog" boundaries to
# rebuild logical lines.
#
# A new logical line starts only where the debugger prints a cog's prefix: a raw line (after its
# timestamp) that begins "Cog<digit>", or ".Cog<digit>" when the loader's dot rides in front of it
# (the dot stays with the line before). The word "Cog" anywhere else -- a banner, a test title --
# is text and does not start a line. Every other raw line, whether the rest of a split line or a
# terminal [SYSTEM] line, is joined to the line before it.
_clean_stream() {   # _clean_stream  (text on stdin)
    LC_ALL=C tr -d '\0\r' | LC_ALL=C sed -E 's/^\[[-0-9T:.]+\] //' | LC_ALL=C awk '
        /^\.?Cog[0-7]/ { if (substr($0, 1, 1) == ".") { printf "."; $0 = substr($0, 2) } printf "\n%s", $0; next }
        { printf "%s", $0 }'
}
_clean_log() {   # _clean_log <logfile>
    _clean_stream < "$1"
}

# THE CLEANED TEXT IS MADE ONCE PER LOG. A verdict reads the same log through several readers (the
# marker scan, the completion check, the hang classifier, the sweep's row), and cleaning a
# multi-megabyte transcript is the costly step of each. _rv_clean <log> leaves the cleaned text in
# RV_CLEAN_TEXT and remembers which log it came from by path, size and modification time, so a log
# that has not changed is not cleaned again, and one that was appended to (run_test.sh appends its
# own lines) is. The cache is a shell variable: nothing is written to disk and nothing needs
# removing at exit. A reader run inside $(...) sees the cache its parent held and cannot add to it.
RV_CLEAN_KEY=""
RV_CLEAN_TEXT=""
_rv_stamp() {   # _rv_stamp <file> -- "<size> <mtime> <inode> <fingerprint>", or nothing when unreadable
    local st
    st="$(stat -c '%s %Y %i' "$1" 2>/dev/null)" || st=""
    [[ -n "$st" ]] || st="$(stat -f '%z %m %i' "$1" 2>/dev/null)" || st=""
    [[ -n "$st" ]] || return 0
    # Two different logs of one size, written under one name inside one second, agree on all of the
    # above on a filesystem that reuses the inode; the fingerprint (the checksum of the first and of
    # the last 4 KB) tells them apart. It does not see a change confined to the middle of a log
    # larger than 8 KB; a log run_test.sh has appended to has a new size and a new tail anyway.
    printf '%s %s %s' "$st" "$(head -c 4096 "$1" 2>/dev/null | cksum)" "$(tail -c 4096 "$1" 2>/dev/null | cksum)"
}
_rv_clean() {   # _rv_clean <logfile> -- sets RV_CLEAN_TEXT
    local stamp
    stamp="$(_rv_stamp "$1")"
    if [[ -n "$stamp" && "$1 $stamp" == "$RV_CLEAN_KEY" ]]; then
        return 0
    fi
    RV_CLEAN_TEXT="$(_clean_log "$1")"
    RV_CLEAN_KEY=""
    [[ -n "$stamp" ]] && RV_CLEAN_KEY="$1 $stamp"
    return 0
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
#   "* EXPECT MISMATCH"           the suite ran something other than it declared (see THE SUITE'S
#                                 DECLARATION below); the host also checks that itself, and adds
#                                 one marker when it finds the transcript short of the declaration
#   "* <n> Tests - ... Fail: <k>" a totals line whose failure count is not zero
#   "* HANG SIGNATURE: "          the observer (C) or the suite cog (D) named a hang
#   "LEDGER WRITERS: cogs $<mask> scored ..." and "LEDGER WRITER: cog <n> scored ..."
#                                 a cog scored when it may not: any cog but the observer and the
#                                 suite cog, the suite cog after its done flag, or the observer
#                                 while the suite cog still ran with its flag clear
#   "HELPER STACKS NOT KEPT: ..." a helper-stack registration was refused, so its stack was never
#                                 judged; "HELPER STACKS NOT REGISTERED: ..." an array judged, or a
#                                 suite's own cogs started, with no registration; "HELPER STACKS
#                                 NOT REPORTED: ..." a registered array reportWorkerStacks() never
#                                 judged
#   "*  COGS STILL RUNNING: cogs $<mask> ..."
#                                 a cog the run started was still running when the totals were
#                                 printed: the driver's worker after stop(), the suite cog after its
#                                 done flag, one of the suite's own, or one it recorded with
#                                 noteLeftRunning() in a run that scored no failure
#   "*  COGS LEFT RUNNING: cogs $<mask> ..."
#                                 a cog the suite recorded with noteLeftRunning() has stopped by the
#                                 totals (on its own, stopped, or freed and launched again), and the
#                                 run scored no failure for the record to follow
#   "WATCH NOT RUNNING: results void"
#                                 the hub-write watch (isp_rt_watch) was not running, or its cog was
#                                 another program's, when its results were read: nothing it reports holds
#   "*  CLOCK MISMATCH"           the program's clock differs from the one its build asked for, at
#                                 the start or at the end of the run; or, during the run, the
#                                 observer read a clock that is neither the build's nor the one the
#                                 suite declared, or never read the declared one (the host also
#                                 checks every clkfreq= itself: see THE CLOCK below)
#   "* STACK VERDICT (<when>): ... end=BROKEN" or "guard=BROKEN"
#                                 a worker, suite or helper stack end mark, or the worker's byte
#                                 guard, is broken
#   "WORKER STACK BYTE GUARD BROKEN: ..."
#                                 the worker's byte guard after its stack end mark changed
#   "* SUITE COG: STOPPED after <ms> ms -- ..." and "* SUITE COG: TIMED OUT after <ms> ms -- ..."
#                                 the suite cog did not finish (stopped by the observer for an
#                                 overflowed worker or because it died, or past its budget)
#   Each of these also adds failures to the framework's totals line; they are read here as well,
#   so a transcript cut before that line, or a framework that miscounted, still fails.
#   "STACK GUARD VIOLATION"       the driver's checkStackGuard() found a byte of the worker's
#                                 stack guard changed (micro_sd_fat32_fs.spin2, checkStackGuard()).
#                                 It is the driver's line, not the framework's, but it prints only
#                                 on a broken guard, from the calling cog, so it is anchored the
#                                 same way. A suite that scores each test as passing can still carry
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
# A transcript that carries the totals text and not a whole totals line (the capture ended inside
# it) is one marker too: the run's verdict line is missing, and a cut line cannot be told from a
# clean one by its first half.
#
# Every pattern is matched against the cleaned text (_clean_log), never the raw log: the raw
# log splits a line mid-word at a timestamp, and a NUL inside a word defeats a raw match.
#
# `grep -c` PRINTS "0" and EXITS 1 when nothing matches, so the count is read from its output
# and never from a fallback (a `|| echo 0` once left the two-line string "0\n0" and broke the
# arithmetic on exactly the clean runs). A log that cannot be read is "not scanned", its own
# outcome, never "scanned, clean".
RV_TOTALS_TEXT='Tests - Pass:'
# The whole totals line, as ShowTestEndCounts() prints it. A line that carries RV_TOTALS_TEXT and
# not this pattern was cut: the serial capture ended inside it.
RV_TOTALS_WHOLE_PATTERN='Cog[0-7] +\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [0-9_]+'
RV_FRAMEWORK_PATTERN='(^|[]] )Cog[0-7] +(-> ([A-Z]+ )*FAIL|-> Sub-FAIL|instrument BROKEN|SETUP FAILED|\* +BAD TEST COUNTS|\* +EXPECT MISMATCH|\* +CLOCK MISMATCH|\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [1-9]|\* HANG SIGNATURE: |STACK GUARD VIOLATION|(\* +)?LEDGER WRITERS?: |(\* +)?HELPER STACKS NOT (KEPT|REGISTERED|REPORTED): |\* +COGS (STILL|LEFT) RUNNING: |WATCH NOT RUNNING: results void|\* STACK VERDICT \([^)]*\):.*(end|guard)=BROKEN|WORKER STACK BYTE GUARD BROKEN|\* SUITE COG: (STOPPED|TIMED OUT) after)'
RV_PROSE_PATTERN='-> ([A-Z]+ )*FAIL|Sub-FAIL|instrument BROKEN|SETUP FAILED|WRITE_ERR|CONFIRMED WRITE CORRUPTION|FATAL|ERROR:|MISMATCH|Cannot initialize|BAD TEST COUNTS|STACK GUARD VIOLATION|Cog[0-7] +\* HANG SIGNATURE: |LEDGER WRITERS?: |HELPER STACKS NOT (KEPT|REGISTERED|REPORTED): |COGS (STILL|LEFT) RUNNING: |WATCH NOT RUNNING: results void|STACK VERDICT \([^)]*\):.*(end|guard)=BROKEN|WORKER STACK BYTE GUARD BROKEN|SUITE COG: (STOPPED|TIMED OUT) after'
RV_TEST_START_PATTERN='(^|[]] )Cog[0-7] +\* Test #[0-9_]+: '

# rv_scan_markers <log>
# Sets RV_ERR_SCANNED (1 = the log was read), RV_ERR_COUNT (marker lines, plus one when a
# suite started tests and printed no totals, plus one when the totals line is cut), RV_ERR_MODE
# (framework | prose), RV_ERR_PATTERN (the pattern used, so a display grep reads the same one),
# RV_NO_TOTALS (1 = the no-totals marker was counted), RV_TOTALS_CUT (1 = the cut-totals marker
# was counted) and RV_ERR_CLEAN (the cleaned text everything was read from, for a display grep).
rv_scan_markers() {
    local log="$1" clean flags f_totals f_tests f_whole
    RV_ERR_COUNT=0
    RV_ERR_SCANNED=0
    RV_ERR_MODE=""
    RV_ERR_PATTERN=""
    RV_ERR_CLEAN=""
    RV_NO_TOTALS=0
    RV_TOTALS_CUT=0
    RV_EXP_STATE="none"
    RV_EXP_WHY=""
    RV_EXP_FAIL=0
    RV_EXP_UNJUDGED=0
    RV_EXP_UNJUDGED_TESTS=""
    RV_CLK_FAIL=0
    RV_CLK_WHY=""
    RV_CLK_REQUESTED=""
    [[ -n "$log" && -r "$log" ]] || return 0
    _rv_clean "$log"
    clean="$RV_CLEAN_TEXT"
    RV_ERR_CLEAN="$clean"
    # One pass answers the three questions about the shape of the transcript: does it carry the
    # totals text, a test header, a whole totals line. A whole totals line begins a cog's message,
    # as the sweep row reads it: totals-shaped text inside another line is not one.
    flags="$(printf '%s\n' "$clean" | P_TS="$RV_TEST_START_PATTERN" P_WH="$RV_TOTALS_WHOLE_PATTERN" P_TX="$RV_TOTALS_TEXT" LC_ALL=C awk '
        BEGIN { ts = ENVIRON["P_TS"]; wh = "^" ENVIRON["P_WH"]; tx = ENVIRON["P_TX"] }
        index($0, tx) > 0 { t = 1 }
        $0 ~ ts { s = 1 }
        $0 ~ wh { w = 1 }
        END { print t + 0, s + 0, w + 0 }' 2>/dev/null)"
    read -r f_totals f_tests f_whole <<< "$flags"
    if [[ "$f_totals" == 1 ]]; then
        RV_ERR_MODE="framework"
        RV_ERR_PATTERN="$RV_FRAMEWORK_PATTERN"
    else
        RV_ERR_MODE="prose"
        RV_ERR_PATTERN="$RV_PROSE_PATTERN"
    fi
    RV_ERR_COUNT=$(printf '%s\n' "$clean" | LC_ALL=C grep -acE -- "$RV_ERR_PATTERN" 2>/dev/null)
    # Anything non-numeric means grep itself failed, not that the log was clean.
    case "$RV_ERR_COUNT" in
        ''|*[!0-9]*) RV_ERR_COUNT=0; return 0 ;;
    esac
    RV_ERR_SCANNED=1
    if [[ "$RV_ERR_MODE" == "prose" && "$f_tests" == 1 ]]; then
        RV_NO_TOTALS=1
        RV_ERR_COUNT=$((RV_ERR_COUNT + 1))
    fi
    if [[ "$RV_ERR_MODE" == "framework" && "$f_whole" != 1 ]]; then
        RV_TOTALS_CUT=1
        RV_ERR_COUNT=$((RV_ERR_COUNT + 1))
    fi
    # The host's own reading of the suite's declaration, apart from the framework's verdict
    # line, so a transcript cut before that line, or one whose framework was wrong, still fails.
    # The log itself goes with the text: the build record run_test.sh appended is read from it.
    rv_expect_text "$clean" "$log"
    RV_ERR_COUNT=$((RV_ERR_COUNT + RV_EXP_FAIL))
    # And of the clock, against the one the runner built for (see THE CLOCK).
    rv_clock_text "$clean" "$log"
    RV_ERR_COUNT=$((RV_ERR_COUNT + RV_CLK_FAIL))
    return 0
}

# ---------------------------------------------------------------------------------------
# THE SUITE'S DECLARATION (run_test.sh, run_regression.sh)
# ---------------------------------------------------------------------------------------
# A suite states what it runs in go(), before it launches (isp_rt_utilities declareSuite(),
# declareScores() and declareListedChecks()), and the framework prints it at the head of the
# transcript:
#     * EXPECT: tests=<n> checks=<n> card-dependent=<k>
#     * EXPECT: card-dependent test #<t> needs=<token>[,<token>]       (k of these)
#     * EXPECT: asserts=<n> bare=<n>
#     * EXPECT: card-dependent test #<t> runs checks=<min>..<max> asserts=<n> bare=<n>
# and closes the run with one of
#     * EXPECT MET: ...                                  every declared fact held
#     *  EXPECT MISMATCH: ...                            one line for each that did not (each also adds
#                                                        one to the totals line's Fail count)
#     * EXPECT: undeclared                               the suite declared nothing
# Between them, a NOT RUN that names what it stands for prints, after its "-> NOT RUN:" line,
#     NOT RUN NEEDS: test #<t> <token>
# and before it, for a token that is not the card's own, its premise:
#     * PREMISE: test #<t> build=<symbol>                the -D symbol the test needs
#     * PREMISE: test #<t> held-cog=<symbol> cog=<n>     the -D symbol under which the framework holds
#                                                        a cog the test needs
#     * PREMISE: test #<t> <token>:<name>=<value>        what the run found, and the one code it is
#                                                        evidence for, by its NOT RUN NEEDS token
#                                                        (volume, card-state, clock, timing)
# a suite that knows its card prints "* CARD: name=<name>" and one "* CARD: has=<token>" or
# "* CARD: lacks=<token>" for each capability the card table states (isp_rt_utilities noteCard()),
# every score line ends in " [assert]" (a single evaluate*() call) or " [bare]" (the suite's own
# recordPass() or recordFail()) or in neither (a sub-check record, or a score the framework made),
# a test the framework opens and scores on the spot inside another is followed by
#     SCORES RETURN TO TEST #<t>
# and a test whose check count changed once its checks began prints
#     SUB-CHECK COUNT CHANGED LATE: test #<t>, ...
# The host does not trust the framework's verdict. It recounts the declared facts from the
# transcript's own lines and compares them with the declaration. Every score and check is charged
# to the test of the last header, or of the last SCORES RETURN line after it, as the framework
# charges it:
#   tests      the head line declares at least one test (declareSuite() refuses fewer), and the totals
#              line's test count, the "* Test #<n>:" headers (their number, their highest number, none
#              twice) all equal the declared count
#   checks     the "exec=" of every Sub-Test Results line printed in a test not on the card-dependent
#              list adds up to the declared fixed checks (only a line that begins a cog's message with
#              "Sub-Test Results:" counts: an "[exec=" in text a suite prints does not)
#   scores     the "[assert]" and "[bare]" score lines of the tests not on the list equal the
#              declared asserts and bare; a declaration with no "EXPECT: asserts=" line names no
#              single scores and fails, so a suite not yet declaring them cannot pass
#   one runs   on a head line that declares at least one test, the card-dependent count is below the
#              test count, so at least one test always runs (declareSuite() refuses a list that leaves
#              none): a declaration whose every test may be NOT RUN fails, whatever its verdict line
#              says (a head of 0 tests is refused by the tests rule, with its own reason)
#   entries    every card-dependent entry names a token: a bare entry is refused
#   listed run every card-dependent test that ran (a header and no NOT RUN) has one "runs" line,
#              and its own exec= total lies in min..max and its [assert] and [bare] lines equal the
#              declared counts; a "runs" line for a test off the list fails
#   NOT RUN    every test with a "-> NOT RUN:" line is on the list; the list is read from the head
#              lines and must be as long as the head line says. The NOT RUN must carry one of its
#              entry's tokens on its NOT RUN NEEDS line, and is then judged by what it stands for:
#                card token   (card-known cmd-crc data-crc cmd23 high-speed) fails when the card line
#                             says the card has it, and when the transcript has no "* CARD: name=" line
#                             at all (noteCard() never called); with a card line silent on it, it is
#                             accepted unjudged
#                build        needs its "PREMISE: ... build=<symbol>" line, and fails when the build's
#                             -D set (run_test.sh's BUILD line) holds the symbol or is not recorded
#                held-cog     needs its "PREMISE: ... held-cog=<symbol>" line naming RT_WATCH or
#                             RT_MEM_WATCH, and fails when the build's -D set does not hold the
#                             symbol or is not recorded
#                volume, card-state, clock, timing
#                             needs a PREMISE line in the same test before the NOT RUN whose token is
#                             the one the NOT RUN carries: a line for the clock stands before no NOT RUN
#                             for timing, and a line that names no token covers nothing. The host cannot
#                             check the value, so it is accepted unjudged
#   late count a test that changed its check count late is on the list
#   verdict    the framework's own line is present: a declared transcript that ends without
#              "EXPECT MET" or "EXPECT MISMATCH" was cut, or its framework printed none
#   head       a transcript with "EXPECT MET", "EXPECT MISMATCH", a card-dependent line, a "runs"
#              line or an "EXPECT: asserts=" line and no "EXPECT: tests=" line lost its head, which
#              is not the same as declaring nothing
# and a totals line of 0 tests is refused in every suite, declared or not.
#   card probe a suite that declares the driver's end-of-test card check (declareCardProbe()) prints
#              "* CARD PROBE: <p> probed, <f> failed (first after test #<n>: <status> <detail>)" at its
#              totals, and one failure is already in the totals line when f is above 0. A build with no
#              test hooks prints "* CARD PROBE: none build=SD_INCLUDE_TEST_HOOKS" when it declares, and
#              that line fails when the build's -D set holds the symbol, or the log records no set
#              (as a NOT RUN for build does), or the line is printed twice or names another symbol
#
# THE BALANCE. Every suite, declared or not, whose last whole totals line reads Fail: 0 is held to
# what its own lines add up to, so a framework that loses a score without counting a failure cannot
# print a green line the host believes:
#   sum        Pass plus the count on the "* NOT RUN:" line (0 when there is none) equals Tests
#   NOT RUN    the tests with a "-> NOT RUN:" line are as many as that line counts
#   headers    the distinct "* Test #<n>:" headers are as many as Tests
#   scores     every header is followed by a score line ("-> pass" or "-> FAIL", a re-score and a
#              withdrawn NOT RUN not counted, as they move a score already made) or a NOT RUN line,
#              and no score line comes before the first header
# The scores rule asks for at least one score line and not exactly one: a suite may print "-> pass"
# in its own words (SD_RT_raw_sector_tests does, on each good read-back), which no reading of the
# text can tell from the framework's line. A score counted twice shows in the sum instead, as Pass
# then exceeds Tests less NOT RUN. A totals line with a failure is red already and is not balanced.
#
# Sets RV_EXP_STATE (declared | undeclared | none), RV_EXP_FAIL (1 when a rule above broke),
# RV_EXP_WHY (the broken rules, '; ' separated), RV_EXP_UNJUDGED (the NOT RUN tests accepted
# unjudged, in a declared transcript) and RV_EXP_UNJUDGED_TESTS (their numbers, ascending). "none" is
# a transcript with no declaration and no totals line: a diagnostic, or a run that died first,
# which the other rules judge.
#
# AN UNDECLARED SUITE IS A FAILURE while RV_UNDECLARED_FAILS is 1: every suite declares, so a suite
# that declares nothing lost its declaration and is not held to a count. Set to 0 it is only a note
# (check_runner_verdicts.sh does that for a fixture transcript recorded before suites declared).
# AN APPARATUS PROBE IS NOT A SUITE: a log whose last BINARY line names a probe's own binary built
# from src/regression-tests/apparatus/ (rv_binary_is_probe) is judged as if RV_UNDECLARED_FAILS were 0,
# so its declaring nothing is a note and its .expect judges the rest. That holds for the binary the
# log records and is keyed to nothing else; a probe that declares is held to its declaration as a
# suite is.
RV_UNDECLARED_FAILS=1

RV_EXPECT_AWK='
function ungroup(s) { gsub(/_/, "", s); return s }
function num(s) { if (match(s, /^[0-9_]+/)) return ungroup(substr(s, 1, RLENGTH)) + 0; return -1 }
function why(msg) { reasons = reasons (reasons == "" ? "" : "; ") msg }
function isCardToken(t) { return t == "card-known" || t == "cmd-crc" || t == "data-crc" || t == "cmd23" || t == "high-speed" }
function isPremiseToken(t) { return t == "volume" || t == "card-state" || t == "clock" || t == "timing" }
# The -D symbols under which isp_rt_utilities holds a cog for its own use (RT_HELD_COGS there).
function isHoldingSymbol(s) { return s == "RT_WATCH" || s == "RT_MEM_WATCH" }
function inList(t, list,   parts, k, m) { m = split(list, parts, ","); for (k = 1; k <= m; k++) if (parts[k] == t) return 1; return 0 }
# The keys of a[], as numbers, ascending in out[1..]; returns how many. A walk over the tests a log
# names goes through this, never from 1 up to a number the log printed: that number may be anything.
# An insertion sort: a log names a few hundred tests at most.
function ascending(a, out,   k, v, i, cnt) {
    cnt = 0
    for (k in a) {
        v = k + 0
        for (i = cnt; i >= 1 && out[i] > v; i--) out[i + 1] = out[i]
        out[i + 1] = v
        cnt++
    }
    return cnt
}
# The balance of a green totals line, declared or not (see THE BALANCE below).
function balance(   n, nrHeads, heads, missing, nMissing, order, cnt, j) {
    if (totalsSeen == 0 || totalsFail != 0) return
    if (totalsPass + nrLine != totalsTests) why("the totals line reads " totalsTests " tests, Pass: " totalsPass " and Fail: 0, with " nrLine " NOT RUN: when nothing failed, the passes and the NOT RUN tests add up to the tests")
    nrHeads = 0; for (n in notRun) nrHeads++
    if (nrHeads != nrLine) why(nrHeads " test(s) print a NOT RUN line and the \"* NOT RUN:\" line counts " nrLine)
    heads = 0; for (n in seenHeader) heads++
    if (heads != totalsTests) why(heads " test header(s) under a totals line of " totalsTests " tests that reads Fail: 0")
    missing = ""; nMissing = 0
    cnt = ascending(seenHeader, order)
    for (j = 1; j <= cnt; j++) {
        n = order[j]
        if (n >= 1 && !(n in scored) && !(n in notRun)) { nMissing++; if (nMissing <= 8) missing = missing " #" n }
    }
    if (nMissing > 0) why(nMissing " test(s) print no score line and no NOT RUN line under a totals line that reads Fail: 0:" missing (nMissing > 8 ? " and more" : ""))
    if (preScores > 0) why(preScores " score line(s) before the first test header under a totals line that reads Fail: 0")
}
BEGIN {
    cur = 0; totalsSeen = 0; totalsTests = -1; totalsPass = -1; totalsFail = -1; nrLine = 0
    nDefs = split(defines, defList, " ")
    for (k = 1; k <= nDefs; k++) defSet[defList[k]] = 1
}
{
    line = $0
    # A score line, charged to the open test: the framework prints exactly one per test that ran. A
    # re-score and a withdrawn NOT RUN move a score that is already counted, so they are not one.
    if (line ~ /^Cog[0-7] +-> (pass|FAIL)/ && line !~ /^Cog[0-7] +-> FAIL \((NOT RUN )?test #[0-9_]+ (re-scored|fails):/) {
        if (cur > 0) scored[cur]++; else preScores++
    }
    if (line ~ /^Cog[0-7] +\* EXPECT: tests=[0-9_]+ checks=[0-9_]+ card-dependent=[0-9_]+/) {
        decls++
        s = substr(line, index(line, "tests="))
        split(s, f, " ")
        t = f[1]; sub(/^tests=/, "", t); expTests = num(t)
        c = f[2]; sub(/^checks=/, "", c); expChecks = num(c)
        d = f[3]; sub(/^card-dependent=/, "", d); expListed = num(d)
    } else if (line ~ /^Cog[0-7] +\* EXPECT: card-dependent test #[0-9_]+ runs checks=[0-9_]+\.\.[0-9_]+ asserts=[0-9_]+ bare=[0-9_]+/) {
        # The declared run of a listed test (declareListedChecks()); read before the list line,
        # whose pattern it also matches.
        n = num(substr(line, index(line, "test #") + 6))
        runsDecl[n]++
        nRuns++
        s = substr(line, index(line, "checks=") + 7)
        rMin[n] = num(s)
        rMax[n] = num(substr(s, index(s, "..") + 2))
        rAsserts[n] = num(substr(line, index(line, " asserts=") + 9))
        rBare[n] = num(substr(line, index(line, " bare=") + 6))
    } else if (line ~ /^Cog[0-7] +\* EXPECT: card-dependent test #[0-9_]+/) {
        n = num(substr(line, index(line, "test #") + 6))
        if (!(n in listed)) { listed[n] = 1; nListed++ }
        if (match(line, / needs=[a-z0-9,-]+/)) needsDecl[n] = substr(line, RSTART + 7, RLENGTH - 7)
    } else if (line ~ /^Cog[0-7] +\* PREMISE: test #[0-9_]+ [^ =]+=/) {
        # A premise counts for the open test only, and only before its NOT RUN. A build line names
        # the symbol; an observation line covers the one token before its colon, and one with no
        # token covers nothing.
        s = substr(line, index(line, "test #") + 6)
        n = num(s)
        if (n > 0 && n == cur && !(cur in notRun)) {
            s = substr(s, index(s, " ") + 1)
            k = index(s, "=")
            name = substr(s, 1, k - 1)
            value = substr(s, k + 1)
            if (index(value, " ") > 0) value = substr(value, 1, index(value, " ") - 1)
            if (name == "build") buildSym[cur] = value
            else if (name == "held-cog") heldSym[cur] = value
            else if (name ~ /^[a-z0-9-]+:[^:]/) {
                ptok = substr(name, 1, index(name, ":") - 1)
                if (!((cur, ptok) in premTok)) { premTok[cur, ptok] = 1; premToks[cur] = premToks[cur] (premToks[cur] == "" ? "" : ",") ptok }
            } else premUntokened[cur] = 1
        }
    } else if (line ~ /^Cog[0-7] +SCORES RETURN TO TEST #[0-9_]+/) {
        cur = num(substr(line, index(line, "TEST #") + 6))
    } else if (line ~ /^Cog[0-7] +\* EXPECT: asserts=[0-9_]+ bare=[0-9_]+/) {
        scoreDecls++
        s = substr(line, index(line, "asserts="))
        split(s, f, " ")
        a = f[1]; sub(/^asserts=/, "", a); expAsserts = num(a)
        b = f[2]; sub(/^bare=/, "", b); expBare = num(b)
    } else if (line ~ /^Cog[0-7] +NOT RUN NEEDS: test #[0-9_]+ [a-z0-9-]+/) {
        s = substr(line, index(line, "test #") + 6)
        n = num(s)
        split(s, f, " ")
        carried[n] = f[2]
    } else if (line ~ /^Cog[0-7] +\* CARD: (has|lacks)=[a-z0-9-]+/) {
        s = substr(line, index(line, "CARD: ") + 6)
        split(s, f, " ")
        split(f[1], kv, "=")
        if (kv[1] == "has") cardHas[kv[2]] = 1; else cardLacks[kv[2]] = 1
    } else if (line ~ /^Cog[0-7] +\* CARD: name=/) {
        cardNamed = 1
    } else if (line ~ /^Cog[0-7] +\* CARD PROBE: none build=/) {
        # The suite was built without the hooks that hold the probe (declareCardProbe(0)): judged
        # against the -D set of the build in END.
        probeNone++
        probeSym = substr(line, index(line, "build=") + 6)
        sub(/ .*/, "", probeSym)
    } else if (line ~ /^Cog[0-7] +\* NOT RUN: [0-9_]+/) {
        nrLine = num(substr(line, index(line, "NOT RUN: ") + 9))
    } else if (line ~ /^Cog[0-7] +SUB-CHECK COUNT CHANGED LATE: test #[0-9_]+/) {
        late[num(substr(line, index(line, "test #") + 6))] = 1
    } else if (line ~ /^Cog[0-7] +-> (pass|FAIL)/ && (index(line, " [assert]") > 0 || index(line, " [bare]") > 0)) {
        if (cur > 0 && !(cur in listed)) { if (index(line, " [assert]") > 0) fixedAsserts++; else fixedBare++ }
        else if (cur > 0) { if (index(line, " [assert]") > 0) listedAsserts[cur]++; else listedBare[cur]++ }
    } else if (line ~ /^Cog[0-7] +\* EXPECT MET/) {
        met++
    } else if (line ~ /^Cog[0-7] +\* +EXPECT MISMATCH/) {
        mism++
    } else if (line ~ /^Cog[0-7] +\* EXPECT: undeclared/) {
        undecl++
    } else if (line ~ /^Cog[0-7] +\* Test #[0-9_]+: /) {
        cur = num(substr(line, index(line, "Test #") + 6))
        headers++
        if (cur > maxHeader) maxHeader = cur
        if (cur in seenHeader) dupHeaders++
        seenHeader[cur] = 1
    } else if (line ~ /^Cog[0-7] +-> NOT RUN: /) {
        if (cur == 0) unattached++
        else if (!(cur in notRun)) { notRun[cur] = 1; if (!(cur in listed)) offList = offList " #" cur }
    } else if (line ~ /^Cog[0-7] +Sub-Test Results: .*\[exec=/) {
        # Only the result line the framework prints: an "[exec=" in text a suite prints is not one.
        e = num(substr(line, index(line, "[exec=") + 6))
        if (e >= 0) { if (cur in listed) listedChecks[cur] += e; else fixedChecks += e }
    } else if (line ~ /^Cog[0-7] +\* [0-9_]+ Tests - Pass: [0-9_]+, Fail: [0-9_]+/) {
        totalsSeen++
        totalsTests = num(substr(line, index(line, "* ") + 2))
        totalsPass = num(substr(line, index(line, "Pass: ") + 6))
        totalsFail = num(substr(line, index(line, "Fail: ") + 6))
    }
}
END {
    if (decls == 0) {
        # A verdict line, a card-dependent line or a score line with no head line before it is a
        # declaration that lost its head (the head never reached the capture, or was cut): that is
        # not a suite that declared nothing, and it fails whatever else the transcript holds.
        if (met + mism + nListed + nRuns + scoreDecls > 0) { print "declared-fail"; print "the declaration lost its head: a verdict, card-dependent or score line is present and the \"EXPECT: tests=\" line is not"; print "unjudged 0"; exit }
        if (totalsSeen == 0) { print "none"; print ""; print "unjudged 0"; exit }
        if (totalsTests == 0) why("the totals line reports 0 tests")
        if (reasons == "" && undeclFails + 0 == 1) why("the suite declares nothing")
        balance()
        print (reasons == "" ? "undeclared" : "undeclared-fail"); print reasons; print "unjudged 0"; exit
    }
    if (decls > 1) why("the declaration is printed " decls " times")
    if (nListed != expListed) why("the card-dependent list holds " nListed " of the " expListed " tests its head line says")
    if (expTests < 1) why("the head line declares " expTests " tests: a declaration declares at least one (declareSuite() refuses fewer)")
    else if (expListed >= expTests) why("the head line lists " expListed " card-dependent test(s) of " expTests ": a declaration leaves at least one test that always runs")
    if (totalsSeen > 0 && totalsTests == 0) why("the totals line reports 0 tests")
    if (totalsSeen == 0) why("the transcript has no totals line")
    else if (totalsTests != expTests) why("the totals line counts " totalsTests " tests, " expTests " declared")
    if (headers != expTests || maxHeader != expTests || dupHeaders > 0) why(headers + 0 " test header(s), highest #" maxHeader + 0 ", " dupHeaders + 0 " repeated; " expTests " declared")
    if (fixedChecks + 0 != expChecks) why(fixedChecks + 0 " sub-check(s) in the fixed tests, " expChecks " declared")
    if (scoreDecls == 0) why("the declaration names no single scores: no \"EXPECT: asserts=\" line (" fixedAsserts + 0 " assertion(s) and " fixedBare + 0 " bare score(s) in the fixed tests)")
    else {
        if (scoreDecls > 1) why("the score declaration is printed " scoreDecls " times")
        if (fixedAsserts + 0 != expAsserts) why(fixedAsserts + 0 " assertion(s) in the fixed tests, " expAsserts " declared")
        if (fixedBare + 0 != expBare) why(fixedBare + 0 " bare score(s) in the fixed tests, " expBare " declared")
    }
    if (offList != "") why("NOT RUN outside the card-dependent list:" offList)
    # A card probe reported absent for a symbol the build defines was available: the suite did not check its card.
    if (probeNone > 1) why("the card probe is reported absent " probeNone " times")
    if (probeNone > 0) {
        if (probeSym != "SD_INCLUDE_TEST_HOOKS") why("the card probe is reported absent for build symbol " probeSym ", and only SD_INCLUDE_TEST_HOOKS holds it")
        else if (definesRecorded + 0 != 1) why("the card probe is reported absent for build symbol " probeSym ", and the log records no -D set to judge it by (run_test.sh BUILD defines=)")
        else if (probeSym in defSet) why("the card probe is reported absent for build symbol " probeSym ", which the build defines")
    }
    # Every entry names what its NOT RUN stands for, and a run is declared only for a listed test,
    # once. In test order, so the reasons read the same on every awk, over the tests either names
    # that the declared count covers.
    for (key in listed) declWalk[key] = 1
    for (key in runsDecl) declWalk[key] = 1
    walkN = ascending(declWalk, walkOrder)
    for (walkI = 1; walkI <= walkN; walkI++) {
        n = walkOrder[walkI]
        if (n < 1 || n > expTests) continue
        if ((n in listed) && !(n in needsDecl)) why("card-dependent test #" n " names no NEEDS_* token, so a NOT RUN of it could not be judged")
        if ((n in runsDecl) && !(n in listed)) why("a run is declared for test #" n ", which is not card-dependent")
        if ((n in runsDecl) && runsDecl[n] > 1) why("the run of test #" n " is declared " runsDecl[n] " times")
    }
    # Each listed test that ran is held to its declared run; each NOT RUN is judged by what it
    # stands for (see the rules above).
    unjudged = 0; unjudgedList = ""
    for (key in seenHeader) runWalk[key] = 1
    for (key in late) runWalk[key] = 1
    for (key in notRun) runWalk[key] = 1
    for (key in listed) runWalk[key] = 1
    walkN = ascending(runWalk, walkOrder)
    for (walkI = 1; walkI <= walkN; walkI++) {
        n = walkOrder[walkI]
        if (n < 1 || n > maxHeader) continue
        if (n in late && !(n in listed)) why("test #" n " changed its check count after its checks began and is not card-dependent")
        if ((n in listed) && (n in seenHeader) && !(n in notRun)) {
            if (!(n in runsDecl)) why("card-dependent test #" n " ran, and no \"runs\" line declares its run (declareListedChecks())")
            else if (listedChecks[n] + 0 < rMin[n] || listedChecks[n] + 0 > rMax[n] || listedAsserts[n] + 0 != rAsserts[n] || listedBare[n] + 0 != rBare[n]) why("card-dependent test #" n " ran " listedChecks[n] + 0 " sub-check(s), " listedAsserts[n] + 0 " assertion(s) and " listedBare[n] + 0 " bare score(s); its declared run is " rMin[n] ".." rMax[n] ", " rAsserts[n] " and " rBare[n])
        }
        if (!(n in notRun) || !(n in listed)) continue
        tok = (n in carried) ? carried[n] : ""
        if (!(n in needsDecl)) continue
        if (tok == "" || !inList(tok, needsDecl[n])) { why("test #" n " is NOT RUN for " (tok == "" ? "nothing named" : tok) ", and its declaration names " needsDecl[n]); continue }
        if (tok in cardHas) { why("test #" n " is NOT RUN for " tok ", which the card is known to have"); continue }
        if (isCardToken(tok)) {
            if (!cardNamed) why("test #" n " is NOT RUN for " tok ", a capability of the card, and the transcript states no card line (\"* CARD: name=\", noteCard())")
            else if (!(tok in cardLacks)) { unjudged++; unjudgedList = unjudgedList " " n }
        } else if (tok == "build") {
            if (!(n in buildSym)) why("test #" n " is NOT RUN for build and names no build symbol: no \"* PREMISE: test #" n " build=\" line before it")
            else if (definesRecorded + 0 != 1) why("test #" n " is NOT RUN for build symbol " buildSym[n] ", and the log records no -D set to judge it by (run_test.sh BUILD defines=)")
            else if (buildSym[n] in defSet) why("test #" n " is NOT RUN for build symbol " buildSym[n] ", which the build defines")
        } else if (tok == "held-cog") {
            if (!(n in heldSym)) why("test #" n " is NOT RUN for held-cog and names no holding symbol: no \"* PREMISE: test #" n " held-cog=\" line before it")
            else if (!isHoldingSymbol(heldSym[n])) why("test #" n " is NOT RUN for held-cog symbol " heldSym[n] ", under which the framework holds no cog (it holds one under RT_WATCH or RT_MEM_WATCH)")
            else if (definesRecorded + 0 != 1) why("test #" n " is NOT RUN for held-cog symbol " heldSym[n] ", and the log records no -D set to judge it by (run_test.sh BUILD defines=)")
            else if (!(heldSym[n] in defSet)) why("test #" n " is NOT RUN for held-cog symbol " heldSym[n] ", which the build does not define")
        } else if (isPremiseToken(tok)) {
            if ((n, tok) in premTok) { unjudged++; unjudgedList = unjudgedList " " n }
            else if (n in premToks) why("test #" n " is NOT RUN for " tok ", and its premise lines before it are for " premToks[n] " only (\"* PREMISE: test #" n " " tok ":<name>=<value>\")")
            else if (n in premUntokened) why("test #" n " is NOT RUN for " tok ", and its premise line before it names no token (\"* PREMISE: test #" n " " tok ":<name>=<value>\")")
            else why("test #" n " is NOT RUN for " tok " with no premise line before it (\"* PREMISE: test #" n " " tok ":<name>=<value>\")")
        } else { unjudged++; unjudgedList = unjudgedList " " n }
    }
    for (t in cardHas) if (t in cardLacks) conflict = conflict " " t
    if (conflict != "") why("the card line says the card both has and lacks:" conflict)
    if (unattached > 0) why("a NOT RUN line before any test")
    if (met == 0 && mism == 0) why("no EXPECT MET or EXPECT MISMATCH line: the transcript was cut or the framework did not judge")
    if (met > 0 && mism > 0) why("the suite printed both EXPECT MET and EXPECT MISMATCH")
    balance()
    print (reasons == "" ? "declared" : "declared-fail"); print reasons; print "unjudged " unjudged unjudgedList
}
'

# rv_expect_text <clean log text> [<log>] -- reads the declaration from _clean_log output (above).
# The log, when given, is where the build record is read from (rv_build_record): without it no -D
# set is recorded, and a NOT RUN for a build symbol fails.
rv_expect_text() {
    local out first rest unj undecl
    RV_EXP_STATE="none"
    RV_EXP_WHY=""
    RV_EXP_FAIL=0
    RV_EXP_UNJUDGED=0
    RV_EXP_UNJUDGED_TESTS=""
    rv_build_record "${2:-}"
    undecl="$RV_UNDECLARED_FAILS"
    [[ "$RV_BINARY_IS_PROBE" == 1 ]] && undecl=0      # an apparatus probe's binary: declaring nothing is a note
    out=$(printf '%s\n' "$1" | LC_ALL=C awk -v undeclFails="$undecl" -v definesRecorded="$RV_BUILD_DEFINES_RECORDED" -v defines="$RV_BUILD_DEFINES" "$RV_EXPECT_AWK" 2>/dev/null) || out=""
    first="${out%%$'\n'*}"
    case "$first" in
        declared)        RV_EXP_STATE="declared" ;;
        declared-fail)   RV_EXP_STATE="declared"; RV_EXP_FAIL=1 ;;
        undeclared)      RV_EXP_STATE="undeclared" ;;
        undeclared-fail) RV_EXP_STATE="undeclared"; RV_EXP_FAIL=1 ;;
        *)               RV_EXP_STATE="none" ;;
    esac
    if [[ "$out" == *$'\n'* ]]; then
        rest="${out#*$'\n'}"
        RV_EXP_WHY="${rest%%$'\n'*}"
        if [[ "$rest" == *$'\n'* ]]; then
            unj="${rest#*$'\n'}"
            unj="${unj#unjudged }"
            RV_EXP_UNJUDGED="${unj%% *}"
            [[ "$RV_EXP_UNJUDGED" =~ ^[0-9]+$ ]] || RV_EXP_UNJUDGED=0
            [[ "$unj" == *" "* ]] && RV_EXP_UNJUDGED_TESTS="$(_rv_words "${unj#* }")"
        fi
    fi
    return 0
}

# rv_expect <log> -- rv_expect_text on a log file; a log that cannot be read has none.
rv_expect() {
    RV_EXP_STATE="none"; RV_EXP_WHY=""; RV_EXP_FAIL=0; RV_EXP_UNJUDGED=0; RV_EXP_UNJUDGED_TESTS=""
    [[ -n "$1" && -r "$1" ]] || return 0
    _rv_clean "$1"
    rv_expect_text "$RV_CLEAN_TEXT" "$1"
}

# rv_unjudged_phrase -- prints the words both runners use for the NOT RUN tests rv_expect_text
# accepted unjudged, e.g. "2 NOT RUN accepted unjudged (test #7, 9)", or nothing when there are none.
rv_unjudged_phrase() {
    [[ "${RV_EXP_UNJUDGED:-0}" -gt 0 ]] || return 0
    if [[ -n "$RV_EXP_UNJUDGED_TESTS" ]]; then
        printf '%s NOT RUN accepted unjudged (test #%s)' "$RV_EXP_UNJUDGED" "${RV_EXP_UNJUDGED_TESTS// /, }"
    else
        printf '%s NOT RUN accepted unjudged' "$RV_EXP_UNJUDGED"
    fi
}

# ---------------------------------------------------------------------------------------
# THE CLOCK (run_test.sh, run_regression.sh)
# ---------------------------------------------------------------------------------------
# A build picks its clock with -D SD_TEST_CLK_<MHz> (run_regression.sh --clock passes it); a suite
# given no symbol is 320 MHz. The framework compares the clock the program runs at with RT_CLKFREQ,
# at the start and again at the end, but both come from the same -D symbols, so a binary built
# without the symbol the runner meant to pass runs at 320 MHz and reads green to itself. Only the
# runner knows what it asked for, so run_test.sh records it in the log after the run, beside the
# binary's md5, with the whole -D set the binary was built with:
#     [SYSTEM] run_test.sh BUILD clock_hz=<Hz> defines=<symbol>,<symbol>,...
# (rv_requested_clock_hz gives the Hz, rv_record_build_clock appends the line). With a clock symbol,
# the Hz is the one the symbol names. With none, the runner asked for nothing, and the Hz is the
# clock the compiler built the program for, read from its listing (rv_listing_clock_hz): the
# identify builds at 300 MHz, the formatter at 270 MHz, a suite at 320 MHz. A suite whose own chain
# defaulted to another clock would be recorded at that clock and pass here, because RT_CLKFREQ
# follows the same chain; that its default is 320 MHz is held by the chain in each suite's CON, not
# by this record.
# THE BUILD LINE IS READ FROM THE LOG ITSELF, anchored at the start of a line, and the last one
# counts (rv_build_record): run_test.sh appends it with no timestamp after everything the program
# printed, so a program that prints the same words prints them behind a timestamp and a cog's
# prefix, and before the real one.
# The transcript carries the clock the program read, every time it read it:
#     * CLOCK: clkfreq=<Hz> RT_CLKFREQ=<Hz> ...          the first line of the run
#     * SUITE STACK: t=<s> ... clkfreq=<Hz> ...           each 5 s tick
#     * CLOCK CHANGE: t=<s> clkfreq=<Hz>                  the observer's poll read a new clkfreq
#     * CLOCK END: clkfreq=<Hz> RT_CLKFREQ=<Hz>           just before the totals
# and the host holds each of them, numbers ungrouped:
#   with the clock recorded   every clkfreq= and every RT_CLKFREQ= equals it, and a transcript that
#                             carries the framework's totals or a declaration carries a CLOCK line
#   with no clock recorded    every clkfreq= equals the RT_CLKFREQ= of the CLOCK line, when there is
#                             one; and a log that names the binary run_test.sh downloaded (its
#                             "BINARY md5=" line) and carries no BUILD line fails, clock not recorded:
#                             with no record the framework would be compared with itself
#   a whole totals line       needs a CLOCK END line before it, whatever was recorded
# A suite that changes the clock on purpose declares the one other clock it sets, from go()
# (isp_rt_utilities declareClockChange()), and the observer's cog prints
#     * CLOCK CHANGE DECLARED: other_hz=<Hz> build_hz=<Hz>
# A tick line or a CLOCK CHANGE line printed after that line may read the declared clock instead;
# the CLOCK and CLOCK END lines may not, and no reading may be a third clock. The declaration is
# read from cog 0's lines only, and only once: a second one fails, and so does one that declares
# the clock the build asked for, or a clock below 1 Hz. With no declaration every reading is held to the build's clock,
# so an undeclared change seen on any tick or CLOCK CHANGE line fails. (A declared change the
# observer never read fails on the framework's own "*  CLOCK MISMATCH" line.)
# A transcript with no framework lines and no clock recorded (a diagnostic) is not judged. The two
# line rules (CLOCK END, clock not recorded) are off while RV_CLOCK_LINES_REQUIRED is 0, which only
# check_runner_verdicts.sh sets, for a fixture transcript recorded before those lines existed.
#
# Sets RV_CLK_FAIL (1 when a rule broke), RV_CLK_WHY (the broken rules, '; ' separated) and
# RV_CLK_REQUESTED (the Hz the log records, or "").
RV_CLOCK_LINES_REQUIRED=1
RV_CLOCK_AWK='
function ungroup(s) { gsub(/_/, "", s); return s }
function why(msg) { reasons = reasons (reasons == "" ? "" : "; ") msg }
function grab(line, key,   s) {
    if (!match(line, key "[0-9_]+")) return ""
    s = substr(line, RSTART + length(key), RLENGTH - length(key))
    return ungroup(s) + 0
}
BEGIN { wh = "^" ENVIRON["P_WH"] }
{
    line = $0
    if (index(line, "Tests - Pass:") > 0 || line ~ /^Cog[0-7] +\* EXPECT: tests=/) framework = 1
    if (line ~ wh) whole = 1
    if (line ~ /^Cog[0-7] +\* CLOCK: clkfreq=/ || line ~ /^Cog[0-7] +\* CLOCK END: clkfreq=/) {
        if (line ~ /\* CLOCK: /) clockLines++
        else clockEndLines++
        f = grab(line, "clkfreq=")
        r = grab(line, "RT_CLKFREQ=")
        if (f != "") { nSample++; sample[nSample] = f; where[nSample] = (line ~ /CLOCK END/ ? "the CLOCK END line" : "the CLOCK line"); mayOther[nSample] = 0 }
        if (r != "") { nBuilt++; built[nBuilt] = r }
    } else if (line ~ /^Cog0 +\* CLOCK CHANGE DECLARED: other_hz=/) {
        decls++
        d = grab(line, "other_hz=")
        if (decls == 1 && d != "") declHz = d
    } else if (line ~ /^Cog[0-7] +\* CLOCK CHANGE: t=/ && index(line, " clkfreq=") > 0) {
        f = grab(line, " clkfreq=")
        if (f != "") { nSample++; sample[nSample] = f; where[nSample] = "a CLOCK CHANGE line"; mayOther[nSample] = (decls > 0) }
    } else if (line ~ /^Cog[0-7] +\* SUITE STACK: t=/ && index(line, " clkfreq=") > 0) {
        f = grab(line, " clkfreq=")
        if (f != "") { nSample++; sample[nSample] = f; where[nSample] = "a tick line"; mayOther[nSample] = (decls > 0) }
    }
}
END {
    if (linesRequired + 0 == 1) {
        if (binaryRecorded + 0 == 1 && requested == "") why("clock not recorded: the log names the binary run_test.sh downloaded (BINARY md5=) and carries no \"[SYSTEM] run_test.sh BUILD clock_hz=\" line, so nothing says which clock the build asked for")
        if (whole && clockEndLines == 0) why("the totals line is whole and the transcript prints no \"* CLOCK END:\" line")
    }
    want = requested
    if (want == "") {
        if (nBuilt == 0) { print (reasons == "" ? "ok" : "fail"); print reasons; exit }
        want = built[1]
    } else {
        want = want + 0
        for (i = 1; i <= nBuilt; i++) if (built[i] != want) { why("the program was built for RT_CLKFREQ=" built[i] " and the runner asked for " want " Hz"); break }
        if (framework && clockLines == 0) why("the runner asked for " want " Hz and the transcript prints no \"* CLOCK:\" line")
    }
    if (decls > 1) why("the clock change is declared " decls " times")
    if (decls == 1 && declHz == want) why("the suite declares a change to " want " Hz, the clock it was built for")
    if (decls == 1 && declHz != "" && declHz < 1) why("the suite declares a change to " declHz " Hz, which is no clock")
    other = (decls == 1 && declHz != "" && declHz >= 1 && declHz != want) ? declHz : ""
    bad = 0
    for (i = 1; i <= nSample; i++) {
        if (sample[i] == want) continue
        if (other != "" && mayOther[i] && sample[i] == other) continue
        bad++; if (bad == 1) first = "clkfreq=" sample[i] " on " where[i]
    }
    if (bad > 0) why(bad " clock reading(s) differ from " want " Hz" (other != "" ? " and from the declared " other " Hz" : "") ", the first " first)
    print (reasons == "" ? "ok" : "fail"); print reasons
}
'

# rv_clock_text <clean log text> [<log>] -- the clock rules above, on _clean_log output. The BUILD
# and BINARY lines run_test.sh appends are read from the log itself (rv_build_record), never from
# the cleaned text, where they are glued to whatever line came before them.
rv_clock_text() {
    local out first
    RV_CLK_FAIL=0
    RV_CLK_WHY=""
    RV_CLK_REQUESTED=""
    rv_build_record "${2:-}"
    RV_CLK_REQUESTED="$RV_BUILD_CLOCK_HZ"
    out=$(printf '%s\n' "$1" | P_WH="$RV_TOTALS_WHOLE_PATTERN" LC_ALL=C awk -v requested="$RV_CLK_REQUESTED" -v binaryRecorded="$RV_BINARY_RECORDED" -v linesRequired="$RV_CLOCK_LINES_REQUIRED" "$RV_CLOCK_AWK" 2>/dev/null) || out=""
    first="${out%%$'\n'*}"
    if [[ "$first" == "fail" ]]; then
        RV_CLK_FAIL=1
        RV_CLK_WHY="${out#*$'\n'}"
    elif [[ "$first" != "ok" ]]; then
        RV_CLK_FAIL=1
        RV_CLK_WHY="the clock reader returned nothing"
    fi
    return 0
}

# rv_requested_clock_hz <words> [<listing>] -- prints the clock, in Hz, the BUILD line records: the
# one a clock symbol asked for, or with none, the one the build's listing says it was built for.
# - With one SD_TEST_CLK_<MHz> among the -D words, it is the MHz that symbol names. A symbol of a
#   clock the framework's chain does not hold (SD_TEST_CLK_280) still prints the clock it names: such
#   a build runs at 320 MHz, and the clock rules then fail the run instead of passing it at the wrong
#   clock. A program given a symbol it ignores is recorded at the symbol's clock too, so a framework
#   program fails the same way; a utility, which prints no framework clock lines, is not judged.
# - Two clock symbols print nothing, as the framework refuses to compile them.
# - With no clock symbol and a <listing>, it is the clock in the compiler's listing of the build
#   (rv_listing_clock_hz), which is what the program was built for. A listing that is missing or
#   names no clock prints nothing, and the clock rules then fail the run as clock not recorded,
#   rather than record a clock nobody read.
# - With no clock symbol and no <listing> argument, it is 320000000, a suite's clock with no symbol.
rv_requested_clock_hz() {
    local w mhz="" n=0
    for w in $1; do
        case "$w" in
            SD_TEST_CLK_[0-9]*) mhz="${w#SD_TEST_CLK_}"; n=$((n + 1)) ;;
        esac
    done
    [[ $n -gt 1 ]] && return 0
    if [[ ! "$mhz" =~ ^[0-9]+$ ]]; then
        if [[ $# -ge 2 ]]; then
            rv_listing_clock_hz "$2"
            return 0
        fi
        mhz=320
    fi
    printf '%s' "$((mhz * 1000000))"
}

# rv_listing_clock_hz <listing> -- prints the Hz of the clock a pnut-ts listing (pnut-ts -l writes
# <name>.lst beside the source) says the program was built for, from its one line
#     CLKFREQ: 300_000_000
# with the digit groups' underscores dropped. The compiler pads the value to a fixed width, so a
# clock under 100 MHz reads "CLKFREQ:  20_000_000", with two spaces. The compiler has resolved every
# #ifdef, #define and expression by then, so this is the build's clock, however the source chose it.
# Prints nothing for a listing that cannot be read, that holds no such line, or that holds more than
# one.
rv_listing_clock_hz() {
    [[ -r "$1" ]] || return 0
    LC_ALL=C awk '
    {
        line = $0
        sub(/\r$/, "", line)
        if (line ~ /^CLKFREQ:[ \t]+[0-9][0-9_]*[ \t]*$/) {
            v = line
            sub(/^CLKFREQ:[ \t]+/, "", v)
            sub(/[ \t]+$/, "", v)
            gsub(/_/, "", v)
            n++
        }
    }
    END { if (n == 1 && v ~ /^[0-9]+$/) printf "%s", v }' "$1" 2>/dev/null
    return 0
}

# rv_define_symbols <define words> -- prints every symbol the words pass with -D, in their order, comma
# separated (nothing for none). A word after -D that is not a symbol is left out. It is the defines=
# of the BUILD line below, and run_test.sh --build-only prints it for a seal's manifest row.
rv_define_symbols() {
    local w prev="" defs=""
    for w in ${1:-}; do
        if [[ "$prev" == "-D" && "$w" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
            defs="${defs}${defs:+,}$w"
        fi
        prev="$w"
    done
    printf '%s' "$defs"
}

# rv_record_build_clock <log> <Hz> [<define words>] -- appends the clock the run was built for, and
# every symbol the define words pass with -D (rv_define_symbols), to its log, where rv_build_record
# reads them:
#     [SYSTEM] run_test.sh BUILD clock_hz=<Hz> defines=<symbol>,<symbol>,...
# (defines= is empty for a build given no -D).
# Nothing is written for an empty Hz, and the clock rules then fail the run as clock not recorded.
rv_record_build_clock() {
    if [[ -n "$1" && -f "$1" && "$2" =~ ^[0-9]+$ ]]; then
        echo "[SYSTEM] run_test.sh BUILD clock_hz=$2 defines=$(rv_define_symbols "${3:-}")" >> "$1"
    fi
    return 0
}

# rv_binary_is_probe <file> <src> -- true when a BINARY line names an apparatus probe's binary: the
# source is a file RT_apparatus_<name>.spin2 directly in src/regression-tests/apparatus/ (the path
# run_test.sh writes, relative to the project root) and the binary is that source's own
# RT_apparatus_<name>.bin. A probe's name built from anywhere else, or a suite built from inside the
# apparatus directory (the mount suite's arms name ../SD_RT_mount_tests.spin2, so their src= is the
# suite's), is not a probe. The answer is read from the run's own record of what it downloaded and
# from nothing else: no environment variable or caller's flag can make a binary a probe.
rv_binary_is_probe() {
    local base re_name='^RT_apparatus_[A-Za-z0-9_]+\.spin2$'
    case "$2" in
        src/regression-tests/apparatus/RT_apparatus_*.spin2) ;;
        *) return 1 ;;
    esac
    base="${2#src/regression-tests/apparatus/}"
    case "$base" in
        */*) return 1 ;;
    esac
    [[ "$base" =~ $re_name ]] || return 1
    [[ "$1" == "${base%.spin2}.bin" ]] || return 1
    return 0
}

# rv_build_record <log or ""> -- reads what run_test.sh recorded about the build from the log itself:
# the last line that begins "[SYSTEM] run_test.sh BUILD " (no timestamp: run_test.sh appends it after
# the run, so a program cannot print one that stands at the start of a line after it), and whether a
# line begins "[SYSTEM] run_test.sh BINARY md5=". Sets RV_BUILD_RECORDED (1 = a BUILD line),
# RV_BUILD_CLOCK_HZ (its clock_hz=, or ""), RV_BUILD_DEFINES_RECORDED (1 = it carries defines=),
# RV_BUILD_DEFINES (those symbols, space separated), RV_BINARY_RECORDED (1 = a BINARY line),
# RV_BINARY_FILE and RV_BINARY_SRC (the last BINARY line's file= and src=, or "") and
# RV_BINARY_IS_PROBE (rv_binary_is_probe of those two).
rv_build_record() {
    local line bline re_hz=' clock_hz=([0-9]+)( |$)' re_def=' defines=([A-Za-z0-9_,]*)( |$)'
    local re_file=' file=([^ ]+)( |$)' re_src=' src=([^ ]+)( |$)'
    RV_BUILD_RECORDED=0
    RV_BUILD_CLOCK_HZ=""
    RV_BUILD_DEFINES_RECORDED=0
    RV_BUILD_DEFINES=""
    RV_BINARY_RECORDED=0
    RV_BINARY_FILE=""
    RV_BINARY_SRC=""
    RV_BINARY_IS_PROBE=0
    [[ -n "$1" && -r "$1" ]] || return 0
    bline="$(LC_ALL=C grep -a '^\[SYSTEM\] run_test\.sh BINARY md5=' "$1" 2>/dev/null | tail -1)"
    bline="${bline%$'\r'}"
    if [[ -n "$bline" ]]; then
        RV_BINARY_RECORDED=1
        [[ "$bline" =~ $re_file ]] && RV_BINARY_FILE="${BASH_REMATCH[1]}"
        [[ "$bline" =~ $re_src ]] && RV_BINARY_SRC="${BASH_REMATCH[1]}"
        rv_binary_is_probe "$RV_BINARY_FILE" "$RV_BINARY_SRC" && RV_BINARY_IS_PROBE=1
    fi
    line="$(LC_ALL=C grep -a '^\[SYSTEM\] run_test\.sh BUILD ' "$1" 2>/dev/null | tail -1)"
    line="${line%$'\r'}"
    [[ -n "$line" ]] || return 0
    RV_BUILD_RECORDED=1
    line=" ${line#\[SYSTEM\] run_test.sh BUILD }"
    if [[ "$line" =~ $re_hz ]]; then
        RV_BUILD_CLOCK_HZ="${BASH_REMATCH[1]}"
    fi
    if [[ "$line" =~ $re_def ]]; then
        RV_BUILD_DEFINES_RECORDED=1
        RV_BUILD_DEFINES="${BASH_REMATCH[1]//,/ }"
    fi
    return 0
}

# ---------------------------------------------------------------------------------------
# NOT RUN TESTS (run_test.sh, run_regression.sh, run_apparatus.sh)
# ---------------------------------------------------------------------------------------
# A test the framework marked NOT RUN (isp_rt_utilities recordNotRunFor()) could not run because
# the card under test lacks a capability it needs. It is neither a pass nor a failure, and the
# count of them changes no exit code or row state -- but it is never silent: run_test.sh prints
# the count and the tests, the sweep's row carries "<n> not run", and the sweep's verdict lists
# every one by suite. Whether each NOT RUN was allowed is the declaration's question (THE
# SUITE'S DECLARATION above): off the card-dependent list, carrying a token other than its
# entry's, or for a token the card is known to have, it fails the run there.
# ShowTestEndCounts() prints one line for them before the totals:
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
    _rv_clean "$1"
    rv_not_run_text "$RV_CLEAN_TEXT"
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
#   S silence-stop  the silence watchdog stopped the run: the log had grown by no byte for the
#                   whole silence budget, so the run was not going to finish. run_test.sh writes
#                   the stop into the log (rv_record_silence); the kind carries the observer's
#                   tick state, which says whether the debug channel died (ticks stopped) or
#                   never spoke at all (a blind run: ticks none, as when the debug output is cut
#                   off by the debug-data cap). C, when its evidence is in the log, outranks it.
#   E suite-cog-dead  the observer found the suite cog gone without its done flag and printed
#                   "* SUITE COG: STOPPED after <ms> ms -- the suite cog is no longer running ...".
#                   Read from the cleaned text on a complete run as well as a cut one, so a dead
#                   suite cog is never mistaken for a slow driver call. An observer-named C or D
#                   outranks it.
#   ?               a timeout with no observer ticks at all, a stop with no record in the log,
#                   or a log that cannot be read.
# The observer names C itself and ends the run (see isp_rt_utilities reportHangSignature()),
# and in a memory-watch build the suite cog names D; when such a line is present it is the
# verdict, and this classifier does not second-guess it. The observer's "SUITE STALL" line is
# only a note (a long legitimate driver call looks the same), so B is decided here.
#
# The tick period is isp_rt_utilities PROGRESS_MS (5 s); ticks are "running" when the last
# one is within two periods, plus slack, of the timeout. Plain awk, bash 3.2 and BSD awk
# clean: string matching by index(), no regex escapes that differ by awk.
RV_TICK_STALE_SECS=12

# The classifier below reads positions in a timestamped line, so it cannot take the cleaned text
# (which has no timestamps). It takes the raw lines with each continuation joined to its line
# first: a timestamped line that does not begin a cog's message, a [SYSTEM] line, a blank or the
# loader's ".Cog" is the rest of a cog line the capture split, and is appended to it. The joined
# line keeps its own timestamp. Lines with no timestamp (the banner, the footer, the lines
# run_test.sh appends) pass through unchanged.
RV_JOIN_AWK='
function flush() { if (have) print held; have = 0 }
{
    line = $0
    if (match(line, /^\[[-0-9T:.]+\] /)) {
        body = substr(line, RLENGTH + 1)
        if (have && held ~ /^\[[-0-9T:.]+\] Cog[0-7]/ && body !~ /^(\.?Cog[0-7]|\[SYSTEM\]|$)/) {
            held = held body
            next
        }
        flush()
        held = line; have = 1
        next
    }
    flush()
    print line
}
END { flush() }
'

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
BEGIN { lastTickTs = -1; lastSuiteTs = -1; timeoutTs = -1; lastCogTs = -1; rawAfter = 0 }
{
    ts = secs($0)
    cog = ""
    if (ts >= 0 && substr($0, 26, 4) == " Cog" && substr($0, 30, 1) ~ /[0-7]/) cog = substr($0, 30, 1)
    if (cog != "") lastCogTs = ts
    # run_test.sh writes this line itself, with no timestamp, when the silence watchdog stopped
    # the run: "[SYSTEM] run_test.sh SILENCE STOP: silent=<n>s limit=<n>s".
    if (ts < 0 && index($0, "[SYSTEM] run_test.sh SILENCE STOP: ") == 1) {
        silenceStop = 1
        if (match($0, /silent=[0-9]+s/)) silentSecs = substr($0, RSTART + 7, RLENGTH - 8)
        if (match($0, /limit=[0-9]+s/)) limitSecs = substr($0, RSTART + 6, RLENGTH - 7)
    }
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
    if (!timedOut && !silenceStop) exit
    # A silence stop has no timestamp of its own: it came silentSecs after the last cog line.
    if (!timedOut && silenceStop && lastCogTs >= 0) timeoutTs = lastCogTs + silentSecs
    tickSilent = since(timeoutTs, lastTickTs)
    if (ticks == 0) tickState = "none"
    else if (tickSilent >= 0 && tickSilent <= stale) tickState = "running"
    else tickState = "stopped"
    common = "last_tick=" (ticks ? "t" lastTickT "s@" lastTickWall : "none") " ticks_silent=" tickSilent "s suite_silent=" since(timeoutTs, lastSuiteTs) "s raw_bytes=" rawAfter " last_test=\"" (lastTest != "" ? lastTest : "none") "\"" (garbled ? " garbled_header=yes" : "") " worker=\"" lastWorker "\""
    if (wipedByTicks || guardZero) print "C worker-wiped evidence=" (wipedByTicks ? "ticks" : "guard-zero-end-mark") " ticks=" tickState " " common
    else if (silenceStop) print "S silence-stop silent=" silentSecs "s limit=" limitSecs "s ticks=" tickState " " common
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
    local log="$1" pnut_exit="$2" hang="" clean obs_line dead_re dead_line last_test
    RV_HANG_SIG=""
    RV_HANG_SRC=""
    if [[ -n "$log" && -r "$log" ]]; then
        hang=$(LC_ALL=C awk "$RV_JOIN_AWK" "$log" 2>/dev/null | LC_ALL=C awk -v stale="$RV_TICK_STALE_SECS" "$RV_HANG_AWK" 2>/dev/null) || hang=""
        # E suite-cog-dead: the observer found the suite cog gone without its done flag and said so
        # (a line the framework prints on a complete run as well as a cut one), so this is read from
        # the cleaned text and does not wait for a timeout. A line the program named itself (C, D)
        # outranks it.
        # A signature the program printed itself is read from the cleaned text too, so a line the
        # capture split mid-word is still the observer's verdict.
        # The greps run only when the text holds the words they look for (a substring test on the
        # cached text costs nothing against a pipe through grep).
        _rv_clean "$log"
        clean="$RV_CLEAN_TEXT"
        if [[ "$clean" == *"* HANG SIGNATURE: "* ]]; then
            obs_line="$(printf '%s\n' "$clean" | LC_ALL=C grep -aE -- '^Cog[0-7] +\* HANG SIGNATURE: ' | tail -1 | LC_ALL=C sed -e 's/^Cog[0-7] *\* HANG SIGNATURE: //' -e 's/\[SYSTEM\].*//' -e 's/=== Headless.*//')"
            [[ -n "$obs_line" ]] && hang="OBSERVER $obs_line"
        fi
        if [[ "$hang" != "OBSERVER "* && "$clean" == *"SUITE COG: STOPPED after"* ]]; then
            dead_re='\* SUITE COG: STOPPED after ([0-9_]+) ms -- the suite cog is no longer running'
            dead_line="$(printf '%s\n' "$clean" | LC_ALL=C grep -aE -- "^Cog[0-7] +${dead_re}" | tail -1)"
            if [[ "$dead_line" =~ $dead_re ]]; then
                last_test="$(printf '%s\n' "$clean" | LC_ALL=C grep -aE -- "$RV_TEST_START_PATTERN" | tail -1 | sed -E 's/^Cog[0-7] +\* Test (#[0-9_]+): /\1 /; s/"//g' | cut -c1-70)"
                hang="E suite-cog-dead after=$(_ungroup "${BASH_REMATCH[1]}")ms last_test=\"${last_test:-none}\""
            fi
        fi
        case "$hang" in
            "OBSERVER "*) RV_HANG_SIG="${hang#OBSERVER }"; RV_HANG_SRC="$RV_HANG_SRC_PROGRAM" ;;
            "")           ;;
            *)            RV_HANG_SIG="$hang"; RV_HANG_SRC="$RV_HANG_SRC_RUNNER" ;;
        esac
    fi
    # A stop the classifier could not place is still a hang, and says so rather than nothing, and
    # says which: a log it could not read, or a readable log that records neither a timeout nor
    # a silence stop.
    if [[ -z "$RV_HANG_SIG" && "$pnut_exit" -eq 124 ]]; then
        if [[ -n "$log" && -r "$log" ]]; then
            RV_HANG_SIG="? unclassified no-stop-record"
        else
            RV_HANG_SIG="? unclassified log-unreadable"
        fi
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

# rv_record_silence <log> <silent seconds> <limit seconds>
# Appends the silence watchdog's stop to the log, before the hang is classified, because the
# watchdog stops pnut-term-ts and the terminal then writes no timeout record of its own.
rv_record_silence() {
    if [[ -n "$1" && -f "$1" ]]; then
        echo "[SYSTEM] run_test.sh SILENCE STOP: silent=${2}s limit=${3}s" >> "$1"
    fi
    return 0
}

# rv_silence_decide <flag text> <terminal exit> <log>
# Decides whether a run was a silence stop. <flag text> is the content of the flag file the monitor
# writes when it stops the terminal (empty when it did not), <terminal exit> the terminal's own status,
# <log> the run's copied log (read, and appended to when the flag is withdrawn).
#
# The flag alone decides. Only the monitor writes it, when it decides to stop the run, so the
# terminal's status is not consulted: pnut-term-ts v1.1.2 shuts down cleanly after the watchdog's
# SIGTERM and exits 0, and a killed terminal exits 143 or 137.
#
# One exception, on the terminal's own word: the monitor decides from a log size read a moment
# earlier, so it can write its flag as a run reaches its end, or while a finished run's terminal is
# slow to exit (the log does not grow after the end either). When the log carries the terminal's own
# detection line (pnut-term-ts v1.1.2: [SYSTEM] End marker "END_SESSION" detected - initiating
# shutdown) the run reached its end, the flag is withdrawn, the terminal's status stands, and
# "[SYSTEM] run_test.sh SILENCE FLAG WITHDRAWN: <why>" is appended to the log. A bare END_SESSION in
# the log is not enough: the terminal's banner names it before the program has run.
#
# Sets RV_SILENCE_STOPPED (true | false), RV_SILENCE_SILENT and RV_SILENCE_LIMIT (seconds, from the
# flag; empty when not stopped or unparsed), RV_SILENCE_EXIT (124 for a stop, else the terminal's
# status) and RV_SILENCE_WITHDRAWN (true | false).
#
# The line is matched in the raw log, where it begins a line (after the terminal's timestamp): the
# cleaned text joins a [SYSTEM] line onto the cog line before it, and a program that printed the
# phrase would carry its cog prefix first, so it cannot withdraw a stop. The withdrawal stands only
# when its line was appended; a log that cannot be appended to leaves the run a silence stop.
RV_TERMINAL_END_DETECTED_RE='^(\[[-0-9T:.]+\] )?\[SYSTEM\] End marker "END_SESSION" detected - initiating shutdown'
rv_silence_decide() {
    local flag="$1" raw="$2" log="$3" re='silence ([0-9]+)s limit ([0-9]+)s'
    RV_SILENCE_STOPPED=false
    RV_SILENCE_SILENT=""
    RV_SILENCE_LIMIT=""
    RV_SILENCE_EXIT="$raw"
    RV_SILENCE_WITHDRAWN=false
    [[ -n "$flag" ]] || return 0
    if [[ -n "$log" && -r "$log" ]] && LC_ALL=C grep -aqE -- "$RV_TERMINAL_END_DETECTED_RE" "$log" 2>/dev/null; then
        if echo "[SYSTEM] run_test.sh SILENCE FLAG WITHDRAWN: the log carries the terminal's own end-marker detection, so the run had finished (terminal exit ${raw})" 2>/dev/null >> "$log"; then
            RV_SILENCE_WITHDRAWN=true
            return 0
        fi
    fi
    RV_SILENCE_STOPPED=true
    RV_SILENCE_EXIT=124
    if [[ "$flag" =~ $re ]]; then
        RV_SILENCE_SILENT="${BASH_REMATCH[1]}"
        RV_SILENCE_LIMIT="${BASH_REMATCH[2]}"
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
# rv_completion <log> -- sets RV_RAN_TO_COMPLETION, RV_TOTALS_SEEN (a WHOLE totals line; true |
# false), RV_LOG_PRESENT (a log file for this run exists), RV_DOWNLOADED (the terminal reports
# the download complete; true | false) and RV_REFUSED (the log is run_test.sh's record of a sealed
# download it refused; rv_rt_exit then gives exit 6). Read from the cleaned text, with the banner
# line removed first, so a split END_SESSION still counts.
rv_completion() {
    local log="$1" flags f_download f_end f_whole
    RV_RAN_TO_COMPLETION=false
    RV_TOTALS_SEEN=false
    RV_LOG_PRESENT=false
    RV_DOWNLOADED=false
    RV_REFUSED=false
    if [[ -n "$log" && -f "$log" ]]; then
        RV_LOG_PRESENT=true
        # The log run_test.sh writes when the seal refuses a download (exit 6): its own REFUSED line opens a line of the
        # file, where no terminal transcript line can (those carry a timestamp first).
        LC_ALL=C grep -aq '^\[SYSTEM\] run_test\.sh REFUSED: ' "$log" 2>/dev/null && RV_REFUSED=true
        _rv_clean "$log"
        # One pass: the download line, END_SESSION once the banner's own naming of it ("End Markers:
        # "END_SESSION", "DEBUG_END_SESSION"") is taken out of the line, and a whole totals line,
        # which begins a cog's message as rv_scan_markers() and the clock reader read it.
        flags="$(printf '%s\n' "$RV_CLEAN_TEXT" | P_WH="$RV_TOTALS_WHOLE_PATTERN" LC_ALL=C awk '
            BEGIN { wh = "^" ENVIRON["P_WH"] }
            index($0, "Download completed successfully") > 0 { d = 1 }
            { l = $0; gsub(/End Markers: "[^"]*"(, "[^"]*")*/, "", l); if (index(l, "END_SESSION") > 0) e = 1 }
            $0 ~ wh { w = 1 }
            END { print d + 0, e + 0, w + 0 }' 2>/dev/null)"
        read -r f_download f_end f_whole <<< "$flags"
        [[ "$f_download" == 1 ]] && RV_DOWNLOADED=true
        if [[ "$f_end" == 1 ]]; then
            RV_RAN_TO_COMPLETION=true
            [[ "$f_whole" == 1 ]] && RV_TOTALS_SEEN=true
        fi
    fi
    return 0
}

# _rv_exit2_cause_of <log present> <downloaded> -- the cause of an exit 2 (true | false each):
#   no-log               no log file for this run: nothing reached the terminal's headless log
#   download-incomplete  a log, and the terminal never reported the download complete: the binary
#                        did not reach the P2
#   partial-run          the download completed and the log stops short of END_SESSION: the program
#                        started and did not finish, and its log is the evidence of how far
_rv_exit2_cause_of() {
    if [[ "$1" != true ]]; then echo "no-log"
    elif [[ "$2" != true ]]; then echo "download-incomplete"
    else echo "partial-run"
    fi
}

# rv_exit2_cause <log or ""> -- prints the cause of an exit 2 for that log.
rv_exit2_cause() {
    local present=false downloaded=false
    if [[ -n "$1" && -f "$1" ]]; then
        present=true
        _rv_clean "$1"
        [[ "$RV_CLEAN_TEXT" == *"Download completed successfully"* ]] && downloaded=true
    fi
    _rv_exit2_cause_of "$present" "$downloaded"
}

# rv_rt_exit <pnut-term-ts exit>
# The exit code run_test.sh returns once the compile succeeded, from the terminal's status and
# what rv_scan_markers and rv_completion found. Sets RV_EXIT, and RV_EXIT2_CAUSE (empty unless
# the code is 2). A log that is run_test.sh's record of a refused sealed download (RV_REFUSED) is 6.
#
# *** 2 MEANS "THE RUN NEVER REACHED ITS END". *** It is never asserted from an unknown terminal
# status alone: only when no log for this run carries END_SESSION. That holds whatever the
# terminal said: a terminal that exits 0 over a log with no END_SESSION has not run the program
# to its end either, and is exit 2, not a pass.
rv_rt_exit() {
    local pnut_exit="$1" clean=false
    RV_EXIT2_CAUSE=""
    if [[ "$RV_ERR_SCANNED" -eq 1 && "$RV_ERR_COUNT" -eq 0 ]]; then
        clean=true
    fi
    case "$pnut_exit" in
        0)
            if [[ "$clean" != true ]]; then
                RV_EXIT=$RV_EXIT_NOT_PASSED
            elif [[ "$RV_RAN_TO_COMPLETION" == true ]]; then
                RV_EXIT=$RV_EXIT_PASS
            else
                RV_EXIT=$RV_EXIT_NO_DOWNLOAD
            fi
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
    # A refusal's own log is exit 6 whatever else it holds: nothing was downloaded, and it is never a no-show to retry.
    if [[ "${RV_REFUSED:-false}" == true ]]; then
        RV_EXIT=$RV_EXIT_REFUSED
    fi
    if [[ "$RV_EXIT" -eq $RV_EXIT_NO_DOWNLOAD ]]; then
        RV_EXIT2_CAUSE="$(_rv_exit2_cause_of "$RV_LOG_PRESENT" "$RV_DOWNLOADED")"
    fi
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

# _rv_hang_payload <clean text> -- prints what follows the last "HANG SIGNATURE: " in the cleaned
# text, or nothing. run_test.sh's own line has no "Cog" prefix, so the cleaning glues it to the
# line before it, and whatever the terminal wrote after it (its [SYSTEM] lines, the session
# footer) is glued behind it: the payload ends where either begins.
_rv_hang_payload() {
    printf '%s\n' "$1" | LC_ALL=C grep -a 'HANG SIGNATURE: ' | tail -1 | LC_ALL=C sed -e 's/.*HANG SIGNATURE: //' -e 's/\[SYSTEM\].*//' -e 's/=== Headless.*//'
}

# rv_binary_md5 <log> -- prints the md5 of the binary this run downloaded, from the line run_test.sh
# appends to the log ("[SYSTEM] run_test.sh BINARY md5=<32 hex>", at the start of a line, the last
# one counting, as for the BUILD line), or nothing when the log has none.
rv_binary_md5() {
    local line re='run_test\.sh BINARY md5=([0-9a-f]{32})'
    [[ -n "$1" && -r "$1" ]] || return 0
    line="$(LC_ALL=C grep -a '^\[SYSTEM\] run_test\.sh BINARY md5=' "$1" 2>/dev/null | tail -1)"
    if [[ "$line" =~ $re ]]; then
        printf '%s' "${BASH_REMATCH[1]}"
    fi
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
#   RR_EXPECT_STATE      declared | undeclared | none (rv_expect_text: the suite's declaration)
#   RR_EXPECT_WHY        the declaration rules the transcript broke, '; ' separated, or ""
#   RR_EXPECT_FAIL       1 when it broke any; the row is then fail with "expectation: <why>"
#   RR_UNDECLARED_LINE   "<suite>: declares no expected counts" for the sweep's UNDECLARED block, or ""
#   RR_UNJUDGED          NOT RUN tests the host accepted unjudged (rv_expect_text): a card capability the
#                        card line does not state, or a premise it cannot check; never changes SUITE_STATE
#   RR_UNJUDGED_NOTE     rv_unjudged_phrase ("2 NOT RUN accepted unjudged (test #7, 9)"), or ""
#   RR_UNJUDGED_LINE     "<suite>: <note>" for the sweep's NOT RUN ACCEPTED UNJUDGED block, or ""
#   RR_CLOCK_FAIL        1 when the clock rules broke (rv_clock_text); the row is then fail with
#                        "clock: <why>"
#   RR_CLOCK_WHY         those rules, '; ' separated, or ""
#   RR_TOTALS_CUT        true when the log carries the totals text and no whole totals line (the
#                        capture ended inside it); no count is read from such a line
#   RR_INFRA_CAUSE       for an infra row, why: no-log | download-incomplete (rv_exit2_cause), else ""
#   RR_BINARY_MD5        the md5 run_test.sh recorded in the log for the binary it downloaded
#                        (rv_binary_md5), or "" when the log records none
#
# Outcomes:
#   infra -- the suite never executed (run_test.sh exit 2 with no download: the caller has
#            already retried it once). A partial run (exit 2 with the download complete and
#            the log short of END_SESSION) is not infra: it is a fail, with its cause, and is
#            never retried
#   fail  -- it executed and reported failures, timed out or crashed, produced no parseable
#            totals line (no-summary), its framework flagged inconsistent bookkeeping
#            (count-mismatch), run_test.sh found failure markers (exit 5), or it hung; also a
#            sealed binary refused before the download (exit 6: its REFUSED line is the reason)
#            and a suite that did not compile (exit 1)
#   ok    -- executed, zero failures, totals parsed, counts consistent
# SILENCE IS NEVER SUCCESS: a suite that fails mount, bails, and prints only END_SESSION
# scores fail/no-summary, never ok 0/0.
#
# A SUITE WITH NO TOTALS LINE IS COUNTED FROM ITS PER-TEST LINES. A suite that hangs prints no
# totals, and its row used to read 0 pass, 0 fail while the log held the FAIL lines of the
# tests that had already run -- the row hid exactly the failures a reader needed. The row now
# carries what the log scored, and says where the numbers came from.
rr_score_suite() {
    local log="$1" run_exit="$2" name="$3" summary_line hang_short partial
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
    RR_EXPECT_STATE="none"
    RR_EXPECT_WHY=""
    RR_EXPECT_FAIL=0
    RR_UNDECLARED_LINE=""
    RR_UNJUDGED=0
    RR_UNJUDGED_NOTE=""
    RR_UNJUDGED_LINE=""
    RR_CLOCK_FAIL=0
    RR_CLOCK_WHY=""
    RR_TOTALS_CUT=false
    RR_INFRA_CAUSE=""
    RR_BINARY_MD5=""
    partial=false
    # Cleaned once, here, so the cause reader below (which runs in a subshell and cannot fill the
    # cache itself) and every reader after it find the text already made.
    [[ -n "$log" && -r "$log" ]] && _rv_clean "$log"
    if [[ "$run_exit" -eq 2 && "$(rv_exit2_cause "$log")" == "partial-run" ]]; then
        partial=true
    fi
    RV_NOT_RUN_COUNT=0
    RV_NOT_RUN_TESTS=""
    RV_NOT_RUN_MORE=0

    # run_test.sh exit 6: the sealed binary was refused before the download. Not a transient and
    # not infra: the row is a failure whose reason is the REFUSED line run_test.sh logged.
    if [[ "$run_exit" -eq 6 ]]; then
        SUITE_STATE="fail"
        SUITE_REASON="refused before the download (run_test.sh exit 6, never retried)"
        if [[ -n "$log" && -r "$log" ]]; then
            SUITE_REASON="${SUITE_REASON}: $(LC_ALL=C grep -a -m1 'REFUSED' "$log" 2>/dev/null | sed 's/^\[SYSTEM\] run_test\.sh //')"
        fi
        return 0
    fi

    if [[ -n "$log" ]]; then
        # pnut-term-ts timestamps can split summary lines mid-word.
        _rv_clean "$log"
        CLEAN_LOG="$RV_CLEAN_TEXT"

        # The totals line is the last WHOLE one, and only a line that begins a cog's message and
        # has the framework's own shape counts: no line a test prints about its subject, and no
        # label in front of the words, can stand in for it. The totals text without a whole line
        # is a line the capture cut; it has no counts, and is never read for them.
        summary_line=$(printf '%s\n' "$CLEAN_LOG" | LC_ALL=C grep -aE -- "^${RV_TOTALS_WHOLE_PATTERN}" 2>/dev/null | tail -1)
        if [[ -n "$summary_line" && "$summary_line" =~ Pass:\ *([0-9_]+),\ Fail:\ *([0-9_]+) ]]; then
            SUITE_PASS=$(_ungroup "${BASH_REMATCH[1]}")
            SUITE_FAIL=$(_ungroup "${BASH_REMATCH[2]}")
            SUMMARY_FOUND=true
        elif [[ "$CLEAN_LOG" == *"$RV_TOTALS_TEXT"* ]]; then
            RR_TOTALS_CUT=true
        fi
        RR_BINARY_MD5="$(rv_binary_md5 "$log")"

        # The framework prints "BAD TEST COUNTS" when its own bookkeeping shows
        # tests that were counted but never scored (or scored extra) -- a suite
        # whose totals line balances can still be hiding vanished tests.
        if [[ "$CLEAN_LOG" == *"BAD TEST COUNTS"* ]]; then
            BAD_COUNTS=true
        fi

        # Which KIND of hang, when the suite hung: one "HANG SIGNATURE:" line, written into
        # this log by the observer on cog 0 (C), the suite cog (D), or run_test.sh (A, B, C, E, S).
        # Read from the cleaned text, so a line the capture split mid-word is whole (see
        # _rv_hang_payload).
        HANG_SIG="$(_rv_hang_payload "$CLEAN_LOG")"

        if [[ "$SUMMARY_FOUND" == false && ( "$run_exit" -ne 2 || "$partial" == true ) ]]; then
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
        # The suite's declaration, read again from the transcript (see THE SUITE'S DECLARATION).
        rv_expect_text "$CLEAN_LOG" "$log"
        RR_EXPECT_STATE="$RV_EXP_STATE"
        RR_EXPECT_WHY="$RV_EXP_WHY"
        RR_EXPECT_FAIL=$RV_EXP_FAIL
        RR_UNJUDGED=$RV_EXP_UNJUDGED
        RR_UNJUDGED_NOTE="$(rv_unjudged_phrase)"
        if [[ -n "$RR_UNJUDGED_NOTE" ]]; then
            RR_UNJUDGED_LINE="${name}: ${RR_UNJUDGED_NOTE}"
        fi
        # The clock, read again from the transcript and the runner's record (see THE CLOCK).
        rv_clock_text "$CLEAN_LOG" "$log"
        RR_CLOCK_FAIL=$RV_CLK_FAIL
        RR_CLOCK_WHY="$RV_CLK_WHY"
    fi

    if [[ "$run_exit" -eq 4 ]]; then
        # run_test.sh exit 4: pnut-term-ts exited non-zero, but this run's log carries
        # END_SESSION and no failure marker, so the suite RAN. Score it on its result -- the
        # anomaly is in the terminal, not the subject. Falls through to the normal checks
        # below, exactly like exit 0.
        SUITE_REASON="terminal exit anomaly (pnut-term-ts non-zero on a completed run)"
        RR_TERMINAL_ANOMALY=true
    fi
    if [[ "$run_exit" -eq 2 && "$partial" == true ]]; then
        # The program started and did not finish. That is a result of the run, not a missing
        # download: the sweep does not retry it (a green retry would hide the death), and the row
        # is a failure with its cause.
        SUITE_STATE="fail"
        SUITE_REASON="partial-run (the download completed and the log stops short of END_SESSION; not retried)"
    elif [[ "$run_exit" -eq 2 ]]; then
        SUITE_STATE="infra"
        RR_INFRA_CAUSE="$(rv_exit2_cause "$log")"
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
        [[ "$RR_TOTALS_CUT" == true ]] && SUITE_REASON="no-summary (totals line cut)"
    elif [[ "$BAD_COUNTS" == true ]]; then
        SUITE_STATE="fail"
        SUITE_REASON="count-mismatch"
    elif [[ ( "$run_exit" -ne 0 && "$run_exit" -ne 4 ) || "$SUITE_FAIL" -gt 0 ]]; then
        SUITE_STATE="fail"
        if [[ "$run_exit" -eq 5 && "$SUITE_FAIL" -eq 0 ]]; then
            SUITE_REASON="run_test.sh found failure markers (exit 5)"
        elif [[ "$run_exit" -eq 1 ]]; then
            SUITE_REASON="the suite did not compile (run_test.sh exit 1)"
        fi
    fi

    if [[ "$RR_COUNTED_FROM_TESTS" == true ]]; then
        if [[ "$RR_TOTALS_CUT" == true ]]; then
            SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }counted from per-test lines, totals line cut"
        else
            SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }counted from per-test lines, no totals line"
        fi
    fi

    # A run short of, or beyond, what the suite declared is a failure whatever its totals read.
    # A suite that declared nothing fails while RV_UNDECLARED_FAILS is 1 and is listed in the
    # sweep's verdict either way, so a run that proved less than a declared one says so.
    if [[ "$SUITE_STATE" != "infra" ]]; then
        if [[ "$RR_EXPECT_FAIL" -eq 1 ]]; then
            SUITE_STATE="fail"
            SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }expectation: ${RR_EXPECT_WHY}"
        fi
        if [[ "$RR_EXPECT_STATE" == "undeclared" ]]; then
            RR_UNDECLARED_LINE="${name}: declares no expected counts"
        fi
        if [[ "$RR_CLOCK_FAIL" -eq 1 ]]; then
            SUITE_STATE="fail"
            SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }clock: ${RR_CLOCK_WHY}"
        fi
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
#                   numbers ungrouped; "none" when the log must carry no totals line; or
#                   "declared": the line must read "<T> Tests - Pass: <T - N>, Fail: 0", T the
#                   suite's own "* EXPECT: tests=<T>" head, N the tests on its "* NOT RUN:" line,
#                   with an "* EXPECT MET:" line present. The count then has one owner, the
#                   declaration, and the card decides N; or the relative form below   REQUIRED
#   bad_counts      present | absent: the framework's BAD TEST COUNTS line             REQUIRED
#   scored_nothing  the test numbers on the SCORED NOTHING line, ascending, space
#                   separated, with " and <n> more" after them when the line says its list was
#                   cut; empty when the log must carry no such line. A test number may be
#                   relative (below)                                                   REQUIRED
#   hang            the letter of the last HANG SIGNATURE line, or "none"              REQUIRED
#   failed_tests    the test numbers whose own score line reads FAIL, ascending; a re-scored
#                   test counts as failed; a number may be relative (below). Optional: when
#                   absent it is not compared
#   not_run         the test numbers on the "* NOT RUN:" line, ascending, space separated;
#                   empty when the log must carry no such line. Optional: when absent it is
#                   not compared
#   oracle          "<check methods> <expectations>" from the "* ORACLE: <n> check methods ran,
#                   <n> expectations made" line the oracle probe prints, numbers ungrouped; "none"
#                   when the log must carry no such line. Optional: when absent it is not compared
#   lines           text each of which must appear in the log, '|' separated. Optional
# A required key that is not stated is a mismatch: an expectation that says nothing certifies
# nothing. Other keys (run_apparatus.sh's defines, timeout) are not read here; source= is read
# only for the declared count of a relative expectation (below).
#
# RELATIVE TO THE DECLARED COUNT. An arm whose run differs from its suite's declaration by a fixed
# amount states its numbers against that declaration, so a change to the suite's count moves them
# without an edit here. A term is either a number, which is absolute and compared as it stands, or
# one of "declared", "declared+<k>" and "declared-<k>" (no space inside, <k> of 1 to 9 digits),
# which is the declared count, plus or minus <k>:
#   totals          "<opened> Tests - Pass: <pass>, Fail: <f>": <opened> and <pass> each a term,
#                   <f> always a number. "totals=declared" alone keeps the meaning above
#   scored_nothing, failed_tests
#                   each test number a term: one fixed by the tests before it is absolute, one
#                   that follows the tests after it is relative ("16" and "declared-1" may sit in
#                   one list); "and", "more" and the count between them stay as they stand
# Every term is resolved to its number before the compare, which then holds the log to exactly
# that text, as for an absolute expectation: the form moves the number, never loosens the match.
# The relative form asks for no "EXPECT MET" line and does not allow for NOT RUN tests: an arm
# stated in it assumes a card that leaves none of its tests NOT RUN, and a NOT RUN lowers Pass,
# so the arm fails, never passes.
# THE DECLARED COUNT, from one of two sources, chosen by the log and never by the expectation:
#   the log         when it holds a "* EXPECT: tests=<T>" head, T, of 1 to 9 digits as printed
#                   (underscores apart) and at least 1. One head only: two or more are refused
#                   (the run declared twice)
#   the source      when it holds none (an arm built so as not to declare), the suite source
#                   source= names, relative to the .expect's directory (rv_compare_expect's fourth
#                   argument moves that directory): the one line that defines EXPECT_TESTS
#                   ("EXPECT_TESTS = <decimal literal>", in any letter case, after optional
#                   indentation and an optional "CON", the literal of 1 to 9 digits as written),
#                   outside every #ifdef, #ifndef or #if arm, so every build of the source shares
#                   it. Read by RV_EXPECT_TESTS_AWK, whose comment says what may follow the literal
# REFUSED, each a mismatch whatever the log holds, its message naming the field (and, for the
# count, the source): a term that is not one of the forms above; a totals value not of the shape
# above, or whose Fail is not a number; a relative term below 1; and a declared count that cannot
# be read -- two or more heads in the log; a head whose count is 0, has no digit or has more than
# 9; no head and no source=; a source= that names no readable file; a source with no EXPECT_TESTS
# definition, with more than one (a definition in each of two arms counts), with its one inside a
# conditional arm, whose value is not one decimal literal of at most 9 digits or is 0, whose #ifdef
# arms do not balance, or that holds a definition or a conditional line after a "{" not yet closed
# (it may be a comment, and this reader does not parse comments).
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
# charged to the last "* Test #<n>:" header before it, or to the test a "SCORES RETURN TO TEST #<n>"
# line after that header names; a re-score line names its test. Prints the numbers ascending, one
# space between, unique.
RV_FAILED_AWK='
{
    i = index($0, "* Test #")
    if (i > 0) {
        t = substr($0, i + 8)
        if (match(t, /^[0-9_]+/)) { cur = substr(t, 1, RLENGTH); gsub(/_/, "", cur) }
    }
    if ($0 ~ /^Cog[0-7] +SCORES RETURN TO TEST #[0-9_]+/) {
        t = substr($0, index($0, "TEST #") + 6)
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
    RV_P_ORACLE="none"
    RV_P_CLEAN=""
    [[ -n "$log" && -r "$log" ]] || return 0
    _rv_clean "$log"
    RV_P_CLEAN="$RV_CLEAN_TEXT"
    line=$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aoE '\* ORACLE: [0-9_]+ check methods ran, [0-9_]+ expectations made' | tail -1)
    if [[ "$line" =~ ORACLE:\ ([0-9_]+)\ check\ methods\ ran,\ ([0-9_]+)\ expectations\ made ]]; then
        RV_P_ORACLE="$(_ungroup "${BASH_REMATCH[1]}") $(_ungroup "${BASH_REMATCH[2]}")"
    fi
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
    line=$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aoE 'SCORED NOTHING: test #[0-9_, ]+( and [0-9_]+ more)?' | tail -1)
    if [[ -n "$line" ]]; then
        line="${line#SCORED NOTHING: test #}"
        line="${line//_/}"
        RV_P_NOTHING=$(_rv_words "${line//,/ }")
    fi
    RV_P_FAILED=$(_rv_words "$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C awk "$RV_FAILED_AWK" 2>/dev/null | LC_ALL=C sort -n | tr '\n' ' ')")
    line="$(_rv_hang_payload "$RV_P_CLEAN")"
    if [[ -n "$line" ]]; then
        RV_P_HANG="${line%% *}"
    fi
    return 0
}

# _rv_declared_totals -- the totals line a declared run must print, from RV_P_CLEAN and the NOT RUN
# count rv_probe_facts read: "<T> Tests - Pass: <T - N>, Fail: 0", T from the one "* EXPECT: tests=<T>"
# head and N from the "* NOT RUN:" line, each read as decimal. A head that is missing or printed
# twice, a transcript with no "* EXPECT MET:" line, or a T or N that is not 1 to 9 digits, yields
# text no totals line can equal, naming the reason.
_rv_declared_totals() {
    local nr="$RV_NOT_RUN_COUNT" digits='^[0-9]+$'
    _rv_head
    if [[ "$RV_HEAD_LINES" -ne 1 ]]; then
        printf 'declared: %s "* EXPECT: tests=" head line(s), one is required' "$RV_HEAD_LINES"
        return 0
    fi
    if ! printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aqE '\* EXPECT MET'; then
        printf 'declared: no "* EXPECT MET:" line'
        return 0
    fi
    if [[ -z "$RV_HEAD_N" ]]; then
        printf 'declared: the "* EXPECT: tests=" head does not declare a count of 1 to 9 digits'
        return 0
    fi
    if ! [[ "$nr" =~ $digits ]] || [[ "${#nr}" -gt 9 ]]; then
        printf 'declared: the "* NOT RUN:" line does not state a count of 1 to 9 digits'
        return 0
    fi
    printf '%s Tests - Pass: %s, Fail: 0' "$RV_HEAD_N" "$((RV_HEAD_N - 10#$nr))"
}

# _rv_head -- the log's "* EXPECT: tests=<T>" head, read in one place for every expectation stated
# against the declaration, from RV_P_CLEAN (rv_probe_facts). Sets RV_HEAD_LINES (how many head
# lines the log holds) and, when it holds one, RV_HEAD_RAW (T as printed) and RV_HEAD_N (T as a
# number; empty when T has no digit, or more than 9 once its underscores are removed).
_rv_head() {
    local heads n re='tests=([0-9_]+)' digits='^[0-9]+$'
    RV_HEAD_LINES=0
    RV_HEAD_RAW=""
    RV_HEAD_N=""
    heads="$(printf '%s\n' "$RV_P_CLEAN" | LC_ALL=C grep -aoE '\* EXPECT: tests=[0-9_]+')"
    [[ -n "$heads" ]] && RV_HEAD_LINES="$(printf '%s\n' "$heads" | wc -l | tr -d ' ')"
    [[ "$RV_HEAD_LINES" -eq 1 ]] || return 0
    [[ "$heads" =~ $re ]]
    RV_HEAD_RAW="${BASH_REMATCH[1]}"
    n="$(_ungroup "$RV_HEAD_RAW")"
    if [[ "$n" =~ $digits ]] && [[ "${#n}" -le 9 ]]; then
        RV_HEAD_N=$((10#$n))
    fi
    return 0
}

# The declared test count a suite source defines, for an arm that prints no declaration (see
# RELATIVE TO THE DECLARED COUNT). Prints "ok <n>", or "refuse <why>". Conditional arms are counted
# by their #ifdef, #ifndef and #if lines and closed by #endif; #else and #elseif lines stay inside
# the arm. A definition is a line that begins, after indentation and an optional CON, with
# EXPECT_TESTS and one "=", in any letter case; a comment line begins with a quote and is none. Its
# value is one decimal literal of at most 9 digits as written, and after it the line may hold only
# { } comments, each closed by the first "}" after its "{" (or left open to the line's end), and
# then a quote comment; a nested or doubled brace there refuses the source.
# A { } comment is not parsed, it is bounded: every "{" counts as open until a "}" closes it,
# wherever it stands (in a string, after a quote), and a "{{" also stays open until a "}}", so
# whether braces nest, and whether a lone "}" closes a "{{", need not be known: under either rule
# the reader holds a comment open at least as long as the compiler does. A definition or a
# conditional line met while one is held open may be commented text, and the source is refused; one
# that only looks open (a lone "{" in a string) is refused the same way.
RV_EXPECT_TESTS_AWK='
{
    sub(/\r$/, "")
    line = tolower($0)
    lead = line
    sub(/^[ \t]+/, "", lead)
    if (braces == 0 && doc == 0 && substr(lead, 1, 1) == "\047") next
    opened = braces + doc
    if (line ~ /[{}]/) {
        len = length(line)
        for (i = 1; i <= len; i++) {
            pair = substr(line, i, 2)
            if (pair == "{{") doc = 1
            else if (pair == "}}") doc = 0
            ch = substr(pair, 1, 1)
            if (ch == "{") braces++
            else if (ch == "}" && braces > 0) braces--
        }
    }
    if (line ~ /^[ \t]*#(ifdef|ifndef|if)([ \t]|$)/) {
        if (opened > 0 && braced == 0) braced = NR
        depth++
        next
    }
    if (line ~ /^[ \t]*#endif([ \t]|$)/) {
        if (opened > 0 && braced == 0) braced = NR
        depth--
        if (depth < 0 && unbalanced == 0) unbalanced = NR
        next
    }
    if (line ~ /^[ \t]*(con[ \t]+)?expect_tests[ \t]*=([^=]|$)/) {
        if (opened > 0 && bracedDef == 0) bracedDef = NR
        defs++
        defLines = defLines (defs > 1 ? ", " : "") NR
        if (defs == 1) { defLine = NR; defDepth = depth; defText = line }
    }
}
END {
    if (bracedDef > 0) { print "refuse holds an EXPECT_TESTS definition after an opening brace that is not yet closed, at line " bracedDef ", so it may be a comment"; exit }
    if (braced > 0) { print "refuse holds a conditional line after an opening brace that is not yet closed, at line " braced ", so its arms cannot be told"; exit }
    if (unbalanced > 0) { print "refuse has an #endif with no arm open, at line " unbalanced; exit }
    if (depth != 0) { print "refuse ends with " depth " conditional arm(s) open"; exit }
    if (defs == 0) { print "refuse defines no EXPECT_TESTS"; exit }
    if (defs > 1) { print "refuse defines EXPECT_TESTS " defs " times (lines " defLines "); one definition, outside every conditional arm, is required"; exit }
    if (defDepth != 0) { print "refuse defines EXPECT_TESTS inside a conditional arm, at line " defLine ", so a build arm decides it"; exit }
    t = defText
    sub(/^[ \t]*(con[ \t]+)?expect_tests[ \t]*=[ \t]*/, "", t)
    if (!match(t, /^[0-9][0-9_]*/)) { print "refuse defines EXPECT_TESTS as something other than a decimal literal, at line " defLine; exit }
    v = substr(t, 1, RLENGTH)
    rest = substr(t, RLENGTH + 1)
    sub(/^[ \t]+/, "", rest)
    while (substr(rest, 1, 1) == "{") {
        shut = index(rest, "}")
        if (shut == 0) { rest = ""; break }
        rest = substr(rest, shut + 1)
        sub(/^[ \t]+/, "", rest)
    }
    if (rest != "" && substr(rest, 1, 1) != "\047") { print "refuse defines EXPECT_TESTS as something other than a decimal literal, at line " defLine; exit }
    gsub(/_/, "", v)
    if (length(v) > 9) { print "refuse defines EXPECT_TESTS as a number of more than 9 digits, at line " defLine; exit }
    sub(/^0+/, "", v)
    if (v == "") { print "refuse defines EXPECT_TESTS as 0, at line " defLine; exit }
    print "ok " v
}
'

# _rv_declared_count <expect file> <source dir> -- the declared count a relative expectation is
# stated against, from RV_P_CLEAN (rv_probe_facts) or the source (see THE DECLARED COUNT). Sets
# RV_DECL_N and RV_DECL_FROM (where it was read) and returns 0, or sets RV_DECL_WHY and returns 1.
_rv_declared_count() {
    local exp="$1" dir="$2" src path out n digits='^[0-9]+$'
    RV_DECL_N=""
    RV_DECL_FROM=""
    RV_DECL_WHY=""
    _rv_head
    if [[ "$RV_HEAD_LINES" -gt 1 ]]; then
        RV_DECL_WHY="declared: $RV_HEAD_LINES \"* EXPECT: tests=\" head lines in the log; one, or none and a source=, is required"
        return 1
    fi
    if [[ "$RV_HEAD_LINES" -eq 1 ]]; then
        if [[ -z "$RV_HEAD_N" ]]; then
            RV_DECL_WHY="declared: the log's \"* EXPECT: tests=\" head does not declare a count of 1 to 9 digits (tests=$RV_HEAD_RAW)"
            return 1
        fi
        if [[ "$RV_HEAD_N" -lt 1 ]]; then
            RV_DECL_WHY="declared: the log's \"* EXPECT: tests=\" head declares 0 tests"
            return 1
        fi
        RV_DECL_N="$RV_HEAD_N"
        RV_DECL_FROM="the log's head"
        return 0
    fi
    if ! src="$(rv_expect_get "$exp" source)" || [[ -z "$src" ]]; then
        RV_DECL_WHY='declared: the log holds no "* EXPECT: tests=" head, and the expectation names no source='
        return 1
    fi
    path="$dir/$src"
    if [[ ! -f "$path" || ! -r "$path" ]]; then
        RV_DECL_WHY="declared: the log holds no \"* EXPECT: tests=\" head, and source= names no readable file ($path)"
        return 1
    fi
    out="$(LC_ALL=C awk "$RV_EXPECT_TESTS_AWK" "$path" 2>/dev/null)" || out=""
    n="${out#ok }"
    if [[ "$out" == "ok "* ]] && [[ "$n" =~ $digits ]] && [[ "${#n}" -le 9 ]]; then
        RV_DECL_N="$n"
        RV_DECL_FROM="EXPECT_TESTS in $path"
        return 0
    fi
    if [[ "$out" == "refuse "* ]]; then
        RV_DECL_WHY="declared: the log holds no \"* EXPECT: tests=\" head, and the source ${out#refuse } ($path)"
    else
        RV_DECL_WHY="declared: the log holds no \"* EXPECT: tests=\" head, and EXPECT_TESTS could not be read from $path"
    fi
    return 1
}

# _rv_rel_term_ok <term> -- 0 when the term is a number or one of the relative forms.
_rv_rel_term_ok() {
    local re='^(declared([+-][0-9]{1,9})?|[0-9]+)$'
    [[ "$1" =~ $re ]]
}

# _rv_rel_term <label> <term> -- the number a well-formed term stands for at RV_DECL_N. Sets
# RV_REL_TERM and returns 0, or sets RV_REL_WHY (naming <label>) and returns 1 when a relative term
# comes to less than 1. A number is returned as it stands.
_rv_rel_term() {
    local label="$1" term="$2" v re='^declared([+-])([0-9]+)$'
    RV_REL_TERM=""
    case "$term" in
        declared) v=$RV_DECL_N ;;
        declared*)
            [[ "$term" =~ $re ]]
            if [[ "${BASH_REMATCH[1]}" == "+" ]]; then
                v=$((RV_DECL_N + 10#${BASH_REMATCH[2]}))
            else
                v=$((RV_DECL_N - 10#${BASH_REMATCH[2]}))
            fi ;;
        *) RV_REL_TERM="$term"; return 0 ;;
    esac
    if [[ "$v" -lt 1 ]]; then
        RV_REL_WHY="${label:+$label }$term is $v at a declared $RV_DECL_N, below 1"
        return 1
    fi
    RV_REL_TERM="$v"
    return 0
}

# _rv_relative <key> <value> <expect file> <source dir> -- one relative expectation resolved (see
# RELATIVE TO THE DECLARED COUNT): <value> is totals= with its underscores removed, or the words of
# scored_nothing= or failed_tests=. Sets RV_REL_VALUE and returns 0; or sets RV_REL_WHY and returns
# 1, a refusal, with RV_REL_MALFORMED 1 when the expectation itself is at fault and 0 when the
# declared count could not be read.
_rv_relative() {
    local key="$1" value="$2" exp="$3" dir="$4" opened pass fail word out=""
    local re='^([^ ]+) Tests - Pass: ([^ ,]+), Fail: ([^ ]+)$'
    local -a words
    RV_REL_VALUE=""
    RV_REL_WHY=""
    RV_REL_MALFORMED=1
    if [[ "$key" == "totals" ]]; then
        if ! [[ "$value" =~ $re ]]; then
            RV_REL_WHY="[$value] is not \"<opened> Tests - Pass: <pass>, Fail: <n>\""
            return 1
        fi
        opened="${BASH_REMATCH[1]}"; pass="${BASH_REMATCH[2]}"; fail="${BASH_REMATCH[3]}"
        if ! _rv_rel_term_ok "$opened"; then
            RV_REL_WHY="the opened count [$opened] is neither a number nor declared, declared+<k> or declared-<k>"
            return 1
        fi
        if ! _rv_rel_term_ok "$pass"; then
            RV_REL_WHY="Pass [$pass] is neither a number nor declared, declared+<k> or declared-<k>"
            return 1
        fi
        if ! [[ "$fail" =~ ^[0-9]+$ ]]; then
            RV_REL_WHY="Fail [$fail] is not a number; Fail is always stated absolute"
            return 1
        fi
        RV_REL_MALFORMED=0
        _rv_declared_count "$exp" "$dir" || { RV_REL_WHY="$RV_DECL_WHY"; return 1; }
        RV_REL_MALFORMED=1
        _rv_rel_term "the opened count" "$opened" || return 1
        opened="$RV_REL_TERM"
        _rv_rel_term "Pass" "$pass" || return 1
        RV_REL_VALUE="$opened Tests - Pass: $RV_REL_TERM, Fail: $fail"
        return 0
    fi
    read -r -a words <<< "$value" || true
    for word in "${words[@]}"; do
        case "$word" in
            *declared*)
                if ! _rv_rel_term_ok "$word"; then
                    RV_REL_WHY="[$word] is neither a number nor declared, declared+<k> or declared-<k>"
                    return 1
                fi ;;
        esac
    done
    RV_REL_MALFORMED=0
    _rv_declared_count "$exp" "$dir" || { RV_REL_WHY="$RV_DECL_WHY"; return 1; }
    RV_REL_MALFORMED=1
    for word in "${words[@]}"; do
        _rv_rel_term "" "$word" || return 1
        out="${out}${out:+ }$RV_REL_TERM"
    done
    RV_REL_VALUE="$out"
    return 0
}

# rv_compare_expect <log or ""> <expect file> <run_test.sh exit> [<source dir>]
# Compares one probe run with its .expect. Sets RV_CMP_DIFF (empty on a match, else every
# disagreement as "<key>: got [..] expected [..]", '; ' separated, and every refused relative
# value as "<key>: refused, malformed: .." or "<key>: refused: declared: ..") and RV_CMP_GOT (what
# the run showed, one line, with the declared count and where it was read when a relative value
# used it). Returns 0 on a match, 1 otherwise. A run with no readable log never matches. <source
# dir> is the directory source= is read relative to (default: the .expect's own directory).
rv_compare_expect() {
    local log="$1" exp="$2" got_exit="$3" src_dir="${4:-}" key want got needle rel decl_note=""
    local -a needles
    RV_CMP_DIFF=""
    RV_CMP_GOT=""
    [[ -n "$src_dir" ]] || src_dir="$(dirname "$exp")"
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
    for key in rt_exit totals bad_counts scored_nothing failed_tests not_run hang oracle; do
        want="$(rv_expect_get "$exp" "$key")" || continue
        rel=0
        case "$key" in
            oracle)         got="$RV_P_ORACLE" ;;
            rt_exit)        got="$got_exit" ;;
            totals)         got="$RV_P_TOTALS"; want="${want//_/}"
                            if [[ "$want" == "declared" ]]; then
                                want="$(_rv_declared_totals)"
                            elif [[ "$want" == *declared* ]]; then
                                rel=1
                            fi ;;
            bad_counts)     got="$RV_P_BAD" ;;
            scored_nothing) got="$RV_P_NOTHING"; want="$(_rv_words "$want")"
                            if [[ "$want" == *declared* ]]; then rel=1; fi ;;
            failed_tests)   got="$RV_P_FAILED"; want="$(_rv_words "$want")"
                            if [[ "$want" == *declared* ]]; then rel=1; fi ;;
            not_run)        got="$RV_P_NOT_RUN"; want="$(_rv_words "$want")" ;;
            hang)           got="$RV_P_HANG" ;;
        esac
        # A relative value (RELATIVE TO THE DECLARED COUNT) becomes its numbers here, or is refused.
        if [[ "$rel" -eq 1 ]]; then
            if ! _rv_relative "$key" "$want" "$exp" "$src_dir"; then
                if [[ "$RV_REL_MALFORMED" -eq 1 ]]; then
                    RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }$key: refused, malformed: $RV_REL_WHY"
                else
                    RV_CMP_DIFF="${RV_CMP_DIFF}${RV_CMP_DIFF:+; }$key: refused: $RV_REL_WHY"
                fi
                continue
            fi
            want="$RV_REL_VALUE"
            decl_note=", declared $RV_DECL_N from $RV_DECL_FROM"
        fi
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
    RV_CMP_GOT="run_test.sh exit $got_exit, totals [$RV_P_TOTALS], BAD TEST COUNTS $RV_P_BAD, scored nothing [$RV_P_NOTHING], failed [$RV_P_FAILED], not run [$RV_P_NOT_RUN], hang $RV_P_HANG$decl_note"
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
#   NOT_RUN_LINES[] (may be unset) PLANTED_REFORMATS[] (may be unset) UNDECLARED_LINES[] (may be unset)
#   UNJUDGED_LINES[] (may be unset) -- "<suite>: <n> NOT RUN accepted unjudged (test #...)" per suite
#   ROSTER_SUITES and SELECTION_NOTE (both may be unset or empty: a run of the whole roster) -- the
#   suites in the whole roster, and the option that narrowed this run ("--layer L0", "--only seek")
#   SET_SEL and SET_COMPLETE (both may be unset: no --set) -- the run set this run ran (A, B or C),
#   and true when the run was every suite of that set, under no build arm, from its first suite
#   APPARATUS_STATE and APPARATUS_NOTE (may be unset) -- whether a green apparatus run is recorded
#   for the framework revision this sweep ran on (rv_apparatus_status)
#   CLOSING_AUDIT_NOTE (may be unset or empty: a closing audit was run, and was clean) -- what the
#   card health line says of the card's end state when the closing reading was the audit after the
#   last suite, not an audit run after it
# and the colour variables, which may be empty.
#
# NOT RUN NEVER DECIDES THE VERDICT AND IS NEVER LEFT OUT OF IT. Every suite that marked a test
# NOT RUN is listed, with the tests, whatever the outcome, and a passing sweep says how many
# tests went unproven in its result line, so a certification states what it did not prove on
# this card.
rr_final_verdict() {
    local run_ok=true f _h _s _n _nr_total=0 _uj_total=0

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
            echo -e "  ${RED}HANG SIGNATURES (${#HANG_LINES[@]}) — A channel-dead, B suite-silent, C worker-wiped, D observer-frozen, E suite-cog-dead, S silence-stop:${NC}"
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
        echo -e "  ${YELLOW}Note: the sweep-start card check did not come back clean — the read-only audit${NC}"
        echo -e "  ${YELLOW}of the incoming card (--no-reformat) found issues or did not complete. Pre-existing,${NC}"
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

    # OF THOSE, THE ONES NO RECORD JUDGED. A NOT RUN of a card capability the card table does not
    # state for this card, or of a premise the host cannot check (the volume, the card's state, the
    # clock, a moment of the run), was accepted on the suite's word. Each suite with any is listed,
    # so a certification on a card the table does not know says how much of its NOT RUN it took
    # on trust; rows added to the card table move these into the judged ones.
    if [[ ${#UNJUDGED_LINES[@]} -gt 0 ]]; then
        for _n in "${UNJUDGED_LINES[@]}"; do
            [[ "$_n" =~ :\ ([0-9]+)\ NOT\ RUN\ accepted\ unjudged ]] && _uj_total=$((_uj_total + BASH_REMATCH[1]))
        done
        echo -e "  ${YELLOW}NOT RUN ACCEPTED UNJUDGED (${_uj_total} test(s) in ${#UNJUDGED_LINES[@]} suite(s)) — neither the card table nor the build record could hold them:${NC}"
        for _n in "${UNJUDGED_LINES[@]}"; do
            echo -e "    ${YELLOW}- ${_n}${NC}"
        done
    fi

    # UNDECLARED IS NEVER LEFT OUT OF THE VERDICT, AND DECIDES IT WHILE RV_UNDECLARED_FAILS IS 1.
    # A suite that declared no expected counts is held to no count: a test never opened, or
    # a check record missing, would not show. Every such suite is listed.
    if [[ ${#UNDECLARED_LINES[@]} -gt 0 ]]; then
        echo -e "  ${YELLOW}UNDECLARED (${#UNDECLARED_LINES[@]} suite(s)) — no expected test or check count to hold the run to; a test that never ran is not caught in these:${NC}"
        for _n in "${UNDECLARED_LINES[@]}"; do
            echo -e "    ${YELLOW}- ${_n}${NC}"
        done
    fi

    # THE FRAMEWORK'S OWN PROOF IS NEVER LEFT OUT EITHER. A sweep on a framework revision with no
    # green apparatus run recorded was judged by an instrument nobody had shown able to fail.
    # It is reported, not refused: the apparatus runs on the bench like the sweep, and a
    # refusal would stop every sweep taken after a framework edit until it had been rerun.
    if [[ -n "${APPARATUS_STATE:-}" && "$APPARATUS_STATE" != "green" ]]; then
        echo -e "  ${YELLOW}FRAMEWORK NOT PROVEN — ${APPARATUS_NOTE:-no green apparatus run is recorded for this framework revision}${NC}"
    fi

    if [[ "$run_ok" == false ]]; then
        echo ""
        return 1
    fi

    _s=""
    if [[ $_nr_total -gt 0 ]]; then
        _s=", ${_nr_total} test(s) NOT RUN"
    fi
    if [[ $_uj_total -gt 0 ]]; then
        _s="${_s} (${_uj_total} accepted unjudged)"
    fi
    if [[ ${#UNDECLARED_LINES[@]} -gt 0 ]]; then
        _s="${_s}, ${#UNDECLARED_LINES[@]} suite(s) UNDECLARED"
    fi
    if [[ -n "${APPARATUS_STATE:-}" && "$APPARATUS_STATE" != "green" ]]; then
        _s="${_s}, framework NOT PROVEN by a green apparatus run"
    fi
    if [[ -n "${SET_SEL:-}" && "${SET_COMPLETE:-false}" == true && -z "$FROM_SUITE" && "$SUITES_RUN" == "$TOTAL_SUITES" ]]; then
        # Every suite of one run set, under no build arm: the line names the set, never the roster. That
        # every selected suite ran, from the first, is judged here too and not taken from the mark alone.
        echo -e "  ${GREEN}Result: SET ${SET_SEL}: ALL $TOTAL_SUITES SUITES PASSED${_s}${NC}"
    elif [[ -n "${SELECTION_NOTE:-}" || ( -n "${ROSTER_SUITES:-}" && "$ROSTER_SUITES" != "$TOTAL_SUITES" ) ]]; then
        # A narrowed roster is not the roster: the line says which suites it was and how many. A set
        # run resumed with --from, or built under a build arm, is one of these.
        echo -e "  ${GREEN}Result: SELECTED $SUITES_RUN OF ${ROSTER_SUITES:-?} SUITES PASSED (${SELECTION_NOTE:-a subset}; NOT a full sweep)${_s}${NC}"
    elif [[ -n "$FROM_SUITE" ]]; then
        echo -e "  ${GREEN}Result: ALL $SUITES_RUN SUITES PASSED (resumed from #$((START_INDEX + 1)))${_s}${NC}"
    else
        echo -e "  ${GREEN}Result: ALL $TOTAL_SUITES SUITES PASSED${_s}${NC}"
    fi
    if [[ "$PREFLIGHT" == true && "$CLOSING_AUDIT_FAIL" == false ]]; then
        echo -e "  ${GREEN}Card health: ${CLOSING_AUDIT_NOTE:-closing audit clean}.${NC}"
    fi
    echo ""
    return 0
}

# rv_suite_declares_no_worker <suite .spin2> -- returns 0 when the suite declares that it has no
# driver, so it can never report a worker-stack watermark; 1 otherwise, an unreadable file included.
#
# THE DECLARATION IS THE SUITE'S OWN CALL, NOT A LIST HERE. A suite closes with
# ShowTestEndCounts(<depth>, <stack size>), and the framework prints the watermark line only when the
# size is not 0 (isp_rt_utilities.spin2, reportStackWatermark()). A suite with no driver passes
# (0, 0), so a "-" in its worker column is the only reading it can give, not a collapse. A list kept
# here would be a second copy of what the suite already states, and would go stale when a suite
# gained a driver.
#
# Read from code only: everything after a ' is cut first, so a doc line or a trailing comment that
# shows the call is not the call. Every call in the code must pass a literal 0 as the size, there
# must be at least one, and the code must not name the driver object (micro_sd_fat32_fs). Any doubt
# answers 1, and a "-" from that suite still withholds the stack suggestion: the error this can make
# is to withhold when it need not, never to suggest from an incomplete set.
rv_suite_declares_no_worker() {
    local code calls zero
    [[ -r "$1" ]] || return 1
    code="$(LC_ALL=C sed "s/'.*//" "$1" 2>/dev/null)" || return 1
    printf '%s\n' "$code" | LC_ALL=C grep -aq 'micro_sd_fat32_fs' && return 1
    calls="$(printf '%s\n' "$code" | LC_ALL=C grep -ac '\bShowTestEndCounts[[:space:]]*(')"
    zero="$(printf '%s\n' "$code" | LC_ALL=C grep -acE '\bShowTestEndCounts[[:space:]]*\([^,]*,[[:space:]]*0[[:space:]]*\)')"
    [[ "$calls" -gt 0 && "$calls" -eq "$zero" ]]
}

# ---------------------------------------------------------------------------------------
# THE FRAMEWORK'S PROOF (run_apparatus.sh writes it, run_regression.sh reads it)
# ---------------------------------------------------------------------------------------
# A sweep is judged by the framework (the test utilities, the observer, the apparatus programs
# and the host verdict code). The apparatus proves that framework can pass and fail, so a
# sweep says whether the framework it ran on has a green apparatus run behind it.
#
# THE REVISION IS A DIGEST OF THE FRAMEWORK'S FILES, NOT A GIT REVISION. A sweep runs on a tree
# with uncommitted edits as often as on a commit, and a commit id cannot see an edit: the same
# id would stand for a framework that was proven and one that was edited after. The digest is the
# md5 of the sorted list of "<path> <md5>" for each file below, so any byte changed anywhere in
# them is a different revision, committed or not.
#
# THE SWEEP REPORTS A MISSING PROOF AND DOES NOT REFUSE. The apparatus runs on the bench, with a
# card in the socket, as the sweep does; a refusal would hold every sweep taken after a framework
# edit until the apparatus had been run again, including the sweeps taken to find out why it
# failed. The sweep's result line carries "framework NOT PROVEN" instead, so a certification
# that quotes the line cannot quote the proof it lacks.
#
# The stamp is tools/logs/apparatus_green.txt, written by run_apparatus.sh after a full run (no
# --only): "digest=", "result=" (green when every run matched its expectation, red otherwise) and
# "date=". A red run is written over a green one: the framework is no longer proven.
_rv_md5_file() {   # _rv_md5_file <file> -- 32 hex digits
    if command -v md5sum >/dev/null 2>&1; then md5sum "$1" 2>/dev/null | cut -c1-32; else md5 -q "$1" 2>/dev/null; fi
}
_rv_md5_stdin() {
    if command -v md5sum >/dev/null 2>&1; then md5sum | cut -c1-32; else md5 -q; fi
}

# rv_framework_files <project root> -- prints the framework's files, one path per line.
rv_framework_files() {
    local root="$1" f src
    for f in "$root"/src/regression-tests/isp_rt_*.spin2 \
             "$root"/src/regression-tests/isp_bus_monitor.spin2 \
             "$root"/src/isp_stack_check.spin2 \
             "$root"/src/micro_sd_fat32_fs.spin2 \
             "$root"/src/regression-tests/apparatus/*.spin2 \
             "$root"/src/regression-tests/apparatus/*.expect \
             "$root"/tools/lib_verdict.sh \
             "$root"/tools/run_test.sh \
             "$root"/tools/run_apparatus.sh \
             "$root"/tools/run_regression.sh \
             "$root"/tools/check_runner_verdicts.sh \
             "$root"/tools/fixtures/verdicts/*; do
        [[ -f "$f" ]] && echo "$f"
    done
    # Each suite an apparatus arm builds that lives outside the apparatus directory (the "source="
    # of an arm is relative to that directory, as "../SD_RT_mount_tests.spin2"): the arm proves the
    # framework on that suite, so an edit to it is an edit to what was proven.
    for f in "$root"/src/regression-tests/apparatus/*.expect; do
        [[ -f "$f" ]] || continue
        src="$(rv_expect_get "$f" source)" || continue
        case "$src" in
            ../*) [[ -f "$root/src/regression-tests/apparatus/$src" ]] && echo "$root/src/regression-tests/apparatus/$src" ;;
        esac
    done
}

# rv_framework_digest <project root> -- prints the digest, or "unavailable" when no file was found
# or one could not be read.
rv_framework_digest() {
    local root="$1" f sum list="" n=0
    for f in $(rv_framework_files "$root"); do
        sum="$(_rv_md5_file "$f")"
        if [[ ${#sum} -ne 32 ]]; then echo "unavailable"; return 0; fi
        list="${list}${f#$root/} ${sum}"$'\n'
        n=$((n + 1))
    done
    if [[ $n -eq 0 ]]; then echo "unavailable"; return 0; fi
    printf '%s' "$list" | LC_ALL=C sort -u | _rv_md5_stdin
}

# rv_apparatus_write_stamp <stamp file> <digest> <green | red>
rv_apparatus_write_stamp() {
    {
        echo "digest=$2"
        echo "result=$3"
        echo "date=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    } > "$1" 2>/dev/null
}

# rv_apparatus_status <stamp file> <current digest>
# Sets RV_APP_STATE (green | red | stale | none | unavailable) and RV_APP_NOTE (the sentence the
# sweep prints). Only green means the framework this sweep ran on has a green apparatus run.
rv_apparatus_status() {
    local stamp="$1" now="$2" prev result when
    RV_APP_STATE="none"
    RV_APP_NOTE="no apparatus run is recorded on this machine (tools/run_apparatus.sh writes it)"
    if [[ "$now" == "unavailable" || -z "$now" ]]; then
        RV_APP_STATE="unavailable"
        RV_APP_NOTE="the framework digest could not be computed"
        return 0
    fi
    [[ -r "$stamp" ]] || return 0
    prev="$(rv_expect_get "$stamp" digest)" || prev=""
    result="$(rv_expect_get "$stamp" result)" || result=""
    when="$(rv_expect_get "$stamp" date)" || when=""
    if [[ "$prev" != "$now" ]]; then
        RV_APP_STATE="stale"
        RV_APP_NOTE="the framework changed since its last apparatus run (digest ${prev:-unknown} then, ${now} now)"
    elif [[ "$result" == "green" ]]; then
        RV_APP_STATE="green"
        RV_APP_NOTE="a green apparatus run is recorded for this framework digest${when:+ ($when)}"
    else
        RV_APP_STATE="red"
        RV_APP_NOTE="the last apparatus run on this framework digest did not match its expectations"
    fi
    return 0
}
