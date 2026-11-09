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
# Usage:  ./run_apparatus.sh [--list | --compile-only] [--only NAME]... [--external]
#   --list          print the command for every run and run nothing (no hardware is touched)
#   --compile-only  compile every build it would run, each source with its -D set, with the
#                   compile command run_test.sh builds (see compile_build below), and run and
#                   download nothing (no hardware is touched). Each command is echoed first
#   --only          run only the .expect named NAME (its file name without .expect); repeatable
#   --external      pass --external to run_test.sh (the external SD header)
#   --usb-dump      pass -u to run_test.sh: pnut-term-ts also dumps the raw USB bytes, below its
#                   text decoding, so a run that emits non-text bytes keeps them exactly
# Each run's run_test.sh console is kept in logs/run_apparatus_<timestamp>/<NAME>.console.
# Exit: 0 every run matched its .expect and no twin is missing (--compile-only: every build
#       compiled and no twin is missing); 1 a mismatch, a missing .expect or (--compile-only) a
#       build that did not compile; 2 cannot run (not in tools/, no lib_verdict.sh, no .expect
#       files).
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
        --compile-only) COMPILE_ONLY=true; shift ;;
        --only)
            if [[ -z "${2:-}" ]]; then echo "run_apparatus: --only needs a name" >&2; exit 2; fi
            ONLY+=("$2"); shift 2 ;;
        --external)     EXTERNAL=true; shift ;;
        --usb-dump)     USB_DUMP=true; shift ;;
        -h|--help)      sed -n '2,37p' "$0"; exit 0 ;;
        *)              echo "run_apparatus: unknown option: $1" >&2; exit 2 ;;
    esac
done
if [[ "$LIST_ONLY" == true && "$COMPILE_ONLY" == true ]]; then
    echo "run_apparatus: --list and --compile-only are exclusive" >&2
    exit 2
fi

# --- THE COMPILE STEP, AS run_test.sh BUILDS IT (--compile-only) ---
# run_test.sh has no compile-only mode, so its compile command is rebuilt here from the same
# parts, in the same order: it cds to the source's directory, and runs
#     pnut-ts -d <cache flags> <pin define> <stack define> <-D defines> -I <src> -I <src/UTILS>
#             -I <src/DEMO> -I <src/regression-tests> <basename>.spin2
# with each -I relative to that directory (pnut-ts takes no absolute -I), and the cache flags
# chosen from the installed compiler's version: below v1.55.5 --cache-verify, otherwise --cache,
# and none under USE_CACHE=0; CACHE_VERIFY=0 or 1 forces the choice, as there. run_apparatus never
# passes --stack-report, so the stack define is always empty. A change to run_test.sh's
# COMPILE_CMD must be made here too, or this mode certifies a build the bench does not run.
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CA_CACHE_FLAGS=""
if [[ "$COMPILE_ONLY" == true ]]; then
    _ca_version="$(pnut-ts --version 2>&1 | head -1)"
    echo "run_apparatus: compiler ${_ca_version:-UNKNOWN -- pnut-ts did not report a version}"
    _ca_num=""
    if [[ "$_ca_version" =~ v?([0-9]+)\.([0-9]+)\.([0-9]+) ]]; then
        _ca_num=$(( BASH_REMATCH[1] * 1000000 + BASH_REMATCH[2] * 1000 + BASH_REMATCH[3] ))
    fi
    _ca_verify=${CACHE_VERIFY:-auto}
    if [[ "$_ca_verify" == "auto" ]]; then
        if [[ -n "$_ca_num" && "$_ca_num" -ge 1055005 ]]; then _ca_verify=0; else _ca_verify=1; fi
    fi
    if [[ "$_ca_verify" == "1" ]]; then
        CA_CACHE_FLAGS="--cache-verify --cache-dir $PROJECT_ROOT/.pnut-cache"
    elif [[ "${USE_CACHE:-}" == "0" ]]; then
        CA_CACHE_FLAGS=""
    else
        CA_CACHE_FLAGS="--cache --cache-dir $PROJECT_ROOT/.pnut-cache"
    fi
fi

_ca_relpath() {   # _ca_relpath <target> <from> -- as run_test.sh's _relpath
    python3 -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$2"
}

# compile_build <source, relative to tools/> <defines> -- echoes the command, then compiles.
# Returns 0 when pnut-ts exits 0 and the .bin exists, 1 otherwise; prints the compiler's
# output only on a failure.
compile_build() {
    local src="$1" defines="$2" dir base d flags pin="" out rc
    dir="$(cd "$(dirname "$src")" && pwd)"
    base="$(basename "$src" .spin2)"
    flags=""
    for d in $defines; do
        flags="$flags -D $d"
    done
    [[ "$EXTERNAL" == true ]] && pin="-D SD_PINS_EXTERNAL"
    local ccmd="pnut-ts -d $CA_CACHE_FLAGS $pin $flags -I $(_ca_relpath "$PROJECT_ROOT/src" "$dir")/ -I $(_ca_relpath "$PROJECT_ROOT/src/UTILS" "$dir")/ -I $(_ca_relpath "$PROJECT_ROOT/src/DEMO" "$dir")/ -I $(_ca_relpath "$PROJECT_ROOT/src/regression-tests" "$dir")/ $base.spin2"
    echo "+ (cd $dir && $ccmd)"
    out="$(cd "$dir" && $ccmd 2>&1)"
    rc=$?
    if [[ $rc -ne 0 || ! -f "$dir/$base.bin" ]]; then
        printf '%s\n' "$out" | sed 's/^/    /'
        return 1
    fi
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
    echo "run_apparatus: --compile-only: $TOTAL build(s), $COMPILED compiled, $FAILED failed; nothing downloaded"
    [[ $FAILED -eq 0 && $COMPILED -eq $TOTAL ]] && exit 0
    exit 1
fi
if [[ "$LIST_ONLY" == true ]]; then
    echo "run_apparatus: $TOTAL run(s) listed, none run"
    [[ $FAILED -eq 0 ]] && exit 0
    exit 1
fi
echo "run_apparatus: $TOTAL run(s), $MATCHED matched, $FAILED failed; consoles in $OUT_DIR"
[[ $FAILED -eq 0 && $MATCHED -eq $TOTAL ]] && exit 0
exit 1
