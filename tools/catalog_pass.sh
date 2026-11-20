#!/bin/bash
#
# catalog_pass.sh -- one card's seating of the v1.8.0 catalog pass (DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md)
#
# Usage (from tools/, or by path; it finds its own tree):
#   ./catalog_pass.sh [options] <PSN>        run steps 1-7 on the card in the Edge module socket
#   ./catalog_pass.sh --dry-run [options] <PSN>   print the plan for that card; run nothing
#   ./catalog_pass.sh --census-only [options] <PSN>   step 1's identity confirmation, then the census only; no writes
#   ./catalog_pass.sh --list-binaries        print the tools-relative path of every binary the visit builds
#   ./catalog_pass.sh --write-md5-table [FILE]   (container) build every binary and write the expected-md5 table
#
#   <PSN> is the card's product serial number, with or without '$', '_' or 0x: $0000_0F14, 00000F14, f14.
#
# Options
#   --dry-run            plan only
#   --census-only        run step 1 (the cold identify and its identity confirmation, with every refusal a full run
#                        makes) and step 4 (the census), and nothing else: no format, no suite, no writing step,
#                        and no recovery reformat after a census timeout. Nothing is written to the card. The other
#                        steps are recorded as skipped in steps.tsv. With --dry-run, prints that plan
#   --allow-unlisted     run a PSN that catalog_expect.json does not hold (refused by default: the standing
#                        format grant covers the catalog's cards, not an unknown one)
#   --confirm-conditional  run the whole pass on a conditional card (the MAX Endurance, plan section 3);
#                        without it that card gets step 1 only
#   --allow-dirty        build from a tree whose source scope has uncommitted changes (recorded as a CANARY)
#   --md5-table FILE     the expected-md5 table (default tools/catalog_md5_expected.md)
#
# THE STEPS (plan section 4) and what each reads from the card
#   1   cold identify            read-only. The runner aborts here, before anything writes, if the CID's PSN is not
#                                the PSN it was given, or if the PSN is on the never-format list
#   2   format                   SD_format_card
#   3a-e crc_validation register multiblock raw_sector mount     (writing)
#   4   census                   read-only; built with -D CENSUS_ONESHOT (without it the census never ends) and
#                                -D SD_DBG_HSPEED (without it the driver's high-speed stage lines are absent and a
#                                failed negotiation cannot be classed)
#   5   high-speed load arm      writing; only when step 4 switched and verified; ALWAYS followed by a reformat
#   6   error_injection          writing
#   6b  capacity check           counterfeits only; writing; ALWAYS followed by a reformat
#   7   closing identify         read-only
#
# POLICY (plan section 4.1; the exit codes are lib_verdict.sh's and are never redefined here)
#   run_test.sh exit 0   goes on
#   4, 5                 a CANARY; a writing step is followed by a reformat before the next writing step; goes on
#   3                    a CANARY; an identify runs (its own ladder is the software recovery). If the card answers,
#                        the hang is recorded, the card is reformatted and the pass goes on. If it does not, the
#                        card's remaining steps are skipped and recorded
#   1, 2, 64             an infrastructure fault: the visit STOPS (64 is run_test.sh's usage error). Exit 2 is also what
#                        run_test.sh answers when --expect-md5 refuses a binary it built, before the download
#   An instrument that prints 'instrument BROKEN' (or no 'instrument ok') is a CANARY and the pass goes on.
#
# SCOPE RULES per card (plan section 3; flags come from tools/catalog_expect.json, with their sources)
#   no CMD6     (SD_SPEC 0, SD 1.0x: the driver does not ask) step 5 is skipped, class "not asked". Every card with
#               SD_SPEC >= 1 is asked, and its load arm runs if the census switched and verified
#   dummy-CRC   steps 3 and 6 run; their CRC failures are written to PREMISE-INVALID and are not canaries
#   counterfeit adds step 6b
#
# EXIT CODES of this script
#   0   the seating ran to its end (CANARY lines may exist)
#   10  the card stopped answering: its remaining steps were skipped and recorded (the next swap is its power cycle)
#   20  refused before anything wrote: bad PSN, never-format PSN, card not in scope, PSN mismatch, build pin failed
#   30  infrastructure fault (run_test.sh exit 1, 2 or 64, or a binary's md5 moved): the visit stops
#
# BUILD PINNING. Every binary is built by run_test.sh itself (--build-only), the one build that is downloaded, and
# its md5 is compared with the table before step 1. Every step then passes --expect-md5 to run_test.sh, which compares
# its own fresh build with the table BEFORE it downloads anything. The table is written with the same --build-only
# builds (--write-md5-table), so the hash and the download are one build. compile_one.sh is not used (it needs bash 4).
# The table's header carries the FULL source SHA (git %H); the runner compares full SHAs.
#
# CHECKER FAILURES. Every call of catalog_generate.py is checked for its exit status and for output; a failure is
# recorded as "CANARY: ... checker failed on step N: <stderr tail>" and never silenced.
#   64  usage
#
# OUTPUT: tools/logs/catalog/<PSN>/  every transcript (NN-step.log) and run_test.sh console (.console), steps.tsv
#   (step, name, status, run_test.sh exit, seconds, clock, log, start, note), build.txt, md5.tsv, CANARY,
#   PREMISE-INVALID, NOTES, run.log. A folder from an earlier seating is moved to logs/catalog/_superseded/, never
#   overwritten.
#
# Bash 3.2 clean (macOS): no mapfile, no associative arrays, no ${var,,}, no $BASHPID.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [ "$(basename "$SCRIPT_DIR")" != "tools" ]; then
    echo "catalog_pass.sh: this script must sit in the tree's tools/ directory" >&2
    exit 64
fi
TOOLS="$SCRIPT_DIR"
ROOT="$(cd "$TOOLS/.." && pwd)"

# The verdict logic (run_test.sh's exit codes live there) and the source-SHA scope.
. "$TOOLS/lib_verdict.sh" || { echo "catalog_pass.sh: cannot source lib_verdict.sh" >&2; exit 64; }
. "$TOOLS/lib_scope.sh" || { echo "catalog_pass.sh: cannot source lib_scope.sh" >&2; exit 64; }

EX_DONE=0
EX_WEDGED=10
EX_REFUSED=20
EX_INFRA=30

PINNED_PNUT="1.55.12"
GEN="$TOOLS/catalog_generate.py"
EXPECT="${CATALOG_EXPECT:-$TOOLS/catalog_expect.json}"
ROSTER="$TOOLS/run_regression.sh"
CARDS_DIR="${CATALOG_CARDS_DIR:-$ROOT/DOCs/cards}"
CATALOG_LOGS="$TOOLS/logs/catalog"
MD5_TABLE="$TOOLS/catalog_md5_expected.md"

# Timeouts the roster does not hold (the census, the load arm, the capacity check): the plan gives their times as
# seconds, about 1-2 minutes and about 1 minute, so these are generous multiples. Override with the environment.
CENSUS_TIMEOUT="${CATALOG_CENSUS_TIMEOUT:-120}"
HS_LOAD_TIMEOUT="${CATALOG_HS_LOAD_TIMEOUT:-300}"
CAPACITY_TIMEOUT="${CATALOG_CAPACITY_TIMEOUT:-300}"

DRY_RUN=0; CENSUS_ONLY=0; ALLOW_UNLISTED=0; CONFIRM_COND=0; ALLOW_DIRTY=0; MODE=run; PSN_ARG=""; MD5_OUT=""

usage() {
    sed -n '3,13p' "$0" | sed 's/^# \{0,1\}//'
    exit 64
}

while [ $# -gt 0 ]; do
    case "$1" in
        --dry-run) DRY_RUN=1; shift ;;
        --census-only) CENSUS_ONLY=1; shift ;;
        --allow-unlisted) ALLOW_UNLISTED=1; shift ;;
        --confirm-conditional) CONFIRM_COND=1; shift ;;
        --allow-dirty) ALLOW_DIRTY=1; shift ;;
        --md5-table) [ $# -ge 2 ] || usage; MD5_TABLE="$2"; shift 2 ;;
        --list-binaries) MODE=list; shift ;;
        --write-md5-table) MODE=writetable; if [ $# -ge 2 ] && [ "${2#-}" = "$2" ]; then MD5_OUT="$2"; shift; fi; shift ;;
        -h|--help) usage ;;
        -*) echo "catalog_pass.sh: unknown option $1" >&2; usage ;;
        *) [ -z "$PSN_ARG" ] || usage; PSN_ARG="$1"; shift ;;
    esac
done

# ---------------------------------------------------------------------------------------------
# The programs of a visit, by key. Source paths are relative to the repo root.
# ---------------------------------------------------------------------------------------------
BUILD_KEYS="identify format crc_validation register multiblock raw_sector mount error_injection census hs_load capacity"

prog_src() {
    case "$1" in
        identify)  echo "src/UTILS/SD_card_identify.spin2" ;;
        format)    echo "src/UTILS/SD_format_card.spin2" ;;
        census)    echo "diagnostic-tests/SD_card_census.spin2" ;;
        hs_load)   echo "diagnostic-tests/SD_hs_load_arm.spin2" ;;
        capacity)  echo "diagnostic-tests/SD_capacity_check.spin2" ;;
        *)         echo "src/regression-tests/SD_RT_$1_tests.spin2" ;;
    esac
}
prog_defs() {   # the -D symbols a program needs
    case "$1" in
        census) echo "CENSUS_ONESHOT SD_DBG_HSPEED" ;;
        *) echo "" ;;
    esac
}
prog_bin() {    # tools-relative path of the binary
    local src; src="$(prog_src "$1")"
    echo "../${src%.spin2}.bin"
}

if [ "$MODE" = list ]; then
    for k in $BUILD_KEYS; do prog_bin "$k"; done
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------
OUT=""
say() {
    echo "$*"
    if [ -n "$OUT" ] && [ -d "$OUT" ]; then echo "$*" >> "$OUT/run.log"; fi
}
now_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }
fact_of() {   # fact_of <key> <facts text>
    printf '%s\n' "$2" | sed -n "s/^$1=//p" | head -1
}
py() { python3 -I "$GEN" "$@"; }
count_lines() {   # count_lines <pattern> <file>: the number of matching lines, 0 when there are none or no file
    local n
    n="$(grep -c "$1" "$2" 2>/dev/null)" || true
    echo "${n:-0}"
}

norm_psn() {   # '$0000_0F14', '0xf14', 'f14', '0X0000_0f14' -> 8 upper-case hex digits
    local t
    t="$(printf '%s' "$1" | tr 'a-fx' 'A-FX' | tr -d '_$ ')"
    case "$t" in 0X*) t="${t#0X}" ;; esac
    case "$t" in ''|*[!0-9A-F]*) return 1 ;; esac
    [ "${#t}" -le 8 ] || return 1
    while [ "${#t}" -lt 8 ]; do t="0$t"; done
    echo "$t"
}

roster_timeout() {   # the suite's own entry in run_regression.sh's roster
    grep -o "\"SD_RT_$1_tests.spin2:[0-9]*\"" "$ROSTER" | head -1 | sed 's/.*:\([0-9]*\)"$/\1/'
}
roster_const() {     # roster_const <NAME> -> its number
    sed -n "s/^$1=\\\$(( *\\([0-9][0-9]*\\) *\\* *TIMEOUT_SCALE *))\$/\\1/p;s/^$1=\\([0-9][0-9]*\\)\$/\\1/p" "$ROSTER" | head -1
}

source_state() {   # sets SRC_SHA, SRC_DIRTY (non-empty when the scope has uncommitted changes), SRC_NOTE
    SRC_SHA="unknown"; SRC_DIRTY=""; SRC_NOTE=""
    if scope_load "$ROOT" 2>/dev/null; then
        SRC_SHA="$(git -C "$ROOT" log --format=%H -1 -- "${SOURCE_SCOPE[@]}" 2>/dev/null)" || SRC_SHA=""   # the full SHA: an abbreviation can become ambiguous
        [ -n "$SRC_SHA" ] || SRC_SHA="unknown"
        SRC_DIRTY="$(git -C "$ROOT" status --porcelain -- "${SOURCE_SCOPE[@]}" 2>/dev/null | head -5)"
        SRC_NOTE="scope: $SOURCE_SCOPE_JOINED"
    else
        SRC_NOTE="source-SHA scope unreadable: provenance unknown"
    fi
}

md5_table_sha() { sed -n 's/^<!-- catalog-md5-table source-sha=\([^ ]*\) .*-->$/\1/p' "$MD5_TABLE" 2>/dev/null | head -1; }
md5_table_get() {  # md5_table_get <tools-relative bin path>
    sed -n "s/^| \`$(printf '%s' "$1" | sed 's/[.[\*^$/]/\\&/g')\` | \`\\([0-9a-f]\\{32\\}\\)\` |\$/\\1/p" "$MD5_TABLE" 2>/dev/null | head -1
}

# --- CANARY bookkeeping -------------------------------------------------------------------
CANARY_N=0; PREMISE_N=0
record_canary() {   # record_canary <step> <text>
    local line="CANARY: $PSN step $1: $2"
    say "$line"
    echo "$line" >> "$OUT/CANARY"
    CANARY_N=$((CANARY_N + 1))
}
take_lines() {   # take_lines <python output>: print and file each CANARY / PREMISE-INVALID / NOTE line
    local line
    [ -n "$1" ] || return 0
    printf '%s\n' "$1" | while IFS= read -r line; do
        case "$line" in
            CANARY:*) echo "$line" >> "$OUT/CANARY"; say "$line" ;;
            PREMISE-INVALID:*) echo "$line" >> "$OUT/PREMISE-INVALID"; say "$line" ;;
            NOTE:*) echo "$line" >> "$OUT/NOTES"; say "$line" ;;
        esac
    done
    CANARY_N=$(grep -c '^CANARY:' "$OUT/CANARY" 2>/dev/null || true)
    PREMISE_N=$(grep -c '^PREMISE-INVALID:' "$OUT/PREMISE-INVALID" 2>/dev/null || true)
    [ -n "$CANARY_N" ] || CANARY_N=0
    [ -n "$PREMISE_N" ] || PREMISE_N=0
}

# py_checked <step id> <catalog_generate.py arguments...>: runs the generator and sets PY_OUT. A non-zero exit or an
# empty answer is a CANARY ("checker failed on step N: ...") and PY_OUT is left empty: a checker that did not run is
# never read as a card with nothing to report. (Every generator command prints something on success: check-step ends
# with its CHECKED line, facts always prints readable=.)
PY_OUT=""
py_checked() {
    local id="$1" errf rc why
    shift
    errf="$(mktemp "${TMPDIR:-/tmp}/catalog_py_err.XXXXXX")"
    PY_OUT="$(py "$@" 2>"$errf")"; rc=$?
    why=""
    if [ "$rc" -ne 0 ]; then
        why="exit $rc: $(tail -c 300 "$errf" | tr '\n' ' ')"
    elif [ -z "$PY_OUT" ]; then
        why="no output"
    fi
    rm -f "$errf"
    if [ -n "$why" ]; then
        PY_OUT=""
        record_canary "$id" "checker failed on step $id: $why"
        return 1
    fi
    return 0
}

# ---------------------------------------------------------------------------------------------
# The card's expectation and the refusals
# ---------------------------------------------------------------------------------------------
load_expect_vars() {
    local text
    text="$(py expect-get "$PSN" --expect "$EXPECT")" || { echo "catalog_pass.sh: cannot read $EXPECT" >&2; exit $EX_REFUSED; }
    [ -n "$text" ] || { echo "catalog_pass.sh: catalog_generate.py printed nothing for $PSN from $EXPECT" >&2; exit $EX_REFUSED; }
    E_KNOWN="$(fact_of known "$text")"; E_FLOOR="$(fact_of never_format_floor "$text")"
    E_NAME="$(fact_of name "$text")"; E_SCOPE="$(fact_of scope "$text")"; E_SCOPE_WHY="$(fact_of scope_reason "$text")"
    E_NOCMD6="$(fact_of no_cmd6 "$text")"; E_FAKE="$(fact_of counterfeit "$text")"; E_DUMMY="$(fact_of dummy_crc "$text")"
    E_NEVER="$(fact_of never_format "$text")"; E_COND="$(fact_of conditional "$text")"
    E_NOCMD6_SRC="$(fact_of no_cmd6_source "$text")"; E_HS_ASKED="$(fact_of hs_august_asked "$text")"; E_FAKE_SRC="$(fact_of counterfeit_source "$text")"
    E_DUMMY_SRC="$(fact_of dummy_crc_source "$text")"; E_COND_SRC="$(fact_of conditional_source "$text")"
    E_HS="$(fact_of hs_august "$text")"; E_CLASS="$(fact_of hs_class_expected "$text")"
}

card_state_never_format() {   # 0 (true) when CARD-STATE.md or its notes mark this PSN never-format
    local f hit
    for f in "$CARDS_DIR/CARD-STATE.md" "$CARDS_DIR/CARD-STATE-NOTES.md"; do
        [ -f "$f" ] || continue
        hit="$(grep -i 'never[- ]format' "$f" | grep -io '\$[0-9A-Fa-f]\{8\}' | tr -d '$' | tr 'a-f' 'A-F' | grep -x "$1")"
        [ -z "$hit" ] || return 0
    done
    return 1
}

never_format() {   # never_format <PSN>: 0 when the PSN may not be formatted, by the floor or by any table
    [ "$1" = "00000E2F" ] && return 0
    card_state_never_format "$1" && return 0
    return 1
}

refuse() {
    echo "REFUSED: $1" >&2
    [ -z "$OUT" ] || echo "REFUSED: $1" >> "$OUT/run.log"
    exit $EX_REFUSED
}

# ---------------------------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------------------------
if [ "$MODE" = writetable ]; then
    :
else
    [ -n "$PSN_ARG" ] || usage
    PSN="$(norm_psn "$PSN_ARG")" || { echo "catalog_pass.sh: '$PSN_ARG' is not a PSN" >&2; exit 64; }
fi

REFORMAT_TIMEOUT="$(roster_const REFORMAT_TIMEOUT)"
IDENTIFY_TIMEOUT="$(roster_const IDENTIFY_TIMEOUT)"
[ -n "$REFORMAT_TIMEOUT" ] && [ -n "$IDENTIFY_TIMEOUT" ] || { echo "catalog_pass.sh: cannot read REFORMAT_TIMEOUT / IDENTIFY_TIMEOUT from $ROSTER" >&2; exit $EX_REFUSED; }
T_CRC="$(roster_timeout crc_validation)"; T_REG="$(roster_timeout register)"; T_MB="$(roster_timeout multiblock)"
T_RAW="$(roster_timeout raw_sector)"; T_MOUNT="$(roster_timeout mount)"; T_EI="$(roster_timeout error_injection)"
for t in "$T_CRC" "$T_REG" "$T_MB" "$T_RAW" "$T_MOUNT" "$T_EI"; do
    [ -n "$t" ] || { echo "catalog_pass.sh: a suite timeout is missing from the roster in $ROSTER" >&2; exit $EX_REFUSED; }
done

# ---------------------------------------------------------------------------------------------
# Build pin: pnut-ts version, source SHA, every binary built once and compared with the table
# ---------------------------------------------------------------------------------------------
pnut_version() {
    local v
    v="$(pnut-ts --version 2>&1 | head -1)"
    if [[ "$v" =~ v?([0-9]+\.[0-9]+\.[0-9]+) ]]; then echo "${BASH_REMATCH[1]}"; else echo ""; fi
}

# Every binary is built by run_test.sh --build-only: its own compile command and include paths, which are the build
# that is downloaded. The md5 it prints is held in BUILT_<key>.
build_all() {   # build_all <log dir for the per-program build output>; sets BUILD_FAIL (empty when all built), BUILT_<key>
    local k src d dargs md5
    BUILD_FAIL=""
    for k in $BUILD_KEYS; do
        src="$(prog_src "$k")"
        dargs=""
        for d in $(prog_defs "$k"); do dargs="$dargs -D $d"; done
        if [ ! -f "$ROOT/$src" ]; then BUILD_FAIL="$BUILD_FAIL $k(missing source $src)"; continue; fi
        # shellcheck disable=SC2086
        if ! "$TOOLS/run_test.sh" "$ROOT/$src" --build-only $dargs > "$1/build-$k.txt" 2>&1; then
            BUILD_FAIL="$BUILD_FAIL $k(build failed, see build-$k.txt)"
            continue
        fi
        md5="$(sed -n 's/^BUILD-ONLY: .* md5=\([0-9a-f]\{32\}\)$/\1/p' "$1/build-$k.txt" | tail -1)"
        if [ -z "$md5" ]; then
            BUILD_FAIL="$BUILD_FAIL $k(no BUILD-ONLY line, see build-$k.txt)"
        else
            eval "BUILT_$k=\$md5"
        fi
    done
}
built_md5() {   # built_md5 <key>: the md5 build_all recorded for the program, empty when it did not build
    eval "echo \"\${BUILT_$1:-}\""
}

if [ "$MODE" = writetable ]; then
    ver="$(pnut_version)"
    [ "$ver" = "$PINNED_PNUT" ] || { echo "REFUSED: pnut-ts must report v$PINNED_PNUT, found '${ver:-nothing}'" >&2; exit $EX_REFUSED; }
    source_state
    if [ -n "$SRC_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
        echo "REFUSED: the source scope has uncommitted changes, so no SHA names this table:" >&2
        printf '%s\n' "$SRC_DIRTY" >&2
        exit $EX_REFUSED
    fi
    [ "$SRC_SHA" != unknown ] || { echo "REFUSED: the source SHA is unknown" >&2; exit $EX_REFUSED; }
    scratch="$(mktemp -d "${TMPDIR:-/tmp}/catalog_build.XXXXXX")"
    build_all "$scratch"
    if [ -n "$BUILD_FAIL" ]; then echo "REFUSED: build failed:$BUILD_FAIL" >&2; echo "(build output kept in $scratch)" >&2; exit $EX_REFUSED; fi
    [ -n "$MD5_OUT" ] || MD5_OUT="$MD5_TABLE"
    paths=""
    for k in $BUILD_KEYS; do paths="$paths $(prog_bin "$k")"; done
    {
        echo "<!-- catalog-md5-table source-sha=$SRC_SHA pnut=v$ver dirty=$([ -n "$SRC_DIRTY" ] && echo 1 || echo 0) -->"
        # shellcheck disable=SC2086
        "$TOOLS/sheet_md5_table.sh" $paths
    } > "$MD5_OUT.tmp" || { rm -f "$MD5_OUT.tmp"; echo "REFUSED: the md5 table could not be written" >&2; exit $EX_REFUSED; }
    # the rows hold the hash of the file on disk; it must be the hash run_test.sh printed for its own build
    saved_table="$MD5_TABLE"; MD5_TABLE="$MD5_OUT.tmp"
    for k in $BUILD_KEYS; do
        b="$(prog_bin "$k")"
        row="$(md5_table_get "$b")"
        if [ "$row" != "$(built_md5 "$k")" ]; then
            MD5_TABLE="$saved_table"
            rm -f "$MD5_OUT.tmp"
            echo "REFUSED: $b on disk is $row, run_test.sh's build said $(built_md5 "$k")" >&2
            exit $EX_REFUSED
        fi
    done
    MD5_TABLE="$saved_table"
    mv "$MD5_OUT.tmp" "$MD5_OUT"
    rm -rf "$scratch"
    echo "wrote $MD5_OUT (source $SRC_SHA, pnut-ts v$ver)"
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# The card: expectation and refusals (before anything runs, in a dry run too)
# ---------------------------------------------------------------------------------------------
load_expect_vars
if never_format "$PSN" || [ "$E_FLOOR" = 1 ] || [ "$E_NEVER" = 1 ]; then
    refuse "\$$PSN is on the never-format list: it is never formatted, and this pass formats every card it seats"
fi
if [ "$E_KNOWN" != 1 ] && [ "$ALLOW_UNLISTED" -ne 1 ]; then
    refuse "\$$PSN is not in $(basename "$EXPECT"): the format grant covers the catalog's cards (--allow-unlisted overrides)"
fi
if [ "$E_KNOWN" = 1 ] && [ "$E_SCOPE" != full ]; then
    refuse "\$$PSN ($E_NAME) is not in this pass's seatings: scope $E_SCOPE ($E_SCOPE_WHY)"
fi
[ "$E_KNOWN" = 1 ] || { E_NAME="(not in the expectation table)"; E_NOCMD6=0; E_HS_ASKED=1; E_FAKE=0; E_DUMMY=0; E_COND=0; E_HS=""; E_CLASS=""; }

SUITE_LIST="3a:crc_validation:$T_CRC 3b:register:$T_REG 3c:multiblock:$T_MB 3d:raw_sector:$T_RAW 3e:mount:$T_MOUNT"

print_plan() {
    local s id key tmo
    echo "CATALOG PASS PLAN for \$$PSN -- $E_NAME"
    echo "  scope: full seating, Edge module socket"
    echo "  flags: no_cmd6=$E_NOCMD6 counterfeit=$E_FAKE dummy_crc=$E_DUMMY conditional=$E_COND never_format=0"
    [ "$E_NOCMD6" = 1 ] && echo "    no_cmd6: $E_NOCMD6_SRC"
    [ "$E_HS_ASKED" = 0 ] && echo "    August never asked this card for high speed (label 'pre-2.0', SD_SPEC 1): no baseline, no CANARY on the class"
    [ "$E_FAKE" = 1 ] && echo "    counterfeit: $E_FAKE_SRC"
    [ "$E_DUMMY" = 1 ] && echo "    dummy_crc: $E_DUMMY_SRC"
    [ "$E_COND" = 1 ] && echo "    conditional: $E_COND_SRC"
    echo "  August high-speed: ${E_HS:-none}, expected class: ${E_CLASS:-none}"
    echo "  output folder: tools/logs/catalog/$PSN/ (an older one is moved to _superseded/)"
    echo "  gates before step 1: pnut-ts must report v$PINNED_PNUT; source SHA recorded; every binary built once by run_test.sh --build-only and its md5 compared with"
    echo "    $(basename "$MD5_TABLE") (expected table: $([ -f "$MD5_TABLE" ] && echo "present, source-sha $(md5_table_sha)" || echo "ABSENT: a real run would refuse")); every step passes --expect-md5 to run_test.sh"
    source_state
    echo "  source SHA now: $SRC_SHA  ($SRC_NOTE)$([ -n "$SRC_DIRTY" ] && echo " -- UNCOMMITTED changes: a real run refuses without --allow-dirty")"
    echo "  binaries:"
    for key in $BUILD_KEYS; do
        echo "    $key: $(prog_src "$key")$(for d in $(prog_defs "$key"); do printf ' -D %s' "$d"; done)"
    done
    echo "  steps:"
    echo "    1   cold identify        ./run_test.sh $(prog_src identify) -t $IDENTIFY_TIMEOUT        read-only; ABORT, nothing written, if its SN is not $PSN or $PSN is never-format"
    if [ "$E_COND" = 1 ] && [ "$CONFIRM_COND" -ne 1 ]; then
        echo "    2-7 NOT RUN: conditional card; step 1 only unless --confirm-conditional (plan section 3)"
        echo "DRY RUN: nothing was executed"
        return
    fi
    if [ "$CENSUS_ONLY" -eq 1 ]; then
        echo "    4   census               ./run_test.sh $(prog_src census) -t $CENSUS_TIMEOUT$(for d in $(prog_defs census); do printf ' -D %s' "$d"; done)   read-only; expected clock 320 MHz; a timeout is recorded, never followed by a reformat"
        echo "    2, 3a-3e, 5, 6, 6b, 7 NOT RUN: --census-only (nothing is written to the card)"
        echo "DRY RUN: nothing was executed"
        return
    fi
    echo "    2   format               ./run_test.sh $(prog_src format) -t $REFORMAT_TIMEOUT       writes"
    for s in $SUITE_LIST; do
        id="${s%%:*}"; key="${s#*:}"; tmo="${key#*:}"; key="${key%%:*}"
        echo "    $id  $key$(printf '%*s' $((18 - ${#key})) '')./run_test.sh $(prog_src "$key") -t $tmo$([ "$E_DUMMY" = 1 ] && [ "$key" = crc_validation ] && echo '   [dummy-CRC: failures recorded PREMISE-INVALID, not canaries]')"
    done
    echo "    4   census               ./run_test.sh $(prog_src census) -t $CENSUS_TIMEOUT$(for d in $(prog_defs census); do printf ' -D %s' "$d"; done)   read-only; expected clock 320 MHz"
    if [ "$E_NOCMD6" = 1 ]; then
        echo "    5   SKIPPED: SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"
    else
        echo "    5   high-speed load arm  ./run_test.sh $(prog_src hs_load) -t $HS_LOAD_TIMEOUT   only if step 4 switched and verified; writes; a reformat ALWAYS follows"
    fi
    echo "    6   error_injection      ./run_test.sh $(prog_src error_injection) -t $T_EI$([ "$E_DUMMY" = 1 ] && echo '   [dummy-CRC: CRC failures recorded PREMISE-INVALID]')"
    if [ "$E_FAKE" = 1 ]; then
        echo "    6b  capacity check       ./run_test.sh $(prog_src capacity) -t $CAPACITY_TIMEOUT   counterfeit; writes; a reformat ALWAYS follows, before step 7"
    else
        echo "    6b  SKIPPED: not a counterfeit"
    fi
    echo "    7   closing identify     ./run_test.sh $(prog_src identify) -t $IDENTIFY_TIMEOUT        compared with step 1; recovery 'runs 0' expected"
    echo "  between steps: a red (exit 4/5) on a writing step -> reformat (./run_test.sh $(prog_src format) -t $REFORMAT_TIMEOUT) before the next writing step;"
    echo "    a timeout (exit 3) -> identify, reformat if it answers, else skip the rest; exit 1/2 -> the visit stops (exit $EX_INFRA)"
    echo "DRY RUN: nothing was executed"
}

if [ "$DRY_RUN" -eq 1 ]; then
    print_plan
    exit 0
fi

# ---------------------------------------------------------------------------------------------
# Real run: pins first
# ---------------------------------------------------------------------------------------------
ver="$(pnut_version)"
[ "$ver" = "$PINNED_PNUT" ] || refuse "pnut-ts must report v$PINNED_PNUT, found '${ver:-nothing}'"
command -v pnut-term-ts >/dev/null 2>&1 || refuse "pnut-term-ts is not on PATH"
source_state
if [ -n "$SRC_DIRTY" ] && [ "$ALLOW_DIRTY" -ne 1 ]; then
    refuse "the source scope has uncommitted changes, so no SHA names this build (--allow-dirty overrides): $(printf '%s' "$SRC_DIRTY" | head -1)"
fi
[ "$SRC_SHA" != unknown ] || refuse "the source SHA is unknown: provenance cannot be recorded ($SRC_NOTE)"
[ -f "$MD5_TABLE" ] || refuse "the expected-md5 table $MD5_TABLE is absent: build it in the container with ./catalog_pass.sh --write-md5-table"
table_sha="$(md5_table_sha)"
[ "$table_sha" = "$SRC_SHA" ] || refuse "the md5 table was written for source $table_sha, this tree is $SRC_SHA"

# The output folder. An earlier seating is moved aside, never overwritten.
OUT="$CATALOG_LOGS/$PSN"
if [ -d "$OUT" ] && [ -n "$(ls -A "$OUT" 2>/dev/null)" ]; then
    mkdir -p "$CATALOG_LOGS/_superseded"
    mv "$OUT" "$CATALOG_LOGS/_superseded/$PSN-$(date -u +%y%m%d-%H%M%S)" || refuse "cannot move the earlier folder $OUT aside"
fi
mkdir -p "$OUT" || refuse "cannot create $OUT"
: > "$OUT/CANARY"
printf 'step\tname\tstatus\trun_test_exit\tseconds\tclock_hz\tlog\tstart_utc\tnote\n' > "$OUT/steps.tsv"
VISIT_START=$(date +%s)
say "catalog pass: \$$PSN  $E_NAME  ($(now_utc))"
say "  pnut-ts v$ver  source $SRC_SHA ($SRC_NOTE)"
{
    echo "psn=$PSN"; echo "start_utc=$(now_utc)"; echo "pnut_ts=v$ver"; echo "source_sha=$SRC_SHA"; echo "$SRC_NOTE"
    echo "dirty_files=$SRC_DIRTY"; echo "md5_table_source_sha=$table_sha"
    echo "flags: no_cmd6=$E_NOCMD6 counterfeit=$E_FAKE dummy_crc=$E_DUMMY conditional=$E_COND"
    echo "mode=$([ "$CENSUS_ONLY" -eq 1 ] && echo census-only || echo full)"
    echo "pnut-term-ts: $(pnut-term-ts --version 2>&1 | head -1)"
} > "$OUT/build.txt"
[ -z "$SRC_DIRTY" ] || record_canary 0 "DIRTY-SOURCE: built from a tree with uncommitted changes in the source scope"

build_all "$OUT"
[ -z "$BUILD_FAIL" ] || refuse "build failed:$BUILD_FAIL"
printf 'key\tbinary\tmd5\texpected\n' > "$OUT/md5.tsv"
MD5_BAD=""
for k in $BUILD_KEYS; do
    b="$(prog_bin "$k")"; have="$(built_md5 "$k")"; want="$(md5_table_get "$b")"
    printf '%s\t%s\t%s\t%s\n' "$k" "$b" "$have" "${want:-none}" >> "$OUT/md5.tsv"
    [ "$have" = "$want" ] || MD5_BAD="$MD5_BAD $k(${have} vs ${want:-no entry})"
done
[ -z "$MD5_BAD" ] || refuse "binary md5 differs from the expected table:$MD5_BAD"
say "  every binary built once by run_test.sh --build-only; md5s match the table (each step passes --expect-md5)"

# ---------------------------------------------------------------------------------------------
# Running one step
# ---------------------------------------------------------------------------------------------
STEP_EXIT=0; STEP_LOG=""; STEP_SECS=0; STEP_FACTS=""
INFRA=0; WEDGED=0; WRITES_BLOCKED=0; NEEDS_REFORMAT=0; REFORMAT_BEFORE_7=0; REFORMAT_N=0; RECOVER_N=0
COLD_LOG=""; CENSUS_LOG=""

add_step_row() {   # add_step_row <id> <name> <status> <exit> <secs> <clock> <log> <start> <note>
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" "$6" "$7" "$8" "$9" >> "$OUT/steps.tsv"
}

skip_step() {   # skip_step <id> <name> <reason> <canary 0|1>
    say "  [step $1] $2 SKIPPED: $3"
    add_step_row "$1" "$2" skipped "" "" "" "" "$(now_utc)" "$3"
    [ "$4" -ne 1 ] || record_canary "$1" "skipped: $3"
}

run_step() {   # run_step <id> <name> <program key> <timeout>
    local id="$1" name="$2" key="$3" tmo="$4" src dargs d console t0 start logpath want
    src="$(prog_src "$key")"; dargs=""
    for d in $(prog_defs "$key"); do dargs="$dargs -D $d"; done
    console="$OUT/$id-$name.console"
    start="$(now_utc)"; t0=$(date +%s)
    want="$(md5_table_get "$(prog_bin "$key")")"
    say "  [step $id] $name: run_test.sh $src -t $tmo$dargs --expect-md5 ${want:-none}"
    # run_test.sh builds the program itself and refuses (exit 2, nothing downloaded) when its build is not the
    # table's: the binary that reaches the card is the one the table names.
    # shellcheck disable=SC2086
    "$TOOLS/run_test.sh" "$ROOT/$src" -t "$tmo" $dargs --expect-md5 "${want:-none}" > "$console" 2>&1
    STEP_EXIT=$?
    STEP_SECS=$(( $(date +%s) - t0 ))
    logpath="$(grep -a 'Log file: ' "$console" | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//')"
    STEP_LOG=""
    if [ -n "$logpath" ] && [ -f "$logpath" ]; then
        cp "$logpath" "$OUT/$id-$name.log" && STEP_LOG="$OUT/$id-$name.log"
    fi
    STEP_FACTS=""
    if [ -n "$STEP_LOG" ] && py_checked "$id" facts --step "$id" --log "$STEP_LOG"; then
        STEP_FACTS="$PY_OUT"
    fi
    local clock; clock="$(fact_of clock_hz "$STEP_FACTS")"
    add_step_row "$id" "$name" ran "$STEP_EXIT" "$STEP_SECS" "${clock:-n/a}" "${STEP_LOG:+$(basename "$STEP_LOG")}" "$start" \
        "failed=$(fact_of failed "$STEP_FACTS") not_run=$(fact_of not_run "$STEP_FACTS")"
    say "  [step $id] $name: exit $STEP_EXIT in ${STEP_SECS}s, clock ${clock:-n/a}"
    if [ "$STEP_EXIT" -eq "$RV_EXIT_NO_DOWNLOAD" ] && grep -aq 'REFUSED: built binary md5' "$console" 2>/dev/null; then
        record_canary "$id" "BINARY-MD5-MISMATCH: run_test.sh refused its own build of $(prog_bin "$key") before the download: $(grep -a 'REFUSED: built binary md5' "$console" | tail -1 | tr -d '\033' | sed 's/\[[0-9;]*m//g')"
        INFRA=1
    fi
}

# Exit codes that are the harness failing, never the card's answer: compile failed (1), the binary never reached the P2
# or was refused by --expect-md5 (2), run_test.sh's usage error (64).
step_is_infra() {
    case "$STEP_EXIT" in
        "$RV_EXIT_COMPILE"|"$RV_EXIT_NO_DOWNLOAD"|"$RV_EXIT_USAGE") return 0 ;;
    esac
    return 1
}

# post_step <id> <writing 0|1> <recover 0|1> <suite 0|1>
post_step() {
    local id="$1" writing="$2" recover="$3" suite="$4" out
    if step_is_infra; then
        record_canary "$id" "INFRASTRUCTURE: run_test.sh exit $STEP_EXIT (compile failed, the binary never reached the P2, or a usage error): the visit stops"
        INFRA=1
        return
    fi
    if [ -n "$STEP_LOG" ]; then
        # step 5 is judged against the census it follows; every other step against the cold identify where it has one
        if [ "$id" = 5 ] && [ -n "$CENSUS_LOG" ]; then
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT" \
                --census-log "$CENSUS_LOG" && take_lines "$PY_OUT"
        elif [ -n "$COLD_LOG" ]; then
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT" \
                --cold-log "$COLD_LOG" && take_lines "$PY_OUT"
        else
            py_checked "$id" check-step --psn "$PSN" --step "$id" --log "$STEP_LOG" --exit "$STEP_EXIT" --expect "$EXPECT" \
                && take_lines "$PY_OUT"
        fi
    else
        record_canary "$id" "no transcript was kept (run_test.sh exit $STEP_EXIT)"
    fi
    case "$STEP_EXIT" in
        "$RV_EXIT_PASS") ;;
        "$RV_EXIT_TIMEOUT")
            record_canary "$id" "run_test.sh exit 3: timeout or silence stop; the hang signature is in the transcript"
            [ "$recover" -ne 1 ] || recover_after_timeout "$id" ;;
        "$RV_EXIT_TERMINAL_ANOMALY"|"$RV_EXIT_NOT_PASSED")
            if [ "$suite" -ne 1 ]; then
                record_canary "$id" "run_test.sh exit $STEP_EXIT (ran, did not pass cleanly)"
            fi
            [ "$writing" -ne 1 ] || NEEDS_REFORMAT=1 ;;
        *) record_canary "$id" "run_test.sh exit $STEP_EXIT is not one lib_verdict.sh defines" ;;
    esac
}

recover_after_timeout() {   # the identify is the software recovery (it runs the driver's ladder itself)
    local after="$1" id facts
    RECOVER_N=$((RECOVER_N + 1)); id="R$RECOVER_N"
    say "  [step $id] identify after the timeout in step $after"
    run_step "$id" identify-after-$after identify "$IDENTIFY_TIMEOUT"
    if step_is_infra; then   # the same classification as post_step: 1, 2 and 64 are the harness, not "no answer"
        record_canary "$id" "INFRASTRUCTURE: run_test.sh exit $STEP_EXIT in the identify after step $after (compile failed, the binary never reached the P2, or a usage error): the visit stops"
        INFRA=1
    fi
    [ "$INFRA" -eq 0 ] || return 0
    facts="$STEP_FACTS"
    if [ "$(fact_of answers "$facts")" = 1 ] && [ "$(fact_of psn "$facts")" = "$PSN" ]; then
        say "  [step $id] the card answers: the hang is recorded; reformatting and going on"
        do_format "rf-after-$after" reformat-after-hang
    else
        WEDGED=1
        record_canary "$id" "the card does not answer after the hang in step $after (the identify's own ladder ran): remaining steps are skipped; the next swap is this card's power cycle"
    fi
}

do_format() {   # do_format <id> <name>: sets FORMAT_OK
    local id="$1" name="$2" attempt=1 sid
    FORMAT_OK=0
    while [ "$attempt" -le 2 ]; do
        sid="$id"; [ "$attempt" -eq 1 ] || sid="$id-retry"
        run_step "$sid" "$name" format "$REFORMAT_TIMEOUT"
        post_step "$sid" 1 0 0
        [ "$INFRA" -eq 0 ] || return 0
        if [ "$(fact_of format_ok "$STEP_FACTS")" = 1 ] && rv_vehicle_completed "$STEP_EXIT"; then
            FORMAT_OK=1; NEEDS_REFORMAT=0
            return 0
        fi
        attempt=$((attempt + 1))
    done
    WRITES_BLOCKED=1
    record_canary "$id" "the formatter failed twice: the volume is unknown, so the writing steps are skipped"
}

maybe_reformat() {   # before a writing step: put a clean volume back if a red or a hang left it unclean
    [ "$NEEDS_REFORMAT" -eq 1 ] || return 0
    REFORMAT_N=$((REFORMAT_N + 1))
    say "  reformatting before the next writing step ($1)"
    do_format "rf$REFORMAT_N" "reformat-$1"
}

finish() {   # finish <exit code> <message>
    local code="$1"
    say "$2"
    say "visit time $(( $(date +%s) - VISIT_START )) s; CANARY lines: $(count_lines '^CANARY:' "$OUT/CANARY"); PREMISE-INVALID: $(count_lines '^PREMISE-INVALID:' "$OUT/PREMISE-INVALID")"
    say "folder: $OUT"
    exit "$code"
}
stop_if_infra() { [ "$INFRA" -eq 0 ] || finish $EX_INFRA "STOPPED: infrastructure fault; the visit stops (see CANARY). Card \$$PSN is in an unknown state."; }

# ---------------------------------------------------------------------------------------------
# The seating
# ---------------------------------------------------------------------------------------------
# --- step 1: cold identify and the identity check -----------------------------------------
run_step 1 identify-cold identify "$IDENTIFY_TIMEOUT"
COLD_LOG="$STEP_LOG"
post_step 1 0 0 0
stop_if_infra
cold_psn="$(fact_of psn "$STEP_FACTS")"
if [ "$(fact_of answers "$STEP_FACTS")" != 1 ] || [ -z "$cold_psn" ]; then
    for s in 2 3a 3b 3c 3d 3e 4 5 6 6b 7; do add_step_row "$s" "" skipped "" "" "" "" "$(now_utc)" "card did not answer the cold identify"; done
    record_canary 1 "the card did not answer the cold identify (its ladder ran inside it): the seating stops; a power cycle and one retry are Stephen's"
    finish $EX_WEDGED "STOPPED: no answer at step 1"
fi
if [ "$cold_psn" != "$PSN" ]; then
    record_canary 1 "PSN-MISMATCH: the card says \$$cold_psn, the argument was \$$PSN. Nothing was written."
    finish $EX_REFUSED "REFUSED: wrong card seated (\$$cold_psn, not \$$PSN); nothing was written"
fi
if never_format "$cold_psn"; then
    record_canary 1 "NEVER-FORMAT: \$$cold_psn is on the never-format list. Nothing was written."
    finish $EX_REFUSED "REFUSED: \$$cold_psn is never formatted; nothing was written"
fi
say "  identity confirmed: \$$cold_psn"
# a card that sends a dummy CRC, or has SD_SPEC below 2, is also known from the card itself
cold_warn="$(fact_of warnings "$STEP_FACTS")"; cold_spec="$(fact_of sd_spec "$STEP_FACTS")"
if [ -n "$cold_warn" ] && [ $(( cold_warn & 4 )) -ne 0 ]; then E_DUMMY=1; fi
if [ -n "$cold_spec" ] && [ "$cold_spec" -eq 0 ]; then E_NOCMD6=1; fi   # SD_SPEC 0 only: the driver asks any card at 1 or above

if [ "$E_COND" = 1 ] && [ "$CONFIRM_COND" -ne 1 ]; then
    for s in 2 3a 3b 3c 3d 3e 4 5 6 6b 7; do add_step_row "$s" "" skipped "" "" "" "" "$(now_utc)" "conditional card: cold identify only"; done
    finish $EX_DONE "DONE: conditional card, cold identify only ($E_COND_SRC)"
fi

# --- --census-only: the census after the identity confirmation, and nothing that writes -----
if [ "$CENSUS_ONLY" -eq 1 ]; then
    run_step 4 census census "$CENSUS_TIMEOUT"
    CENSUS_LOG="$STEP_LOG"
    post_step 4 0 0 0              # no recovery: its reformat would write the card
    stop_if_infra
    for s in 2 3a 3b 3c 3d 3e 5 6 6b 7; do add_step_row "$s" "" skipped "" "" "" "" "$(now_utc)" "census-only run"; done
    finish $EX_DONE "DONE: census only; nothing was written to the card"
fi

# --- step 2: format -----------------------------------------------------------------------
do_format 2 format
stop_if_infra
[ "$FORMAT_OK" -eq 1 ] || say "  the format failed twice: writing steps will be skipped"

# --- step 3: the default-speed canary suites ----------------------------------------------
for s in $SUITE_LIST; do
    id="${s%%:*}"; rest="${s#*:}"; key="${rest%%:*}"; tmo="${rest#*:}"
    if [ "$WEDGED" -eq 1 ]; then skip_step "$id" "$key" "the card stopped answering" 1; continue; fi
    if [ "$WRITES_BLOCKED" -eq 1 ]; then skip_step "$id" "$key" "the volume is unknown (format failed)" 1; continue; fi
    maybe_reformat "before-$key"
    stop_if_infra
    [ "$WRITES_BLOCKED" -eq 0 ] || { skip_step "$id" "$key" "the volume is unknown (format failed)" 1; continue; }
    run_step "$id" "$key" "$key" "$tmo"
    post_step "$id" 1 1 1
    stop_if_infra
done

# --- step 4: census (read-only, needs no clean volume) ------------------------------------
HS_VERIFIED=0; CENSUS_SPEC=""
if [ "$WEDGED" -eq 1 ]; then
    skip_step 4 census "the card stopped answering" 1
else
    run_step 4 census census "$CENSUS_TIMEOUT"
    CENSUS_LOG="$STEP_LOG"
    post_step 4 0 1 0
    stop_if_infra
    HS_VERIFIED="$(fact_of hs_verified "$STEP_FACTS")"; [ -n "$HS_VERIFIED" ] || HS_VERIFIED=0
    CENSUS_SPEC="$(fact_of sd_spec "$STEP_FACTS")"
    if [ -n "$CENSUS_SPEC" ] && [ "$CENSUS_SPEC" -eq 0 ]; then E_NOCMD6=1; fi
fi

# --- step 5: the high-speed load arm ------------------------------------------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 5 hs_load "the card stopped answering" 1
elif [ "$E_NOCMD6" = 1 ]; then
    skip_step 5 hs_load "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked" 0
elif [ "$HS_VERIFIED" -ne 1 ]; then
    skip_step 5 hs_load "step 4 did not switch and verify high speed" 0
elif [ "$WRITES_BLOCKED" -eq 1 ]; then
    skip_step 5 hs_load "the volume is unknown (format failed)" 1
else
    maybe_reformat before-hs_load
    stop_if_infra
    if [ "$WRITES_BLOCKED" -eq 1 ]; then
        skip_step 5 hs_load "the volume is unknown (format failed)" 1
    else
        run_step 5 hs_load hs_load "$HS_LOAD_TIMEOUT"
        post_step 5 1 1 0
        stop_if_infra
        NEEDS_REFORMAT=1            # the arm leaves the volume marked in use: a reformat always follows
    fi
fi

# --- step 6: error_injection --------------------------------------------------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 6 error_injection "the card stopped answering" 1
elif [ "$WRITES_BLOCKED" -eq 1 ]; then
    skip_step 6 error_injection "the volume is unknown (format failed)" 1
else
    maybe_reformat before-error_injection
    stop_if_infra
    if [ "$WRITES_BLOCKED" -eq 1 ]; then
        skip_step 6 error_injection "the volume is unknown (format failed)" 1
    else
        run_step 6 error_injection error_injection "$T_EI"
        post_step 6 1 1 1
        stop_if_infra
    fi
fi

# --- step 6b: capacity check, counterfeits only -------------------------------------------
if [ "$E_FAKE" != 1 ]; then
    skip_step 6b capacity "not a counterfeit" 0
elif [ "$WEDGED" -eq 1 ]; then
    skip_step 6b capacity "the card stopped answering" 1
elif [ "$WRITES_BLOCKED" -eq 1 ]; then
    skip_step 6b capacity "the volume is unknown (format failed)" 1
else
    maybe_reformat before-capacity
    stop_if_infra
    if [ "$WRITES_BLOCKED" -eq 1 ]; then
        skip_step 6b capacity "the volume is unknown (format failed)" 1
    else
        run_step 6b capacity capacity "$CAPACITY_TIMEOUT"
        post_step 6b 1 1 0
        stop_if_infra
        NEEDS_REFORMAT=1; REFORMAT_BEFORE_7=1   # destructive: a reformat always follows, before step 7
    fi
fi

# --- step 7: closing identify -------------------------------------------------------------
if [ "$WEDGED" -eq 1 ]; then
    skip_step 7 identify-closing "the card stopped answering" 0
else
    if [ "$REFORMAT_BEFORE_7" -eq 1 ] && [ "$WRITES_BLOCKED" -eq 0 ]; then
        REFORMAT_N=$((REFORMAT_N + 1))
        say "  reformatting before the closing identify (the capacity check is destructive)"
        do_format "rf$REFORMAT_N" reformat-before-closing
        stop_if_infra
    fi
    run_step 7 identify-closing identify "$IDENTIFY_TIMEOUT"
    post_step 7 0 0 0
    stop_if_infra
fi

if [ "$WEDGED" -eq 1 ]; then
    finish $EX_WEDGED "DONE WITH SKIPS: the card stopped answering; remaining steps were skipped and recorded"
fi
finish $EX_DONE "DONE: every step ran or was skipped by scope"
