#!/bin/bash
#
# run_test.sh - Compile, download, run, and monitor P2 test files
#
# Usage: ./run_test.sh <test-file> [-t timeout] [--expect-md5 <hex>] [--build-only] [-p <PropPlug>]
#        ./run_test.sh --download-only <sealed .bin> --expect-md5 <hex> --manifest-md5 <hex> [-t timeout] [--silence N] [-u] [-p <PropPlug>]
#
# --expect-md5 <hex>  refuses (exit 2, nothing downloaded) when the binary this script builds has another md5.
# --build-only        compiles with the normal command, prints "BUILD-CLOCK: clock_hz=<Hz> defines=<symbols>" (the
#                     clock and the comma list of -D symbols the BUILD line would record) and then
#                     "BUILD-ONLY: <path> md5=<hex>", and downloads nothing.
#
# The compile writes the listing <name>.lst beside the source (pnut-ts -l), replacing any listing of
# that program already there, and the build's clock is read from it. A build whose clock cannot be
# read is refused with exit 1 before anything is downloaded, --build-only included.
#
# DOWNLOAD ONLY. --download-only, which must be the first argument, runs a binary the container built at the seal
# (tools/lib_seal.sh) and compiles nothing: pnut-ts is never started. The binary must sit in a seal directory, as
# <seal>/<NNNN>/<program>.bin with <seal>/manifest.tsv beside its directory, and the manifest must hold its row. The
# row gives what a compile would have given: the clock for the BUILD line (read at the seal by this script's own
# --build-only, from the build's listing or its clock symbol), the -D symbols for the BUILD line's defines=, and the
# source for the BINARY line's src=. Before anything is downloaded the seal is held to the sheet and the tree by the
# one bench check every reader runs (lib_seal.sh seal_bench_check): the manifest's md5 is --manifest-md5 (the sheet's),
# its header is clean (dirty=0) and records the single-driver gate, it was sealed from the seal scope's last commit in
# this tree, and the seal scope (the source scope and tools/, less tools/logs/) is clean in the working tree; and every
# row of release-tree content (tag=<tag>@<8 hex>[,seed=<edits>], a build of a released tag's source, tools/release_tree.sh)
# has its tree's marker naming that tag, those edits and the commit the tag names now, and the tree's files at the digest
# the marker records. A row of any content is found by its file and held to --expect-md5 the same way. Refused:
#   exit 64  a malformed invocation, before anything is read: --expect-md5 or --manifest-md5 not given (an unpinned
#            download proves nothing about what ran); a build option given (-D, --external, --stack-report,
#            --cache-verify, --build-only: nothing is built, and the build is the manifest's); --download-only
#            anywhere but first; no such file; a file that is not a .bin
#   exit 6   the seal refuses: the bench check fails, the manifest holds no well-formed row for the binary, or the
#            binary's md5 is not the row's or not --expect-md5. A REFUSED line says which, on the console and in a log
#            of its own, tools/logs/<program>_<time>.log, named on a "Log file:" line. Nothing is downloaded, and no
#            runner retries it (lib_verdict.sh)
# The run itself -- the monitor, the silence budget, the baton beat, the verdict and every line appended below -- is
# the same as after a compile. pnut-term-ts runs in the binary's directory, so its headless logs are written there.
# The note a compile prints when a clock symbol and the build's listing disagree is printed at the seal instead.
#
# Examples:
#   ./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2
#   ./run_test.sh ../TestCard/SD_RT_testcard_validation.spin2 -t 120
#   ./run_test.sh ../TestCard/SD_Test_Suite.spin2
#   ./run_test.sh --download-only logs/seal/<HEAD>/0007/SD_RT_mount_tests.bin --expect-md5 <hex> --manifest-md5 <hex> -t 600
#
# The script must be run from the tools/ directory.
# It automatically includes ../src for the SD card driver.
#
# Exit codes (defined once, with their reasons, in lib_verdict.sh):
#   0  - Passed: END_SESSION reached, the log was read, and it carries no failure marker. A
#        terminal that exits 0 over a log with no END_SESSION is exit 2, not a pass.
#   1  - Compilation failed, or the build's clock could not be read (nothing was downloaded)
#   2  - The run never reached its end: no log for this run carries END_SESSION (the console names
#        which: no log at all, a download that never completed, or a program that started and did
#        not finish). Also: --expect-md5 refused the binary this script built, before the download.
#   3  - Timeout expired (END_SESSION not found in time). A silence stop (see below) is the same
#        outcome reached sooner: the run was not going to finish, so it is reported as a timeout,
#        and its hang signature is kind S.
#   4  - Ran to completion with no failure marker, but pnut-term-ts exited non-zero
#   5  - Ran to completion and did NOT pass: failure markers in the log, or the log unreadable
#   6  - --download-only: the seal refused the binary (DOWNLOAD ONLY above); nothing was downloaded
#   64 - Usage or installation error (nothing was compiled or downloaded)
#
# Tests the framework marked NOT RUN (the card lacks what they need) change no exit code; the
# console names them on a line of their own ("<n> not run (test #...)").
#
# The verdict -- the marker scan, the hang classification, the completion evidence and the
# exit code -- is computed by the functions in lib_verdict.sh, so that check_runner_verdicts.sh
# can feed canned logs through exactly the logic this script uses.
#
# While the run is in flight a monitor watches the headless log, and does two things:
#   - BATON BEAT: every RT_BEAT_SECS (default 60) it beats the baton (lib_baton.sh) when BATON_FILE
#     is exported, so a long run does not look like a dead bench. No-op without BATON_FILE.
#   - SILENCE BUDGET: -t is a TOTAL ceiling, so only a suite that has already stopped can spend
#     it; the failure mode is silence. If the log grows by no byte for --silence N seconds
#     (default 120; 0 turns it off) the monitor stops pnut-term-ts and the run is reported
#     as a -t expiry is (exit 3). The stop is written into the log ("run_test.sh SILENCE STOP"),
#     because the stopped terminal leaves no timeout record, and the hang signature read from
#     the log is kind S (silence-stop) with the observer's tick state. The budget is not armed
#     while no log exists for this run (still downloading), and the first output after the log
#     appears gets an extra 60 s of download grace. The monitor writes a flag file when it stops the
#     terminal, and that flag alone makes the run a silence stop, whatever status the terminal
#     exits with. The one exception: a log that carries the terminal's own end-marker detection line
#     is a run that finished; the flag is withdrawn and the run is judged as if it had not been
#     written. A withdrawal stands only when its WITHDRAWN line was appended to the log; if the
#     append fails, the run stays a silence stop. That wording is pnut-term-ts v1.1.2's: [SYSTEM] End marker "END_SESSION" detected -
#     initiating shutdown. The decision is rv_silence_decide in lib_verdict.sh.
#
# Lines this script appends to the copied log, each at the start of a line with no timestamp:
#   [SYSTEM] run_test.sh BINARY md5=<hex> file=<binary> src=<source> [content=<content>]
#       (src= relative to the project root; under --download-only the manifest row's src, which for a seeded-fault
#       tree names the source in tools/logs/seed/<tree>/ and for a release build the source in
#       tools/logs/release-trees/<tag>/. content= is given only under --download-only, for a row whose content is not
#       "-": the row's seed=<edits> or tag=<tag>@<8 hex>[,seed=<edits>] as the manifest holds it. A release row's
#       edit list names the tree its source is a file of, whatever program the row is)
#   [SYSTEM] run_test.sh TERMINAL exit=<raw code> silence_flag=<content, "empty" or "absent">
#       pnut-term-ts's exit status and the silence flag file's first line, both read before either
#       is remapped. A measurement only: it changes no verdict. A non-empty flag is what makes the
#       run a silence stop, whatever the terminal's status (a terminal that shuts down cleanly
#       after the watchdog's signal exits 0), unless the flag is withdrawn (below). The flag does not
#       say the signal arrived; the terminal's own "[SYSTEM] Received SIGTERM signal" line in the
#       log does.
#   [SYSTEM] run_test.sh PLUG device=<PropPlug>   (the -p pnut-term-ts was given, from --plug or P2_PLUG; "auto"
#       when neither was given and pnut-term-ts selected the device itself)
#   [SYSTEM] run_test.sh BUILD clock_hz=<Hz> defines=<symbols>   (the clock a clock symbol asked for,
#       or with none, the clock the compiler's listing says the program was built for; under
#       --download-only, both as the binary's manifest row records them from the seal's build)
#   [SYSTEM] run_test.sh SILENCE STOP: silent=<n>s limit=<n>s   (only when the watchdog ended the run)
#   [SYSTEM] run_test.sh SILENCE FLAG WITHDRAWN: <why>   (only when the flag was set over a run the log shows finished)
#   [SYSTEM] SANITIZED BY run_test.sh: <n> non-text control byte(s) -- and the five [SYSTEM] lines
#       after it, which say what was done (only when the log held such bytes, which are then
#       replaced with '~' in place)
#   [SYSTEM] run_test.sh HANG SIGNATURE: <kind and facts>   (only when run_test.sh itself classifies a hang the log does not already name)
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

# The baton heartbeat, shared with run_regression.sh. Without it the run is merely silent on
# the baton (the state before this existed), so say so and go on rather than refuse.
if ! . "$SCRIPT_DIR/lib_baton.sh"; then
    echo -e "${YELLOW}  WARNING: cannot source $SCRIPT_DIR/lib_baton.sh -- this run will emit NO baton heartbeats${NC}"
    baton_beat() { return 0; }
    baton_check_configured() { return 0; }
fi

# --- Functions ---

usage() {
    echo "Usage: $0 <test-file> [-t timeout] [--silence N] [--external] [--stack-report] [--expect-md5 <hex>] [--build-only] [-p <PropPlug>]"
    echo "       $0 --download-only <sealed .bin> --expect-md5 <hex> --manifest-md5 <hex> [-t timeout] [--silence N] [-u] [-p <PropPlug>]"
    echo ""
    echo "Examples:"
    echo "  $0 ../src/regression-tests/SD_RT_mount_tests.spin2"
    echo "  $0 ../TestCard/SD_RT_testcard_validation.spin2 -t 120"
    echo "  $0 ../src/regression-tests/SD_RT_mount_tests.spin2 --external"
    echo ""
    echo "Arguments:"
    echo "  test-file  - Path to .spin2 test file (relative to tools/)"
    echo "  -t <sec>   - Timeout in seconds (default: 60)"
    echo "  --silence <sec> - Stop the run when the log has grown by no byte for <sec> seconds"
    echo "               (default: 120; 0 = off). Reported as a timeout (exit 3). A baton beat"
    echo "               is also sent every RT_BEAT_SECS (default 60) when BATON_FILE is set."
    echo "  --external - Compile with -D SD_PINS_EXTERNAL (external SD header, base pin 16)"
    echo "               Default (no flag): P2 Edge onboard SD slot."
    echo "  -D <sym>   - Pass -D <sym> through to pnut-ts (repeatable)"
    echo "  -u         - Pass -u to pnut-term-ts: dump USB-level TX/RX bytes for study"
    echo "  -p, --plug <device> - The PropPlug to download through (pnut-term-ts -p; 'pnut-term-ts -n'"
    echo "               lists them). Default: the environment's P2_PLUG; with neither, pnut-term-ts"
    echo "               selects the device itself (right only with one P2 attached)."
    echo "  --cache-verify - Compile twice, cached and uncached, and FAIL if they differ."
    echo "                   AUTOMATIC below pnut-ts v1.55.5, which is where the cache"
    echo "                   object-cache defect was fixed. At or above that"
    echo "                   version the guard is off and a plain --cache build is used."
    echo "                   This flag forces it on regardless of version."
    echo "                   Force off for one run with: CACHE_VERIFY=0 ./run_test.sh ..."
    echo "                   See the note at the CACHE_FLAGS block below."
    echo "  --stack-report - Compile with -D SD_INCLUDE_STACK_REPORT (measurement build:"
    echo "               enlarged worker stack + per-suite watermark line; see the"
    echo "               STACK_SIZE CON in the driver)"
    echo "  --expect-md5 <hex> - After this script's own compile and BEFORE anything is downloaded,"
    echo "               compare the binary's md5 with <hex> (32 hex digits); a difference prints"
    echo "               a REFUSED line and exits 2 (the binary never reached the P2)."
    echo "  --build-only - Compile with the normal command, print 'BUILD-CLOCK: clock_hz=<Hz> defines=<symbols>'"
    echo "               and the binary's path and md5 as 'BUILD-ONLY: <path> md5=<hex>', and exit 0 (1 when"
    echo "               the compile failed or its clock could not be read)."
    echo "               Nothing is downloaded. With --expect-md5 the comparison is made too."
    echo "  --download-only <sealed .bin> - First argument only. Download and run a binary the seal built"
    echo "               (tools/lib_seal.sh): nothing is compiled. --expect-md5 and --manifest-md5 are"
    echo "               required (exit 64 without them); a build option (-D, --external, --stack-report,"
    echo "               --cache-verify, --build-only) is refused (64). The clock, -D symbols and source the"
    echo "               log records come from the binary's row in <seal>/manifest.tsv. A seal that is not"
    echo "               the sheet's (--manifest-md5), not this tree's or not clean, a binary with no row, and"
    echo "               a binary that is not its row's md5 or --expect-md5 are refused with exit 6."
    echo "  --manifest-md5 <hex> - With --download-only: the md5 the sheet gives the seal's manifest."
    echo ""
    echo "Exit codes:"
    echo "  0  - Passed: END_SESSION reached, log read, no failure marker in it"
    echo "  1  - Compilation failed, or the build's clock could not be read"
    echo "  2  - The run never reached its end: no log for this run carries END_SESSION"
    echo "       (no log, a download that never completed, or a partial run), or --expect-md5"
    echo "       refused the binary this script built"
    echo "  3  - Timeout (END_SESSION not found), or the silence watchdog stopped the run"
    echo "  4  - Ran to completion, no failure marker, but pnut-term-ts exited non-zero"
    echo "  5  - Ran to completion and did NOT pass (failure markers, or log unreadable)"
    echo "  6  - --download-only: the seal refused the binary; nothing was downloaded"
    echo "  64 - Usage error"
    echo ""
    echo "A hang is classified from the log and the verdict is printed and appended to the log:"
    echo "  HANG SIGNATURE: A channel-dead | B suite-silent | C worker-wiped | D observer-frozen | E suite-cog-dead | S silence-stop  <key=value ...>"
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

# --download-only takes the place of the test file, so it is read only as the first argument: one word cannot be a
# source in one position and a mode in another.
DOWNLOAD_ONLY=0
SEALED_BIN=""
if [[ "$1" == "--download-only" ]]; then
    if [[ -z "${2:-}" || "$2" == -* ]]; then
        echo -e "${RED}Error: --download-only requires the sealed binary (<seal>/<NNNN>/<program>.bin)${NC}"
        usage
    fi
    DOWNLOAD_ONLY=1
    SEALED_BIN="$2"
    TEST_FILE=""
    shift 2
else
    TEST_FILE="$1"
    shift
fi
# The first build option given, which --download-only refuses: it builds nothing, and its build is the manifest's.
BUILD_OPTION_GIVEN=""

TIMEOUT_SECS="60"
SILENCE_SECS="120"
PIN_DEFINE_FLAG=""
# DEFAULT "auto" -- the decision is derived from the installed
# compiler's version, not hard-coded here. See the CACHE_FLAGS block below.
# CACHE_VERIFY=0 forces it off for one run; CACHE_VERIFY=1 forces it on.
CACHE_VERIFY=${CACHE_VERIFY:-auto}
STACK_DEFINE_FLAG=""
EXTRA_DEFINE_FLAGS=""
EXTRA_TERM_FLAGS=""
# THE PROP PLUG. With more than one P2 attached, pnut-term-ts must be told which PropPlug to download through
# (its -p <device>; pnut-term-ts -n lists the devices). --plug gives it for this run; without --plug the
# environment's P2_PLUG gives it, which is how a wrapper's own --plug reaches every run it makes. With neither,
# pnut-term-ts selects the device itself, which is right only when one P2 is attached. The device used is
# recorded in the log's PLUG line either way.
PLUG_DEVICE="${P2_PLUG:-}"
EXPECT_MD5=""
MANIFEST_MD5=""     # --manifest-md5: the md5 the sheet gives the seal's manifest (--download-only)
BIN_CONTENT=""      # the BINARY line's " content=<the row's content>", for a sealed row whose content is not "-"
BUILD_ONLY=0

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
        --silence)
            if [[ -z "${2:-}" || ! "$2" =~ ^[0-9]+$ ]]; then
                echo -e "${RED}Error: --silence requires a number of seconds (0 = off)${NC}"
                usage
            fi
            SILENCE_SECS="$2"
            shift 2
            ;;
        --external)
            PIN_DEFINE_FLAG="-D SD_PINS_EXTERNAL"
            BUILD_OPTION_GIVEN="${BUILD_OPTION_GIVEN:-$1}"
            shift
            ;;
        --cache-verify)
            CACHE_VERIFY=1
            BUILD_OPTION_GIVEN="${BUILD_OPTION_GIVEN:-$1}"
            shift
            ;;
        --stack-report)
            STACK_DEFINE_FLAG="-D SD_INCLUDE_STACK_REPORT"
            BUILD_OPTION_GIVEN="${BUILD_OPTION_GIVEN:-$1}"
            shift
            ;;
        --expect-md5)
            if [[ -z "${2:-}" || ! "$2" =~ ^[0-9a-fA-F]{32}$ ]]; then
                echo -e "${RED}Error: --expect-md5 requires 32 hex digits${NC}"
                usage
            fi
            EXPECT_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"
            shift 2
            ;;
        --manifest-md5)
            if [[ -z "${2:-}" || ! "$2" =~ ^[0-9a-fA-F]{32}$ ]]; then
                echo -e "${RED}Error: --manifest-md5 requires 32 hex digits${NC}"
                usage
            fi
            MANIFEST_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"
            shift 2
            ;;
        --build-only)
            BUILD_ONLY=1
            BUILD_OPTION_GIVEN="${BUILD_OPTION_GIVEN:-$1}"
            shift
            ;;
        --download-only)
            echo -e "${RED}Error: --download-only must be the first argument: it takes the place of the test file${NC}"
            usage
            ;;
        -D|--define)
            # Pass an arbitrary -D through to pnut-ts. Used by the
            # DAT-displacement probes, which need one build per pad size and cannot
            # express that as a runtime parameter. Accumulates, so several may be given.
            if [[ -z "${2:-}" ]]; then
                echo -e "${RED}Error: $1 requires a symbol${NC}"; usage
            fi
            EXTRA_DEFINE_FLAGS="${EXTRA_DEFINE_FLAGS} -D $2"
            BUILD_OPTION_GIVEN="${BUILD_OPTION_GIVEN:-$1 $2}"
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
        -p|--plug)
            # The PropPlug pnut-term-ts downloads through (THE PROP PLUG, above). One word, as pnut-term-ts -n
            # lists it; it overrides P2_PLUG for this run.
            if [[ -z "${2:-}" || "$2" == -* || "$2" =~ [[:space:]] ]]; then
                echo -e "${RED}Error: $1 requires the PropPlug device, one word as 'pnut-term-ts -n' lists it${NC}"
                usage
            fi
            PLUG_DEVICE="$2"
            shift 2
            ;;
        -h|--help) usage ;;
        *) echo -e "${RED}Error: Unknown option: $1${NC}"; usage ;;
    esac
done

# --- Validate Arguments ---

# P2_PLUG is read from the environment, so it is held to the same one-word rule as --plug here.
if [[ "$PLUG_DEVICE" =~ [[:space:]] || "$PLUG_DEVICE" == -* ]]; then
    echo -e "${RED}Error: P2_PLUG must be one word, as 'pnut-term-ts -n' lists the device: '$PLUG_DEVICE'${NC}"
    exit 64
fi

if [[ "$DOWNLOAD_ONLY" -eq 1 ]]; then
    # A sealed binary: everything a compile would have told the log comes from its manifest row, which is held to the
    # binary by its md5 below. Every refusal here is before anything is copied, hashed or downloaded.
    if [[ -n "$BUILD_OPTION_GIVEN" ]]; then
        echo -e "${RED}Error: --download-only builds nothing, so '$BUILD_OPTION_GIVEN' cannot apply: the binary's build is its manifest row${NC}"
        usage
    fi
    if [[ -z "$EXPECT_MD5" ]]; then
        echo -e "${RED}Error: --download-only requires --expect-md5 <hex>: a download whose md5 is not pinned says nothing about what ran${NC}"
        usage
    fi
    if [[ -z "$MANIFEST_MD5" ]]; then
        echo -e "${RED}Error: --download-only requires --manifest-md5 <hex>: the sheet's md5 of the seal's manifest, which pins every row${NC}"
        usage
    fi
    if [[ "$SEALED_BIN" == /* ]]; then
        ABS_BIN="$SEALED_BIN"
    else
        ABS_BIN="$(cd "$(dirname "$SEALED_BIN")" 2>/dev/null && pwd)/$(basename "$SEALED_BIN")"
    fi
    if [[ ! -e "$ABS_BIN" ]]; then
        echo -e "${RED}Error: --download-only: no such file: $SEALED_BIN${NC}"
        exit $RV_EXIT_USAGE
    fi
    if [[ ! -f "$ABS_BIN" || "$ABS_BIN" != *.bin ]]; then
        echo -e "${RED}Error: --download-only: not a .bin file: $SEALED_BIN${NC}"
        exit $RV_EXIT_USAGE
    fi
    if ! . "$SCRIPT_DIR/lib_seal.sh"; then
        echo -e "${RED}Error: cannot source $SCRIPT_DIR/lib_seal.sh -- a sealed binary cannot be read without it${NC}"
        exit $RV_EXIT_USAGE
    fi
    BIN_DIR="$(dirname "$ABS_BIN")"
    BASENAME="$(basename "$ABS_BIN" .bin)"
    SEAL_MANIFEST="$(dirname "$BIN_DIR")/manifest.tsv"
    # _dl_refuse <why>: the seal refuses this binary. The REFUSED line goes to the console and to a log of its own, so
    # a runner that discards the console still holds it; exit 6, which no runner retries (lib_verdict.sh).
    _dl_refuse() {
        local rlog
        echo -e "${RED}=== REFUSED: $1 -- nothing was downloaded ===${NC}"
        mkdir -p "$SCRIPT_DIR/logs"
        rlog="$SCRIPT_DIR/logs/${BASENAME}_$(date +%y%m%d-%H%M%S).log"
        {
            echo "[SYSTEM] run_test.sh REFUSED: $1 -- nothing was downloaded"
            echo "[SYSTEM] run_test.sh REFUSED binary=$ABS_BIN manifest=$SEAL_MANIFEST expect_md5=$EXPECT_MD5 manifest_md5=$MANIFEST_MD5"
            echo "[SYSTEM] run_test.sh VERDICT refused exit=$RV_EXIT_REFUSED"
        } > "$rlog" 2>/dev/null && echo -e "${CYAN}Log file: $rlog${NC}"
        exit $RV_EXIT_REFUSED
    }
    if ! seal_bench_check "$SEAL_MANIFEST" "$PROJECT_ROOT" "$MANIFEST_MD5"; then
        _dl_refuse "the seal cannot be run here: $SEAL_WHY"
    fi
    if ! seal_row_of_file "$SEAL_MANIFEST" "$(basename "$BIN_DIR")/$(basename "$ABS_BIN")"; then
        _dl_refuse "$SEAL_MANIFEST holds no usable row for $(basename "$BIN_DIR")/$(basename "$ABS_BIN") ($SEAL_WHY)"
    fi
    TEST_DIR="$BIN_DIR"
    BASENAME="$(basename "$ABS_BIN" .bin)"
    BIN_FILE="$(basename "$ABS_BIN")"
    BUILD_CLOCK_HZ="$SEAL_CLOCK"
    BIN_SRC="$SEAL_SRC"
    [[ "$SEAL_CONTENT" == "-" ]] || BIN_CONTENT=" content=$SEAL_CONTENT"
    ALL_DEFINE_FLAGS=""
    for _sym in ${SEAL_DEFINES//,/ }; do
        ALL_DEFINE_FLAGS="$ALL_DEFINE_FLAGS -D $_sym"
    done
    # For the banner below: what the row says the binary was built with.
    case ",$SEAL_DEFINES," in *,SD_PINS_EXTERNAL,*) PIN_DEFINE_FLAG="-D SD_PINS_EXTERNAL" ;; esac
    case ",$SEAL_DEFINES," in *,SD_INCLUDE_STACK_REPORT,*) STACK_DEFINE_FLAG="-D SD_INCLUDE_STACK_REPORT" ;; esac
else
    if [[ -n "$MANIFEST_MD5" ]]; then
        echo -e "${RED}Error: --manifest-md5 pins a seal, and is read only with --download-only${NC}"
        usage
    fi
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
fi

# Validate timeout is numeric
if ! [[ "$TIMEOUT_SECS" =~ ^[0-9]+$ ]]; then
    echo -e "${RED}Error: Timeout must be a positive integer${NC}"
    usage
fi

echo -e "${CYAN}Test: $BASENAME${NC}"
if [[ "$DOWNLOAD_ONLY" -eq 1 ]]; then
    echo -e "${CYAN}From: sealed binary $ABS_BIN (nothing is compiled)${NC}"
    echo -e "${CYAN}Seal: $SEAL_MANIFEST (head ${SEAL_HEAD:0:7}, pnut-ts $SEAL_PNUT, made $SEAL_MADE); source $SEAL_SRC${SEAL_DEFINES:+, -D ${SEAL_DEFINES//,/ -D }}${NC}"
else
    echo -e "${CYAN}From: $TEST_DIR${NC}"
fi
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

# --- Compilation (none under --download-only, whose binary, clock and defines are set above) ---

cd "$TEST_DIR"

if [[ "$DOWNLOAD_ONLY" -eq 0 ]]; then
echo -e "${GREEN}=== Compiling $BASENAME.spin2 ===${NC}"

# Include paths: src/ for driver, src/UTILS/ for utilities, src/regression-tests/ for test utilities
# pnut-ts requires relative paths (does not support absolute -I paths)
# Compute relative paths from TEST_DIR to project directories
_relpath() {   # the paths travel as arguments, never inside the program text: a quote or a space in one stays a path
    python3 -c "import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))" "$1" "$2"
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

# The cache directory is one word of its own, so a path with a space in it reaches pnut-ts whole. The -D flags are
# plain words (a symbol never holds a space) and are split as before.
if [[ "$CACHE_VERIFY" == "1" ]]; then
    CACHE_FLAGS="--cache-verify --cache-dir $CACHE_DIR"
    CACHE_ARGS=(--cache-verify --cache-dir "$CACHE_DIR")
    echo "  Cache:    VERIFY ($CACHE_VERIFY_WHY)"
elif [[ "$USE_CACHE" == "0" ]]; then
    CACHE_FLAGS=""
    CACHE_ARGS=()
    echo "  Cache:    DISABLED (USE_CACHE=0)"
else
    CACHE_FLAGS="--cache --cache-dir $CACHE_DIR"
    CACHE_ARGS=(--cache --cache-dir "$CACHE_DIR")
    echo "  Cache:    on, unverified ($CACHE_VERIFY_WHY)"
fi
# -l writes the listing <name>.lst beside the source, whose CLKFREQ: line is the clock the compiler
# built the program for (the BUILD line's clock when no clock symbol is given). Measured with
# pnut-ts v1.55.12, -l leaves the binary byte-for-byte the same, with and without the cache. Any
# listing an earlier build left is removed first, so the one read is this build's.
COMPILE_CMD="pnut-ts -d -l $CACHE_FLAGS $PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $EXTRA_DEFINE_FLAGS -I $SRC_PATH -I $UTILS_PATH -I $DEMO_PATH -I $REGTEST_PATH $BASENAME.spin2"
echo "  Command: $COMPILE_CMD"
LST_FILE="$BASENAME.lst"
rm -f "$LST_FILE"

# shellcheck disable=SC2086
if ! pnut-ts -d -l ${CACHE_ARGS[@]+"${CACHE_ARGS[@]}"} $PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $EXTRA_DEFINE_FLAGS -I "$SRC_PATH" -I "$UTILS_PATH" -I "$DEMO_PATH" -I "$REGTEST_PATH" "$BASENAME.spin2"; then
    echo -e "${RED}=== Compilation FAILED ===${NC}"
    exit 1
fi

BIN_FILE="$BASENAME.bin"
if [[ ! -f "$BIN_FILE" ]]; then
    echo -e "${RED}Error: Binary file not generated: $BIN_FILE${NC}"
    exit 1
fi

echo -e "${GREEN}=== Compilation successful ===${NC}"

# The clock the BUILD line records (rv_requested_clock_hz), read from this build's listing straight
# after the compile. Like the shared .bin until its private copy below, the listing can still be
# replaced or removed by another build of the same source in that moment; a removed listing records
# no clock, and the run fails as clock not recorded.
ALL_DEFINE_FLAGS="$PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $EXTRA_DEFINE_FLAGS"
BUILD_CLOCK_HZ="$(rv_requested_clock_hz "$ALL_DEFINE_FLAGS" "$LST_FILE")"
fi   # the compilation

# --- Build pin: the md5 of the binary this script just built, or of the sealed binary ---
#
# THIS IS THE BINARY THAT IS DOWNLOADED, so it is the one an expected md5 must name. A caller that
# built the program some other way (other include paths, another driver of the compiler) holds a
# hash of a different file. The comparison is made BEFORE anything reaches the P2. A sealed binary
# is held to its manifest row's md5 as well, so the clock and defines the row gives are that
# binary's.
# md5 -q is macOS, md5sum is Linux; both give the same 32 hex digits.
_file_md5() {
    if command -v md5sum >/dev/null 2>&1; then md5sum "$1" | cut -c1-32; else md5 -q "$1"; fi
}
# The binary is copied once into a directory only this run uses, and the hash, the comparison and
# the download all read that copy. The shared .bin can be rewritten between a hash and a download
# (another build of the same source); the copy cannot. The copy keeps the program's basename, so
# the BINARY line's file= is unchanged.
PRIV_DIR="$(mktemp -d "${TMPDIR:-/tmp}/run_test.XXXXXX")"
if [[ -z "$PRIV_DIR" || ! -d "$PRIV_DIR" ]]; then
    echo -e "${RED}Error: cannot create a private directory for the binary${NC}"
    exit 1
fi
trap 'rm -rf "$PRIV_DIR"' EXIT
# _record_verdict <word> <exit>: the runner's own final verdict, once, last in the run's log (when it has one), so a
# reader of the artifact has the code this script exits with and not only the terminal's (the TERMINAL line).
# An INT or TERM that arrives while the terminal runs, before this script has found and copied the run's log
# (LOG_FILE is still unset), writes no VERDICT line: there is no log of this script's own to write it into, and the
# terminal's headless log it leaves behind is incomplete (no END_SESSION), so an operator abort reads as an
# unfinished run, never as a verdict.
VERDICT_WRITTEN=0
_record_verdict() {
    [[ "$VERDICT_WRITTEN" -eq 0 && -n "${LOG_FILE:-}" && -f "$LOG_FILE" ]] || return 0
    VERDICT_WRITTEN=1
    echo "[SYSTEM] run_test.sh VERDICT $1 exit=$2" >> "$LOG_FILE"
}
trap '_record_verdict interrupted 130; exit 130' INT
trap '_record_verdict interrupted 143; exit 143' TERM
PRIV_BIN="$PRIV_DIR/$BIN_FILE"
if ! cp "$BIN_FILE" "$PRIV_BIN"; then
    echo -e "${RED}Error: cannot copy $BIN_FILE to the private directory${NC}"
    exit 1
fi
BIN_MD5="$(_file_md5 "$PRIV_BIN")"
echo "  Binary md5: $BIN_MD5"
if [[ -z "$BUILD_CLOCK_HZ" ]]; then
    # No clock means the run would be judged "clock not recorded" after it had used the board, so it
    # is refused here, before anything reaches the P2, and --build-only reports the build unusable.
    echo -e "${RED}=== REFUSED: no build clock -- two clock symbols, or no single CLKFREQ: line in $LST_FILE -- nothing was downloaded ===${NC}"
    exit $RV_EXIT_COMPILE
fi
if [[ "$DOWNLOAD_ONLY" -eq 1 ]]; then
    echo "  Clock:   $BUILD_CLOCK_HZ Hz (the manifest row's, read at the seal's build)"
else
    echo "  Clock:   $BUILD_CLOCK_HZ Hz"
    # A clock symbol the program ignores (a utility that fixes its own clock) is recorded at the symbol's
    # clock; the listing says what the binary was built for, so a disagreement is said here.
    LISTING_CLOCK_HZ="$(rv_listing_clock_hz "$LST_FILE")"
    if [[ -n "$LISTING_CLOCK_HZ" && "$LISTING_CLOCK_HZ" != "$BUILD_CLOCK_HZ" ]]; then
        echo -e "${YELLOW}  Note:    the clock symbol asks for $BUILD_CLOCK_HZ Hz, and the listing says the program was built for $LISTING_CLOCK_HZ Hz${NC}"
    fi
fi
if [[ "$DOWNLOAD_ONLY" -eq 1 && "$BIN_MD5" != "$SEAL_MD5" ]]; then
    _dl_refuse "sealed binary md5 $BIN_MD5 is not its manifest row's $SEAL_MD5"
fi
if [[ -n "$EXPECT_MD5" && "$BIN_MD5" != "$EXPECT_MD5" ]]; then
    if [[ "$DOWNLOAD_ONLY" -eq 1 ]]; then
        _dl_refuse "sealed binary md5 $BIN_MD5 is not the expected $EXPECT_MD5"
    fi
    echo -e "${RED}=== REFUSED: built binary md5 $BIN_MD5 is not the expected $EXPECT_MD5 -- nothing was downloaded ===${NC}"
    exit $RV_EXIT_NO_DOWNLOAD
fi
if [[ "$BUILD_ONLY" -eq 1 ]]; then
    # The clock and the -D symbols the BUILD line would record, for a seal's manifest row (tools/lib_seal.sh).
    echo "BUILD-CLOCK: clock_hz=$BUILD_CLOCK_HZ defines=$(rv_define_symbols "$ALL_DEFINE_FLAGS")"
    echo "BUILD-ONLY: $TEST_DIR/$BIN_FILE md5=$BIN_MD5"
    exit 0
fi

# --- Run Test with Headless Mode ---

echo ""
echo -e "${GREEN}=== Running test (headless mode) ===${NC}"
echo "  Binary:  $BIN_FILE (private copy, md5 $BIN_MD5)"
echo "  Timeout: ${TIMEOUT_SECS} seconds"
echo "  Baud:    from binary (_baud_)"
echo ""

# Create logs subdirectory in test location for pnut-term-ts
mkdir -p "./logs"

# Record time before running (to find new log files)
BEFORE_TIME=$(date +%s)
# TRANSCRIPT IDENTITY. The newest headless log written at or after BEFORE_TIME (a whole second) could be an earlier
# run's, written in the same second in this shared directory. The logs that exist before this run starts are listed,
# and a log on that list is never this run's: the transcript is a file this run created. (Names carry the terminal's
# own timestamp, so a new run writes a new name.)
PRE_LOGS="$(ls ./logs/headless_*.log 2>/dev/null)"
_log_is_older() {   # _log_is_older <file>: true when the file was there before this run started
    [[ -n "$PRE_LOGS" ]] && printf '%s\n' "$PRE_LOGS" | grep -qxF -- "$1"
}

baton_check_configured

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
echo "  PropPlug: ${PLUG_DEVICE:-auto (pnut-term-ts selects the device)}"

# THE IN-FLIGHT MONITOR (header: baton beat + silence budget). It runs beside pnut-term-ts,
# which stays in the FOREGROUND so its stdin, signals and output are exactly what they were.
# It watches the newest headless log written for THIS run (mtime at or after BEFORE_TIME,
# the same selection the log copy below uses), by SIZE: a log that has grown is a run that
# is speaking. Bash 3.2 clean: no $BASHPID, no associative arrays.
RT_BEAT_SECS="${RT_BEAT_SECS:-60}"
RT_DOWNLOAD_GRACE_SECS="${RT_DOWNLOAD_GRACE_SECS:-60}"
SILENCE_FLAG="$(mktemp "${TMPDIR:-/tmp}/run_test_silence.XXXXXX")"
: > "$SILENCE_FLAG"

_mtime() {   # _mtime <file>
    if [[ "$(uname)" == "Darwin" ]]; then stat -f %m "$1" 2>/dev/null; else stat -c %Y "$1" 2>/dev/null; fi
}

_run_log_now() {   # the newest headless log of THIS run, or nothing
    local f t
    for f in $(ls -t ./logs/headless_*.log 2>/dev/null); do
        _log_is_older "$f" && continue
        t="$(_mtime "$f")"
        if [[ -n "$t" && "$t" -ge "$BEFORE_TIME" ]]; then echo "$f"; return 0; fi
    done
    return 0
}

_run_monitor() {   # _run_monitor <pnut-term-ts parent pid>
    local parent="$1" me log size prev_size=-1 now last_change last_beat grew=0 allowance p silent
    me="$(sh -c 'echo $PPID')"
    last_change="$(date +%s)"; last_beat="$last_change"
    while kill -0 "$parent" 2>/dev/null; do
        sleep 2 >/dev/null 2>&1
        now="$(date +%s)"
        log="$(_run_log_now)"
        size=""
        if [[ -n "$log" ]]; then
            size="$(LC_ALL=C wc -c < "$log" 2>/dev/null | tr -d ' ')"
            if [[ "$prev_size" -lt 0 ]]; then
                prev_size="$size"; last_change="$now"           # first sight: the clock starts here
            elif [[ "$size" != "$prev_size" ]]; then
                prev_size="$size"; last_change="$now"; grew=1   # the run is speaking
            fi
        fi
        if (( now - last_beat >= RT_BEAT_SECS )); then
            baton_beat "run_test: ${BASENAME} $(( now - RUN_START ))s in, log ${size:-not yet written} bytes, last output $(( now - last_change ))s ago"
            last_beat="$now"
        fi
        # armed only once a log exists for this run; before that, -t is the only ceiling
        if [[ "$SILENCE_SECS" -gt 0 && -n "$log" ]]; then
            allowance="$SILENCE_SECS"
            [[ "$grew" -eq 0 ]] && allowance=$(( SILENCE_SECS + RT_DOWNLOAD_GRACE_SECS ))
            silent=$(( now - last_change ))
            if (( silent >= allowance )); then
                echo "silence ${silent}s limit ${allowance}s log ${log} ${size} bytes" > "$SILENCE_FLAG"
                echo ""
                echo -e "${RED}=== SILENCE WATCHDOG: the log has not grown for ${silent}s (limit ${allowance}s) -- stopping pnut-term-ts ===${NC}"
                echo -e "${RED}    Reported as a timeout (exit 3), as a -t expiry is, unless the log shows the terminal detected END_SESSION; the hang signature is read from the log.${NC}"
                for p in $(pgrep -P "$parent" -f pnut-term-ts 2>/dev/null); do
                    [[ "$p" != "$me" ]] && kill -TERM "$p" 2>/dev/null
                done
                sleep 5 >/dev/null 2>&1
                for p in $(pgrep -P "$parent" -f pnut-term-ts 2>/dev/null); do
                    [[ "$p" != "$me" ]] && kill -KILL "$p" 2>/dev/null
                done
                return 0
            fi
        fi
    done
}

_run_monitor $$ &
MONITOR_PID=$!
trap 'kill "$MONITOR_PID" 2>/dev/null; rm -f "$SILENCE_FLAG"; rm -rf "$PRIV_DIR"' EXIT

PLUG_FLAGS=()
[[ -n "$PLUG_DEVICE" ]] && PLUG_FLAGS=(-p "$PLUG_DEVICE")
pnut-term-ts --headless -r "$PRIV_BIN" --end-marker --timeout "$TIMEOUT_SECS" ${PLUG_FLAGS[@]+"${PLUG_FLAGS[@]}"} $EXTRA_TERM_FLAGS
PNUT_EXIT_CODE=$?

# Stop the monitor before anything else: a background process holding this script's stdout
# would keep a caller's $(...) waiting after the script has exited.
kill "$MONITOR_PID" 2>/dev/null
wait "$MONITOR_PID" 2>/dev/null
SILENCE_STOPPED=false
SILENCE_SILENT=""
SILENCE_LIMIT=""
# What the terminal and the flag file were before anything below remaps either: written to the log
# as the TERMINAL line, so the flag and the terminal's status can be read side by side afterwards.
RAW_PNUT_EXIT_CODE=$PNUT_EXIT_CODE
if [[ ! -e "$SILENCE_FLAG" ]]; then
    RAW_SILENCE_FLAG="absent"
elif [[ ! -s "$SILENCE_FLAG" ]]; then
    RAW_SILENCE_FLAG="empty"
else
    RAW_SILENCE_FLAG="$(head -n 1 "$SILENCE_FLAG" 2>/dev/null)"
    [[ -n "$RAW_SILENCE_FLAG" ]] || RAW_SILENCE_FLAG="empty"
fi
# The flag's whole content, kept for rv_silence_decide (below, once the log is copied). The flag alone
# decides a silence stop: only the monitor writes it, when it decides to stop the run, so the
# terminal's status is not consulted (a terminal that shuts down cleanly after the signal exits 0;
# a killed one exits 143/137). rv_silence_decide in lib_verdict.sh states the one exception.
SILENCE_FLAG_TEXT=""
[[ -s "$SILENCE_FLAG" ]] && SILENCE_FLAG_TEXT="$(cat "$SILENCE_FLAG" 2>/dev/null)"
rm -f "$SILENCE_FLAG"
RUN_END=$(date +%s)
RUN_ELAPSED=$((RUN_END - RUN_START))

echo ""

# --- Find and copy the log file ---

LOG_FILE=""
if [[ -d "./logs" ]]; then
    for f in $(ls -t ./logs/headless_*.log 2>/dev/null); do
        _log_is_older "$f" && continue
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

# Whether this run was a silence stop, from the flag, the terminal's status and the copied log
# (rv_silence_decide in lib_verdict.sh, which states the rule and its one exception). A flag
# withdrawn there is recorded in the log by that function.
rv_silence_decide "$SILENCE_FLAG_TEXT" "$RAW_PNUT_EXIT_CODE" "$LOG_FILE"
SILENCE_STOPPED=$RV_SILENCE_STOPPED
SILENCE_SILENT=$RV_SILENCE_SILENT
SILENCE_LIMIT=$RV_SILENCE_LIMIT
PNUT_EXIT_CODE=$RV_SILENCE_EXIT
if [[ "$RV_SILENCE_WITHDRAWN" == true ]]; then
    echo -e "${YELLOW}  NOTE: the silence watchdog fired, but the log carries the terminal's own end-marker detection -- the run had finished; the stop is not reported.${NC}"
fi

# The log itself carries what this script knows and the terminal does not: which binary was
# downloaded, and that the silence watchdog (not the terminal's own timeout) ended the run. The
# watchdog stops pnut-term-ts, which then writes no timeout record, so without this line the stop
# would be an unclassified hang.
if [[ -n "$LOG_FILE" ]]; then
    # src= is the source the binary was built from, relative to the project root (absolute when it
    # lies outside the tree): the host reads it to tell an apparatus probe's binary from a suite's
    # (rv_binary_is_probe in lib_verdict.sh). A sealed binary's is its manifest row's, set above.
    if [[ "$DOWNLOAD_ONLY" -eq 0 ]]; then
        BIN_SRC="$ABS_TEST_FILE"
        [[ "$BIN_SRC" == "$PROJECT_ROOT/"* ]] && BIN_SRC="${BIN_SRC#"$PROJECT_ROOT/"}"
    fi
    echo "[SYSTEM] run_test.sh BINARY md5=${BIN_MD5} file=${BIN_FILE} src=${BIN_SRC}${BIN_CONTENT}" >> "$LOG_FILE"
    echo "[SYSTEM] run_test.sh TERMINAL exit=${RAW_PNUT_EXIT_CODE} silence_flag=${RAW_SILENCE_FLAG}" >> "$LOG_FILE"
    # Which P2 the run was on: the PropPlug pnut-term-ts was given, or "auto" when it selected the device itself.
    echo "[SYSTEM] run_test.sh PLUG device=${PLUG_DEVICE:-auto}" >> "$LOG_FILE"
    # The clock and the whole -D set the binary was built with, from the same words the compile
    # line was given, so the host can judge a NOT RUN for a build symbol (rv_record_build_clock). The
    # clock is BUILD_CLOCK_HZ, read after the compile, or for a sealed binary, from its manifest row.
    rv_record_build_clock "$LOG_FILE" "$BUILD_CLOCK_HZ" "$ALL_DEFINE_FLAGS"
    if [[ "$SILENCE_STOPPED" == true ]]; then
        rv_record_silence "$LOG_FILE" "${SILENCE_SILENT:-0}" "${SILENCE_LIMIT:-0}"
    fi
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
# Completion evidence is read only on the exit paths that use it: a timeout (124) is a timeout
# whatever the log holds.
if [[ $PNUT_EXIT_CODE -ne 124 ]]; then
    rv_completion "$LOG_FILE"
else
    RV_RAN_TO_COMPLETION=false; RV_TOTALS_SEEN=false; RV_LOG_PRESENT=false; RV_DOWNLOADED=false
fi

_show_markers() {   # the first lines that matched, and the no-totals marker when it counted
    echo -e "${RED}    First lines that matched (${RV_ERR_MODE} scan, cleaned text):${NC}"
    # grep stops itself after five lines and reads the text from a here-string, so no writer is
    # left facing a reader that quit: a builtin printf piped into `head -5` reports "write error:
    # Broken pipe" when thousands of lines match.
    LC_ALL=C grep -m 5 -aE -- "$RV_ERR_PATTERN" <<<"$RV_ERR_CLEAN" 2>/dev/null | sed 's/^/      /'
    if [[ "$RV_NO_TOTALS" -eq 1 ]]; then
        echo -e "${RED}      (and: the framework started tests but printed no totals line -- the suite did not finish)${NC}"
    fi
    if [[ "$RV_TOTALS_CUT" -eq 1 ]]; then
        echo -e "${RED}      (and: the totals line is cut -- the capture ended inside it, so the verdict line is missing)${NC}"
    fi
    if [[ "$RV_EXP_FAIL" -eq 1 ]]; then
        echo -e "${RED}      (and: the transcript is not what the suite declared: ${RV_EXP_WHY})${NC}"
    fi
    if [[ "$RV_CLK_FAIL" -eq 1 ]]; then
        echo -e "${RED}      (and: clock: ${RV_CLK_WHY})${NC}"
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
            if [[ "$RV_RAN_TO_COMPLETION" == true ]]; then
                echo -e "${RED}    END_SESSION was reached, so the run finished; it did NOT pass (exit 5).${NC}"
            else
                echo -e "${RED}    The terminal exited 0, and the log stops short of END_SESSION; it did NOT pass (exit 5).${NC}"
            fi
            _show_markers
        elif [[ "$RV_RAN_TO_COMPLETION" != true ]]; then
            echo -e "${RED}=== RUN DID NOT REACH END_SESSION -- the terminal exited 0 over a log that stops short of it [${RUN_ELAPSED}s elapsed] ===${NC}"
            echo -e "${RED}    Not a pass (exit 2).${NC}"
        else
            echo -e "${GREEN}=== RUN PASSED (END_SESSION, no failure markers) [${RUN_ELAPSED}s elapsed] ===${NC}"
        fi
        ;;
    124)
        if [[ "$SILENCE_STOPPED" == true ]]; then
            echo -e "${RED}=== TEST FAILED (Silent: the log did not grow within the ${SILENCE_LIMIT:-$SILENCE_SECS}s silence budget) [${RUN_ELAPSED}s elapsed] ===${NC}"
        else
            echo -e "${RED}=== TEST FAILED (Timeout after ${TIMEOUT_SECS}s) [${RUN_ELAPSED}s elapsed] ===${NC}"
        fi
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
    # Of those, the ones the host could not hold to the card line or the build's -D set (rv_expect_text).
    if [[ "${RV_EXP_UNJUDGED:-0}" -gt 0 ]]; then
        echo -e "${YELLOW}  $(rv_unjudged_phrase) -- accepted on the suite's own word or premise, not checked against the card table or the build${NC}"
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
# (rv_completion ran with the marker scan above, before the sanitizer replaced any NUL, so a NUL
# inside END_SESSION cannot hide it.)
rv_rt_exit "$PNUT_EXIT_CODE"

if [[ $RV_EXIT -eq $RV_EXIT_NO_DOWNLOAD ]]; then
    case "$RV_EXIT2_CAUSE" in
        no-log)              echo -e "${RED}  EXIT 2 CAUSE: no-log -- no log was written for this run; nothing reached the terminal's headless log.${NC}" ;;
        download-incomplete) echo -e "${RED}  EXIT 2 CAUSE: download-incomplete -- the terminal never reported the download complete; the binary did not reach the P2. Log: ${LOG_FILE}${NC}" ;;
        partial-run)         echo -e "${RED}  EXIT 2 CAUSE: partial-run -- the download completed and the log stops short of END_SESSION; the program started and did not finish. The log is kept: ${LOG_FILE}${NC}" ;;
    esac
fi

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

# The runner's own final verdict and exit code, last in the log (_record_verdict). Exit 2 is worded by its cause,
# as rv_rt_exit names it (no-log, download-incomplete or partial-run).
if [[ -n "$LOG_FILE" && -f "$LOG_FILE" ]]; then
    case $RV_EXIT in
        "$RV_EXIT_PASS")             _verdict_word=pass ;;
        "$RV_EXIT_COMPILE")          _verdict_word=compile-failed ;;
        "$RV_EXIT_NO_DOWNLOAD")      _verdict_word="${RV_EXIT2_CAUSE:-no-download}" ;;
        "$RV_EXIT_TIMEOUT")          _verdict_word=timeout ;;
        "$RV_EXIT_TERMINAL_ANOMALY") _verdict_word=terminal-anomaly ;;
        "$RV_EXIT_NOT_PASSED")       _verdict_word=not-passed ;;
        "$RV_EXIT_REFUSED")          _verdict_word=refused ;;
        "$RV_EXIT_USAGE")            _verdict_word=usage ;;
        *)                           _verdict_word=unknown ;;
    esac
    _record_verdict "$_verdict_word" "$RV_EXIT"
fi

exit $RV_EXIT
