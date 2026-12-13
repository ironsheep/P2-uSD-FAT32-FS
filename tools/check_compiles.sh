#!/bin/bash
# check_compiles.sh -- compile EVERY buildable target in the tree.
#
# WHY THIS EXISTS. run_test.sh builds one file at a time, on request, so a file
# nobody asks for can stop compiling and nothing reports it. Found on the first
# run: diagnostic-tests/SD_diag_cmd13_capture.spin2 had referenced
# sd.CW_CMD23_SUPPORTED since v2.0.0 moved that constant to cardCapabilities()
# as CC_CMD23_SUPPORTED -- a dead diagnostic, silently, for an entire release.
#
# It is also the cheapest check after a compiler upgrade: it says in one pass
# whether the new pnut-ts broke anything.
#
# *** THE FAILURE DETECTOR IS NOT A GREP FOR "error". *** The first version of
# this matched the word inside SD_RT_error_handling_tests.spin2's own filename,
# echoed back on pnut-ts's command-line line, and reported two passing suites as
# failures. It keys on pnut-ts's EXIT STATUS and on the absence of a "Wrote"
# line -- facts about the build, not about the text of the path.
#
# Usage:  tools/check_compiles.sh [--no-cache]
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
. "$(cd "$(dirname "$0")" && pwd)/lib_timeout.sh" || { echo "FATAL: cannot source lib_timeout.sh -- refusing rather than scoring every target as failed" >&2; exit 2; }
CACHE="--cache --cache-dir $ROOT/.pnut-cache"
[[ "${1:-}" == "--no-cache" ]] && CACHE=""

echo "compiler: $(pnut-ts --version 2>&1 | head -1)"
echo ""

pass=0; fail=0; failed=""; stale_retries=0
# The formatter's bench symbols with a sample serial number ($0000_0F14), one copy for every entry that
# builds the formatter as it runs at the bench: the "#bench" entry and the vehicle's "#fp" entry. A
# one-line assignment on purpose: compile_one.sh reads it from here, so the symbols are never copied.
FORMAT_BENCH_DEFS="-D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0 -D FORMAT_PSN_1_0 -D FORMAT_PSN_2_0 -D FORMAT_PSN_3_0 -D FORMAT_PSN_4_0 -D FORMAT_PSN_5_F -D FORMAT_PSN_6_1 -D FORMAT_PSN_7_4"
# COVERAGE: the glob must reach the SHIPPING top-level programs in src/UTILS --
# SD_card_identify, SD_card_characterize, SD_performance_benchmark, SD_format_card,
# SD_FAT32_audit, SD_FAT32_fsck -- and SD_demo_shell as well as EXAMPLES. A glob that
# stops at EXAMPLES compiles none of them, so a tree-wide rename can leave all seven
# broken while the matrix still reports green, which is the hole this script exists to close.
# Every file in src/UTILS and src/DEMO compiles standalone, so both directories are
# globbed whole rather than by a top-level-program list that would drift.
for f in "$ROOT"/diagnostic-tests/*.spin2 \
         "$ROOT"/src/regression-tests/SD_RT_*.spin2 \
         "$ROOT"/src/regression-tests/apparatus/RT_apparatus_*.spin2 \
         "$ROOT"/src/regression-tests/pending/*_pending.spin2 \
         "$ROOT"/src/regression-tests/TestCard/*.spin2 \
         "$ROOT"/src/EXAMPLES/*.spin2 \
         "$ROOT"/src/UTILS/*.spin2 \
         "$ROOT"/src/DEMO/*.spin2 \
         "$ROOT/src/regression-tests/SD_RT_mount_tests.spin2#watch" \
         "$ROOT/src/UTILS/SD_format_card.spin2#bench" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#fi" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#fil" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#fil48" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#ro" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#readback" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#fp" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#hooks" \
         "$ROOT/diagnostic-tests/SD_bus_transaction_audit.spin2#hs" \
         "$ROOT/diagnostic-tests/SD_bus_capture.spin2#osnone" \
         "$ROOT/diagnostic-tests/SD_bus_capture.spin2#os01" \
         "$ROOT/diagnostic-tests/SD_bus_capture.spin2#os04" \
         "$ROOT/diagnostic-tests/SD_bus_capture.spin2#os48" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34zero" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34silent" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34silentb" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34refused" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34raise" \
         "$ROOT/src/regression-tests/SD_RT_crc_validation_tests.spin2#w34raiseb" \
         "$ROOT/src/regression-tests/SD_RT_error_injection_tests.spin2#wxstop" \
         "$ROOT/src/regression-tests/SD_RT_error_injection_tests.spin2#wxprobe" \
         "$ROOT/src/regression-tests/SD_RT_multihandle_tests.spin2#rec" \
         "$ROOT/src/regression-tests/SD_RT_multihandle_tests.spin2#recwrong" \
         "$ROOT/src/regression-tests/SD_RT_multihandle_tests.spin2#recpads" \
         "$ROOT/src/regression-tests/SD_RT_multihandle_tests.spin2#recprobe" \
         "$ROOT/src/regression-tests/apparatus/RT_apparatus_busmon.spin2#recone" \
         "$ROOT/src/regression-tests/SD_bus_recorder_example.spin2" \
         "$ROOT/src/regression-tests/SD_bus_recorder_example.spin2#exoff" \
         "$ROOT/src/regression-tests/SD_bus_recorder_example.spin2#exext" \
         "$ROOT/src/regression-tests/SD_bus_recorder_example.spin2#exsmall" \
         "$ROOT/src/regression-tests/SD_bus_logger_example.spin2" \
         "$ROOT/src/regression-tests/SD_bus_logger_example.spin2#logwrong" \
         "$ROOT/src/regression-tests/SD_bus_logger_example.spin2#logdepth"; do
    # A "#watch" entry is the same file built a second time with the opt-in write watch
    # (isp_rt_watch.spin2), which no other target compiles because run_regression.sh never
    # defines RT_WATCH. Without this entry the watch could stop compiling unseen.
    # A "#bench" entry is the formatter's bench build, which declares the regression card table
    # and is otherwise built at the bench, by the runners, for the card in the socket, and by
    # compile_one.sh from FORMAT_BENCH_DEFS above: here with a sample serial number ($0000_0F14), so
    # a break in it is seen before a visit.
    # "#fi", "#fil", "#fil48", "#ro", "#readback" and "#fp" are the bus-transaction audit's build arms
    # (diagnostic-tests/SD_bus_transaction_audit.spin2), each a second build of the vehicle that no
    # other target compiles, because the plain entry builds its default arm and a run builds one arm
    # at the bench. They are AUDIT_FIRST_INIT (at 200 MHz, as it is run), the same with FI_LATE (its
    # lengthened CMD12 reply wait, which exports the test hooks), AUDIT_READ_ORDER,
    # AUDIT_STRAND_READBACK and AUDIT_FORMAT_PROBE, which also needs the formatter's bench symbols and
    # takes the same sample serial number as "#bench". "#hooks" and "#hs" are its two older arms,
    # AUDIT_HOOKS and AUDIT_HS (AUDIT_EXTRA_PATHS adds no capture, so it has no entry).
    # "#osnone", "#os01", "#os04" and "#os48" are the one-shot capture vehicle's read-order arm
    # (diagnostic-tests/SD_bus_capture.spin2, -D OS_READ_ORDER): the build with no failing index
    # (OS_FAIL_NONE), one at the order's first read (01), one with a one-digit index named by two digit
    # symbols (04) and one at the order's last read (48). The plain entry builds the vehicle's default arm; the arm's refusals (a missing,
    # doubled, out-of-range or excluded symbol) stop the build by #error and have no entry, because
    # every entry here must compile.
    # "#w34zero", "#w34silent", "#w34silentb", "#w34refused", "#w34raise" and "#w34raiseb" are the crc validation suite's recording
    # build (src/regression-tests/SD_RT_crc_validation_tests.spin2, -D WIRE_34), one build for each of
    # its windows W34_ZERO, W34_SILENT, W34_SILENT_B, W34_REFUSED, W34_RAISE and W34_RAISE_B, which no other target compiles;
    # their binaries go to a scratch directory as the vehicle's arms' do. Bus capture is built with NEIGHBOUR_56, so each
    # carries it; the recorder defines it unless MON_LANDED_PADS is exported, so no arm needs it to compile.
    # "#wxstop" and "#wxprobe" are the error injection suite's recording build
    # (src/regression-tests/SD_RT_error_injection_tests.spin2, -D WIRE_EXPIRY), one build for each of
    # its windows WX_STALL_STOP and WX_FIRST_PROBE, which no other target compiles; each carries
    # NEIGHBOUR_56 as the crc arms do, and their binaries go to a scratch directory.
    # "#rec", "#recwrong", "#recpads" and "#recone" are the builds of the bus monitor's instrument
    # (src/regression-tests/isp_bus_monitor.spin2, -D BUS_INSTRUMENT), which no globbed target compiles:
    # the globs reach no isp_* object, and a suite's plain entry compiles the monitor without its instrument,
    # except the clock-rate suite's, which defines the one-shot instrument itself (BUS_ONESHOT) and so is built by its glob.
    # "#rec" is the multi-handle suite's recorded build, the ring recorder on the default pins and
    # depth; "#recwrong" the same suite's wrong-wiring build (MH_WRONG_PINS: an observer the recorder
    # refuses when it is armed, which still has to compile); "#recpads" its jumpered-layout build
    # (MON_LANDED_PADS, with the pads overridden where the suite declares the monitor). "#recone" is
    # the one-shot instrument (BUS_ONESHOT), compiled into the monitor's own apparatus probe, whose
    # default build is the one-shot engine; nothing there calls the instrument, and a method nothing
    # calls is compiled all the same. Each binary goes to a scratch directory.
    # The bus recorder's example (src/regression-tests/SD_bus_recorder_example.spin2) is named here
    # because no glob reaches it. Its plain entry is its default build, which defines BUS_INSTRUMENT
    # itself and records the Edge socket at the default depth. "#exoff" is the same program without
    # the recorder (EXAMPLE_NO_RECORDER leaves out the two lines that add it), "#exext" the external
    # header's wiring (SD_PINS_EXTERNAL: the eight pin overrides on the recorder's declaration, the
    # only build of them here), and "#exsmall" the smaller ring (EXAMPLE_SMALL_DEPTH). The three
    # variants' binaries go to a scratch directory.
    # The SD write logger (the monitor built with BUS_LOGGER) is compiled by its example
    # (src/regression-tests/SD_bus_logger_example.spin2), named here because no glob reaches it, and
    # by its apparatus probe and its card diagnostic, which the globs reach. The example's plain entry
    # is the logger at its default pins and depth on the Edge socket, which the example defines
    # itself. "#logwrong" is the receiver on P52 (EXAMPLE_LOG_RX_52: LOG_RX = 52, 7 pins from MOSI,
    # which arm() refuses by rule 12 at run time, and which still has to compile), and "#logdepth"
    # the smallest record memory (EXAMPLE_SMALL_DEPTH: LOG_DEPTH = 64). Both binaries go to a
    # scratch directory.
    # A variant that names a SCRATCH binary (-o) has it written to a scratch directory and removed, so
    # the .bin the plain entry for the same file wrote (src/UTILS/SD_format_card.bin, diagnostic-tests/
    # SD_bus_transaction_audit.bin) stays the user build or the default arm.
    DEFS=""; SCRATCH_BIN=""
    case "$f" in
        *"#watch")
            f="${f%"#watch"}"
            DEFS="-D RT_WATCH -D RT_WATCH_PROBE" ;;
        *"#bench")
            f="${f%"#bench"}"
            DEFS="$FORMAT_BENCH_DEFS"
            SCRATCH_BIN="SD_format_card_bench" ;;
        *"#fi")
            f="${f%"#fi"}"
            DEFS="-D NEIGHBOUR_56 -D SD_TEST_CLK_200 -D AUDIT_FIRST_INIT"
            SCRATCH_BIN="SD_bus_transaction_audit_fi" ;;
        *"#fil")
            f="${f%"#fil"}"
            DEFS="-D NEIGHBOUR_56 -D SD_TEST_CLK_200 -D AUDIT_FIRST_INIT -D FI_LATE"
            SCRATCH_BIN="SD_bus_transaction_audit_fil" ;;
        *"#fil48")
            f="${f%"#fil48"}"
            DEFS="-D NEIGHBOUR_56 -D SD_TEST_CLK_200 -D AUDIT_FIRST_INIT -D FI_LATE -D FI_LATE_48"
            SCRATCH_BIN="SD_bus_transaction_audit_fil48" ;;
        *"#ro")
            f="${f%"#ro"}"
            DEFS="-D NEIGHBOUR_56 -D AUDIT_READ_ORDER"
            SCRATCH_BIN="SD_bus_transaction_audit_ro" ;;
        *"#readback")
            f="${f%"#readback"}"
            DEFS="-D NEIGHBOUR_56 -D AUDIT_STRAND_READBACK"
            SCRATCH_BIN="SD_bus_transaction_audit_readback" ;;
        *"#fp")
            f="${f%"#fp"}"
            DEFS="-D NEIGHBOUR_56 -D AUDIT_FORMAT_PROBE $FORMAT_BENCH_DEFS"
            SCRATCH_BIN="SD_bus_transaction_audit_fp" ;;
        *"#hooks")
            f="${f%"#hooks"}"
            DEFS="-D NEIGHBOUR_56 -D AUDIT_HOOKS"
            SCRATCH_BIN="SD_bus_transaction_audit_hooks" ;;
        *"#hs")
            f="${f%"#hs"}"
            DEFS="-D NEIGHBOUR_56 -D AUDIT_HS"
            SCRATCH_BIN="SD_bus_transaction_audit_hs" ;;
        *"#osnone")
            f="${f%"#osnone"}"
            DEFS="-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_NONE"
            SCRATCH_BIN="SD_bus_capture_osnone" ;;
        *"#os01")
            f="${f%"#os01"}"
            DEFS="-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_TENS_0 -D OS_FAIL_UNITS_1"
            SCRATCH_BIN="SD_bus_capture_os01" ;;
        *"#os04")
            f="${f%"#os04"}"
            DEFS="-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_TENS_0 -D OS_FAIL_UNITS_4"
            SCRATCH_BIN="SD_bus_capture_os04" ;;
        *"#os48")
            f="${f%"#os48"}"
            DEFS="-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_TENS_4 -D OS_FAIL_UNITS_8"
            SCRATCH_BIN="SD_bus_capture_os48" ;;
        *"#w34zero")
            f="${f%"#w34zero"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_ZERO"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34zero" ;;
        *"#w34silent")
            f="${f%"#w34silent"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_SILENT"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34silent" ;;
        *"#w34silentb")
            f="${f%"#w34silentb"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_SILENT_B"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34silentb" ;;
        *"#w34refused")
            f="${f%"#w34refused"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_REFUSED"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34refused" ;;
        *"#w34raise")
            f="${f%"#w34raise"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_RAISE"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34raise" ;;
        *"#w34raiseb")
            f="${f%"#w34raiseb"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_34 -D W34_RAISE_B"
            SCRATCH_BIN="SD_RT_crc_validation_tests_w34raiseb" ;;
        *"#wxstop")
            f="${f%"#wxstop"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_EXPIRY -D WX_STALL_STOP"
            SCRATCH_BIN="SD_RT_error_injection_tests_wxstop" ;;
        *"#wxprobe")
            f="${f%"#wxprobe"}"
            DEFS="-D NEIGHBOUR_56 -D WIRE_EXPIRY -D WX_FIRST_PROBE"
            SCRATCH_BIN="SD_RT_error_injection_tests_wxprobe" ;;
        *"#rec")
            f="${f%"#rec"}"
            DEFS="-D BUS_INSTRUMENT"
            SCRATCH_BIN="SD_RT_multihandle_tests_rec" ;;
        *"#recwrong")
            f="${f%"#recwrong"}"
            DEFS="-D BUS_INSTRUMENT -D MH_WRONG_PINS"
            SCRATCH_BIN="SD_RT_multihandle_tests_recwrong" ;;
        *"#recpads")
            f="${f%"#recpads"}"
            DEFS="-D BUS_INSTRUMENT -D MON_LANDED_PADS"
            SCRATCH_BIN="SD_RT_multihandle_tests_recpads" ;;
        *"#recprobe")
            f="${f%"#recprobe"}"
            DEFS="-D BUS_INSTRUMENT -D MH_COG_PROBE"
            SCRATCH_BIN="SD_RT_multihandle_tests_recprobe" ;;
        *"#recone")
            f="${f%"#recone"}"
            DEFS="-D BUS_INSTRUMENT -D BUS_ONESHOT"
            SCRATCH_BIN="RT_apparatus_busmon_recone" ;;
        *"#logwrong")
            f="${f%"#logwrong"}"
            DEFS="-D EXAMPLE_LOG_RX_52"
            SCRATCH_BIN="SD_bus_logger_example_logwrong" ;;
        *"#logdepth")
            f="${f%"#logdepth"}"
            DEFS="-D EXAMPLE_SMALL_DEPTH"
            SCRATCH_BIN="SD_bus_logger_example_logdepth" ;;
        *"#exoff")
            f="${f%"#exoff"}"
            DEFS="-D EXAMPLE_NO_RECORDER"
            SCRATCH_BIN="SD_bus_recorder_example_exoff" ;;
        *"#exext")
            f="${f%"#exext"}"
            DEFS="-D SD_PINS_EXTERNAL"
            SCRATCH_BIN="SD_bus_recorder_example_exext" ;;
        *"#exsmall")
            f="${f%"#exsmall"}"
            DEFS="-D EXAMPLE_SMALL_DEPTH"
            SCRATCH_BIN="SD_bus_recorder_example_exsmall" ;;
    esac
    [[ -f "$f" ]] || continue
    # *** SKIP pnut-ts's OWN PREPROCESSED INTERMEDIATES. ***
    # `pnut-ts -i` writes <name>__pre.spin2 beside the source and normally removes it, but
    # a run that is interrupted or killed leaves it on disk -- check_debug_cap.sh generates
    # one per vehicle it measures. These globs then pick it up as if it were a source, and
    # it does not compile standalone: a stray SD_bus_capture__pre.spin2 reports FAIL
    # from this gate with no source defect anywhere.
    #
    # A gate that invents a failure is worse than one that misses a real one, because the
    # false one costs an investigation. They are gitignored, so `git status` shows nothing
    # and there is no other sign they exist.
    [[ "$f" == *__pre.spin2 ]] && continue
    d="$(dirname "$f")"; b="$(basename "$f")"
    # Report by repo-relative path: two files share a basename (diagnostic-tests/ and src/UTILS/
    # both carry SD_card_identify.spin2), and a basename sent a reader to the healthy one.
    relpath="${f#"$ROOT"/}"
    [[ -n "$DEFS" ]] && relpath+=" ($DEFS)"
    rel() { python3 -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$d"; }
    OUTARG=(); BENCH_DIR=""
    if [[ -n "$SCRATCH_BIN" ]]; then
        BENCH_DIR="$(mktemp -d)" || { echo "FATAL: cannot create a scratch directory for the $SCRATCH_BIN build" >&2; exit 2; }
        trap 'rm -rf "$BENCH_DIR"' EXIT
        OUTARG=(-o "$BENCH_DIR/$SCRATCH_BIN")
    fi
    out="$(cd "$d" && $TMO pnut-ts -d $CACHE $DEFS ${OUTARG[@]+"${OUTARG[@]}"} \
            -I "$(rel "$ROOT/src")/" -I "$(rel "$ROOT/src/UTILS")/" \
            -I "$(rel "$ROOT/src/DEMO")/" -I "$(rel "$ROOT/src/regression-tests")/" \
            "$b" 2>&1)"
    rc=$?
    # ⛔ 127 is NOT a compile failure -- see lib_timeout.sh. Counting it as one is how this
    # gate report every file as FAIL on macOS while reporting all pass on Linux.
    if tmo_refuse_if_uninvokable "$rc" "$out" "pnut-ts"; then exit 2; fi

    # *** A STALE CACHE IS NOT A COMPILE FAILURE, AND IT COSTS TWENTY MINUTES TO SAY SO. ***
    # pnut-ts reports `Invalid object image found for file: <obj>.spin2` when its cached image
    # for a shared object no longer matches. It does NOT rebuild; it fails the target. It has
    # struck twice on SD_RT_format_tests.spin2, which is the tree's singleton DIAMOND -- it
    # declares micro_sd_fat32_fs directly AND through isp_format_utility -- so any edit to a
    # shared object can invalidate it. Both times the sources were fine and a full cache clear
    # (a ~20 minute rebuild of all 105 targets) proved it.
    #
    # So the gate retries THAT ONE TARGET with the cache off rather than reporting a defect
    # that is not there. It is not a silent workaround: the retry is announced, and if the
    # cacheless build ALSO fails the failure is reported normally. The signature is specific
    # enough to be safe -- it names an object image, which no source error does.
    if [[ -n "$CACHE" ]] && grep -q "Invalid object image found" <<<"$out"; then
        printf 'CACHE %s -- stale object image, retrying without the cache\n' "$relpath"
        out="$(cd "$d" && $TMO pnut-ts -d $DEFS ${OUTARG[@]+"${OUTARG[@]}"} \
                -I "$(rel "$ROOT/src")/" -I "$(rel "$ROOT/src/UTILS")/" \
                -I "$(rel "$ROOT/src/DEMO")/" -I "$(rel "$ROOT/src/regression-tests")/" \
                "$b" 2>&1)"
        rc=$?
        if tmo_refuse_if_uninvokable "$rc" "$out" "pnut-ts"; then exit 2; fi
        stale_retries=$((stale_retries+1))
    fi

    if [[ $rc -ne 0 ]] || ! grep -q "Wrote " <<<"$out" \
            || { [[ -n "$BENCH_DIR" ]] && [[ ! -f "$BENCH_DIR/$SCRATCH_BIN" ]]; }; then
        fail=$((fail+1)); failed+="  $relpath"$'\n'
        printf 'FAIL  %s\n' "$relpath"
        grep -E ":[0-9]+:error:" <<<"$out" | head -2 | sed 's/^/        /'
        [[ $rc -ne 0 ]] && grep -qv ":[0-9]+:error:" <<<"$out" && printf '        (exit %d)\n' "$rc"
    elif [[ -z "$DEFS" && "$b" == SD_RT_*_tests.spin2 && -f "$d/${b%.spin2}.bin" ]] \
            && grep -a -q "WRITE GATE NOT BUILT" "$d/${b%.spin2}.bin"; then
        # *** A SUITE'S DEFAULT IMAGE MUST CARRY ITS CARD WRITE GATE. *** A suite that names its own
        # flags with #pragma exportdef cannot see them with #ifdef in the same file, so a gate keyed
        # on SD_INCLUDE_REGISTERS alone is compiled out and the suite writes with no CID read when
        # run through run_test.sh. The image then holds the note "IN-SUITE WRITE GATE NOT BUILT".
        fail=$((fail+1)); failed+="  $relpath (default image has no card write gate)"$'\n'
        printf 'FAIL  %s\n        the default image prints "IN-SUITE WRITE GATE NOT BUILT": the card write gate is compiled out\n' "$relpath"
    else
        pass=$((pass+1))
    fi
    if [[ -n "$BENCH_DIR" ]]; then
        rm -rf "$BENCH_DIR"; BENCH_DIR=""
        trap - EXIT
    fi
done

# The guide says the programs a user runs are compile-checked with flexspin; that check runs here
# so the claim is proved wherever this gate is, and a missing flexspin fails it (no check, no claim).
echo ""
echo "flexspin: the programs a user runs (check_flexspin.sh)"
"$(dirname "$0")/check_flexspin.sh"
fx_rc=$?
if [[ $fx_rc -eq 0 ]]; then
    pass=$((pass+1))
else
    fail=$((fail+1)); failed+="  check_flexspin.sh (exit $fx_rc)"$'\n'
fi

echo ""
echo "TOTAL pass=$pass fail=$fail"
# Reported, never hidden: a cache that goes stale often enough to notice is a fact about the
# toolchain worth seeing accumulate, even when the retry rescues the build.
[[ $stale_retries -gt 0 ]] && echo "      ($stale_retries stale-cache retry/retries -- see the CACHE lines above)"
if [[ $fail -gt 0 ]]; then
    echo ""
    echo "Files that do not compile:"
    printf '%s' "$failed"
    exit 1
fi
