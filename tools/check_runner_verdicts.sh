#!/usr/bin/env bash
# check_runner_verdicts.sh -- certifies how run_test.sh and run_regression.sh turn a captured
# log into a verdict, with no hardware.
#
# WHAT IT CHECKS. The verdict logic both runners use lives in lib_verdict.sh. This script feeds
# canned logs (tools/fixtures/verdicts/*.log, real bench logs trimmed to what the verdict reads,
# or derived from one where no bench log carries the case) through those same functions, in the
# order run_test.sh calls them, and compares the result with the fixture's .expect file:
#
#   kind=log    (the default) run_test.sh's side: rv_scan_markers, rv_classify_hang (when there
#               is a log), rv_record_hang, rv_completion, rv_rt_exit, giving the exit code, the
#               marker count and the hang signature; then, when the .expect has rr_* keys,
#               run_regression.sh's row from that same log and exit code (rr_score_suite);
#               and, when it has vehicle_ok, whether a utility vehicle's run is accepted
#               (rv_vehicle_completed).
#   kind=usage  runs run_test.sh itself with arguments it must refuse before compiling
#               anything, and checks the exit code.
#   kind=final  sets the sweep's end state and checks run_regression.sh's final verdict
#               (rr_final_verdict): its exit and one line it must print.
#   kind=probe  run_apparatus.sh's side: the log is put through run_test.sh's steps as for
#               kind=log, giving the exit code and the hang line run_test.sh appends; then
#               rv_compare_expect judges that log and exit against the probe keys in the same
#               .expect (rt_exit totals bad_counts scored_nothing hang failed_tests not_run
#               lines, as lib_verdict.sh defines them), and its result must be the stated compare.
#               A relative expectation's source= names a suite-shaped source beside the case.
#   kind=cache  the cleaned-text cache: log= and log2= (equal size) are written in turn into one file
#               with one modification time and scanned; first_markers= and second_markers= are the counts.
#   kind=digest  what the framework digest covers: covers= lists paths ('|' separated) that
#               a scratch tree is given; changing any one must change rv_framework_digest.
#   kind=apparatus  the framework's proof (rv_apparatus_status): the log= file is the stamp
#               run_apparatus.sh writes, digest= the framework digest the sweep computes, and
#               status= (green | red | stale | none | unavailable) what the sweep must conclude;
#               stamp=absent reads a stamp that does not exist.
#   kind=clockhz  the build record, as a unit: words= (the -D words run_test.sh hands the compile)
#               go through rv_requested_clock_hz, with listing= (a compiler listing beside the case;
#               no key passes no listing) as the build's listing, giving hz= (empty for none); the line
#               rv_record_build_clock then appends to a scratch log is build_line= ("none" when it
#               writes none); and rv_build_record reads back clock_hz= and defines= from it.
#   kind=noworker  whether a suite declares it has no driver (rv_suite_declares_no_worker): suite=
#               names a suite-shaped source file beside the case, and declares= (yes | no) is the
#               answer the stack report must take from it.
#
# Keys of a .expect file, one per line, "key=value" ('#' starts a comment line):
#   log  pnut_exit  rt_exit  rt_exit2_cause  rt_markers  rt_hang  rt_not_run  vehicle_ok  rr_state
#   rr_pass  rr_fail  rr_reason  rr_anomaly  rr_not_run  rr_not_run_note  rr_expect_state
#   rr_undeclared  rr_infra_cause  rr_binary_md5  rr_run_exit  nul_from  |
#   kind  args  usage_says (text the console must hold)  |  total_suites  failed_suites  hang_lines  infra_suites  terminal_anomalies
#   not_run_lines  undeclared_lines  roster_suites  selection_note  set_sel  set_complete  from_suite  suites_run
#   apparatus_state  apparatus_note
#   planted_reformats  reformat_failed  closing_audit_fail  closing_audit_note  preflight_fsck_fail  final_exit
#   final_says  final_lacks  |  status  digest  stamp  |  suite  declares  |  compare (match | mismatch) and the probe
#   keys above, plus oracle (list values are separated by '|'). rt_not_run is the phrase run_test.sh prints for
#   the log's NOT RUN tests (rv_not_run_phrase), empty for none. rr_run_exit is the exit code
#   handed to the sweep's row instead of run_test.sh's own, to show the sweep's reading apart.
#   diff_has (kind=probe) is text the compare's disagreements must hold, to show it failed for the stated reason.
#   nul_from=<char> turns every <char> of the fixture log into a NUL byte in the copy that is judged.
#   undeclared_ok=1 (kind=log, kind=probe and kind=cache): a transcript recorded before suites declared their
#   expectations; judged for its other behaviour, so it is scored with RV_UNDECLARED_FAILS=0. Every
#   fixture without the key, and the shipped library, scores an undeclared suite as a failure. The
#   key goes on exactly the fixtures that need it: the proof removes it and requires a failure.
#   clock_lines_ok=1 (the same kinds): a transcript recorded or derived before the framework printed
#   its CLOCK END line and run_test.sh its BUILD line, scored with RV_CLOCK_LINES_REQUIRED=0; proven
#   the same way.
#   rt_unjudged and rr_unjudged (kind=log) are rv_unjudged_phrase after run_test.sh's scan and on the
#   sweep's row; unjudged_lines (kind=final) are the sweep's UNJUDGED_LINES ('|' separated).
#   set_sel and set_complete (kind=final) are the sweep's SET_SEL and SET_COMPLETE (empty and false when not
#   stated); from_suite and suites_run are a run resumed with --from, its --from and the suites it ran
#   (suites_run defaults to total_suites).
#   kind=glue   static: run_test.sh (the --run-test path) holds every line of needs= ('|' separated) as
#               a whole line, in that order; proven by adding a line it does not hold.
#   silence_silent and silence_limit (with silence_flag): the seconds parsed from the flag text.
#   silence_flag=<text> (kind=log): the content of the flag file run_test.sh's monitor writes ("" for none).
#   It goes through rv_silence_decide with pnut_exit as the terminal's own status, and the decision's
#   exit is what the rest of the steps judge. silence_stopped and silence_withdrawn (true | false) and
#   silence_withdrawn_line (the count of WITHDRAWN lines the decision appended to the log) are compared.
#
# IT PROVES IT CAN FAIL, ON EVERY RUN. After a fixture matches, its primary expected value
# (rt_exit, or final_exit) is flipped to a different code in a scratch copy of the .expect and
# the same check is run again; it must now report a mismatch. A check that cannot be made to
# fail certifies nothing, and that is reported as a failure of this script. --no-prove skips it.
# A fixture that states an rr_reason also has each of its '; ' separated fragments blanked in turn,
# and each blanked copy must mismatch, so no rule the reason names is carried by the fixture
# without being compared. A kind=clockhz fixture has its hz= flipped.
# A kind=probe fixture is proven harder, because the compare function is what it certifies:
# its compare is flipped, and when it states a match, every probe key it states is changed in
# turn to a value its log does not hold; each change must make the compare report a mismatch.
# A kind=apparatus fixture has its status= flipped, and a kind=noworker fixture its declares=.
#
# Nothing here compiles, downloads or touches a card: run_test.sh is only ever started with
# arguments it refuses before its compile step. Every command it runs is echoed in its line.
#
# Usage:  ./check_runner_verdicts.sh [--lib PATH] [--fixtures DIR] [--run-test PATH] [--no-prove]
#   --lib       the lib_verdict.sh to certify (default: the one beside this script)
#   --fixtures  the fixture directory (default: fixtures/verdicts beside this script)
#   --run-test  the run_test.sh the usage checks start (default: the one beside this script);
#               it must sit in a directory named tools/, beside a lib_verdict.sh
# Exit: 0 every fixture matched and every check was shown able to fail; 1 a mismatch, a check
#       that could not be made to fail, or a fixture log no .expect names; 2 cannot run.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LIB="$SCRIPT_DIR/lib_verdict.sh"
FIXTURES="$SCRIPT_DIR/fixtures/verdicts"
RUN_TEST="$SCRIPT_DIR/run_test.sh"
PROVE=true

while [[ $# -gt 0 ]]; do
    case "$1" in
        --lib)      LIB="$2"; shift 2 ;;
        --fixtures) FIXTURES="$2"; shift 2 ;;
        --run-test) RUN_TEST="$2"; shift 2 ;;
        --no-prove) PROVE=false; shift ;;
        -h|--help)  sed -n '2,/^$/p' "$0"; exit 0 ;;     # the header, to its first blank line
        *)          echo "check_runner_verdicts: unknown option: $1" >&2; exit 2 ;;
    esac
done

if [[ ! -r "$LIB" ]]; then
    echo "check_runner_verdicts: REFUSING -- cannot read the verdict library $LIB" >&2
    exit 2
fi
if ! ls "$FIXTURES"/*.expect >/dev/null 2>&1; then
    echo "check_runner_verdicts: REFUSING -- no .expect files in $FIXTURES (finding none means the path is wrong)" >&2
    exit 2
fi

WORK="$(mktemp -d "${TMPDIR:-/tmp}/check_runner_verdicts.XXXXXX")" || { echo "check_runner_verdicts: cannot make a scratch directory" >&2; exit 2; }
trap 'rm -rf "$WORK"' EXIT

# get_key <file> <key> -- prints the value; returns 1 when the key is absent.
get_key() {
    local line
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            "#"*) ;;
            "$2="*) printf '%s' "${line#*=}"; return 0 ;;
        esac
    done < "$1"
    return 1
}
has_key() { get_key "$1" "$2" >/dev/null; }

# check_one <expect file> -- prints one result line; returns 0 on a match, 1 on any mismatch.
# Runs in a subshell so no state from one fixture reaches the next.
check_one() (
    local exp="$1" name kind bad="" got want summary
    name="$(basename "$exp" .expect)"
    kind="$(get_key "$exp" kind)" || kind="log"

    # want <field> <got> -- compares one field when the .expect states it.
    want() {
        local expected
        if expected="$(get_key "$exp" "$1")"; then
            if [[ "$2" != "$expected" ]]; then
                bad="${bad}${bad:+; }$1: got [$2] expected [$expected]"
            fi
        fi
    }

    # run_as_run_test -- puts the fixture's log through run_test.sh's steps, in its order: scan,
    # (sanitize), classify and record the hang when there is a log, completion evidence, exit
    # code. Sets tmp (the scratch copy of the log, "" for none) and pnut, and the RV_* results.
    run_as_run_test() {
        local logname
        tmp=""
        logname="$(get_key "$exp" log)" || logname="none"
        pnut="$(get_key "$exp" pnut_exit)" || { echo "FAIL $name: no pnut_exit"; exit 1; }
        if [[ "$logname" != "none" ]]; then
            if [[ ! -r "$FIXTURES/$logname" ]]; then
                echo "FAIL $name: fixture log $logname missing"; exit 1
            fi
            tmp="$WORK/$name.log"
            # nul_from=<char>: every <char> in the fixture becomes a NUL byte in the copy, so a
            # fixture can carry NULs without being a binary file.
            if nul_char="$(get_key "$exp" nul_from)"; then
                LC_ALL=C tr "$nul_char" '\000' < "$FIXTURES/$logname" > "$tmp"
            else
                cp "$FIXTURES/$logname" "$tmp"
            fi
        fi
        # silence_flag=<text>: the content of the flag file the monitor wrote ("" for none) is put
        # through rv_silence_decide with pnut_exit as the terminal's own status, as run_test.sh does
        # after copying the log; the exit the rest of the steps see is the decision's, and a stop is
        # recorded in the log as run_test.sh records it.
        sil_stopped=""; sil_withdrawn=""
        raw_pnut="$pnut"   # the summary shows the terminal's own status, not the decided one
        if flagtext="$(get_key "$exp" silence_flag)"; then
            rv_silence_decide "$flagtext" "$pnut" "$tmp"
            sil_stopped="$RV_SILENCE_STOPPED"; sil_withdrawn="$RV_SILENCE_WITHDRAWN"
            sil_silent="$RV_SILENCE_SILENT"; sil_limit="$RV_SILENCE_LIMIT"
            pnut="$RV_SILENCE_EXIT"
            if [[ "$RV_SILENCE_STOPPED" == true ]]; then
                rv_record_silence "$tmp" "${RV_SILENCE_SILENT:-0}" "${RV_SILENCE_LIMIT:-0}"
            fi
        fi
        rv_scan_markers "$tmp"
        RV_HANG_SIG=""; RV_HANG_SRC=""
        if [[ -n "$tmp" ]]; then
            rv_classify_hang "$tmp" "$pnut"
            rv_record_hang "$tmp"
        fi
        rv_completion "$tmp"
        rv_rt_exit "$pnut"
    }

    case "$kind" in
        log)
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            has_key "$exp" undeclared_ok && RV_UNDECLARED_FAILS=0
            has_key "$exp" clock_lines_ok && RV_CLOCK_LINES_REQUIRED=0
            local pnut tmp="" sil_stopped sil_withdrawn sil_silent sil_limit flagtext
            run_as_run_test
            want rt_exit "$RV_EXIT"
            if has_key "$exp" silence_flag; then
                want silence_stopped "$sil_stopped"
                want silence_withdrawn "$sil_withdrawn"
                if [[ -n "$tmp" ]]; then
                    want silence_withdrawn_line "$(grep -ac 'run_test.sh SILENCE FLAG WITHDRAWN: ' "$tmp")"
                else
                    want silence_withdrawn_line 0
                fi
                want silence_silent "$sil_silent"
                want silence_limit "$sil_limit"
            fi
            want rt_exit2_cause "${RV_EXIT2_CAUSE:-}"
            want rt_markers "$RV_ERR_COUNT"
            want rt_hang "$RV_HANG_SIG"
            want rt_unjudged "$(rv_unjudged_phrase)"
            rv_not_run "$tmp"
            got="$(rv_not_run_phrase)"
            want rt_not_run "$got"
            summary="pnut ${raw_pnut} -> run_test exit $RV_EXIT, markers $RV_ERR_COUNT (${RV_ERR_MODE:-not scanned})${RV_HANG_SIG:+, hang ${RV_HANG_SIG%% *}}${got:+, $got}"
            if has_key "$exp" vehicle_ok; then
                if rv_vehicle_completed "$RV_EXIT"; then got=yes; else got=no; fi
                want vehicle_ok "$got"
                summary="$summary, vehicle accepted: $got"
            fi
            if has_key "$exp" rr_state; then
                # rr_run_exit: the exit code the sweep is handed, when a fixture means to show the
                # sweep's own reading apart from what run_test.sh would have returned.
                rr_exit="$(get_key "$exp" rr_run_exit)" || rr_exit="$RV_EXIT"
                rr_score_suite "$tmp" "$rr_exit" "$name"
                want rr_infra_cause "${RR_INFRA_CAUSE:-}"
                want rr_binary_md5 "${RR_BINARY_MD5:-}"
                want rr_state "$SUITE_STATE"
                want rr_pass "$SUITE_PASS"
                want rr_fail "$SUITE_FAIL"
                want rr_reason "$SUITE_REASON"
                want rr_anomaly "$RR_TERMINAL_ANOMALY"
                want rr_not_run "$RR_NOT_RUN"
                want rr_not_run_note "$RR_NOT_RUN_NOTE"
                want rr_expect_state "$RR_EXPECT_STATE"
                want rr_undeclared "$RR_UNDECLARED_LINE"
                want rr_unjudged "$RR_UNJUDGED_NOTE"
                summary="$summary; sweep row $SUITE_STATE $SUITE_PASS pass / $SUITE_FAIL fail${RR_NOT_RUN_NOTE:+ / $RR_NOT_RUN_NOTE}"
            fi
            ;;
        probe)
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            has_key "$exp" undeclared_ok && RV_UNDECLARED_FAILS=0
            has_key "$exp" clock_lines_ok && RV_CLOCK_LINES_REQUIRED=0
            local pnut tmp="" compared sil_stopped sil_withdrawn sil_silent sil_limit flagtext
            run_as_run_test
            # source= names a file in the fixture directory, also when the .expect judged is a scratch copy.
            if rv_compare_expect "$tmp" "$exp" "$RV_EXIT" "$FIXTURES"; then compared=match; else compared=mismatch; fi
            want compare "$compared"
            if says="$(get_key "$exp" diff_has)"; then
                case "$RV_CMP_DIFF" in
                    *"$says"*) ;;
                    *) bad="${bad}${bad:+; }diff_has: [$says] not in the compare's disagreements [$RV_CMP_DIFF]" ;;
                esac
            fi
            summary="pnut ${raw_pnut} -> run_test exit $RV_EXIT; compare $compared${RV_CMP_DIFF:+ (${RV_CMP_DIFF})}"
            ;;
        usage)
            local args rt_dir rc
            args="$(get_key "$exp" args)" || args=""
            rt_dir="$(cd "$(dirname "$RUN_TEST")" && pwd)"
            # shellcheck disable=SC2086
            ( cd "$rt_dir" && "./$(basename "$RUN_TEST")" $args ) </dev/null >"$WORK/$name.out" 2>&1
            rc=$?
            want rt_exit "$rc"
            if says="$(get_key "$exp" usage_says)"; then
                if ! grep -aqF -- "$says" "$WORK/$name.out"; then
                    bad="${bad}${bad:+; }usage_says: [$says] not on the console"
                fi
            fi
            summary="+ (cd $rt_dir && ./$(basename "$RUN_TEST") $args) -> exit $rc"
            ;;
        final)
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            local v out rc says
            RED=""; GREEN=""; YELLOW=""; CYAN=""; BOLD=""; NC=""
            LOG_DIR="$WORK/no-logs"
            TOTAL_SUITES="$(get_key "$exp" total_suites)" || TOTAL_SUITES=1
            SUITE_NUM=$TOTAL_SUITES; SUITES_RUN=$TOTAL_SUITES; START_INDEX=0; FROM_SUITE=""
            PREFLIGHT=true; STOP_ON_FAILURE=false; AUDIT_LOG=""
            REFORMAT_FAILED="$(get_key "$exp" reformat_failed)" || REFORMAT_FAILED=false
            CLOSING_AUDIT_FAIL="$(get_key "$exp" closing_audit_fail)" || CLOSING_AUDIT_FAIL=false
            PREFLIGHT_FSCK_FAIL="$(get_key "$exp" preflight_fsck_fail)" || PREFLIGHT_FSCK_FAIL=false
            CLOSING_AUDIT_NOTE="$(get_key "$exp" closing_audit_note)" || CLOSING_AUDIT_NOTE=""
            CARD_LEFT_DIRTY=false
            FAILED_SUITES=(); AUDIT_FAILED_SUITES=(); HANG_LINES=(); TERMINAL_ANOMALIES=(); INFRA_SUITES=()
            NOT_RUN_LINES=(); PLANTED_REFORMATS=(); UNDECLARED_LINES=(); UNJUDGED_LINES=()
            v="$(get_key "$exp" unjudged_lines)" && IFS='|' read -r -a UNJUDGED_LINES <<< "$v"
            v="$(get_key "$exp" failed_suites)" && IFS='|' read -r -a FAILED_SUITES <<< "$v"
            v="$(get_key "$exp" hang_lines)" && IFS='|' read -r -a HANG_LINES <<< "$v"
            v="$(get_key "$exp" infra_suites)" && IFS='|' read -r -a INFRA_SUITES <<< "$v"
            v="$(get_key "$exp" terminal_anomalies)" && IFS='|' read -r -a TERMINAL_ANOMALIES <<< "$v"
            v="$(get_key "$exp" not_run_lines)" && IFS='|' read -r -a NOT_RUN_LINES <<< "$v"
            v="$(get_key "$exp" planted_reformats)" && IFS='|' read -r -a PLANTED_REFORMATS <<< "$v"
            v="$(get_key "$exp" undeclared_lines)" && IFS='|' read -r -a UNDECLARED_LINES <<< "$v"
            FAILED_SUITE=""
            [[ ${#FAILED_SUITES[@]} -gt 0 ]] && FAILED_SUITE="${FAILED_SUITES[${#FAILED_SUITES[@]}-1]}"
            ROSTER_SUITES="$(get_key "$exp" roster_suites)" || ROSTER_SUITES=""
            SELECTION_NOTE="$(get_key "$exp" selection_note)" || SELECTION_NOTE=""
            # A run resumed with --from: from_suite is its --from, suites_run the suites it ran of the selection.
            FROM_SUITE="$(get_key "$exp" from_suite)" || FROM_SUITE=""
            SUITES_RUN="$(get_key "$exp" suites_run)" || SUITES_RUN=$TOTAL_SUITES
            START_INDEX=$((TOTAL_SUITES - SUITES_RUN))
            SET_SEL="$(get_key "$exp" set_sel)" || SET_SEL=""
            SET_COMPLETE="$(get_key "$exp" set_complete)" || SET_COMPLETE=false
            APPARATUS_STATE="$(get_key "$exp" apparatus_state)" || APPARATUS_STATE=""
            APPARATUS_NOTE="$(get_key "$exp" apparatus_note)" || APPARATUS_NOTE=""
            out="$(rr_final_verdict)"
            rc=$?
            want final_exit "$rc"
            if says="$(get_key "$exp" final_says)"; then
                case "$out" in
                    *"$says"*) ;;
                    *) bad="${bad}${bad:+; }final_says: [$says] not printed" ;;
                esac
            fi
            if says="$(get_key "$exp" final_lacks)"; then
                case "$out" in
                    *"$says"*) bad="${bad}${bad:+; }final_lacks: [$says] was printed" ;;
                esac
            fi
            summary="final verdict exit $rc"
            ;;
        cache)
            # The cleaned-text cache: log= and log2= are written in turn into ONE file, in place (same
            # inode), with the first's modification time put back, and scanned each time in this one
            # process. The two must be of one size, or the case would not be the one it names.
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            has_key "$exp" undeclared_ok && RV_UNDECLARED_FAILS=0
            has_key "$exp" clock_lines_ok && RV_CLOCK_LINES_REQUIRED=0
            local la lb same ref m1 m2
            la="$(get_key "$exp" log)"; lb="$(get_key "$exp" log2)"
            same="$WORK/$name.same.log"; ref="$WORK/$name.mtime"
            if [[ "$(wc -c < "$FIXTURES/$la")" != "$(wc -c < "$FIXTURES/$lb")" ]]; then
                echo "FAIL $name: $la and $lb are not of one size"; exit 1
            fi
            cp "$FIXTURES/$la" "$same"
            : > "$ref"; touch -r "$same" "$ref"
            rv_scan_markers "$same"; m1="$RV_ERR_COUNT"
            cat "$FIXTURES/$lb" > "$same"
            touch -r "$ref" "$same"
            rv_scan_markers "$same"; m2="$RV_ERR_COUNT"
            want first_markers "$m1"
            want second_markers "$m2"
            summary="one file, two logs of one size: markers $m1 then $m2"
            ;;
        digest)
            # What the framework digest covers: a scratch project tree holds each path of covers=
            # ('|' separated, relative to its root); the digest is taken, each path is changed in
            # turn, and the digest must change every time. A path under apparatus/ ending in
            # .expect is written as an arm that builds the mount suite, as the real arms do.
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            local croot cpaths cp cbase cnew cmiss=""
            croot="$WORK/$name-root"
            cpaths="$(get_key "$exp" covers)" || { echo "FAIL $name: no covers="; exit 1; }
            IFS='|' read -r -a cp_list <<< "$cpaths"
            for cp in "${cp_list[@]}"; do
                mkdir -p "$croot/$(dirname "$cp")"
                case "$cp" in
                    src/regression-tests/apparatus/*.expect) printf 'source=../SD_RT_mount_tests.spin2\n' > "$croot/$cp" ;;
                    *) printf 'x\n' > "$croot/$cp" ;;
                esac
            done
            cbase="$(rv_framework_digest "$croot")"
            for cp in "${cp_list[@]}"; do
                cp_saved="$(cat "$croot/$cp")"
                printf 'changed\n' >> "$croot/$cp"
                cnew="$(rv_framework_digest "$croot")"
                [[ "$cnew" != "$cbase" ]] || cmiss="${cmiss}${cmiss:+ }$cp"
                printf '%s\n' "$cp_saved" > "$croot/$cp"
            done
            if [[ -n "$cmiss" ]]; then
                bad="${bad}${bad:+; }digest does not change when these change: $cmiss"
            fi
            summary="framework digest covers ${#cp_list[@]} path(s)"
            ;;
        clockhz)
            # The build record as a unit: the -D words to the Hz, the Hz and the words to the BUILD
            # line run_test.sh appends, and that line read back from a log by rv_build_record.
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            local words hz scratch built lstname
            words="$(get_key "$exp" words)" || words=""
            if lstname="$(get_key "$exp" listing)"; then
                hz="$(rv_requested_clock_hz "$words" "$(dirname "$exp")/$lstname")"
            else
                hz="$(rv_requested_clock_hz "$words")"
            fi
            want hz "$hz"
            scratch="$WORK/$name.build.log"
            printf 'Cog0  * a line the program printed\n' > "$scratch"
            rv_record_build_clock "$scratch" "$hz" "$words"
            built="$(LC_ALL=C grep -a '^\[SYSTEM\] run_test\.sh BUILD ' "$scratch" | tail -1)"
            want build_line "${built:-none}"
            rv_build_record "$scratch"
            want clock_hz "$RV_BUILD_CLOCK_HZ"
            want defines "$RV_BUILD_DEFINES"
            summary="+ rv_requested_clock_hz \"$words\" -> [${hz}]; BUILD line [${built:-none}]"
            ;;
        glue)
            # Static: run_test.sh (the --run-test path) holds each line of needs= ('|' separated) as a
            # whole line, and in the order given, so the decision the cases above prove is the one the
            # runner calls and takes its results from.
            local needs n at prev=0 missing=""
            needs="$(get_key "$exp" needs)" || { echo "FAIL $name: no needs="; exit 1; }
            IFS='|' read -r -a need_list <<< "$needs"
            for n in "${need_list[@]}"; do
                at="$(grep -nxF -- "$n" "$RUN_TEST" 2>/dev/null | head -1 | cut -d: -f1)"
                if [[ -z "$at" ]]; then missing="${missing}${missing:+; }absent: $n"
                elif [[ "$at" -le "$prev" ]]; then missing="${missing}${missing:+; }out of order: $n"
                else prev="$at"; fi
            done
            [[ -z "$missing" ]] || bad="${bad}${bad:+; }$(basename "$RUN_TEST") $missing"
            summary="$(basename "$RUN_TEST") holds ${#need_list[@]} line(s), in order"
            ;;
        apparatus)
            # The framework's proof (rv_apparatus_status): the stamp is the fixture log, the
            # digest the framework has now is the digest= key, and the state is the status= key.
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            local stamp_log stamp
            stamp_log="$(get_key "$exp" log)" || { echo "FAIL $name: no log= (the stamp)"; exit 1; }
            stamp="$FIXTURES/$stamp_log"
            [[ "$(get_key "$exp" stamp)" == "absent" ]] && stamp="$WORK/no-such-stamp"
            rv_apparatus_status "$stamp" "$(get_key "$exp" digest)"
            want status "$RV_APP_STATE"
            summary="framework proof $RV_APP_STATE"
            ;;
        noworker)
            # Whether a suite declares it has no driver (rv_suite_declares_no_worker): the suite is
            # the fixture source named by suite=, and the answer must be the declares= key.
            . "$LIB" || { echo "FAIL $name: cannot source $LIB"; exit 1; }
            local nw_src nw_got
            nw_src="$(get_key "$exp" suite)" || { echo "FAIL $name: no suite="; exit 1; }
            [[ -r "$FIXTURES/$nw_src" ]] || { echo "FAIL $name: fixture suite $nw_src missing"; exit 1; }
            if rv_suite_declares_no_worker "$FIXTURES/$nw_src"; then nw_got=yes; else nw_got=no; fi
            want declares "$nw_got"
            summary="$nw_src declares no worker: $nw_got"
            ;;
        *)
            echo "FAIL $name: unknown kind $kind"; exit 1 ;;
    esac

    if [[ -n "$bad" ]]; then
        echo "FAIL $name: $bad"
        exit 1
    fi
    echo "PASS $name: $summary"
    exit 0
)

# flip_code <code> -- a different, valid exit code to plant as a wrong expectation.
flip_code() {
    case "$1" in
        0) echo 5 ;; 5) echo 0 ;; 3) echo 2 ;; 2) echo 3 ;; 4) echo 0 ;; 64) echo 4 ;; 1) echo 0 ;; *) echo 0 ;;
    esac
}

# mutate_probe_value <key> <value> -- a value of a probe key that the fixture's log does not hold
# when <value> is the one it does.
mutate_probe_value() {
    case "$1" in
        rt_exit)        flip_code "$2" ;;
        totals)
            if [[ "$2" == "none" ]]; then
                echo "1 Tests - Pass: 1, Fail: 0"
            elif [[ "$2" =~ ^(.*Fail:\ )([0-9]+)$ ]]; then
                echo "${BASH_REMATCH[1]}$((BASH_REMATCH[2] + 1))"
            else
                echo "none"
            fi ;;
        bad_counts)     if [[ "$2" == "present" ]]; then echo absent; else echo present; fi ;;
        scored_nothing|failed_tests|not_run)
                        if [[ -z "$2" ]]; then echo 1; else echo "$2 9999"; fi ;;
        hang)           case "$2" in none) echo B ;; B) echo C ;; *) echo none ;; esac ;;
        oracle)         if [[ "$2" == "none" ]]; then echo "1 1"; else echo "$2 9"; fi ;;
        lines)          echo "${2:+$2|}NO SUCH LINE IN ANY FIXTURE LOG" ;;
    esac
}

# plant_value <expect> <key> <value> <copy> -- writes <copy>: <expect> with <key>'s line replaced.
plant_value() {
    local line
    : > "$4"
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            "$2="*) echo "$2=$3" >> "$4" ;;
            *)      echo "$line" >> "$4" ;;
        esac
    done < "$1"
}

# prove_probe <expect file> -- the kind=probe proof: the compare flipped, and, for a fixture that
# states a match, each probe key it states changed in turn. Every one must be caught.
prove_probe() {
    local exp="$1" name compare flipped key value copy caught=0 tried=0 missed=""
    name="$(basename "$exp" .expect)"
    mkdir -p "$WORK/flip"
    copy="$WORK/flip/$name.expect"
    compare="$(get_key "$exp" compare)" || { echo "no compare to flip"; return 1; }
    if [[ "$compare" == "match" ]]; then flipped=mismatch; else flipped=match; fi
    plant_value "$exp" compare "$flipped" "$copy"
    if check_one "$copy" >/dev/null 2>&1; then
        echo "compare $compare->$flipped NOT caught"
        return 1
    fi
    if [[ "$compare" == "match" ]]; then
        for key in rt_exit totals bad_counts scored_nothing failed_tests not_run hang oracle lines; do
            value="$(get_key "$exp" "$key")" || continue
            tried=$((tried + 1))
            plant_value "$exp" "$key" "$(mutate_probe_value "$key" "$value")" "$copy"
            if check_one "$copy" >/dev/null 2>&1; then
                missed="${missed}${missed:+ }$key"
            else
                caught=$((caught + 1))
            fi
        done
    fi
    if [[ -n "$missed" ]]; then
        echo "compare $compare->$flipped caught; key changes NOT caught: $missed"
        return 1
    fi
    if [[ $tried -gt 0 ]]; then
        echo "compare $compare->$flipped caught; $caught of $tried key changes caught"
    else
        echo "compare $compare->$flipped caught"
    fi
    return 0
}

# prove_one <expect file> -- plants a flipped primary expectation and requires a mismatch.
# Prints the flip it made; returns 0 when the check failed as it must.
prove_one() {
    local exp="$1" name key value flipped copy line
    name="$(basename "$exp" .expect)"
    if [[ "$(get_key "$exp" kind)" == "probe" ]]; then
        prove_probe "$exp"
        return $?
    fi
    if [[ "$(get_key "$exp" kind)" == "cache" ]]; then
        # The second scan's expected count is made the first's: a cache that answers the second
        # scan from the first would then match, and the check must not.
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" second_markers "$(get_key "$exp" first_markers)" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "second_markers equal to first NOT caught"
            return 1
        fi
        echo "second scan differing from the first caught"
        return 0
    fi
    if [[ "$(get_key "$exp" kind)" == "digest" ]]; then
        # A path the digest cannot cover is added to covers=; the check must now fail.
        value="$(get_key "$exp" covers)" || { echo "no covers to extend"; return 1; }
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" covers "$value|src/not_in_the_framework.txt" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "an uncovered path NOT caught"
            return 1
        fi
        echo "an uncovered path caught"
        return 0
    fi
    if [[ "$(get_key "$exp" kind)" == "clockhz" ]]; then
        value="$(get_key "$exp" hz)" || { echo "no hz to flip"; return 1; }
        if [[ "$value" == "320000000" ]]; then flipped=250000000; else flipped=320000000; fi
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" hz "$flipped" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "hz [$value]->[$flipped] NOT caught"
            return 1
        fi
        echo "hz [$value]->[$flipped] caught"
        return 0
    fi
    if [[ "$(get_key "$exp" kind)" == "glue" ]]; then
        # A line the runner does not hold is added to needs=; the check must now fail.
        value="$(get_key "$exp" needs)" || { echo "no needs to extend"; return 1; }
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" needs "$value|# a line run_test.sh does not hold" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "a missing line NOT caught"
            return 1
        fi
        echo "a missing line caught"
        return 0
    fi
    if [[ "$(get_key "$exp" kind)" == "noworker" ]]; then
        value="$(get_key "$exp" declares)" || { echo "no declares to flip"; return 1; }
        if [[ "$value" == "yes" ]]; then flipped=no; else flipped=yes; fi
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" declares "$flipped" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "declares $value->$flipped NOT caught"
            return 1
        fi
        echo "declares $value->$flipped caught"
        return 0
    fi
    if [[ "$(get_key "$exp" kind)" == "apparatus" ]]; then
        value="$(get_key "$exp" status)" || { echo "no status to flip"; return 1; }
        if [[ "$value" == "green" ]]; then flipped=stale; else flipped=green; fi
        mkdir -p "$WORK/flip"
        copy="$WORK/flip/$name.expect"
        plant_value "$exp" status "$flipped" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            echo "status $value->$flipped NOT caught"
            return 1
        fi
        echo "status $value->$flipped caught"
        return 0
    fi
    if has_key "$exp" final_exit; then key=final_exit; else key=rt_exit; fi
    value="$(get_key "$exp" "$key")" || { echo "no $key to flip"; return 1; }
    flipped="$(flip_code "$value")"
    mkdir -p "$WORK/flip"
    copy="$WORK/flip/$name.expect"
    : > "$copy"
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            "$key="*) echo "$key=$flipped" >> "$copy" ;;
            *)        echo "$line" >> "$copy" ;;
        esac
    done < "$exp"
    if check_one "$copy" >/dev/null 2>&1; then
        echo "$key $value->$flipped NOT caught"
        return 1
    fi
    # NOT RUN changes no exit code, so the flip above cannot reach it: each NOT RUN key the
    # fixture states is changed in turn as well, and each change must be caught.
    local nr_key nr_value nr_tried=0 nr_missed=""
    for nr_key in rt_not_run rr_not_run rr_not_run_note not_run_lines rt_unjudged rr_unjudged unjudged_lines silence_stopped silence_withdrawn silence_withdrawn_line silence_silent silence_limit; do
        nr_value="$(get_key "$exp" "$nr_key")" || continue
        nr_tried=$((nr_tried + 1))
        case "$nr_key" in
            rr_not_run)    nr_value=$((nr_value + 1)) ;;
            not_run_lines) nr_value="SD_RT_no_such_tests: 9 not run" ;;   # a different total, which final_says must catch
            unjudged_lines) nr_value="SD_RT_no_such_tests: 9 NOT RUN accepted unjudged" ;;
            *)             nr_value="${nr_value:+$nr_value }WRONG" ;;
        esac
        plant_value "$exp" "$nr_key" "$nr_value" "$copy"
        if check_one "$copy" >/dev/null 2>&1; then
            nr_missed="${nr_missed}${nr_missed:+ }$nr_key"
        fi
    done
    if [[ -n "$nr_missed" ]]; then
        echo "$key $value->$flipped caught; NOT RUN key changes NOT caught: $nr_missed"
        return 1
    fi
    # Each fragment of the stated reason, blanked in turn: every rule the reason names is compared.
    local reason frag rest kept f_tried=0 f_missed=""
    if reason="$(get_key "$exp" rr_reason)" && [[ -n "$reason" ]]; then
        rest="$reason"
        while [[ -n "$rest" ]]; do
            if [[ "$rest" == *"; "* ]]; then frag="${rest%%; *}"; rest="${rest#*; }"; else frag="$rest"; rest=""; fi
            f_tried=$((f_tried + 1))
            kept="${reason/"$frag"/}"
            plant_value "$exp" rr_reason "$kept" "$copy"
            if check_one "$copy" >/dev/null 2>&1; then
                f_missed="${f_missed}${f_missed:+ | }$frag"
            fi
        done
    fi
    if [[ -n "$f_missed" ]]; then
        echo "$key $value->$flipped caught; rr_reason fragments blanked and NOT caught: $f_missed"
        return 1
    fi
    local said="$key $value->$flipped caught"
    [[ $nr_tried -gt 0 ]] && said="$said; $nr_tried NOT RUN key change(s) caught"
    [[ $f_tried -gt 0 ]] && said="$said; $f_tried rr_reason fragment(s) blanked, each caught"
    echo "$said"
    return 0
}

# prove_key_ok <expect file> <key> -- an opt-out key's own proof: <key>=1 (undeclared_ok,
# clock_lines_ok) must be what lets the fixture match, so a copy with the key removed must fail.
# Prints the result; 0 when it failed.
prove_key_ok() {
    local exp="$1" key="$2" name copy line
    name="$(basename "$exp" .expect)"
    mkdir -p "$WORK/flip"
    copy="$WORK/flip/$name.no-$key.expect"
    : > "$copy"
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            "$key="*) ;;
            *)        echo "$line" >> "$copy" ;;
        esac
    done < "$exp"
    if check_one "$copy" >/dev/null 2>&1; then
        echo "$key removed NOT caught"
        return 1
    fi
    echo "$key removed caught"
    return 0
}

echo "check_runner_verdicts: lib $LIB"
echo "check_runner_verdicts: fixtures $FIXTURES"

TOTAL=0; MATCHED=0; PROVEN=0; FAILED=0
for exp in "$FIXTURES"/*.expect; do
    TOTAL=$((TOTAL + 1))
    line="$(check_one "$exp")"
    rc=$?
    if [[ $rc -eq 0 ]]; then
        MATCHED=$((MATCHED + 1))
        if [[ "$PROVE" == true ]]; then
            proof="$(prove_one "$exp")"; prc=$?
            for okkey in undeclared_ok clock_lines_ok; do
                if [[ $prc -eq 0 ]] && has_key "$exp" "$okkey"; then
                    kproof="$(prove_key_ok "$exp" "$okkey")" || prc=1
                    proof="$proof; $kproof"
                fi
            done
            if [[ $prc -eq 0 ]]; then
                PROVEN=$((PROVEN + 1))
                line="$line | can fail: $proof"
            else
                FAILED=$((FAILED + 1))
                line="FAIL ${line#PASS } | CANNOT FAIL: $proof"
            fi
        fi
    else
        FAILED=$((FAILED + 1))
    fi
    echo "$line"
done

# Every fixture log must be named by some .expect: a log with no stated verdict certifies nothing.
for lg in "$FIXTURES"/*.log; do
    [[ -e "$lg" ]] || continue
    base="$(basename "$lg")"
    if ! grep -qx "log=$base" "$FIXTURES"/*.expect; then
        echo "FAIL orphan fixture: $base is named by no .expect, so no verdict is stated for it"
        FAILED=$((FAILED + 1))
    fi
done

if [[ "$PROVE" == true ]]; then
    echo "check_runner_verdicts: $TOTAL checks, $MATCHED matched, $PROVEN shown able to fail, $FAILED failed"
else
    echo "check_runner_verdicts: $TOTAL checks, $MATCHED matched, $FAILED failed (--no-prove: not shown able to fail)"
fi
[[ $FAILED -eq 0 ]] && exit 0
exit 1
