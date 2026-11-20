#!/usr/bin/env bash
# run_apparatus.sh -- certifies the test apparatus on the bench, before any suite counts.
#
# WHAT IT RUNS. Every .expect file in src/regression-tests/apparatus/ names one run: a probe
# source (source=, relative to that directory), the -D symbols it is built with (defines=, space
# separated; CONTROL builds a probe's control twin) and the run_test.sh -t it needs (timeout=).
# Each is run through ./run_test.sh, one after another, and the command is echoed before it runs.
# The probes are deliberately wrong programs: each makes exactly one thing go wrong, and its
# .expect states what the log must then hold (the keys rv_compare_expect in lib_verdict.sh
# defines). The control twin, built from the same source with -D CONTROL, must pass.
#
# HOW IT JUDGES. Each run's log, the one run_test.sh names on its "Log file:" line, and its exit
# code go to rv_compare_expect, the function check_runner_verdicts.sh proves against canned logs.
# One line is printed per run: MATCH, or MISMATCH with every disagreement. A probe source with no
# .expect for its probe build or for its control build is reported as MISSING, so a twin cannot
# drop out unnoticed.
#
# Every probe downloads to the P2. The filemap probe and the mount arms need a FAT32 card in the
# socket; the filemap probe writes three free clusters, three FAT cells per FAT and one root
# sector, and puts the cells and the sector back.
#
# Usage:  ./run_apparatus.sh [--list | --build-only] [--only NAME]... [--external]
#   --list          print the command for every run and run nothing (no hardware is touched)
#   --build-only    build every run it would make, each source with its -D set, by run_test.sh's own
#                   --build-only (the one compile command, so nothing here can drift from it), and
#                   run and download nothing (no hardware is touched). Each command is echoed first.
#                   --compile-only is the same flag under its earlier name
#   --only          run only the .expect named NAME (its file name without .expect); repeatable
#   --external      pass --external to run_test.sh (the external SD header)
#   --usb-dump      pass -u to run_test.sh: pnut-term-ts also dumps the raw USB bytes, below its
#                   text decoding, so a run that emits non-text bytes keeps them exactly
# Each run's run_test.sh console is kept in logs/run_apparatus_<timestamp>/<NAME>.console.
# Exit: 0 every run matched its .expect and no twin is missing (--build-only: every build
#       compiled and no twin is missing); 1 a mismatch, a missing .expect or (--build-only) a
#       build that did not compile; 2 cannot run (not in tools/, no lib_verdict.sh, no .expect
#       files).
#
# THE FRAMEWORK'S PROOF. A full run (no --only, not --list, not --build-only) records its outcome in
# logs/apparatus_green.txt against the digest of the framework's files (rv_framework_digest in
# lib_verdict.sh): green when every run matched, red otherwise. run_regression.sh reads that record
# and says in its result line when the framework it ran on has no green run behind it.
#
# Kept bash 3.2 clean for macOS, as lib_verdict.sh is.

set +e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" != "tools" ]]; then
    echo "run_apparatus: REFUSING -- this script must sit in tools/, beside run_test.sh" >&2
    exit 2
fi
if ! . "$SCRIPT_DIR/lib_verdict.sh"; then
    echo "run_apparatus: REFUSING -- cannot source $SCRIPT_DIR/lib_verdict.sh" >&2
    exit 2
fi
cd "$SCRIPT_DIR" || exit 2

APP_REL="../src/regression-tests/apparatus"           # relative to tools/, as run_test.sh takes it
LIST_ONLY=false
COMPILE_ONLY=false
EXTERNAL=false
USB_DUMP=false
ONLY=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)         LIST_ONLY=true; shift ;;
        --build-only|--compile-only) COMPILE_ONLY=true; shift ;;
        --only)
            if [[ -z "${2:-}" ]]; then echo "run_apparatus: --only needs a name" >&2; exit 2; fi
            ONLY+=("$2"); shift 2 ;;
        --external)     EXTERNAL=true; shift ;;
        --usb-dump)     USB_DUMP=true; shift ;;
        -h|--help)      sed -n '2,43p' "$0"; exit 0 ;;
        *)              echo "run_apparatus: unknown option: $1" >&2; exit 2 ;;
    esac
done
if [[ "$LIST_ONLY" == true && "$COMPILE_ONLY" == true ]]; then
    echo "run_apparatus: --list and --build-only are exclusive" >&2
    exit 2
fi

PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# compile_build <source, relative to tools/> <defines> -- echoes the command, then builds the source
# with run_test.sh --build-only: the compile command, the include paths and the cache choice are
# run_test.sh's own, and nothing is downloaded. Returns 0 when it exits 0, 1 otherwise; prints the
# build's output only on a failure, and on success the one BUILD-ONLY line (path and md5).
compile_build() {
    local d out rc
    local -a bcmd=(./run_test.sh "$1" --build-only)
    for d in $2; do
        bcmd+=(-D "$d")
    done
    [[ "$EXTERNAL" == true ]] && bcmd+=(--external)
    echo "+ ${bcmd[*]}"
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

# wanted <name> -- true when --only was not given, or names this run.
wanted() {
    local n
    [[ ${#ONLY[@]} -eq 0 ]] && return 0
    for n in "${ONLY[@]}"; do
        [[ "$n" == "$1" ]] && return 0
    done
    return 1
}

ESC=$'\033'
OUT_DIR="$SCRIPT_DIR/logs/run_apparatus_$(date +%y%m%d-%H%M%S)"
if [[ "$LIST_ONLY" == false && "$COMPILE_ONLY" == false ]]; then
    mkdir -p "$OUT_DIR" || { echo "run_apparatus: cannot make $OUT_DIR" >&2; exit 2; }
fi

TOTAL=0; MATCHED=0; FAILED=0; COMPILED=0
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

for exp in "$APP_REL"/*.expect; do
    name="$(basename "$exp" .expect)"
    wanted "$name" || continue
    TOTAL=$((TOTAL + 1))
    if ! source_rel="$(rv_expect_get "$exp" source)" || [[ ! -f "$APP_REL/$source_rel" ]]; then
        echo "MISMATCH $name: source= names no file in $APP_REL"
        FAILED=$((FAILED + 1))
        continue
    fi
    defines="$(rv_expect_get "$exp" defines)" || defines=""
    timeout="$(rv_expect_get "$exp" timeout)" || timeout=60

    cmd=(./run_test.sh "$APP_REL/$source_rel" -t "$timeout")
    for d in $defines; do
        cmd+=(-D "$d")
    done
    if [[ "$EXTERNAL" == true ]]; then
        cmd+=(--external)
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
    "${cmd[@]}" </dev/null >"$console" 2>&1
    rc=$?
    log="$(sed "s/${ESC}\[[0-9;]*m//g" "$console" | sed -n 's/^Log file: //p' | tail -1)"
    if rv_compare_expect "$log" "$exp" "$rc"; then
        echo "MATCH    $name: $RV_CMP_GOT"
        MATCHED=$((MATCHED + 1))
    else
        echo "MISMATCH $name: $RV_CMP_DIFF"
        echo "         got: $RV_CMP_GOT${log:+ (log $log)}"
        FAILED=$((FAILED + 1))
    fi
done

if [[ "$COMPILE_ONLY" == true ]]; then
    echo "run_apparatus: --build-only: $TOTAL build(s), $COMPILED compiled, $FAILED failed; nothing downloaded"
    [[ $FAILED -eq 0 && $COMPILED -eq $TOTAL ]] && exit 0
    exit 1
fi
if [[ "$LIST_ONLY" == true ]]; then
    echo "run_apparatus: $TOTAL run(s) listed, none run"
    [[ $FAILED -eq 0 ]] && exit 0
    exit 1
fi
echo "run_apparatus: $TOTAL run(s), $MATCHED matched, $FAILED failed; consoles in $OUT_DIR"
RESULT=red
[[ $FAILED -eq 0 && $MATCHED -eq $TOTAL ]] && RESULT=green
# A full run (every .expect, none skipped by --only) is the framework's proof, or its refutation.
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
