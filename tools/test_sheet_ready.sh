#!/bin/bash
#
# test_sheet_ready.sh -- sheet_ready.sh reports every refusal of a run sheet in one run, proved on a scratch project.
#
# Usage:  tools/test_sheet_ready.sh
#
# It never touches the real tree. The scratch project is a git repository in a temp directory holding copies of
# sheet_ready.sh and of every tool it asks (seal_build.sh, check_suite_audits.sh, release_tree.sh, catalog_pass.sh,
# run_regression.sh, the lib_*.sh), placeholder sources, a release tag with a sealable list, a look-alike table, a
# previous-crossing review heading, an audit ledger with every file CLEAN, and a stub pnut-ts on PATH that answers --version (the version
# STUB_PNUT_VERSION names, v1.55.13 by default; nothing at all under STUB_PNUT_SILENT) and records any other call.
# check_debug_cap.sh, check_single_driver.sh and pnut-term-ts are tripwires there: each records that it was started
# (in the file TRIP names, by default the one the last section reads), and none may be. check_single_driver.sh passes
# under STUB_GATE=pass, for the cases that open a seal.
#
# The scratch project declares its own source scope (.claude/baton-flip.conf, the file lib_scope.sh reads): its two
# source directories. Nothing is read from this tree's .claude/.
#
# THE FLIP HOOK IS THE PROJECT'S OWN. tools/baton_pre_flip_hook.sh is not a tracked file, so it is copied at test time
# from this tree's tools/ or, when this tree is a linked worktree that has none, from the tools/ of the repository's
# main worktree; with neither the test cannot run (exit 2). It runs unchanged. What it calls that would compile is
# what the scratch project stubs: pnut-ts (the stub above), and check_debug_cap.sh (the tripwire; the hook starts it
# only when no pass is recorded, and sheet_ready.sh runs the hook beside its own stand-in for it). The DEBUG-data
# record the hook looks up is written by cap_record below, with lib_cap_record.sh's own key.
# One case uses a stand-in hook, for the one behaviour the real hook cannot be made to show: a hook that ends with an
# exit and a message sheet_ready.sh does not know (a two-line script that prints one line and exits 3).
#
# Cases:
#   clean        a sheet in source form with nothing wrong: exit 0, READY TO SEAL, no row REFUSED; what only a seal
#                can judge is listed NEEDS-SEAL (the gate, the builds, the sealed form of each bench line, a release
#                row's content), and the last block's runner lines are listed for a human
#   one fault    a sheet carrying one of five independent faults is reported with that fault alone: the catalog's
#                compiler pin (with the sheet's own pin line, which the same compiler breaks), a prose span naming a
#                runner, a look-alike card without its mark, no DEBUG-data record, a release source that is not placed
#   all five     a sheet carrying all five is reported with all five in one run, exit 1
#   others       a formatting line with no --card; a seal scope that is not committed (reported, and the other checks
#                still judged); a release tree that is not made (and the check makes none); a formatter with no card
#                symbols, a compound command and a runner with no sealed path, three more at once; a run_regression.sh
#                line whose --layer its --seal would refuse
#   release trees  the trees asked for are those of the commands' release sources: a tree named in prose asks for none
#   the hook's rows  a Build SHA that names no commit, and one that names a commit of other source, each alone; the
#                same behind a compiler-pin refusal; staged changes; an uncommitted scope with a wrong pin and a wrong
#                Build SHA, all three rows in one run; a sheet with no pin line and one with no Build SHA line
#                (NOT-PRESENT, not OK, not refused)
#   the seal at --out  a seal of another commit there is refused, a seal of this tree is not, and none is made
#   --allow-dirty  untracked files in tools/ refuse the seal's tree without it and not with it
#   could not judge   with the flip hook absent, with a hook that ends unknown, and with the look-alike table's plan
#                unreadable, the run ends 2 (nothing refused) and says which rows were not run
#   builds nothing    across every case: the compiler was asked only for its version, no tripwire was started, no seal
#                directory and no sweep transcript was made, and git sees the tree as it was
#   the tools' new modes, and their defaults   check_suite_audits.sh --sheet without --all gives, byte for byte, the
#                output and exit of the tool as committed at CSA_BASE, on a sheet with two faults and on a sheet whose
#                first refusal is a later rule; with --all it prints every rule, and a rule that cannot judge ends it
#                2; --unsealed closes placement NEEDS-SEAL for a release source and OK without one; --bench-lines
#                lists the bench lines with their sheet lines; seal_build.sh --check-lines opens no seal;
#                release_tree.sh --check makes nothing; catalog_pass.sh --seal-check builds nothing;
#                run_regression.sh --seal-check meets every refusal its --seal meets before the first build
#   a line with its own --seal   seal_build.sh reads a run_regression.sh line that carries --seal as a container-side
#                command and one that carries --seal-check as not consumed, the same with and without --check-lines
#   lib_seal.sh  seal_open and seal_add still refuse what they refused before they were split into seal_tree_ready,
#                seal_header_current and seal_add_check: each refusal stops a seal before the gate, before a build
#                and before a row is written, and the control reaches the gate, and the build
#   usage        no sheet, a bad --card and an unknown option are exit 64; an unreadable sheet is exit 2
#   portability  sheet_ready.sh and this test hold none of the constructs bash 3.2 lacks
#
# Exit: 0 all checks held | 1 a check found a fault | 2 the scratch project could not be made
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
CSA_BASE="c8ce0579"     # the commit whose check_suite_audits.sh the default --sheet path is compared with
W="$(mktemp -d "${TMPDIR:-/tmp}/test_sheet_ready.XXXXXX")" || { echo "test_sheet_ready: no scratch directory"; exit 2; }
trap 'rm -rf "$W"' EXIT
. "$HERE/lib_test.sh" || { echo "test_sheet_ready: cannot source lib_test.sh"; exit 2; }
TAB="$(printf '\t')"

# --- the scratch project ---------------------------------------------------------------------
P="$W/proj"
T="$P/tools"
STUB="$W/stub"
mkdir -p "$T" "$P/.claude" "$P/src/UTILS" "$P/src/regression-tests" "$P/diagnostic-tests" "$P/DOCs/Plans" "$P/DOCs/Analysis" "$W/bin" "$STUB" || exit 2
for f in sheet_ready.sh seal_build.sh check_suite_audits.sh release_tree.sh release_tree_edit.py catalog_pass.sh run_regression.sh \
         run_test.sh catalog_generate.py card_gate.py catalog_expect.json; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "test_sheet_ready: cannot copy $f"; exit 2; }
done
cp "$REAL_ROOT"/tools/lib_*.sh "$T/" || { echo "test_sheet_ready: cannot copy the libraries"; exit 2; }
# the scratch project's own scope declaration: the two source directories made above
SCOPE_A="src/"; SCOPE_B="diagnostic-tests/"
printf 'SOURCE_SHA_SCOPE=%s %s\n' "$SCOPE_A" "$SCOPE_B" > "$P/.claude/baton-flip.conf" || exit 2
. "$T/lib_scope.sh" || exit 2
scope_load "$P" || exit 2

# the tripwires, and the compiler that only says its version
printf '#!/bin/sh\necho "check_debug_cap.sh $*" >> "${TRIP:-%s/trip.txt}"\nexit 1\n' "$STUB" > "$T/check_debug_cap.sh"
printf '#!/bin/sh\necho "check_single_driver.sh $*" >> "${TRIP:-%s/trip.txt}"\n[ "${STUB_GATE:-}" = pass ] && exit 0\nexit 1\n' "$STUB" > "$T/check_single_driver.sh"
printf '#!/bin/sh\n[ -n "${STUB_PNUT_SILENT:-}" ] && exit 0\n[ "$1" = "--version" ] && { echo "PNut-TS: v${STUB_PNUT_VERSION:-1.55.13}"; exit 0; }\necho "pnut-ts $*" >> "${TRIP:-%s/trip.txt}"\nexit 1\n' "$STUB" > "$W/bin/pnut-ts"
printf '#!/bin/sh\necho "pnut-term-ts $*" >> "${TRIP:-%s/trip.txt}"\nexit 1\n' "$STUB" > "$W/bin/pnut-term-ts"
chmod +x "$W/bin/pnut-ts" "$W/bin/pnut-term-ts" "$T"/*.sh
export PATH="$W/bin:$PATH"

# the flip hook: the project's own, from this tree or from the repository's main worktree
HOOK_SRC=""
COMMON="$(git -C "$REAL_ROOT" rev-parse --git-common-dir 2>/dev/null)"
for d in "$REAL_ROOT" "$(case "$COMMON" in /*) dirname "$COMMON" ;; esac)"; do
    if [ -n "$d" ] && [ -r "$d/tools/baton_pre_flip_hook.sh" ]; then HOOK_SRC="$d/tools/baton_pre_flip_hook.sh"; break; fi
done
[ -n "$HOOK_SRC" ] || { echo "test_sheet_ready: the project's tools/baton_pre_flip_hook.sh is in neither this tree nor the main worktree"; exit 2; }
cp "$HOOK_SRC" "$W/hook.keep" || exit 2
cp "$W/hook.keep" "$T/baton_pre_flip_hook.sh"
printf '*.bin\n*.lst\nlogs/\n.pnut-cache/\n__pycache__/\nbaton_pre_flip_hook.sh\n' > "$P/.gitignore"

gitc() { git -C "$P" -c user.email=selftest@example.invalid -c user.name=selftest "$@"; }
for k in src/UTILS/SD_card_identify src/UTILS/SD_FAT32_audit src/UTILS/SD_format_card src/UTILS/isp_format_utility \
         src/regression-tests/SD_RT_mount_tests; do
    echo "' placeholder for $k" > "$P/$k.spin2"
done
gitc init -q . && gitc add -A && gitc commit -q -m release || { echo "test_sheet_ready: cannot make the scratch repository"; exit 2; }
gitc tag v9.9.9
RSHA="$(gitc rev-parse HEAD)"
RSHA8="$(printf '%s' "$RSHA" | cut -c1-8)"
# every program catalog_pass.sh's visit runs is a file of the project, as the sheet gate will judge each
LISTED="$( cd "$T" && ./catalog_pass.sh --list-binaries 2>/dev/null )" || { echo "test_sheet_ready: catalog_pass.sh --list-binaries does not run in the scratch project"; exit 2; }
for b in $LISTED; do
    s="${b#../}"; s="${s%.bin}.spin2"
    mkdir -p "$(dirname "$P/$s")"
    [ -f "$P/$s" ] || echo "' placeholder for $s" > "$P/$s"
done
printf '{"generators": {}, "tags": {}, "sealable": {"v9.9.9": {"programs": ["src/UTILS/SD_card_identify.spin2", "src/UTILS/SD_format_card.spin2"], "guarded": "src/UTILS/SD_format_card.spin2", "guard_object": "src/UTILS/isp_format_utility.spin2", "commit": "%s"}}}\n' "$RSHA" > "$T/release_tree_edits.json"
printf '%s\n' '| Look-alikes | Card | Mark | Source |' '|---|---|---|---|' \
    '| Lexar Silver Plus 128 GB | `$300E_D10C` | VIOLET | t |' '| | `$300E_D3B0` | UNMARKED | t |' '' 'after the table' \
    > "$P/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
printf '# the audit\n\n## Retrospective — crossing 4\n\nwritten.\n' > "$P/DOCs/Analysis/PROCESS-VELOCITY-AUDIT-2026-11-12.md"
: > "$T/suite_audit_ledger.tsv"
gitc add -A && gitc commit -q -m sources || exit 2
SSHA="$(gitc rev-parse HEAD)"
# the ledger: every source CLEAN, and the utilities on the roster
for s in $( cd "$P" && git ls-files 'src/*.spin2' 'diagnostic-tests/*.spin2' ); do
    case "$s" in
        src/regression-tests/SD_RT_*_tests.spin2) ;;
        *) printf '#roster\t%s\ta fixture program\n' "$s" >> "$T/suite_audit_ledger.tsv" ;;
    esac
    printf '%s\tdeep\t%s\tDOCs/a.md\tclean\tfixture\n%s\tadversarial\t%s\tDOCs/b.md\tclean\tfixture\n' "$s" "$SSHA" "$s" "$SSHA" >> "$T/suite_audit_ledger.tsv"
done
gitc add -A && gitc commit -q -m ledger || exit 2
HEAD7="$(gitc rev-parse --short=7 HEAD)"
RSHA7="$(gitc rev-parse --short=7 "$RSHA")"

# cap_record: the DEBUG-data gate's record for the scope and the compiler as the stub reports it now (lib_cap_record.sh)
cap_record() {
    rm -rf "$T/logs/pre_flip_debug_cap"
    (
        . "$T/lib_cap_record.sh"
        CAP_ROOT="$P"
        cap_key "$T" "$(cap_scope_sha "${SOURCE_SCOPE[@]}")"
        cap_record_write "$T" ALL-SUITES
    )
}
# the framework's proof: a green apparatus stamp for the scratch project's framework as it is (lib_verdict.sh)
mkdir -p "$T/logs"
( . "$T/lib_verdict.sh"; rv_apparatus_write_stamp "$T/logs/apparatus_green.txt" "$(rv_framework_digest "$P")" green ) \
    || { echo "test_sheet_ready: cannot write the apparatus stamp"; exit 2; }
# the release tree the clean sheet's release step is built from
"$T/release_tree.sh" v9.9.9 >/dev/null 2>&1 || { echo "test_sheet_ready: release_tree.sh cannot make the scratch tag's tree"; exit 2; }
cap_record

# --- the sheets -----------------------------------------------------------------------------------
# sheet <file> [<words>...]: the clean sheet, changed by each word:
#   prose      a sentence that names a runner outside a command
#   lookalike  a line naming a look-alike card by its PSN alone
#   release    a step built from a release-tree source the tag does not list
#   norelease  no step built from a release tree             treeprose   a sentence naming a release tree no command uses
#   nokind     the visit does not say discovery or certification      certification   it says certification
#   noleft     no "Left out on purpose" paragraph
#   orphan     a step with a bench line that no block names           after   a bench line after the block table
#   badlines   a formatter with no card symbols, a compound command and a runner with no sealed path
#   badlayer   a run_regression.sh step with a --layer that is none
#   nopin      no "Compiler pin:" line                                nosha   no "Build SHA" line
#   badsha     a Build SHA that names no commit                       oldsha  one that names the release commit
sheet() {
    local f="$1" w kind="**This visit is discovery.** Its reds are findings, not verdicts." left="**Left out on purpose:** the second card, a later visit."
    local extra_steps="" extra_text="" tail_text="" b2="CAT, V-ID" b2_more="" pin="Compiler pin: PNut-TS: v1.55.13" sha="Build SHA: $HEAD7"
    local vid='| V-ID | the release identify | `./run_test.sh logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2 -t 60` |'
    shift
    for w in "$@"; do
        case "$w" in
            prose)     extra_text="${extra_text}Then run_test.sh runs the suite once more by hand.
" ;;
            lookalike) extra_text="${extra_text}Card \`\$300E_D10C\` is seated first.
" ;;
            treeprose) extra_text="${extra_text}The tree \`logs/release-trees/v0.0.1/\` is an older release's, and no step here builds from it.
" ;;
            release)   extra_steps="${extra_steps}| V-AU | the release's audit | \`./run_test.sh logs/release-trees/v9.9.9/src/UTILS/SD_FAT32_audit.spin2 -t 60\` |
"; b2_more="$b2_more, V-AU" ;;
            norelease) vid=""; b2="CAT" ;;
            nokind)    kind="Its reds are findings." ;;
            certification) kind="**This visit is certification.**" ;;
            noleft)    left="" ;;
            nopin)     pin="" ;;
            nosha)     sha="" ;;
            badsha)    sha="Build SHA: fedcba9876543210" ;;
            oldsha)    sha="Build SHA: $RSHA7" ;;
            orphan)    extra_steps="${extra_steps}| SWEEP | the mount suite once more | \`./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 9000\` |
" ;;
            after)     tail_text="Then, with the card still seated: \`./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 9000\`
" ;;
            badlayer)  extra_steps="${extra_steps}| LX | a layer that is none | \`./run_regression.sh --layer L5 --no-reformat\` |
"; b2_more="$b2_more, LX" ;;
            badlines)  extra_steps="${extra_steps}| FX | a format of whatever is seated | \`./run_test.sh ../src/UTILS/SD_format_card.spin2 -t 60\` |
| CD | from the wrong directory | \`cd tools && ./run_test.sh ../src/UTILS/SD_card_identify.spin2\` |
| SW | the clock sweep | \`./run_spi_sweep.sh --card 1\` |
"; b2_more="$b2_more, FX, CD, SW" ;;
        esac
    done
    {
        printf '%s\n' '# Round T -- the fixture sheet' '' "$pin" "$sha" '' \
            '# CROSSING 5 -- THE FIXTURE VISIT' '' "$kind" '' "$left" ''
        printf '%s' "$extra_text"
        printf '%s\n' '' '#### The step catalog' '' '| step | what it is | command |' '|---|---|---|' \
            '| ID | does the card answer | `./run_test.sh ../src/UTILS/SD_card_identify.spin2 -t 60` |' \
            '| M | the mount suite | `./run_test.sh ../src/regression-tests/SD_RT_mount_tests.spin2 -t 120` |' \
            '| F | our format | `./run_regression.sh --reformat-only` |' \
            '| CAT | the catalog visit | `./catalog_pass.sh 00000F14` |'
        [ -z "$vid" ] || printf '%s\n' "$vid"
        printf '%s' "$extra_steps"
        printf '%s\n' '' '#### The card blocks' '' '| block | card | steps, in order |' '|---|---|---|' \
            '| 1 | Lexar Silver Plus 128 GB, VIOLET `$300E_D10C` | ID, M, F |' \
            "| 2 | the same card, left seated | $b2$b2_more |" '' 'Hand back after block 2.'
        printf '%s' "$tail_text"
    } > "$f"
}

# ready <sheet> [<options>...]: runs the scratch project's sheet_ready.sh; sets OUT, RC and REFUSED (the checks whose
# verdict is REFUSED, sorted, each followed by ";")
ready() {
    OUT="$( "$T/sheet_ready.sh" --sheet "$@" 2>&1 )"; RC=$?
    REFUSED="$(printf '%s\n' "$OUT" | awk 'substr($0, 111) ~ /^REFUSED/ { n = substr($0, 3, 58); sub(/ +$/, "", n); print n }' | LC_ALL=C sort | tr '\n' ';')"
}
# verdict_of <check>: the verdict the last run's table gives the check
verdict_of() {
    printf '%s\n' "$OUT" | awk -v c="$1" '{ n = substr($0, 3, 58); sub(/ +$/, "", n) } n == c { print substr($0, 111); exit }'
}
# rows <check>;...: the checks sorted as REFUSED holds them
rows() {
    printf '%s' "$1" | tr ';' '\n' | grep . | LC_ALL=C sort | tr '\n' ';'
}
pair_differs() { if [ "$2" != "$3" ]; then ok; else bad "$1: the fault and its control both gave [$2]"; fi; }

R_LINES="runner lines are read by the seal (consumed)"
R_FMT="the formatter's lines carry their card symbols"
R_CARD="the cards a formatting line needs (--card)"
R_REL="release sources: tree held to its tag, program sealable"
R_PATH="every runner has a sealed path (no bench compile)"
R_CATPIN="the catalog's compiler pin (PINNED_PNUT)"
R_TREE="the tree a seal needs (seal scope clean and committed)"
R_SEALDIR="a seal already at --out is this tree's"
R_TREES="release trees are made and current"
R_LOOK="look-alike cards are named with their mark"
R_CAP="DEBUG-data gate record for this scope and compiler"
R_PLACE="every command's source is placed"
R_HSCOPE="the source scope is committed, nothing staged (flip)"
R_HPIN="the sheet's Compiler pin line is the installed compiler"
R_HSHA="the sheet's Build SHA lines build the source in scope"
R_KIND="the visit says discovery or certification"
R_LEFT="the visit names the discovery still open"
R_LAST="a discovery sheet's last step is the hand-back"
CARD="--card 00000F14"
S="$P/DOCs/Plans/sheet.md"

# --- clean ----------------------------------------------------------------------------------------
sheet "$S"
STATUS_BEFORE="$(gitc status --porcelain --untracked-files=all)"     # the sheet, which the test writes, and nothing else
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "clean: exit 0" "$RC" 0
expect_eq  "clean: no check is REFUSED" "$REFUSED" ""
expect_has "clean: it says READY TO SEAL" "$OUT" "sheet_ready: READY TO SEAL -- 0 check(s) refused"
expect_has "clean: nothing could not be judged, and no line is missing" "$OUT" " 0 could not judge, 0 not present,"
expect_lacks "clean: no check went unjudged" "$OUT" "NOT-RUN(the gate ended"
expect_eq  "clean: the seal's line reader read every runner line" "$(verdict_of "$R_LINES")" "OK"
expect_eq  "clean: the catalog's pin is the stub's version" "$(verdict_of "$R_CATPIN")" "OK"
expect_eq  "clean: the release tree is found made" "$(verdict_of "$R_TREES")" "OK (v9.9.9)"
expect_eq  "clean: the tree a seal needs is clean" "$(verdict_of "$R_TREE")" "OK"
expect_eq  "clean: no seal stands at the default --out" "$(verdict_of "$R_SEALDIR")" "OK"
expect_eq  "clean: the look-alike is named with its mark" "$(verdict_of "$R_LOOK")" "OK"
expect_eq  "clean: the DEBUG-data record is found" "$(verdict_of "$R_CAP")" "OK"
expect_eq  "clean: the flip's scope check passes" "$(verdict_of "$R_HSCOPE")" "OK"
expect_eq  "clean: the sheet's compiler pin is the installed one" "$(verdict_of "$R_HPIN")" "OK"
expect_eq  "clean: the sheet's Build SHA builds the source in scope" "$(verdict_of "$R_HSHA")" "OK"
expect_eq  "clean: the visit is discovery" "$(verdict_of "$R_KIND")" "OK (discovery)"
expect_eq  "clean: the sealed-lines rule waits for the seal" "$(verdict_of "bench lines run from a seal the sheet pins")" "NEEDS-SEAL"
expect_eq  "clean: the single-driver gate waits for the seal" "$(verdict_of "check_single_driver.sh (a new seal's gate)")" "NEEDS-SEAL (1)"
expect_eq  "clean: the builds wait for the seal" "$(verdict_of "the builds, and the tree unchanged while they run")" "NEEDS-SEAL"
expect_eq  "clean: a release source is placed by its path, and its row's content waits for the seal" "$(verdict_of "$R_PLACE")" "NEEDS-SEAL"
expect_has "clean: the release row's content is named as the seal's to judge" "$OUT" "its manifest row's content is judged at the seal (v9.9.9@$RSHA8"
expect_has "clean: what waits is listed, not passed" "$OUT" "JUDGED AT THE SEAL -- not judged here, and not passed"
expect_has "clean: the source-form bench lines are counted as awaiting the seal" "$OUT" "5 bench runner line(s) are in source form"
expect_has "clean: the last-step rule finds no run outside a block and leaves the rest to a reader" "$(verdict_of "$R_LAST")" "OK+READ (no run outside a card block)"
expect_has "clean: the last block's runner lines are listed for a human" "$OUT" "./catalog_pass.sh 00000F14"
expect_has "clean: the last block is named by its sheet line" "$OUT" "The last block is sheet line 28"
CLEAN_OUT="$OUT"

# --- a sheet carrying one of five independent faults -------------------------------------------------
# 1 the compiler is not the catalog's pin (and so not the sheet's own pin line either)
export STUB_PNUT_VERSION=1.55.12
cap_record
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "pin alone: exit 1" "$RC" 1
expect_eq  "pin alone: the two compiler pins are refused, and nothing else" "$REFUSED" "$(rows "$R_CATPIN;$R_HPIN")"
expect_has "pin alone: the catalog's refusal names the pin and what was found" "$OUT" "pnut-ts must report v1.55.13 to seal a catalog visit, found '1.55.12'"
expect_has "pin alone: it names its sheet line" "$OUT" "sheet line 20: ./catalog_pass.sh 00000F14"
expect_has "pin alone: it names what clears it" "$OUT" "fix: install the compiler the catalog pins"
expect_has "pin alone: the hook's refusal is the hook's own words" "$OUT" "the sheet pins 'PNut-TS: v1.55.13' but the installed compiler is 'PNut-TS: v1.55.12'"
expect_eq  "pin alone: the Build SHA behind the pin's refusal is judged, and passes" "$(verdict_of "$R_HSHA")" "OK"
unset STUB_PNUT_VERSION
cap_record

# 2 a prose span names a runner
sheet "$S" prose
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "prose alone: exit 1" "$RC" 1
expect_eq  "prose alone: the line reader refuses, and nothing else" "$REFUSED" "$(rows "$R_LINES")"
expect_has "prose alone: the line is shown with its number" "$OUT" "sheet line 12: Then run_test.sh runs the suite once more by hand."
expect_has "prose alone: it is NOT CONSUMED, as the seal says it" "$OUT" "NOT CONSUMED (bare)"
expect_has "prose alone: it names what clears it" "$OUT" "name the step by its id and not the runner"

# 3 a look-alike without its mark
sheet "$S" lookalike
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "look-alike alone: exit 1" "$RC" 1
expect_eq  "look-alike alone: the look-alike rule refuses, and nothing else" "$REFUSED" "$(rows "$R_LOOK")"
expect_has "look-alike alone: the line, its number and the mark it lacks" "$OUT" 'line 12: $300ED10C is VIOLET and the line does not say so next to it'
expect_has "look-alike alone: it names what clears it" "$OUT" "name it by brand, model, capacity and mark, then the PSN"

# 4 no DEBUG-data record
sheet "$S"
rm -rf "$T/logs/pre_flip_debug_cap"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no record alone: exit 1" "$RC" 1
expect_eq  "no record alone: the record rule refuses, and nothing else" "$REFUSED" "$(rows "$R_CAP")"
expect_has "no record alone: the command to run is named" "$OUT" "tools/check_debug_cap.sh --suites"
expect_has "no record alone: it is judged on the sheet as sealed" "$OUT" "the record is the one the sheet needs once sealed"
cap_record

# 5 a release source that is not placed
sheet "$S" release
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "release alone: exit 1" "$RC" 1
expect_eq  "release alone: the seal's release check and the gate's placement refuse, and nothing else" "$REFUSED" "$(rows "$R_REL;$R_PLACE")"
expect_has "release alone: the gate names the list the program is not on" "$OUT" "src/UTILS/SD_FAT32_audit.spin2 is not one of the sealable programs of tag v9.9.9"
expect_has "release alone: the seal names it too" "$OUT" "is not on the sealable list of release tree v9.9.9"
expect_has "release alone: the line is shown with its number" "$OUT" "sheet line 22: ./run_test.sh logs/release-trees/v9.9.9/src/UTILS/SD_FAT32_audit.spin2 -t 60"

# --- all five in one sheet, one run -----------------------------------------------------------------
sheet "$S" prose lookalike release
rm -rf "$T/logs/pre_flip_debug_cap"
export STUB_PNUT_VERSION=1.55.12
# shellcheck disable=SC2086
ready "$S" $CARD
unset STUB_PNUT_VERSION
expect_eq  "all five: exit 1" "$RC" 1
expect_eq  "all five: every one is refused in the one run" "$REFUSED" "$(rows "$R_CATPIN;$R_HPIN;$R_LINES;$R_LOOK;$R_CAP;$R_REL;$R_PLACE")"
expect_has "all five: 1 the compiler pin" "$OUT" "pnut-ts must report v1.55.13 to seal a catalog visit, found '1.55.12'"
expect_has "all five: 2 the prose span" "$OUT" "Then run_test.sh runs the suite once more by hand."
expect_has "all five: 3 the look-alike" "$OUT" '$300ED10C is VIOLET and the line does not say so next to it'
expect_has "all five: 4 the DEBUG-data record" "$OUT" "the sheet has no recorded DEBUG-data gate pass"
expect_has "all five: 5 the release source" "$OUT" "a release tree's source that is not placed"
expect_has "all five: the summary counts them" "$OUT" "sheet_ready: NOT READY -- 7 check(s) refused"
pair_differs "all five against the clean sheet" "$OUT" "$CLEAN_OUT"
cap_record

# --- other refusals a sheet can meet ----------------------------------------------------------------
sheet "$S"
ready "$S"
expect_eq  "no --card: exit 1" "$RC" 1
expect_eq  "no --card: the formatting line is refused, and nothing else" "$REFUSED" "$(rows "$R_CARD")"
expect_has "no --card: the line and the runner's own reason" "$OUT" "the run formats the card, and no --seal-card names one"
expect_has "no --card: it names what clears it" "$OUT" "give --card <PSN, 8 hex digits> for each card this line may format"

sheet "$S" badlines
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "three line faults: exit 1" "$RC" 1
expect_has "three line faults: the formatter without its card symbols" "$REFUSED" "$R_FMT;"
expect_has "three line faults: the compound command" "$REFUSED" "$R_LINES;"
expect_has "three line faults: the runner with no sealed path" "$REFUSED" "$R_PATH;"
expect_has "three line faults: the formatter's missing symbols are named" "$OUT" "FORMAT_EXPECT_CID FORMAT_PSN_0_<digit>"
expect_has "three line faults: the sweep's reason" "$OUT" "run_spi_sweep.sh compiles on the bench and has no sealed path"

sheet "$S" badlayer
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a --layer that is none: exit 1" "$RC" 1
expect_has "a --layer that is none: the line reader refuses the line, as its --seal would" "$REFUSED" "$R_LINES;"
expect_has "a --layer that is none: the runner's own reason" "$OUT" "--layer takes L0, L1, L2, L3 or L4"
expect_has "a --layer that is none: its sheet line" "$OUT" "sheet line 22: ./run_regression.sh --layer L5 --no-reformat"

sheet "$S"
echo "' an uncommitted program" > "$P/src/UTILS/SD_new_program.spin2"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "uncommitted scope: exit 1" "$RC" 1
expect_has "uncommitted scope: the tree a seal needs is refused" "$REFUSED" "$R_TREE;"
expect_has "uncommitted scope: the flip's own check refuses too" "$REFUSED" "$R_HSCOPE;"
expect_has "uncommitted scope: the hook's own words" "$OUT" "baton_pre_flip_hook: the source scope is not clean:"
expect_has "uncommitted scope: the file is named" "$OUT" "src/UTILS/SD_new_program.spin2"
expect_eq  "uncommitted scope: the other checks are still judged (the look-alike rule)" "$(verdict_of "$R_LOOK")" "OK"
expect_eq  "uncommitted scope: the other checks are still judged (the line reader)" "$(verdict_of "$R_LINES")" "OK"
expect_eq  "uncommitted scope: the pin behind the scope's refusal is judged, and passes" "$(verdict_of "$R_HPIN")" "OK"
expect_eq  "uncommitted scope: the Build SHA behind it is judged, and passes" "$(verdict_of "$R_HSHA")" "OK"
# the same tree, a compiler that is not the pin and a Build SHA that names no commit: the hook's three rows in one run
sheet "$S" badsha
export STUB_PNUT_VERSION=1.55.12
# shellcheck disable=SC2086
ready "$S" $CARD
unset STUB_PNUT_VERSION
expect_has "three hook faults: the scope" "$REFUSED" "$R_HSCOPE;"
expect_has "three hook faults: the pin, behind the scope's refusal" "$REFUSED" "$R_HPIN;"
expect_has "three hook faults: the Build SHA, behind both" "$REFUSED" "$R_HSHA;"
expect_has "three hook faults: the pin's reason is the hook's" "$OUT" "the sheet pins 'PNut-TS: v1.55.13' but the installed compiler is 'PNut-TS: v1.55.12'"
expect_has "three hook faults: the Build SHA's reason is the hook's" "$OUT" "the sheet's Build SHA 'fedcba9876543210' names no commit in this repository"
rm -f "$P/src/UTILS/SD_new_program.spin2"

sheet "$S"
mv "$T/logs/release-trees" "$W/release-trees.keep"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no release tree: exit 1" "$RC" 1
expect_eq  "no release tree: release_tree.sh --check and the seal's release check refuse, and nothing else" "$REFUSED" "$(rows "$R_TREES;$R_REL")"
expect_has "no release tree: the seal's reason is the tree's, not a spelling's" "$OUT" ".release-tree is not there"
expect_has "no release tree: it says how the tree is made" "$OUT" "is not made. Make it: $T/release_tree.sh v9.9.9"
expect_eq  "no release tree: the check made none" "$([ -e "$T/logs/release-trees" ] && echo made || echo none)" "none"
mv "$W/release-trees.keep" "$T/logs/release-trees"

# --- the release trees asked for are the commands' -----------------------------------------------------
sheet "$S" treeprose
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a tree named in prose: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_eq  "a tree named in prose: only the command's tree is asked for" "$(verdict_of "$R_TREES")" "OK (v9.9.9)"
sheet "$S" treeprose norelease
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a tree named in prose, no release command: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_has "a tree named in prose, no release command: no tree is asked for" "$(verdict_of "$R_TREES")" "NOT-RUN(no command of the visit builds a source of a release tree)"
expect_eq  "no release command: every source is placed outright" "$(verdict_of "$R_PLACE")" "OK"

# --- the hook's rows ------------------------------------------------------------------------------------
sheet "$S" badsha
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a Build SHA that names no commit: exit 1" "$RC" 1
expect_eq  "a Build SHA that names no commit: refused, alone" "$REFUSED" "$(rows "$R_HSHA")"
expect_has "a Build SHA that names no commit: the hook's own words" "$OUT" "the sheet's Build SHA 'fedcba9876543210' names no commit in this repository"
expect_eq  "a Build SHA that names no commit: the pin before it passes" "$(verdict_of "$R_HPIN")" "OK"
sheet "$S" oldsha
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a Build SHA of other source: refused, alone" "$REFUSED" "$(rows "$R_HSHA")"
expect_has "a Build SHA of other source: the hook's own words" "$OUT" "at the sheet's Build SHA $RSHA7 the source scope last changed at $RSHA"
# behind a compiler-pin refusal
sheet "$S" badsha
export STUB_PNUT_VERSION=1.55.12
cap_record
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a wrong pin and a wrong Build SHA: both are refused in the one run" "$REFUSED" "$(rows "$R_CATPIN;$R_HPIN;$R_HSHA")"
# no pin line: the compiler that broke the pin above breaks nothing the sheet states
sheet "$S" nopin
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no pin line, another compiler: only the catalog's pin is refused" "$REFUSED" "$(rows "$R_CATPIN")"
expect_has "no pin line, another compiler: the row is NOT-PRESENT" "$(verdict_of "$R_HPIN")" "NOT-PRESENT (no 'Compiler pin:' line"
unset STUB_PNUT_VERSION
cap_record
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no pin line: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_has "no pin line: the row is NOT-PRESENT, not OK" "$(verdict_of "$R_HPIN")" "NOT-PRESENT (no 'Compiler pin:' line"
expect_eq  "no pin line: the Build SHA is still judged" "$(verdict_of "$R_HSHA")" "OK"
expect_has "no pin line: the summary counts it" "$OUT" " 1 not present,"
sheet "$S" nosha
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no Build SHA line: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_has "no Build SHA line: the row is NOT-PRESENT, not OK" "$(verdict_of "$R_HSHA")" "NOT-PRESENT (no 'Build SHA' line"
expect_eq  "no Build SHA line: the pin is still judged" "$(verdict_of "$R_HPIN")" "OK"
sheet "$S" nopin nosha
# shellcheck disable=SC2086
ready "$S" $CARD
expect_has "neither line: the summary counts both" "$OUT" "sheet_ready: READY TO SEAL -- 0 check(s) refused"
expect_has "neither line: two not present" "$OUT" " 2 not present,"
# staged changes outside the source scope: the scope's own files are clean, and the flip still refuses
sheet "$S"
echo "a note" > "$P/DOCs/staged-note.md"
gitc add DOCs/staged-note.md
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "staged changes: exit 1" "$RC" 1
expect_eq  "staged changes: the flip's scope check and the DEBUG-data record's refuse; the seal's tree does not" "$REFUSED" "$(rows "$R_HSCOPE;$R_CAP")"
expect_has "staged changes: the hook's own words" "$OUT" "baton_pre_flip_hook: changes are staged but uncommitted:"
expect_lacks "staged changes: it is not the uncommitted-scope refusal" "$OUT" "baton_pre_flip_hook: the source scope is not clean:"
expect_has "staged changes: the file is named" "$OUT" "DOCs/staged-note.md"
expect_has "staged changes: what clears it" "$OUT" "leave nothing staged"
expect_eq  "staged changes: the pin behind the refusal is judged" "$(verdict_of "$R_HPIN")" "OK"
expect_eq  "staged changes: the Build SHA behind the refusal is judged" "$(verdict_of "$R_HSHA")" "OK"
gitc rm -q --cached DOCs/staged-note.md
rm -f "$P/DOCs/staged-note.md"

# --- a seal already at --out ------------------------------------------------------------------------------
# now_header: the header a seal opened on the scratch tree as it is would carry (lib_seal.sh seal_tree_ready)
now_header() {
    ( . "$T/lib_seal.sh" && seal_tree_ready "$P" >/dev/null 2>&1
      printf '# seal head=%s scope=%s pnut=%s dirty=%s gate=single-driver made=2026-01-01T00:00:00Z\n' "$SEAL_NOW_HEAD" "$SEAL_NOW_SCOPE" "$SEAL_NOW_PNUT" "$SEAL_NOW_DIRTY" )
}
mkdir -p "$W/stale" "$W/current"
now_header | sed 's/head=[0-9a-f]*/head=0000000000000000000000000000000000000000/' > "$W/stale/manifest.tsv"
now_header > "$W/current/manifest.tsv"
STALE_SUM="$(cksum < "$W/stale/manifest.tsv")"
# shellcheck disable=SC2086
ready "$S" $CARD --out "$W/stale"
expect_eq  "a stale seal at --out: exit 1" "$RC" 1
expect_eq  "a stale seal at --out: refused, alone" "$REFUSED" "$(rows "$R_SEALDIR")"
expect_has "a stale seal at --out: the seal's own reason" "$OUT" "was opened at head 0000000"
expect_has "a stale seal at --out: what clears it" "$OUT" "seal into another directory (--out DIR)"
expect_eq  "a stale seal at --out: it is left as it was" "$(cksum < "$W/stale/manifest.tsv")" "$STALE_SUM"
# shellcheck disable=SC2086
ready "$S" $CARD --out "$W/current"
expect_eq  "a seal of this tree at --out: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_eq  "a seal of this tree at --out: the row is OK" "$(verdict_of "$R_SEALDIR")" "OK"
# shellcheck disable=SC2086
ready "$S" $CARD --out "$W/never-out"
expect_eq  "no seal at --out: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_eq  "no seal at --out: no directory is made" "$([ -e "$W/never-out" ] && echo made || echo none)" "none"

# --- --allow-dirty ------------------------------------------------------------------------------------------
# an untracked file in tools/: in the seal scope, and outside the source scope the flip and the record are held to
echo "# a desk note" > "$T/desk_note.sh"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "an untracked file in tools/: the seal's tree is refused, alone" "$RC $REFUSED" "1 $(rows "$R_TREE")"
expect_has "an untracked file in tools/: it is named" "$OUT" "tools/desk_note.sh"
# shellcheck disable=SC2086
ready "$S" $CARD --allow-dirty
expect_eq  "--allow-dirty: exit 0, nothing refused" "$RC$REFUSED" "0"
expect_eq  "--allow-dirty: the tree row is OK" "$(verdict_of "$R_TREE")" "OK"
rm -f "$T/desk_note.sh"
# --allow-dirty is the seal's: the flip still refuses an uncommitted source scope
echo "' an uncommitted program" > "$P/src/UTILS/SD_new_program.spin2"
# shellcheck disable=SC2086
ready "$S" $CARD --allow-dirty
expect_eq  "--allow-dirty, an uncommitted source: the seal's tree is not refused" "$(verdict_of "$R_TREE")" "OK"
expect_has "--allow-dirty, an uncommitted source: the flip's scope check still is" "$REFUSED" "$R_HSCOPE;"
rm -f "$P/src/UTILS/SD_new_program.spin2"

# --- the sheet-shape rules --------------------------------------------------------------------------
sheet "$S" nokind
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no kind: the visit that does not say discovery or certification is refused, alone" "$REFUSED" "$(rows "$R_KIND")"
expect_has "no kind: its heading is shown with its number" "$OUT" "sheet line 6: # CROSSING 5 -- THE FIXTURE VISIT"
sheet "$S" noleft
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no left-out paragraph: refused, alone" "$REFUSED" "$(rows "$R_LEFT")"
sheet "$S" orphan
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a step no block names: refused, alone" "$REFUSED" "$(rows "$R_LAST")"
expect_has "a step no block names: its line and number" "$OUT" "sheet line 22: | SWEEP | the mount suite once more"
sheet "$S" after
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a bench line after the block table: refused, alone" "$REFUSED" "$(rows "$R_LAST")"
expect_has "a bench line after the block table: why" "$OUT" "a run after the last card block"
sheet "$S" certification orphan
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "certification: exit 0, the last-step rule is a discovery sheet's" "$RC$REFUSED" "0"
expect_has "certification: the rule says it was not run, and why" "$(verdict_of "$R_LAST")" "NOT-RUN(the visit is certification"
expect_has "certification: the open-discovery list is a human's to read" "$(verdict_of "$R_LEFT")" "OK+READ"

# --- could not judge ----------------------------------------------------------------------------------
sheet "$S"
rm -f "$T/baton_pre_flip_hook.sh"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no hook: exit 2, nothing refused and a check not judged" "$RC$REFUSED" "2"
expect_has "no hook: the row says why" "$(verdict_of "$R_HSCOPE")" "NOT-RUN(tools/baton_pre_flip_hook.sh is not in this tree)"
expect_has "no hook: the summary says NOT JUDGED" "$OUT" "sheet_ready: NOT JUDGED -- 0 check(s) refused"
# the stand-in: a hook that ends with an exit and a message that are none of the real hook's
printf '#!/bin/sh\necho "the stand-in hook ends here" >&2\nexit 3\n' > "$T/baton_pre_flip_hook.sh"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "a hook that ends unknown: exit 2, nothing refused" "$RC$REFUSED" "2"
expect_has "a hook that ends unknown: the scope row is not passed" "$(verdict_of "$R_HSCOPE")" "NOT-RUN(the hook ended exit 3: the stand-in hook ends here)"
expect_has "a hook that ends unknown: the pin row is not passed" "$(verdict_of "$R_HPIN")" "NOT-RUN(the hook ended exit 3"
expect_has "a hook that ends unknown: the Build SHA row is not passed" "$(verdict_of "$R_HSHA")" "NOT-RUN(the hook ended exit 3"
expect_has "a hook that ends unknown: three rows could not judge" "$OUT" " 3 could not judge,"
cp "$W/hook.keep" "$T/baton_pre_flip_hook.sh"
# a rule of the sheet gate that cannot judge: the look-alike table's plan is not there to read
mv "$P/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md" "$W/plan.keep"
# shellcheck disable=SC2086
ready "$S" $CARD
expect_eq  "no look-alike plan: exit 2, nothing refused" "$RC$REFUSED" "2"
expect_has "no look-alike plan: the rule's row says it was not run, and why" "$(verdict_of "$R_LOOK")" "NOT-RUN(check_suite_audits: cannot read the look-alike table's plan"
OUT6="$( "$T/check_suite_audits.sh" --sheet "$S" --unsealed 2>&1 )"; R6=$?
expect_eq  "check_suite_audits.sh --unsealed, a rule that cannot judge and none refused: exit 2" "$R6" 2
expect_has "--unsealed: the rule is closed CANNOT-JUDGE" "$OUT6" "RULE look-alikes: CANNOT-JUDGE"
expect_has "--unsealed: the closing line counts it" "$OUT6" "ALL: 0 rule(s) refused, 1 could not judge"
OUT7="$( "$T/check_suite_audits.sh" --sheet "$S" --all 2>&1 )"; R7=$?
expect_has "check_suite_audits.sh --all: the rule is closed CANNOT-JUDGE, and the gate goes on" "$OUT7" "RULE look-alikes: CANNOT-JUDGE"
expect_has "--all: the rules after it are still judged" "$OUT7" "RULE audit-state: "
expect_eq  "--all: a refusal elsewhere (the source-form lines) outranks it in the exit" "$R7" 1
OUT8="$( "$T/check_suite_audits.sh" --sheet "$S" 2>&1 )"; R8=$?
expect_eq  "check_suite_audits.sh --sheet, as ever: a plan that cannot be read ends the gate 2" "$R8" 2
mv "$W/plan.keep" "$P/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"

# --- the tools' new modes, and their defaults ------------------------------------------------------------
sheet "$S" lookalike prose
rm -rf "$T/logs/pre_flip_debug_cap"
OUT1="$( "$T/check_suite_audits.sh" --sheet "$S" 2>&1 )"; R1=$?
OUT2="$( "$T/check_suite_audits.sh" --sheet "$S" --all 2>&1 )"; R2=$?
expect_eq  "check_suite_audits.sh --sheet, as ever: exit 1 at its first refusal" "$R1" 1
expect_has "check_suite_audits.sh --sheet, as ever: the first refusal (the look-alike)" "$OUT1" "the sheet names a look-alike card without its mark"
expect_lacks "check_suite_audits.sh --sheet, as ever: no later rule is reached" "$OUT1" "DEBUG-data gate pass"
expect_lacks "check_suite_audits.sh --sheet, as ever: no RULE line" "$OUT1" "RULE "
expect_eq  "check_suite_audits.sh --sheet --all: exit 1" "$R2" 1
expect_has "--all: the look-alike rule" "$OUT2" "RULE look-alikes: REFUSED"
expect_has "--all: and the DEBUG-data rule after it" "$OUT2" "RULE debug-data: REFUSED"
expect_has "--all: and the sealed-lines rule, which a source-form sheet fails outright" "$OUT2" "RULE sealed-lines: REFUSED"
expect_has "--all: a rule with nothing to refuse" "$OUT2" "RULE retrospective: OK"
expect_has "--all: its closing line" "$OUT2" "ALL: "
expect_eq  "--all: eleven rules, each closed once" "$(printf '%s\n' "$OUT2" | grep -c '^RULE ')" 11

# the default --sheet path against the tool as committed at CSA_BASE: the same bytes on each stream, the same exit
# csa_run <name>: the scratch project's check_suite_audits.sh --sheet on $S, its streams and exit kept under the name
csa_run() {
    "$T/check_suite_audits.sh" --sheet "$S" > "$W/csa.$1.out" 2> "$W/csa.$1.err"
    echo $? > "$W/csa.$1.rc"
}
# csa_same <what>: the sheet at $S gives the same from the tool as it is and from the committed one
csa_same() {
    csa_run now
    cp "$T/check_suite_audits.sh" "$W/csa_now.sh"
    cp "$W/csa_base.sh" "$T/check_suite_audits.sh"
    csa_run base
    cp "$W/csa_now.sh" "$T/check_suite_audits.sh"
    expect_eq "check_suite_audits.sh --sheet against $CSA_BASE, $1: the same exit" "$(cat "$W/csa.now.rc")" "$(cat "$W/csa.base.rc")"
    if cmp -s "$W/csa.now.out" "$W/csa.base.out"; then ok; else bad "check_suite_audits.sh --sheet against $CSA_BASE, $1: stdout differs"; fi
    if cmp -s "$W/csa.now.err" "$W/csa.base.err"; then ok; else bad "check_suite_audits.sh --sheet against $CSA_BASE, $1: stderr differs"; fi
}
if git -C "$REAL_ROOT" show "$CSA_BASE:tools/check_suite_audits.sh" > "$W/csa_base.sh" 2>/dev/null && [ -s "$W/csa_base.sh" ]; then
    csa_same "two faults (a look-alike, no DEBUG-data record)"
    expect_eq "the two-fault comparison ended at a refusal, not a usage error" "$(cat "$W/csa.base.rc")" 1
    expect_has "the two-fault comparison is of the look-alike refusal" "$(cat "$W/csa.base.err")" "the sheet names a look-alike card without its mark"
    cap_record
    # read as it is written, the source-form sheet names the mount suite: with that suite's record the first refusal
    # is the sealed-lines rule's
    ( . "$T/lib_cap_record.sh"; CAP_ROOT="$P"; cap_key "$T" "$(cap_scope_sha "${SOURCE_SCOPE[@]}")"; cap_record_write "$T" SD_RT_mount_tests.spin2 )
    sheet "$S"
    csa_same "a later rule first (the source-form bench lines)"
    expect_has "the later-rule comparison is of the sealed-lines refusal" "$(cat "$W/csa.base.err")" "bench runner lines that do not run from a seal the sheet pins"
    sheet "$S" lookalike prose
    mv "$P/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md" "$W/plan.keep"
    csa_same "a rule that cannot judge (no look-alike plan)"
    expect_eq "the cannot-judge comparison ended 2" "$(cat "$W/csa.base.rc")" 2
    mv "$W/plan.keep" "$P/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
else
    bad "check_suite_audits.sh --sheet against $CSA_BASE: git cannot show $CSA_BASE:tools/check_suite_audits.sh, so the default path is not compared"
fi
expect_eq  "the tool compared is put back as it was" "$(cmp -s "$REAL_ROOT/tools/check_suite_audits.sh" "$T/check_suite_audits.sh" && echo same || echo differs)" "same"
cap_record
sheet "$S"
OUT3="$( "$T/check_suite_audits.sh" --sheet "$S" --bench-lines 2>&1 )"; R3=$?
expect_eq  "check_suite_audits.sh --bench-lines: exit 0" "$R3" 0
expect_eq  "--bench-lines: the five bench lines, each with its sheet line and runner" "$(printf '%s\n' "$OUT3" | cut -f1,2 | tr '\t\n' ' ;')" "17 run_test.sh;18 run_test.sh;19 run_regression.sh;20 catalog_pass.sh;21 run_test.sh;"
"$T/check_suite_audits.sh" --sheet "$S" --bench-lines --all >/dev/null 2>&1; R4=$?
"$T/check_suite_audits.sh" --sheet "$S" --every >/dev/null 2>&1; R5=$?
expect_eq  "check_suite_audits.sh: --bench-lines with --all, and an unknown word, are usage (exit 2)" "$R4 $R5" "2 2"
# --unsealed: placement waits for the seal where a release source's row is the seal's to write, and only there
OUT9="$( "$T/check_suite_audits.sh" --sheet "$S" --unsealed 2>&1 )"; R9=$?
expect_eq  "check_suite_audits.sh --unsealed, a clean sheet: exit 0" "$R9" 0
expect_has "--unsealed, a release source: placement is closed NEEDS-SEAL" "$OUT9" "RULE placement: NEEDS-SEAL"
expect_has "--unsealed, a release source: the line that says what waits" "$OUT9" "tools/logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2 is placed by its path; its manifest row's content is judged at the seal"
expect_has "--unsealed, a release source: the closing line counts it with the sealed-lines rule" "$OUT9" "ALL: 0 rule(s) refused, 0 could not judge, 2 judged at the seal"
sheet "$S" norelease
OUT10="$( "$T/check_suite_audits.sh" --sheet "$S" --unsealed 2>&1 )"
expect_has "--unsealed, no release source: placement is closed OK" "$OUT10" "RULE placement: OK"
sheet "$S" release
OUT11="$( "$T/check_suite_audits.sh" --sheet "$S" --unsealed 2>&1 )"
expect_has "--unsealed, a release source that is not placed: the refusal outranks what waits" "$OUT11" "RULE placement: REFUSED"
sheet "$S"

# shellcheck disable=SC2086
OUT4="$( "$T/seal_build.sh" --check-lines --sheet "$S" $CARD 2>&1 )"; R6=$?
expect_eq  "seal_build.sh --check-lines: a clean sheet is exit 0" "$R6" 0
expect_has "seal_build.sh --check-lines: a record for a source a seal builds" "$OUT4" "ITEM${TAB}17${TAB}source${TAB}OK${TAB}./run_test.sh ../src/UTILS/SD_card_identify.spin2 -t 60"
expect_has "seal_build.sh --check-lines: a release record names its content" "$OUT4" "as tag=v9.9.9@$RSHA8"
expect_has "seal_build.sh --check-lines: a release record names its tree's tag" "$OUT4" "  tag: v9.9.9"
expect_eq  "seal_build.sh --check-lines: one tag line, the release record's" "$(printf '%s\n' "$OUT4" | grep -c '^  tag: ')" 1
expect_has "seal_build.sh --check-lines: the tree's record" "$OUT4" "ITEM${TAB}-${TAB}tree${TAB}OK"
expect_has "seal_build.sh --check-lines: the gate waits for the seal" "$OUT4" "ITEM${TAB}-${TAB}gate${TAB}NEEDS-SEAL"
OUT5="$( "$T/seal_build.sh" --check-lines --sheet "$S" 2>&1 )"; R7=$?
expect_eq  "seal_build.sh --check-lines: a formatting line with no --card is exit 1" "$R7" 1
expect_has "seal_build.sh --check-lines: its record" "$OUT5" "ITEM${TAB}19${TAB}card${TAB}REFUSED${TAB}./run_regression.sh --reformat-only"

"$T/release_tree.sh" v9.9.9 --check >/dev/null 2>&1; R8=$?
"$T/release_tree.sh" v9.9.9 --no-edits --check >/dev/null 2>&1; R9=$?
"$T/release_tree.sh" v0.0.0 --check >/dev/null 2>&1; R10=$?
expect_eq  "release_tree.sh --check: a tree made and current is 0, and a tag with none is 1" "$R8 $R10" "0 1"
expect_eq  "release_tree.sh --check: with no edits to carry, --no-edits asks for the same tree" "$R9" 0

"$T/catalog_pass.sh" --seal-check 00000F14 >/dev/null 2>&1; R11=$?
STUB_PNUT_VERSION=1.55.12 "$T/catalog_pass.sh" --seal-check 00000F14 >/dev/null 2>&1; R12=$?
"$T/catalog_pass.sh" --seal-check >/dev/null 2>&1; R13=$?
"$T/catalog_pass.sh" --seal-check --identity >/dev/null 2>&1; R14=$?
expect_eq  "catalog_pass.sh --seal-check: the pinned compiler 0, another 20, no PSN 64, the identity pass 0" "$R11 $R12 $R13 $R14" "0 20 64 0"

# run_regression.sh --seal-check: the card a formatting run needs, and every refusal its --seal meets before a build
# rr <options...>: the scratch project's run_regression.sh --seal-check with them; sets RR_OUT (colours cut) and RR_RC
rr() {
    RR_OUT="$( cd "$T" && ./run_regression.sh "$@" --seal-check 2>&1 )"; RR_RC=$?
    RR_OUT="$(printf '%s\n' "$RR_OUT" | tr -d '\033' | sed 's/\[[0-9;]*m//g')"
}
rr --reformat-only;                          R15=$RR_RC
rr --reformat-only --seal-card 00000F14;     R16=$RR_RC
rr --only mount --no-reformat;               R17=$RR_RC
rr --seal "$W/never";                        R18=$RR_RC
expect_eq  "run_regression.sh --seal-check: a format with no card 1, with one 0, no format 0, with --seal refused 1" "$R15 $R16 $R17 $R18" "1 0 0 1"
rr --layer L0 --no-reformat
expect_eq  "run_regression.sh --seal-check, the control: a layer that is one is 0" "$RR_RC" 0
expect_has "the control: it reached the answer" "$RR_OUT" "--seal-check: the run does not format the card"
rr --layer L5 --no-reformat
expect_eq  "run_regression.sh --seal-check: a --layer that is none is 1" "$RR_RC" 1
expect_has "a --layer that is none: the refusal its --seal gives" "$RR_OUT" "Error: --layer takes L0, L1, L2, L3 or L4"
expect_lacks "a --layer that is none: it is not called sealable" "$RR_OUT" "--seal-check: the run"
rr --only nosuch --no-reformat
expect_eq  "run_regression.sh --seal-check: an --only that names no suite is 1" "$RR_RC" 1
expect_has "an --only that names no suite: the refusal its --seal gives" "$RR_OUT" "Error: --only: unknown suite 'nosuch'"
rr --only mount --layer L0 --no-reformat
expect_eq  "run_regression.sh --seal-check: --only with --layer is 1" "$RR_RC" 1
expect_has "--only with --layer: the refusal its --seal gives" "$RR_OUT" "Error: --only and --layer cannot be combined"
rr --from nosuch --no-reformat
expect_eq  "run_regression.sh --seal-check: a --from that matches no suite is 1" "$RR_RC" 1
expect_has "a --from that matches no suite: the refusal its --seal gives" "$RR_OUT" "Error: No suite matching 'nosuch'"
rr --from mount --no-reformat
expect_eq  "run_regression.sh --seal-check, the control: a --from that matches is 0" "$RR_RC" 0
rr --no-reformat --seal-card 00000F14
expect_eq  "run_regression.sh --seal-check: a --seal-card is read without a --seal" "$RR_RC" 0
# a suite on disk that the roster does not hold: the roster refusal a --seal meets, which --reformat-only does not
echo "' a suite the roster does not hold" > "$P/src/regression-tests/SD_RT_unlisted_tests.spin2"
rr --no-reformat
expect_eq  "run_regression.sh --seal-check: a suite outside the roster is 1" "$RR_RC" 1
expect_has "a suite outside the roster: the refusal its --seal gives" "$RR_OUT" "the suite roster does not cover the tree"
rr --reformat-only --seal-card 00000F14
expect_eq  "a suite outside the roster: --reformat-only, which seals no suite, is not refused for it" "$RR_RC" 0
rm -f "$P/src/regression-tests/SD_RT_unlisted_tests.spin2"
expect_has "run_regression.sh --help lists --seal-check" "$( cd "$T" && ./run_regression.sh --help 2>&1 )" "--seal-check [--seal-card <8 hex>]"

# --- builds nothing ---------------------------------------------------------------------------------------
expect_eq  "nothing was compiled and no tripwire was started (check_debug_cap.sh, check_single_driver.sh, the terminal)" "$(cat "$STUB/trip.txt" 2>/dev/null)" ""
expect_eq  "no seal directory was made" "$([ -e "$T/logs/seal" ] && echo made || echo none)" "none"
expect_eq  "no sweep transcript was written" "$(ls "$T/logs" | grep -c '^sweep_' || true)" 0
expect_eq  "no binary and no listing was left in the tree" "$(find "$P/src" "$P/diagnostic-tests" "$T" -name '*.bin' -o -name '*.lst' -o -name '*.map' | grep -v '/logs/' | grep -c . || true)" 0
expect_eq  "git sees the tree as it was" "$(gitc status --porcelain --untracked-files=all)" "$STATUS_BEFORE"

# --- from here the cases open seals, in directories outside the project; the tripwires record into their own file --
export TRIP="$W/trip.direct"
: > "$TRIP"

# --- a run_regression.sh line with its own --seal, or --seal-check: the two paths of seal_build.sh agree ---------
SL="$P/DOCs/Plans/seal-lines.md"
printf '%s\n' '# CROSSING 5 -- lines that seal' '' \
    '- `./run_regression.sh --only mount --no-reformat --seal logs/seal/mine`' \
    '- `./run_regression.sh --only mount --no-reformat --seal-check`' \
    '- `./run_apparatus.sh --only RT_apparatus_guard`' > "$SL"
OUT="$( "$T/seal_build.sh" --check-lines --sheet "$SL" 2>&1 )"; RC=$?
expect_eq  "seal_build.sh --check-lines, lines that seal: exit 1 (the --seal-check line)" "$RC" 1
expect_has "--check-lines: a line with its own --seal is a container-side command" "$OUT" "ITEM${TAB}3${TAB}consumed${TAB}OK${TAB}./run_regression.sh --only mount --no-reformat --seal logs/seal/mine"
expect_has "--check-lines: and says so" "$OUT" "a container-side sealing command (its own --seal)"
expect_has "--check-lines: a line with --seal-check is not consumed" "$OUT" "ITEM${TAB}4${TAB}not-consumed${TAB}REFUSED${TAB}./run_regression.sh --only mount --no-reformat --seal-check"
expect_has "--check-lines: a runner sealed by its own --seal waits for the seal" "$OUT" "ITEM${TAB}5${TAB}consumed${TAB}NEEDS-SEAL${TAB}./run_apparatus.sh --only RT_apparatus_guard"
expect_eq  "--check-lines: the one refusal" "$(printf '%s\n' "$OUT" | grep -c "^ITEM.*${TAB}REFUSED${TAB}")" 1
# the seal itself, on the two run_regression.sh lines: the gate's stub passes, so the seal opens, and nothing is built
printf '%s\n' '# CROSSING 5 -- lines that seal' '' \
    '- `./run_regression.sh --only mount --no-reformat --seal logs/seal/mine`' \
    '- `./run_regression.sh --only mount --no-reformat --seal-check`' > "$SL"
OUT="$( export STUB_GATE=pass; "$T/seal_build.sh" --sheet "$SL" --out "$W/lineseal" 2>&1 )"; RC=$?
expect_eq  "seal_build.sh, lines that seal: exit 1 (the --seal-check line)" "$RC" 1
expect_has "the seal: a line with its own --seal is a container-side command" "$OUT" "a container-side sealing command (its own --seal)"
expect_has "the seal: a line with --seal-check is not consumed" "$OUT" "NOT CONSUMED (span): the line carries --seal-check"
expect_has "the seal: one line not consumed" "$OUT" "1 span(s) or line(s) name a runner and were not consumed"
expect_eq  "the seal: no row was written for either line" "$(grep -c -v '^#' "$W/lineseal/manifest.tsv")" 0
expect_eq  "the seal: the line's own seal directory was not made" "$([ -e "$T/logs/seal" ] && echo made || echo none)" "none"
expect_lacks "the seal: nothing was compiled" "$(cat "$TRIP")" "pnut-ts"
rm -f "$SL"
: > "$TRIP"

# --- lib_seal.sh: seal_open and seal_add refuse what they refused before the split ---------------------------
# sl <function> <arguments...>: the lib_seal.sh function in a shell of its own; prints what it printed, then SEAL_WHY
sl() {
    ( . "$T/lib_scope.sh" && . "$T/lib_seal.sh" || exit 9
      "$@"; rc=$?
      printf '%s' "$SEAL_WHY"
      exit $rc )
}
tripped() { cat "$TRIP" 2>/dev/null; }
D="$W/dseal"
# the control: a clean tree with no seal reaches the gate (the tripwire, which fails it)
OUT="$(sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, the control: the gate's failure refuses the seal" "$RC" 1
expect_has "seal_open, the control: the reason is the gate's" "$OUT" "check_single_driver.sh failed"
expect_has "seal_open, the control: the gate was started" "$(tripped)" "check_single_driver.sh"
expect_eq  "seal_open, the control: a failed gate writes no header" "$([ -e "$D/manifest.tsv" ] && echo written || echo none)" "none"
: > "$TRIP"
# each refusal of the tree stops before the gate, and nothing is written
echo "# a desk note" > "$T/desk_note.sh"
OUT="$(sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, a dirty seal scope: refused" "$RC" 1
expect_has "seal_open, a dirty seal scope: its reason" "$OUT" "the seal scope has uncommitted, staged or untracked changes (?? tools/desk_note.sh): a seal is built from a commit"
expect_eq  "seal_open, a dirty seal scope: the gate was not started and nothing was written" "$(tripped)$([ -e "$D" ] && echo made)" ""
rm -f "$T/desk_note.sh"
OUT="$(export STUB_PNUT_SILENT=1; sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, a compiler with no version: refused" "$RC" 1
expect_has "seal_open, a compiler with no version: its reason" "$OUT" "pnut-ts reports no version"
expect_eq  "seal_open, a compiler with no version: the gate was not started and nothing was written" "$(tripped)$([ -e "$D" ] && echo made)" ""
mkdir -p "$D"
echo "not a seal" > "$D/manifest.tsv"
OUT="$(sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, a manifest with no header: refused" "$RC" 1
expect_has "seal_open, a manifest with no header: its reason" "$OUT" "manifest.tsv exists and has no seal header"
expect_eq  "seal_open, a manifest with no header: the gate was not started, the file is as it was" "$(tripped)$(cat "$D/manifest.tsv")" "not a seal"
cp "$W/stale/manifest.tsv" "$D/manifest.tsv"
OUT="$(sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, a seal of another commit: refused" "$RC" 1
expect_has "seal_open, a seal of another commit: its reason" "$OUT" "was opened at head 0000000"
expect_eq  "seal_open, a seal of another commit: the gate was not started, the file is as it was" "$(tripped)$(cksum < "$D/manifest.tsv")" "$STALE_SUM"
cp "$W/current/manifest.tsv" "$D/manifest.tsv"
OUT="$(sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, a seal of this tree: found, and the gate is not run again" "$RC$(tripped)" "0"
rm -rf "$D"
# a seal opened for the seal_add cases: the gate's stub passes
OUT="$(export STUB_GATE=pass; sl seal_open "$D" "$P")"; RC=$?
expect_eq  "seal_open, the gate passing: the seal is opened" "$RC" 0
expect_has "seal_open, the gate passing: the header records the gate" "$(head -1 "$D/manifest.tsv" 2>/dev/null)" " gate=single-driver "
: > "$TRIP"
M_SUM="$(cksum < "$D/manifest.tsv")"
# the build command of these cases records that it was started and fails: a refusal before the build never starts it
RTS="$W/rt_stub.sh"
printf '#!/bin/sh\necho "BUILD $*" >> "$TRIP"\nexit 1\n' > "$RTS"
chmod +x "$RTS"
# add_refused <what> <the reason's words> <seal_add's arguments after the directory and the root...>
add_refused() {
    local what="$1" words="$2"
    shift 2
    OUT="$(sl seal_add "$D" "$P" "$@")"; RC=$?
    expect_eq  "seal_add, $what: refused" "$RC" 1
    expect_has "seal_add, $what: its reason" "$OUT" "$words"
    expect_eq  "seal_add, $what: no build was started and no row was written" "$(tripped)$(cksum < "$D/manifest.tsv")" "$M_SUM"
}
OUT="$(sl seal_add "$D" "$P" "$RTS" "$P/src/UTILS/SD_card_identify.spin2" -)"; RC=$?
expect_eq  "seal_add, the control: a source a seal builds reaches the build, which the stub fails" "$RC" 1
expect_has "seal_add, the control: the reason is the build's" "$OUT" "run_test.sh --build-only exit 1 for src/UTILS/SD_card_identify.spin2"
expect_has "seal_add, the control: the build was started" "$(tripped)" "BUILD $P/src/UTILS/SD_card_identify.spin2 --build-only"
expect_eq  "seal_add, the control: a failed build writes no row" "$(cksum < "$D/manifest.tsv")" "$M_SUM"
: > "$TRIP"
echo "' outside the seal scope" > "$P/DOCs/outside.spin2"
add_refused "a source that is not there" "does not exist" "$RTS" "$P/src/UTILS/SD_no_such.spin2" -
add_refused "a -D that is no symbol" "-D A=1 is not a plain symbol" "$RTS" "$P/src/UTILS/SD_card_identify.spin2" - -D A=1
add_refused "a -D joined to its symbol" "is a define form a seal does not read" "$RTS" "$P/src/UTILS/SD_card_identify.spin2" - -DX
add_refused "a source outside the seal scope" "DOCs/outside.spin2 is outside the seal scope" "$RTS" "$P/DOCs/outside.spin2" -
add_refused "a release source built by another tree's run_test.sh" "is a release source, built only by its tree's own tools/run_test.sh" \
    "$RTS" "$T/logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2" "tag=v9.9.9@$RSHA8"
add_refused "a release program its tag does not list" "is not on the sealable list of release tree v9.9.9" \
    "$T/logs/release-trees/v9.9.9/tools/run_test.sh" "$T/logs/release-trees/v9.9.9/src/UTILS/SD_FAT32_audit.spin2" "tag=v9.9.9@$RSHA8"
add_refused "a release source sealed as this tree's" "a release source is sealed only as tag=" "$RTS" "$T/logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2" -
rm -f "$P/DOCs/outside.spin2"
unset TRIP
expect_eq  "the seals of these cases left git's view of the tree as it was" "$(gitc status --porcelain --untracked-files=all)" "$STATUS_BEFORE"

# --- usage -----------------------------------------------------------------------------------------------
"$T/sheet_ready.sh" >/dev/null 2>&1; R1=$?
"$T/sheet_ready.sh" --sheet "$S" --card F14 >/dev/null 2>&1; R2=$?
"$T/sheet_ready.sh" --sheet "$S" --build >/dev/null 2>&1; R3=$?
"$T/sheet_ready.sh" --sheet "$W/no-such-sheet.md" >/dev/null 2>&1; R4=$?
expect_eq  "usage: no sheet, a bad --card and an unknown option are exit 64; an unreadable sheet is exit 2" "$R1 $R2 $R3 $R4" "64 64 64 2"

# --- portability ------------------------------------------------------------------------------------------
LACKS="(map""file|read""array|declare -""A|local -""A|typeset -""A)"
for f in "$HERE/sheet_ready.sh" "$HERE/test_sheet_ready.sh"; do
    n="$(grep -v '^[[:space:]]*#' "$f" | grep -c -E "(^|[^A-Za-z_])$LACKS([^A-Za-z_]|\$)" || true)"
    expect_eq "portability: $(basename "$f") holds no construct bash 3.2 lacks" "$n" 0
done

echo "test_sheet_ready: the flip hook is the project's own, copied from $HOOK_SRC"
echo "test_sheet_ready: $PASS checks passed, $FAIL failed"
[ "$FAIL" -eq 0 ] || exit 1
exit 0
