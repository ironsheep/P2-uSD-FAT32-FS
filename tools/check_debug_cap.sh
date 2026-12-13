#!/usr/bin/env bash
# *** RUN ONE INSTANCE AT A TIME. *** Two concurrent runs race over pnut-ts's __pre
# intermediate and silently corrupt each other's record counts. The output looks
# ordinary when this happens, which is what makes it worth a banner rather than a comment.
#
# *** THE ROSTER BELOW IS ENUMERATED BY HAND. *** An arm absent from it is measured by NOTHING,
# and a later edit can push that arm past the cap with no gate to notice. Deriving the list from
# the vehicle's own arm-selection symbols would remove the restatement; until then, add an arm
# here whenever one is added to a vehicle.
# check_debug_cap.sh -- fail the build when a vehicle's DEBUG data exceeds the P2's cap.
#
# WHY THIS EXISTS.  An edit can take diagnostic-tests/SD_bus_capture.spin2 from 14_370 bytes
# of DEBUG data to 17_821, past the 16_384 cap.  Over the cap the debug subsystem is dead
# at load, so the program prints NOTHING -- not even a banner that precedes every other
# statement.  pnut-ts emits no error and no warning.
#
# ⚠ WHAT "16_384" IS, AND WHAT THE REAL ROOM IS. The compiler admits 15_872 bytes of DEBUG data, but the
# debugger's register save buffer starts 10_752 bytes into the same area ($FEA00 against the data at $FC000), and
# it is written on every message: a record above offset $2A00 is overwritten by the interrupted cog's registers.
# So the room for DEBUG RECORD bytes is 10_752, not 16_384 (DOCs/Analysis/DEBUG-PRINT-FREEZE-STUDY-2026-11-03.md,
# F9). This script does not measure that quantity: it subtracts a plain build's size from a -d build's, which also
# holds about 4 KB of debugger and debug bytecode, so its figure runs about 4 KB above the record bytes (a suite
# measured 9_529 by subtraction for 5_343 bytes of data). The 12_000 and 6_000 gates below are in the
# subtraction's terms. The "DEBUG data:" figure of `pnut-ts -d -l` (debug_listing()) is the record-byte count; a
# gate on it against 10_752 is a decision the study leaves open.
#
# That is expensive to diagnose.  Checking that the define reached the compiler, that the
# arms built differently, that the clock and baud were right, and that the file was clean
# and committed all come back fine, and none of those can see this.
# The only symptom is a mute board, which is indistinguishable from dead hardware.
#
# HOW IT WORKS, and it is deliberately dumb: build once without -d, once with -d, and
# subtract.  The difference IS the DEBUG data.  No parsing, no heuristics, nothing that
# can drift away from what the compiler actually did.
#
# ⚠ The cap counts debug() FORMAT STRINGS across the whole program, plus per-statement
# overhead.  It does NOT count DAT strings.  A module compiled with DEBUG_MASK = 0
# contributes nothing -- measured: a bare vehicle and a vehicle including the whole driver
# both measure 2_945 bytes, which is fixed subsystem overhead.
#
# *** THE REGRESSION SUITES HAVE A TIGHTER TARGET: 6_000 BYTES IN THE DEFAULT BUILD. ***
# Every src/regression-tests/SD_RT_* suite shares the same ~4_500 bytes (the fixed subsystem
# overhead plus isp_rt_utilities), so the 12_000 gate left a suite room to grow by hundreds of
# statements before anything said so. A suite's default build must measure at or below
# SUITE_CAP; the same suite built with -D VERBOSE_DIAG (every debug channel on) must stay under
# the 12_000 gate. Above its target a suite FAILS, whatever its headroom to the gate.
#
# HOW A SUITE STAYS UNDER IT, in this order:
#  1. Compile-time channels. A statement written debug[utils.CH_DETAIL](...) is compiled only
#     when its bit is set in the DEBUG_MASK of the object that holds it; a clear channel costs
#     no record and no byte. The two channels (CH_DETAIL supplementary values, CH_TRACE
#     narration) and the default mask live in isp_rt_utilities (RT_DEBUG_MASK); every suite
#     sets DEBUG_MASK = utils.RT_DEBUG_MASK. Default: neither channel (failure detail is a note
#     line, never a channel). No driver call that issues a command may sit in a channel
#     statement's argument list.
#     -D VERBOSE_DIAG compiles all three.
#  2. Text in DAT. The cap counts debug() FORMAT STRINGS; it does not count DAT strings. A line
#     written utils.note(@"text") or utils.noteValues3(@"label %u %x %s", a, b, c) is data at
#     the call site and one shared debug(zstr_(...)) record in isp_rt_utilities, whatever the
#     number of call sites. The same holds for debug(zstr_(@txtName)) with the text in DAT.
#  3. Plain debug() only for the lines a tool parses, banners, totals and failure reasons.
# Never delete a diagnostic to make room: gate it behind a channel or move its text to DAT.
#
# NOTE ON "records": the count below is taken from pnut-ts's preprocessed text, so it counts every
# debug( and debug[N]( statement in the source, including those of a channel the mask clears. It
# is therefore an upper bound on the compiled records, which is the safe direction.
#
# *** --changed JUDGES GROWTH BY THE COMPILER'S OWN DEBUG FIGURES, NOT BY THE SUBTRACTION. ***
# The subtraction (the -d build's size less the plain build's) also moves with ordinary code: one
# noteValues3() call, whose text is in DAT and holds no debug(), moved it by 4 bytes, and a driver
# change whose only debug lines were on a channel its mask clears moved it by 4 more, while the
# compiler's listing reported the same DEBUG data (1_270 bytes, 30 records) for all four builds
# (measured 2026-11-17 on RT_stack_watermark_probe). A zero-growth rule on the subtraction therefore
# fails changes that add no debug text. So --changed compares, against HEAD, the "DEBUG data:" bytes
# and "DEBUG records:" count that `pnut-ts -d -l` writes in its listing: exactly the compiled debug
# data, code layout excluded. The subtraction is still printed and still judges the absolute caps,
# which are defined in its terms.
#
# Usage:
#   ./check_debug_cap.sh                       # every vehicle in the built-in roster
#   ./check_debug_cap.sh <file.spin2> [arm...] # one file, optionally specific -D arms
#   ./check_debug_cap.sh --suites              # every regression suite, default and VERBOSE_DIAG
#   ./check_debug_cap.sh --changed             # every program reached by a file changed against
#                                              # HEAD, measured now and at HEAD; FAILS on growth.
#                                              # HEAD's figures are kept per commit, and a changed
#                                              # file whose debug-relevant lines are HEAD's is not
#                                              # followed to the programs that include it
#   ./check_debug_cap.sh --changed --follow-all  # the same, following every changed file
#   ./check_debug_cap.sh --all                 # every buildable program (slow)
#
# Exit 0 = every arm under its cap.  Exit 1 = at least one arm over (or, with --changed, grown).

set -u
# Capture the tools/ directory BEFORE the cd, or a later source resolves against the repo
# root and silently finds nothing. That mistake leaves $TMO unset under `set -u` and
# scores EVERY arm COMPILE FAILED -- the exact shape lib_timeout.sh exists to stop.
TOOLS_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$(dirname "$0")/.." || exit 1

# *** CLEAN UP THE INTERMEDIATES EVEN WHEN KILLED. ***
# count_records() runs `pnut-ts -i`, which writes <name>__pre.spin2 beside the source, and
# removes it again on the normal path. Interrupt this script -- Ctrl-C, a timeout, a pkill --
# and those files stay on disk. They are gitignored, so nothing shows them, and the next
# check_compiles.sh globs them as sources and reports FAIL for a file that is not one.
#
# A dropped intermediate must not be able to poison a different tool, so clean on every exit
# path rather than only the happy one.
cleanup_pre() { find . -name '*__pre.spin2' -not -path './.git/*' -delete 2>/dev/null || true; }
trap cleanup_pre EXIT
trap 'cleanup_pre; exit 130' INT
trap 'cleanup_pre; exit 143' TERM

# ⛔⛔ 16_384 IS THE DOCUMENTED CAP AND IT IS NOT THE USABLE ONE. On hardware, completion
# tracks headroom exactly:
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
# 13_332 is the highest value MEASURED to work, on one vehicle. It is a known-good point, not a
# proven ceiling: the true limit is un-bisected and could be lower on a different arm. So the
# gate sits BELOW it, about 10%: a build close to the limit fails in ways that do not look like
# the limit, and that wastes more time than the margin costs. Raising this without a hardware
# run that completes is how the last false green happened.
CAP=12000
# The regression suites' default-build target (see the header). Their -D VERBOSE_DIAG build is
# held to CAP above.
SUITE_CAP=6000
SUITE_WARN_MARGIN=300
# ⛔ macOS has no `timeout`(1). Calling it unconditionally made EVERY compile score
# COMPILE_FAIL on macOS, so this gate failed 100% of the time and reported nothing
# about the cap -- a gate that always fails teaches people to ignore it, which is the
# same harm as one that always passes. Use it when present, run bare when not.
# The fallback this script pioneered now lives in lib_timeout.sh, so the next gate that
# needs it inherits it instead of re-deriving it -- which is exactly what two of them
# failed to do. The post-mortem above is kept: it is why the shared file exists.
. "$TOOLS_DIR/lib_timeout.sh" || { echo "FATAL: cannot source lib_timeout.sh -- refusing rather than scoring every target as failed" >&2; exit 2; }
# *** A PASS OF THE --suites RUN, OR OF ONE SUITE, IS RECORDED. ***
# The flip to the bench reuses the record instead of repeating a sweep that takes many minutes
# (baton_pre_flip_hook.sh), and a run sheet is not sealed without one (check_suite_audits.sh --sheet).
# lib_cap_record.sh holds the record's name and key, so all three agree on them. A record is written
# only at a clean source scope (nothing uncommitted or staged in it, before the run and after), since
# the commit that last changed the scope is the key and must fix every byte compiled; a pass at a
# dirty scope says so and records nothing.
. "$TOOLS_DIR/lib_cap_record.sh" || { echo "FATAL: cannot source lib_cap_record.sh" >&2; exit 2; }
. "$TOOLS_DIR/lib_scope.sh" || { echo "FATAL: cannot source lib_scope.sh" >&2; exit 2; }
REC_NAME=""; REC_WHY=""
record_prepare() {                 # record_prepare <record name>: fix the key now, before any compile
    REC_NAME="$1"
    scope_load "$(pwd)" || { REC_WHY="the source scope could not be read"; REC_NAME=""; return; }
    if [ -n "$(cap_scope_dirty "${SOURCE_SCOPE[@]}")" ]; then
        REC_WHY="the source scope (${SOURCE_SCOPE_JOINED}) is not clean"; REC_NAME=""; return
    fi
    REC_SHA=$(cap_scope_sha "${SOURCE_SCOPE[@]}")
    if [ -z "$REC_SHA" ]; then REC_WHY="git gave no commit for the source scope"; REC_NAME=""; return; fi
    cap_key "$TOOLS_DIR" "$REC_SHA"
    if [ -z "$CAP_COMPILER" ]; then REC_WHY="the compiler version is unreadable"; REC_NAME=""; fi
}
record_commit() {                  # record_commit: after a pass, write the record if the scope held still
    [ -n "$REC_NAME" ] || { [ -z "$REC_WHY" ] || echo "Pass not recorded: $REC_WHY."; return; }
    if [ -n "$(cap_scope_dirty "${SOURCE_SCOPE[@]}")" ] || [ "$(cap_scope_sha "${SOURCE_SCOPE[@]}")" != "$REC_SHA" ]; then
        echo "Pass not recorded: the source scope changed during the run."; return
    fi
    cap_record_write "$TOOLS_DIR" "$REC_NAME"
    echo "Pass recorded for $REC_NAME: $CAP_KEY"
}
WARN_MARGIN=1500          # THIN band widened: the ceiling itself is uncertain to ~2_000
# ⛔ THERE ARE TWO CEILINGS AND THIS SCRIPT USED TO SEE ONLY ONE.
# Besides the byte budget, pnut-ts enforces a hard RECORD count -- measured:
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

# pnut_compile <dir> <label> <pnut-ts arguments...>: compiles in <dir>. A failure is never swallowed: the compiler's
# exit status and its last lines go to stderr under <label> (measure()'s stdout is the figure, so stderr is the only
# place a reason can go), and the status is returned. A COMPILE_FAIL with no reason beside it was once reported for
# an arm that compiled when built by hand; the reason is what tells a real failure from the race this script's
# banner warns of.
pnut_compile() {
    local d="$1" label="$2" log rc
    shift 2
    log="$(mktemp "${TMPDIR:-/tmp}/check_debug_cap.XXXXXX")" || return 1
    ( cd "$d" && $TMO pnut-ts "$@" ) >"$log" 2>&1
    rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "  pnut-ts failed (exit $rc) for $label:" >&2
        tail -n 8 "$log" | sed 's/^/    /' >&2
    fi
    rm -f "$log"
    return "$rc"
}

measure() {                        # measure <file> <arm-defines...>
    local f="$1"; shift
    local arm="$*"
    local base n d inc
    base="${f%.spin2}"
    inc="$(rel_inc "$(dirname "$f")")"
    pnut_compile "$(dirname "$f")" "$f [$arm] (plain build)" -q $arm $inc "$(basename "$f")" || { echo "COMPILE_FAIL"; return; }
    n=$(stat -c %s "$base.bin" 2>/dev/null || stat -f %z "$base.bin")
    pnut_compile "$(dirname "$f")" "$f [$arm] (-d build)" -q -d $arm $inc "$(basename "$f")" || { echo "COMPILE_FAIL"; return; }
    d=$(stat -c %s "$base.bin" 2>/dev/null || stat -f %z "$base.bin")
    echo $(( d - n ))
}

measure_listed() {                 # measure_listed <file> -> "<subtraction> <data bytes> <records>", default arm
    # measure() and debug_listing() in two compiles instead of three: the -d build that the
    # subtraction needs is made with -l, so the one build gives the .bin's size and the listing's
    # figures. The listing flag writes a file and changes no byte of the .bin.
    local f="$1"
    local d base inc n dd lst bytes recs
    d="$(dirname "$f")"; base="$(basename "${f%.spin2}")"; inc="$(rel_inc "$d")"
    pnut_compile "$d" "$f [] (plain build)" -q $inc "$(basename "$f")" || { echo "COMPILE_FAIL"; return; }
    n=$(stat -c %s "$d/$base.bin" 2>/dev/null || stat -f %z "$d/$base.bin")
    ( cd "$d" && rm -f "${base}.lst" )
    pnut_compile "$d" "$f [] (-d listing build)" -q -d -l $inc "$(basename "$f")" || { echo "COMPILE_FAIL"; return; }
    dd=$(stat -c %s "$d/$base.bin" 2>/dev/null || stat -f %z "$d/$base.bin")
    lst="$d/${base}.lst"
    [ -f "$lst" ] || { echo "COMPILE_FAIL"; return; }
    bytes=$(grep -m1 -E '^DEBUG data:' "$lst" | sed -E 's/^DEBUG data:[[:space:]]*([0-9_,]+).*/\1/' | tr -d '_,')
    recs=$(grep -m1 -E '^DEBUG records:' "$lst" | sed -E 's/^DEBUG records:[[:space:]]*([0-9_,]+).*/\1/' | tr -d '_,')
    rm -f "$lst"
    echo "$(( dd - n )) ${bytes:-0} ${recs:-0}"
}

debug_relevant() {                 # debug_relevant < source -> the lines that can change a program's compiled DEBUG data
    # A debug statement and its continuation lines, a preprocessor line, an OBJ entry (it can bring
    # in a child's statements), and a line that sets a debug channel or a mask. Leading and trailing
    # blanks are dropped, so moving a line or re-indenting it is no difference.
    awk '
        BEGIN { IGNORECASE = 0 }
        {
            line = $0
            keep = cont
            cont = (line ~ /\.\.\.[ \t\r]*$/) ? 1 : 0
            low = tolower(line)
            if (low ~ /debug/) keep = 1
            if (line ~ /^[ \t]*#/) keep = 1
            if (line ~ /^[ \t]*[A-Za-z_0-9]+(\[[^]]*\])?[ \t]*:[ \t]*"[^"]+"/) keep = 1
            if (line ~ /(^|[^A-Za-z0-9_])CH_[A-Za-z0-9_]+[ \t]*=/) keep = 1
            if (low ~ /mask/) keep = 1
            if (cont) keep = 1
            if (keep) { sub(/^[ \t]+/, "", line); sub(/[ \t\r]+$/, "", line); print line }
        }'
}

debug_listing() {                  # debug_listing <file> <arm-defines...> -> "<data bytes> <records>"
    # The compiler's own figures for the compiled DEBUG data, from the listing `pnut-ts -d -l`
    # writes beside the source: "DEBUG records: N of 255" and "DEBUG data: N of M bytes". They
    # count only what compiled (a channel the mask clears adds nothing) and do not move with code
    # layout. A program with no debug at all has no such lines and reads 0 0.
    local f="$1"; shift
    local d base inc lst bytes recs
    d="$(dirname "$f")"; base="$(basename "${f%.spin2}")"; inc="$(rel_inc "$d")"
    ( cd "$d" && rm -f "${base}.lst" )
    pnut_compile "$d" "$f [$*] (listing build)" -q -d -l $* $inc "$(basename "$f")" || { echo "COMPILE_FAIL"; return; }
    lst="$d/${base}.lst"
    [ -f "$lst" ] || { echo "COMPILE_FAIL"; return; }
    bytes=$(grep -m1 -E '^DEBUG data:' "$lst" | sed -E 's/^DEBUG data:[[:space:]]*([0-9_,]+).*/\1/' | tr -d '_,')
    recs=$(grep -m1 -E '^DEBUG records:' "$lst" | sed -E 's/^DEBUG records:[[:space:]]*([0-9_,]+).*/\1/' | tr -d '_,')
    rm -f "$lst"
    echo "${bytes:-0} ${recs:-0}"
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

is_suite() {                       # is_suite <file> -> 0 for a regression suite
    case "$1" in src/regression-tests/SD_RT_*) return 0;; esac
    return 1
}

cap_for() {                        # cap_for <file> <arm> -> the byte cap that build is held to
    if is_suite "$1"; then
        case "$2" in *VERBOSE_DIAG*) echo "$CAP"; return;; esac
        echo "$SUITE_CAP"; return
    fi
    echo "$CAP"
}

margin_for() {                     # margin_for <file> <arm> -> headroom below which a row is THIN
    if is_suite "$1"; then
        case "$2" in *VERBOSE_DIAG*) echo "$WARN_MARGIN"; return;; esac
        echo "$SUITE_WARN_MARGIN"; return
    fi
    echo "$WARN_MARGIN"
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
        local cap; cap=$(cap_for "$f" "$a")
        local margin; margin=$(margin_for "$f" "$a")
        if [ "$dbg" = "COMPILE_FAIL" ]; then
            printf "   %-34s COMPILE FAILED\n" "$label"; fail=1; broke=1; continue
        fi
        if [ "$dbg" -gt "$cap" ]; then
            if [ "$cap" -eq "$SUITE_CAP" ]; then
                printf "   %-34s %6s  OVER THE SUITE TARGET of %s by %s\n" "$label" "$dbg" "$cap" "$((dbg-cap))"
            else
                printf "   %-34s %6s  OVER THE GATE by %s -- past the limit a build fails silently on the board\n" "$label" "$dbg" "$((dbg-cap))"
            fi
            fail=1
        elif [ $((cap-dbg)) -lt "$margin" ]; then
            printf "   %-34s %6s  ok but THIN -- only %s bytes of headroom to %s\n" "$label" "$dbg" "$((cap-dbg))" "$cap"
            thin=1
        else
            printf "   %-34s %6s  ok (%s free of %s)" "$label" "$dbg" "$((cap-dbg))" "$cap"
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
    # indistinguishable from dead hardware. A hang in SD_card_identify, for example, would
    # have to be checked by hand if nothing covered it. (It measures 3438 of 13332 with
    # 9894 free, so the cap is not the cause -- but only this mode can say so.)
    #
    # This mode is SLOW by construction: three compiles per target, so tens of minutes.
    # It is a periodic gate and a hypothesis-killer, not a per-edit check, which is why it
    # is opt-in rather than the default.
    ROOT="$(pwd)"
    for f in "$ROOT"/diagnostic-tests/*.spin2 \
             "$ROOT"/src/regression-tests/SD_RT_*.spin2 \
             "$ROOT"/src/regression-tests/apparatus/RT_apparatus_*.spin2 \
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
        # this mode cry wolf on its first run, which is exactly the failure handled in
        # check_compiles.sh: a gate reporting a failure in a file that was not a source.
        # Naming convention: isp_* are libraries, micro_sd_fat32_fs* is the driver,
        # everything else is a program.
        case "$(basename "$f")" in
            isp_*|micro_sd_fat32_fs*) continue;;
        esac
        check_file "${f#$ROOT/}" ""
    done
elif [ "${1:-}" = "--suites" ]; then
    # Each suite twice: the default build, held to SUITE_CAP, and the build with every debug
    # channel on, held to the 12_000 gate.
    record_prepare ALL-SUITES
    for f in src/regression-tests/SD_RT_*_tests.spin2; do
        [ -f "$f" ] || continue
        check_file "$f" "" "-D VERBOSE_DIAG"
    done
elif [ "${1:-}" = "--changed" ]; then
    # *** THE PER-CHANGE AUDIT: A FILE THAT CHANGED MUST NOT GROW ANY PROGRAM'S DEBUG DATA. ***
    # Every program that reaches a .spin2 changed against HEAD (staged, unstaged or new) is
    # measured now and at HEAD, default build. FAIL on any growth of the compiler's DEBUG data
    # bytes or compiled records (the listing's figures; see the header), and on a suite above
    # SUITE_CAP / any program above CAP (the subtraction). HEAD is read with `git archive` into
    # a temporary tree that is removed on every exit path: nothing is stashed, checked out or
    # left behind, and the working tree is never touched.
    #
    # REACHABILITY is by the OBJ sections, as compile_one.sh finds it: an entry of the form
    #   name : "file"
    # names a child, a program is a .spin2 that no OBJ entry names, and a program reaches a
    # file when the file is the program or any object below it. A loose match can only add a
    # program to the set. No associative arrays: bash 3.2.
    TMPROOT="$(mktemp -d "${TMPDIR:-/tmp}/debugcap.XXXXXX")" || { echo "cannot make a temp dir" >&2; exit 2; }
    cleanup_all() { rm -rf "$TMPROOT"; cleanup_pre; }
    trap cleanup_all EXIT
    trap 'cleanup_all; exit 130' INT
    trap 'cleanup_all; exit 143' TERM
    CHANGED_LIST="$TMPROOT/changed"
    ALL_LIST="$TMPROOT/all"
    CHILD_DIR="$TMPROOT/children"
    mkdir -p "$CHILD_DIR"
    { git diff --name-only HEAD -- '*.spin2'; git ls-files --others --exclude-standard -- '*.spin2'; } 2>/dev/null \
        | grep -v '__pre\.spin2$' | sort -u > "$CHANGED_LIST"
    git ls-files --cached --others --exclude-standard -- '*.spin2' | grep -v '__pre\.spin2$' | sort -u > "$ALL_LIST"
    if [ ! -s "$CHANGED_LIST" ]; then
        echo "No .spin2 file differs from HEAD. Nothing to measure."
        exit 0
    fi
    # *** A CHANGED FILE WHOSE DEBUG-RELEVANT LINES DID NOT CHANGE IS NOT FOLLOWED TO ITS CONSUMERS. ***
    # A program's compiled DEBUG data is made of its debug statements, selected by the preprocessor
    # and by each object's channel mask. When those lines of a file (debug_relevant()) are the same
    # text at HEAD and now, the edit cannot have grown the DEBUG data of a program that includes it,
    # so measuring every such program would repeat HEAD's figures. The file itself, when it is a
    # program, is still measured. --follow-all turns this off and follows every changed file, and
    # the --suites and roster runs, which judge the absolute caps, never skip anything.
    REACH_LIST="$TMPROOT/reach"
    NEUTRAL_LIST="$TMPROOT/neutral"
    : > "$REACH_LIST"; : > "$NEUTRAL_LIST"
    while IFS= read -r src; do
        if [ "${2:-}" != "--follow-all" ] && [ -f "$src" ] && git cat-file -e "HEAD:$src" 2>/dev/null \
           && [ "$(git show "HEAD:$src" | debug_relevant | cksum)" = "$(debug_relevant < "$src" | cksum)" ]; then
            echo "$src" >> "$NEUTRAL_LIST"
        else
            echo "$src" >> "$REACH_LIST"
        fi
    done < "$CHANGED_LIST"
    # the OBJ children of every source, one file of basenames per source
    OBJ_RE='^[[:space:]]*[A-Za-z_0-9]+(\[[^]]*\])?[[:space:]]*:[[:space:]]*"[^"]+"'
    while IFS= read -r src; do
        [ -f "$src" ] || continue
        b="$(basename "$src" .spin2)"
        grep -oE "$OBJ_RE" "$src" 2>/dev/null | sed -E 's/.*"([^"]+)".*/\1/' | sed -E 's/\.spin2$//' | sort -u > "$CHILD_DIR/$b"
    done < "$ALL_LIST"
    # programs: sources whose basename no other source names
    cat "$CHILD_DIR"/* 2>/dev/null | sort -u > "$TMPROOT/named"
    closure_has_changed() {        # closure_has_changed <program-basename> -> 0 when it reaches a changed file
        local seen=" " todo="$1" cur kid
        while [ -n "$todo" ]; do
            cur="${todo%% *}"
            if [ "$todo" = "$cur" ]; then todo=""; else todo="${todo#* }"; fi
            case "$seen" in *" $cur "*) continue;; esac
            seen="$seen$cur "
            if grep -q -E "(^|/)${cur}\.spin2\$" "$REACH_LIST"; then return 0; fi
            [ -f "$CHILD_DIR/$cur" ] || continue
            for kid in $(cat "$CHILD_DIR/$cur"); do todo="$todo $kid"; done
        done
        return 1
    }
    PROGRAMS="$TMPROOT/programs"
    : > "$PROGRAMS"
    while IFS= read -r src; do
        [ -f "$src" ] || continue
        b="$(basename "$src" .spin2)"
        # a regression suite is always a program, although a diagnostic names some as objects
        case "$b" in
            SD_RT_*_tests) ;;
            *) grep -qx "$b" "$TMPROOT/named" && continue;;
        esac
        # a program must be a place a vehicle lives; skip tools-side fixtures and scratch
        case "$src" in tools/*|*/archive/*) continue;; esac
        if closure_has_changed "$b" || grep -qxF "$src" "$CHANGED_LIST"; then echo "$src" >> "$PROGRAMS"; fi
    done < "$ALL_LIST"
    if [ -s "$NEUTRAL_LIST" ]; then
        echo "Changed, debug-relevant lines identical to HEAD (not followed to the programs that include them):"
        sed 's/^/   /' "$NEUTRAL_LIST"
        echo
    fi
    if [ ! -s "$PROGRAMS" ]; then
        echo "The changed files reach no program. Nothing to measure."
        exit 0
    fi
    # *** HEAD'S FIGURES ARE MEASURED ONCE PER COMMIT, THEN READ BACK. ***
    # What a program measures at HEAD is fixed by the commit, the compiler and this script, so the
    # three figures are kept per program under tools/logs/debugcap_head/<key>/ and a later run at
    # the same HEAD compiles only the working tree. A failed compile is never kept. Directories of
    # other keys are removed, so the cache holds one commit.
    HEAD_SHA=$(git rev-parse HEAD 2>/dev/null)
    HEAD_COMPILER=$(pnut-ts --version 2>&1 | grep -m 1 -o 'PNut-TS: v[0-9.]*' | tr -d ' :' || true)
    HEAD_CACHE=""
    if [ -n "$HEAD_SHA" ] && [ -n "$HEAD_COMPILER" ]; then
        HEAD_CACHE="$TOOLS_DIR/logs/debugcap_head/${HEAD_SHA}-${HEAD_COMPILER}-$(cksum < "$TOOLS_DIR/check_debug_cap.sh" | tr ' ' '-')"
        mkdir -p "$HEAD_CACHE" || HEAD_CACHE=""
        for old in "$TOOLS_DIR/logs/debugcap_head"/*; do
            [ -d "$old" ] && [ "$old" != "$HEAD_CACHE" ] && rm -rf "$old"
        done
    fi
    HEADTREE="$TMPROOT/head"
    mkdir -p "$HEADTREE"
    # A baseline that could not be read must never be taken for "every program is new": both
    # halves of the pipe are checked, and so is the tree they should have produced.
    # The baseline is the source-SHA scope at HEAD, read from its one owner (lib_scope.sh).
    if ! . "$TOOLS_DIR/lib_scope.sh" || ! scope_load "$(pwd)" 2>"$TMPROOT/archive.err"; then
        echo "RESULT: FAIL -- the source-SHA scope could not be read, so no baseline can be taken:" >&2
        sed 's/^/        /' "$TMPROOT/archive.err" >&2
        exit 1
    fi
    git archive HEAD -- "${SOURCE_SCOPE[@]}" 2>"$TMPROOT/archive.err" | tar -x -C "$HEADTREE" 2>>"$TMPROOT/archive.err"
    archive_status=("${PIPESTATUS[@]}")
    if [ "${archive_status[0]}" -ne 0 ] || [ "${archive_status[1]}" -ne 0 ] || [ ! -d "$HEADTREE/src" ]; then
        echo "RESULT: FAIL -- the HEAD baseline could not be read (git archive exit ${archive_status[0]}, tar exit ${archive_status[1]}):" >&2
        sed 's/^/        /' "$TMPROOT/archive.err" >&2
        echo "        Nothing was compared; this is not a statement about DEBUG growth." >&2
        exit 1
    fi
    echo "Changed against HEAD:"; sed 's/^/   /' "$CHANGED_LIST"
    echo
    echo "Statement counts (the last column) count every debug( and debug[N]( statement in the source,"
    echo "including those of a debug channel the mask clears, so they bound the compiled records from above."
    echo "A regression suite is also built with -D VERBOSE_DIAG (every channel on): it must stay at or"
    echo "below ${CAP} bytes. The default build's compiled DEBUG data (the compiler's listing figures,"
    echo "not the subtraction) must not grow against HEAD."
    echo
    printf "%-52s %9s %9s %7s %9s   %s\n" "program" "HEAD" "now" "change" "verbose" "statements HEAD -> now"
    for prog in $(cat "$PROGRAMS"); do
        nowAll=$(measure_listed "$prog")
        nrec=$(count_records "$prog")
        if [ "$nowAll" = "COMPILE_FAIL" ]; then
            printf "%-52s %9s %9s %7s %9s   COMPILE FAILED\n" "$prog" "-" "-" "-" "-"; fail=1; broke=1; continue
        fi
        now="${nowAll%% *}"; nowL="${nowAll#* }"
        was="-"; wrec="-"; wasL="-"; verdict="ok"
        if [ -f "$HEADTREE/$prog" ]; then
            kept=""
            [ -n "$HEAD_CACHE" ] && kept="$HEAD_CACHE/$(printf '%s' "$prog" | tr '/' '%')"
            if [ -n "$kept" ] && [ -s "$kept" ]; then
                read -r was wrec wasData wasRecs < "$kept"
                wasL="$wasData $wasRecs"
            else
                wasAll=$( cd "$HEADTREE" && measure_listed "$prog" )
                wrec=$( cd "$HEADTREE" && count_records "$prog" )
                if [ "$wasAll" = "COMPILE_FAIL" ]; then
                    was="-"; wrec="-"; wasL="-"; verdict="HEAD did not compile (no baseline)"
                else
                    was="${wasAll%% *}"; wasL="${wasAll#* }"
                    [ -n "$kept" ] && printf '%s %s %s\n' "$was" "$wrec" "$wasL" > "$kept"
                fi
            fi
        fi
        delta="new"
        if [ "$was" != "-" ]; then
            delta=$((now - was))
            # Growth is judged by the compiler's DEBUG data and records (see the header), never by
            # the subtraction, which moves with code layout.
            read -r nowData nowRecs <<< "$nowL"
            read -r wasData wasRecs <<< "$wasL"
            [ "$nowData" -gt "$wasData" ] && { verdict="DEBUG data GREW by $((nowData-wasData)) bytes"; fail=1; }
            if [ "$nowRecs" -gt "$wasRecs" ]; then
                verdict="$verdict; $((nowRecs-wasRecs)) more compiled records"; fail=1
            fi
        fi
        cap=$(cap_for "$prog" "")
        if [ "$now" -gt "$cap" ]; then
            verdict="$verdict; OVER ${cap}"; fail=1
        fi
        verbose="-"
        if is_suite "$prog"; then
            verbose=$(measure "$prog" -D VERBOSE_DIAG)
            if [ "$verbose" = "COMPILE_FAIL" ]; then
                verdict="$verdict; VERBOSE_DIAG BUILD FAILED"; fail=1; broke=1; verbose="-"
            elif [ "$verbose" -gt "$CAP" ]; then
                verdict="$verdict; VERBOSE_DIAG OVER ${CAP}"; fail=1
            fi
        fi
        printf "%-52s %9s %9s %7s %9s   %s -> %s   %s\n" "$prog" "$was" "$now" "$delta" "$verbose" "$wrec" "$nrec" "$verdict"
    done
elif [ $# -ge 1 ]; then
    f="$1"; shift
    # rel_inc walks a path up to ".", which an absolute path never reaches.
    case "$f" in
        /*) echo "check_debug_cap.sh: give a repo-relative path, not $f" >&2; exit 2;;
    esac
    # The script has already changed to the repo root, so a path written from tools/
    # (../diagnostic-tests/x.spin2) names nothing here and every arm would read COMPILE FAILED.
    if [ ! -f "$f" ]; then
        echo "check_debug_cap.sh: $f is not a file from the repo root; give a repo-relative path (e.g. diagnostic-tests/x.spin2)" >&2
        exit 2
    fi
    # One suite with no arm named is the whole check of that suite; a named arm is a part of it and records nothing.
    if [ $# -eq 0 ]; then
        case "$f" in src/regression-tests/SD_RT_*_tests.spin2) record_prepare "$(basename "$f")";; esac
    fi
    check_file "$f" "$@"
else
    # roster: the vehicles whose arms have actually bitten us, with every arm they carry
    # CERTIFY_ROUTING and LEGACY_CHUNK are retired arms and are not in this roster. A
    # retired symbol must not be listed here: -D on a symbol nothing tests builds the
    # DEFAULT arm silently, so a retired arm left in a roster measures the plain build
    # twice and reports it as coverage.
    # *** A WRITE ARM ABSENT FROM THIS ROSTER IS COMPILED BY NO GATE. *** That is how
    # G1_EXPECTED_RISES -- a CMD17 READ's known answer, defined outside every ifdef -- could
    # survive being applied to a CMD24 write transaction: no gate would build the arm that
    # exercises it.
    #
    # WRITE_CAPTURE requires a PATTERN_* arm (the header's own exclusion list: "WRITE_CAPTURE with
    # no PATTERN -- there is no write transaction to capture"), so it is paired here rather than
    # listed bare. A bare -D on a symbol whose arm cannot build alone would compile the DEFAULT arm
    # and report it as coverage, which is the failure the comment above this block already warns of.
    #
    # NOTE: THIS ROSTER IS STILL HAND-MAINTAINED AND STILL INCOMPLETE. SD_bus_capture branches on
    # far more symbols (its build flags and its own internal defines) than the 38 distinct -D
    # symbols its 44 entries here name. A hand-maintained scope certifies only the history that built it
    # -- the same defect run_regression.sh's staleness check had to avoid.
    # Deriving it from the source's own #ifdef symbols is the real repair, and it needs the header's
    # mutual-exclusion rules to avoid building combinations the file rejects by design.
    #
    # ARM_AT_INIT_CLOCKS is the argument for that repair: a new arm authored by someone whose scope
    # does not include this file goes stale in the roster the moment it exists. It measures 11_645
    # bytes / 223 records bare and 11_661 / 225 with EXPORT_CAP -- 30 records of headroom -- but only
    # when passed in by hand. A roster that a new arm cannot join without a second person editing a
    # second file will keep going stale exactly this way.
    check_file diagnostic-tests/SD_bus_capture.spin2 \
        "" "-D HARNESS_CONTINUITY" "-D WRONG_BASE" "-D G9_COUNTER" \
        "-D ARM_AT_BURST" "-D PATTERN_LBA" "-D MINIMAL" \
        "-D NEIGHBOUR_56" "-D NEIGHBOUR_56 -D EXPORT_CAP" "-D EXPORT_CAP" "-D CERT_EXPORT" \
        "-D WRITE_CAPTURE -D PATTERN_LBA" \
        "-D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE" \
        "-D EXPORT_CAP -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE" \
        "-D EXPORT_CAP -D WRITE_CAPTURE -D PATTERN_LBA -D ARM_AT_BUSY_RELEASE -D MINIMAL" \
        "-D ARM_AT_INIT_CLOCKS" "-D ARM_AT_INIT_CLOCKS -D EXPORT_CAP" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D ARM_AT_INIT_CLOCKS" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PATTERN_LBA" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_STAMPED" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_STAMPED -D FSPI_HS" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_STAMPED -D FSPI_HS -D HS_ENTRY_P8 -D HS_CAPTURE_M2" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_VBR" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_VBR -D FSPI_HS -D HS_ENTRY_P2 -D SD_DBG_HSPEED" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_VBR -D FSPI_HS -D HS_ENTRY_P0 -D HS_CAPTURE_P0 -D SD_DBG_HSPEED" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_VBR -D FSPI_HS -D HS_ENTRY_P2 -D HS_CAPTURE_P0 -D SD_DBG_HSPEED" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D PROBE_VBR -D FSPI_HS -D HS_ENTRY_P2 -D HS_CAPTURE_P4 -D SD_DBG_HSPEED" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D ARM_AT_BURST" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_2" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_3" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_4" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_5" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_6" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_7" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_8" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D WRITE_CAPTURE -D CAP_TXPAD_9" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D CAP_AFTER_REJECT" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D FSPI_HS -D PATTERN_STUDY -D CAP_AFTER_REJECT -D WRITE_CAPTURE -D ARM_AT_BUSY_RELEASE" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D CAP_AFTER_SWITCHBACK -D PROBE_VBR" \
        "-D NEIGHBOUR_56 -D EXPORT_CAP -D CAP_AFTER_SWITCHBACK -D SB_SKIP_SWITCH -D PROBE_VBR" \
        "-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_NONE" \
        "-D NEIGHBOUR_56 -D OS_READ_ORDER -D OS_FAIL_TENS_4 -D OS_FAIL_UNITS_8"
    # (The PATTERN_STUDY arms are built without SD_DBG_HSPEED: with the driver's high-speed trace they measure
    # 12_069 and 12_157 bytes, over the gate.)
    check_file diagnostic-tests/SD_card_census.spin2 "-D CENSUS_ONESHOT -D SD_DBG_HSPEED -D CMD6SW_ALL"
    # The wire-view probe: it has a no-write dry-run arm that the bench runs first, so a mute
    # dry run would end a visit before any measurement.
    check_file diagnostic-tests/SD_erase_busy_probe.spin2 "" "-D ERASE_DRY_RUN"
    # The tail-write wire probe: one build. A mute build would end the visit before its first case.
    check_file diagnostic-tests/SD_tail_write_probe.spin2 ""
    # The read-only card-status probe: the bench runs it first on a card, so a mute build would
    # look like a dead board.
    check_file diagnostic-tests/SD_card_status_probe.spin2 ""
    # The high-speed align sweep, in the clock arms a sheet runs: a mute build reads as a card that
    # passes no offset.
    check_file diagnostic-tests/SD_hs_align_sweep.spin2 \
        "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED" "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED -D REVERSE" \
        "-D SD_TEST_CLK_300 -D SD_DBG_HSPEED" "-D SD_TEST_CLK_340 -D SD_DBG_HSPEED" \
        "-D SD_TEST_CLK_200 -D SD_DBG_HSPEED" "-D SD_TEST_CLK_250 -D SD_DBG_HSPEED" \
        "-D SD_TEST_CLK_250 -D SD_DBG_HSPEED -D REVERSE" \
        "-D SD_TEST_CLK_200 -D SD_DBG_HSPEED -D KNOWN_PATTERN" "-D SD_TEST_CLK_250 -D SD_DBG_HSPEED -D KNOWN_PATTERN" \
        "-D SD_TEST_CLK_300 -D SD_DBG_HSPEED -D KNOWN_PATTERN" "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED -D KNOWN_PATTERN" \
        "-D SD_TEST_CLK_340 -D SD_DBG_HSPEED -D KNOWN_PATTERN" \
        "-D SD_TEST_CLK_200 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REPLY_PREEDGE" "-D SD_TEST_CLK_250 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REPLY_PREEDGE" \
        "-D SD_TEST_CLK_300 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REPLY_PREEDGE" "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REPLY_PREEDGE" \
        "-D SD_TEST_CLK_340 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REPLY_PREEDGE" \
        "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REVERSE" "-D SD_TEST_CLK_320 -D SD_DBG_HSPEED -D KNOWN_PATTERN -D REINIT"
    # The TX pad sweep's high-speed arm, at every clock the write study runs: a mute build reads as
    # a card that stores nothing.
    check_file diagnostic-tests/SD_tx_phase_shmoo.spin2 \
        "-D SD_TEST_CLK_320" \
        "-D TX_HS -D SD_TEST_CLK_200 -D SD_DBG_HSPEED" "-D TX_HS -D SD_TEST_CLK_250 -D SD_DBG_HSPEED" \
        "-D TX_HS -D SD_TEST_CLK_300 -D SD_DBG_HSPEED" "-D TX_HS -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D SD_TEST_CLK_340 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D SD_TEST_CLK_200 -D SD_DBG_HSPEED" "-D TX_HS -D RECOVERY -D SD_TEST_CLK_250 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D SD_TEST_CLK_300 -D SD_DBG_HSPEED" "-D TX_HS -D RECOVERY -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D SD_TEST_CLK_340 -D SD_DBG_HSPEED" \
        "-D TX_HS -D REPLY_PREEDGE -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D REPLY_PREEDGE -D SD_TEST_CLK_340 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_NO_REJECT -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_FORCED_1 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_FORCED_3 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D RECOVERY -D REC_FORCED_1 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D RECOVERY -D REC_FORCED_3 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_CMD13_AFTER_REJECT -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_RESEND_CMD13 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D RECOVERY -D REC_FORCED_3 -D SD_TEST_CLK_320" \
        "-D RECOVERY -D REC_FORCED_3 -D REC_CMD13_AFTER_REJECT -D REC_RESEND_CMD13 -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_RESEND_GAP -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_STOP_AFTER_TIMEOUT -D SD_TEST_CLK_320 -D SD_DBG_HSPEED" \
        "-D TX_HS -D RECOVERY -D REC_FORCED_3 -D REC_CMD13_AFTER_REJECT -D REC_RESEND_CMD13 -D REC_STOP_AFTER_TIMEOUT -D SD_TEST_CLK_320 -D SD_DBG_HSPEED"
    # The CMD6 switch and switch-back study: the default build and the build with the trailing clocks.
    check_file diagnostic-tests/SD_hs_switchback.spin2 "" "-D SB_TAIL_CLOCKS" "-D SB_NO_READS" "-D SB_TAIL_CLOCKS -D SB_NO_READS"
    # The bus recorder's vehicle, in every arm a run sheet downloads: a mute arm would lose its capture.
    check_file diagnostic-tests/SD_bus_transaction_audit.spin2 \
        "-D NEIGHBOUR_56" "-D NEIGHBOUR_56 -D AUDIT_HOOKS" "-D NEIGHBOUR_56 -D AUDIT_HS" \
        "-D NEIGHBOUR_56 -D AUDIT_FIRST_INIT -D SD_TEST_CLK_200" \
        "-D NEIGHBOUR_56 -D AUDIT_FIRST_INIT -D FI_LATE -D SD_TEST_CLK_200" \
        "-D NEIGHBOUR_56 -D AUDIT_FIRST_INIT -D FI_LATE -D FI_LATE_48 -D SD_TEST_CLK_200" \
        "-D NEIGHBOUR_56 -D AUDIT_READ_ORDER" "-D NEIGHBOUR_56 -D AUDIT_STRAND_READBACK" \
        "-D NEIGHBOUR_56 -D AUDIT_FORMAT_PROBE -D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0 -D FORMAT_PSN_1_0 -D FORMAT_PSN_2_0 -D FORMAT_PSN_3_0 -D FORMAT_PSN_4_0 -D FORMAT_PSN_5_F -D FORMAT_PSN_6_1 -D FORMAT_PSN_7_4"
    # Two programs the run sheets name by file, each built as shipped.
    check_file diagnostic-tests/SD_recorder_window_proof.spin2 ""
    check_file src/UTILS/SD_card_identify.spin2 ""
    # The pad map and the high-speed integrity suite: each has a mutated known-answer arm the dry run
    # builds once, and a mute mutated build would read as a card fault, not a broken instrument.
    check_file diagnostic-tests/SD_pad_map.spin2 "" "-D PADMAP_MUTATE"
    check_file src/regression-tests/SD_RT_hs_integrity_tests.spin2 "" "-D HSI_MUTATE"
    # The suites' recording builds, one arm a window: a mute recording build prints no capture, and
    # the run that was made for the capture is lost.
    check_file src/regression-tests/SD_RT_crc_validation_tests.spin2 \
        "-D NEIGHBOUR_56 -D WIRE_34 -D W34_ZERO" "-D NEIGHBOUR_56 -D WIRE_34 -D W34_SILENT" \
        "-D NEIGHBOUR_56 -D WIRE_34 -D W34_SILENT_B" "-D NEIGHBOUR_56 -D WIRE_34 -D W34_REFUSED" \
        "-D NEIGHBOUR_56 -D WIRE_34 -D W34_RAISE" "-D NEIGHBOUR_56 -D WIRE_34 -D W34_RAISE_B"
    check_file src/regression-tests/SD_RT_error_injection_tests.spin2 \
        "-D NEIGHBOUR_56 -D WIRE_EXPIRY -D WX_STALL_STOP" "-D NEIGHBOUR_56 -D WIRE_EXPIRY -D WX_FIRST_PROBE"
    # The shipped benchmark: the catalog pass runs it on every card, in the standard and the
    # high-speed build, and a user runs READ_ONLY on a card that must not be written. A mute arm
    # would print no figure and look like a card that cannot run.
    check_file src/UTILS/SD_performance_benchmark.spin2 "" "-D HIGH_SPEED" "-D READ_ONLY" "-D READ_ONLY -D HIGH_SPEED"
fi

echo
# *** A COMPILE FAILURE IS NOT A CAP EXCESS, AND SAYING SO SENDS THE READER SOMEWHERE ELSE. ***
# Printing "at least one arm exceeds the DEBUG cap" for both would make a mistyped path -- this
# script cd's to the repo root, so it wants a REPO-RELATIVE path -- report a debug-budget
# problem in a file whose budget was fine. A gate that names the wrong cause costs more than one
# that stays silent, because the reader believes it.
if [ "$broke" -ne 0 ]; then
    echo "RESULT: FAIL -- at least one target DID NOT COMPILE. This is NOT a cap finding."
    echo "        Nothing is known about its DEBUG budget: the measurement needs two builds"
    echo "        and neither happened. Check the path first -- this script runs from the"
    echo "        repo root, so pass a repo-relative path (diagnostic-tests/x.spin2), not"
    echo "        one relative to tools/."
    exit 1
fi
if [ "$fail" -ne 0 ]; then
    echo "RESULT: FAIL -- at least one arm exceeds its DEBUG cap (${CAP} bytes; ${SUITE_CAP} for a"
    echo "        regression suite's default build) or, with --changed, grew against HEAD."
    echo "        Past the ${CAP}-byte gate a build produces NO debug output at all, which on"
    echo "        hardware looks exactly like a dead board. Move a line's text to DAT"
    echo "        (utils.noteValues3(@\"label %u\", ...)) or gate it behind a debug[N] channel"
    echo "        (utils.CH_DETAIL); do not delete diagnostics."
    exit 1
fi
[ "$thin" -ne 0 ] && echo "RESULT: PASS, with thin margins noted above."
[ "$thin" -eq 0 ] && echo "RESULT: PASS -- every arm has headroom."
record_commit
exit 0
