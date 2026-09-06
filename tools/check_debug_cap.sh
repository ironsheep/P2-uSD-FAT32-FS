#!/usr/bin/env bash
# *** RUN ONE INSTANCE AT A TIME. *** Two concurrent runs race over pnut-ts's __pre
# intermediate and silently corrupt each other's record counts. Reported 2026-08-28 by the
# agent that built the export arm, after it cost that agent a whole sweep. The output looks
# ordinary when this happens, which is what makes it worth a banner rather than a comment.
#
# *** THE ROSTER BELOW IS ENUMERATED, AND THAT IS A KNOWN DEFECT. *** Three separate agents
# reported an arm missing from it -- P62_PROBE, then EXPORT_CAP and CERT_EXPORT -- each having
# to measure by hand instead. Every one of them was correct and none could fix it, because
# tools/ was outside their scope. An arm absent from this roster is measured by NOTHING, and a
# later edit can push it past the cap with no gate to notice. The repair is to DERIVE the arm
# list from the vehicle's own arm-selection symbols rather than restate it here; punch-listed.
# check_debug_cap.sh -- fail the build when a vehicle's DEBUG data exceeds the P2's cap.
#
# WHY THIS EXISTS.  On 2026-08-27 commit 42b0caa took diagnostic-tests/SD_bus_capture.spin2
# from 14_370 bytes of DEBUG data to 17_821, past the 16_384 cap.  Over the cap the debug
# subsystem is dead at load, so the program prints NOTHING -- not even a banner that
# precedes every other statement.  pnut-ts emits no error and no warning.
#
# The bench lost an evening to it.  It excluded, correctly and mechanically, that the
# define reached the compiler, that the arms built differently, that the clock and baud
# were right, and that the file was clean and committed.  None of those can see this.
# The only symptom is a mute board, which is indistinguishable from dead hardware.
#
# HOW IT WORKS, and it is deliberately dumb: build once without -d, once with -d, and
# subtract.  The difference IS the DEBUG data.  No parsing, no heuristics, nothing that
# can drift away from what the compiler actually did.
#
# ⚠ The cap counts debug() FORMAT STRINGS across the whole program, plus per-statement
# overhead.  It does NOT count DAT strings.  A module compiled with DEBUG_MASK = 0
# contributes nothing -- verified 2026-08-27: a bare vehicle and a vehicle including the
# whole driver both measure 2_945 bytes, which is fixed subsystem overhead.
#
# Usage:
#   ./check_debug_cap.sh                       # every vehicle in the built-in roster
#   ./check_debug_cap.sh <file.spin2> [arm...] # one file, optionally specific -D arms
#
# Exit 0 = every arm under the cap.  Exit 1 = at least one arm over.

set -u
# Capture the tools/ directory BEFORE the cd, or a later source resolves against the repo
# root and silently finds nothing. That mistake, made here on 2026-09-03, left $TMO unset
# under `set -u` and scored EVERY arm COMPILE FAILED -- the exact shape lib_timeout.sh
# exists to stop, reproduced while wiring lib_timeout.sh in.
TOOLS_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$(dirname "$0")/.." || exit 1

# *** CLEAN UP THE INTERMEDIATES EVEN WHEN KILLED. ***
# count_records() runs `pnut-ts -i`, which writes <name>__pre.spin2 beside the source, and
# removes it again on the normal path. Interrupt this script -- Ctrl-C, a timeout, a pkill --
# and those files stay on disk. They are gitignored, so nothing shows them, and the next
# check_compiles.sh globs them as sources and reports FAIL for a file that is not one.
# That happened on 2026-08-30 and cost a false failure in an unrelated gate.
#
# A dropped intermediate must not be able to poison a different tool, so clean on every exit
# path rather than only the happy one.
cleanup_pre() { find . -name '*__pre.spin2' -not -path './.git/*' -delete 2>/dev/null || true; }
trap cleanup_pre EXIT INT TERM

# ⛔⛔ 16_384 IS THE DOCUMENTED CAP AND IT IS NOT THE USABLE ONE. Measured on hardware
# 2026-08-28, a perfect dose-response by headroom:
#
#     -D MINIMAL          13_332   3_052 free   ✅ COMPLETED, END_SESSION, 14 s
#     (plain)             15_347   1_037 free   ⛔ died mid-report, no END_SESSION
#     (retired 16-pin)    15_737     647 free   ⛔ died EARLIER
#     -D PATTERN_LBA      15_936     448 free   ⛔ failed
#
# Less headroom, earlier death, monotonically. So the usable ceiling sits somewhere in
# (13_332, 15_347] and a gate set at 16_384 PASSES BUILDS THAT CANNOT RUN -- which is the
# exact failure this script exists to prevent, in the opposite direction.
#
# Set to the highest value MEASURED to work. ⚠ That is a known-good point, not a proven
# ceiling: the true limit is un-bisected and could be lower on a different arm. Raising this
# without a hardware run that completes is how the last false green happened.
CAP=13332
# ⛔ macOS has no `timeout`(1). Calling it unconditionally made EVERY compile score
# COMPILE_FAIL on the bench, so this gate failed 100% of the time and reported nothing
# about the cap -- a gate that always fails teaches people to ignore it, which is the
# same harm as one that always passes. Use it when present, run bare when not.
# The fallback this script pioneered now lives in lib_timeout.sh, so the next gate that
# needs it inherits it instead of re-deriving it -- which is exactly what two of them
# failed to do. The post-mortem above is kept: it is why the shared file exists.
. "$TOOLS_DIR/lib_timeout.sh" || { echo "FATAL: cannot source lib_timeout.sh -- refusing rather than scoring every target as failed" >&2; exit 2; }
WARN_MARGIN=1500          # THIN band widened: the ceiling itself is uncertain to ~2_000
# ⛔ THERE ARE TWO CEILINGS AND THIS SCRIPT USED TO SEE ONLY ONE.
# Besides the byte budget, pnut-ts enforces a hard RECORD count -- measured 2026-08-28:
# 255 debug statements compile, 256 fails with "DEBUG data is too long: too many records:
# max 255". That one fails LOUDLY at build time, so it cannot produce a mute board, but a
# build sitting at 250 records is one edit from being unbuildable and nothing said so.
# ⭐ Note the two are reduced by DIFFERENT means: moving prose to DAT via zstr_() cuts
# BYTES while leaving the record count untouched. Only merging statements -- e.g. formatting
# several values into one line with isp_mem_strings and emitting it once -- cuts RECORDS.
REC_CAP=255
REC_WARN=40
# pnut-ts needs RELATIVE include paths, and we compile from the vehicle's own
# directory, so the prefix has to be computed per file rather than fixed.
rel_inc() {                        # rel_inc <dir-of-vehicle>
    local d="$1" up=""
    while [ "$d" != "." ] && [ -n "$d" ]; do up="../$up"; d="$(dirname "$d")"; done
    echo "-I ${up}src -I ${up}src/UTILS -I ${up}src/DEMO -I ${up}src/regression-tests"
}
fail=0; thin=0; broke=0

measure() {                        # measure <file> <arm-defines...>
    local f="$1"; shift
    local arm="$*"
    local base n d inc
    base="${f%.spin2}"
    inc="$(rel_inc "$(dirname "$f")")"
    ( cd "$(dirname "$f")" && $TMO pnut-ts -q $arm $inc "$(basename "$f")" ) >/dev/null 2>&1 || { echo "COMPILE_FAIL"; return; }
    n=$(stat -c %s "$base.bin" 2>/dev/null || stat -f %z "$base.bin")
    ( cd "$(dirname "$f")" && $TMO pnut-ts -q -d $arm $inc "$(basename "$f")" ) >/dev/null 2>&1 || { echo "COMPILE_FAIL"; return; }
    d=$(stat -c %s "$base.bin" 2>/dev/null || stat -f %z "$base.bin")
    echo $(( d - n ))
}

count_records() {                  # count_records <file> <arm-defines...>
    # Count what ACTUALLY COMPILES, from pnut-ts's own preprocessed output -- not a grep of
    # the source, which would count statements the #ifdefs remove.
    local f="$1"; shift
    local d inc base pre n
    d="$(dirname "$f")"; base="$(basename "${f%.spin2}")"; inc="$(rel_inc "$d")"
    ( cd "$d" && rm -f "${base}__pre.spin2" && $TMO pnut-ts -q -i -d $* $inc "$(basename "$f")" ) >/dev/null 2>&1
    pre="$d/${base}__pre.spin2"
    [ -f "$pre" ] || { echo 0; return; }
    n=$(grep -c -E '^[[:space:]]*(debug|DEBUG\[)' "$pre")
    rm -f "$pre"
    echo "$n"
}

check_file() {                     # check_file <file> [arms...]
    local f="$1"; shift
    local arms=("$@")
    [ ${#arms[@]} -eq 0 ] && arms=("")
    echo "== $f"
    for a in "${arms[@]}"; do
        local label="${a:-(no define)}"
        local dbg; dbg=$(measure "$f" $a)
        local recs; recs=$(count_records "$f" $a)
        if [ "$dbg" = "COMPILE_FAIL" ]; then
            printf "   %-34s COMPILE FAILED\n" "$label"; fail=1; broke=1; continue
        fi
        if [ "$dbg" -gt "$CAP" ]; then
            printf "   %-34s %6s  OVER CAP by %s -- THIS BUILD WILL PRINT NOTHING\n" "$label" "$dbg" "$((dbg-CAP))"
            fail=1
        elif [ $((CAP-dbg)) -lt "$WARN_MARGIN" ]; then
            printf "   %-34s %6s  ok but THIN -- only %s bytes of headroom\n" "$label" "$dbg" "$((CAP-dbg))"
            thin=1
        else
            printf "   %-34s %6s  ok (%s free)" "$label" "$dbg" "$((CAP-dbg))"
        fi
        # second ceiling, reported on the same row
        if [ "${recs:-0}" -gt "$REC_CAP" ]; then
            printf "   | records %s OVER 255\n" "$recs"; fail=1
        elif [ $((REC_CAP-${recs:-0})) -lt "$REC_WARN" ]; then
            printf "   | records %s -- only %s from the 255 limit\n" "$recs" "$((REC_CAP-recs))"; thin=1
        else
            printf "   | records %s (%s free)\n" "${recs:-?}" "$((REC_CAP-${recs:-0}))"
        fi
    done
}

if [ "${1:-}" = "--all" ]; then
    # *** EVERY BUILDABLE TARGET, NOT A ROSTER. ***
    # The roster below holds ONE vehicle. Every regression suite, every utility and every
    # other diagnostic is measured by NOTHING -- about 1 target in 101 -- and the failure
    # this gate exists to catch is a board that produces no output at all, which is
    # indistinguishable from dead hardware. On 2026-08-30 a hang in SD_card_identify had
    # to be checked by hand because nothing covered it. (It came back 3438 of 13332 with
    # 9894 free, so the cap was not the cause -- but nothing in the tree could say so.)
    #
    # This mode is SLOW by construction: three compiles per target, so tens of minutes.
    # It is a periodic gate and a hypothesis-killer, not a per-edit check, which is why it
    # is opt-in rather than the default.
    ROOT="$(pwd)"
    for f in "$ROOT"/diagnostic-tests/*.spin2 \
             "$ROOT"/src/regression-tests/SD_RT_*.spin2 \
             "$ROOT"/src/EXAMPLES/*.spin2 \
             "$ROOT"/src/UTILS/*.spin2 \
             "$ROOT"/src/DEMO/*.spin2; do
        [ -f "$f" ] || continue
        case "$f" in *__pre.spin2) continue;; esac
        # *** SKIP LIBRARY OBJECTS. A BARE OBJECT'S COUNTS ARE NOT A PROGRAM'S. ***
        # The cap applies to a whole PROGRAM. Compiling an object standalone measures a
        # thing nobody ever runs, and it over-reports: micro_sd_fat32_fs_v161.spin2 alone
        # scores 343 records against a 255 cap, which is not a defect in any vehicle -- it
        # is the whole driver with no consumer around it. Reporting that as FAIL would make
        # this mode cry wolf on its first run, which is exactly the failure fixed in
        # check_compiles.sh on the same day: a gate reporting a failure in a file that was
        # not a source. Naming per CLAUDE.md > Conventions > Naming -- isp_* are libraries,
        # micro_sd_fat32_fs* is the driver, everything else is a program.
        case "$(basename "$f")" in
            isp_*|micro_sd_fat32_fs*) continue;;
        esac
        check_file "${f#$ROOT/}" ""
    done
elif [ $# -ge 1 ]; then
    f="$1"; shift
    check_file "$f" "$@"
else
    # roster: the vehicles whose arms have actually bitten us, with every arm they carry
    # CERTIFY_ROUTING and LEGACY_CHUNK left this roster on 2026-08-28 with the arms
    # themselves (sprint plan section 11, rulings 1 and 2). They are not merely unused
    # here: -D on a symbol nothing tests builds the DEFAULT arm silently, so a retired
    # arm left in a roster measures the plain build twice and reports it as coverage.
    # *** THE WRITE ARM WAS ABSENT FROM THIS ROSTER AND HAD THEREFORE NEVER BEEN COMPILED BY ANY
    # GATE. *** That is how G1_EXPECTED_RISES -- a CMD17 READ's known answer, defined outside every
    # ifdef -- survived being applied to a CMD24 write transaction: no gate ever built the arm that
    # would have exercised it.
    #
    # WRITE_CAPTURE requires a PATTERN_* arm (the header's own exclusion list: "WRITE_CAPTURE with
    # no PATTERN -- there is no write transaction to capture"), so it is paired here rather than
    # listed bare. A bare -D on a symbol whose arm cannot build alone would compile the DEFAULT arm
    # and report it as coverage, which is the failure the comment above this block already warns of.
    #
    # NOTE: THIS ROSTER IS STILL HAND-MAINTAINED AND STILL INCOMPLETE. The source branches on 34
    # symbols; this covers thirteen. A hand-maintained scope certifies only the history that built it
    # -- the same defect fixed in run_regression.sh's staleness check on 2026-08-30, unfixed here.
    # Deriving it from the source's own #ifdef symbols is the real repair, and it needs the header's
    # mutual-exclusion rules to avoid building combinations the file rejects by design.
    #
    # ARM_AT_INIT_CLOCKS added 2026-09-05, and its arrival is the argument for that repair: the arm
    # was authored, measured and shipped by an agent whose scope did not include this file, so the
    # roster went stale in the same session the arm was born. It measured 11_645 bytes / 223 records
    # bare and 11_661 / 225 with EXPORT_CAP -- 30 records of headroom -- but only because it was
    # passed in by hand. A roster that a new arm cannot join without a second person editing a second
    # file will keep going stale exactly this way.
    check_file diagnostic-tests/SD_bus_capture.spin2 \
        "" "-D HARNESS_CONTINUITY" "-D WRONG_BASE" "-D G9_COUNTER" \
        "-D ARM_AT_BURST" "-D PATTERN_LBA" "-D MINIMAL" \
        "-D P62_PROBE" "-D EXPORT_CAP" "-D CERT_EXPORT" \
        "-D WRITE_CAPTURE -D PATTERN_LBA" \
        "-D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE" \
        "-D EXPORT_CAP -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE" \
        "-D EXPORT_CAP -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D MINIMAL" \
        "-D ARM_AT_INIT_CLOCKS" "-D ARM_AT_INIT_CLOCKS -D EXPORT_CAP"
fi

echo
# *** A COMPILE FAILURE IS NOT A CAP EXCESS, AND SAYING SO SENDS THE READER SOMEWHERE ELSE. ***
# Both used to print "at least one arm exceeds the DEBUG cap", so a mistyped path -- this
# script cd's to the repo root, so it wants a REPO-RELATIVE path -- reported a debug-budget
# problem in a file whose budget was fine. Found 2026-08-31 by walking into it. A gate that
# names the wrong cause costs more than one that stays silent, because the reader believes it.
if [ "$broke" -ne 0 ]; then
    echo "RESULT: FAIL -- at least one target DID NOT COMPILE. This is NOT a cap finding."
    echo "        Nothing is known about its DEBUG budget: the measurement needs two builds"
    echo "        and neither happened. Check the path first -- this script runs from the"
    echo "        repo root, so pass a repo-relative path (diagnostic-tests/x.spin2), not"
    echo "        one relative to tools/."
    exit 1
fi
if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL -- at least one arm exceeds the ${CAP}-byte DEBUG cap."
    echo "        Such a build produces NO debug output at all, which on hardware"
    echo "        looks exactly like a dead board. Gate debug call sites behind the"
    echo "        arm that needs them; do not delete diagnostics."
    exit 1
fi
[ "$thin" -ne 0 ] && echo "RESULT: PASS, with thin margins noted above."
[ "$thin" -eq 0 ] && echo "RESULT: PASS -- every arm has headroom."
exit 0
