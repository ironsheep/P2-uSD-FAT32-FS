#!/bin/bash
# check_compiles.sh -- compile EVERY buildable target in the tree.
#
# WHY THIS EXISTS. run_test.sh builds one file at a time, on request, so a file
# nobody asks for can stop compiling and nothing reports it. Found on the first
# run: diagnostic-tests/SD_diag_cmd13_capture.spin2 had referenced
# sd.CW_CMD23_SUPPORTED since v1.8.0 moved that constant to cardCapabilities()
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

pass=0; fail=0; failed=""
# COVERAGE NOTE, 2026-08-27 (task #124's Tier 2 audit). This glob used to stop at
# EXAMPLES, so the six SHIPPING top-level programs in src/UTILS -- SD_card_identify,
# SD_card_characterize, SD_performance_benchmark, SD_format_card, SD_FAT32_audit,
# SD_FAT32_fsck -- and SD_demo_shell were compiled by NOTHING. A tree-wide rename
# pass renamed signatures inside all seven and the matrix still reported green,
# which is the exact hole the header above says this script exists to close.
# Every file in src/UTILS and src/DEMO compiles standalone, so both directories are
# globbed whole rather than by a top-level-program list that would drift.
for f in "$ROOT"/diagnostic-tests/*.spin2 \
         "$ROOT"/src/regression-tests/SD_RT_*.spin2 \
         "$ROOT"/src/EXAMPLES/*.spin2 \
         "$ROOT"/src/UTILS/*.spin2 \
         "$ROOT"/src/DEMO/*.spin2; do
    [[ -f "$f" ]] || continue
    # *** SKIP pnut-ts's OWN PREPROCESSED INTERMEDIATES. ***
    # `pnut-ts -i` writes <name>__pre.spin2 beside the source and normally removes it, but
    # a run that is interrupted or killed leaves it on disk -- check_debug_cap.sh generates
    # one per vehicle it measures. These globs then pick it up as if it were a source, and
    # it does not compile standalone: on 2026-08-30 a stray SD_bus_capture__pre.spin2
    # reported FAIL from this gate with no source defect anywhere.
    #
    # A gate that invents a failure is worse than one that misses a real one, because the
    # false one costs an investigation. They are gitignored, so `git status` shows nothing
    # and there is no other sign they exist.
    [[ "$f" == *__pre.spin2 ]] && continue
    d="$(dirname "$f")"; b="$(basename "$f")"
    rel() { python3 -c "import os;print(os.path.relpath('$1','$d'))"; }
    out="$(cd "$d" && $TMO pnut-ts -d $CACHE \
            -I "$(rel "$ROOT/src")/" -I "$(rel "$ROOT/src/UTILS")/" \
            -I "$(rel "$ROOT/src/DEMO")/" -I "$(rel "$ROOT/src/regression-tests")/" \
            "$b" 2>&1)"
    rc=$?
    # ⛔ 127 is NOT a compile failure -- see lib_timeout.sh. Counting it as one is how this
    # gate reported 105 FAIL at the bench while reporting 105 pass in the container.
    if tmo_refuse_if_uninvokable "$rc" "$out" "pnut-ts"; then exit 2; fi
    if [[ $rc -ne 0 ]] || ! grep -q "Wrote " <<<"$out"; then
        fail=$((fail+1)); failed+="  $b"$'\n'
        printf 'FAIL  %s\n' "$b"
        grep -E ":[0-9]+:error:" <<<"$out" | head -2 | sed 's/^/        /'
        [[ $rc -ne 0 ]] && grep -qv ":[0-9]+:error:" <<<"$out" && printf '        (exit %d)\n' "$rc"
    else
        pass=$((pass+1))
    fi
done

echo ""
echo "TOTAL pass=$pass fail=$fail"
if [[ $fail -gt 0 ]]; then
    echo ""
    echo "Files that do not compile:"
    printf '%s' "$failed"
    exit 1
fi
