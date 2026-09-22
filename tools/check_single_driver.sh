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
# The .map answers this outright, so the assumption is CHECKABLE and this script checks it
# instead of trusting it. ⛔ IT PARSES THE PNut-TS v1.55.8 FORMAT (2026-09-19). v1.55.8
# rewrote the .map: the MEMORY LAYOUT section now opens with an "Images" table, one row per
# distinct compiled image (Range Size Image Source Instances), so merged copies are ONE row
# whose Instances cell lists every instance path (e.g. "L,M.L") and a fork is TWO rows. The
# OBJECT TREE section (Instance Image Source Overrides) replaced OBJECT HIERARCHY and gives one
# row per declaration. The v1.55.4-v1.55.5 parse (grep for the bare name, OBJECT HIERARCHY)
# matches nothing in the new format, so on v1.55.8 it would have reported 0 copies for every
# target. An unrecognised format is a REFUSAL (exit 2) here, never a count.
#
# ⭐ LIVE SELF-TEST, every run, both directions. Before any target is judged, two throwaway
# fixtures are compiled: a leaf declared twice with identical overrides (must MERGE to 1 image)
# and the same with one declaration overriding a constant its DAT uses (must FORK to 2). If
# the parse cannot see both outcomes, the gate refuses rather than judging the tree.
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
echo "compiler: $(pnut-ts --version 2>&1 | head -1)"

# ---- .map parsing (PNut-TS v1.55.8 format) ------------------------------------------------
# map_images <map> <source-basename>  -> one line per IMAGE compiled from that source:
#                                        "<image#> <instances>"
# map_decls  <map> <source-basename>  -> number of OBJECT TREE rows (declarations) for it
# map_format_ok <map>                 -> true if both sections this gate reads are present
map_format_ok() {
    grep -q '^=== OBJECT TREE ===' "$1" && grep -q '^=== MEMORY LAYOUT ===' "$1" \
        && awk '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0} m && /^  Images/{f=1} END{exit !f}' "$1"
}
map_images() {
    awk -v src="$2" '/^=== MEMORY LAYOUT/{m=1;next} /^=== /{m=0}
        m && /^  Images/{t=1;next} m && /^  VAR blocks/{t=0}
        m && t && $4==src {print $3, $5}' "$1"
}
map_decls() {
    awk -v src="$2" '/^=== OBJECT TREE/{m=1;next} /^=== /{m=0} m && $3==src {n++} END{print n+0}' "$1"
}

# ---- live self-test: the parse must see a MERGE as 1 image and a FORK as 2 -----------------
ST="$(mktemp -d)"; trap 'rm -rf "$ST"' EXIT
cat > "$ST/leafdrv.spin2" <<'EOF'
CON
  X = 1
PUB get() : r
  r := val
DAT
val   LONG X
EOF
printf 'OBJ\n  l : "leafdrv"\nPUB get() : r\n  r := l.get()\n' > "$ST/mid.spin2"
printf 'CON\n  _CLKFREQ = 350_000_000\nOBJ\n  l : "leafdrv"\n  m : "mid"\nPUB go()\n  l.get()\n  m.get()\n' \
    > "$ST/st_merge.spin2"
sed 's/l : "leafdrv"$/l : "leafdrv" | X = 2/' "$ST/st_merge.spin2" > "$ST/st_fork.spin2"
st_ok=1
for want in merge:1 fork:2; do
    t="${want%%:*}"; n="${want#*:}"
    ( cd "$ST" && $TMO pnut-ts -d --map "st_$t.spin2" >/dev/null 2>&1 )
    if [[ ! -f "$ST/st_$t.map" ]] || ! map_format_ok "$ST/st_$t.map"; then
        echo "REFUSING -- self-test '$t': no .map, or not the v1.55.8 format this gate parses."; st_ok=0; continue
    fi
    got="$(map_images "$ST/st_$t.map" leafdrv.spin2 | wc -l | tr -d ' ')"
    dec="$(map_decls "$ST/st_$t.map" leafdrv.spin2)"
    if [[ "$got" == "$n" && "$dec" == "2" ]]; then
        echo "self-test: $t -> 2 declarations, $got image(s)  (expected $n)  ok"
    else
        echo "REFUSING -- self-test '$t': 2 declarations expected $n image(s), parsed $dec decl / $got image(s)."; st_ok=0
    fi
done
if [[ $st_ok -ne 1 ]]; then
    echo "  The parse cannot tell one driver copy from two, so no target is judged."
    exit 2
fi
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

    if ! map_format_ok "$map"; then
        echo "REFUSING -- $b: the .map is not the v1.55.8 format this gate parses."; rm -f "$map"; exit 2
    fi
    # MEMORY LAYOUT "Images" rows only: one row per distinct compiled copy in the binary.
    rows="$(map_images "$map" "$DRIVER.spin2" | wc -l | tr -d ' ')"
    inst="$(map_images "$map" "$DRIVER.spin2" | awk '{print $1 "=" $2}' | tr '\n' ' ')"
    decls="$(map_decls "$map" "$DRIVER.spin2")"
    if [[ "$rows" == "0" || "$decls" == "0" ]]; then
        # Every roster root includes the driver, so finding none is the parse failing, not the
        # tree -- a discovery failure never prints as a count. ⚠ FEWER than two declarations is
        # NOT a failure: the roster counts each #ifdef branch as its own route, so a root such as
        # SD_stack_probe (one suite chosen by -D) is listed yet reaches the driver once per build.
        echo "REFUSING -- $b: parsed $decls declaration(s) and $rows image(s) of $DRIVER,"
        echo "  and every roster root includes it."; rm -f "$map"; exit 2
    fi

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
