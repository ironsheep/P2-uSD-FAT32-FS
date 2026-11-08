#!/bin/bash
#
# run_test.sh - Compile, download, run, and monitor P2 test files
#
# Usage: ./run_test.sh <test-file> [-t timeout]
#
# Examples:
#   ./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
#   ./run_test.sh ../TestCard/SD_RT_testcard_validation.spin2 -t 120
#   ./run_test.sh ../TestCard/SD_Test_Suite.spin2
#
# The script must be run from the tools/ directory.
# It automatically includes ../src for the SD card driver.
#
# Exit codes (defined once, with their reasons, in lib_verdict.sh):
#   0  - Passed: END_SESSION reached, the log was read, and it carries no failure marker
#   1  - Compilation failed
#   2  - The binary never reached the P2
#   3  - Timeout expired (END_SESSION not found in time)
#   4  - Ran to completion with no failure marker, but pnut-term-ts exited non-zero
#   5  - Ran to completion and did NOT pass: failure markers in the log, or the log unreadable
#   64 - Usage or installation error (nothing was compiled or downloaded)
#
# Tests the framework marked NOT RUN (the card lacks what they need) change no exit code; the
# console names them on a line of their own ("<n> not run (test #...)").
#
# The verdict -- the marker scan, the hang classification, the completion evidence and the
# exit code -- is computed by the functions in lib_verdict.sh, so that check_runner_verdicts.sh
# can feed canned logs through exactly the logic this script uses.
#
# Requirements:
#   - Test source MUST output END_SESSION via debug() when complete
#   - Uses 2 Mbaud debug serial
#

set +e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# --- Verify we're in tools directory ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TOOLS_DIR_NAME="$(basename "$SCRIPT_DIR")"

if [[ "$TOOLS_DIR_NAME" != "tools" ]]; then
    echo -e "${RED}Error: This script must be run from the tools/ directory${NC}"
    echo "Current directory: $(pwd)"
    exit 64
fi

# The verdict logic, shared with run_regression.sh and the self-test. Without it no run can be
# judged, so refuse before anything is compiled or downloaded.
if ! . "$SCRIPT_DIR/lib_verdict.sh"; then
    echo -e "${RED}Error: cannot source $SCRIPT_DIR/lib_verdict.sh -- refusing to run a test it could not judge${NC}"
    exit 64
fi

PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

# --- Functions ---

usage() {
    echo "Usage: $0 <test-file> [-t timeout] [--external] [--stack-report]"
    echo ""
    echo "Examples:"
    echo "  $0 ../src/regression-tests/SD_RT_mount_tests.spin2"
    echo "  $0 ../TestCard/SD_RT_testcard_validation.spin2 -t 120"
    echo "  $0 ../src/regression-tests/SD_RT_mount_tests.spin2 --external"
    echo ""
    echo "Arguments:"
    echo "  test-file  - Path to .spin2 test file (relative to tools/)"
    echo "  -t <sec>   - Timeout in seconds (default: 60)"
    echo "  --external - Compile with -D SD_PINS_EXTERNAL (external SD header, base pin 16)"
    echo "               Default (no flag): P2 Edge onboard SD slot."
    echo "  -D <sym>   - Pass -D <sym> through to pnut-ts (repeatable)"
    echo "  -u         - Pass -u to pnut-term-ts: dump USB-level TX/RX bytes for study"
    echo "  --cache-verify - Compile twice, cached and uncached, and FAIL if they differ."
    echo "                   AUTOMATIC below pnut-ts v1.55.5, which is where the cache"
    echo "                   defect we reported on 2026-08-30 was fixed. At or above that"
    echo "                   version the guard is off and a plain --cache build is used."
    echo "                   This flag forces it on regardless of version."
    echo "                   Force off for one run with: CACHE_VERIFY=0 ./run_test.sh ..."
    echo "                   See the note at the CACHE_FLAGS block below."
    echo "  --stack-report - Compile with -D SD_INCLUDE_STACK_REPORT (measurement build:"
    echo "               enlarged worker stack + per-suite watermark line; see the"
    echo "               STACK_SIZE CON in the driver)"
    echo ""
    echo "Exit codes:"
    echo "  0  - Passed: END_SESSION reached, log read, no failure marker in it"
    echo "  1  - Compilation failed"
    echo "  2  - The binary never reached the P2"
    echo "  3  - Timeout (END_SESSION not found)"
    echo "  4  - Ran to completion, no failure marker, but pnut-term-ts exited non-zero"
    echo "  5  - Ran to completion and did NOT pass (failure markers, or log unreadable)"
    echo "  64 - Usage error"
    echo ""
    echo "A hang is classified from the log and the verdict is printed and appended to the log:"
    echo "  HANG SIGNATURE: A channel-dead | B suite-silent | C worker-wiped | D observer-frozen  <key=value ...>"
    echo "The observer on cog 0 names C itself and ends the run; its line is used as-is."
    echo "D is named by the suite cog in a memory-watch build, when the witness cog found cog 0"
    echo "frozen and stopped it; that line is used as-is too."
    echo "It only notes a possible B (\"SUITE STALL\"); B is decided here, at the timeout."
    exit $RV_EXIT_USAGE
}

# --- Parse Arguments ---

if [[ $# -lt 1 ]]; then
    usage
fi

TEST_FILE="$1"
shift

TIMEOUT_SECS="60"
PIN_DEFINE_FLAG=""
# DEFAULT "auto" -- the decision is derived from the installed
# compiler's version, not hard-coded here. See the CACHE_FLAGS block below.
# CACHE_VERIFY=0 forces it off for one run; CACHE_VERIFY=1 forces it on.
CACHE_VERIFY=${CACHE_VERIFY:-auto}
STACK_DEFINE_FLAG=""
EXTRA_DEFINE_FLAGS=""
EXTRA_TERM_FLAGS=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        -t)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: -t requires a timeout value in seconds${NC}"
                usage
            fi
            TIMEOUT_SECS="$2"
            shift 2
            ;;
        --external)
            PIN_DEFINE_FLAG="-D SD_PINS_EXTERNAL"
            shift
            ;;
        --cache-verify)
            CACHE_VERIFY=1
            shift
            ;;
        --stack-report)
            STACK_DEFINE_FLAG="-D SD_INCLUDE_STACK_REPORT"
            shift
            ;;
        -D|--define)
            # Pass an arbitrary -D through to pnut-ts. Used by the
            # DAT-displacement probes, which need one build per pad size and cannot
            # express that as a runtime parameter. Accumulates, so several may be given.
            if [[ -z "${2:-}" ]]; then
                echo -e "${RED}Error: $1 requires a symbol${NC}"; usage
            fi
            EXTRA_DEFINE_FLAGS="${EXTRA_DEFINE_FLAGS} -D $2"
            shift 2
            ;;
        -u|--usb-dump)
            # *** PASS -u THROUGH TO pnut-term-ts: THE USB-LEVEL TX/RX BYTE DUMP. ***
            #
            # WHY THIS EXISTS. Every symptom of the .cap export seen so far
            # -- truncations, an empty record, a record re-sent byte-identically, lone
            # garbage records -- was observed by comparing the DECODED LOG against what
            # the producer was supposed to emit. That comparison merges FOUR segments into
            # one verdict: the P2's emit, the USB/serial link, pnut-term-ts's decode, and this
            # script's own sanitiser. So "the bytes that reached the log are wrong" has never
            # been able to say WHICH of the four did it.
            #
            # -u dumps the bytes at the USB level, below the decode, which splits that chain
            # in the middle: producer-vs-link on one side, terminal-vs-harness on the other.
            # It is a flag on a tool the run already uses, so it costs a character.
            #
            # *** IT IS NOT ON BY DEFAULT, DELIBERATELY. *** A byte-level dump of a 2_390-line
            # export is large, and a run taken WITH it is a different arm from one taken
            # without -- if the dumping itself ever changed a result, a default-on flag would
            # have hidden that from us permanently.
            EXTRA_TERM_FLAGS="${EXTRA_TERM_FLAGS} -u"
            shift
            ;;
        -h|--help) usage ;;
        *) echo -e "${RED}Error: Unknown option: $1${NC}"; usage ;;
    esac
done

# --- Validate Arguments ---

# Resolve to absolute path
if [[ "$TEST_FILE" == /* ]]; then
    ABS_TEST_FILE="$TEST_FILE"
else
    ABS_TEST_FILE="$(cd "$(dirname "$TEST_FILE")" 2>/dev/null && pwd)/$(basename "$TEST_FILE")"
fi

if [[ ! -f "$ABS_TEST_FILE" ]]; then
    echo -e "${RED}Error: Test file does not exist: $TEST_FILE${NC}"
    exit $RV_EXIT_USAGE
fi

if [[ ! "$ABS_TEST_FILE" == *.spin2 ]]; then
    echo -e "${RED}Error: Test file must be a .spin2 file${NC}"
    exit $RV_EXIT_USAGE
fi

# Extract directory and basename
TEST_DIR="$(dirname "$ABS_TEST_FILE")"
BASENAME="$(basename "$ABS_TEST_FILE" .spin2)"

# Validate timeout is numeric
if ! [[ "$TIMEOUT_SECS" =~ ^[0-9]+$ ]]; then
    echo -e "${RED}Error: Timeout must be a positive integer${NC}"
    usage
fi

echo -e "${CYAN}Test: $BASENAME${NC}"
echo -e "${CYAN}From: $TEST_DIR${NC}"
echo -e "${CYAN}Timeout: ${TIMEOUT_SECS}s${NC}"
if [[ -n "$PIN_DEFINE_FLAG" ]]; then
    echo -e "${CYAN}SD pins: EXTERNAL header (base pin 16)${NC}"
else
    echo -e "${CYAN}SD pins: P2 Edge onboard slot${NC}"
fi
if [[ -n "$STACK_DEFINE_FLAG" ]]; then
    echo -e "${CYAN}Build: STACK MEASUREMENT (SD_INCLUDE_STACK_REPORT, enlarged worker stack)${NC}"
fi
echo ""

# --- Setup log directory ---

LOG_DIR="$SCRIPT_DIR/logs"
mkdir -p "$LOG_DIR"

# --- Compilation ---

echo -e "${GREEN}=== Compiling $BASENAME.spin2 ===${NC}"

cd "$TEST_DIR"

# Include paths: src/ for driver, src/UTILS/ for utilities, src/regression-tests/ for test utilities
# pnut-ts requires relative paths (does not support absolute -I paths)
# Compute relative paths from TEST_DIR to project directories
_relpath() {
    python3 -c "import os; print(os.path.relpath('$1', '$2'))"
}
SRC_PATH="$(_relpath "$PROJECT_ROOT/src" "$TEST_DIR")/"
UTILS_PATH="$(_relpath "$PROJECT_ROOT/src/UTILS" "$TEST_DIR")/"
DEMO_PATH="$(_relpath "$PROJECT_ROOT/src/DEMO" "$TEST_DIR")/"
REGTEST_PATH="$(_relpath "$PROJECT_ROOT/src/regression-tests" "$TEST_DIR")/"
CACHE_DIR="$PROJECT_ROOT/.pnut-cache"
# Cache toggle: set USE_CACHE=0 to disable pnut-ts object cache. Default: enabled.
#
# *** --cache-verify IS ON BY DEFAULT HERE, AND THAT IS DELIBERATE. ***
#
# It compiles twice -- once served by the cache, once clean -- and FAILS if the two
# differ, so a binary that the cache alone would have produced can never be downloaded.
# On failure pnut-ts exits 1 and leaves NO .bin on disk, which is the behaviour we want:
# fail before the card, not on it.
#
# WHY IT IS ON. pnut-ts v1.55.4 had a live cache defect: a cache hit emitted a child
# object's CODE while dropping its DEBUG data, and renumbered the debug table of OTHER,
# UNRELATED objects in the same image. It is fixed in v1.55.5. A cache-served build is
# verified against a clean one so that a binary the cache alone would have produced can
# never reach hardware.
#
# WHY IT IS NOT SCOPED TO A LIST OF KNOWN-BAD TARGETS. A hand-curated list of paths that
# reach the driver by two routes goes stale: the shapes it names get designed away while
# the defect does not -- it merely stops changing the binary's SIZE, so a list built from
# old shapes points at the wrong files. It is also the same failure mode as
# tools/check_single_driver.sh -- a gate whose scope is hand-maintained certifies only
# history, goes green forever as the tree moves underneath it, and READS as protection
# while covering less and less. The thing being compiled is the target. There is no list.
#
# WHAT IT COSTS. Over six suites, cold: cache 29s, no-cache 48s, cache-verify 78s --
# about +8s per file over a cached build, +5s over an uncached one. run_test.sh compiles
# one file per launch, so this is a few seconds per test and roughly four minutes on a
# full sweep. That is a fair price for never downloading an image the compiler cannot
# reproduce.
#
# TO OPT OUT for one run: CACHE_VERIFY=0 ./run_test.sh ...   (or USE_CACHE=0 for no cache
# at all, which is also safe -- an uncached build has nothing to reuse and so cannot be
# poisoned; it simply does not tell you whether the cache is still broken).
#
# The defect's second signature has IDENTICAL sizes -- only a byte compare sees it, which
# is precisely what --cache-verify does and what a size check does not.
#
# *** THE GUARD RETIRES ITSELF, PER MACHINE. ***
# Machines that build this tree upgrade pnut-ts independently, so "is the guard still
# needed?" has several answers at once and a hand-flipped default can only ever hold one
# of them. Whichever it held, another machine would be wrong: still paying for a
# guard it does not need, or silently going without one it does. So ASK THE COMPILER
# THAT IS ABOUT TO RUN. Below v1.55.5 the guard is on; at or above it, a plain cached
# build. Nobody edits this line on upgrade day, and no machine waits for another.

# *** RECORD THE COMPILER VERSION ON EVERY RUN. ***
# Separate machines have separately-installed pnut-ts binaries. A compile that is clean
# on one and fails -- or differs -- on another is an invisible confound unless the
# compiler's version is recorded alongside the result. Print it, so any result can be
# attributed to the toolchain that actually produced it. It is load bearing as well as
# informative: the cache decision below is made from it.
PNUT_VERSION="$(pnut-ts --version 2>&1 | head -1)"
echo "  Compiler: ${PNUT_VERSION:-UNKNOWN -- pnut-ts did not report a version}"

# Reported as "PNut-TS: v1.55.5". Reduce to a comparable integer; an unparseable or
# absent version yields the empty string, which fails SAFE below (guard ON). Erring
# toward the guard costs seconds; erring away from it can put an image on the card
# that the compiler cannot reproduce.
CACHE_VERIFY_FLOOR=1055005          # v1.55.5, the release that fixed the defect
PNUT_VERSION_NUM=""
if [[ "$PNUT_VERSION" =~ v?([0-9]+)\.([0-9]+)\.([0-9]+) ]]; then
    PNUT_VERSION_NUM=$(( BASH_REMATCH[1] * 1000000 + BASH_REMATCH[2] * 1000 + BASH_REMATCH[3] ))
fi

if [[ "$CACHE_VERIFY" == "auto" ]]; then
    if [[ -n "$PNUT_VERSION_NUM" && "$PNUT_VERSION_NUM" -ge "$CACHE_VERIFY_FLOOR" ]]; then
        CACHE_VERIFY=0
        CACHE_VERIFY_WHY="compiler is at or above v1.55.5, cache defect fixed"
    elif [[ -z "$PNUT_VERSION_NUM" ]]; then
        CACHE_VERIFY=1
        CACHE_VERIFY_WHY="compiler version UNREADABLE -- verifying rather than assuming"
    else
        CACHE_VERIFY=1
        CACHE_VERIFY_WHY="compiler is below v1.55.5, cache defect live"
    fi
else
    CACHE_VERIFY_WHY="set explicitly to $CACHE_VERIFY, version not consulted"
fi

if [[ "$CACHE_VERIFY" == "1" ]]; then
    CACHE_FLAGS="--cache-verify --cache-dir $CACHE_DIR"
    echo "  Cache:    VERIFY ($CACHE_VERIFY_WHY)"
elif [[ "$USE_CACHE" == "0" ]]; then
    CACHE_FLAGS=""
    echo "  Cache:    DISABLED (USE_CACHE=0)"
else
    CACHE_FLAGS="--cache --cache-dir $CACHE_DIR"
    echo "  Cache:    on, unverified ($CACHE_VERIFY_WHY)"
fi
COMPILE_CMD="pnut-ts -d $CACHE_FLAGS $PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $EXTRA_DEFINE_FLAGS -I $SRC_PATH -I $UTILS_PATH -I $DEMO_PATH -I $REGTEST_PATH $BASENAME.spin2"
echo "  Command: $COMPILE_CMD"

if ! $COMPILE_CMD; then
    echo -e "${RED}=== Compilation FAILED ===${NC}"
    exit 1
fi

BIN_FILE="$BASENAME.bin"
if [[ ! -f "$BIN_FILE" ]]; then
    echo -e "${RED}Error: Binary file not generated: $BIN_FILE${NC}"
    exit 1
fi

echo -e "${GREEN}=== Compilation successful ===${NC}"

# --- Run Test with Headless Mode ---

echo ""
echo -e "${GREEN}=== Running test (headless mode) ===${NC}"
echo "  Binary:  $BIN_FILE"
echo "  Timeout: ${TIMEOUT_SECS} seconds"
echo "  Baud:    from binary (_baud_)"
echo ""

# Create logs subdirectory in test location for pnut-term-ts
mkdir -p "./logs"

# Record time before running (to find new log files)
BEFORE_TIME=$(date +%s)

# Run pnut-term-ts in headless mode.
# NOTE: do NOT pass -b/--debugbaud on a -r download. pnut-term-ts reads the
# compiled debug baud (_baud_) out of the binary and listens at that exact rate;
# a -b flag OVERRIDES that authoritative value with a guess and produces garbage
# if it disagrees. The sources bake DEBUG_BAUD = 2_000_000, so the binary already
# carries the right rate. (-b is only for attach-to-running-P2 with no download.)
RUN_START=$(date +%s)
# *** THE ARM IS RECORDED IN THE LOG, NOT ONLY ON THE COMMAND LINE. *** A dump taken with
# -u and one taken without are different arms, and a transcript that cannot say which it is
# gets compared against the wrong baseline weeks later. The same reason the .cap header
# carries its own arm= field.
if [[ -n "$EXTRA_TERM_FLAGS" ]]; then
    echo "  Term flags: ${EXTRA_TERM_FLAGS# }"
fi
pnut-term-ts --headless -r "$BIN_FILE" --end-marker --timeout "$TIMEOUT_SECS" $EXTRA_TERM_FLAGS
PNUT_EXIT_CODE=$?
RUN_END=$(date +%s)
RUN_ELAPSED=$((RUN_END - RUN_START))

echo ""

# --- Find and copy the log file ---

LOG_FILE=""
if [[ -d "./logs" ]]; then
    for f in $(ls -t ./logs/headless_*.log 2>/dev/null); do
        if [[ "$(uname)" == "Darwin" ]]; then
            FILE_TIME=$(stat -f %m "$f" 2>/dev/null)
        else
            FILE_TIME=$(stat -c %Y "$f" 2>/dev/null)
        fi
        if [[ "$FILE_TIME" -ge "$BEFORE_TIME" ]]; then
            LOG_FILE="$f"
            # Copy to the log directory with a descriptive name
            DEST_LOG="$LOG_DIR/${BASENAME}_$(date +%y%m%d-%H%M%S).log"
            cp "$LOG_FILE" "$DEST_LOG"
            LOG_FILE="$DEST_LOG"
            break
        fi
    done
fi

# --- Report Results ---

# RESULT-AWARE VERDICT.
#
# END_SESSION appearing is not a claim this harness can turn into "TEST PASSED": it knows
# the run COMPLETED, not that the tool was satisfied. So the transcript is scanned for
# failure markers (rv_scan_markers in lib_verdict.sh, which documents the two scan modes
# and why a suite's own "ERROR:" prose cannot steer the result), and the wording says what
# is actually known. The counting grep and the display grep read the same pattern variable,
# so they cannot drift apart.
rv_scan_markers "$LOG_FILE"

_show_markers() {   # the first lines that matched, and the no-totals marker when it counted
    echo -e "${RED}    First lines that matched (${RV_ERR_MODE} scan):${NC}"
    LC_ALL=C grep -anE -- "$RV_ERR_PATTERN" "$LOG_FILE" 2>/dev/null | head -5 | sed 's/^/      /'
    if [[ "$RV_NO_TOTALS" -eq 1 ]]; then
        echo -e "${RED}      (and: the framework started tests but printed no totals line -- the suite did not finish)${NC}"
    fi
}

case $PNUT_EXIT_CODE in
    0)
        if [[ "$RV_ERR_SCANNED" -eq 0 ]]; then
            echo -e "${YELLOW}=== RUN COMPLETED (END_SESSION) -- TRANSCRIPT NOT SCANNED [${RUN_ELAPSED}s elapsed] ===${NC}"
            echo -e "${YELLOW}    The log could not be read, so this run is UNVERIFIED, not clean (exit 5).${NC}"
            echo -e "${YELLOW}    Log path: ${LOG_FILE:-<none>}${NC}"
        elif [[ "$RV_ERR_COUNT" -gt 0 ]]; then
            echo -e "${RED}=== RUN COMPLETED WITH ERRORS -- ${RV_ERR_COUNT} marker(s) [${RUN_ELAPSED}s elapsed] ===${NC}"
            echo -e "${RED}    END_SESSION was reached, so the run finished; it did NOT pass (exit 5).${NC}"
            _show_markers
        else
            echo -e "${GREEN}=== RUN PASSED (END_SESSION, no failure markers) [${RUN_ELAPSED}s elapsed] ===${NC}"
        fi
        ;;
    124)
        echo -e "${RED}=== TEST FAILED (Timeout after ${TIMEOUT_SECS}s) [${RUN_ELAPSED}s elapsed] ===${NC}"
        ;;
    *)
        echo -e "${RED}=== TEST FAILED (Exit code: $PNUT_EXIT_CODE) [${RUN_ELAPSED}s elapsed] ===${NC}"
        ;;
esac

if [[ -n "$LOG_FILE" ]]; then
    echo ""
    echo -e "${CYAN}Log file: $LOG_FILE${NC}"

    # NUL-BYTE GUARD -- the property whose absence is silent.
    #
    # A benchmark transcript can carry a NUL inside a CID PNM
    # string. A single NUL makes the whole file `data` rather than text, and BSD
    # grep and awk on macOS then return NOTHING for any pattern in it: no match, no
    # error, and an exit status that does not distinguish "absent" from
    # "unreadable". GNU grep on Linux does not behave this way, so the failure is
    # invisible on Linux and shows up only on macOS.
    #
    # A warning, not a failure: the captured data may be perfectly good (it was),
    # and refusing a capture is worse than flagging it. But it must be LOUD,
    # because the alternative is a reader who greps a one-shot transcript, gets
    # silence, and has no reason to doubt it.
    # Detected by byte-count difference, deliberately: a NUL cannot be passed as a
    # shell argument, so `grep $'\x00'` silently degrades to an empty pattern that
    # matches every clean file and is useless here. `tr -d` is portable across BSD
    # and GNU, which matters because this runs on macOS.
    # NUL is what makes BSD grep give up, but it is not the only thing that makes file(1)
    # say "data": a log can carry other C0/DEL bytes as well, so a NUL-only repair would
    # leave it still typed as binary. The set below
    # is every control byte except TAB, LF and CR.
    CTRL_SET='\000-\010\013\014\016-\037\177'
    LOG_BYTES=$(LC_ALL=C wc -c < "$LOG_FILE" | tr -d ' ')
    TXT_BYTES=$(LC_ALL=C tr -d "$CTRL_SET" < "$LOG_FILE" | LC_ALL=C wc -c | tr -d ' ')
    if [[ "$LOG_BYTES" != "$TXT_BYTES" ]]; then
        NUL_COUNT=$(( LOG_BYTES - TXT_BYTES ))

        # *** THE WARNING ALONE IS NOT ENOUGH. ***
        # Detection has worked since it was added. What failed is DURABILITY: the
        # warning is printed to the CONSOLE, and the console scrolls away while the
        # log lives on. Whoever opens the transcript weeks later -- which is exactly
        # when a one-shot capture matters -- gets silence from grep and no warning
        # anywhere near the artifact. That is how 260827-235111.log reached a third
        # session still unreadable.
        #
        # So the log is made TEXT, and made SELF-DESCRIBING. NUL is mapped 1:1 to
        # '~', which keeps every byte offset in the file unchanged -- offsets stay
        # quotable across the repair -- and the substitution records itself INSIDE
        # the log, where the next reader cannot miss it.
        #
        # Lossless in the only sense that matters: a NUL in a serial transcript is
        # line noise from an emitter spraying raw bytes. Its COUNT and POSITION are
        # the whole signal, and both survive below. `tr` is POSIX 1:1 and works on
        # macOS; `perl -pe` would let the token be unambiguous but would
        # shift every offset after the first NUL, which costs more than it buys.
        # '[~*]' pads string2 to the length of string1 -- POSIX, and it is what keeps this
        # a 1:1 map on both GNU and BSD tr, so every byte offset in the log survives the
        # repair and stays quotable. TAB, LF and CR are deliberately outside CTRL_SET.
        if LC_ALL=C tr "$CTRL_SET" '[~*]' < "$LOG_FILE" > "${LOG_FILE}.txt" 2>/dev/null; then
            {
                echo ""
                echo "[SYSTEM] SANITIZED BY run_test.sh: ${NUL_COUNT} non-text control byte(s)"
                echo "[SYSTEM]   replaced with '~' so this file is text and BSD grep on macOS can"
                echo "[SYSTEM]   read it. TAB/LF/CR untouched; byte offsets are UNCHANGED -- the"
                echo "[SYSTEM]   substitution is 1:1. An emitter was writing raw bytes to the debug"
                echo "[SYSTEM]   port; the count and the positions are the evidence, and both are"
                echo "[SYSTEM]   preserved. This makes the transcript READABLE, not correct."
            } >> "${LOG_FILE}.txt"
            mv -f "${LOG_FILE}.txt" "$LOG_FILE"
            SANITIZED=" (repaired in place -- the log now says so)"
        else
            rm -f "${LOG_FILE}.txt"
            SANITIZED=" (COULD NOT REPAIR -- read it with 'grep -a')"
        fi

        echo ""
        echo -e "${YELLOW}  ^^ WARNING: this log contained ${NUL_COUNT} non-text control byte(s).${NC}"
        echo -e "${YELLOW}     Left alone the file is 'data', not text, and BSD grep/awk on macOS${NC}"
        echo -e "${YELLOW}     returns NOTHING for any pattern while reporting no error.${NC}"
        echo -e "${YELLOW}     ${SANITIZED}${NC}"
        echo -e "${YELLOW}     An emitter is writing raw bytes to the debug port -- fix that too,${NC}"
        echo -e "${YELLOW}     because this repair makes the transcript readable, not correct.${NC}"
    fi

    # HANG SIGNATURE -- WHICH KIND OF HANG, NAMED FROM THE LOG (A, B, C, D or ?), AFTER the
    # sanitizer so the log is text. The kinds, and who names each, are documented at
    # rv_classify_hang in lib_verdict.sh. run_test.sh's own classification is appended to the
    # log as well as printed, because run_regression.sh discards this console.
    rv_classify_hang "$LOG_FILE" "$PNUT_EXIT_CODE"
    if [[ -n "$RV_HANG_SIG" ]]; then
        echo ""
        echo -e "${RED}  HANG SIGNATURE: ${RV_HANG_SIG}${NC}"
        echo -e "${RED}    named by ${RV_HANG_SRC}. A = debug channel died (observer ticks stopped),${NC}"
        echo -e "${RED}    B = suite silent while the observer ran, C = worker state wiped,${NC}"
        echo -e "${RED}    D = the witness found the observer frozen and stopped it (memory-watch builds).${NC}"
        rv_record_hang "$LOG_FILE"
    fi

    # NOT RUN TESTS (rv_not_run in lib_verdict.sh): tests the card could not exercise. They
    # change no exit code, and they are never left unsaid.
    rv_not_run "$LOG_FILE"
    if [[ "$RV_NOT_RUN_COUNT" -gt 0 ]]; then
        echo ""
        echo -e "${YELLOW}  $(rv_not_run_phrase) -- the card lacks what these tests need: neither passed nor failed, NOT proven on this card${NC}"
    fi

    echo ""
    echo "Last 20 lines:"
    echo "----------------------------------------"
    tail -20 "$LOG_FILE"
    echo "----------------------------------------"
else
    echo ""
    echo -e "${YELLOW}No log file found${NC}"
fi

# Exit with the code lib_verdict.sh defines.
#
# *** EXIT 2 MEANS "THE BINARY NEVER REACHED THE P2". *** It is not asserted from an unknown
# pnut-term-ts status alone: that terminal can exit non-zero after a run it has itself
# declared complete. The evidence that a run HAPPENED is a log written for THIS run (selected
# above by mtime against BEFORE_TIME) that carries END_SESSION outside the banner -- see
# rv_completion. Where that evidence exists the report is "it ran, and the terminal exited
# oddly" (4, or 5 when the log also holds failure markers), never "it never downloaded".
rv_completion "$LOG_FILE"
rv_rt_exit "$PNUT_EXIT_CODE"

if [[ $PNUT_EXIT_CODE -ne 0 && $PNUT_EXIT_CODE -ne 124 && "$RV_RAN_TO_COMPLETION" == true ]]; then
    if [[ "$RV_TOTALS_SEEN" == true ]]; then
        _evidence="END_SESSION and a totals line"
    else
        _evidence="END_SESSION (no totals line -- normal for a diagnostic)"
    fi
    echo -e "${YELLOW}  NOTE: pnut-term-ts exited ${PNUT_EXIT_CODE}, but this run's log carries${NC}"
    echo -e "${YELLOW}        ${_evidence} -- it RAN, NOT a download failure.${NC}"
    if [[ $RV_EXIT -eq $RV_EXIT_TERMINAL_ANOMALY ]]; then
        echo -e "${YELLOW}        Reporting exit 4 (ran to completion, no failure marker, terminal exit anomaly).${NC}"
    else
        echo -e "${RED}        Reporting exit 5: it ran, and it did NOT pass.${NC}"
        if [[ "$RV_ERR_SCANNED" -eq 1 ]]; then
            _show_markers
        fi
    fi
fi

exit $RV_EXIT
