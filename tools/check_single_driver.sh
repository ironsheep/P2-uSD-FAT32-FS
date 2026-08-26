#!/bin/bash
# check_single_driver.sh -- prove the binary contains exactly ONE driver.
#
# WHY THIS EXISTS. micro_sd_fat32_fs is a DAT singleton: one mailbox, one lock,
# one worker cog, one set of SPI pins. Several top-level files declare it TWICE --
# directly, and again inside a utility object that declares it too. That shape only
# works because the compiler MERGES byte-identical objects back into one copy.
#
# *** THAT MERGE IS A COMPILER BEHAVIOUR, NOT A LANGUAGE GUARANTEE, AND WHEN IT
# *** FAILS THE RESULT IS FATAL: two driver instances in one binary, two mailboxes,
# *** two locks, two worker cogs -- and only one of them can own the pins.
#
# It is not hypothetical. The sibling dual-uSD driver project tripped over exactly
# this when a pnut-ts cache bug left one copy stale so the two no longer matched;
# fixed in v1.55.4. The cache bug was the trigger. THE SHAPE IS THE DEFECT, and any
# future cause of a mismatch produces the same fatal binary.
#
# pnut-ts v1.55.4's .map gained an Instance column that answers this outright: merged
# copies collapse to one MEMORY LAYOUT row whose Instance cell reads NAME+N. So the
# assumption is now CHECKABLE, and this script checks it instead of trusting it.
#
# Usage:  tools/check_single_driver.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DRIVER="micro_sd_fat32_fs"

# Every top-level file that reaches the driver by two paths, plus the flag build
# that adds one. Derived by inspection 2026-08-26; re-derive if OBJ blocks change.
TARGETS=(
    "src/regression-tests/SD_RT_format_tests.spin2|"
    "diagnostic-tests/SD_diag_fsck_window_test.spin2|"
    "diagnostic-tests/SD_fsck_pass4_verify.spin2|"
    "src/DEMO/SD_demo_shell.spin2|"
    "src/regression-tests/SD_RT_mount_tests.spin2|-D SD_INCLUDE_STACK_REPORT"
)

fail=0
for entry in "${TARGETS[@]}"; do
    f="${entry%%|*}"; flags="${entry#*|}"
    [[ -f "$ROOT/$f" ]] || { echo "SKIP  $f (not found)"; continue; }
    d="$ROOT/$(dirname "$f")"; b="$(basename "$f")"
    rel() { python3 -c "import os;print(os.path.relpath('$1','$d'))"; }
    ( cd "$d" && timeout 300 pnut-ts -d --map $flags \
        -I "$(rel "$ROOT/src")/" -I "$(rel "$ROOT/src/UTILS")/" \
        -I "$(rel "$ROOT/src/DEMO")/" -I "$(rel "$ROOT/src/regression-tests")/" \
        "$b" >/dev/null 2>&1 )
    map="$d/${b%.spin2}.map"
    if [[ ! -f "$map" ]]; then
        echo "FAIL  $b ${flags} -- no .map produced (build failed?)"; fail=1; continue
    fi

    # MEMORY LAYOUT rows only: one row per distinct copy in the binary.
    rows="$(awk '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0} m' "$map" \
            | grep -cE "[[:space:]]${DRIVER}[[:space:]]")"
    inst="$(awk '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0} m' "$map" \
            | grep -E "[[:space:]]${DRIVER}[[:space:]]" | awk '{print $5}' | tr '\n' ' ')"
    decls="$(awk '/^=== OBJECT HIERARCHY/{h=1;next} /^=== /{h=0} h' "$map" \
            | grep -cE ": ${DRIVER}[[:space:]]")"

    if [[ "$rows" == "1" ]]; then
        printf 'ok    %-42s %d declaration(s) -> 1 copy  [%s]\n' "$b" "$decls" "${inst% }"
    else
        printf 'FAIL  %-42s %d declaration(s) -> %s COPIES  [%s]\n' "$b" "$decls" "$rows" "${inst% }"
        echo "        *** TWO DRIVERS IN ONE BINARY. Two mailboxes, two locks, two worker"
        echo "        *** cogs, one set of pins. DO NOT RUN THIS BINARY ON HARDWARE."
        fail=1
    fi
    rm -f "$map"
done

echo ""
if [[ $fail -eq 0 ]]; then
    echo "PASS -- every exposed target links exactly one $DRIVER."
    echo "NOTE: this proves the merge HAPPENED, not that it is guaranteed."
    echo "      The double-declaration shape is still the underlying defect."
else
    echo "FAIL -- see above."
    exit 1
fi
