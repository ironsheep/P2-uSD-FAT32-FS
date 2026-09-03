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
# ⭐⭐ THE SCOPE IS COMPUTED, NOT CURATED (2026-09-03). Until this date the targets were a
# five-entry array carrying its own expiry notice -- "derived by inspection 2026-08-26;
# re-derive if OBJ blocks change" -- and by the time anyone looked it was wrong in BOTH
# directions. It had missed `SD_stack_probe.spin2`, created three days later and never
# added; and it still listed `SD_RT_mount_tests.spin2`, whose second declaration existed
# only under `-D SD_INCLUDE_STACK_REPORT` and was designed away when `isp_rt_utilities`
# stopped declaring the driver. One miss and one stale entry in eight days, on a gate whose
# whole job is to notice a shape changing.
#
# `find_singleton_diamonds.py` now derives the roster from the tree's own OBJ graph, and
# `run_test.sh` already states the principle for its own map audit: *the thing being
# compiled is the target; there is no list.* Nothing here needs re-deriving by hand again.
#
# It maps only roots with TWO OR MORE routes to the driver, because a root reaching it by
# one route cannot produce two copies however deep that route is. That keeps the cost at
# five compiles rather than ninety-two while covering every shape that can exhibit the
# defect. ⛔ An empty roster is a REFUSAL, not a pass -- a gate that discovers nothing has
# not run.
#
# Usage:  tools/check_single_driver.sh
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
. "$SCRIPT_DIR/lib_timeout.sh" || { echo "FATAL: cannot source lib_timeout.sh -- refusing rather than scoring every target as failed" >&2; exit 2; }
DRIVER="micro_sd_fat32_fs"

# Computed from the tree, every run. See the header for what replaced the old array.
TARGETS=()
while IFS= read -r __t; do
    [[ -n "$__t" ]] && TARGETS+=("${__t}|")
done < <("$SCRIPT_DIR/find_singleton_diamonds.py" 2>/dev/null)

if [[ ${#TARGETS[@]} -eq 0 ]]; then
    echo "REFUSING -- find_singleton_diamonds.py returned no targets."
    echo "  Either the discovery broke or the tree's shape changed fundamentally."
    echo "  An empty roster is NOT a pass: a gate that discovers nothing has not run."
    exit 2
fi
echo "scope: ${#TARGETS[@]} root(s) with two or more routes to $DRIVER (computed from the tree)"
echo ""

fail=0
for entry in "${TARGETS[@]}"; do
    f="${entry%%|*}"; flags="${entry#*|}"
    [[ -f "$ROOT/$f" ]] || { echo "SKIP  $f (not found)"; continue; }
    d="$ROOT/$(dirname "$f")"; b="$(basename "$f")"
    rel() { python3 -c "import os;print(os.path.relpath('$1','$d'))"; }
    ( cd "$d" && $TMO pnut-ts -d --map $flags \
        -I "$(rel "$ROOT/src")/" -I "$(rel "$ROOT/src/UTILS")/" \
        -I "$(rel "$ROOT/src/DEMO")/" -I "$(rel "$ROOT/src/regression-tests")/" \
        "$b" >/dev/null 2>&1 )
    map="$d/${b%.spin2}.map"
    if [[ ! -f "$map" ]]; then
        # ⛔ DISTINGUISH "the compiler was never reached" FROM "this root is broken".
        # On 2026-09-03 this branch reported all five roots as unbuildable and blocked a
        # regression sweep, when the real cause was `timeout`(1) missing on macOS and the
        # tree was verifiably clean. A gate must not describe its own inability to run as a
        # property of what it was inspecting.
        probe="$( ( cd "$d" && $TMO pnut-ts -d --map $flags "$b" ) 2>&1 )"
        prc=$?
        if tmo_refuse_if_uninvokable "$prc" "$probe" "pnut-ts"; then exit 2; fi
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
