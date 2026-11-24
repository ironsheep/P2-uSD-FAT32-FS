#!/usr/bin/env bash
#
# run_shipped_programs.sh - Run each shipped program once on the bench and judge its transcript by markers
#
# Asked for by the release charter, section 3.5 (shipped programs: SD_card_characterize,
# SD_performance_benchmark, SD_demo_shell and the four SD_example_* programs were compile-only), and by
# the ruling D8 of 2026-11-20 (DOCs/Analysis/PLAN-EFFICIENCY-AUDIT-2026-11-20.md, "Rulings and decisions"):
# each shipped program runs once on a daily card with a scripted pass check. The format, identify, audit
# and fsck vehicles run in every sweep and are judged by run_regression.sh; they are not repeated here.
#
# Usage:
#   ./run_shipped_programs.sh --list
#   ./run_shipped_programs.sh --build-only [<program>...]
#   ./run_shipped_programs.sh --card-is-scratch [--external] [<program>...]         (needs the bench)
#   ./run_shipped_programs.sh --judge <program> <logfile>                           (no hardware)
#   ./run_shipped_programs.sh --self-test                                           (no hardware)
#
# Programs: characterize benchmark demo_shell example_read_write example_multicog example_directory_walk
# example_data_logger. With none named, every program is selected.
#
# HOW A PROGRAM IS JUDGED. The transcript is read the way every other verdict here reads one (lib_verdict.sh:
# the text with its timestamps removed and its lines rejoined), and passes only when
#   - it reached END_SESSION,
#   - the generic failure scan (rv_scan_markers, the prose vocabulary: ERROR:, FATAL, MISMATCH, ...) found nothing,
#   - every REQUIRED marker below appears as often as it must (at least N, or exactly N when written =N), and
#   - no FORBIDDEN text appears.
# A marker is a line the program prints anyway: its banner, the figures it reports on a healthy card, and its
# last line. The examples gained one line each, END_SESSION, so a headless capture ends; the rest were already
# printed. A marker that a program prints on its failure path (Mount FAILED, VERIFY MISMATCH) is forbidden text.
#
# THE DEMO SHELL is built and run with -D SHELL_SELFTEST, an arm compiled out of the shipped build: the shell
# feeds a fixed script (mount, demo, dir, type, copy, ren, del, mkdir, rmdir, stats, version, unmount) to its own
# parser and dispatcher, its output goes to the serial pins as always, and it ends with END_SESSION. THE SERIAL
# INPUT PATH (rxline, the prompt wait) IS NOT EXERCISED: no line is typed. It is also not shown that the headless
# capture records the shell's raw serial text; the first bench run settles that.
#
# THE CARD IS WRITTEN. The examples create and delete files, and the benchmark writes raw sectors from sector
# 200,000 up and a file PERFTEST.BIN, so a bench run requires --card-is-scratch. The directory-walk example
# deletes the leftovers of an earlier run, so it can run again on the same card.
#
# PROVING THE JUDGE. --self-test runs every fixture in fixtures/shipped/ (*.expect: program, log, verdict, and an
# optional append= line added to the log, drop= lines removed from it, and why_has= text the reasons must hold),
# then breaks every passing fixture on purpose and requires each break to fail: with its END_SESSION lines removed,
# with a failure line appended, and, for each required marker in turn, with that marker's lines removed. A judge that
# cannot fail certifies nothing.
#
# THE CARD GATE. Every program but the characterizer (which only reads the card's registers) writes the card, and a
# bench run is gated for all of them. Before the first program, and again before each one after it, the card in the
# socket is identified (SD_card_identify through run_test.sh, as run_regression.sh's gate does) and tools/card_gate.py
# --step1 is asked whether it may be written; every check after the first must also name the card the first one named
# (card_gate.py --same-as <first log> --require-cid), so a card swapped between programs ends the run. Any answer but
# PERMITTED stops the run before the next program is downloaded, with exit 20: the identify program failing, leaving
# no log, or ending with a run_test.sh exit but 0; python3 missing; card_gate.py exiting 1, 2 or 3; a different card.
# The programs not yet run are recorded NOT RUN. --self-test proves the gate's verdicts against stub run_test.sh and
# card_gate.py programs in a temporary tools/ tree (--self-test-gate is the mode it runs there: the gate twice, no
# program): every case above except a missing python3, which is held by reading. The main loop's NOT RUN records
# and its exit 20 after a refusal are also held by reading, not by a stub.
#
# Exit: 0 every selected program passed (or, for --self-test, every fixture held, every break failed and every gate
#       case held); 1 a program failed or was not run, or a fixture did not hold; 2 usage; 20 the card gate refused the
#       card, or the card could not be identified or judged, before any program or between two of them.

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" != "tools" ]]; then
    echo "Error: this script must be run from the tools/ directory" >&2
    exit 2
fi
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"
FIXTURES="$SCRIPT_DIR/fixtures/shipped"

if ! . "$SCRIPT_DIR/lib_verdict.sh"; then
    echo "Error: cannot source $SCRIPT_DIR/lib_verdict.sh -- refusing to judge a transcript it could not read" >&2
    exit 2
fi

ALL_PROGRAMS="characterize benchmark demo_shell example_read_write example_multicog example_directory_walk example_data_logger"

# --- The programs and their markers -----------------------------------------------------------------
# _sp_spec <program> sets:
#   SP_PATH     the source, relative to the repository root
#   SP_TIMEOUT  run_test.sh -t, seconds
#   SP_ENDS     yes when the program prints END_SESSION (run through run_test.sh)
#   SP_DEFS     extra "-D symbol" words for run_test.sh (the demo shell's self-test arm)
#   SP_REQ      entries "N|ERE" (at least N occurrences) or "=N|ERE" (exactly N)
#   SP_FORBID   EREs, none of which may occur
# Returns 1 for a name that is not a program.
_sp_spec() {
    SP_PATH=""; SP_TIMEOUT=60; SP_ENDS=yes; SP_DEFS=""; SP_REQ=(); SP_FORBID=()
    case "$1" in
        characterize)
            SP_PATH="src/UTILS/SD_card_characterize.spin2"; SP_TIMEOUT=90
            SP_REQ=(
                "1|SD Card Characterization Report V3"
                "1|Card initialized successfully\."
                "1|CID: OK \(16 bytes\)"
                "1|CSD: OK \(16 bytes\)"
                "1|SCR: OK \(8 bytes\)"
                "1|OCR: OK \(4 bytes\)"
                "1|UNIQUE CARD ID: [A-Za-z0-9_.\$]+"
                "1|CARD DESIGNATOR"
                "1|END_CHARACTERIZATION"
            )
            SP_FORBID=( ": FAILED" "FATAL" "Check card insertion" )
            ;;
        benchmark)
            SP_PATH="src/UTILS/SD_performance_benchmark.spin2"; SP_TIMEOUT=300
            SP_REQ=(
                "1|SD Card Performance Benchmark v2\.0"
                "1|CATALOG-CARD: tool=performance_benchmark"
                "1|CATALOG-ROW: instr=throughput run=[0-9]+ op=raw_read "
                "1|CATALOG-ROW: instr=throughput run=[0-9]+ op=raw_write "
                "1|CATALOG-ROW: instr=throughput run=[0-9]+ op=file_write "
                "1|CATALOG-ROW: instr=throughput run=[0-9]+ op=file_read "
                "1|verify: [0-9_]+ bytes match"
                "1|Unmount time: [0-9_]+ ms"
                "1|Benchmark Complete"
            )
            SP_FORBID=( "VERIFY MISMATCH" "VERIFY: " "NO FAT32 VOLUME" "SKIPPED" "FAILED" "failed" )
            ;;
        demo_shell)
            SP_PATH="src/DEMO/SD_demo_shell.spin2"; SP_TIMEOUT=90; SP_DEFS="-D SHELL_SELFTEST"
            SP_REQ=(
                "1|SHELL_SELFTEST: script complete"
                "1|Mounted successfully"
                "1|Creating demo files\.\.\."
                "1|Writing HELLO\.TXT \([0-9]+ bytes\)"
                "1|Writing README\.TXT \([0-9]+ bytes\)"
                "1|Writing NUMBERS\.TXT \([0-9]+ bytes\)"
                "1|Demo files created\."
                "1|Directory of "
                "1|[0-9]+ file\(s\), [0-9]+ KB"
                "2|Hello from the P2 SD Card Filesystem!"
                "2|\[[0-9]+ bytes\]"
                "1|Copied [0-9]+ bytes to COPY\.TXT"
                "1|Renamed 'COPY\.TXT' to 'MOVED\.TXT'"
                "1|Deleted: MOVED\.TXT"
                "1|Created: SHDIR"
                "1|Removed: SHDIR"
                "1|Total: +[0-9]+ sectors"
                "1|Free: +[0-9]+ sectors"
                "1|Driver Version: [0-9]+\.[0-9]+"
                "1|SD card unmounted"
            )
            SP_FORBID=( "ailed" "AILED" "ERROR" "not recognized" "Syntax error" "not found" "Cannot" "INCOMPLETE" "not mounted" )
            ;;
        # The examples print values with udec() and zstr() without the trailing underscore, which makes the
        # debug channel print the expression too ("Wrote bytes_written = 27 bytes"). Every pattern below
        # that holds a value therefore allows an optional "<expression> = " ahead of it, so it reads the
        # transcript whichever of the two forms the terminal shows.
        example_read_write)
            SP_PATH="src/EXAMPLES/SD_example_read_write.spin2"
            SP_REQ=(
                "1|=== SD Read/Write Example ==="
                "1|Card mounted, volume: "
                "1|Wrote ([^0-9]*= )?27 bytes"
                "1|File size: ([^0-9]*= )?27 bytes"
                "1|Read ([^0-9]*= )?27 bytes: .*Hello from the Propeller 2!"
                "1|=== Done ==="
            )
            SP_FORBID=( "FAILED" )
            ;;
        example_multicog)
            # The transcript is cleaned the way lib_verdict.sh cleans every log, which starts a new line at each
            # "Cog": the banner "SD Multi-Cog Example" is cut there, so its two halves are two markers.
            SP_PATH="src/EXAMPLES/SD_example_multicog.spin2"
            SP_REQ=(
                "1|=== SD Multi-"
                "1|Cog Example ==="
                "1|\[Main\] Test files ready"
                "1|\[Reader\] File size: ([^0-9]*= )?350 bytes"
                "1|\[Reader\] Read complete: ([^0-9]*= )?350 bytes total"
                "1|\[Main\] Write complete: ([^0-9]*= )?20 lines"
                "1|=== Done -- both cogs completed successfully ==="
            )
            SP_FORBID=( "FAILED" "Failed" )
            ;;
        example_directory_walk)
            SP_PATH="src/EXAMPLES/SD_example_directory_walk.spin2"
            SP_REQ=(
                "1|=== SD Directory Walk Example ==="
                "1|Volume: "
                "1|--- Root Directory ---"
                "1|--- EXDIR contents \(via directory handle\) ---"
                "1|\[FILE\] .*FILE_A\.TXT.* 18 bytes"
                "=1|\[FILE\] .*TEMP\.TXT.* 14 bytes"
                "=1|\[FILE\] .*FILE_B\.TXT.* 18 bytes"
                "1|Deleted TEMP\.TXT"
                "1|Renamed FILE_B\.TXT -> RENAMED\.TXT"
                "1|--- EXDIR after changes ---"
                "=1|\[FILE\] .*RENAMED\.TXT.* 18 bytes"
                "1|=== Done ==="
            )
            SP_FORBID=( "FAILED" )
            ;;
        example_data_logger)
            SP_PATH="src/EXAMPLES/SD_example_data_logger.spin2"
            SP_REQ=(
                "1|=== SD Data Logger Example ==="
                "1|Log file open, writing ([^0-9]*= )?20 entries\.\.\."
                "1|Synced at entry ([^0-9]*= )?5([^0-9_]|$)"
                "1|Synced at entry ([^0-9]*= )?10([^0-9_]|$)"
                "1|Synced at entry ([^0-9]*= )?15([^0-9_]|$)"
                "1|Synced at entry ([^0-9]*= )?20([^0-9_]|$)"
                "1|Log file closed -- ([^0-9]*= )?20 entries on the card"
                "1|=== Done -- ([^0-9]*= )?20 entries logged ==="
            )
            SP_FORBID=( "FAILED" "Cannot create" )
            ;;
        *)
            return 1
            ;;
    esac
    return 0
}

# --- The judge --------------------------------------------------------------------------------------
_sp_why() {   # _sp_why <reason> -- appends to SP_WHY
    SP_WHY="${SP_WHY}${SP_WHY:+; }$1"
}

_sp_count() {   # _sp_count <text> <ERE> -> the number of occurrences
    printf '%s\n' "$1" | LC_ALL=C grep -aoE -- "$2" 2>/dev/null | wc -l | tr -d ' '
}

# sp_judge <program> <logfile>
# Sets SP_PASS (true | false) and SP_WHY (the reasons, '; ' separated, empty on a pass). Returns 2 for a
# program name that does not exist, else 0.
sp_judge() {
    local prog="$1" log="$2" text entry need pat have exact first
    SP_PASS=false
    SP_WHY=""
    _sp_spec "$prog" || return 2
    rv_scan_markers "$log"
    rv_completion "$log"
    if [[ "$RV_ERR_SCANNED" -ne 1 ]]; then
        _sp_why "the log is missing, empty or unreadable"
        return 0
    fi
    text="$RV_ERR_CLEAN"
    if [[ "$SP_ENDS" == yes && "$RV_RAN_TO_COMPLETION" != true ]]; then
        _sp_why "no END_SESSION in the log: the program did not run to its end"
    fi
    if [[ "$RV_ERR_COUNT" -gt 0 ]]; then
        first="$(printf '%s\n' "$text" | LC_ALL=C grep -aE -- "$RV_ERR_PATTERN" 2>/dev/null | head -1 | cut -c1-100)"
        _sp_why "the generic failure scan found ${RV_ERR_COUNT} marker(s)${first:+, first: $first}"
    fi
    for entry in "${SP_REQ[@]}"; do
        need="${entry%%|*}"
        pat="${entry#*|}"
        exact=false
        if [[ "$need" == =* ]]; then exact=true; need="${need#=}"; fi
        have="$(_sp_count "$text" "$pat")"
        if [[ "$exact" == true ]]; then
            [[ "$have" -ne "$need" ]] && _sp_why "required marker [$pat] appears ${have} time(s), exactly ${need} wanted"
        else
            [[ "$have" -lt "$need" ]] && _sp_why "required marker [$pat] appears ${have} time(s), at least ${need} wanted"
        fi
    done
    for pat in "${SP_FORBID[@]}"; do
        have="$(_sp_count "$text" "$pat")"
        [[ "$have" -gt 0 ]] && _sp_why "forbidden text [$pat] appears ${have} time(s)"
    done
    [[ -z "$SP_WHY" ]] && SP_PASS=true
    return 0
}

# --- Fixtures and the proof that the judge can fail --------------------------------------------------
_sp_get() {   # _sp_get <file> <key> -- prints every value of the key, one per line; returns 1 when absent
    local line found=1
    while IFS= read -r line || [[ -n "$line" ]]; do
        case "$line" in
            "#"*) ;;
            "$2="*) printf '%s\n' "${line#*=}"; found=0 ;;
        esac
    done < "$1"
    return $found
}

_sp_self_test() {
    local work exp name prog logname verdict want_has line failures=0 checked=0 proven=0 broken=0
    local judged scratch pat entry
    work="$(mktemp -d "${TMPDIR:-/tmp}/run_shipped_programs.XXXXXX")" || { echo "cannot make a scratch directory" >&2; return 2; }
    SELFTEST_WORK="$work"
    trap 'rm -rf "$SELFTEST_WORK"' EXIT
    if ! ls "$FIXTURES"/*.expect >/dev/null 2>&1; then
        echo "REFUSING -- no .expect files in $FIXTURES (finding none means the path is wrong)" >&2
        return 2
    fi
    for exp in "$FIXTURES"/*.expect; do
        name="$(basename "$exp" .expect)"
        prog="$(_sp_get "$exp" program)" || { echo "FAIL $name: no program="; failures=$((failures + 1)); continue; }
        logname="$(_sp_get "$exp" log)" || { echo "FAIL $name: no log="; failures=$((failures + 1)); continue; }
        verdict="$(_sp_get "$exp" verdict)" || { echo "FAIL $name: no verdict="; failures=$((failures + 1)); continue; }
        [[ -r "$FIXTURES/$logname" ]] || { echo "FAIL $name: fixture log $logname missing"; failures=$((failures + 1)); continue; }
        judged="$work/$name.log"
        cp "$FIXTURES/$logname" "$judged"
        # drop= lines are removed from the log; append= lines are added at its end.
        while IFS= read -r line; do
            [[ -n "$line" ]] && { LC_ALL=C grep -avE -- "$line" "$judged" > "$judged.t"; mv "$judged.t" "$judged"; }
        done < <(_sp_get "$exp" drop)
        while IFS= read -r line; do
            [[ -n "$line" ]] && printf '%s\n' "$line" >> "$judged"
        done < <(_sp_get "$exp" append)
        sp_judge "$prog" "$judged" || { echo "FAIL $name: no such program: $prog"; failures=$((failures + 1)); continue; }
        checked=$((checked + 1))
        if [[ "$verdict" == pass && "$SP_PASS" != true ]]; then
            echo "FAIL $name: expected a pass, judged a fail: $SP_WHY"; failures=$((failures + 1)); continue
        fi
        if [[ "$verdict" == fail && "$SP_PASS" == true ]]; then
            echo "FAIL $name: expected a fail, judged a pass"; failures=$((failures + 1)); continue
        fi
        if [[ "$verdict" == fail ]]; then
            while IFS= read -r want_has; do
                [[ -z "$want_has" ]] && continue
                case "$SP_WHY" in
                    *"$want_has"*) ;;
                    *) echo "FAIL $name: the reasons [$SP_WHY] lack [$want_has]"; failures=$((failures + 1)) ;;
                esac
            done < <(_sp_get "$exp" why_has)
        fi
        echo "ok   $name: $prog judged $SP_PASS${SP_WHY:+ ($SP_WHY)}"

        # The proof that this judge can fail: break a passing fixture on purpose, in every way the markers cover.
        # Each broken copy gets a file name of its own: lib_verdict.sh keeps the cleaned text of the last log it read
        # and recognises a log by path, size and modification second, so two copies of equal size written in one second
        # under one name would be judged as the first.
        [[ "$verdict" == pass ]] || continue
        _sp_spec "$prog"
        broken=$((broken + 1))
        scratch="$work/$name.broken.$broken"
        if [[ "$SP_ENDS" == yes ]]; then
            LC_ALL=C grep -av "END_SESSION" "$judged" > "$scratch"
            sp_judge "$prog" "$scratch"
            if [[ "$SP_PASS" == true || "$SP_WHY" != *"no END_SESSION"* ]]; then
                echo "FAIL $name: with its END_SESSION lines removed the judge said [$SP_WHY]"; failures=$((failures + 1))
            else
                proven=$((proven + 1))
            fi
        fi
        broken=$((broken + 1))
        scratch="$work/$name.broken.$broken"
        cp "$judged" "$scratch"
        printf '%s\n' "[2026-11-20T00:00:00.000] Cog0  FATAL: injected by the self-test" >> "$scratch"
        sp_judge "$prog" "$scratch"
        if [[ "$SP_PASS" == true || "$SP_WHY" != *"generic failure scan"* ]]; then
            echo "FAIL $name: with a FATAL line appended the judge said [$SP_WHY]"; failures=$((failures + 1))
        else
            proven=$((proven + 1))
        fi
        _sp_spec "$prog"
        for entry in "${SP_REQ[@]}"; do
            pat="${entry#*|}"
            broken=$((broken + 1))
            scratch="$work/$name.broken.$broken"
            LC_ALL=C grep -avE -- "$pat" "$judged" > "$scratch"
            _sp_spec "$prog"
            sp_judge "$prog" "$scratch"
            if [[ "$SP_PASS" == true || "$SP_WHY" != *"[$pat]"* ]]; then
                echo "FAIL $name: with the lines of [$pat] removed the judge said [${SP_WHY:-pass}]"; failures=$((failures + 1))
            else
                proven=$((proven + 1))
            fi
        done
    done
    # The card gate, against stubs in a temporary tools/ tree.
    _sp_gate_self_test "$work/gate-tree"
    failures=$((failures + GATE_FAILS))
    echo ""
    echo "run_shipped_programs self-test: ${checked} fixture(s) judged, ${proven} deliberate break(s) failed as they must, ${GATE_CHECKS} card-gate check(s), ${failures} problem(s)"
    [[ $failures -eq 0 && $checked -gt 0 && $GATE_CHECKS -gt 0 ]]
}

# --- Bench ------------------------------------------------------------------------------------------
RESULT_LINES=()
_sp_record() {   # _sp_record <program> <PASS|FAIL|NOT RUN|BUILT> <detail>
    RESULT_LINES+=("$(printf '%-24s %-8s %s' "$1" "$2" "$3")")
}

_sp_build_one() {   # _sp_build_one <program>
    local out rc
    _sp_spec "$1"
    out="$("$SCRIPT_DIR/run_test.sh" "../$SP_PATH" --build-only $SP_DEFS 2>&1)"
    rc=$?
    if [[ $rc -eq 0 ]]; then
        _sp_record "$1" BUILT "$(printf '%s\n' "$out" | grep -a 'BUILD-ONLY:' | sed 's/.*md5=/md5=/')"
        return 0
    fi
    _sp_record "$1" FAIL "the build failed (run_test.sh --build-only exit $rc)"
    return 1
}

_sp_bench_one() {   # _sp_bench_one <program> <external flag>
    local prog="$1" ext="$2" base pre post log rc
    _sp_spec "$prog"
    base="$(basename "$SP_PATH" .spin2)"
    pre="$(ls "$LOG_DIR/${base}_"*.log 2>/dev/null | sort)"
    echo "  running ${prog} (timeout ${SP_TIMEOUT} s) ..."
    "$SCRIPT_DIR/run_test.sh" "../$SP_PATH" -t "$SP_TIMEOUT" $ext $SP_DEFS >/dev/null 2>&1
    rc=$?
    post="$(ls "$LOG_DIR/${base}_"*.log 2>/dev/null | sort)"
    log="$(comm -13 <(printf '%s\n' "$pre") <(printf '%s\n' "$post") | grep -v '^$' | tail -1)"
    if [[ -z "$log" ]]; then
        _sp_record "$prog" FAIL "no log was written for this run (run_test.sh exit $rc)"
        return 1
    fi
    sp_judge "$prog" "$log"
    if [[ "$SP_PASS" == true && $rc -eq 0 ]]; then
        _sp_record "$prog" PASS "$(basename "$log")"
        return 0
    fi
    _sp_record "$prog" FAIL "run_test.sh exit $rc; ${SP_WHY:-markers all present}; $(basename "$log")"
    return 1
}

# --- The card gate ---------------------------------------------------------------------------------
# _sp_card_gate <external flag>: identifies the card in the socket (SD_card_identify through run_test.sh) and judges
# the transcript with card_gate.py --step1; every gate after the first that passed must also name the card the first
# one named (--same-as <first log> --require-cid, the rule run_regression.sh's _card_gate applies). Returns 0 when the
# card may be written, 20 when it may not or could not be judged. Sets GATE_VERDICT (never empty after a refusal) and,
# on the first pass, GATE_FIRST_LOG.
GATE_FIRST_LOG=""
GATE_VERDICT=""
_sp_card_gate() {
    local ext="$1" console log exit_code verdict rc same
    GATE_VERDICT=""
    console=$(mktemp "${TMPDIR:-/tmp}/sp_card_gate.XXXXXX") || { GATE_VERDICT="card gate: CANNOT JUDGE (cannot create a scratch file)"; return 20; }
    "$SCRIPT_DIR/run_test.sh" "$PROJECT_ROOT/src/UTILS/SD_card_identify.spin2" -t 120 $ext > "$console" 2>&1
    exit_code=$?
    log=$(grep -a 'Log file: ' "$console" | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//')
    rm -f "$console"
    if [[ -z "$log" || ! -f "$log" ]]; then
        verdict="card gate: CANNOT JUDGE (the identity program left no log; run_test.sh exit $exit_code)"
        rc=2
    elif [[ $exit_code -ne 0 ]]; then
        verdict="card gate: CANNOT JUDGE (the identity program ended with run_test.sh exit $exit_code: only exit 0 is an answer)"
        rc=2
    elif ! command -v python3 >/dev/null 2>&1; then
        verdict="card gate: CANNOT JUDGE (python3 is not installed, and card_gate.py needs it)"
        rc=2
    else
        verdict=$(python3 -I "$SCRIPT_DIR/card_gate.py" "$log" --step1)
        rc=$?
        if [[ $rc -ne 0 && -z "$verdict" ]]; then
            verdict="card gate: CANNOT JUDGE (card_gate.py --step1 printed nothing; exit $rc)"
        fi
        if [[ $rc -eq 0 && -n "$GATE_FIRST_LOG" ]]; then
            same=$(python3 -I "$SCRIPT_DIR/card_gate.py" "$log" --same-as "$GATE_FIRST_LOG" --require-cid)
            if [[ $? -ne 0 ]]; then
                verdict="${same:-card gate: CANNOT JUDGE (card_gate.py --same-as printed nothing)}: the card in the socket is not the one this run began with"
                rc=1
            fi
        fi
    fi
    GATE_VERDICT="$verdict"
    if [[ $rc -ne 0 ]]; then
        [[ -n "$GATE_VERDICT" ]] || GATE_VERDICT="card gate: CANNOT JUDGE (no verdict; exit $rc)"
        return 20
    fi
    [[ -n "$GATE_FIRST_LOG" ]] || GATE_FIRST_LOG="$log"
    return 0
}

# _sp_gate_self_test: the gate against stub programs in a temporary tree named tools/ (the script's own location check),
# proving that every way the gate can fail ends in exit 20 and that a permitted card passes both checks. Sets
# GATE_CHECKS and GATE_FAILS.
GATE_CHECKS=0
GATE_FAILS=0
_sp_gate_case() {   # _sp_gate_case <name> <want rc> <must say> -- runs the copied script's --self-test-gate under the env set by the caller
    local name="$1" want="$2" say="$3" out rc
    rm -f "$GATE_TREE/n" "$GATE_TREE/calls"
    out=$(cd "$GATE_TREE/tools" && bash ./run_shipped_programs.sh --self-test-gate 2>&1)
    rc=$?
    GATE_CHECKS=$((GATE_CHECKS + 1))
    if [[ $rc -ne $want ]]; then
        echo "FAIL gate $name: exit $rc, wanted $want: $(printf '%s' "$out" | head -c 300)"; GATE_FAILS=$((GATE_FAILS + 1)); return
    fi
    case "$out" in
        *"$say"*) ;;
        *) echo "FAIL gate $name: the output lacks [$say]: $(printf '%s' "$out" | head -c 300)"; GATE_FAILS=$((GATE_FAILS + 1)); return ;;
    esac
    case "$out" in
        *"card gate: card gate"*|*"Card gate: card gate"*) echo "FAIL gate $name: the verdict names the gate twice: $out"; GATE_FAILS=$((GATE_FAILS + 1)); return ;;
    esac
    echo "ok   gate $name: exit $rc"
}
_sp_gate_self_test() {
    local tree="$1"
    GATE_TREE="$tree"
    mkdir -p "$tree/tools" "$tree/src/UTILS" || { echo "FAIL gate: cannot make $tree/tools"; GATE_FAILS=$((GATE_FAILS + 1)); return; }
    cp "$SCRIPT_DIR/run_shipped_programs.sh" "$SCRIPT_DIR/lib_verdict.sh" "$tree/tools/" || { echo "FAIL gate: cannot copy the script"; GATE_FAILS=$((GATE_FAILS + 1)); return; }
    cat > "$tree/tools/run_test.sh" <<'STUB_RUN_TEST'
#!/bin/bash
n=$(cat "$STUB_DIR/n" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$STUB_DIR/n"
if [ -z "$STUB_NO_LOG" ]; then
    log="$STUB_DIR/identify_$n.log"
    echo "identify $n" > "$log"
    [ -n "$STUB_MISSING_LOG" ] && log="$STUB_DIR/not_there.log"
    echo "Log file: $log"
fi
exit "${STUB_RT_EXIT:-0}"
STUB_RUN_TEST
    cat > "$tree/tools/card_gate.py" <<'STUB_CARD_GATE'
import os, sys
a = sys.argv[1:]
with open(os.path.join(os.environ["STUB_DIR"], "calls"), "a") as f:
    f.write(" ".join(a) + "\n")
if "--same-as" in a:
    rc = int(os.environ.get("STUB_SAME_RC", "0"))
    print("card gate: stub same-card verdict, exit %d" % rc)
else:
    rc = int(os.environ.get("STUB_STEP1_RC", "0"))
    print("card gate: stub PERMITTED, exit %d" % rc)
sys.exit(rc)
STUB_CARD_GATE
    chmod +x "$tree/tools/run_test.sh"
    export STUB_DIR="$tree"
    unset STUB_NO_LOG STUB_MISSING_LOG STUB_RT_EXIT STUB_STEP1_RC STUB_SAME_RC
    _sp_gate_case "a permitted card passes both checks" 0 "Card gate: stub PERMITTED"
    GATE_CHECKS=$((GATE_CHECKS + 1))
    if [[ "$(grep -c -- '--step1' "$tree/calls")" == 2 && "$(grep -c -- '--same-as' "$tree/calls")" == 1 ]] \
        && grep -q -- "identify_2.log --same-as $tree/identify_1.log --require-cid" "$tree/calls"; then
        echo "ok   gate the second check is --same-as the first log with --require-cid"
    else
        echo "FAIL gate the second check did not name the first log and --require-cid: $(tr '\n' '|' < "$tree/calls")"; GATE_FAILS=$((GATE_FAILS + 1))
    fi
    STUB_RT_EXIT=3 _sp_gate_case "run_test.sh exit nonzero" 20 "CANNOT JUDGE"
    STUB_NO_LOG=1 _sp_gate_case "no log" 20 "left no log"
    STUB_MISSING_LOG=1 _sp_gate_case "a log that is not there" 20 "left no log"
    STUB_STEP1_RC=1 _sp_gate_case "card_gate.py exit 1" 20 "stub PERMITTED, exit 1"
    STUB_STEP1_RC=2 _sp_gate_case "card_gate.py exit 2" 20 "stub PERMITTED, exit 2"
    STUB_STEP1_RC=3 _sp_gate_case "card_gate.py exit 3" 20 "stub PERMITTED, exit 3"
    STUB_SAME_RC=1 _sp_gate_case "a changed card on the second check" 20 "not the one this run began with"
    STUB_SAME_RC=2 _sp_gate_case "an unjudgeable second check" 20 "not the one this run began with"
    unset STUB_DIR
}

_sp_usage() {
    echo "Usage: $0 --list"
    echo "       $0 --build-only [<program>...]"
    echo "       $0 --card-is-scratch [--external] [<program>...]    (needs the bench; the card is written)"
    echo "       $0 --judge <program> <logfile>                      (no hardware)"
    echo "       $0 --self-test                                      (no hardware)"
    echo "Programs: $ALL_PROGRAMS"
    echo "A bench run identifies the card and asks card_gate.py before every program, and exits 20 (nothing more is run)"
    echo "when the card is refused, cannot be judged, or is not the one the first check named."
}

# --- Main -------------------------------------------------------------------------------------------
MODE=run
SCRATCH_OK=false
EXTERNAL_FLAG=""
SELECTED=()
JUDGE_PROG=""
JUDGE_LOG=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)            MODE=list; shift ;;
        --build-only)      MODE=build; shift ;;
        --self-test)       MODE=selftest; shift ;;
        --self-test-gate)  MODE=gatecheck; shift ;;
        --card-is-scratch) SCRATCH_OK=true; shift ;;
        --external)        EXTERNAL_FLAG="--external"; shift ;;
        --judge)
            if [[ -z "${2-}" || -z "${3-}" ]]; then echo "Error: --judge needs a program and a log file" >&2; _sp_usage; exit 2; fi
            MODE=judge; JUDGE_PROG="$2"; JUDGE_LOG="$3"; shift 3
            ;;
        -h|--help)         _sp_usage; exit 0 ;;
        -*)                echo "Error: unknown option: $1" >&2; _sp_usage; exit 2 ;;
        *)
            if ! _sp_spec "$1"; then echo "Error: no such program: $1 (programs: $ALL_PROGRAMS)" >&2; exit 2; fi
            SELECTED+=("$1")
            shift
            ;;
    esac
done
[[ ${#SELECTED[@]} -eq 0 ]] && SELECTED=($ALL_PROGRAMS)

case "$MODE" in
    list)
        for p in $ALL_PROGRAMS; do
            _sp_spec "$p"
            printf '%-24s %-48s timeout %-4s %s required marker(s), %s forbidden\n' "$p" "$SP_PATH" "$SP_TIMEOUT" "${#SP_REQ[@]}" "${#SP_FORBID[@]}"
        done
        exit 0
        ;;
    selftest)
        _sp_self_test
        exit $?
        ;;
    gatecheck)
        # Run by --self-test on a copy of this script in a stub tree: the card gate twice (the second check names the
        # first), as a bench run does before each of two programs, and no program.
        for gate_check in 1 2; do
            if ! _sp_card_gate "$EXTERNAL_FLAG"; then
                echo "Error: $GATE_VERDICT" >&2
                exit 20
            fi
            echo "Card gate: ${GATE_VERDICT#card gate: }"
        done
        exit 0
        ;;
    judge)
        if ! _sp_spec "$JUDGE_PROG"; then echo "Error: no such program: $JUDGE_PROG" >&2; exit 2; fi
        sp_judge "$JUDGE_PROG" "$JUDGE_LOG"
        if [[ "$SP_PASS" == true ]]; then
            echo "PASS $JUDGE_PROG"
            exit 0
        fi
        echo "FAIL $JUDGE_PROG: $SP_WHY"
        exit 1
        ;;
    build)
        bad=0
        for p in "${SELECTED[@]}"; do _sp_build_one "$p" || bad=1; done
        printf '%s\n' "${RESULT_LINES[@]}"
        exit $bad
        ;;
esac

# A bench run: the card is written.
if [[ "$SCRATCH_OK" != true ]]; then
    echo "Error: a bench run writes the card (the examples make and delete files, the benchmark writes raw sectors from 200,000 up);" >&2
    echo "       pass --card-is-scratch to say the card in the socket may be written." >&2
    exit 2
fi
# The card gate runs before every program: the first identify must be PERMITTED, and every later one must also name the
# card the first one named. A refusal ends the run (exit 20); the programs after it are recorded NOT RUN.
bad=0
for p in "${SELECTED[@]}"; do
    if ! _sp_card_gate "$EXTERNAL_FLAG"; then
        echo "Error: $GATE_VERDICT" >&2
        echo "       the card in the socket may not be written; $p was not run." >&2
        skipping=false
        for q in "${SELECTED[@]}"; do
            [[ "$q" == "$p" ]] && skipping=true
            [[ "$skipping" == true ]] && _sp_record "$q" "NOT RUN" "the card gate refused the card (exit 20)"
        done
        echo ""
        echo "Shipped programs:"
        printf '%s\n' "${RESULT_LINES[@]}"
        exit 20
    fi
    echo "Card gate: ${GATE_VERDICT#card gate: }"
    _sp_bench_one "$p" "$EXTERNAL_FLAG" || bad=1
done
echo ""
echo "Shipped programs:"
printf '%s\n' "${RESULT_LINES[@]}"
exit $bad
