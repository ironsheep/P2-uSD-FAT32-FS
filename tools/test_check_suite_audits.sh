#!/bin/bash
#
# test_check_suite_audits.sh -- the suite-audit gate's states and exit codes, proved on a throwaway git repository.
#
# Usage:  tools/test_check_suite_audits.sh
#
# It never touches the real tree. Each case builds a scratch project in a temp directory (a copy of the gate, a stub
# run_regression.sh holding a SUITES array, a git repository of placeholder sources, a ledger written for the case), and
# runs the copied gate there. The real ledger is not read.
#
# Cases:
#   states      one project shows CLEAN, CLEAN after a later commit (counts of lines added and removed shown),
#               CLEAN after an uncommitted edit, PARTIAL (adversarial not clean; adversarial missing), NEVER, the later
#               of two clean commits being the one the counts are taken from, a framework file and an apparatus program;
#               the roster is read from the stub (commented lines and lines after TOTAL_SUITES are ignored); exit 1
#   re-audit    a further clean pair leaves the states as they were
#   pass        a project whose every file is CLEAN exits 0
#   --sheet     a sheet naming an edited CLEAN suite exits 0; naming only CLEAN files exits 0; one naming an apparatus program;
#               one naming nothing; an unreadable sheet exits 2; a suite named only below the first DONE or WITHDRAWN
#               block is not judged; a suite brings the framework in;
#               a SURVEY RUN block's suites are listed SURVEY and not judged, run through run_regression.sh only
#               (run_test.sh or no runner fails), judged when also named outside the block, the block ending at
#               the next heading of its level; smoke with run_test.sh anywhere on a line is refused; catalog_pass.sh brings in what its
#               --list-binaries prints (exit 2 when that cannot be read) and run_apparatus.sh every apparatus program;
#               a program brings in the objects it reaches through OBJ lines, transitively, the driver excepted
#               the --only list is read quoted, with trailing punctuation, twice on a line and across a backslash
#               continuation, and a list that is not a name refuses the sheet; a line with no --only (--flags, a bare
#               sweep, --include-format) is judged as the whole roster, and --compile-only, --reformat-only and --help
#               are not; a --set line is judged as that run set's suites from the runner's _run_set_suites() (a set A
#               suite not CLEAN refuses a --set A line, a set B one does not; set C with --include-format is its
#               opt-in suites), and the sheet is refused for --set with --only, --layer or --flags, no set, a set
#               other than A, B or C, set C without --include-format, a runner with no run sets, and a set list
#               naming no roster suite
#   look-alikes a PSN the look-alike table gives a mark must be on a line that holds the mark (any case, bare or with $ and
#               underscore); a card whose mark is not recorded refuses the sheet; a fence, a command line, a path, a longer
#               word and a line below the first DONE block are not read; an unreadable plan or a plan with no table is exit 2
#   undeclared  a sheet naming a program that prints the totals line and never declares (a diagnostic, or a suite, also
#               when named in a survey block) is refused, naming it; one that declares, one that only mentions the
#               call in a comment, and an apparatus probe pass that rule; a diagnostic with no roster row is covered when
#               the sheet names its stem (a sealed .bin path, a path), and a { }, {{ }} or multi-line block comment
#               hides a declareSuite() or a ShowTestEndCounts()
#   apparatus   a visit with a bench line and no green apparatus stamp for the framework as it is now (none, stale, red)
#               is refused, naming the state and its first bench line, unless some bench line of it is run_apparatus.sh
#               with no --only, first, last or between others; only run_apparatus.sh --only lines, or none, is refused;
#               a green stamp accepts a visit with no apparatus line; a visit with no bench line is not judged
#   sealed src  a --download-only binary is judged on the source its seal's manifest gives it (a roster file), and
#               refused when the source is none the gate judges, the row or the manifest is missing, or the source
#               prints the totals and never declares
#   release     a binary built from a release tree is placed, listed RELEASE and left out of the counts when its path
#               is a sealable program of its tag and its content names the tag at the pinned commit with the tag's
#               edits in order (a tag with no edits: no list); refused, the condition named, for a program not on the
#               list, a tag the JSON lacks, another commit, a missing, shortened, reordered or surplus edit list,
#               another tag, a content that is no tag, a path or a place that differs only by case, and a file named
#               as a suite; a JSON that is missing or does not parse is exit 2, and is not read without a release row
#   --diff      prints the diff since the latest audit commit; a file with no audit exits 1
#   confirm     a confirm row never changes a state: a pair with or without one is CLEAN, and a confirm with no
#               pair is PARTIAL
#   faults      a malformed ledger row and a commit git cannot resolve each exit 2; so do bad options
#   portability the gate and this test hold none of the constructs bash 3.2 lacks
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
# The fixture projects take the project's own source scope, read the one way every tool reads it.
. "$HERE/lib_scope.sh" || { echo "cannot source $HERE/lib_scope.sh"; exit 2; }
scope_load "$REAL_ROOT" || exit 2
W="$(mktemp -d "${TMPDIR:-/tmp}/suite_audits_test.XXXXXX")"
trap 'rm -rf "$W"' EXIT

export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
TAB="$(printf '\t')"
SD=src/regression-tests

. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }
# expect_line <name> <output> <state> <file-fragment> <detail-fragment>: one output line starts with the state and
# names the file, and its detail holds the fragment
expect_line() {
    local line
    line=$(printf '%s\n' "$2" | grep -E "^$3 +.*$4" | head -1)
    if [ -z "$line" ]; then bad "$1: no $3 line for $4 in: $(printf '%s' "$2" | head -c 1500)"; return; fi
    case "$line" in *"$5"*) ok ;; *) bad "$1: line [$line] lacks [$5]" ;; esac
}

# --- the scratch project ------------------------------------------------------------------------
# new_proj <dir>
new_proj() {
    local p="$1"
    mkdir -p "$p/tools" "$p/$SD/apparatus" "$p/DOCs"
    cp "$REAL_ROOT/tools/check_suite_audits.sh" "$p/tools/check_suite_audits.sh"
    chmod +x "$p/tools/check_suite_audits.sh"
    # --sheet sources the scope and cap-record libs, which read the scope conf and cksum the gate's checker and its lib
    cp "$REAL_ROOT/tools/lib_scope.sh" "$REAL_ROOT/tools/lib_cap_record.sh" \
       "$REAL_ROOT/tools/check_debug_cap.sh" "$REAL_ROOT/tools/lib_timeout.sh" "$p/tools/"
    # --sheet reads the framework's proof through the verdict library (rv_framework_digest, rv_apparatus_status)
    cp "$REAL_ROOT/tools/lib_verdict.sh" "$p/tools/"
    mkdir -p "$p/.claude" "$p/DOCs/Plans"
    # the look-alike table --sheet reads (the same shape as DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md section 3)
    printf '%s\n' '| Look-alikes | Card | Mark | Source |' '|---|---|---|---|' \
        '| Lexar Silver Plus 128 GB | `$300E_D10C` | VIOLET | t |' '| | `$300E_D3B0` | UNMARKED | t |' \
        '| PNY 16 GB | `$01CD_5CF5` | UNMARKED (the first of the pair) | t |' '| | `$DADB_EF2C` | VIOLET | t |' \
        '| Cloudisk 2 GB | `$0000_1680` (SDSC), `$0001_9B39` | mark not recorded | - |' '' 'after the table' \
        > "$p/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
    echo "SOURCE_SHA_SCOPE=${SOURCE_SCOPE[*]}" > "$p/.claude/baton-flip.conf"
    : > "$p/tools/suite_audit_ledger.tsv"
    ( cd "$p" && git init -q . )
}
# put_file <dir> <relpath> <n>: a placeholder source of n lines
put_file() {
    local i=0
    mkdir -p "$(dirname "$1/$2")"
    : > "$1/$2"
    while [ "$i" -lt "$3" ]; do echo "' line $i of $2" >> "$1/$2"; i=$((i + 1)); done
}
# commit_all <dir> -> the new commit's full sha
commit_all() {
    ( cd "$1" && git add -A . && git commit -q -m "$2" && git rev-parse HEAD )
}
# row <dir> <file> <kind> <commit> <outcome>
row() {
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$2" "$3" "$4" "DOCs/audit-$3.md" "$5" "test row" >> "$1/tools/suite_audit_ledger.tsv"
}
# seal_manifest <dir> <sheet>: the manifest of the seal the sheet downloads from (tools/logs/seal/t/manifest.tsv), with a
# row for every <NNNN>/<name>.bin the sheet names, its src the program of that name that the project holds. Cases that
# test the manifest itself set MANIFEST_AS_WRITTEN=1 and write their own.
seal_manifest() {
    local d="$1" m b f n c s
    m="$d/tools/logs/seal/t/manifest.tsv"
    mkdir -p "$(dirname "$m")"
    printf '# seal head=0 scope=0 pnut=v0 dirty=0 gate=single-driver made=0\n# file\tmd5\tclock_hz\tdefines\tsrc\tcontent\n' > "$m"
    for b in $(grep -o 'logs/seal/t/[0-9]*/[A-Za-z0-9_]*\.bin' "$2" | sort -u); do
        f="${b#logs/seal/t/}"; n="${f##*/}"; n="${n%.bin}"; s="$SD/$n.spin2"
        for c in "$SD/$n.spin2" "$SD/apparatus/$n.spin2" "diagnostic-tests/$n.spin2" "src/UTILS/$n.spin2"; do
            if [ -f "$d/$c" ]; then s="$c"; break; fi
        done
        printf '%s\t%s\t1\t-\t%s\t-\n' "$f" "$SEAL_PIN" "$s" >> "$m"
    done
}
# cap_fixture <dir> <sheet>: the recorded DEBUG-data gate pass a --sheet run needs, written with the lib's own cap_key at
# the scratch repository's scope commit, as the gate computes it: ALL-SUITES, and one record per suite file the sheet
# names. CAP_MODE=none writes none; CAP_MODE=stale writes them keyed at another scope commit.
cap_fixture() {
    local d="$1" sheet="$2" sha s
    rm -rf "$d/tools/logs/pre_flip_debug_cap"
    # a pass is only recorded at a clean scope: whatever the case left in the scope is committed first
    ( cd "$d" && git add -A src; [ ! -d diagnostic-tests ] || git add -A diagnostic-tests; git diff --cached --quiet || git commit -q -m "scope for the cap record" )
    [ "${CAP_MODE:-}" = none ] && return 0
    sha=$( . "$d/tools/lib_cap_record.sh"; CAP_ROOT="$d"; cap_scope_sha "${SOURCE_SCOPE[@]}" )
    [ "${CAP_MODE:-}" = stale ] && sha=0000000000000000000000000000000000000000
    (
        . "$d/tools/lib_cap_record.sh"
        CAP_ROOT="$d"
        cap_key "$d/tools" "$sha"
        cap_record_write "$d/tools" ALL-SUITES
        for s in $(grep -o 'SD_RT_[a-z0-9_]*_tests\.spin2' "$sheet" | sort -u); do cap_record_write "$d/tools" "$s"; done
    )
}
# app_fixture <dir>: the apparatus stamp a --sheet run reads (tools/logs/apparatus_green.txt), written with the verdict
# library's own functions for the scratch project's framework digest as it is now: green. APP_MODE=none writes none,
# APP_MODE=stale writes a green stamp for another digest, APP_MODE=red a red one for this digest.
app_fixture() {
    local d="$1" dg
    rm -f "$d/tools/logs/apparatus_green.txt"
    [ "${APP_MODE:-}" = none ] && return 0
    mkdir -p "$d/tools/logs"
    dg=$( . "$d/tools/lib_verdict.sh"; rv_framework_digest "$d" )
    [ "${APP_MODE:-}" = stale ] && dg=00000000000000000000000000000000
    ( . "$d/tools/lib_verdict.sh"; rv_apparatus_write_stamp "$d/tools/logs/apparatus_green.txt" "$dg" "$([ "${APP_MODE:-}" = red ] && echo red || echo green)" )
}
# run_gate <dir> [args...]: prints the output, sets RC
run_gate() {
    local d="$1"; shift
    if [ "${1:-}" = --sheet ] && [ -f "${2:-}" ]; then
        cap_fixture "$d" "$2"
        app_fixture "$d"
    fi
    # A --sheet case written to test what the gate judges (suites, surveys, --only lists) is run with its bench runner
    # lines sealed, as every sendable sheet's are: seal_sheet rewrites the file in place. The sealed rule's own cases
    # set SEAL_AS_WRITTEN=1 and run the sheet as written.
    if [ "${1:-}" = --sheet ] && [ -z "${SEAL_AS_WRITTEN:-}" ] && [ -f "${2:-}" ]; then
        seal_sheet "$2"
    fi
    if [ "${1:-}" = --sheet ] && [ -z "${MANIFEST_AS_WRITTEN:-}" ] && [ -f "${2:-}" ]; then
        seal_manifest "$d" "$2"
    fi
    OUT=$( cd "$d" && ./tools/check_suite_audits.sh "$@" 2>&1 )
    RC=$?
}

# seal_sheet <sheet>: the sheet with every runner written as a path (./ or tools/) running from one seal the sheet pins:
# a pin row first, and --manifest/--manifest-md5 (run_test.sh: --download-only of a sealed binary) after each runner's
# name. Done once per file.
SEAL_PIN=0123456789abcdef0123456789abcdef
seal_sheet() {
    grep -q "^| \`logs/seal/t/manifest.tsv\` |" "$1" && return 0
    {
        printf '| `logs/seal/t/manifest.tsv` | `%s` |\n' "$SEAL_PIN"
        sed -E \
            -e "s#((\\./|tools/)(run_regression|run_apparatus|seed_campaign|catalog_pass|run_shipped_programs)\\.sh)#\\1 --manifest logs/seal/t/manifest.tsv --manifest-md5 $SEAL_PIN#g" \
            -e "s#((\\./|tools/)run_test\\.sh)(.*[ /])([A-Za-z0-9_]+)\\.spin2#\\1 --download-only logs/seal/t/0001/\\4.bin --expect-md5 $SEAL_PIN --manifest-md5 $SEAL_PIN\\3\\4.spin2#" \
            -e "/--download-only/!s#((\\./|tools/)run_test\\.sh)#\\1 --download-only logs/seal/t/0001/x.bin --expect-md5 $SEAL_PIN --manifest-md5 $SEAL_PIN#g" \
            "$1"
    } > "$1.sealed" && mv "$1.sealed" "$1"
}

# the stub roster: only the SUITES array is read; the comment and the tail must be ignored
write_roster() {  # write_roster <dir> <suite-name>...
    local d="$1" s; shift
    {
        echo '#!/bin/bash'
        echo '# "SD_RT_commented_tests.spin2:60" is a comment and is not a suite'
        echo 'SUITES=('
        echo "    \"$1.spin2:120\""
        shift
        echo ')'
        for s in "$@"; do
            echo 'SUITES+=('
            echo "    # a comment inside the block"
            echo "    \"$s.spin2:240\"   # trailing remark"
            echo ')'
        done
        echo 'TOTAL_SUITES=${#SUITES[@]}'
        echo '    "SD_RT_after_tests.spin2:1"'
    } > "$d/tools/run_regression.sh"
}

# ================================================================================================
# Project 1: every state
# ================================================================================================
P1="$W/p1"
new_proj "$P1"
for n in aaa bbb ccc ddd eee fff ggg hhh; do put_file "$P1" "$SD/SD_RT_${n}_tests.spin2" 10; done
put_file "$P1" "$SD/isp_rt_fw.spin2" 10
put_file "$P1" "$SD/apparatus/RT_apparatus_app.spin2" 10
write_roster "$P1" SD_RT_aaa_tests SD_RT_bbb_tests SD_RT_ccc_tests SD_RT_ddd_tests SD_RT_eee_tests SD_RT_fff_tests SD_RT_ggg_tests SD_RT_hhh_tests
C1=$(commit_all "$P1" one)

# bbb changes in a second commit: 3 lines added, 1 removed
printf "' added a\n' added b\n' added c\n" >> "$P1/$SD/SD_RT_bbb_tests.spin2"
# remove the first line of bbb (one line removed) by rewriting through tail
tail -n +2 "$P1/$SD/SD_RT_bbb_tests.spin2" > "$P1/bbb.new" && mv "$P1/bbb.new" "$P1/$SD/SD_RT_bbb_tests.spin2"
# ggg changes between the two commits too, so the later audit commit is the one that counts
printf "' ggg grew\n" >> "$P1/$SD/SD_RT_ggg_tests.spin2"
C2=$(commit_all "$P1" two)

# hhh: audited clean at C2, then edited and NOT committed
# (its edit is made below, after the rows)

A=$SD/SD_RT_aaa_tests.spin2; B=$SD/SD_RT_bbb_tests.spin2; Cc=$SD/SD_RT_ccc_tests.spin2; D=$SD/SD_RT_ddd_tests.spin2
E=$SD/SD_RT_eee_tests.spin2; G=$SD/SD_RT_ggg_tests.spin2; H=$SD/SD_RT_hhh_tests.spin2
FW=$SD/isp_rt_fw.spin2

row "$P1" "$A" deep        "$C2" clean
row "$P1" "$A" adversarial "$C2" clean                   # CLEAN
row "$P1" "$B" deep        "$C1" clean
row "$P1" "$B" adversarial "$C1" clean                   # CLEAN, +3 -1 since C1
row "$P1" "$Cc" deep        "$C2" clean
row "$P1" "$Cc" adversarial "$C2" clean                  # CLEAN (ccc never changed after C1)
row "$P1" "$D" deep        "$C2" clean
row "$P1" "$D" adversarial "$C2" findings-open           # PARTIAL: adversarial not clean
row "$P1" "$E" deep        "$C2" clean                   # PARTIAL: adversarial missing
row "$P1" "$G" deep        "$C1" clean
row "$P1" "$G" adversarial "$C2" clean                   # CLEAN: judged against C2, the later of the two
row "$P1" "$H" deep        "$C2" clean
row "$P1" "$H" adversarial "$C2" clean                   # CLEAN through an uncommitted edit
row "$P1" "$FW" deep        "$C2" clean
row "$P1" "$FW" adversarial "$C2" clean                  # CLEAN framework file
echo "' uncommitted edit" >> "$P1/$H"

run_gate "$P1"
OUT1="$OUT"; RC1=$RC
expect_eq    "states: exit code is 1 when anything is not CLEAN" "$RC1" "1"
expect_has   "states: roster count" "$OUT1" "roster: 8 suites"
expect_line  "states: aaa CLEAN" "$OUT1" CLEAN   "SD_RT_aaa_tests" "unchanged since"
expect_line  "states: bbb CLEAN after a later commit, with counts" "$OUT1" CLEAN   "SD_RT_bbb_tests" "+3 -1 lines since"
expect_line  "states: ccc CLEAN" "$OUT1" CLEAN   "SD_RT_ccc_tests" "unchanged since"
expect_line  "states: ddd PARTIAL (adversarial open)" "$OUT1" PARTIAL "SD_RT_ddd_tests" "adversarial=findings-open"
expect_line  "states: eee PARTIAL (adversarial missing)" "$OUT1" PARTIAL "SD_RT_eee_tests" "adversarial=none"
expect_line  "states: fff NEVER" "$OUT1" NEVER   "SD_RT_fff_tests" "no audit on record"
expect_line  "states: ggg CLEAN against the later commit" "$OUT1" CLEAN   "SD_RT_ggg_tests" "unchanged since"
expect_line  "states: hhh CLEAN through an uncommitted edit" "$OUT1" CLEAN   "SD_RT_hhh_tests" "+1 -0 lines since"
expect_line  "states: framework file CLEAN" "$OUT1" CLEAN   "isp_rt_fw" "unchanged since"
expect_line  "states: apparatus program NEVER" "$OUT1" NEVER   "RT_apparatus_app" "no audit on record"
expect_has   "states: counts" "$OUT1" "CLEAN 6   PARTIAL 2   NEVER 2"
expect_has   "states: verdict" "$OUT1" "RESULT: FAIL"
expect_lacks "states: a commented suite is not read" "$OUT1" "commented"
expect_lacks "states: a line after TOTAL_SUITES is not read" "$OUT1" "SD_RT_after"

# ---- a further clean pair at the current commit leaves the states as they were --------------------
C3=$(commit_all "$P1" three)
row "$P1" "$B" deep        "$C3" clean
row "$P1" "$B" adversarial "$C3" clean
row "$P1" "$H" deep        "$C3" clean
row "$P1" "$H" adversarial "$C3" clean
run_gate "$P1"
expect_line  "re-audit: bbb CLEAN, counted from the new pair" "$OUT" CLEAN "SD_RT_bbb_tests" "unchanged since"
expect_line  "re-audit: hhh CLEAN, counted from the new pair" "$OUT" CLEAN "SD_RT_hhh_tests" "unchanged since"
expect_has   "re-audit: counts" "$OUT" "CLEAN 6   PARTIAL 2   NEVER 2"

# ================================================================================================
# Project 2: everything CLEAN -> exit 0
# ================================================================================================
P2="$W/p2"
new_proj "$P2"
put_file "$P2" "$SD/SD_RT_one_tests.spin2" 5
put_file "$P2" "$SD/SD_RT_two_tests.spin2" 5
put_file "$P2" "$SD/isp_rt_fw.spin2" 5
put_file "$P2" "$SD/apparatus/RT_apparatus_app.spin2" 5
write_roster "$P2" SD_RT_one_tests SD_RT_two_tests
K1=$(commit_all "$P2" one)
for f in "$SD/SD_RT_one_tests.spin2" "$SD/SD_RT_two_tests.spin2" "$SD/isp_rt_fw.spin2" "$SD/apparatus/RT_apparatus_app.spin2"; do
    row "$P2" "$f" deep "$K1" clean
    row "$P2" "$f" adversarial "$K1" clean
done
run_gate "$P2"
expect_eq   "pass: exit 0 when every file is CLEAN" "$RC" "0"
expect_has  "pass: counts" "$OUT" "CLEAN 4   PARTIAL 0   NEVER 0"
expect_has  "pass: verdict" "$OUT" "RESULT: PASS"

# a short commit name in the ledger works the same
P2B="$W/p2b"
cp -R "$P2" "$P2B"
: > "$P2B/tools/suite_audit_ledger.tsv"
SHORT=$(cd "$P2B" && git rev-parse --short=7 HEAD)
for f in "$SD/SD_RT_one_tests.spin2" "$SD/SD_RT_two_tests.spin2" "$SD/isp_rt_fw.spin2" "$SD/apparatus/RT_apparatus_app.spin2"; do
    row "$P2B" "$f" deep "$SHORT" clean
    row "$P2B" "$f" adversarial "$SHORT" clean
done
run_gate "$P2B"
expect_eq   "pass: a short commit name resolves" "$RC" "0"

# ================================================================================================
# --sheet
# ================================================================================================
printf 'step 1: run %s then %s\n' "SD_RT_aaa_tests.spin2" "SD_RT_bbb_tests.spin2" > "$W/sheet_edited.md"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\nlog SD_RT_aaa_tests_261120.log\n' > "$W/sheet_clean.md"
printf 'the identify utility only; no suite\n' > "$W/sheet_none.md"
printf 'run RT_apparatus_app.spin2 and SD_RT_one_tests.spin2\n' > "$W/sheet_app.md"
printf 'run SD_RT_fff_tests.spin2\n' > "$W/sheet_never.md"

# the state of P1 at the head: aaa CLEAN, bbb CLEAN -- edit bbb after its pair; it stays CLEAN
echo "' edited again" >> "$P1/$B"
run_gate "$P1" --sheet "$W/sheet_edited.md"
expect_eq    "sheet: an edited CLEAN suite passes the sheet" "$RC" "0"
expect_line  "sheet: bbb CLEAN with its counts" "$OUT" CLEAN "SD_RT_bbb_tests" "+1 -0 lines since"
expect_line  "sheet: aaa CLEAN" "$OUT" CLEAN "SD_RT_aaa_tests" "unchanged since"
expect_has   "sheet: verdict" "$OUT" "RESULT: PASS -- all 3 CLEAN"
expect_lacks "sheet: a suite the sheet does not name is not listed" "$OUT" "SD_RT_ccc_tests"
expect_line  "sheet: a sheet naming a suite is judged on the framework too" "$OUT" CLEAN "isp_rt_fw" "unchanged since"

run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_eq    "sheet: only CLEAN files passes" "$RC" "0"

# the look-alike rule: a PSN with a recorded mark needs that mark on its line, a PSN whose mark is not recorded goes on
# no sheet, and a fence, a command line and a path are not card-naming lines
SUITE_LINE='step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2'
printf '%s\nSeat the Lexar Silver Plus 128 GB `$300E_D10C`.\n' "$SUITE_LINE" > "$W/sheet_la_nomark.md"
run_gate "$P1" --sheet "$W/sheet_la_nomark.md"
expect_eq    "look-alikes: a PSN without its mark refuses the sheet" "$RC" "1"
expect_has   "look-alikes: the line and the mark it lacks are shown" "$OUT" "\$300ED10C is VIOLET"
printf '%s\nSeat the Lexar Silver Plus 128 GB (VIOLET) `$300E_D10C`.\n' "$SUITE_LINE" > "$W/sheet_la_mark.md"
run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: a PSN with its mark passes" "$RC" "0"
printf '%s\nSeat the PNY 16 GB 01cd5cf5 (violet).\n' "$SUITE_LINE" > "$W/sheet_la_wrong.md"
run_gate "$P1" --sheet "$W/sheet_la_wrong.md"
expect_eq    "look-alikes: another card's mark does not count, and a bare lower-case PSN is read" "$RC" "1"
printf '%s\nSeat the Cloudisk 2 GB `$0001_9B39` (unmarked).\n' "$SUITE_LINE" > "$W/sheet_la_none.md"
run_gate "$P1" --sheet "$W/sheet_la_none.md"
expect_eq    "look-alikes: a card whose mark is not recorded refuses the sheet whatever the line says" "$RC" "1"
expect_has   "look-alikes: the refusal says the mark is not recorded" "$OUT" "has no mark recorded"
printf '%s\n```\ncard $300ED10C\n```\ncd tools/logs && ls 300ED10C\nlogs under tools/logs/catalog/300ED10C/ and SD300ED10Cx\n' "$SUITE_LINE" > "$W/sheet_la_skips.md"
run_gate "$P1" --sheet "$W/sheet_la_skips.md"
expect_eq    "look-alikes: a fence, a command line, a path and a longer word are not card-naming lines" "$RC" "0"
printf '%s\n# DONE\nold `$300E_D10C`\n' "$SUITE_LINE" > "$W/sheet_la_done.md"
run_gate "$P1" --sheet "$W/sheet_la_done.md"
expect_eq    "look-alikes: a line below the first DONE block is not read" "$RC" "0"
mv "$P1/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md" "$W/plan_kept.md"
run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: an unreadable plan is exit 2, never a pass" "$RC" "2"
printf 'no table here\n' > "$P1/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: a plan with no table is exit 2" "$RC" "2"
mv "$W/plan_kept.md" "$P1/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"

# the mark must stand next to its own PSN, not negated, and a line that excludes the card from the visit names nothing
# la <name> <want-rc> <line>...: a sheet of the suite line and the lines, judged
la() {
    local name="$1" want="$2"; shift 2
    { printf '%s\n' "$SUITE_LINE"; printf '%s\n' "$@"; } > "$W/sheet_la_t.md"
    run_gate "$P1" --sheet "$W/sheet_la_t.md"
    expect_eq    "look-alikes: $name" "$RC" "$want"
}
la "two cards with their marks swapped are refused" 1 'Seat Lexar `$300E_D10C` unmarked and `$300E_D3B0` violet.'
la "a negated mark is not the mark" 1 'Seat Lexar `$300E_D10C` (not violet).'
la "a mark of the first clause is not the second card's" 1 'Seat Cloudisk violet; the Lexar `$300E_D10C` too.'
la "a mark in an earlier sentence is not next to the PSN" 1 'Seat Lexar. Violet is the colour of the other one. `$300E_D10C`'
la "each card with its own mark passes" 0 'Seat the Lexar `$300E_D10C` violet and the Lexar `$300E_D3B0` unmarked.'
la "a mark before its PSN passes" 0 'Seat the violet Lexar `$300E_D10C` and the unmarked Lexar `$300E_D3B0`.'
la "a table row with the mark in its cell passes" 0 '| 1 | Lexar | `$300E_D10C` (violet) | ok |'
la "a negated other mark beside the right one passes" 0 'Seat the Lexar `$300E_D3B0` (unmarked, not violet).'
la "a mark with a negating prefix is not the mark" 1 'Seat the Lexar `$300E_D10C` (un-violet).'
printf '%s\n```\nseat `$300E_D10C` with no mark\nnever closed\n' "$SUITE_LINE" > "$W/sheet_la_open.md"
run_gate "$P1" --sheet "$W/sheet_la_open.md"
expect_eq    "look-alikes: an unclosed fence refuses the sheet" "$RC" "1"
expect_has   "look-alikes: and says where it opened" "$OUT" "never closed"
printf '%s\n~~~\ncard `$300E_D10C`\n~~~\n' "$SUITE_LINE" > "$W/sheet_la_tilde.md"
run_gate "$P1" --sheet "$W/sheet_la_tilde.md"
expect_eq    "look-alikes: a ~~~ fence hides its lines" "$RC" "0"
printf '%s\n~~~\ncard `$300E_D10C`\n' "$SUITE_LINE" > "$W/sheet_la_tilde_open.md"
run_gate "$P1" --sheet "$W/sheet_la_tilde_open.md"
expect_eq    "look-alikes: an unclosed ~~~ fence refuses the sheet" "$RC" "1"
printf '%s\n```\n~~~\n```\n' "$SUITE_LINE" > "$W/sheet_la_mixed.md"
run_gate "$P1" --sheet "$W/sheet_la_mixed.md"
expect_eq    "look-alikes: a tilde fence line inside a backtick fence is text, and the fence closes" "$RC" "0"
la "a line indented four spaces is judged as prose" 1 '    Seat the Lexar `$300E_D10C` here.'
la "a 4-digit tail names the card" 1 'Seat the Lexar D10C.'
la "a 4-digit tail with its mark passes" 0 'Seat the Lexar D10C (violet).'
la "a tail of digits only is a number without the dollar" 0 'The card reads 1680 bytes a second.'
la "a tail of digits with the dollar names the card" 1 'Seat the Cloudisk $1680.'
la "a tail after an ellipsis names the card" 1 'Seat the Lexar ...D3B0.'
la "PSN glued to the dollar names the card" 1 'Seat the Lexar PSN$300E_D10C.'
la "PSN glued to the dollar, with its mark, passes" 0 'Seat the Lexar PSN$300E_D10C violet.'
la "PSN and a space names the card" 1 'Seat the Lexar PSN 300ED10C.'
la "0x form names the card" 1 'Seat the Lexar 0x300ED10C.'
la "0x form with its mark passes" 0 'Seat the Lexar 0x300ED10C violet.'
la "a hyphen-split PSN names the card" 1 'Seat the Lexar 300E-D10C.'
la "a space-split PSN names the card" 1 'Seat the Lexar 300E D10C.'
la "a space-split PSN with its mark passes" 0 'Seat the Lexar 300E D10C (violet).'
la "an excluded card, not in the visit" 0 'Seat the Lexar `$300E_D10C` violet. `$300E_D3B0` is not in this visit.'
la "an excluded card, never seated" 0 '`$300E_D3B0` is never seated.'
la "an excluded card, not seated" 0 'The Lexar `$300E_D3B0` is not seated.'
la "an excluded card, do not seat" 0 'Do not seat the Lexar `$300E_D3B0`.'
la "an unrecorded card that is not in the visit" 0 'The Cloudisk `$0001_9B39` is not in this visit.'
la "an exclusion in one clause does not cover a card of the next" 1 '`$300E_D3B0` is not in this visit; seat the Lexar `$300E_D10C`.'
la "not unmarked is not an exclusion" 1 'The Lexar `$300E_D3B0` is not unmarked.'
# a table row is judged by its cells, and the prose window is six words
la "a table row with the mark in another cell, before the PSN, passes" 0 '| V | 5 | violet, Gigastone Camera Plus 64 GB | `$300E_D10C` | ID, VS |'
la "a table row with the mark in another cell, after the PSN, passes" 0 '| 3 | `$300E_D10C` | Lexar Silver Plus 128 GB | violet | ID, VS |'
la "a table row with the other card's mark in its cells is refused" 1 '| 3 | `$300E_D10C` | Lexar Silver Plus 128 GB | unmarked | ID, VS |'
la "a table row with no mark is refused" 1 '| 3 | `$300E_D10C` | Lexar Silver Plus 128 GB | ID, VS |'
la "a table row naming two look-alikes is judged by nearness" 1 '| 3 | `$300E_D10C` | `$300E_D3B0` | violet | ID |'
la "a table row naming two look-alikes, each with its mark beside it, passes" 0 '| violet `$300E_D10C` | unmarked `$300E_D3B0` | ID |'
la "a table row naming two look-alikes with the marks swapped is refused" 1 '| violet `$300E_D3B0` | unmarked `$300E_D10C` | ID |'
la "the opposite mark of another noun, four words after the PSN, is not its mark" 0 'Seat the violet Lexar `$300E_D10C` in place of the unmarked card.'
la "the opposite mark after the PSN, with no card noun, is still its mark" 1 'Seat the violet Lexar `$300E_D10C` in place of the unmarked Lexar.'
la "the mark six words from the PSN counts" 0 'Seat the Lexar `$300E_D10C` as the one you see, the violet one.'
la "the mark eight words from the PSN does not" 1 'Seat the Lexar `$300E_D10C` as the card that you can see by now, violet.'
# an exclusion applies to the PSN it is said of
la "a not-used clause after a PSN does not exclude it" 1 'Seat the PNY 16 GB `$DADB_EF2C`, which was not used yesterday.'
la "a skip of another step does not exclude the PSN" 1 'Skip the power cycle and seat the Lexar `$300E_D10C`.'
la "an except of another step does not exclude the PSN" 1 'Run every step except step 6 on the Lexar `$300E_D10C`.'
la "a never-formatted card is not excluded" 1 'Seat the Lexar `$300E_D10C` with the card never formatted.'
la "a card that is not seated, said after a comma, is excluded" 0 'The Lexar `$300E_D3B0`, which is not seated.'
la "an excluding clause leading into the PSN excludes it" 0 'Run both, excluding the Lexar `$300E_D3B0`.'
la "an unmarked card that is not in this visit, said as written in the plan" 0 'The unmarked Lexar 16 GB `$300E_D3B0` is not in this visit.'
la "a do-not clause with another thought before the PSN does not exclude it" 1 'Do not seat anything yet but the Lexar `$300E_D10C`.'
# the look-alike plan is the project's; the self-test variable pair alone moves it
printf 'no table here\n' > "$W/other_plan.md"
LOOKALIKE_PLAN="$W/other_plan.md" run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: LOOKALIKE_PLAN in the environment is not read" "$RC" "0"
CHECK_SUITE_AUDITS_TEST_PLAN="$W/other_plan.md" run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: the test plan alone, without the self-test flag, is not read" "$RC" "0"
CHECK_SUITE_AUDITS_SELFTEST=1 CHECK_SUITE_AUDITS_TEST_PLAN="$W/other_plan.md" run_gate "$P1" --sheet "$W/sheet_la_mark.md"
expect_eq    "look-alikes: the self-test pair points the rule at another plan" "$RC" "2"

# the DEBUG-data gate record: a sheet is refused with none, and with one keyed at another scope commit
CAP_MODE=none run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_eq    "cap record: a sheet with no recorded gate pass is refused" "$RC" "1"
expect_has   "cap record: and says no pass is recorded" "$OUT" "no recorded DEBUG-data gate pass"
CAP_MODE=stale run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_eq    "cap record: a pass keyed at another scope commit is refused" "$RC" "1"
expect_has   "cap record: and says no pass is recorded" "$OUT" "no recorded DEBUG-data gate pass"
run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_eq    "cap record: a pass keyed as the gate keys it is accepted" "$RC" "0"

# the predecessor-heading rule: a sheet of crossing N needs the heading of crossing N-1 in the process-velocity audit
RETRO="$P1/DOCs/Analysis/PROCESS-VELOCITY-AUDIT-2026-11-12.md"
mkdir -p "$P1/DOCs/Analysis"
{ printf '# CROSSING 300 -- A TEST CROSSING\n'; cat "$W/sheet_clean.md"; } > "$W/sheet_cross.md"
printf '# Audit\n\n## Retrospective %s crossing 298\n' "—" > "$RETRO"
run_gate "$P1" --sheet "$W/sheet_cross.md"
expect_eq    "retrospective: a sheet whose previous crossing has none is refused" "$RC" "1"
expect_has   "retrospective: and names the crossing" "$OUT" "crossing 299 has no retrospective"
rm -f "$RETRO"
run_gate "$P1" --sheet "$W/sheet_cross.md"
expect_eq    "retrospective: an audit file that is absent refuses it too" "$RC" "1"
expect_has   "retrospective: and names the crossing" "$OUT" "crossing 299 has no retrospective"
printf '# Audit\n\n## Retrospective %s crossing 299\n' "—" > "$RETRO"
run_gate "$P1" --sheet "$W/sheet_cross.md"
expect_eq    "retrospective: a sheet whose previous crossing has one passes" "$RC" "0"
# the heading's dash is a hyphen, an en dash or an em dash, and text may follow the number; the number is exact
for dash in "-" "–"; do
    printf '# Audit\n\n## Retrospective %s crossing 299\n' "$dash" > "$RETRO"
    run_gate "$P1" --sheet "$W/sheet_cross.md"
    expect_eq "retrospective: the dash [$dash] is accepted" "$RC" "0"
done
printf '# Audit\n\n## Retrospective %s crossing 299 (the cards)\n' "—" > "$RETRO"
run_gate "$P1" --sheet "$W/sheet_cross.md"
expect_eq    "retrospective: text after the number is accepted" "$RC" "0"
printf '# Audit\n\n## Retrospective %s crossing 2990\n## Retrospective %s crossing 29\n' "—" "—" > "$RETRO"
run_gate "$P1" --sheet "$W/sheet_cross.md"
expect_eq    "retrospective: a longer or shorter number is not the crossing" "$RC" "1"
rm -f "$RETRO"
# a heading that names a crossing in another form is refused; no heading at all is not judged by this rule
for head in "# Crossing 300 -- lower case" "## CROSSING 300" "# CROSSING THREE HUNDRED" "# Round 16, crossing 300"; do
    { printf '%s\n' "$head"; cat "$W/sheet_clean.md"; } > "$W/sheet_badhead.md"
    run_gate "$P1" --sheet "$W/sheet_badhead.md"
    expect_eq  "retrospective: the heading [$head] is refused" "$RC" "1"
    expect_has "retrospective: and says it cannot be read" "$OUT" "not the form '# CROSSING <number> ...'"
done
run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_eq    "retrospective: a sheet with no crossing heading is not judged by the rule" "$RC" "0"
# only the visit being sent is read: a crossing heading below the first DONE block is not
{ cat "$W/sheet_clean.md"; printf '# DONE -- an earlier visit\n# CROSSING 300 -- old\n'; } > "$W/sheet_cross_done.md"
run_gate "$P1" --sheet "$W/sheet_cross_done.md"
expect_eq    "retrospective: a crossing heading below the first DONE block is not read" "$RC" "0"
{ cat "$W/sheet_clean.md"; printf '# (WITHDRAWN -- a plan\n# Crossing notes\n'; } > "$W/sheet_cross_wd.md"
run_gate "$P1" --sheet "$W/sheet_cross_wd.md"
expect_eq    "retrospective: nor one below a WITHDRAWN block" "$RC" "0"

# the sealed rule: every bench runner line runs from a seal whose md5 is the sheet's own preflight row. Each refusal is
# paired with the accepted sheet that differs from it by the one fault.
PINROW="| \`logs/seal/t/manifest.tsv\` | \`$SEAL_PIN\` |"
SEALED_RT="./run_test.sh --download-only logs/seal/t/0001/SD_RT_aaa_tests.bin --expect-md5 $SEAL_PIN --manifest-md5 $SEAL_PIN -t 60"
SEALED_RR="./run_regression.sh --only aaa --manifest logs/seal/t/manifest.tsv --manifest-md5 $SEAL_PIN"
printf '%s\nstep 1: `%s`\nstep 2: `%s`\n' "$PINROW" "$SEALED_RT" "$SEALED_RR" > "$W/sheet_sealed.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_sealed.md"
expect_eq    "sealed: a sheet whose runner lines run from its pinned seal passes" "$RC" "0"
printf '%s\nstep 1: `./run_regression.sh --only aaa`\n' "$PINROW" > "$W/sheet_unsealed_rr.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_unsealed_rr.md"
expect_eq    "sealed: a run_regression.sh line with no --manifest is refused" "$RC" "1"
expect_has   "sealed: and says it compiles on the bench" "$OUT" "run_regression.sh without --manifest compiles on the bench"
printf '%s\nstep 1: `./run_test.sh ../src/regression-tests/SD_RT_aaa_tests.spin2 -t 60`\n' "$PINROW" > "$W/sheet_unsealed_rt.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_unsealed_rt.md"
expect_eq    "sealed: a run_test.sh compile step is refused" "$RC" "1"
expect_has   "sealed: and says so" "$OUT" "run_test.sh without --download-only compiles on the bench"
printf '%s\nstep 1: `%s`\n' "$PINROW" "${SEALED_RR/$SEAL_PIN/ffffffffffffffffffffffffffffffff}" > "$W/sheet_sealed_wrong.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_sealed_wrong.md"
expect_eq    "sealed: a --manifest-md5 that is not the sheet's row is refused" "$RC" "1"
expect_has   "sealed: and names the row" "$OUT" "is not the preflight row of logs/seal/t/manifest.tsv"
printf 'step 1: `%s`\n' "$SEALED_RR" > "$W/sheet_sealed_nopin.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_sealed_nopin.md"
expect_eq    "sealed: a manifest the sheet has no preflight row for is refused" "$RC" "1"
expect_has   "sealed: and says the row is missing" "$OUT" "the sheet has no preflight row"
printf '%s\nstep 1: `./run_spi_sweep.sh ../src/regression-tests/SD_RT_aaa_tests.spin2`\n' "$PINROW" > "$W/sheet_sweep.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_sweep.md"
expect_eq    "sealed: a runner with no sealed path is refused" "$RC" "1"
expect_has   "sealed: and named" "$OUT" "run_spi_sweep.sh: no sealed path"
printf 'step 1: `./run_regression.sh --compile-only`\nstep 2: `./seed_campaign.sh --summary`\nstep 3: `./run_apparatus.sh --list`\nnote: `run_regression.sh` exits 20 on a refused card\n' > "$W/sheet_sealed_container.md"
SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_sealed_container.md"
expect_lacks "sealed: container and no-hardware forms, and prose, are not bench lines" "$OUT" "do not run from a seal"
run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_has   "sheet: one suite named once however often the sheet says it, plus the framework" "$OUT" "names 2 suite"
expect_has   "sheet: pass verdict" "$OUT" "RESULT: PASS"

# the framework's proof: a visit with a bench line needs a green apparatus stamp for the framework as it is now, or a full
# run_apparatus.sh as one of its bench lines, in any position. The clean sheet passes above on a green stamp (the run_gate
# default).
for m in none stale red; do
    APP_MODE=$m run_gate "$P1" --sheet "$W/sheet_clean.md"
    expect_eq    "apparatus: no green stamp ($m) and no apparatus line is refused" "$RC" "1"
    expect_has   "apparatus: and says why ($m)" "$OUT" "the framework is not proven ($m:"
    expect_has   "apparatus: and says a full apparatus run somewhere in the visit is what is needed ($m)" "$OUT" "Put a full apparatus run somewhere in the visit"
    expect_has   "apparatus: and shows the first bench line ($m)" "$OUT" "first bench line:"
done
run_gate "$P1" --sheet "$W/sheet_clean.md"
expect_lacks "apparatus: a green stamp and no apparatus line is accepted" "$OUT" "the framework is not proven"
printf 'step 1: `./run_apparatus.sh`\nstep 2: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n' > "$W/sheet_app_first.md"
APP_MODE=none run_gate "$P1" --sheet "$W/sheet_app_first.md"
expect_lacks "apparatus: a full run_apparatus.sh first is accepted with no stamp" "$OUT" "the framework is not proven"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\nstep 2: `./run_apparatus.sh`\n' > "$W/sheet_app_second.md"
for m in none stale red; do
    APP_MODE=$m run_gate "$P1" --sheet "$W/sheet_app_second.md"
    expect_lacks "apparatus: a full run_apparatus.sh as the last line is accepted with no green stamp ($m)" "$OUT" "the framework is not proven"
done
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\nstep 2: `./run_apparatus.sh --only RT_apparatus_app`\n' > "$W/sheet_app_last_only.md"
APP_MODE=red run_gate "$P1" --sheet "$W/sheet_app_last_only.md"
expect_eq    "apparatus: only a run_apparatus.sh --only as the last line is refused with a red stamp" "$RC" "1"
expect_has   "apparatus: and the suite is the first bench line shown" "$OUT" "first bench line: step 1: tools/run_test.sh"
printf 'step 1: `./run_apparatus.sh --only RT_apparatus_app`\nstep 2: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n' > "$W/sheet_app_only.md"
APP_MODE=none run_gate "$P1" --sheet "$W/sheet_app_only.md"
expect_eq    "apparatus: a run_apparatus.sh --only first is refused (it writes no stamp)" "$RC" "1"
expect_has   "apparatus: and says why" "$OUT" "the framework is not proven (none:"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\nstep 2: `./run_apparatus.sh --only RT_apparatus_app`\nstep 3: `./run_apparatus.sh`\n' > "$W/sheet_app_mixed.md"
APP_MODE=red run_gate "$P1" --sheet "$W/sheet_app_mixed.md"
expect_lacks "apparatus: a full run_apparatus.sh after an --only one is accepted (red stamp)" "$OUT" "the framework is not proven"
printf 'step 1: `./run_regression.sh --compile-only`\nnote: run_regression.sh is the runner\n' > "$W/sheet_app_container.md"
SEAL_AS_WRITTEN=1 APP_MODE=none run_gate "$P1" --sheet "$W/sheet_app_container.md"
expect_lacks "apparatus: a visit with no bench line is not judged" "$OUT" "the framework is not proven"

# the smoke suite runs only through run_regression.sh: a build without the register tier has no
# target-side card gate, so a sheet step that runs it through run_test.sh alone is refused
printf 'step 1: `./run_test.sh ../src/regression-tests/SD_RT_smoke_tests.spin2 -t 120`\n' > "$W/sheet_smoke_direct.md"
run_gate "$P1" --sheet "$W/sheet_smoke_direct.md"
expect_eq    "sheet: smoke through run_test.sh alone is refused" "$RC" "1"
printf 'step 1: `./run_regression.sh --only SD_RT_smoke_tests`\n' > "$W/sheet_smoke_runner.md"
run_gate "$P1" --sheet "$W/sheet_smoke_runner.md"
expect_lacks "sheet: smoke through run_regression.sh is not refused for it" "$OUT" "run_test.sh"

# an option between run_test.sh and the smoke file does not get it past the gate, in a survey block or out of one
printf 'step 1: `./run_test.sh -t 120 ../src/regression-tests/SD_RT_smoke_tests.spin2`\n' > "$W/sheet_smoke_option.md"
run_gate "$P1" --sheet "$W/sheet_smoke_option.md"
expect_eq    "sheet: smoke through run_test.sh with an option between is refused" "$RC" "1"
expect_has   "sheet: and says why" "$OUT" "through run_test.sh"
printf 'run SD_RT_aaa_tests\n\n#### Block S -- SURVEY RUN (evidence only)\n`./run_test.sh -t 120 SD_RT_smoke_tests.spin2`\n' > "$W/sheet_smoke_survey.md"
run_gate "$P1" --sheet "$W/sheet_smoke_survey.md"
expect_eq    "sheet: smoke through run_test.sh inside a survey block is refused too" "$RC" "1"

# a survey block: its suites are evidence, listed SURVEY, never judged; they run through run_regression.sh only
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n\n#### Block S -- SURVEY RUN (evidence only), the next batch\n`./run_regression.sh --only SD_RT_fff_tests`\n' > "$W/sheet_survey.md"
run_gate "$P1" --sheet "$W/sheet_survey.md"
expect_eq    "survey: a NEVER suite in a survey block run through run_regression.sh does not fail the sheet" "$RC" "0"
expect_line  "survey: it is listed as SURVEY with its audit state" "$OUT" SURVEY "SD_RT_fff_tests" "NEVER: no audit on record"
expect_has   "survey: the verdict counts only the judged files" "$OUT" "RESULT: PASS -- all 2 CLEAN"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n\n#### Block S -- SURVEY RUN (evidence only)\n`./run_test.sh ../src/regression-tests/SD_RT_fff_tests.spin2`\n' > "$W/sheet_survey_rt.md"
run_gate "$P1" --sheet "$W/sheet_survey_rt.md"
expect_eq    "survey: a survey suite run through run_test.sh fails the sheet" "$RC" "1"
expect_has   "survey: and says why" "$OUT" "through run_test.sh"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n\n#### Block S -- SURVEY RUN (evidence only)\nsuite SD_RT_fff_tests.spin2 goes last\n' > "$W/sheet_survey_norun.md"
run_gate "$P1" --sheet "$W/sheet_survey_norun.md"
expect_eq    "survey: a survey line naming a suite and no runner fails the sheet" "$RC" "1"
expect_has   "survey: and says why" "$OUT" "names a suite and no runner"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_fff_tests.spin2\n\n#### Block S -- SURVEY RUN (evidence only)\n`./run_regression.sh --only SD_RT_fff_tests`\n' > "$W/sheet_survey_both.md"
run_gate "$P1" --sheet "$W/sheet_survey_both.md"
expect_eq    "survey: a suite also named outside the block is judged, and fails when not CLEAN" "$RC" "1"
expect_line  "survey: it is judged as NEVER" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
expect_lacks "survey: and not listed as SURVEY" "$OUT" "SURVEY "
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_aaa_tests.spin2\n\n#### Block S -- SURVEY RUN (evidence only)\n`./run_regression.sh --include-format --only fff,ggg --log x.log`\n' > "$W/sheet_survey_short.md"
run_gate "$P1" --sheet "$W/sheet_survey_short.md"
expect_eq    "survey: --only short names in a survey block do not fail the sheet" "$RC" "0"
expect_line  "survey: each short name is listed as SURVEY" "$OUT" SURVEY "SD_RT_fff_tests" "NEVER: no audit on record"
expect_has   "survey: the second short name too" "$OUT" "SD_RT_ggg_tests"
printf 'step 1: `./run_regression.sh --only aaa,fff`\n' > "$W/sheet_only_main.md"
run_gate "$P1" --sheet "$W/sheet_only_main.md"
expect_eq    "sheet: --only short names outside a survey block are judged, and a NEVER one fails" "$RC" "1"
expect_line  "sheet: it is judged as NEVER" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf '#### Block S -- SURVEY RUN (evidence only)\n`./run_regression.sh --only SD_RT_aaa_tests`\n#### Block T -- the next block\n`./run_regression.sh --only SD_RT_fff_tests`\n' > "$W/sheet_survey_end.md"
run_gate "$P1" --sheet "$W/sheet_survey_end.md"
expect_eq    "survey: a block ends at the next heading of its level, and what follows is judged" "$RC" "1"
expect_line  "survey: the suite before it is SURVEY" "$OUT" SURVEY "SD_RT_aaa_tests" "CLEAN"
expect_line  "survey: the suite after it is judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"

# the --only parser fails closed: every form of the list is read, and one that cannot be read refuses the sheet
printf 'step 1: `./run_regression.sh --only "fff"`\n' > "$W/sheet_only_dq.md"
run_gate "$P1" --sheet "$W/sheet_only_dq.md"
expect_eq    "only: a double-quoted list is read" "$RC" "1"
expect_line  "only: and its suite judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf "step 1: ./run_regression.sh --only 'aaa,fff'\n" > "$W/sheet_only_sq.md"
run_gate "$P1" --sheet "$W/sheet_only_sq.md"
expect_eq    "only: a single-quoted list is read" "$RC" "1"
expect_line  "only: and its second suite judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf 'step 1: run it with ./run_regression.sh --only fff.\n' > "$W/sheet_only_dot.md"
run_gate "$P1" --sheet "$W/sheet_only_dot.md"
expect_eq    "only: a trailing period is stripped" "$RC" "1"
expect_line  "only: and the suite judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf 'step 1: (./run_regression.sh --only aaa,fff)\n' > "$W/sheet_only_paren.md"
run_gate "$P1" --sheet "$W/sheet_only_paren.md"
expect_eq    "only: a closing parenthesis is stripped" "$RC" "1"
expect_line  "only: and the suite judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf 'step 1: `./run_regression.sh --only aaa --only fff`\n' > "$W/sheet_only_two.md"
run_gate "$P1" --sheet "$W/sheet_only_two.md"
expect_eq    "only: two --only on a line are both judged" "$RC" "1"
expect_line  "only: the first" "$OUT" CLEAN "SD_RT_aaa_tests" "unchanged since"
expect_line  "only: the second" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf 'step 1: ./run_regression.sh --include-format \\\n    --only fff \\\n    --log x.log\n' > "$W/sheet_only_cont.md"
run_gate "$P1" --sheet "$W/sheet_only_cont.md"
expect_eq    "only: a list on a continuation line is read" "$RC" "1"
expect_line  "only: and its suite judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
printf 'step 1: ./run_regression.sh --only <word>\n' > "$W/sheet_only_bad.md"
run_gate "$P1" --sheet "$W/sheet_only_bad.md"
expect_eq    "only: a list that is not a name refuses the sheet" "$RC" "1"
expect_has   "only: and says which line" "$OUT" "[<word>] is not a suite name"
expect_has   "only: with the line" "$OUT" "step 1: ./run_regression.sh --manifest logs/seal/t/manifest.tsv --manifest-md5 $SEAL_PIN --only <word>"
printf 'step 1: ./run_regression.sh --only\n' > "$W/sheet_only_none.md"
run_gate "$P1" --sheet "$W/sheet_only_none.md"
expect_eq    "only: --only with no list refuses the sheet" "$RC" "1"
printf 'step 1: ./run_regression.sh --only "aaa,fff\n' > "$W/sheet_only_open.md"
run_gate "$P1" --sheet "$W/sheet_only_open.md"
expect_eq    "only: an unterminated quote refuses the sheet" "$RC" "1"

# a run with no --only stands for the runner's whole roster
printf 'step 1: `./run_regression.sh --flags core`\n' > "$W/sheet_flags.md"
run_gate "$P1" --sheet "$W/sheet_flags.md"
expect_eq    "sweep: a --flags line is judged as the whole roster" "$RC" "1"
expect_line  "sweep: a roster suite not CLEAN is listed" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
expect_line  "sweep: another" "$OUT" PARTIAL "SD_RT_ddd_tests" "adversarial=findings-open"
expect_has   "sweep: the eight suites and the framework" "$OUT" "names 9 suite"
expect_lacks "sweep: format is not run without --include-format" "$OUT" "SD_RT_format_tests"
printf 'step 1: ./run_regression.sh\n' > "$W/sheet_bare.md"
run_gate "$P1" --sheet "$W/sheet_bare.md"
expect_eq    "sweep: a bare sweep line is judged as the whole roster" "$RC" "1"
expect_has   "sweep: the eight suites and the framework" "$OUT" "names 9 suite"
printf 'step 1: bash -x run_regression.sh\n' > "$W/sheet_bashx.md"
run_gate "$P1" --sheet "$W/sheet_bashx.md"
expect_eq    "sweep: a bash -x line with no options is an invocation" "$RC" "1"
expect_has   "sweep: and, unsealed, is refused as one" "$OUT" "run_regression.sh without --manifest compiles on the bench"
printf 'step 1: bash -ex tools/run_regression.sh\n' > "$W/sheet_bashex.md"
run_gate "$P1" --sheet "$W/sheet_bashex.md"
expect_eq    "sweep: bash with several flags before a path is an invocation" "$RC" "1"
expect_has   "sweep: and is judged as the whole roster" "$OUT" "names 9 suite"
for form in 'bash --norc run_regression.sh' 'bash -o pipefail run_regression.sh' 'bash -x -- run_regression.sh' 'sh -e -u run_regression.sh'; do
    printf 'step 1: %s\n' "$form" > "$W/sheet_bashform.md"
    SEAL_AS_WRITTEN=1 run_gate "$P1" --sheet "$W/sheet_bashform.md"
    expect_eq    "sealed rule: [$form] is an invocation" "$RC" "1"
    expect_has   "sealed rule: [$form] is judged as one" "$OUT" "run_regression.sh without --manifest compiles on the bench"
done
printf 'step 1: bash --norc run_regression.sh --manifest logs/seal/t/manifest.tsv --manifest-md5 %s\n' "$SEAL_PIN" > "$W/sheet_bashform.md"
run_gate "$P1" --sheet "$W/sheet_bashform.md"
expect_has   "sweep: bash --norc with the seal is judged as the whole roster" "$OUT" "names 9 suite"
printf 'step 1: ./run_regression.sh --only aaa,fff\r\n' > "$W/sheet_crlf.md"
run_gate "$P1" --sheet "$W/sheet_crlf.md"
expect_eq    "sweep: a sheet with CRLF line ends is judged the same as one with LF" "$RC" "1"
expect_line  "sweep: its --only list is read without the carriage return" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
# the suites the runner adds only under --include-format are the SUITES+= lines of that block of the runner: a stub
# roster with such a block (and one suite name the gate has never heard of) is the roster these cases judge
cp "$P1/tools/run_regression.sh" "$W/roster_kept.sh"
{
    while IFS= read -r rl; do
        case "$rl" in
            'TOTAL_SUITES='*)
                echo 'if [[ "$INCLUDE_FORMAT" == true ]]; then'
                echo '    SUITES+=("SD_RT_format_tests.spin2:600")'
                echo '    SUITES+=("SD_RT_fsck_tests.spin2:1000")'
                echo '    # a comment between the lines'
                echo '    SUITES+=("SD_RT_fsck_guards_tests.spin2:1000")'
                echo '    SUITES+=("SD_RT_fsck_windows_tests.spin2:1950")'
                echo '    SUITES+=("SD_RT_zzz_tests.spin2:60")'
                echo 'fi'
                ;;
        esac
        printf '%s\n' "$rl"
    done < "$W/roster_kept.sh"
} > "$P1/tools/run_regression.sh"
printf 'step 1: ./run_regression.sh\nstep 2: `./run_regression.sh --flags core`\n' > "$W/sheet_bare_optin.md"
run_gate "$P1" --sheet "$W/sheet_bare_optin.md"
expect_eq    "sweep: a bare line is the roster without the --include-format block" "$RC" "1"
expect_has   "sweep: and names the eight suites and the framework" "$OUT" "names 9 suite"
expect_lacks "sweep: the fsck guards suite is not on a line without --include-format" "$OUT" "SD_RT_fsck_guards_tests"
expect_lacks "sweep: nor the fsck windows suite" "$OUT" "SD_RT_fsck_windows_tests"
expect_lacks "sweep: nor any suite of that block" "$OUT" "SD_RT_zzz_tests"
printf 'step 1: `./run_regression.sh --include-format`\n' > "$W/sheet_incfmt.md"
run_gate "$P1" --sheet "$W/sheet_incfmt.md"
expect_eq    "sweep: --include-format is judged as the roster" "$RC" "1"
expect_line  "sweep: and the format suite" "$OUT" NEVER "SD_RT_format_tests" "file not found"
expect_line  "sweep: and the fsck suite" "$OUT" NEVER "SD_RT_fsck_tests" "file not found"
expect_line  "sweep: and the fsck guards suite" "$OUT" NEVER "SD_RT_fsck_guards_tests" "file not found"
expect_line  "sweep: and the fsck windows suite" "$OUT" NEVER "SD_RT_fsck_windows_tests" "file not found"
expect_line  "sweep: and a suite only the runner's block names" "$OUT" NEVER "SD_RT_zzz_tests" "file not found"
expect_has   "sweep: thirteen suites and the framework" "$OUT" "names 14 suite"
cp "$W/roster_kept.sh" "$P1/tools/run_regression.sh"
printf 'step 1: `./run_regression.sh --compile-only`\nstep 2: `./run_regression.sh --reformat-only`\nstep 3: `./run_regression.sh --help`\n' > "$W/sheet_noruns.md"
run_gate "$P1" --sheet "$W/sheet_noruns.md"
expect_eq    "sweep: --compile-only, --reformat-only and --help run no suite and are not judged" "$RC" "0"
expect_has   "sweep: and the sheet names none" "$OUT" "names no regression suite"
printf -- '- **`run_regression.sh` reformats the card** and runs fsck around each suite; the gate is run_regression.sh'"'"'s\n' > "$W/sheet_prose.md"
run_gate "$P1" --sheet "$W/sheet_prose.md"
expect_eq    "sweep: a prose mention of the runner is not an invocation" "$RC" "0"
printf '#### Block S -- SURVEY RUN (evidence only)\n`./run_regression.sh --include-format`\n' > "$W/sheet_survey_sweep.md"
run_gate "$P1" --sheet "$W/sheet_survey_sweep.md"
expect_eq    "sweep: a sweep inside a survey block is evidence and does not fail the sheet" "$RC" "0"
expect_line  "sweep: its suites are listed SURVEY" "$OUT" SURVEY "SD_RT_fff_tests" "NEVER: no audit on record"

# a --set line stands for the suites of that run set, read from the runner's _run_set_suites(): the stub roster gains
# the function, in the runner's form, with the lists each case gives
write_sets() {   # write_sets <A list> <B list> <C list>: the kept stub roster, then _run_set_suites() with those lists
    {
        cat "$W/roster_kept.sh"
        echo '_run_set_suites() {   # _run_set_suites <A|B|C> -> the set'"'"'s suites, short names, comma list'
        echo '    case "$1" in'
        echo "        A)  echo \"$1\" ;;"
        echo "        B)  echo \"$2\" ;;"
        echo "        C)  echo \"$3\" ;;"
        echo '        *)  echo "" ;;'
        echo '    esac'
        echo '}'
    } > "$P1/tools/run_regression.sh"
}
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf 'step 1: `./run_regression.sh --set A`\n' > "$W/sheet_set_a.md"
run_gate "$P1" --sheet "$W/sheet_set_a.md"
expect_eq    "set: a --set A line whose suites are all CLEAN passes, though set B holds suites not CLEAN" "$RC" "0"
expect_has   "set: it names set A's five suites and the framework" "$OUT" "names 6 suite"
expect_lacks "set: set B's NEVER suite is not judged on it" "$OUT" "SD_RT_fff_tests"
expect_lacks "set: nor set B's PARTIAL suite" "$OUT" "SD_RT_ddd_tests"
printf 'step 1: `./run_regression.sh --set A --compile-only`\n' > "$W/sheet_set_compile.md"
run_gate "$P1" --sheet "$W/sheet_set_compile.md"
expect_eq    "set: a --set line with --compile-only runs no suite and is not judged" "$RC" "0"
expect_has   "set: and the sheet names none" "$OUT" "names no regression suite"
write_sets "aaa,fff" "bbb,ccc,ddd,eee,ggg,hhh" "zzz"
run_gate "$P1" --sheet "$W/sheet_set_a.md"
expect_eq    "set: a --set A line is refused when a set A suite is not CLEAN" "$RC" "1"
expect_line  "set: that suite is listed" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
expect_lacks "set: and set B's PARTIAL suite is not judged" "$OUT" "SD_RT_ddd_tests"
expect_has   "set: it names set A's two suites and the framework" "$OUT" "names 3 suite"
# every --set line the runner refuses is refused here, the line shown with the rule it breaks
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
set_refused() {   # set_refused <title> <the options after run_regression.sh> <what the refusal says>
    printf 'step 1: `./run_regression.sh %s`\n' "$2" > "$W/sheet_set_refused.md"
    run_gate "$P1" --sheet "$W/sheet_set_refused.md"
    expect_eq    "set: $1 refuses the sheet" "$RC" "1"
    expect_has   "set: $1, and says why" "$OUT" "$3"
}
set_refused "--set with --only" "--set A --only aaa" "--set with --only, which the runner refuses"
set_refused "--set with --layer" "--set A --layer L0" "--set with --layer, which the runner refuses"
set_refused "--set with --flags" "--set A --flags core" "--set with --flags, which the runner refuses"
set_refused "a set that is not A, B or C" "--set D" "--set [D] is not a run set (A, B or C)"
set_refused "--set with no set" "--set" "--set names no run set"
set_refused "--set C without --include-format" "--set C" "--set C without --include-format, which the runner refuses"
write_sets "aaa,qqq" "bbb,ccc,ddd,eee,fff,ggg,hhh" "zzz"
set_refused "a set list naming no roster suite" "--set A" "run set A of tools/run_regression.sh names [qqq], which is no roster suite"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
set_refused "--set=A, a form the runner does not take" "--set=A" "--set=A is a form the runner refuses: write --set A"
# the runner runs _run_set_suites(), and the gate reads its text: a list the two could read differently is no list.
# A second string on the set's line is joined to the first by the runner; a second definition replaces the first.
write_sets 'aaa,bbb,ccc,ggg,hhh" ",fff' "ddd,eee" "zzz"
set_refused "a set line holding a second string" "--set A" "--set A needs the run sets, and tools/run_regression.sh states no list for set A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
{
    echo '_run_set_suites() {'
    echo '    case "$1" in'
    echo '        A)  echo "aaa,bbb,ccc,ggg,hhh,fff" ;;'
    echo '        B)  echo "ddd,eee" ;;'
    echo '        C)  echo "zzz" ;;'
    echo '    esac'
    echo '}'
} >> "$P1/tools/run_regression.sh"
set_refused "a runner that defines its run sets twice" "--set A" "--set A needs the run sets, and tools/run_regression.sh states no list for set A"
# the set's line is taken only from a function that is nothing but the case and its arms, defined once: in each
# runner below bash would not echo the list set A's line states, or (the last two) the list is not names and
# commas alone, and each is given the lines of its function
write_set_fn() {   # write_set_fn <line>...: the kept stub roster, then these lines
    { cat "$W/roster_kept.sh"; printf '%s\n' "$@"; } > "$P1/tools/run_regression.sh"
}
NO_LIST_A="--set A needs the run sets, and tools/run_regression.sh states no list for set A"
SET_A_LINE='        A)  echo "aaa,bbb,ccc,ggg,hhh" ;;'
write_set_fn '_run_set_suites() {' '    case "$1" in' '        B|A)  echo "ddd,eee,fff" ;;' "$SET_A_LINE" \
    '        C)  echo "zzz" ;;' '    esac' '}'
set_refused "a set line behind an earlier arm that also takes the set" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() {' '    case "$1" in' '        *)  echo "ddd,eee,fff" ;;' "$SET_A_LINE" '    esac' '}'
set_refused "a set line behind a catch-all arm" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() {' '    return 0' '    case "$1" in' "$SET_A_LINE" '    esac' '}'
set_refused "a set line the function returns before" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() {' '    if false; then' '    case "$1" in' "$SET_A_LINE" '    esac' '    fi' \
    '    echo "ddd,eee,fff"' '}'
set_refused "a set line inside a block that does not run" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() { echo "ddd,eee,fff"; }' 'case "$SET_SEL" in' "$SET_A_LINE" 'esac'
set_refused "a one-line definition with a set line after it" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' 'function _run_set_suites {' '    echo "ddd,eee,fff"' '}' >> "$P1/tools/run_regression.sh"
set_refused "a second definition written with the function keyword" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' '_run_set_suites ( ) { echo "ddd,eee,fff"; }' >> "$P1/tools/run_regression.sh"
set_refused "a second definition with a blank inside its parentheses" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' 'true; _run_set_suites() { echo "ddd,eee,fff"; }' >> "$P1/tools/run_regression.sh"
set_refused "a second definition after another command on its line" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' 'function _run_set_suites ( )' '{' '    echo "ddd,eee,fff"' '}' >> "$P1/tools/run_regression.sh"
set_refused "a second definition with the function keyword, parentheses and its brace on the next line" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' '_run_set_suites() # the lists' '{' '    echo "ddd,eee,fff"' '}' >> "$P1/tools/run_regression.sh"
set_refused "a second definition with a comment after its name and the brace on the next line" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' '_run_set_suites() ( echo "ddd,eee,fff" )' >> "$P1/tools/run_regression.sh"
set_refused "a second definition whose body is a subshell" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' 'function _run_set_suites case "$1" in A) echo "ddd,eee,fff" ;; esac' >> "$P1/tools/run_regression.sh"
set_refused "a second definition with the function keyword and a case for its body" "--set A" "$NO_LIST_A"
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' 'true; _run_set_suites() ( echo "ddd,eee,fff" )' >> "$P1/tools/run_regression.sh"
set_refused "a second definition with a subshell body after another command" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() {#the lists' '    case "$1" in' "$SET_A_LINE" '    esac' '}'
set_refused "an opening line bash does not take (no blank before the comment)" "--set A" "$NO_LIST_A"
# a line that names the function in a comment, in a message or in a call is no definition, and the set is still read
write_sets "aaa,bbb,ccc,ggg,hhh" "ddd,eee,fff" "zzz"
printf '%s\n' '# the lists are _run_set_suites()' '    # _run_set_suites() {' \
    'echo "listed in the _run_set_suites function of this script"' \
    'if [[ ",$(_run_set_suites "$s")," == *",x,"* ]]; then true; fi' >> "$P1/tools/run_regression.sh"
run_gate "$P1" --sheet "$W/sheet_set_a.md"
expect_eq    "set: a comment or a message naming the function is no second definition" "$RC" "0"
expect_has   "set: and set A's five suites and the framework are named" "$OUT" "names 6 suite"
# the real runner: the gate reads each of its three lists, and reads what the runner's own function echoes
for rs in A B C; do
    REAL_READ="$(ROSTER="$HERE/run_regression.sh"; eval "$(sed -n '/^roster_set() {/,/^}/p' "$HERE/check_suite_audits.sh")"; roster_set "$rs")"
    REAL_RUN="$(eval "$(sed -n '/^_run_set_suites() {/,/^}/p' "$HERE/run_regression.sh")"; _run_set_suites "$rs")"
    expect_has "set: the real runner states a list for set $rs" "$REAL_RUN" ","
    expect_eq  "set: and the gate reads set $rs as the runner echoes it" "$REAL_READ" "$REAL_RUN"
done
write_set_fn '_run_set_suites() {' '    case "$1" in' '        A)  echo "aaa,\142bb,ccc,ggg,hhh" ;;' \
    '        B)  echo "ddd,eee,fff" ;;' '    esac' '}'
set_refused "a set list holding a backslash" "--set A" "$NO_LIST_A"
write_set_fn '_run_set_suites() {' '    case "$1" in' '        A)  echo "aaa, bbb,ccc,ggg,hhh" ;;' \
    '        B)  echo "ddd,eee,fff" ;;' '    esac' '}'
set_refused "a set list holding a blank" "--set A" "$NO_LIST_A"
cp "$W/roster_kept.sh" "$P1/tools/run_regression.sh"
set_refused "a runner with no run sets" "--set A" "--set A needs the run sets, and tools/run_regression.sh states no list for set A"
# set C holds the suites the --include-format block adds: with the option they are judged, and no other suite is
{
    while IFS= read -r rl; do
        case "$rl" in
            'TOTAL_SUITES='*)
                echo 'if [[ "$INCLUDE_FORMAT" == true ]]; then'
                echo '    SUITES+=("SD_RT_format_tests.spin2:600")'
                echo '    SUITES+=("SD_RT_zzz_tests.spin2:60")'
                echo 'fi'
                ;;
        esac
        printf '%s\n' "$rl"
    done < "$W/roster_kept.sh"
    echo '_run_set_suites() {'
    echo '    case "$1" in'
    echo '        A)  echo "aaa,bbb,ccc,ggg,hhh" ;;'
    echo '        B)  echo "ddd,eee,fff" ;;'
    echo '        C)  echo "format,zzz" ;;'
    echo '    esac'
    echo '}'
} > "$P1/tools/run_regression.sh"
printf 'step 1: `./run_regression.sh --set C --include-format`\n' > "$W/sheet_set_c.md"
run_gate "$P1" --sheet "$W/sheet_set_c.md"
expect_eq    "set: a --set C --include-format line is judged on set C" "$RC" "1"
expect_line  "set: its format suite" "$OUT" NEVER "SD_RT_format_tests" "file not found"
expect_line  "set: and its other suite" "$OUT" NEVER "SD_RT_zzz_tests" "file not found"
expect_has   "set: set C's two suites and the framework" "$OUT" "names 3 suite"
expect_lacks "set: no set A suite is judged on it" "$OUT" "SD_RT_aaa_tests"
cp "$W/roster_kept.sh" "$P1/tools/run_regression.sh"

# only the visit being sent is judged: a finished or withdrawn block below it is not
printf 'run SD_RT_aaa_tests.spin2\n\n# DONE — an earlier crossing\nrun SD_RT_fff_tests.spin2\n' > "$W/sheet_done.md"
run_gate "$P1" --sheet "$W/sheet_done.md"
expect_eq    "sheet: a suite named only in a DONE block is not judged" "$RC" "0"
expect_lacks "sheet: the DONE block's suite is not listed" "$OUT" "SD_RT_fff_tests"
printf 'run SD_RT_aaa_tests.spin2\n\n# (WITHDRAWN, not run) an earlier draft\nrun SD_RT_fff_tests.spin2\n' > "$W/sheet_withdrawn.md"
run_gate "$P1" --sheet "$W/sheet_withdrawn.md"
expect_eq    "sheet: a suite named only in a WITHDRAWN block is not judged" "$RC" "0"
printf 'run SD_RT_fff_tests.spin2\n\n# DONE — later text\n' > "$W/sheet_current_never.md"
run_gate "$P1" --sheet "$W/sheet_current_never.md"
expect_eq    "sheet: a NEVER suite above the first DONE block still fails the sheet" "$RC" "1"

# a runner stands for what it runs: catalog_pass.sh for its --list-binaries, run_apparatus.sh for the apparatus
printf '#!/bin/bash\n[ "$1" = --list-binaries ] && echo ../src/regression-tests/SD_RT_fff_tests.bin\n' > "$P1/tools/catalog_pass.sh"
chmod +x "$P1/tools/catalog_pass.sh"
printf 'step 2: ./catalog_pass.sh 0001B9D5\n' > "$W/sheet_catalog.md"
run_gate "$P1" --sheet "$W/sheet_catalog.md"
expect_eq    "sheet: catalog_pass.sh brings in the suites it runs" "$RC" "1"
expect_line  "sheet: the catalog pass's suite is judged" "$OUT" NEVER "SD_RT_fff_tests" "no audit on record"
expect_line  "sheet: and the framework under it" "$OUT" CLEAN "isp_rt_fw" "unchanged since"
printf '#!/bin/bash\nexit 3\n' > "$P1/tools/catalog_pass.sh"
run_gate "$P1" --sheet "$W/sheet_catalog.md"
expect_eq    "sheet: a catalog_pass.sh whose list cannot be read is exit 2, not a pass" "$RC" "2"
rm -f "$P1/tools/catalog_pass.sh"

# a program is judged on the objects it reaches through OBJ lines, transitively, and never on the driver
mkdir -p "$P1/src/UTILS"
printf "OBJ\n    sd   : \"micro_sd_fat32_fs\"\n    lib  : \"isp_lib_a\"\n" > "$P1/$SD/SD_RT_obj_tests.spin2"
printf "OBJ\n    deep[2] : \"isp_lib_b\"\n" > "$P1/src/UTILS/isp_lib_a.spin2"
printf "' a leaf\n" > "$P1/src/UTILS/isp_lib_b.spin2"
printf "' the driver\n" > "$P1/src/micro_sd_fat32_fs.spin2"
printf 'run SD_RT_obj_tests.spin2\n' > "$W/sheet_obj.md"
run_gate "$P1" --sheet "$W/sheet_obj.md"
expect_line  "sheet: an object the program includes is judged" "$OUT" NEVER "src/UTILS/isp_lib_a.spin2" "no audit on record"
expect_line  "sheet: and the object that object includes" "$OUT" NEVER "src/UTILS/isp_lib_b.spin2" "no audit on record"
expect_lacks "sheet: the driver is not judged as part of an instrument" "$OUT" "micro_sd_fat32_fs"
rm -f "$P1/$SD/SD_RT_obj_tests.spin2" "$P1/src/UTILS/isp_lib_a.spin2" "$P1/src/UTILS/isp_lib_b.spin2" "$P1/src/micro_sd_fat32_fs.spin2"
printf 'step 1: ./run_apparatus.sh\n' > "$W/sheet_apparatus.md"
run_gate "$P1" --sheet "$W/sheet_apparatus.md"
expect_eq    "sheet: run_apparatus.sh brings in every apparatus program" "$RC" "1"
expect_line  "sheet: the apparatus program is judged" "$OUT" NEVER "apparatus/RT_apparatus_app" "no audit on record"

run_gate "$P1" --sheet "$W/sheet_never.md"
expect_eq    "sheet: a NEVER suite fails the sheet" "$RC" "1"

run_gate "$P2" --sheet "$W/sheet_app.md"
expect_eq    "sheet: an apparatus program and a suite, both CLEAN" "$RC" "0"
expect_line  "sheet: apparatus path is resolved" "$OUT" CLEAN "apparatus/RT_apparatus_app" "unchanged since"

run_gate "$P1" --sheet "$W/sheet_none.md"
expect_eq    "sheet: a sheet naming no suite passes vacuously, and says so" "$RC" "0"
expect_has   "sheet: says it names none" "$OUT" "names no regression suite"

run_gate "$P1" --sheet "$W/does_not_exist.md"
expect_eq    "sheet: an unreadable sheet is exit 2" "$RC" "2"

# ================================================================================================
# --diff
# ================================================================================================
run_gate "$P1" --diff "$B"
expect_eq    "diff: exit 0" "$RC" "0"
expect_has   "diff: header names the file and the audit commit" "$OUT" "SD_RT_bbb_tests.spin2 since $(cd "$P1" && git rev-parse --short=7 "$C3")"
expect_has   "diff: shows the added line" "$OUT" "+' edited again"
run_gate "$P1" --diff "$SD/SD_RT_fff_tests.spin2"
expect_eq    "diff: a file with no audit is exit 1" "$RC" "1"
expect_has   "diff: says why" "$OUT" "no audit on record"
# the diff base is the LATEST row, even when it is not clean: ddd's latest row is C2, equal to its file, so no hunk
run_gate "$P1" --diff "$D"
expect_eq    "diff: a file unchanged since its latest row prints only the header" "$RC" "0"
expect_lacks "diff: and no hunk" "$OUT" "@@"

# ================================================================================================
# faults: exit 2 is not a pass
# ================================================================================================
P3="$W/p3"
cp -R "$P2" "$P3"
printf '%s\tdeep\t%s\tDOCs/x.md\tclean\n' "$SD/SD_RT_one_tests.spin2" "$K1" >> "$P3/tools/suite_audit_ledger.tsv"   # five columns
run_gate "$P3"
expect_eq    "fault: a row with five columns is exit 2" "$RC" "2"
expect_has   "fault: names the line" "$OUT" "malformed"

P4="$W/p4"
cp -R "$P2" "$P4"
printf '%s\tdeep\t%s\tDOCs/x.md\tmostly-clean\tn\n' "$SD/SD_RT_one_tests.spin2" "$K1" >> "$P4/tools/suite_audit_ledger.tsv"   # unknown outcome
run_gate "$P4"
expect_eq    "fault: an unknown outcome is exit 2" "$RC" "2"

P5="$W/p5"
cp -R "$P2" "$P5"
printf '%s\tdeep\t%s\tDOCs/x.md\tclean\tn\n' "$SD/SD_RT_one_tests.spin2" "deadbeefdeadbeef" >> "$P5/tools/suite_audit_ledger.tsv"
run_gate "$P5"
expect_eq    "fault: a commit git cannot resolve is exit 2 even when other rows are clean" "$RC" "2"
expect_has   "fault: says UNREAD" "$OUT" "UNREAD"

P6="$W/p6"
cp -R "$P2" "$P6"
rm -f "$P6/tools/suite_audit_ledger.tsv"
run_gate "$P6"
expect_eq    "fault: a missing ledger is exit 2" "$RC" "2"

P7="$W/p7"
cp -R "$P2" "$P7"
write_roster "$P7" SD_RT_one_tests
printf '#!/bin/bash\nTOTAL_SUITES=0\n' > "$P7/tools/run_regression.sh"
run_gate "$P7"
expect_eq    "fault: a roster with no SUITES array is exit 2" "$RC" "2"

run_gate "$P2" --nonsense
expect_eq    "fault: an unknown option is exit 2" "$RC" "2"
run_gate "$P2" --sheet
expect_eq    "fault: --sheet without a file is exit 2" "$RC" "2"
run_gate "$P2" --diff
expect_eq    "fault: --diff without a file is exit 2" "$RC" "2"

# a file named by a clean row that is no longer tracked is NEVER, not CLEAN
P8="$W/p8"
cp -R "$P2" "$P8"
( cd "$P8" && git rm -q --cached "$SD/SD_RT_two_tests.spin2" )
run_gate "$P8"
expect_eq    "untracked: exit 1" "$RC" "1"
expect_line  "untracked: NEVER, not CLEAN" "$OUT" NEVER "SD_RT_two_tests" "not tracked"
( cd "$P8" && git add "$SD/SD_RT_two_tests.spin2" && rm -f "$SD/SD_RT_two_tests.spin2" )
run_gate "$P8"
expect_line  "deleted: NEVER, not CLEAN" "$OUT" NEVER "SD_RT_two_tests" "file not found now"

# ================================================================================================
# roster lines: files beside the suites, listed NEVER until audited; found by --sheet by name
# ================================================================================================
P9="$W/p9"
cp -R "$P2" "$P9"
put_file "$P9" "src/UTILS/SD_card_identify.spin2" 5
printf '#!/bin/bash\n[ "$1" = --list-binaries ] && echo ../src/UTILS/SD_card_identify.bin\n' > "$P9/tools/catalog_pass.sh"
chmod +x "$P9/tools/catalog_pass.sh"
put_file "$P9" "$SD/SD_RT_new_tests.spin2" 5
K9=$(commit_all "$P9" roster)
{
    printf '#roster\t%s\t%s\n' "src/UTILS/SD_card_identify.spin2" "the identify utility"
    printf '#roster\t%s\t%s\n' "tools/catalog_pass.sh" "the catalog runner"
    printf '#roster\t%s\t%s\n' "$SD/SD_RT_new_tests.spin2" "a suite not yet in the roster"
    printf '#roster\t%s\t%s\n' "$SD/SD_RT_one_tests.spin2" "a suite already in the roster, listed once"
    printf '#roster\t%s\t%s\n' "diagnostic-tests/SD_missing.spin2" "a roster file not in the tree"
} >> "$P9/tools/suite_audit_ledger.tsv"
run_gate "$P9"
expect_eq    "roster: a NEVER roster file fails the gate" "$RC" "1"
expect_has   "roster: the count names the roster lines" "$OUT" "plus 5 file(s) from the ledger's roster lines"
expect_line  "roster: a utility is NEVER" "$OUT" NEVER "src/UTILS/SD_card_identify.spin2" "no audit on record"
expect_line  "roster: a host tool is NEVER" "$OUT" NEVER "tools/catalog_pass.sh" "no audit on record"
expect_line  "roster: a new suite is NEVER" "$OUT" NEVER "SD_RT_new_tests" "no audit on record"
expect_line  "roster: a missing file says so" "$OUT" NEVER "SD_missing" "file not found"
expect_has   "roster: a file in both the SUITES array and the roster is listed once" "$OUT" "CLEAN 4   PARTIAL 0   NEVER 4"
row "$P9" "tools/catalog_pass.sh" deep "$K9" clean
row "$P9" "tools/catalog_pass.sh" adversarial "$K9" clean
run_gate "$P9"
expect_line  "roster: an audited roster file is CLEAN" "$OUT" CLEAN "tools/catalog_pass.sh" "unchanged since"
printf 'step 3: ./catalog_pass.sh 00000F14\nstep 4: run SD_card_identify.spin2 and SD_RT_one_tests\n' > "$W/sheet_roster.md"
run_gate "$P9" --sheet "$W/sheet_roster.md"
expect_has   "roster sheet: four files named (the framework under the suite included)" "$OUT" "names 4 suite, apparatus program or roster file(s)"
expect_line  "roster sheet: a utility named with its extension" "$OUT" NEVER "SD_card_identify" "no audit on record"
expect_line  "roster sheet: a tool named by its file name" "$OUT" CLEAN "tools/catalog_pass.sh" "unchanged since"
expect_lacks "roster sheet: a roster file the sheet does not name is not listed" "$OUT" "SD_RT_new_tests"
printf '#roster\n' >> "$P9/tools/suite_audit_ledger.tsv"
run_gate "$P9"
expect_eq    "roster: a roster line with no file is exit 2" "$RC" "2"
expect_has   "roster: it says so" "$OUT" "malformed roster line"

# ================================================================================================
# confirm: a confirm row is history; it never changes a state
# ================================================================================================
P10="$W/p10"
new_proj "$P10"
for n in cfa cfb cfc cfd cfe; do put_file "$P10" "$SD/SD_RT_${n}_tests.spin2" 5; done
put_file "$P10" "$SD/isp_rt_fw.spin2" 5
put_file "$P10" "$SD/apparatus/RT_apparatus_app.spin2" 5
write_roster "$P10" SD_RT_cfa_tests SD_RT_cfb_tests SD_RT_cfc_tests SD_RT_cfd_tests SD_RT_cfe_tests
Q1=$(commit_all "$P10" one)
for n in cfa cfb cfc cfe; do printf "' reworded\n" >> "$P10/$SD/SD_RT_${n}_tests.spin2"; done
Q2=$(commit_all "$P10" two)
for n in cfa cfb cfc; do
    row "$P10" "$SD/SD_RT_${n}_tests.spin2" deep "$Q1" clean
    row "$P10" "$SD/SD_RT_${n}_tests.spin2" adversarial "$Q1" clean
done
row "$P10" "$SD/SD_RT_cfa_tests.spin2" confirm "$Q2" clean          # CLEAN, the confirm ignored
row "$P10" "$SD/SD_RT_cfb_tests.spin2" confirm "$Q2" findings-open  # CLEAN: an open confirm does not undo the pair
row "$P10" "$SD/SD_RT_cfc_tests.spin2" confirm "$Q1" clean          # CLEAN
row "$P10" "$SD/SD_RT_cfd_tests.spin2" confirm "$Q2" clean          # PARTIAL: a confirm is never a pair
row "$P10" "$SD/SD_RT_cfe_tests.spin2" deep "$Q2" clean             # CLEAN, counted from Q2
row "$P10" "$SD/SD_RT_cfe_tests.spin2" adversarial "$Q2" clean
row "$P10" "$SD/SD_RT_cfe_tests.spin2" confirm "$Q1" clean
for f in "$SD/isp_rt_fw.spin2" "$SD/apparatus/RT_apparatus_app.spin2"; do
    row "$P10" "$f" deep "$Q1" clean; row "$P10" "$f" adversarial "$Q1" clean
done
printf "' later edit\n" >> "$P10/$SD/SD_RT_cfe_tests.spin2"
Q3=$(commit_all "$P10" three)
run_gate "$P10"
expect_line  "confirm: a clean confirm leaves the pair CLEAN, counted from the pair" "$OUT" CLEAN "SD_RT_cfa_tests" "+1 -0 lines since"
expect_line  "confirm: an open confirm leaves the pair CLEAN" "$OUT" CLEAN "SD_RT_cfb_tests" "+1 -0 lines since"
expect_line  "confirm: an older confirm leaves the pair CLEAN" "$OUT" CLEAN "SD_RT_cfc_tests" "+1 -0 lines since"
expect_line  "confirm: a confirm with no pair is PARTIAL" "$OUT" PARTIAL "SD_RT_cfd_tests" "deep=none adversarial=none"
expect_line  "confirm: a later edit leaves the pair CLEAN" "$OUT" CLEAN "SD_RT_cfe_tests" "+1 -0 lines since"
expect_has   "confirm: counts" "$OUT" "CLEAN 6   PARTIAL 1   NEVER 0"
printf '%s\tbogus\t%s\tDOCs/x.md\tclean\tnote\n' "$SD/SD_RT_cfa_tests.spin2" "$Q1" >> "$P10/tools/suite_audit_ledger.tsv"
run_gate "$P10"
expect_eq    "confirm: a kind that is not deep, adversarial or confirm is exit 2" "$RC" "2"

# ================================================================================================
# undeclared programs: a sheet naming a program that prints the totals line and never declares is refused
# ================================================================================================
P11="$W/p11"
new_proj "$P11"
DG=diagnostic-tests
put_file "$P11" "$SD/isp_rt_fw.spin2" 5
mkdir -p "$P11/$DG"
printf "PUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P11/$DG/SD_undecl.spin2"
printf "PUB go()\n    utils.declareSuite(3, 4, 0)\n    utils.ShowTestEndCounts(0, 0)\n" > "$P11/$DG/SD_decl.spin2"
printf "PUB go()\n    ' utils.ShowTestEndCounts(0, 0) is only mentioned\n" > "$P11/$DG/SD_quiet.spin2"
printf "PUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P11/$SD/apparatus/RT_apparatus_probe.spin2"
printf "PUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P11/$SD/SD_RT_nodecl_tests.spin2"
write_roster "$P11" SD_RT_nodecl_tests
K11=$(commit_all "$P11" undeclared)
for f in "$DG/SD_undecl.spin2" "$DG/SD_decl.spin2" "$DG/SD_quiet.spin2" "$SD/apparatus/RT_apparatus_probe.spin2" "$SD/SD_RT_nodecl_tests.spin2" "$SD/isp_rt_fw.spin2"; do
    row "$P11" "$f" deep "$K11" clean
    row "$P11" "$f" adversarial "$K11" clean
    printf '#roster\t%s\tt\n' "$f" >> "$P11/tools/suite_audit_ledger.tsv"
done
printf 'run SD_undecl.spin2 on the bench\n' > "$W/sheet_undecl.md"
run_gate "$P11" --sheet "$W/sheet_undecl.md"
expect_eq    "undeclared: a sheet naming a diagnostic that prints the totals and never declares is refused" "$RC" "1"
expect_has   "undeclared: and names the program" "$OUT" "diagnostic-tests/SD_undecl.spin2"
expect_has   "undeclared: and the reason" "$OUT" "never call declareSuite()"
printf 'run SD_decl.spin2 on the bench\n' > "$W/sheet_decl.md"
run_gate "$P11" --sheet "$W/sheet_decl.md"
expect_eq    "undeclared: a sheet naming a diagnostic that declares passes the rule" "$RC" "0"
expect_lacks "undeclared: and is not refused" "$OUT" "never call declareSuite()"
printf 'run SD_quiet.spin2 on the bench\n' > "$W/sheet_quiet.md"
run_gate "$P11" --sheet "$W/sheet_quiet.md"
expect_eq    "undeclared: a program that only mentions the totals call in a comment passes the rule" "$RC" "0"
printf 'run RT_apparatus_probe.spin2 on the bench\n' > "$W/sheet_probe.md"
run_gate "$P11" --sheet "$W/sheet_probe.md"
expect_eq    "undeclared: an apparatus probe that declares nothing is excepted" "$RC" "0"
printf 'step 1: tools/run_test.sh src/regression-tests/SD_RT_nodecl_tests.spin2\n' > "$W/sheet_nodecl.md"
run_gate "$P11" --sheet "$W/sheet_nodecl.md"
expect_eq    "undeclared: a suite that prints the totals and never declares is refused" "$RC" "1"
printf 'run SD_decl.spin2\n\n#### Block S -- SURVEY RUN (evidence only)\n`./run_regression.sh --only nodecl`\n' > "$W/sheet_survey_nodecl.md"
run_gate "$P11" --sheet "$W/sheet_survey_nodecl.md"
expect_eq    "undeclared: a survey line naming an undeclared suite is refused too" "$RC" "1"
expect_has   "undeclared: naming it" "$OUT" "SD_RT_nodecl_tests.spin2"

# A diagnostic no roster line, token or runner resolves is still covered when the sheet names its file stem: by a
# sealed <seal>/NNNN/<stem>.bin path, by its path, or by its .spin2 name. No #roster row is added for any of these.
P12="$W/p12"
new_proj "$P12"
write_roster "$P12" SD_RT_other_tests
mkdir -p "$P12/$DG"
printf "PUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P12/$DG/SD_loose_undecl.spin2"
printf "PUB go()\n    utils.declareSuite(3, 4, 0)\n    utils.ShowTestEndCounts(0, 0)\n" > "$P12/$DG/SD_loose_decl.spin2"
printf "PUB go()\n    { utils.declareSuite(3, 4, 0) }\n    utils.ShowTestEndCounts(0, 0)\n" > "$P12/$DG/SD_blk_one.spin2"
printf "PUB go()\n    {{ utils.declareSuite(3, 4, 0) }}\n    utils.ShowTestEndCounts(0, 0)\n" > "$P12/$DG/SD_blk_doc.spin2"
printf "{{ the doc block\n    utils.declareSuite(3, 4, 0)\n  { nested }\n    utils.declareSuite(3, 4, 0)\n}}\nPUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P12/$DG/SD_blk_multi.spin2"
printf "PUB go()\n    utils.declareSuite(3, 4, 0)\n    {\n    utils.ShowTestEndCounts(0, 0)\n    }\n" > "$P12/$DG/SD_blk_totals.spin2"
commit_all "$P12" loose >/dev/null
printf 'download logs/seal/t/0001/SD_loose_undecl.bin to the board\n' > "$W/sheet_loose_undecl.md"
run_gate "$P12" --sheet "$W/sheet_loose_undecl.md"
expect_eq    "undeclared: an undeclared diagnostic named only by a sealed .bin path is refused" "$RC" "1"
expect_has   "undeclared: and named" "$OUT" "diagnostic-tests/SD_loose_undecl.spin2"
printf 'download logs/seal/t/0001/SD_loose_decl.bin to the board\n' > "$W/sheet_loose_decl.md"
run_gate "$P12" --sheet "$W/sheet_loose_decl.md"
expect_eq    "undeclared: a declared diagnostic named only by a sealed .bin path passes the rule" "$RC" "0"
expect_lacks "undeclared: and is not refused" "$OUT" "never call declareSuite()"
expect_has   "undeclared: and is not added to the judged files" "$OUT" "names no regression suite"
printf 'read diagnostic-tests/SD_loose_undecl\n' > "$W/sheet_loose_path.md"
run_gate "$P12" --sheet "$W/sheet_loose_path.md"
expect_eq    "undeclared: an undeclared diagnostic named by its path is refused" "$RC" "1"
printf 'a longer name, SD_loose_undecl_two.bin, is not it\n' > "$W/sheet_loose_word.md"
run_gate "$P12" --sheet "$W/sheet_loose_word.md"
expect_eq    "undeclared: a stem that is only part of a longer word does not name the diagnostic" "$RC" "0"
# block comments: a declareSuite() inside one is not a declaration, a ShowTestEndCounts() inside one is not a call
printf 'download logs/seal/t/0001/SD_blk_one.bin\n' > "$W/sheet_blk_one.md"
run_gate "$P12" --sheet "$W/sheet_blk_one.md"
expect_eq    "undeclared: a declareSuite() inside { } is not a declaration" "$RC" "1"
printf 'download logs/seal/t/0001/SD_blk_doc.bin\n' > "$W/sheet_blk_doc.md"
run_gate "$P12" --sheet "$W/sheet_blk_doc.md"
expect_eq    "undeclared: a declareSuite() inside {{ }} is not a declaration" "$RC" "1"
printf 'download logs/seal/t/0001/SD_blk_multi.bin\n' > "$W/sheet_blk_multi.md"
run_gate "$P12" --sheet "$W/sheet_blk_multi.md"
expect_eq    "undeclared: a declareSuite() inside a multi-line block is not a declaration" "$RC" "1"
printf 'download logs/seal/t/0001/SD_blk_totals.bin\n' > "$W/sheet_blk_totals.md"
run_gate "$P12" --sheet "$W/sheet_blk_totals.md"
expect_eq    "undeclared: a ShowTestEndCounts() inside a multi-line block is not a call" "$RC" "0"

# ================================================================================================
# sealed sources: each --download-only binary resolves, through its seal's manifest, to a source the gate judges
# ================================================================================================
P13="$W/p13"
new_proj "$P13"
write_roster "$P13" SD_RT_other_tests
put_file "$P13" "src/UTILS/SD_roster_tool.spin2" 4
printf "PUB go()\n    utils.ShowTestEndCounts(0, 0)\n" > "$P13/src/UTILS/SD_roster_bad.spin2"
mkdir -p "$P13/$DG"
put_file "$P13" "$DG/SD_nonroster.spin2" 4
K13=$(commit_all "$P13" sealed)
for f in src/UTILS/SD_roster_tool.spin2 src/UTILS/SD_roster_bad.spin2; do
    row "$P13" "$f" deep "$K13" clean
    row "$P13" "$f" adversarial "$K13" clean
    printf '#roster\t%s\tt\n' "$f" >> "$P13/tools/suite_audit_ledger.tsv"
done
MAN13="$P13/tools/logs/seal/t/manifest.tsv"
mkdir -p "$(dirname "$MAN13")"
printf '# seal head=0\n# file\tmd5\tclock_hz\tdefines\tsrc\tcontent\n' > "$MAN13"
printf '0001/probe_one.bin\t%s\t1\t-\tsrc/UTILS/SD_roster_tool.spin2\t-\n' "$SEAL_PIN" >> "$MAN13"
printf '0002/probe_two.bin\t%s\t1\t-\t%s/SD_nonroster.spin2\t-\n' "$SEAL_PIN" "$DG" >> "$MAN13"
printf '0004/probe_four.bin\t%s\t1\t-\tsrc/UTILS/SD_roster_bad.spin2\t-\n' "$SEAL_PIN" >> "$MAN13"
sealed_sheet() {  # sealed_sheet <file> <seal-relative binary>
    printf '| `logs/seal/t/manifest.tsv` | `%s` |\nstep 1: `./run_test.sh --download-only logs/seal/t/%s --expect-md5 %s --manifest-md5 %s -t 60`\n' \
        "$SEAL_PIN" "$2" "$SEAL_PIN" "$SEAL_PIN" > "$1"
}
sealed_sheet "$W/sheet_man_roster.md" 0001/probe_one.bin
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_roster.md"
expect_eq    "manifest: a binary whose source is a roster file is judged and passes when CLEAN" "$RC" "0"
expect_line  "manifest: the roster file the manifest names is judged" "$OUT" CLEAN "src/UTILS/SD_roster_tool.spin2" "unchanged since"
sealed_sheet "$W/sheet_man_diag.md" 0002/probe_two.bin
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_diag.md"
expect_eq    "manifest: a binary built from a diagnostic that is no roster file is refused" "$RC" "1"
expect_has   "manifest: and names the line" "$OUT" "--download-only logs/seal/t/0002/probe_two.bin"
expect_has   "manifest: and the source" "$OUT" "diagnostic-tests/SD_nonroster.spin2"
sealed_sheet "$W/sheet_man_ghost.md" 0003/ghost.bin
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_ghost.md"
expect_eq    "manifest: a binary with no row in its manifest is refused" "$RC" "1"
expect_has   "manifest: and says the row is missing" "$OUT" "has no row for 0003/ghost.bin"
sealed_sheet "$W/sheet_man_four.md" 0004/probe_four.bin
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_four.md"
expect_eq    "manifest: a roster file that prints the totals and never declares, reached through the manifest, is refused" "$RC" "1"
expect_has   "manifest: by the undeclared rule" "$OUT" "never call declareSuite()"
sealed_sheet "$W/sheet_man_nofile.md" 0001/probe_one.bin
mv "$MAN13" "$MAN13.away"
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_nofile.md"
mv "$MAN13.away" "$MAN13"
expect_eq    "manifest: a seal with no manifest is refused" "$RC" "1"
expect_has   "manifest: and says so" "$OUT" "no manifest at"

# ================================================================================================
# release rows: a sealed binary built from a release tree is placed from its manifest row and the project's
# release_tree_edits.json (read by a copy of release_tree_edit.py), listed as RELEASE, and never judged or counted
# ================================================================================================
RT13="tools/logs/release-trees"
REL_SHA=0123456789abcdef0123456789abcdef01234567
cp "$REAL_ROOT/tools/release_tree_edit.py" "$P13/tools/"
# rel_json <file> <commit>: the manifest of two tags, v9.9.9 with two edits and v8.8.8 with none
rel_json() {
    printf '%s\n' '{' \
        '  "sealable": {' \
        "    \"v9.9.9\": {\"commit\": \"$2\", \"programs\": [\"src/UTILS/SD_rel_tool.spin2\", \"src/UTILS/SD_rel_fmt.spin2\"]," \
        '               "guarded": "src/UTILS/SD_rel_fmt.spin2", "guard_object": "src/UTILS/rel_obj.spin2"},' \
        "    \"v8.8.8\": {\"commit\": \"$2\", \"programs\": [\"src/UTILS/SD_rel_tool.spin2\"]," \
        '               "guarded": "src/UTILS/SD_rel_tool.spin2", "guard_object": "src/UTILS/rel_obj.spin2"}' \
        '  },' \
        '  "tags": {"v9.9.9": {"edit_b": {"steps": []}, "edit_a": {"steps": []}}}' \
        '}' > "$1"
}
REL_JSON="$P13/tools/release_tree_edits.json"
rel_json "$REL_JSON" "$REL_SHA"
REL_OK="tag=v9.9.9@01234567,seed=edit_b,edit_a"
rel_row() {  # rel_row <seal-relative binary> <src> <content>
    printf '%s\t%s\t1\t-\t%s\t%s\n' "$1" "$SEAL_PIN" "$2" "$3" >> "$MAN13"
}
rel_row 0010/rel_ok.bin      "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "$REL_OK"
rel_row 0011/rel_noedits.bin "$RT13/v8.8.8/src/UTILS/SD_rel_tool.spin2" "tag=v8.8.8@01234567"
rel_row 0012/rel_unlisted.bin "$RT13/v9.9.9/src/UTILS/SD_rel_other.spin2" "$REL_OK"
rel_row 0013/rel_notag.bin   "$RT13/v7.7.7/src/UTILS/SD_rel_tool.spin2" "tag=v7.7.7@01234567"
rel_row 0014/rel_commit.bin  "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "tag=v9.9.9@76543210,seed=edit_b,edit_a"
rel_row 0015/rel_fewer.bin   "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "tag=v9.9.9@01234567,seed=edit_b"
rel_row 0016/rel_order.bin   "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "tag=v9.9.9@01234567,seed=edit_a,edit_b"
rel_row 0017/rel_bare.bin    "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "tag=v9.9.9@01234567"
rel_row 0018/rel_case.bin    "$RT13/v9.9.9/src/UTILS/sd_rel_tool.spin2" "$REL_OK"
rel_row 0019/rel_place.bin   "tools/logs/Release-Trees/v9.9.9/src/UTILS/SD_rel_tool.spin2" "$REL_OK"
rel_row 0020/rel_suite.bin   "$RT13/v9.9.9/$SD/SD_RT_other_tests.spin2" "$REL_OK"
rel_row 0021/rel_dash.bin    "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "-"
rel_row 0022/rel_tag.bin     "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "tag=v8.8.8@01234567"
rel_row 0023/rel_extra.bin   "$RT13/v8.8.8/src/UTILS/SD_rel_tool.spin2" "tag=v8.8.8@01234567,seed=edit_b"
# rel_gate <name> <seal-relative binary>: the gate on a sheet that downloads that one binary
rel_gate() {
    sealed_sheet "$W/sheet_rel_$1.md" "$2"
    SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_rel_$1.md"
}
rel_gate ok 0010/rel_ok.bin
expect_eq    "release: a sealable program at the pinned commit with the tag's edits is placed" "$RC" "0"
expect_line  "release: and listed" "$OUT" RELEASE "$RT13/v9.9.9/src/UTILS/SD_rel_tool.spin2" "(v9.9.9@01234567, edits edit_b,edit_a: a released program, not judged here)"
expect_has   "release: and not counted" "$OUT" "CLEAN 0   PARTIAL 0   NEVER 0   (files 0)"
expect_lacks "release: and not judged against the ledger" "$OUT" "NEVER    "
rel_gate noedits 0011/rel_noedits.bin
expect_eq    "release: a tag with no edits is placed by a content with no seed list" "$RC" "0"
expect_line  "release: and says it has none" "$OUT" RELEASE "$RT13/v8.8.8/src/UTILS/SD_rel_tool.spin2" "(v8.8.8@01234567, edits none: a released program, not judged here)"
# beside a judged file, the RELEASE line leaves the verdict and the counts to the judged file
{
    printf '| `logs/seal/t/manifest.tsv` | `%s` |\n' "$SEAL_PIN"
    printf 'step 1: `./run_test.sh --download-only logs/seal/t/0010/rel_ok.bin --expect-md5 %s --manifest-md5 %s -t 60`\n' "$SEAL_PIN" "$SEAL_PIN"
    printf 'step 2: `./run_test.sh --download-only logs/seal/t/0001/probe_one.bin --expect-md5 %s --manifest-md5 %s -t 60`\n' "$SEAL_PIN" "$SEAL_PIN"
    printf 'step 3: `./run_test.sh --download-only logs/seal/t/0010/rel_ok.bin --expect-md5 %s --manifest-md5 %s -t 60`\n' "$SEAL_PIN" "$SEAL_PIN"
} > "$W/sheet_rel_both.md"
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_rel_both.md"
expect_eq    "release: beside a CLEAN roster file the sheet passes" "$RC" "0"
expect_has   "release: and only the roster file is counted" "$OUT" "CLEAN 1   PARTIAL 0   NEVER 0   (files 1)"
expect_eq    "release: a program downloaded twice is listed once" "$(printf '%s\n' "$OUT" | grep -c '^RELEASE ')" "1"
rel_gate unlisted 0012/rel_unlisted.bin
expect_eq    "release: a program the tag does not list as sealable is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "src/UTILS/SD_rel_other.spin2 is not one of the sealable programs of tag v9.9.9"
expect_lacks "release: and prints no RELEASE line" "$OUT" "RELEASE  "
rel_gate notag 0013/rel_notag.bin
expect_eq    "release: a tag the JSON does not hold is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "tag v7.7.7 has no sealable list"
rel_gate commit 0014/rel_commit.bin
expect_eq    "release: a content naming another commit is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names v9.9.9@76543210, and tools/release_tree_edits.json pins v9.9.9 to commit 01234567"
rel_gate fewer 0015/rel_fewer.bin
expect_eq    "release: a content lacking one of the tag's edits is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names the edits [edit_b], and the edits of tag v9.9.9 in tools/release_tree_edits.json are [edit_b,edit_a]"
rel_gate order 0016/rel_order.bin
expect_eq    "release: a content naming the edits in another order is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names the edits [edit_a,edit_b]"
rel_gate bare 0017/rel_bare.bin
expect_eq    "release: a content with no edit list, for a tag that has edits, is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names the edits [none]"
rel_gate case 0018/rel_case.bin
expect_eq    "release: a program path that differs from the listed one only by case is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "matches the sealable program src/UTILS/SD_rel_tool.spin2 of tag v9.9.9 only when letter case is ignored"
rel_gate place 0019/rel_place.bin
expect_eq    "release: the release trees' place spelled in another case is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "only when letter case is ignored, and a release tree's source is spelled as that place is"
rel_gate suite 0020/rel_suite.bin
expect_eq    "release: a release tree's file named as a suite is refused by the release rule" "$RC" "1"
expect_has   "release: and not taken for a suite" "$OUT" "is not one of the sealable programs of tag v9.9.9"
rel_gate dash 0021/rel_dash.bin
expect_eq    "release: a release source whose content is not a tag is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "content is [-], not tag=v9.9.9@01234567,seed=edit_b,edit_a"
rel_gate tag 0022/rel_tag.bin
expect_eq    "release: a content naming another tag than the tree's is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names tag v8.8.8, and its source is in the release tree of tag v9.9.9"
rel_gate extra 0023/rel_extra.bin
expect_eq    "release: a content with an edit list, for a tag that has no edits, is refused" "$RC" "1"
expect_has   "release: and says so" "$OUT" "names the edits [edit_b], and the edits of tag v8.8.8 in tools/release_tree_edits.json are [none]"
# the pin is read from the JSON: the same row is refused once the JSON pins the tag to another commit
rel_json "$REL_JSON" "fedcba9876543210fedcba9876543210fedcba98"
rel_gate repin 0010/rel_ok.bin
expect_eq    "release: a row at the old commit is refused when the JSON pins another" "$RC" "1"
expect_has   "release: and names the pin" "$OUT" "pins v9.9.9 to commit fedcba98"
# a JSON that cannot be read is not a verdict: not JSON, then no file at all
printf 'not json\n' > "$REL_JSON"
rel_gate badjson 0010/rel_ok.bin
expect_eq    "release: a JSON that does not parse is exit 2" "$RC" "2"
expect_has   "release: and says so" "$OUT" "could not be read"
rm -f "$REL_JSON"
rel_gate nojson 0010/rel_ok.bin
expect_eq    "release: a missing JSON is exit 2" "$RC" "2"
expect_has   "release: and says so" "$OUT" "cannot be read"
rel_json "$REL_JSON" "$REL_SHA"
# a sheet with no release row never reads the JSON
rm -f "$REL_JSON"
SEAL_AS_WRITTEN=1 MANIFEST_AS_WRITTEN=1 run_gate "$P13" --sheet "$W/sheet_man_roster.md"
expect_eq    "release: a sheet with no release row does not need the JSON" "$RC" "0"

# ================================================================================================
# portability: bash 3.2 lacks these; the gate and this test must hold none
# ================================================================================================
BANNED='declare -'"A|mapfile|readarray|\\$\\{[A-Za-z_0-9]+(,,|\\^\\^|@L|@U)|<\\(|&>>|\\|&"
for f in "$REAL_ROOT/tools/check_suite_audits.sh" "$REAL_ROOT/tools/test_check_suite_audits.sh"; do
    hits=$(grep -nE "$BANNED" "$f" | grep -v 'BANNED=' | grep -v '^[0-9]*:#' || true)
    if [ -z "$hits" ]; then ok; else bad "portability: $(basename "$f") holds a construct bash 3.2 lacks: $hits"; fi
done

echo "test_check_suite_audits: $PASS checks passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
