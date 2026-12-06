#!/usr/bin/env bash
# run_apparatus.sh -- certifies the test apparatus on the bench, before any suite counts.
#
# WHAT IT RUNS. Every .expect file in src/regression-tests/apparatus/ names one run: a probe
# source (source=, relative to that directory), the -D symbols it is built with (defines=, space
# separated; CONTROL builds a probe's control twin), the run_test.sh -t it needs (timeout=) and,
# when the arm needs one, the run_test.sh --silence budget (silence=). Each is run through
# ./run_test.sh, one after another, in byte order of the .expect file names (so X.control runs
# before X; one list, made once under LC_ALL=C), and the command is echoed before it runs. A shell
# glob follows the locale's collation, which may differ between hosts; byte order is the same on
# every host. The key, build, sealed-binary (--manifest) and run checks walk the byte-order list, and so does the roster
# check's second half; its first half walks APPARATUS_ROSTER's own fixed order. Only the MISSING
# message and the BUILD message for a tested symbol no arm builds walk the probe sources by
# glob, and their order may differ between hosts. --only keeps the run order. An arm whose
# nonce_differs_from names no arm, or an arm that does not come before it in that order, is
# refused (exit 2) before anything runs, with both names. The probes are deliberately wrong
# programs: each makes exactly one thing go wrong, and its .expect states what the log must then
# hold (the keys rv_compare_expect in lib_verdict.sh defines). The control twin, built from the
# same source with -D CONTROL, must pass.
#
# THE ROSTER. The arms the apparatus is made of are listed below (APPARATUS_ROSTER), one .expect
# name each. An .expect the roster does not name, and a name the roster holds with no .expect, are
# each a failure: an arm cannot be added, lost or deleted without this file saying so, and this
# file is in the framework digest. Add an arm here when its .expect is added.
#
# THE BUILD EACH .expect STATES. Before anything runs, every .expect is held to its file name and
# its source: source= must name <stem>.spin2, where <stem> is the .expect's name up to its first
# dot (RT_apparatus_guard.control.expect builds RT_apparatus_guard.spin2); for an apparatus probe
# (RT_apparatus_*), <stem>.control.expect must carry CONTROL in defines= and no other arm may; every
# defines= symbol must be one that an #ifdef, #ifndef, #elseifdef or #elseifndef line tests, in the
# source or in the framework (isp_rt_*.spin2, isp_bus_monitor, isp_stack_check, the driver); and
# every symbol a probe source tests that it does not #define itself must have an arm that defines
# it (SD_PINS_EXTERNAL, which --external passes, and names that begin with __ excepted). After each
# run, the log run_test.sh wrote must record that build: its BINARY line's src= the source, and its
# BUILD line's defines= exactly the arm's symbols (and SD_PINS_EXTERNAL with --external).
#
# THE KEYS EACH .expect STATES. Before anything runs, every line of every .expect that is not blank
# and not a '#' comment must be <key>=<value> with a key this file or rv_compare_expect reads
# (EXPECT_KEYS below), each key stated once; a key whose empty value means something (defines,
# scored_nothing, failed_tests, not_run) may be empty, every other must hold a value, and a needle
# key (lines, host_expect, host_clock) must hold at least one needle that is not empty, and no
# needle of only whitespace. One class of character is whitespace in every rule, [[:space:]]
# (space, tab, and the vertical tab, form feed and carriage return): a line of only those is blank,
# a value of only those is empty, a needle list of only those and '|' has nothing to find, and a
# needle of only those, between two '|' or at either end of the list, is refused. The comparators
# skip an empty needle and look for any other as it stands, so a needle of a space would be found
# in almost any log and one of a tab in almost none. A misspelled key, a second copy, a needle list
# with nothing to find or a needle of only whitespace would otherwise leave its check unmade, or
# fail it for nothing, while the arm still read as judged, so each is a failure (EXPECT).
# test_run_apparatus_keys.sh proves these rules.
#
# HOW IT JUDGES. Each run's log, the one run_test.sh names on its "Log file:" line, and its exit
# code go to rv_compare_expect, the function check_runner_verdicts.sh proves against canned logs.
# Three keys are judged here, beside it:
#   host_expect   text each of which ('|' separated) must appear in the host's own reading of the
#                 declaration (rv_scan_markers' RV_EXP_WHY, the reason run_test.sh prints after
#                 "(and: the transcript is not what the suite declared: ")
#   host_clock    the same for the host's clock rules (RV_CLK_WHY, printed after "(and: clock: ")
#   nonce_differs_from
#                 the name of an arm run earlier in this run whose log, like this one's, carries a
#                 "* PER-RUN NONCE: $XXXX_XXXX" line: the two nonces must both be found and differ, so
#                 a perRunNonce() that answered the same value in two runs fails; the mismatch says
#                 whether the other arm did not run before this one or ran and left no readable log
# Each of these is read from the run's own log with lib_verdict.sh's functions, so a host rule
# whose effect the framework's own failure would hide (the exit is 5 either way) is still shown
# to fire. app_host_checks() below makes the three, and test_run_apparatus_checks.sh proves it
# against canned logs, a failing and a holding one for each. One line is printed per run: MATCH,
# or MISMATCH with every disagreement. A probe source with no .expect for its probe build or for
# its control build is reported as MISSING, so a twin cannot drop out unnoticed.
#
# Every probe downloads to the P2. The filemap probe and the mount arms need a FAT32 card in the
# socket; the filemap probe writes three free clusters, three FAT cells per FAT and one root
# sector, and puts the cells and the sector back. The logger probe (RT_apparatus_logger) needs
# the socket EMPTY, since it drives SD write and erase frames on the bus, and a jumper from P61 to
# P55. It and its control are ALONE_ARMS: a run without --only skips them, so they run only when
# --only names them.
#
# Usage:  ./run_apparatus.sh [--list | --build-only | --seal DIR | --manifest FILE --manifest-md5 HEX] [--only NAME]... [--external] [--usb-dump] [-p DEV]
#   --list         print the command for every run and run nothing (no hardware is touched)
#   --build-only    build every run it would make, each source with its -D set, by run_test.sh's own
#                   --build-only (the one compile command, so nothing here can drift from it), and
#                   run and download nothing (no hardware is touched). Each command is echoed first.
#                   --compile-only is the same flag under its earlier name
#   --seal DIR      (container) as --build-only, and each build is sealed into DIR/manifest.tsv
#                   (tools/lib_seal.sh): built uncached through run_test.sh --build-only, a build the
#                   manifest holds not built again. Refused (exit 2) on a tree whose source or tools/
#                   hold uncommitted changes, or a manifest opened at another commit or compiler
#   --manifest FILE --manifest-md5 HEX
#                   (bench) run every arm from its sealed binary: run_test.sh --download-only with the
#                   row's md5 and the manifest's, and nothing is compiled. Before anything runs, the seal
#                   must pass lib_seal.sh's bench check (its md5 the one given, dirty=0, the single-driver
#                   gate, the tree's seal-scope commit with that scope clean in the working tree, so the
#                   framework digest a green run records is the framework the arms were built from) and
#                   hold every arm's row (the arm's source and its -D set, SD_PINS_EXTERNAL with
#                   --external), each binary its row's md5; otherwise nothing runs (exit 2)
#   --only          run only the .expect named NAME (its file name without .expect); repeatable. A
#                   NAME no .expect has is refused (exit 2) before anything runs
#   --external      pass --external to run_test.sh (the external SD header)
#   --usb-dump      pass -u to run_test.sh: pnut-term-ts also dumps the raw USB bytes, below its
#                   text decoding, so a run that emits non-text bytes keeps them exactly
#   -p, --plug DEV  the PropPlug every run downloads through ('pnut-term-ts -n' lists them), exported as
#                   P2_PLUG for run_test.sh; with neither, pnut-term-ts selects the device (one P2 attached)
# Each run's run_test.sh console is kept in logs/run_apparatus_<timestamp>/<NAME>.console.
# Exit: 0 every run matched its .expect, the roster and the .expect files agree, every .expect
#       states a consistent build in keys it knows and no twin is missing (--build-only: every
#       build compiled, and the same static checks hold); 1 a mismatch, an arm that did not
#       download on its run and on its retry, a roster, build or key
#       disagreement, a missing .expect or (--build-only) a build that did not compile; 2 cannot
#       run (not in tools/, no lib_verdict.sh, no .expect files, bad usage, an --only NAME no
#       .expect has, an arm whose nonce_differs_from names no arm or an arm that does not come
#       before it in the byte order, a --seal tree that cannot be sealed, a --manifest that is not
#       the tree's or lacks an arm). --seal exits as --build-only does.
#
# THE FRAMEWORK'S PROOF. A full run (no --only, not --list, not --build-only) records its outcome in
# logs/apparatus_green.txt against the digest of the framework's files (rv_framework_digest in
# lib_verdict.sh): green when every run matched and every static check held, red otherwise.
# A run that exits 2 has one of three causes (rv_exit2_cause in lib_verdict.sh): no log was written,
# the download did not complete, or the download completed and the log stops short of END_SESSION.
# The first two are infrastructure and not a framework result: the run is made once more with the
# identical command and the retry's result is the arm's (the RETRIED line names the first
# attempt's log). The third, a partial run, is a result: the program started and did not finish, so
# it is compared with its .expect as it stands and is never run again. An arm whose retry also
# exits 2 is reported as DOWNLOAD-FAILED and counted in its own word in the summary line (N
# download-failed), is not a mismatch, and keeps the run from being green: the framework has no
# result for that arm, so the stamp is red.
# run_regression.sh reads that record and says in its result line when the framework it ran on has
# no green run behind it.
#
# Kept bash 3.2 clean for macOS, as lib_verdict.sh is.

set +e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" != "tools" ]]; then
    echo "run_apparatus: REFUSING -- this script must sit in tools/, beside run_test.sh" >&2
    exit 2
fi
if ! . "$SCRIPT_DIR/lib_verdict.sh"; then
    echo "run_apparatus: REFUSING -- cannot source $SCRIPT_DIR/lib_verdict.sh" >&2
    exit 2
fi

# app_host_checks <log> <expect file> <run directory> -- the three keys judged here (HOW IT JUDGES
# above), on one run's readable log: host_expect against rv_scan_markers' RV_EXP_WHY, host_clock
# against its RV_CLK_WHY, and nonce_differs_from against the log of the arm it names, which that
# arm's <name>.logpath in the run directory points to. A key the .expect does not state is not
# judged. Sets APP_HOST_DIFF to every disagreement, '; ' separated, or to nothing when every stated
# key holds.
app_host_checks() {
    local log="$1" exp="$2" run_dir="$3" want needle other line nonce_re this_nonce other_nonce other_log other_ran
    local -a needles
    APP_HOST_DIFF=""
    rv_scan_markers "$log"
    if want="$(rv_expect_get "$exp" host_expect)"; then
        IFS='|' read -r -a needles <<< "$want" || true
        for needle in "${needles[@]}"; do
            [[ -n "$needle" ]] || continue
            if [[ "$RV_EXP_WHY" != *"$needle"* ]]; then
                APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }host_expect: not found [$needle] in [$RV_EXP_WHY]"
            fi
        done
    fi
    if want="$(rv_expect_get "$exp" host_clock)"; then
        IFS='|' read -r -a needles <<< "$want" || true
        for needle in "${needles[@]}"; do
            [[ -n "$needle" ]] || continue
            if [[ "$RV_CLK_WHY" != *"$needle"* ]]; then
                APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }host_clock: not found [$needle] in [$RV_CLK_WHY]"
            fi
        done
    fi
    if other="$(rv_expect_get "$exp" nonce_differs_from)"; then
        nonce_re='\* PER-RUN NONCE: (\$[0-9A-F]{4}_[0-9A-F]{4})'
        this_nonce=""
        other_nonce=""
        other_log=""
        other_ran=false                               # a .logpath is written for every arm that runs, a log or none
        if [[ -r "$run_dir/$other.logpath" ]]; then
            other_ran=true
            other_log="$(head -1 "$run_dir/$other.logpath")"
        fi
        # Read from the cleaned text, where a line the capture split at a timestamp is whole.
        _rv_clean "$log"
        line="$(printf '%s\n' "$RV_CLEAN_TEXT" | LC_ALL=C grep -aoE -- "$nonce_re" | tail -1)"
        [[ "$line" =~ $nonce_re ]] && this_nonce="${BASH_REMATCH[1]}"
        if [[ -n "$other_log" && -r "$other_log" ]]; then
            _rv_clean "$other_log"
            line="$(printf '%s\n' "$RV_CLEAN_TEXT" | LC_ALL=C grep -aoE -- "$nonce_re" | tail -1)"
            [[ "$line" =~ $nonce_re ]] && other_nonce="${BASH_REMATCH[1]}"
        fi
        if [[ "$other_ran" != true ]]; then
            APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }nonce_differs_from: $other did not run before this arm in this run, so there is no nonce to compare"
        elif [[ -z "$other_log" || ! -r "$other_log" ]]; then
            APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }nonce_differs_from: $other ran and left no readable log${other_log:+ ($other_log)}, so there is no nonce to compare"
        elif [[ -z "$this_nonce" || -z "$other_nonce" ]]; then
            APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }nonce_differs_from: a PER-RUN NONCE line is missing (this run [$this_nonce], $other [$other_nonce])"
        elif [[ "$this_nonce" == "$other_nonce" ]]; then
            APP_HOST_DIFF="${APP_HOST_DIFF}${APP_HOST_DIFF:+; }nonce_differs_from: this run's nonce $this_nonce is $other's: two runs gave the same nonce"
        fi
    fi
    return 0
}

# app_arm_list <directory> -- sets APP_ARMS to the name of every .expect in the directory (its file
# name without .expect), in byte order (LC_ALL=C), which is the same on every host. A shell glob
# follows the locale's collation instead, which may differ between hosts: the file times of a bench
# run show RT_apparatus_helpers.nonce_rerun_same ran before nonce_rerun. Every loop over the arms
# walks this one list, made once.
app_arm_list() {
    local f
    APP_ARMS=()
    while IFS= read -r f; do
        [[ -n "$f" ]] && APP_ARMS+=("${f%.expect}")
    done <<< "$(cd "$1" 2>/dev/null && LC_ALL=C ls | LC_ALL=C grep '\.expect$' | LC_ALL=C sort)"
    return 0
}

# app_check_arm_order <directory> -- an arm whose nonce_differs_from names another arm of APP_ARMS
# must come after that arm in the list, and must name an arm. Prints a line naming both arms and
# returns 1 for the first that names no arm, or whose named arm does not come before it; prints
# nothing and returns 0 otherwise.
app_check_arm_order() {
    local name other seen=" " all=" "
    [[ ${#APP_ARMS[@]} -gt 0 ]] && all=" ${APP_ARMS[*]} "
    for name in ${APP_ARMS[@]+"${APP_ARMS[@]}"}; do
        if other="$(rv_expect_get "$1/$name.expect" nonce_differs_from)" && [[ -n "$other" ]]; then
            if [[ "$all" != *" $other "* ]]; then
                echo "$name has nonce_differs_from=$other, which names no arm: there is no $other.expect"
                return 1
            fi
            if [[ "$seen" != *" $other "* ]]; then
                echo "$name has nonce_differs_from=$other, but $other does not come before $name in the byte order the arms run in; an arm must come after the arm its nonce is compared with"
                return 1
            fi
        fi
        seen="$seen$name "
    done
    return 0
}

# app_console_log <console> -- prints the log path on the console's last "Log file:" line, colour
# codes removed, or nothing.
app_console_log() {
    local esc=$'\033'
    sed "s/${esc}\[[0-9;]*m//g" "$1" | sed -n 's/^Log file: //p' | tail -1
}

# app_run_cmd <console> <command>... -- runs one arm's command with its console in <console>. An
# exit of RV_EXIT_NO_DOWNLOAD has three causes (rv_exit2_cause in lib_verdict.sh): no-log and
# download-incomplete mean the program never reached the P2 (the board or the link, not the
# framework's verdict) and the identical command is run once more; partial-run means it downloaded,
# started and stopped short of END_SESSION, which is a result and is never run again.
# Sets APP_RC to the exit of the run that counts (the retry's when there was one), APP_RETRIED to 1
# when there was a retry, and APP_FIRST_CAUSE to the first run's cause when it exited
# RV_EXIT_NO_DOWNLOAD and APP_FIRST_LOG to that run's log. APP_NO_RESULT is 1 when the retry also
# exited RV_EXIT_NO_DOWNLOAD without being a partial run: the arm has no result. The first
# attempt's console is kept beside the second's as <console>.first-attempt. Every other exit is
# run once. It always returns 0: the arm's exit is APP_RC, never the function's status.
app_run_cmd() {
    local console="$1"
    shift
    APP_RETRIED=0
    APP_FIRST_CAUSE=""
    APP_FIRST_LOG=""
    APP_LAST_LOG=""
    APP_NO_RESULT=0
    "$@" </dev/null >"$console" 2>&1
    APP_RC=$?
    if [[ $APP_RC -eq $RV_EXIT_NO_DOWNLOAD ]]; then
        APP_FIRST_LOG="$(app_console_log "$console")"
        APP_FIRST_CAUSE="$(rv_exit2_cause "$APP_FIRST_LOG")"
    fi
    if [[ $APP_RC -eq $RV_EXIT_NO_DOWNLOAD && "$APP_FIRST_CAUSE" != "partial-run" ]]; then
        APP_RETRIED=1
        mv -f "$console" "$console.first-attempt"
        "$@" </dev/null >"$console" 2>&1
        APP_RC=$?
        if [[ $APP_RC -eq $RV_EXIT_NO_DOWNLOAD ]]; then
            APP_LAST_LOG="$(app_console_log "$console")"
            [[ "$(rv_exit2_cause "$APP_LAST_LOG")" != "partial-run" ]] && APP_NO_RESULT=1
        fi
    fi
    return 0
}

# app_arm_run <name> <console> <.expect> <command>... -- app_run_cmd, then, unless the arm has no
# result, the arm's exit and log compared with its .expect (rv_compare_expect) once, after the
# retry and never before it. Sets what app_run_cmd sets, and APP_ARM_LOG (the log of the run that
# counts), APP_ARM_DIFF (empty when the comparison held) and APP_ARM_GOT. An arm with no result
# (APP_NO_RESULT) is reported as DOWNLOAD-FAILED, not compared; a retried arm that has one is
# reported as RETRIED.
app_arm_run() {
    local name="$1" console="$2" exp="$3"
    shift 3
    app_run_cmd "$console" "$@"
    APP_ARM_LOG="$(app_console_log "$console")"
    APP_ARM_DIFF=""
    APP_ARM_GOT=""
    if [[ $APP_NO_RESULT -eq 1 ]]; then
        # Never downloaded (no log, or a download that did not complete), twice: the board or the
        # link, not a result the framework gave. It is not a mismatch and not a match, and the
        # run is not green.
        echo "DOWNLOAD-FAILED $name: run_test.sh exit $APP_RC on the run ($APP_FIRST_CAUSE) and on its one retry; no result${APP_ARM_LOG:+ (log $APP_ARM_LOG)}${APP_FIRST_LOG:+ (log of the first attempt $APP_FIRST_LOG)}"
        return 0
    fi
    if [[ $APP_RETRIED -eq 1 ]]; then
        echo "RETRIED  $name: the first run exited $RV_EXIT_NO_DOWNLOAD ($APP_FIRST_CAUSE: the program never reached the P2); the identical command was run again and its result is the arm's (console of the first attempt: $console.first-attempt${APP_FIRST_LOG:+, its log $APP_FIRST_LOG})"
    fi
    if ! rv_compare_expect "$APP_ARM_LOG" "$exp" "$APP_RC"; then
        APP_ARM_DIFF="$RV_CMP_DIFF"
    fi
    APP_ARM_GOT="$RV_CMP_GOT"
    return 0
}

# Sourced (test_run_apparatus_checks.sh sources it to prove app_host_checks), the file stops here:
# the functions above are defined, and nothing is checked, built or run.
[[ "${BASH_SOURCE[0]}" != "$0" ]] && return 0

cd "$SCRIPT_DIR" || exit 2

APP_REL="../src/regression-tests/apparatus"           # relative to tools/, as run_test.sh takes it
LIST_ONLY=false
COMPILE_ONLY=false
EXTERNAL=false
USB_DUMP=false
ONLY=()
SEAL_DIR=""         # --seal: the seal the builds go into
SEAL_MANIFEST=""    # --manifest: the seal the runs download from
SEAL_MANIFEST_MD5="" # --manifest-md5: the md5 the sheet gives that manifest

# THE ROSTER: every arm of the apparatus, by its .expect name, one per line.
APPARATUS_ROSTER='
RT_apparatus_busmon
RT_apparatus_busmon.control
RT_apparatus_busmon.lost_at_launch
RT_apparatus_busmon.lost_at_wait
RT_apparatus_clockdecl
RT_apparatus_clockdecl.before_suite
RT_apparatus_clockdecl.build_clock
RT_apparatus_clockdecl.control
RT_apparatus_clockdecl.held_free
RT_apparatus_clockdecl.held_idle
RT_apparatus_clockdecl.held_ok
RT_apparatus_clockdecl.late
RT_apparatus_clockdecl.unseen
RT_apparatus_clockdecl.wrong_cog
RT_apparatus_clockdecl.zero
RT_apparatus_clockprobe
RT_apparatus_clockprobe.control
RT_apparatus_cogs
RT_apparatus_cogs.control
RT_apparatus_cogs.helper_left
RT_apparatus_cogs.left_ended
RT_apparatus_cogs.left_noted
RT_apparatus_cogs.left_noted_failed
RT_apparatus_cogs.left_refused
RT_apparatus_cogs.left_refused_failed
RT_apparatus_cogs.left_refused_running
RT_apparatus_cogs.left_relaunched
RT_apparatus_cogs.left_suite_stopped
RT_apparatus_cogs.no_observer
RT_apparatus_cogs.suite_lingers
RT_apparatus_declare
RT_apparatus_declare.control
RT_apparatus_declare.listed_asserts_high
RT_apparatus_declare.listed_asserts_neg
RT_apparatus_declare.listed_bare_high
RT_apparatus_declare.listed_bare_neg
RT_apparatus_declare.listed_full
RT_apparatus_declare.listed_max_high
RT_apparatus_declare.listed_min_neg
RT_apparatus_declare.listed_off_list
RT_apparatus_declare.suite_alt_high
RT_apparatus_declare.suite_alt_same
RT_apparatus_declare.suite_checks_neg
RT_apparatus_declare.suite_code_high
RT_apparatus_declare.suite_code_zero
RT_apparatus_declare.suite_descending
RT_apparatus_declare.suite_duplicate
RT_apparatus_declare.suite_past_track
RT_apparatus_declare.suite_test_past
RT_apparatus_declare.suite_test_zero
RT_apparatus_declare.suite_zero_tests
RT_apparatus_expect
RT_apparatus_expect.all_not_run
RT_apparatus_expect.alt_code
RT_apparatus_expect.alt_code_other
RT_apparatus_expect.assert_swap
RT_apparatus_expect.bad_needs
RT_apparatus_expect.bad_needs_code
RT_apparatus_expect.build_by_premise
RT_apparatus_expect.build_no_symbol
RT_apparatus_expect.build_symbol
RT_apparatus_expect.build_symbol_present
RT_apparatus_expect.clock_end
RT_apparatus_expect.control
RT_apparatus_expect.empty_records
RT_apparatus_expect.extra_record
RT_apparatus_expect.extra_test
RT_apparatus_expect.late_count
RT_apparatus_expect.listed_assert
RT_apparatus_expect.listed_count
RT_apparatus_expect.listed_inverted
RT_apparatus_expect.listed_twice
RT_apparatus_expect.listed_undeclared
RT_apparatus_expect.needs_card_has
RT_apparatus_expect.needs_mismatch
RT_apparatus_expect.notecard_bad_mask
RT_apparatus_expect.notecard_conflict
RT_apparatus_expect.premise
RT_apparatus_expect.premise_by_build
RT_apparatus_expect.premise_missing
RT_apparatus_expect.premise_refused
RT_apparatus_expect.premise_refused_bits
RT_apparatus_expect.premise_refused_high
RT_apparatus_expect.premise_refused_zero
RT_apparatus_expect.premise_wrong_code
RT_apparatus_expect.records
RT_apparatus_expect.records_refused
RT_apparatus_expect.scores_neg
RT_apparatus_expect.scores_neg_bare
RT_apparatus_expect.short_record
RT_apparatus_expect.skip_family
RT_apparatus_expect.unbalanced_records
RT_apparatus_expect.undeclared
RT_apparatus_expect.unnamed_entry
RT_apparatus_expect.unnamed_not_run
RT_apparatus_expect.zero_tests
RT_apparatus_filemap
RT_apparatus_filemap.control
RT_apparatus_filemap.restore_skip
RT_apparatus_filemap.stamp_off
RT_apparatus_guard
RT_apparatus_guard.control
RT_apparatus_hang_b
RT_apparatus_hang_b.control
RT_apparatus_hang_b.resume
RT_apparatus_hang_c
RT_apparatus_hang_c.control
RT_apparatus_hang_kinds
RT_apparatus_hang_kinds.cog_dead_cut
RT_apparatus_hang_kinds.control
RT_apparatus_hang_kinds.frozen
RT_apparatus_hang_kinds.guard_zero
RT_apparatus_hang_kinds.silence
RT_apparatus_helpers
RT_apparatus_helpers.control
RT_apparatus_helpers.early_sub
RT_apparatus_helpers.empty_match
RT_apparatus_helpers.left_answer
RT_apparatus_helpers.nonce_rerun
RT_apparatus_helpers.nonce_rerun_same
RT_apparatus_helpers.self_match
RT_apparatus_identity
RT_apparatus_identity.balanced
RT_apparatus_identity.control
RT_apparatus_logger
RT_apparatus_logger.control
RT_apparatus_notrun
RT_apparatus_notrun.control
RT_apparatus_observer
RT_apparatus_observer.arrays_refused
RT_apparatus_observer.control
RT_apparatus_observer.foreign
RT_apparatus_observer.helper_launch_no_reg
RT_apparatus_observer.helper_launch_no_stack
RT_apparatus_observer.helper_reregister
RT_apparatus_observer.helper_unregistered
RT_apparatus_observer.helper_unreported
RT_apparatus_observer.late_wipe
RT_apparatus_observer.late_wipe_quiet
RT_apparatus_observer.launch_fail
RT_apparatus_observer.suite_dies
RT_apparatus_observer.suite_full
RT_apparatus_observer.suite_guard
RT_apparatus_observer.suite_unused
RT_apparatus_observer.worker_overflow
RT_apparatus_observer.worker_sat
RT_apparatus_observer.worker_sat_no_size
RT_apparatus_oracle
RT_apparatus_oracle.control
RT_apparatus_oracle.drop_expect
RT_apparatus_oracle.wrong_answer
RT_apparatus_require_setup
RT_apparatus_require_setup.control
RT_apparatus_scoring
RT_apparatus_scoring.control
RT_apparatus_shortfall
RT_apparatus_shortfall.control
RT_apparatus_stack
RT_apparatus_stack.control
RT_apparatus_timeout
RT_apparatus_timeout.control
RT_apparatus_tracking
RT_apparatus_tracking.control
RT_apparatus_tracking.past_map
RT_apparatus_watch
RT_apparatus_watch.control
RT_apparatus_watch.foreign_cog
RT_apparatus_watch.foreign_summary
SD_RT_mount_tests.cogmap_neg
SD_RT_mount_tests.control
SD_RT_mount_tests.stack_neg
'

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)         LIST_ONLY=true; shift ;;
        --build-only|--compile-only) COMPILE_ONLY=true; shift ;;
        --seal)
            if [[ -z "${2:-}" || "$2" == -* ]]; then echo "run_apparatus: --seal needs the seal directory" >&2; exit 2; fi
            COMPILE_ONLY=true; SEAL_DIR="$2"; shift 2 ;;
        --manifest)
            if [[ -z "${2:-}" || "$2" == -* ]]; then echo "run_apparatus: --manifest needs the seal's manifest.tsv" >&2; exit 2; fi
            SEAL_MANIFEST="$2"; shift 2 ;;
        --manifest-md5)
            if [[ ! "${2:-}" =~ ^[0-9a-fA-F]{32}$ ]]; then echo "run_apparatus: --manifest-md5 needs the manifest's md5, 32 hex digits" >&2; exit 2; fi
            SEAL_MANIFEST_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"; shift 2 ;;
        --only)
            if [[ -z "${2:-}" ]]; then echo "run_apparatus: --only needs a name" >&2; exit 2; fi
            ONLY+=("$2"); shift 2 ;;
        --external)     EXTERNAL=true; shift ;;
        --usb-dump)     USB_DUMP=true; shift ;;
        -p|--plug)
            # The PropPlug every run downloads through: exported as P2_PLUG, which run_test.sh reads.
            if [[ -z "${2:-}" || "$2" == -* || "$2" =~ [[:space:]] ]]; then
                echo "run_apparatus: $1 needs the PropPlug device, one word as 'pnut-term-ts -n' lists it" >&2; exit 2
            fi
            export P2_PLUG="$2"; shift 2 ;;
        -h|--help)      sed -n '2,/^$/p' "$0"; exit 0 ;;     # the header, to its first blank line
        *)              echo "run_apparatus: unknown option: $1" >&2; exit 2 ;;
    esac
done
if [[ "$LIST_ONLY" == true && "$COMPILE_ONLY" == true ]]; then
    echo "run_apparatus: --list and --build-only are exclusive" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" && "$COMPILE_ONLY" == true ]]; then
    echo "run_apparatus: --manifest runs sealed binaries, and --build-only and --seal build; give one" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" && -z "$SEAL_MANIFEST_MD5" ]]; then
    echo "run_apparatus: --manifest needs --manifest-md5 <hex>, the sheet's md5 of the manifest" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST_MD5" && -z "$SEAL_MANIFEST" ]]; then
    echo "run_apparatus: --manifest-md5 pins a --manifest, and none is given" >&2
    exit 2
fi

PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# The sealed binaries (tools/lib_seal.sh): a --seal build goes into the seal, a --manifest run downloads from it.
if [[ -n "$SEAL_DIR" || -n "$SEAL_MANIFEST" ]]; then
    if ! . "$SCRIPT_DIR/lib_seal.sh"; then
        echo "run_apparatus: REFUSING -- cannot source $SCRIPT_DIR/lib_seal.sh" >&2
        exit 2
    fi
fi
if [[ -n "$SEAL_DIR" ]]; then
    mkdir -p "$SEAL_DIR" && SEAL_DIR="$(cd "$SEAL_DIR" && pwd)"
    if ! seal_open "$SEAL_DIR" "$PROJECT_ROOT"; then
        echo "run_apparatus: REFUSING TO SEAL -- $SEAL_WHY" >&2
        exit 2
    fi
fi
if [[ -n "$SEAL_MANIFEST" ]]; then
    [[ -f "$SEAL_MANIFEST" ]] && SEAL_MANIFEST="$(cd "$(dirname "$SEAL_MANIFEST")" && pwd)/$(basename "$SEAL_MANIFEST")"
    if ! seal_bench_check "$SEAL_MANIFEST" "$PROJECT_ROOT" "$SEAL_MANIFEST_MD5"; then
        echo "run_apparatus: REFUSING -- the seal cannot be run here: $SEAL_WHY" >&2
        exit 2
    fi
fi

# app_sealed <source, relative to tools/> <defines> -- with --manifest, the arm's sealed binary into lib_seal.sh's
# SEAL_ variables: the row of that source and -D set (SD_PINS_EXTERNAL too with --external), its binary the row's md5.
# 1 with SEAL_WHY when there is none.
app_sealed() {
    local rel d words=""
    seal_src_rel_set "$PROJECT_ROOT" "$1" || return 1
    rel="$SEAL_REL"
    for d in $2; do
        words="$words -D $d"
    done
    [[ "$EXTERNAL" == true ]] && words="$words --external"
    seal_find_words "$SEAL_MANIFEST" "$rel" "$words" || return 1
    if [[ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
        SEAL_WHY="$SEAL_BIN does not have its row's md5"
        return 1
    fi
    return 0
}

# compile_build <source, relative to tools/> <defines> -- echoes the command, then builds the source
# with run_test.sh --build-only: the compile command, the include paths and the cache choice are
# run_test.sh's own, and nothing is downloaded. Returns 0 when it exits 0, 1 otherwise; prints the
# build's output only on a failure, and on success the one BUILD-ONLY line (path and md5).
compile_build() {
    local d out rc words=""
    local -a bcmd=(./run_test.sh "$1" --build-only)
    for d in $2; do
        bcmd+=(-D "$d")
        words="$words -D $d"
    done
    [[ "$EXTERNAL" == true ]] && bcmd+=(--external) && words="$words --external"
    echo "+ ${bcmd[*]}"
    if [[ -n "$SEAL_DIR" ]]; then
        # The same build, through lib_seal.sh's seal_add, which runs this run_test.sh --build-only uncached.
        if seal_add "$SEAL_DIR" "$PROJECT_ROOT" "$SCRIPT_DIR/run_test.sh" "$1" - $words; then
            return 0
        fi
        echo "    NOT SEALED: $SEAL_WHY"
        return 1
    fi
    out="$("${bcmd[@]}" </dev/null 2>&1)"
    rc=$?
    if [[ $rc -ne 0 ]]; then
        printf '%s\n' "$out" | sed 's/^/    /'
        return 1
    fi
    printf '%s\n' "$out" | sed -n 's/^BUILD-ONLY: /    BUILD-ONLY: /p'
    return 0
}

if ! ls "$APP_REL"/*.expect >/dev/null 2>&1; then
    echo "run_apparatus: REFUSING -- no .expect files in $APP_REL (finding none means the path is wrong)" >&2
    exit 2
fi

# A name --only gives that no .expect has would run nothing and read as a pass: refused first.
for n in ${ONLY[@]+"${ONLY[@]}"}; do
    if [[ ! -f "$APP_REL/$n.expect" ]]; then
        echo "run_apparatus: REFUSING -- --only $n: no $n.expect in $APP_REL" >&2
        exit 2
    fi
done

# The one byte-order list of arms every loop below walks, and the order the nonce comparisons need.
app_arm_list "$APP_REL"
if ! order_msg="$(app_check_arm_order "$APP_REL")"; then
    echo "run_apparatus: REFUSING -- $order_msg" >&2
    exit 2
fi

# ALONE_ARMS -- arms a run without --only never makes: each needs the bench set up for it alone,
# and run in a full pass it would act on the card the other arms need. The logger probe and its
# control drive SD write and erase frames on the bus, so they need the socket EMPTY and the P61 to
# P55 jumper fitted. They are still on the roster, and a full run's proof does not cover them.
ALONE_ARMS=(RT_apparatus_logger RT_apparatus_logger.control)

# is_alone <name> -- true when <name> is one of ALONE_ARMS.
is_alone() {
    local n
    for n in "${ALONE_ARMS[@]}"; do
        [[ "$n" == "$1" ]] && return 0
    done
    return 1
}

# wanted <name> -- true when --only names this run, or when --only was not given and the arm is
# not one of ALONE_ARMS.
wanted() {
    local n
    if [[ ${#ONLY[@]} -eq 0 ]]; then
        is_alone "$1" && return 1
        return 0
    fi
    for n in "${ONLY[@]}"; do
        [[ "$n" == "$1" ]] && return 0
    done
    return 1
}

# _app_words_sorted <words> -- the words, sorted and unique, one space between.
_app_words_sorted() {
    local w out=""
    for w in $(printf '%s\n' $1 | LC_ALL=C sort -u); do
        out="${out}${out:+ }$w"
    done
    printf '%s' "$out"
}

# _app_has_word <word> <words> -- true when the word is one of the words.
_app_has_word() {
    local w
    for w in $2; do
        [[ "$w" == "$1" ]] && return 0
    done
    return 1
}

# _app_tested_symbols <file>... -- every symbol an #ifdef, #ifndef, #elseifdef or #elseifndef line
# of the files tests, one per line.
_app_tested_symbols() {
    LC_ALL=C sed -n -E 's/^[[:space:]]*#(ifdef|ifndef|elseifdef|elseifndef)[[:space:]]+([A-Za-z_][A-Za-z0-9_]*).*/\2/p' "$@" 2>/dev/null | LC_ALL=C sort -u
}

# _app_defined_symbols <file> -- every symbol a #define line of the file defines, one per line.
_app_defined_symbols() {
    LC_ALL=C sed -n -E 's/^[[:space:]]*#define[[:space:]]+([A-Za-z_][A-Za-z0-9_]*).*/\1/p' "$1" 2>/dev/null | LC_ALL=C sort -u
}

# _app_source_rel_root <source, relative to the apparatus directory> -- the path run_test.sh
# writes on its BINARY line as src=: the source relative to the project root, ".." resolved.
_app_source_rel_root() {
    local dir abs
    dir="$(cd "$APP_REL/$(dirname "$1")" 2>/dev/null && pwd)" || return 1
    abs="$dir/$(basename "$1")"
    printf '%s' "${abs#"$PROJECT_ROOT/"}"
}

OUT_DIR="$SCRIPT_DIR/logs/run_apparatus_$(date +%y%m%d-%H%M%S)"
if [[ "$LIST_ONLY" == false && "$COMPILE_ONLY" == false ]]; then
    mkdir -p "$OUT_DIR" || { echo "run_apparatus: cannot make $OUT_DIR" >&2; exit 2; }
fi

TOTAL=0; MATCHED=0; FAILED=0; COMPILED=0; DLFAILED=0
# The framework revision the runs below are made on, taken before the first of them: an edit made
# while they run must not be recorded as proven.
FRAMEWORK_DIGEST="$(rv_framework_digest "$PROJECT_ROOT")"

# Every probe source must have both builds stated.
for src in "$APP_REL"/RT_apparatus_*.spin2; do
    [[ -e "$src" ]] || continue
    base="$(basename "$src" .spin2)"
    for twin in "$base" "$base.control"; do
        if [[ ! -f "$APP_REL/$twin.expect" ]]; then
            echo "MISSING  $twin.expect: $base.spin2 has no expectation for this build"
            FAILED=$((FAILED + 1))
        fi
    done
done

# The roster and the .expect files must name the same arms.
for name in $APPARATUS_ROSTER; do
    if [[ ! -f "$APP_REL/$name.expect" ]]; then
        echo "ROSTER   $name.expect is on the roster and is not in $APP_REL"
        FAILED=$((FAILED + 1))
    fi
done
for name in "${APP_ARMS[@]}"; do
    exp="$APP_REL/$name.expect"
    if ! _app_has_word "$name" "$APPARATUS_ROSTER"; then
        echo "ROSTER   $name.expect is in $APP_REL and not on the roster in run_apparatus.sh"
        FAILED=$((FAILED + 1))
    fi
done

# Every .expect states its facts in keys that are read: the checks THE KEYS EACH .expect STATES names.
EXPECT_KEYS="source defines timeout silence rt_exit totals bad_counts scored_nothing failed_tests not_run hang oracle lines host_expect host_clock nonce_differs_from"
EXPECT_KEYS_MAY_BE_EMPTY="defines scored_nothing failed_tests not_run"
EXPECT_KEYS_NEEDLES="lines host_expect host_clock"
for name in "${APP_ARMS[@]}"; do
    exp="$APP_REL/$name.expect"
    keys_seen=""
    while IFS= read -r line || [[ -n "$line" ]]; do
        line="${line%$'\r'}"                          # as rv_expect_get reads it
        case "$line" in
            "#"*) continue ;;
        esac
        [[ -z "${line//[[:space:]]/}" ]] && continue  # blank: empty, or [[:space:]] only, which rv_expect_get reads as no key
        if [[ "$line" != *=* ]]; then
            echo "EXPECT   $name: the line [$line] is neither a '#' comment nor <key>=<value>"
            FAILED=$((FAILED + 1))
            continue
        fi
        key="${line%%=*}"
        value="${line#*=}"
        if ! _app_has_word "$key" "$EXPECT_KEYS"; then
            echo "EXPECT   $name: unknown key [$key]; the keys read are: $EXPECT_KEYS"
            FAILED=$((FAILED + 1))
        elif _app_has_word "$key" "$keys_seen"; then
            echo "EXPECT   $name: $key= is stated twice, and only the first is read"
            FAILED=$((FAILED + 1))
        else
            keys_seen="$keys_seen $key"
            if [[ -z "${value//[[:space:]]/}" ]] && ! _app_has_word "$key" "$EXPECT_KEYS_MAY_BE_EMPTY"; then
                echo "EXPECT   $name: $key= is stated with no value"
                FAILED=$((FAILED + 1))
            elif _app_has_word "$key" "$EXPECT_KEYS_NEEDLES" && [[ -z "${value//[|[:space:]]/}" ]]; then
                echo "EXPECT   $name: $key= is stated with nothing to find"
                FAILED=$((FAILED + 1))
            elif _app_has_word "$key" "$EXPECT_KEYS_NEEDLES"; then
                # Split as the comparators split it: they skip an empty needle and look for any other as it stands.
                IFS='|' read -r -a key_needles <<< "$value" || true
                for key_needle in "${key_needles[@]}"; do
                    if [[ -n "$key_needle" && -z "${key_needle//[[:space:]]/}" ]]; then
                        echo "EXPECT   $name: $key= holds a needle of only whitespace, which would be looked for as it stands"
                        FAILED=$((FAILED + 1))
                        break
                    fi
                done
            fi
        fi
    done < "$exp"
done

# Every .expect states a build its source can be: the checks THE BUILD EACH .expect STATES names.
FRAMEWORK_SYMBOLS="$(_app_tested_symbols "$PROJECT_ROOT"/src/regression-tests/isp_rt_*.spin2 \
                         "$PROJECT_ROOT"/src/regression-tests/isp_bus_monitor.spin2 \
                         "$PROJECT_ROOT"/src/isp_stack_check.spin2 \
                         "$PROJECT_ROOT"/src/micro_sd_fat32_fs.spin2)"
ARMED_SYMBOLS=""                                      # "<source>:<symbol>" for every symbol an arm defines
for name in "${APP_ARMS[@]}"; do
    exp="$APP_REL/$name.expect"
    stem="${name%%.*}"
    source_rel="$(rv_expect_get "$exp" source)" || source_rel=""
    defines="$(rv_expect_get "$exp" defines)" || defines=""
    if [[ -z "$source_rel" || ! -f "$APP_REL/$source_rel" ]]; then
        continue                                      # reported where the arm is run or built
    fi
    if [[ "$(basename "$source_rel" .spin2)" != "$stem" ]]; then
        echo "BUILD    $name: source=$source_rel, and an arm named $stem.* builds $stem.spin2"
        FAILED=$((FAILED + 1))
    fi
    case "$stem" in
        RT_apparatus_*)
            if [[ "$name" == "$stem.control" ]]; then
                if ! _app_has_word CONTROL "$defines"; then
                    echo "BUILD    $name: a control twin, and its defines= ($defines) does not carry CONTROL"
                    FAILED=$((FAILED + 1))
                fi
            elif _app_has_word CONTROL "$defines"; then
                echo "BUILD    $name: not the control twin, and its defines= carries CONTROL"
                FAILED=$((FAILED + 1))
            fi
            ;;
    esac
    source_symbols="$(_app_tested_symbols "$APP_REL/$source_rel")"
    for d in $defines; do
        ARMED_SYMBOLS="$ARMED_SYMBOLS $source_rel:$d"
        if ! _app_has_word "$d" "$source_symbols $FRAMEWORK_SYMBOLS"; then
            echo "BUILD    $name: defines= names $d, which no #ifdef of $source_rel or of the framework tests"
            FAILED=$((FAILED + 1))
        fi
    done
done
for src in "$APP_REL"/RT_apparatus_*.spin2; do
    [[ -e "$src" ]] || continue
    source_rel="$(basename "$src")"
    local_symbols="$(_app_defined_symbols "$src")"
    for sym in $(_app_tested_symbols "$src"); do
        case "$sym" in
            __*|SD_PINS_EXTERNAL) continue ;;
        esac
        _app_has_word "$sym" "$local_symbols" && continue
        if ! _app_has_word "$source_rel:$sym" "$ARMED_SYMBOLS"; then
            echo "BUILD    $source_rel tests $sym, and no .expect builds it with -D $sym"
            FAILED=$((FAILED + 1))
        fi
    done
done

# --manifest: every arm this run makes has its sealed binary, or nothing runs.
if [[ -n "$SEAL_MANIFEST" ]]; then
    sealed_missing=0
    for name in "${APP_ARMS[@]}"; do
        wanted "$name" || continue
        exp="$APP_REL/$name.expect"
        source_rel="$(rv_expect_get "$exp" source)" || source_rel=""
        defines="$(rv_expect_get "$exp" defines)" || defines=""
        [[ -n "$source_rel" && -f "$APP_REL/$source_rel" ]] || continue     # reported where the arm is run
        if ! app_sealed "$APP_REL/$source_rel" "$defines"; then
            echo "SEALED   $name: no sealed binary in $SEAL_MANIFEST ($SEAL_WHY)"
            sealed_missing=$((sealed_missing + 1))
        fi
    done
    if [[ $sealed_missing -gt 0 ]]; then
        echo "run_apparatus: REFUSING -- $sealed_missing arm(s) have no sealed binary; seal them with ./run_apparatus.sh --seal <dir>; nothing ran" >&2
        exit 2
    fi
    echo "run_apparatus: every arm's binary is sealed in $SEAL_MANIFEST (head ${SEAL_HEAD:0:7}, pnut-ts $SEAL_PNUT); nothing is compiled"
fi

for name in "${APP_ARMS[@]}"; do
    exp="$APP_REL/$name.expect"
    wanted "$name" || continue
    TOTAL=$((TOTAL + 1))
    if ! source_rel="$(rv_expect_get "$exp" source)" || [[ ! -f "$APP_REL/$source_rel" ]]; then
        echo "MISMATCH $name: source= names no file in $APP_REL"
        FAILED=$((FAILED + 1))
        continue
    fi
    defines="$(rv_expect_get "$exp" defines)" || defines=""
    timeout="$(rv_expect_get "$exp" timeout)" || timeout=60
    silence="$(rv_expect_get "$exp" silence)" || silence=""

    if [[ -n "$SEAL_MANIFEST" ]]; then
        # The arm's sealed binary (the check above found every arm's row before the first ran).
        if ! app_sealed "$APP_REL/$source_rel" "$defines"; then
            echo "MISMATCH $name: no sealed binary ($SEAL_WHY)"
            FAILED=$((FAILED + 1))
            continue
        fi
        cmd=(./run_test.sh --download-only "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$SEAL_MANIFEST_MD5" -t "$timeout")
    else
        cmd=(./run_test.sh "$APP_REL/$source_rel" -t "$timeout")
    fi
    if [[ -n "$silence" ]]; then
        cmd+=(--silence "$silence")
    fi
    if [[ -z "$SEAL_MANIFEST" ]]; then
        for d in $defines; do
            cmd+=(-D "$d")
        done
        if [[ "$EXTERNAL" == true ]]; then
            cmd+=(--external)
        fi
    fi
    if [[ "$USB_DUMP" == true ]]; then
        cmd+=(-u)
    fi
    if [[ "$COMPILE_ONLY" == true ]]; then
        echo "build $name (the compile step of: ${cmd[*]})"
        if compile_build "$APP_REL/$source_rel" "$defines"; then
            echo "COMPILED $name"
            COMPILED=$((COMPILED + 1))
        else
            echo "COMPILE FAILED $name"
            FAILED=$((FAILED + 1))
        fi
        continue
    fi
    echo "+ ${cmd[*]}"
    if [[ "$LIST_ONLY" == true ]]; then
        continue
    fi

    console="$OUT_DIR/$name.console"
    app_arm_run "$name" "$console" "$exp" "${cmd[@]}"
    rc=$APP_RC
    log="$APP_ARM_LOG"
    printf '%s\n' "$log" > "$OUT_DIR/$name.logpath"
    if [[ $APP_NO_RESULT -eq 1 ]]; then
        DLFAILED=$((DLFAILED + 1))
        continue
    fi
    diff_extra="$APP_ARM_DIFF"
    got_line="$APP_ARM_GOT"
    if [[ -n "$log" && -r "$log" ]]; then
        # The build the log records is the build the .expect states.
        rv_build_record "$log"
        want_src="$(_app_source_rel_root "$source_rel")" || want_src="?"
        if [[ "$RV_BINARY_SRC" != "$want_src" ]]; then
            diff_extra="${diff_extra}${diff_extra:+; }build: the log's BINARY src= is [$RV_BINARY_SRC], the .expect builds [$want_src]"
        fi
        want_defs="$defines"
        [[ "$EXTERNAL" == true ]] && want_defs="SD_PINS_EXTERNAL $want_defs"
        if [[ "$RV_BUILD_DEFINES_RECORDED" != 1 || "$(_app_words_sorted "$RV_BUILD_DEFINES")" != "$(_app_words_sorted "$want_defs")" ]]; then
            diff_extra="${diff_extra}${diff_extra:+; }build: the log's BUILD defines= is [$RV_BUILD_DEFINES], the .expect builds [$(_app_words_sorted "$want_defs")]"
        fi
        # The host's own readings, which the framework's verdict cannot show (app_host_checks above).
        app_host_checks "$log" "$exp" "$OUT_DIR"
        if [[ -n "$APP_HOST_DIFF" ]]; then
            diff_extra="${diff_extra}${diff_extra:+; }$APP_HOST_DIFF"
        fi
    fi
    if [[ -z "$diff_extra" ]]; then
        echo "MATCH    $name: $got_line"
        MATCHED=$((MATCHED + 1))
    else
        echo "MISMATCH $name: $diff_extra"
        echo "         got: $got_line${log:+ (log $log)}"
        FAILED=$((FAILED + 1))
    fi
done

if [[ "$COMPILE_ONLY" == true ]]; then
    if [[ -n "$SEAL_DIR" ]] && ! seal_close "$SEAL_DIR" "$PROJECT_ROOT"; then
        echo "run_apparatus: --seal REFUSED at the close -- $SEAL_WHY"
        FAILED=$((FAILED + 1))
    fi
    echo "run_apparatus: --build-only: $TOTAL build(s), $COMPILED compiled, $FAILED failed; nothing downloaded${SEAL_DIR:+; sealed into $SEAL_DIR/manifest.tsv}"
    [[ $FAILED -eq 0 && $COMPILED -eq $TOTAL ]] && exit 0
    exit 1
fi
if [[ "$LIST_ONLY" == true ]]; then
    echo "run_apparatus: $TOTAL run(s) listed, none run; $FAILED failed check(s)"
    [[ $FAILED -eq 0 ]] && exit 0
    exit 1
fi
echo "run_apparatus: $TOTAL run(s), $MATCHED matched, $FAILED failed, $DLFAILED download-failed; consoles in $OUT_DIR"
RESULT=red
[[ $FAILED -eq 0 && $DLFAILED -eq 0 && $MATCHED -eq $TOTAL && $TOTAL -gt 0 ]] && RESULT=green
# A full run (every .expect but ALONE_ARMS, none skipped by --only) is the framework's proof, or
# its refutation.
if [[ ${#ONLY[@]} -eq 0 ]]; then
    if [[ "$FRAMEWORK_DIGEST" == "unavailable" ]]; then
        echo "run_apparatus: the framework digest could not be computed; no proof recorded"
    else
        mkdir -p "$SCRIPT_DIR/logs"
        rv_apparatus_write_stamp "$SCRIPT_DIR/logs/apparatus_green.txt" "$FRAMEWORK_DIGEST" "$RESULT"
        echo "run_apparatus: recorded $RESULT for framework digest $FRAMEWORK_DIGEST in logs/apparatus_green.txt"
    fi
else
    echo "run_apparatus: --only: a partial run; no proof recorded"
fi
[[ "$RESULT" == green ]] && exit 0
exit 1
