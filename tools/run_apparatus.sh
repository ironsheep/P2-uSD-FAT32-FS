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
# Usage:  ./run_apparatus.sh [--list] [--only NAME]... [--external]
#   --list      print the command for every run and run nothing (no hardware is touched)
#   --only      run only the .expect named NAME (its file name without .expect); repeatable
#   --external  pass --external to run_test.sh (the external SD header)
# Each run's run_test.sh console is kept in logs/run_apparatus_<timestamp>/<NAME>.console.
# Exit: 0 every run matched its .expect and no twin is missing; 1 a mismatch or a missing
#       .expect; 2 cannot run (not in tools/, no lib_verdict.sh, no .expect files).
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
EXTERNAL=false
ONLY=()

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)     LIST_ONLY=true; shift ;;
        --only)
            if [[ -z "${2:-}" ]]; then echo "run_apparatus: --only needs a name" >&2; exit 2; fi
            ONLY+=("$2"); shift 2 ;;
        --external) EXTERNAL=true; shift ;;
        -h|--help)  sed -n '2,30p' "$0"; exit 0 ;;
        *)          echo "run_apparatus: unknown option: $1" >&2; exit 2 ;;
    esac
done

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
if [[ "$LIST_ONLY" == false ]]; then
    mkdir -p "$OUT_DIR" || { echo "run_apparatus: cannot make $OUT_DIR" >&2; exit 2; }
fi

TOTAL=0; MATCHED=0; FAILED=0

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

if [[ "$LIST_ONLY" == true ]]; then
    echo "run_apparatus: $TOTAL run(s) listed, none run"
    [[ $FAILED -eq 0 ]] && exit 0
    exit 1
fi
echo "run_apparatus: $TOTAL run(s), $MATCHED matched, $FAILED failed; consoles in $OUT_DIR"
[[ $FAILED -eq 0 && $MATCHED -eq $TOTAL ]] && exit 0
exit 1
