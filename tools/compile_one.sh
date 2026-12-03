#!/bin/bash
#
# compile_one.sh - Scoped compile gate: build only what one changed path can reach
#
# Usage: ./compile_one.sh [--map] [-D <sym>]... <path>
#
#   <path>  ONE path, relative to tools/ or to the repo root, or absolute.
#   -D      Passed through to pnut-ts for every program built (repeatable), as run_test.sh
#           passes it, so a build arm can be compiled here before it reaches the bench. The
#           formatter's bench symbols (FORMAT_EXPECT_CID, FORMAT_PSN_<pos>_<hex digit>) are the
#           one exception: they go to SD_format_card, and to diagnostic-tests/
#           SD_bus_transaction_audit.spin2 when -D AUDIT_FORMAT_PROBE is among the symbols given,
#           and to no other program (THE FORMATTER'S BENCH BUILD).
#
# WHAT IT IS FOR
#   The full compile gate (./run_regression.sh --compile-only) rebuilds every suite,
#   every support vehicle and every shipped consumer. When one file changed, most of
#   that is work the change cannot reach. This script compiles the part it can.
#
# WHAT IT DOES, by what <path> is
#   not a .spin2 (doc, script, ...)  Compiles nothing, says so, exits 0.
#   a program                        Compiles exactly that file (SD_format_card also gets its
#                                    bench build, below). A program is a regression
#                                    suite (SD_RT_*_tests, always, even though a
#                                    diagnostic program names some of them as objects),
#                                    or any other .spin2 that no .spin2 names in an OBJ
#                                    section: an EXAMPLES, DEMO or UTILS program, or a
#                                    diagnostic-tests program.
#   a shared source                  Compiles every program that reaches it. A shared
#                                    source is a .spin2 that some other .spin2 names in
#                                    an OBJ section: the driver, an isp_* library, the
#                                    test framework. The programs that reach it are found
#                                    by grepping the OBJ sections of the whole tree and
#                                    following them TRANSITIVELY (a suite that includes
#                                    a utility that includes the driver reaches the
#                                    driver). The set is every regression suite that
#                                    reaches it plus every EXAMPLES / DEMO / UTILS
#                                    program that reaches it, so a public-method change
#                                    cannot pass here and break a shipped consumer, and
#                                    SD_format_card's bench build when SD_format_card is
#                                    one of them (below). A shared source that is itself
#                                    in diagnostic-tests/ (a diagnostic library) also
#                                    builds every diagnostic-tests program that reaches
#                                    it, since those are its only consumers.
#
# WHY THE GREP IS TRUSTED
#   This tree uses no preprocessor includes; the only way one file pulls in another is an
#   OBJ line of the form   name : "file"   (optionally indexed, optionally followed by
#   overrides). The match is deliberately loose -- a quoted name on a line shaped like an
#   OBJ entry is a reference even inside a comment. A loose match can only ADD a
#   program to the set (a wasted compile); it can never drop one. Object names are
#   matched by file basename, so two files of the same basename in different directories
#   are treated as one: again the error is in the direction of over-compiling.
#
# FLAGS AND CWD match the full gate, per location of the file being built:
#   src/regression-tests/*   run_regression.sh Phase 1:  cwd = that directory,
#                            -d -I <src> -I <src/UTILS> -I <src/DEMO> -I .
#   src/EXAMPLES/*           Phase 1c: cwd = that directory, -I ..
#   src/DEMO/*               Phase 1c: cwd = that directory, -I .. -I ../UTILS
#   src/UTILS/*              Phase 1c: cwd = that directory, -d -I ..; SD_format_card with -D
#                            FORMAT_EXPECT_CID takes the include set of check_compiles.sh's "#bench"
#                            entry instead (below)
#   anything else (diagnostic-tests/*, ...)
#                            run_test.sh: cwd = that directory,
#                            -d -I <src> -I <src/UTILS> -I <src/DEMO> -I <src/regression-tests>
#                            (run_test.sh also passes -l, for the listing; it leaves the binary the same)
#   The pnut-ts object cache is $PROJECT_ROOT/.pnut-cache, as everywhere else.
#
# THE FORMATTER'S BENCH BUILD
#   SD_format_card's bench build (-D FORMAT_EXPECT_CID) compiles code its user build does not:
#   isp_format_utility's refusal and the regression card table it declares
#   (src/regression-tests/isp_rt_cards.spin2). So whenever SD_format_card is one of the programs
#   built -- it is the path, or the path is a source it reaches, isp_format_utility.spin2,
#   isp_rt_cards.spin2 and the driver among them -- the bench build is compiled too, the way
#   check_compiles.sh's "#bench" entry compiles it: cwd src/UTILS, its -D symbols (read from
#   that entry, for the sample serial number $0000_0F14) and the include path
#   -I ../ -I ./ -I ../DEMO/ -I ../regression-tests/, plus any -D given here that is not a
#   bench symbol (the entry's own bench symbols name its serial number). Its binary goes
#   to a scratch directory, which is removed when the build ends and, by an EXIT trap, when the
#   run is interrupted, so src/UTILS/SD_format_card.bin stays the user build and no bench binary
#   is left behind. It is reported as "src/UTILS/SD_format_card.spin2#bench". When
#   -D FORMAT_EXPECT_CID is given here, the build of SD_format_card is itself a bench build: it
#   takes that include path, and no second one is made.
#   The bench symbols given here (FORMAT_EXPECT_CID and every FORMAT_PSN_<pos>_<hex digit>) reach
#   exactly two programs: SD_format_card, and the bus-transaction audit vehicle
#   (diagnostic-tests/SD_bus_transaction_audit.spin2) when -D AUDIT_FORMAT_PROBE is among the
#   symbols given -- the one arm of the vehicle that runs the formatter, and the one that refuses to
#   compile without them. No other program gets them. They select SD_format_card's bench arm, and
#   only it is built as one: every other program that reaches isp_format_utility (the demo shell,
#   SD_RT_format_tests, the other suites, and the vehicle without -D AUDIT_FORMAT_PROBE) is built as
#   the full gate builds it, without them, and a line says so. Given to them, those programs would
#   fail for want of the card table on their include path or of the register tier, or, for the
#   vehicle's other arms, on its #error that FORMAT_EXPECT_CID needs AUDIT_FORMAT_PROBE: a red that
#   says nothing of the change.
#   check_compiles.sh holds the sample symbols once, as FORMAT_BENCH_DEFS, for its "#bench" entry and
#   its vehicle "#fp" entry; the bench build below reads them from there.
#
# ENVIRONMENT (same meaning as in run_regression.sh and run_test.sh)
#   USE_CACHE=0      Do not use the object cache.
#   CACHE_VERIFY=1   Add --cache-verify: every cached build is compared with a clean one
#                    and the compile FAILS on a difference.
#
# A failed compile leaves no .bin: any .bin for the file is removed before it is built,
# so a stale binary from an earlier good build can never stand in for a failed one.
#
# Exit codes: 0 all compiles passed (or none was reached), 1 a compile failed,
#             4 usage error / path does not exist / run from the wrong directory.
#
# WHAT IT DOES NOT CERTIFY
#   It is NOT the full gate. It does not build the support vehicles' own roster, does not
#   run the singleton-diamond check, does not run style or documentation audits, and
#   never touches hardware. A green result here says "the programs this path reaches
#   still compile", nothing more.

RED='\033[0;31m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
NC='\033[0m'

# --- Verify we're in tools directory ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" != "tools" ]]; then
    echo -e "${RED}Error: This script must be run from the tools/ directory${NC}"
    exit 4
fi
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CACHE_DIR="$PROJECT_ROOT/.pnut-cache"

DEFINE_FLAGS=""     # every -D given, for SD_format_card and, with -D AUDIT_FORMAT_PROBE given, the audit vehicle
COMMON_DEFS=""      # every -D given but the bench symbols, for every other program
BENCH_DEFS=""       # the bench symbols given: FORMAT_EXPECT_CID and FORMAT_PSN_<pos>_<hex digit>
MAP_FLAG=""
while [[ "${1-}" == "-D" || "${1-}" == "--map" ]]; do
    if [[ "$1" == "--map" ]]; then
        MAP_FLAG="--map"
        shift
        continue
    fi
    if [[ -z "${2-}" || "$2" == -* ]]; then
        echo "Usage: $0 [--map] [-D <sym>]... <path>"
        exit 4
    fi
    DEFINE_FLAGS+=" -D $2"
    case "$2" in
        FORMAT_EXPECT_CID|FORMAT_PSN_*) BENCH_DEFS+=" -D $2" ;;
        *) COMMON_DEFS+=" -D $2" ;;
    esac
    shift 2
done

# The formatter's bench build (THE FORMATTER'S BENCH BUILD above): its include path, relative to
# src/UTILS, and whether the -D symbols given here make the build of SD_format_card one.
BENCH_INCLUDES="-I ../ -I ./ -I ../DEMO/ -I ../regression-tests/"
BENCH_GIVEN=0
[[ " $DEFINE_FLAGS " == *" -D FORMAT_EXPECT_CID "* ]] && BENCH_GIVEN=1
FORMATTER="$PROJECT_ROOT/src/UTILS/SD_format_card.spin2"
AUDIT_VEHICLE="$PROJECT_ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2"
PROBE_GIVEN=0       # -D AUDIT_FORMAT_PROBE was given: the vehicle then takes the bench symbols too
[[ " $DEFINE_FLAGS " == *" -D AUDIT_FORMAT_PROBE "* ]] && PROBE_GIVEN=1
BENCH_SCRATCH=""    # the bench build's scratch directory while it exists; the EXIT trap removes it

if [[ $# -ne 1 || "$1" == -* ]]; then
    echo "Usage: $0 [--map] [-D <sym>]... <path>"
    echo "  --map also writes <program>.map beside each .bin: the hub address of every"
    echo "  object's DAT, VAR and symbols, for questions about where something landed."
    echo "  <path> is ONE file, relative to tools/ or the repo root, or absolute."
    echo "  -D <sym> is passed through to pnut-ts for every program built (repeatable), as"
    echo "  run_test.sh does, so a build arm can be compiled before it reaches the bench. The"
    echo "  formatter's bench symbols (FORMAT_EXPECT_CID, FORMAT_PSN_*) reach SD_format_card, and the"
    echo "  audit vehicle when -D AUDIT_FORMAT_PROBE is given, and no other program."
    exit 4
fi

# --- Resolve the argument to an absolute path ---
ARG="$1"
ABS=""
for cand in "$ARG" "$PROJECT_ROOT/$ARG"; do
    if [[ -f "$cand" ]]; then
        ABS="$(cd "$(dirname "$cand")" && pwd)/$(basename "$cand")"
        break
    fi
done
if [[ -z "$ABS" ]]; then
    echo -e "${RED}Error: no such file: $ARG${NC}"
    exit 4
fi

if [[ "$ABS" != *.spin2 ]]; then
    echo "No build is reached by: ${ABS#$PROJECT_ROOT/} (not a .spin2 file). Nothing compiled."
    exit 0
fi

# --- Cache flags, as run_test.sh builds them ---
if [[ "$CACHE_VERIFY" == "1" ]]; then
    CACHE_FLAGS="--cache-verify --cache-dir $CACHE_DIR"
    CACHE_NOTE="cache VERIFY"
elif [[ "$USE_CACHE" == "0" ]]; then
    CACHE_FLAGS=""
    CACHE_NOTE="cache DISABLED"
else
    CACHE_FLAGS="--cache --cache-dir $CACHE_DIR"
    CACHE_NOTE="cache on"
fi

_relpath() {
    python3 -c "import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))" "$1" "$2"
}

# --- Index the tree: every .spin2, and the objects each one names ---
declare -A CHILDREN=()      # basename -> space-separated basenames it names in OBJ
declare -A REFERENCED=()    # basename -> 1 if some file names it
ALL_FILES=()
while IFS= read -r f; do
    [[ "$f" == *__pre.spin2 ]] && continue                                      # pnut-ts -i intermediates (check_debug_cap.sh), not sources
    ALL_FILES+=("$f")
done < <(find "$PROJECT_ROOT/src" "$PROJECT_ROOT/diagnostic-tests" -name '*.spin2' 2>/dev/null | sort)

OBJ_RE='^[[:space:]]*[A-Za-z_0-9]+(\[[^]]*\])?[[:space:]]*:[[:space:]]*"[^"]+"'
for f in "${ALL_FILES[@]}"; do
    base="$(basename "$f" .spin2)"
    kids=""
    while IFS= read -r line; do
        if [[ "$line" =~ \"([^\"]+)\" ]]; then
            kid="${BASH_REMATCH[1]}"
            kid="$(basename "$kid" .spin2)"
            kids+=" $kid"
            REFERENCED["$kid"]=1
        fi
    done < <(grep -oE "$OBJ_RE" "$f")
    CHILDREN["$base"]="${CHILDREN[$base]-}$kids"
done

# --- Compile one program with the flags its location calls for ---
FAILED=()
PASSED=0
_compile() {
    local file="$1"
    local dir base rel
    dir="$(dirname "$file")"
    base="$(basename "$file" .spin2)"
    rel="${file#$PROJECT_ROOT/}"

    # the bench symbols reach SD_format_card, and the audit vehicle when -D AUDIT_FORMAT_PROBE is given, and no
    # other program (THE FORMATTER'S BENCH BUILD)
    local flags defs="$COMMON_DEFS"
    [[ "$file" == "$FORMATTER" ]] && defs="$DEFINE_FLAGS"
    [[ "$file" == "$AUDIT_VEHICLE" && "$PROBE_GIVEN" -eq 1 ]] && defs="$DEFINE_FLAGS"
    if [[ -n "$BENCH_DEFS" && "$defs" != "$DEFINE_FLAGS" ]]; then
        echo "  note: $rel is built without the bench symbols given (${BENCH_DEFS# }): they are SD_format_card's, and the audit vehicle's with -D AUDIT_FORMAT_PROBE"
    fi
    case "$dir" in
        "$PROJECT_ROOT/src/regression-tests")
            flags="-d $CACHE_FLAGS -I $(_relpath "$PROJECT_ROOT/src" "$dir") -I $(_relpath "$PROJECT_ROOT/src/UTILS" "$dir") -I $(_relpath "$PROJECT_ROOT/src/DEMO" "$dir") -I ." ;;
        "$PROJECT_ROOT/src/EXAMPLES")
            flags="$CACHE_FLAGS -I .." ;;
        "$PROJECT_ROOT/src/DEMO")
            flags="$CACHE_FLAGS -I .. -I ../UTILS" ;;
        "$PROJECT_ROOT/src/UTILS")
            if [[ "$BENCH_GIVEN" -eq 1 && "$file" == "$FORMATTER" ]]; then
                flags="-d $CACHE_FLAGS $BENCH_INCLUDES"
            else
                flags="-d $CACHE_FLAGS -I .."
            fi ;;
        *)
            flags="-d $CACHE_FLAGS -I $(_relpath "$PROJECT_ROOT/src" "$dir")/ -I $(_relpath "$PROJECT_ROOT/src/UTILS" "$dir")/ -I $(_relpath "$PROJECT_ROOT/src/DEMO" "$dir")/ -I $(_relpath "$PROJECT_ROOT/src/regression-tests" "$dir")/" ;;
    esac

    local out
    out="$(mktemp)"
    rm -f "$dir/$base.bin"
    if (cd "$dir" && pnut-ts $flags $MAP_FLAG $defs "$base.spin2") >"$out" 2>&1 && [[ -f "$dir/$base.bin" ]]; then
        local size
        size=$(wc -c < "$dir/$base.bin" | tr -d ' ')
        echo -e "  ${GREEN}OK${NC}: $rel (${size} bytes)"
        PASSED=$((PASSED + 1))
    else
        echo -e "  ${RED}FAIL${NC}: $rel"
        grep -i error "$out" || true
        FAILED+=("$rel")
    fi
    rm -f "$out"
}

# --- Compile SD_format_card's bench build (THE FORMATTER'S BENCH BUILD above) ---
_compile_bench() {
    local dir="$PROJECT_ROOT/src/UTILS"
    local rel="src/UTILS/SD_format_card.spin2#bench"
    local defs scratch out prev_trap
    # check_compiles.sh owns the sample build's symbols: they are read from its FORMAT_BENCH_DEFS, never copied here
    defs="$(sed -n 's/^FORMAT_BENCH_DEFS="\(-D FORMAT_EXPECT_CID[^"]*\)"[[:space:]]*$/\1/p' "$SCRIPT_DIR/check_compiles.sh" | head -1)"
    if [[ -z "$defs" ]]; then
        echo -e "  ${RED}FAIL${NC}: $rel"
        echo "  the bench build's -D symbols could not be read from FORMAT_BENCH_DEFS in tools/check_compiles.sh"
        FAILED+=("$rel")
        return
    fi
    # the scratch directory holds the bench binary: an EXIT trap removes it if the run is interrupted, as
    # check_compiles.sh does for the same build, and whatever EXIT trap was in force before is put back once the
    # directory is gone
    prev_trap="$(trap -p EXIT)"
    if ! scratch="$(mktemp -d)"; then
        echo -e "  ${RED}FAIL${NC}: $rel"
        echo "  no scratch directory could be made for the bench build"
        FAILED+=("$rel")
        return
    fi
    BENCH_SCRATCH="$scratch"
    trap 'rm -rf "$BENCH_SCRATCH"' EXIT
    out="$scratch/pnut-ts.out"
    # shellcheck disable=SC2086
    if (cd "$dir" && pnut-ts -d $CACHE_FLAGS $defs $COMMON_DEFS $BENCH_INCLUDES -o "$scratch/SD_format_card_bench" "SD_format_card.spin2") >"$out" 2>&1 \
            && [[ -f "$scratch/SD_format_card_bench" ]]; then
        local size
        size=$(wc -c < "$scratch/SD_format_card_bench" | tr -d ' ')
        echo -e "  ${GREEN}OK${NC}: $rel ($defs) (${size} bytes)"
        PASSED=$((PASSED + 1))
    else
        echo -e "  ${RED}FAIL${NC}: $rel ($defs)"
        grep -i error "$out" || true
        FAILED+=("$rel")
    fi
    rm -rf "$scratch"
    BENCH_SCRATCH=""
    if [[ -n "$prev_trap" ]]; then eval "$prev_trap"; else trap - EXIT; fi
}

# --- Decide what to build ---
TARGET_BASE="$(basename "$ABS" .spin2)"
REL_ARG="${ABS#$PROJECT_ROOT/}"
TO_BUILD=()

if [[ -z "${REFERENCED[$TARGET_BASE]-}" || "$TARGET_BASE" == SD_RT_*_tests ]]; then
    echo -e "${CYAN}$REL_ARG is a program: compiling it ($CACHE_NOTE)${NC}"
    TO_BUILD+=("$ABS")
else
    # Reverse transitive closure: everything that names the target, or names something
    # that does.
    declare -A REACH=()
    REACH["$TARGET_BASE"]=1
    changed=1
    while [[ $changed -eq 1 ]]; do
        changed=0
        for f in "${ALL_FILES[@]}"; do
            base="$(basename "$f" .spin2)"
            [[ -n "${REACH[$base]-}" ]] && continue
            for kid in ${CHILDREN[$base]-}; do
                if [[ -n "${REACH[$kid]-}" ]]; then
                    REACH["$base"]=1
                    changed=1
                    break
                fi
            done
        done
    done
    for f in "${ALL_FILES[@]}"; do
        base="$(basename "$f" .spin2)"
        [[ "$f" == "$ABS" || -z "${REACH[$base]-}" ]] && continue
        case "$(dirname "$f")" in
            "$PROJECT_ROOT/src/regression-tests")
                [[ "$base" == SD_RT_*_tests ]] && TO_BUILD+=("$f") ;;
            "$PROJECT_ROOT/src/EXAMPLES"|"$PROJECT_ROOT/src/DEMO"|"$PROJECT_ROOT/src/UTILS")
                [[ -z "${REFERENCED[$base]-}" ]] && TO_BUILD+=("$f") ;;   # shared, not a program
            "$PROJECT_ROOT/diagnostic-tests")
                # a diagnostic library's consumers are diagnostics: built when the target is one
                [[ "$(dirname "$ABS")" == "$PROJECT_ROOT/diagnostic-tests" && -z "${REFERENCED[$base]-}" ]] && TO_BUILD+=("$f") ;;
        esac
    done
    echo -e "${CYAN}$REL_ARG is a shared source: compiling the ${#TO_BUILD[@]} program(s) that reach it ($CACHE_NOTE)${NC}"
fi

if [[ ${#TO_BUILD[@]} -eq 0 ]]; then
    echo "No program reaches $REL_ARG. Nothing compiled."
    exit 0
fi

echo "  Compiler: $(pnut-ts --version 2>&1 | head -1)"
BUILDS_FORMATTER=0
for f in "${TO_BUILD[@]}"; do
    _compile "$f"
    [[ "$f" == "$PROJECT_ROOT/src/UTILS/SD_format_card.spin2" ]] && BUILDS_FORMATTER=1
done
if [[ "$BUILDS_FORMATTER" -eq 1 && "$BENCH_GIVEN" -eq 0 ]]; then
    _compile_bench
fi

echo ""
echo -e "  Compile results: ${GREEN}${PASSED} pass${NC}, ${RED}${#FAILED[@]} fail${NC}"
if [[ ${#FAILED[@]} -gt 0 ]]; then
    for f in "${FAILED[@]}"; do
        echo "  - $f"
    done
    exit 1
fi
exit 0
