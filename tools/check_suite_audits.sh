#!/usr/bin/env bash
#
# check_suite_audits.sh -- has every regression suite had its once-through: a deep audit and an independent
# adversarial audit, each clean (every finding repaired and gated)?
#
# The rule (Stephen, 2026-11-23): every file gets its readings once. A file with a clean deep row and a clean
# adversarial row is checked off for good; a later change to it is verified by its run, the machine checks and the
# seeded-fault campaign, never by another reading. The record is tools/suite_audit_ledger.tsv (its header says how a
# row is made).
#
# Usage:
#   tools/check_suite_audits.sh                every suite in tools/run_regression.sh's SUITES array, plus the
#                                              framework (src/regression-tests/isp_rt_*.spin2), the apparatus
#                                              (src/regression-tests/apparatus/RT_apparatus_*.spin2) and every
#                                              file the ledger's roster lines name: one line each, then a count
#                                              per state
#   tools/check_suite_audits.sh --sheet FILE   every suite or apparatus program the run sheet names
#                                              (SD_RT_*_tests and RT_apparatus_* tokens), and every roster file
#                                              whose name, with or without its extension, the sheet holds as a
#                                              word: one line each. Only the visit being sent is read: the sheet
#                                              up to its first "# DONE" or "# (WITHDRAWN" heading. A runner the
#                                              sheet names stands for what it runs (catalog_pass.sh: each binary
#                                              its --list-binaries prints; run_apparatus.sh: every apparatus
#                                              program), every program brings in the objects it reaches through
#                                              OBJ lines (the driver excepted), and a sheet naming any suite or
#                                              apparatus program is judged on the framework (isp_rt_*.spin2) too.
#                                              A bench sheet must pass this. A run_regression.sh line is read as the
#                                              runner reads it: a trailing backslash joins the next line, every
#                                              --only on it is judged (the runner takes the last), quotes and trailing
#                                              punctuation are stripped, and a list element that is not a plain name
#                                              refuses the sheet (exit 1, the line shown). A line with --set A, B
#                                              or C is judged as that run set's suites, the list on the set's line
#                                              of the runner's _run_set_suites(); a --set line the runner refuses
#                                              (with --only, --layer or --flags, written --set=<x>, another set name,
#                                              set C without --include-format), a set the runner states no list for
#                                              in the one form read here (roster_set), and a list
#                                              naming no roster suite refuse the sheet (exit 1, the line shown). A
#                                              line with no --only and no --set,
#                                              other than --compile-only, --reformat-only and --help, is judged as
#                                              the runner's whole roster (its SUITES array, plus the SUITES+= lines
#                                              of its --include-format block), so a full-sweep sheet needs every roster suite
#                                              CLEAN
#
# DEBUG-DATA RECORD. Before anything else, --sheet refuses (exit 1, the command to run named) a sheet whose suites have no
# recorded pass of tools/check_debug_cap.sh for the current source scope, compiler and checker: one record per suite the
# sheet names, or the --suites record when it names none (tools/lib_cap_record.sh). A green run of that script at a clean
# source scope writes the record, and the flip to the bench reuses it instead of compiling every suite again.
#
# The survey block (charter section 7.5, the certification batches: one survey run of the next batch's
# uncertified suites comes last in a bench visit, and its reds are evidence, never a verdict). A heading line
# matching "^#+ .*SURVEY RUN" opens one; it runs to the next heading of the same or a higher level, or to the
# first "# DONE" or "# (WITHDRAWN". A suite named only inside a survey block is not judged CLEAN: it is listed as
# "SURVEY <file> (<its audit state>)" and does not fail the sheet. Three rules hold for it:
#   - every line of a survey block that names a suite runs it through run_regression.sh (the host card gate); a
#     line naming a suite and run_test.sh, or a suite and no runner at all, fails the sheet
#   - a suite named both in a survey block and outside one is judged as a certification suite (it must be CLEAN)
#   - the framework and apparatus files are judged exactly as without a survey block (a survey block's suites
#     bring in neither their framework nor their objects)
# UNDECLARED PROGRAMS. A sheet is refused (exit 1, each program named) when a program it names, judged or survey, calls
# ShowTestEndCounts() (prints the totals line) and never calls declareSuite(): tools/lib_verdict.sh fails such a run as
# "EXPECT: undeclared" and run_test.sh exits 5. An apparatus probe (src/regression-tests/apparatus/RT_apparatus_*) is
# excepted, as lib_verdict excepts it. The programs are the ones the sheet already resolves (tokens, roster names, a
# runner's binaries, OBJ closure), and also every diagnostic-tests/*.spin2 whose file stem the sheet holds as a word
# (a path, a .spin2 name, or a sealed <seal>/NNNN/<stem>.bin); only this rule widens, such a diagnostic is not added to
# the audit-judged files. A comment is a single-quote line comment or a { } block (a {{ }} doc block included, nested,
# possibly over many lines); #ifdef arms are not told apart, so a declareSuite() in one arm counts for every arm.
# tools/check_suite_declarations.sh reports the same programs tree-wide as UNDECLARED lines.
# LOOK-ALIKES. A sheet names a card by what can be seen (brand, model, capacity and the mark that tells it from its
# look-alike), then the PSN. --sheet reads the look-alike table of DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md ("Telling the
# look-alikes apart"; the self-test alone can point the rule at another plan) and refuses the sheet (exit 1, each line
# shown) when
#   - a line names a look-alike's PSN and its mark ("violet" or "unmarked", any case) does not stand next to that PSN: in
#     the same clause (no ; and no sentence stop between) within six words of it, nearer to it than to any other PSN of
#     the line, and not negated; in a table row that names one look-alike PSN, a mark in any cell of the row is that
#     PSN's; when both marks stand near one PSN, the nearer one counts if the other only describes another card ("the
#     unmarked card") ("not violet", "no ...", "non-violet", "un-violet" are not the mark). A PSN is 8 hex
#     digits with or without the $ and the underscore, also as 0x..., PSN$..., PSN 300ED10C, or split by a hyphen or a
#     space (300E-D10C, 300E D10C); a 4-digit tail alone (D10C, $1680, ...D10C, "ending 1680") names the card whose PSN
#     ends in it (a tail of digits only needs the $, the dots or "ending"), or
#   - a line names a card whose row says "mark not recorded": it goes on no sheet until Stephen gives its mark, or
#   - a ``` or ~~~ fence is opened and never closed (the lines after it would go unread).
# A line that excludes the card from the visit is not a naming line: the PSN followed directly by "is not in this
# visit", "never seated", "is not seated", "not on this sheet", "is excluded", "is left out", or led into, within a few
# words and a clause, by "do not seat", "never use", "excluding", "omitting". A bare "skip", "except", "not used" or "never
# formatted" excludes nothing.
# Not judged: lines inside a ``` or ~~~ fence and lines that start as a command (./ tools/ bash sh cd $), where a PSN is a
# path or an argument; a hex run touching a letter, a digit or a slash is a word or a path, not a PSN. A line indented four
# spaces is judged as prose (a nested list item is not a code block). A plan or table that cannot be read is exit 2, never
# a pass. Only the visit being sent is read.
# The smoke rule: a judged sheet line holding both run_test.sh and SD_RT_smoke_tests, anywhere on the line, is
# refused, in a survey block or out of one; the smoke suite runs only through run_regression.sh.
#
# SEALED LINES. The bench compiles nothing (tools/lib_seal.sh), so --sheet refuses (exit 1) every bench runner line of
# the visit that does not run from a seal the sheet pins. A bench line of run_test.sh must be --download-only <binary>
# with --manifest-md5; one of run_regression.sh, run_apparatus.sh, seed_campaign.sh, catalog_pass.sh or
# run_shipped_programs.sh must carry --manifest <file> and --manifest-md5; and the --manifest-md5 must be the md5 the
# sheet's own preflight table gives that manifest, in a row "| `<manifest, from tools/>` | `<md5>` |" (run_test.sh's
# manifest is <seal>/manifest.tsv beside its binary's directory). The container and no-hardware forms are not bench
# lines: run_test.sh --build-only; run_regression.sh --compile-only, --help, --seal; run_apparatus.sh --list,
# --build-only, --seal; seed_campaign.sh --summary, --selftest, --dry-run, --prebuild; catalog_pass.sh --dry-run,
# --list-binaries, --write-md5-table, --seal; run_shipped_programs.sh --list, --judge, --self-test, --build-only, --seal.
# Any other run_<name>.sh invocation has no sealed path and is refused. The one program the bench still builds, the
# restore write-back vehicle, is run_regression.sh's own and never a sheet line. An invocation is found as below (the
# runner's name as a path, after bash or sh, at the start of a line, or followed by an option); prose naming a runner is
# not one.
#
# FRAMEWORK PROOF. A visit's results stand on the framework (the files rv_framework_files in tools/lib_verdict.sh lists:
# the test objects, the driver, the apparatus and the host verdict code), and the apparatus is what proves it can pass
# and fail. --sheet refuses (exit 1) a visit that has a bench runner line (as the sealed rule finds them) when
# tools/logs/apparatus_green.txt does not record a green apparatus run for the framework digest of the tree as it is
# now, unless some bench runner line of the visit, in any position, is run_apparatus.sh with no --only (a full run, the
# only kind that writes the stamp). A visit with no full apparatus run, or only run_apparatus.sh --only runs, is refused.
# The visit's binaries are sealed, so the framework a full apparatus run proves wherever it stands in the visit is the one
# every line of the visit ran on. Until the stamp is green, a regression sweep marks its result lines "framework NOT
# PROVEN" at run time; a line that is not a sweep prints no such mark, and the visit's return reads every result against
# the apparatus verdict.
#
# SEALED SOURCES. Each "run_test.sh --download-only <seal>/NNNN/<name>.bin" line of the sheet is resolved through
# <seal>/manifest.tsv (from tools/): the row whose file is NNNN/<name>.bin, column src. That source is judged with the
# sheet, for the audit state and for the undeclared rule. The sheet is refused (exit 1, the line shown) when the manifest
# or the row cannot be found, or the source is none of: a suite (SD_RT_*_tests), an apparatus program, a roster file, or
# a file already in what the sheet is judged on (an object a judged program includes).
# A source in a release tree (tools/logs/release-trees/<tag>/, tools/release_tree.sh) is a released program built from a
# tag, not source the ledger judges: it is placed without an audit, and listed as
# "RELEASE <source> (<tag>@<8 hex>, edits <list>: a released program, not judged here)", outside the counts, when
#   - its path is tools/logs/release-trees/<tag>/<program>, spelled exactly so, with <tag> a key of "sealable" in
#     tools/release_tree_edits.json and <program> one of that tag's "programs" (a path that matches only when letter case
#     is ignored is refused: the shared tree's file system would open the same file for it), and
#   - the row's content column is tag=<tag>@<the first 8 hex digits of the tag's pinned "commit">, followed by
#     ,seed=<the tag's edits in the "tags" section, in the file's order> when the tag has edits, and by nothing when not.
# Any other source in the release trees' place, in any letter case, refuses the sheet (exit 1, the failed condition
# named), whatever its file name. Only the manifest row and the JSON are read (through tools/release_tree_edit.py);
# holding the tree to the tag (the rebuild, the digest) is the seal's work (tools/lib_seal.sh). A JSON that cannot be
# read is exit 2.
#
# EVERY RULE AT ONCE.
#   tools/check_suite_audits.sh --sheet FILE --all
#       judges every --sheet rule and prints every refusal: a rule that refuses does not end the gate. Each rule's own
#       output (as without --all, on stderr) is closed by one line on stdout, "RULE <name>: OK|REFUSED|CANNOT-JUDGE|
#       NEEDS-SEAL", in this order: the predecessor-heading rule (named in its RULE line as passed to rule_done), look-alikes, debug-data, smoke, sealed-lines, framework-proof,
#       only-lists (a run_regression.sh --only list or --set that cannot be read), survey, placement (SEALED SOURCES),
#       undeclared, audit-state (the listing and its RESULT line). The last line is "ALL: <n> rule(s) refused, <n>
#       could not judge, <n> judged at the seal". Exit 1 when any rule refused, else 2 when any could not judge, else 0.
#       Without --all the gate ends at its first refusal, with the output and the exit it has always had.
#   tools/check_suite_audits.sh --sheet FILE --unsealed
#       --all, for a sheet whose commands are still in source form (before tools/seal_build.sh). What a seal changes
#       is judged as far as the source form allows, and the rest is marked NEEDS-SEAL, never passed:
#       - sealed-lines: a bench line with no --download-only or no --manifest is counted as awaiting its seal; a
#         runner with no sealed path, and a line that carries a seal's words wrongly, are refused now
#       - placement: a "run_test.sh <source>.spin2" command is placed by the source it names (a path from tools/),
#         by the rules of SEALED SOURCES; a release tree's program is held to its tag's sealable list, and its
#         manifest row's content is left to the seal: a visit with such a command, and no placement refused, has
#         the rule closed NEEDS-SEAL, with one line for each such source
#       - debug-data: the record is looked up for the sheet as it will read once sealed, each run_test.sh source
#         read as its sealed binary (a sheet that then names no suite source needs the --suites record)
#   tools/check_suite_audits.sh --sheet FILE --bench-lines
#       prints every bench runner invocation of the visit, in sheet order, as "<sheet line><TAB><runner><TAB><1 when it
#       carries --only, else 0><TAB><the line>", found as the sealed rule finds them; judges nothing; exit 0
#
# The roster lines. A line of the ledger "#roster<TAB><file><TAB><what>" names a file the gate reports
# beside the suites: a utility, a bench instrument, a host tool, or a suite not yet in run_regression.sh.
# It is a comment to the row parser, so a file is listed, as NEVER, before any audit of it exists. A
# suite only finds its way into the default listing through run_regression.sh's SUITES array or a roster
# line; --sheet finds any SD_RT_*_tests token by itself.
#   tools/check_suite_audits.sh --diff FILE    the git diff of FILE since the commit of its latest audit row
#
# The confirm kind. A confirm row records one fresh reader of a repair made during the once-through. It is kept
# as history and never changes a file's state.
#
# States:
#   CLEAN     a clean deep row and a clean adversarial row; the file exists and is tracked. Later edits do not
#             undo it; the line counts changed since the pair are shown for information
#   PARTIAL   some audit is on record, but a kind is missing or no row of it is clean
#   NEVER     no audit row at all, or the file named is not found or not tracked by git
#
# Exit:  0 every file named is CLEAN | 1 at least one is not (or --diff has nothing to diff against)
#        2 the gate could not judge: bad usage, an unreadable roster or ledger, a malformed ledger row, a ledger
#          commit git cannot resolve. Exit 2 is not a pass.
#
# Bash 3.2 clean: no associative arrays, no mapfile, no case-changing expansions, no process substitution.

set -o pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LEDGER="$ROOT/tools/suite_audit_ledger.tsv"
ROSTER="$ROOT/tools/run_regression.sh"
SUITE_DIR="src/regression-tests"
APPARATUS_DIR="src/regression-tests/apparatus"
TAB="$(printf '\t')"

CRLF_COPY=""
SEALED_VIEW=""
N_CLEAN=0; N_PARTIAL=0; N_NEVER=0
LEDGER_FAULT=0

# --sheet --all (EVERY RULE AT ONCE in the header). Without it SHEET_ALL is 0 and a rule that refuses ends the gate where
# it always has: refuse is "exit 1" and cannot is "exit 2".
SHEET_ALL=0; SHEET_UNSEALED=0; SHEET_BENCH=0
N_REFUSED=0; N_CANNOT=0; N_NEEDS=0          # rules refused, rules that could not judge, rules judged at the seal
RULE_REFUSED=0; RULE_CANNOT=0; RULE_NEEDS=0 # the same, for the rule being judged

# refuse: the rule being judged has refused the sheet and said why. The gate ends (exit 1), or with --all the rule is
# marked and the caller goes on to the next.
refuse() {
    [ "$SHEET_ALL" -eq 1 ] || exit 1
    RULE_REFUSED=1
}

# cannot: the rule being judged could not judge and said why. The gate ends (exit 2), or with --all the rule is marked.
cannot() {
    [ "$SHEET_ALL" -eq 1 ] || exit 2
    RULE_CANNOT=1
}

# rule_done <name>: with --all, the line "RULE <name>: OK|REFUSED|CANNOT-JUDGE|NEEDS-SEAL" that closes a rule's output,
# and the marks cleared for the next rule. A refusal outranks the rest. Nothing without --all.
rule_done() {
    local v=OK
    [ "$SHEET_ALL" -eq 1 ] || return 0
    if [ "$RULE_REFUSED" -eq 1 ]; then v=REFUSED; N_REFUSED=$((N_REFUSED + 1))
    elif [ "$RULE_CANNOT" -eq 1 ]; then v=CANNOT-JUDGE; N_CANNOT=$((N_CANNOT + 1))
    elif [ "$RULE_NEEDS" -eq 1 ]; then v=NEEDS-SEAL; N_NEEDS=$((N_NEEDS + 1)); fi
    echo "RULE $1: $v"
    RULE_REFUSED=0; RULE_CANNOT=0; RULE_NEEDS=0
}

usage() {
    sed -n '/^# Usage:/,/^# States:/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//' >&2
    exit 2
}

gitr() { git -C "$ROOT" "$@"; }

# resolve_commit <rev> -> full sha on stdout, status 1 when git cannot resolve it
resolve_commit() { gitr rev-parse -q --verify "$1^{commit}" 2>/dev/null; }

# later <shaA> <shaB> -> the later of the two (an empty A yields B). Divergent commits fall back to commit time.
later() {
    local a="$1" b="$2" ta tb
    if [ -z "$a" ]; then echo "$b"; return; fi
    if [ -z "$b" ] || [ "$a" = "$b" ]; then echo "$a"; return; fi
    if gitr merge-base --is-ancestor "$a" "$b" 2>/dev/null; then echo "$b"; return; fi
    if gitr merge-base --is-ancestor "$b" "$a" 2>/dev/null; then echo "$a"; return; fi
    ta=$(gitr log -1 --format=%ct "$a" 2>/dev/null)
    tb=$(gitr log -1 --format=%ct "$b" 2>/dev/null)
    if [ "${tb:-0}" -gt "${ta:-0}" ]; then echo "$b"; else echo "$a"; fi
}

# rank <outcome> -> a number, higher is closer to clean
rank() {
    case "$1" in
        clean) echo 3 ;;
        repaired-unverified) echo 2 ;;
        findings-open) echo 1 ;;
        *) echo 0 ;;
    esac
}

# ---- the ledger ---------------------------------------------------------------------------------------
check_ledger() {
    if [ ! -r "$LEDGER" ]; then
        echo "check_suite_audits: cannot read $LEDGER" >&2
        return 1
    fi
    awk -F'\t' '
        /^#roster/ {
            if ($1 != "#roster" || NF < 2 || $2 == "") { printf "check_suite_audits: ledger line %d is a malformed roster line (#roster<TAB>file<TAB>what)\n", NR > "/dev/stderr"; n++ }
            next
        }
        /^[ \t]*#/ { next }
        /^[ \t]*$/ { next }
        {
            bad = 0
            if (NF != 6) bad = 1
            else {
                for (i = 1; i <= 6; i++) if ($i == "") bad = 1
                if ($2 != "deep" && $2 != "adversarial" && $2 != "confirm") bad = 1
                if ($5 != "clean" && $5 != "repaired-unverified" && $5 != "findings-open") bad = 1
            }
            if (bad) { printf "check_suite_audits: ledger line %d is malformed (6 tab-separated columns, kind deep|adversarial|confirm, outcome clean|repaired-unverified|findings-open)\n", NR > "/dev/stderr"; n++ }
        }
        END { exit (n > 0) }
    ' "$LEDGER"
}

# rows_for <repo-relative file> -> that file's ledger rows
rows_for() {
    awk -F'\t' -v f="$1" '/^[ \t]*#/ { next } $1 == f { print }' "$LEDGER"
}

# ---- the state of one file ----------------------------------------------------------------------------
# audit_state <repo-relative file>  sets STATE and DETAIL, and bumps the counters
audit_state() {
    local file="$1" rows line f kind commit doc outcome note sha
    local deep_best="none" adv_best="none" deep_sha="" adv_sha="" latest="" nrows=0 r
    local how="deep and adversarial clean"
    local at ref added removed numstat

    rows=$(rows_for "$file")
    if [ -n "$rows" ]; then
        while IFS="$TAB" read -r f kind commit doc outcome note; do
            [ -n "$f" ] || continue
            nrows=$((nrows + 1))
            if ! sha=$(resolve_commit "$commit"); then
                echo "check_suite_audits: ledger row for $file ($doc): git cannot resolve commit '$commit'" >&2
                LEDGER_FAULT=1
                continue
            fi
            latest=$(later "$latest" "$sha")
            r=$(rank "$outcome")
            if [ "$kind" = "confirm" ]; then
                :
            elif [ "$kind" = "deep" ]; then
                if [ "$r" -gt "$(rank "$deep_best")" ] || [ "$deep_best" = "none" ]; then deep_best="$outcome"; fi
                if [ "$outcome" = "clean" ]; then deep_sha=$(later "$deep_sha" "$sha"); fi
            else
                if [ "$r" -gt "$(rank "$adv_best")" ] || [ "$adv_best" = "none" ]; then adv_best="$outcome"; fi
                if [ "$outcome" = "clean" ]; then adv_sha=$(later "$adv_sha" "$sha"); fi
            fi
        done <<EOF
$rows
EOF
    fi

    if [ "$nrows" -eq 0 ]; then
        if [ ! -f "$ROOT/$file" ]; then STATE="NEVER"; DETAIL="no audit on record; file not found"
        else STATE="NEVER"; DETAIL="no audit on record"; fi
        N_NEVER=$((N_NEVER + 1))
        return
    fi

    if [ -z "$deep_sha" ] || [ -z "$adv_sha" ]; then
        STATE="PARTIAL"
        DETAIL="deep=$deep_best adversarial=$adv_best"
        N_PARTIAL=$((N_PARTIAL + 1))
        return
    fi

    ref=$(later "$deep_sha" "$adv_sha")
    at=$(gitr rev-parse --short=7 "$ref")

    if [ ! -f "$ROOT/$file" ]; then
        STATE="NEVER"; DETAIL="audited at $at; file not found now (deleted or renamed since)"
        N_NEVER=$((N_NEVER + 1))
        return
    fi
    if ! gitr ls-files --error-unmatch -- "$file" >/dev/null 2>&1; then
        STATE="NEVER"; DETAIL="audited at $at; file is not tracked by git now"
        N_NEVER=$((N_NEVER + 1))
        return
    fi
    STATE="CLEAN"
    if gitr diff --quiet "$ref" -- "$file" 2>/dev/null; then
        DETAIL="$how at $at, unchanged since"
    else
        numstat=$(gitr diff --numstat "$ref" -- "$file" 2>/dev/null | head -1)
        added=$(printf '%s' "$numstat" | cut -f1)
        removed=$(printf '%s' "$numstat" | cut -f2)
        DETAIL="$how at $at; +${added:-?} -${removed:-?} lines since"
    fi
    N_CLEAN=$((N_CLEAN + 1))
}

report_file() {
    audit_state "$1"
    printf '%-8s %s  (%s)\n' "$STATE" "$1" "$DETAIL"
}

print_counts() {
    echo "--"
    echo "CLEAN $N_CLEAN   PARTIAL $N_PARTIAL   NEVER $N_NEVER   (files $((N_CLEAN + N_PARTIAL + N_NEVER)))"
}

# finish: exit 2 on a ledger fault, 1 if anything is not CLEAN, else 0
finish() {
    local total=$((N_CLEAN + N_PARTIAL + N_NEVER))
    if [ "$SHEET_ALL" -eq 1 ]; then
        # the audit states are the last rule; then one line for every rule, and the exit that sums them
        if [ "$LEDGER_FAULT" -ne 0 ]; then
            echo "RESULT: UNREAD -- the ledger names a commit git cannot resolve; nothing is proved"
            RULE_CANNOT=1
        elif [ "$total" -ne "$N_CLEAN" ]; then
            echo "RESULT: FAIL -- $((total - N_CLEAN)) of $total not CLEAN"
            echo "check_suite_audits: each file above that is not CLEAN needs its deep and its adversarial audit on record (tools/suite_audit_ledger.tsv: its header says how a row is made), or comes off the sheet" >&2
            RULE_REFUSED=1
        else
            echo "RESULT: PASS -- all $total CLEAN"
        fi
        rule_done audit-state
        echo "ALL: $N_REFUSED rule(s) refused, $N_CANNOT could not judge, $N_NEEDS judged at the seal"
        [ "$N_REFUSED" -eq 0 ] || exit 1
        [ "$N_CANNOT" -eq 0 ] || exit 2
        exit 0
    fi
    if [ "$LEDGER_FAULT" -ne 0 ]; then
        echo "RESULT: UNREAD -- the ledger names a commit git cannot resolve; nothing is proved"
        exit 2
    fi
    if [ "$total" -ne "$N_CLEAN" ]; then
        echo "RESULT: FAIL -- $((total - N_CLEAN)) of $total not CLEAN"
        exit 1
    fi
    echo "RESULT: PASS -- all $total CLEAN"
    exit 0
}

# ---- the roster ---------------------------------------------------------------------------------------
# roster_suites -> one suite file name per line, from the SUITES array of run_regression.sh
roster_suites() {
    awk '/^SUITES=\(/ { on = 1 } /^TOTAL_SUITES=/ { on = 0 } on' "$ROSTER" \
        | grep -E '^[[:space:]]*(SUITES\+=\()?"[A-Za-z0-9_]+\.spin2:[0-9]+"' \
        | sed -E 's/^[[:space:]]*(SUITES\+=\()?"([A-Za-z0-9_]+\.spin2):[0-9]+".*/\2/'
}

# roster_optin -> the suites (file name without .spin2) the runner adds only under --include-format: the SUITES+= lines
# inside its 'if [[ "$INCLUDE_FORMAT" == true ]]; then ... fi' block, one per line
roster_optin() {
    awk '/^[[:space:]]*if \[\[ "\$INCLUDE_FORMAT" == true \]\]; then/ { on = 1; next } on && /^fi([[:space:]]|$)/ { on = 0 } on' "$ROSTER" \
        | grep -E '^[[:space:]]*SUITES\+=\(?"[A-Za-z0-9_]+\.spin2:[0-9]+"' \
        | sed -E 's/^[[:space:]]*SUITES\+=\(?"([A-Za-z0-9_]+)\.spin2:[0-9]+".*/\1/'
}

# roster_set <A|B|C> -> the run set's suites as run_regression.sh states them: the double-quoted list on the set's line
# of its _run_set_suites() function, short names, comma separated, as written. The runner runs that function and this
# reads its text, so a list is taken only when the text leaves the function one reading. From its opening line to its
# closing brace the function is exactly:
#     _run_set_suites() {                               a blank and a comment may follow the brace
#         case "$1" in
#             <A|B|C>)  echo "<names and commas>" ;;    one line a set, each set at most once
#             *)  echo "" ;;                            optional, and last
#         esac
#     }
# and no other line of the file, comment lines apart, could define it. Bash defines a function as  name ( )  or as
# function name , so a line counts as a definition when the name is followed (blanks apart) by a parenthesis, a
# brace, a backslash, a # or the end of the line, or when the word function stands before the name, whatever comes
# after; the runner therefore never writes () after the name in a message. Any other line in the function, an arm
# that names two sets or a pattern, a list holding anything but names and commas, or a second such line gives
# nothing for every set, and a --set line is then refused.
# This is a check of text, not of what bash does with the whole file. Not seen here: the word function and the name
# on two lines joined by a backslash, a definition made through eval, the function removed with unset -f, and echo
# redefined. The runner's own check on every run, that the lists it runs hold each roster suite exactly once, is
# what stands against those.
roster_set() {
    awk -v want="$1" '
        /^[ \t]*#/ { if (on) bad = 1; next }
        /_run_set_suites[ \t]*[({\\#]/ || /_run_set_suites[ \t]*$/ || /function[ \t]+_run_set_suites/ {
            defs++
            if ($0 ~ /^_run_set_suites\(\)[ \t]*[{]([ \t]+#.*)?[ \t]*$/) { on = 1; stage = 0 } else bad = 1
            next
        }
        !on { next }
        /^}[ \t]*$/ { on = 0; if (stage != 3) bad = 1; next }
        stage == 0 { if ($0 ~ /^[ \t]*case[ \t]+"[$]1"[ \t]+in[ \t]*$/) stage = 1; else bad = 1; next }
        stage == 1 && /^[ \t]*[ABC][)][ \t]*echo[ \t]+"[A-Za-z0-9_,]*"[ \t]*;;[ \t]*$/ {
            arm = $0; sub(/^[ \t]*/, "", arm); name = substr(arm, 1, 1)
            if (seen[name]++) bad = 1
            if (name == want) { list = arm; sub(/^[^"]*"/, "", list); sub(/".*$/, "", list) }
            next
        }
        stage == 1 && /^[ \t]*[*][)][ \t]*echo[ \t]+""[ \t]*;;[ \t]*$/ { stage = 2; next }
        (stage == 1 || stage == 2) && /^[ \t]*esac[ \t]*$/ { stage = 3; next }
        { bad = 1 }
        END { if (defs == 1 && !bad && !on && list != "") print list }' "$ROSTER"
}

# roster_files -> the repo-relative files the ledger's #roster lines name, one per line, in ledger order
roster_files() {
    awk -F'\t' '$1 == "#roster" && $2 != "" { print $2 }' "$LEDGER"
}

# REPORTED holds every file already reported, one per line, so a file named twice is listed once
REPORTED=""
report_once() {
    if printf '%s\n' "$REPORTED" | grep -Fxq -- "$1"; then return; fi
    REPORTED="$REPORTED
$1"
    report_file "$1"
}

# normalize a path argument to repo-relative; prints it
rel_path() {
    local p="$1" d b
    case "$p" in
        "$ROOT"/*) echo "${p#$ROOT/}"; return ;;
    esac
    if [ ! -e "$ROOT/$p" ] && [ -f "$p" ]; then
        d="$(cd "$(dirname "$p")" && pwd)"; b="$(basename "$p")"
        case "$d" in
            "$ROOT") echo "$b" ;;
            "$ROOT"/*) echo "${d#$ROOT/}/$b" ;;
            *) echo "$p" ;;
        esac
        return
    fi
    echo "$p"
}

# ---- modes --------------------------------------------------------------------------------------------
mode_all() {
    local names name f extra
    if [ ! -r "$ROSTER" ]; then
        echo "check_suite_audits: cannot read the roster $ROSTER" >&2; exit 2
    fi
    names=$(roster_suites)
    if [ -z "$names" ]; then
        echo "check_suite_audits: no suite found in the SUITES array of $ROSTER" >&2; exit 2
    fi
    extra=$(roster_files)
    echo "roster: $(printf '%s\n' "$names" | wc -l | tr -d ' ') suites from tools/run_regression.sh, plus the framework and apparatus files, plus $(printf '%s' "$extra" | grep -c . ) file(s) from the ledger's roster lines"
    while IFS= read -r name; do
        [ -n "$name" ] || continue
        report_once "$SUITE_DIR/$name"
    done <<EOF
$names
EOF
    for f in "$ROOT/$SUITE_DIR"/isp_rt_*.spin2 "$ROOT/$APPARATUS_DIR"/RT_apparatus_*.spin2; do
        [ -f "$f" ] || continue
        report_once "${f#$ROOT/}"
    done
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        report_once "$f"
    done <<EOF
$extra
EOF
    print_counts
    finish
}

# obj_find <name> <referencing file>: the repo-relative path of the object a program names, searched where the
# compiler's include paths look (the referencing file's own directory first); empty when it is in none of them
obj_find() {
    local name="$1" from_dir d
    from_dir=$(dirname "$2")
    for d in "$from_dir" src src/UTILS src/DEMO "$SUITE_DIR" diagnostic-tests; do
        if [ -f "$ROOT/$d/$name.spin2" ]; then
            echo "$d/$name.spin2"; return
        fi
    done
}

# obj_closure <newline-separated repo-relative files>: the files, plus every .spin2 object they reach through OBJ
# lines, the driver excepted
obj_closure() {
    local all="$1" todo="$1" next f line name path
    while [ -n "$todo" ]; do
        next=""
        while IFS= read -r f; do
            case "$f" in *.spin2) ;; *) continue ;; esac
            [ -f "$ROOT/$f" ] || continue
            while IFS= read -r line; do
                name=$(printf '%s\n' "$line" | sed -n 's/.*"\([^"]*\)".*/\1/p')
                name=$(basename "$name" .spin2)
                [ -n "$name" ] || continue
                [ "$name" = "micro_sd_fat32_fs" ] && continue
                path=$(obj_find "$name" "$f")
                [ -n "$path" ] || continue
                if ! printf '%s\n' "$all" | grep -qxF -- "$path"; then
                    all="$all
$path"
                    next="$next
$path"
                fi
            done <<EOF
$(grep -E '^[[:space:]]*[A-Za-z_0-9]+(\[[^]]*\])?[[:space:]]*:[[:space:]]*"[^"]+"' "$ROOT/$f")
EOF
        done <<EOF
$todo
EOF
        todo=$(printf '%s\n' "$next" | grep .)
    done
    printf '%s\n' "$all"
}

# report_survey <newline-separated repo-relative files>: each as "SURVEY <file> (<audit state>: <detail>)". A survey
# suite is evidence only, so it is not counted and cannot fail the sheet (a ledger fault still does).
report_survey() {
    local f c p n
    [ -n "$1" ] || return 0
    c=$N_CLEAN; p=$N_PARTIAL; n=$N_NEVER
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        audit_state "$f"
        printf 'SURVEY   %s  (%s: %s)\n' "$f" "$STATE" "$DETAIL"
    done <<EOF
$1
EOF
    N_CLEAN=$c; N_PARTIAL=$p; N_NEVER=$n
}

# release_place <manifest src> <manifest content>: whether a sealed row whose source lies in the release trees' place
# (SEAL_RELEASE_TREES of tools/lib_scope.sh, compared without letter case by the caller) is a released program the sheet
# may download without an audit (SEALED SOURCES in the header). 0 with REL_NOTE, the words of its RELEASE line; 1 with
# REL_WHY, the condition that failed. The tag's sealable programs, its pinned commit and its edits are read from
# tools/release_tree_edits.json by tools/release_tree_edit.py (--sealable, --list); exit 2 when they cannot be read.
release_place() {
    local src="$1" content="$2" trees rest tag path out rc kind val programs="" commit="" p found="" nocase="" edits want
    local lpath body ctag after csha cseed
    REL_NOTE=""; REL_WHY=""
    . "$ROOT/tools/lib_scope.sh" || { echo "check_suite_audits: cannot source lib_scope.sh" >&2; cannot; REL_WHY="tools/lib_scope.sh could not be sourced"; return 1; }
    trees="$SEAL_RELEASE_TREES"
    case "$src" in
        "$trees"*) ;;
        *) REL_WHY="its path is in $trees only when letter case is ignored, and a release tree's source is spelled as that place is"
           return 1 ;;
    esac
    rest="${src#"$trees"}"
    tag="${rest%%/*}"; path="${rest#*/}"
    if [ "$rest" = "$tag" ] || [ -z "$path" ] || ! printf '%s\n' "$tag" | grep -q -E '^[A-Za-z0-9_-][A-Za-z0-9._-]*$'; then
        REL_WHY="its path is not $trees<tag>/<a program of the tag>"
        return 1
    fi
    if [ ! -r "$ROOT/tools/release_tree_edit.py" ] || [ ! -r "$ROOT/tools/release_tree_edits.json" ]; then
        echo "check_suite_audits: the sheet downloads a binary built from $src, and tools/release_tree_edit.py or tools/release_tree_edits.json cannot be read, so the release tree's programs cannot be placed" >&2
        cannot; REL_WHY="tools/release_tree_edit.py or tools/release_tree_edits.json could not be read"; return 1
    fi
    out=$(python3 -I "$ROOT/tools/release_tree_edit.py" --sealable "$tag" 2>&1); rc=$?
    case "$rc" in
        0) ;;
        3) REL_WHY="tag $tag has no sealable list in tools/release_tree_edits.json"; return 1 ;;
        1) REL_WHY="the sealable list of tag $tag in tools/release_tree_edits.json is unusable ($(printf '%s' "$out" | tr '\n' ' '))"; return 1 ;;
        *) echo "check_suite_audits: the sheet downloads a binary built from $src, and the sealable list of tools/release_tree_edits.json could not be read ($(printf '%s' "$out" | tr '\n' ' '))" >&2
           cannot; REL_WHY="the sealable list of tools/release_tree_edits.json could not be read"; return 1 ;;
    esac
    while IFS="$TAB" read -r kind val; do
        case "$kind" in
            program) programs="$programs
$val" ;;
            commit)  commit="$val" ;;
        esac
    done <<EOF
$out
EOF
    lpath=$(printf '%s' "$path" | LC_ALL=C tr '[:upper:]' '[:lower:]')
    while IFS= read -r p; do
        [ -n "$p" ] || continue
        if [ "$p" = "$path" ]; then found=1
        elif [ "$(printf '%s' "$p" | LC_ALL=C tr '[:upper:]' '[:lower:]')" = "$lpath" ]; then nocase="$p"; fi
    done <<EOF
$programs
EOF
    if [ -z "$found" ]; then
        if [ -n "$nocase" ]; then
            REL_WHY="$path matches the sealable program $nocase of tag $tag only when letter case is ignored, and the spelling must be the list's"
        else
            REL_WHY="$path is not one of the sealable programs of tag $tag in tools/release_tree_edits.json ($(printf '%s\n' "$programs" | grep . | tr '\n' ' ' | sed 's/ $//'))"
        fi
        return 1
    fi
    if ! edits=$(python3 -I "$ROOT/tools/release_tree_edit.py" --list "$tag" 2>&1); then
        echo "check_suite_audits: the sheet downloads a binary built from $src, and the edits of tag $tag in tools/release_tree_edits.json could not be read ($(printf '%s' "$edits" | tr '\n' ' '))" >&2
        cannot; REL_WHY="the edits of tag $tag in tools/release_tree_edits.json could not be read"; return 1
    fi
    edits=$(printf '%s\n' "$edits" | grep . | tr '\n' ',')
    edits="${edits%,}"
    commit=$(printf '%s' "$commit" | cut -c1-8)
    want="tag=$tag@$commit${edits:+,seed=$edits}"
    # a command still in source form has no manifest row yet: its path is placed, and its row's content is the seal's
    if [ "$content" = "@unsealed" ]; then
        REL_NOTE="$tag@$commit, edits ${edits:-none}: a released program, not judged here; its row's content ($want) is judged at the seal"
        return 0
    fi
    case "$content" in
        tag=*@*) ;;
        *) REL_WHY="its row's content is [$content], not $want (tag=<tag>@<8 hex>[,seed=<edits>])"; return 1 ;;
    esac
    body="${content#tag=}"; ctag="${body%%@*}"; after="${body#*@}"; csha="${after%%,*}"; cseed=""
    if [ "$after" != "$csha" ]; then cseed="${after#*,}"; cseed="${cseed#seed=}"; fi
    if [ "$ctag" != "$tag" ]; then
        REL_WHY="its row's content names tag $ctag, and its source is in the release tree of tag $tag"
    elif [ "$csha" != "$commit" ]; then
        REL_WHY="its row's content names $tag@$csha, and tools/release_tree_edits.json pins $tag to commit $commit"
    elif [ "$cseed" != "$edits" ]; then
        REL_WHY="its row's content names the edits [${cseed:-none}], and the edits of tag $tag in tools/release_tree_edits.json are [${edits:-none}], in that order"
    elif [ "$content" != "$want" ]; then
        REL_WHY="its row's content is [$content], not $want"
    fi
    [ -z "$REL_WHY" ] || return 1
    REL_NOTE="$tag@$commit, edits ${edits:-none}: a released program, not judged here"
    return 0
}

# report_release <newline-separated "source<TAB>note" lines>: each as "RELEASE <source> (<note>)". A released program is
# not audited here, so it is not counted and changes no verdict.
report_release() {
    local s n
    [ -n "$1" ] || return 0
    while IFS="$TAB" read -r s n; do
        [ -n "$s" ] || continue
        printf 'RELEASE  %s  (%s)\n' "$s" "$n"
    done <<EOF
$1
EOF
}

# sealed_rule_awk: reads the visit's text on stdin and prints one line for each bench runner invocation that does not run
# from a seal the sheet pins (SEALED LINES in the header); nothing when every one does. An invocation is found as the
# --sheet survey reading finds one: the runner's name written as a path (./ or tools/), after bash or sh, at the start of
# a line, or followed by an option; its words run to the end of the line or the first backtick, &&, ; or |.
# sealed_rule_awk list: instead, prints every bench runner invocation, in sheet order, as
# "<runner name><TAB><1 when it carries --only, else 0><TAB><the line>", whether or not it is sealed. sheet_apparatus
# reads the first one, so the two rules agree on what a bench line is.
# sealed_rule_awk listn: the same list with the line's number in the text read put first (--bench-lines).
sealed_rule_awk() {
    awk -v mode="${1:-}" '
        function trimsp(s) { sub(/^[ \t]+/, "", s); sub(/[ \t]+$/, "", s); return s }
        function has(w,   j) { for (j = 1; j <= nt; j++) if (tk[j] == w) return 1; return 0 }
        function after(w,   j) { for (j = 1; j < nt; j++) if (tk[j] == w) return tk[j + 1]; return "" }
        function dirof(p) { sub(/\/[^\/]*$/, "", p); return p }
        { lines[++nl] = $0 }
        # the preflight table pin rows: | `<path>` | `<32 hex>` |
        match($0, /^\| `[^`]+` \| `[0-9a-f]+` \|/) {
            r = substr($0, RSTART, RLENGTH); split(r, cell, "`"); if (length(cell[4]) == 32) pin[cell[2]] = cell[4]
        }
        END {
            for (i = 1; i <= nl; i++) {
                line = lines[i]; rest = line
                while (match(rest, /(run_[A-Za-z0-9_]+|seed_campaign|catalog_pass)\.sh/)) {
                    name = substr(rest, RSTART, RLENGTH)
                    before = substr(line, 1, length(line) - length(rest) + RSTART - 1)
                    seg = substr(rest, RSTART + RLENGTH)
                    rest = seg
                    cut = length(seg) + 1
                    p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                    p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                    seg = trimsp(substr(seg, 1, cut - 1))
                    nt = split(seg, tk, /[ \t]+/)
                    isinv = 0
                    if (before ~ /(\.\/|\/)$/ || before ~ /(^|[ \t`(])(bash|sh)([ \t]+(--|--?[A-Za-z][A-Za-z0-9_-]*|[-+]o[ \t]+[A-Za-z]+))*[ \t]+$/ || before ~ /^[ \t`$>]*$/) isinv = 1
                    for (j = 1; j <= nt; j++) if (tk[j] ~ /^--?[A-Za-z]/) isinv = 1
                    if (!isinv) continue
                    # the container-side and no-hardware forms
                    if (name == "run_test.sh" && has("--build-only")) continue
                    if (name == "run_regression.sh" && (has("--compile-only") || has("--help") || has("-h") || has("--seal"))) continue
                    if (name == "run_apparatus.sh" && (has("--list") || has("--build-only") || has("--compile-only") || has("--seal"))) continue
                    if (name == "seed_campaign.sh" && (has("--summary") || has("--selftest") || has("--dry-run") || has("--prebuild"))) continue
                    if (name == "catalog_pass.sh" && (has("--dry-run") || has("--list-binaries") || has("--write-md5-table") || has("--seal"))) continue
                    if (name == "run_shipped_programs.sh" && (has("--list") || has("--judge") || has("--self-test") || has("--build-only") || has("--seal"))) continue
                    if (mode == "list") { print name "\t" has("--only") "\t" line; continue }
                    if (mode == "listn") { print i "\t" name "\t" has("--only") "\t" line; continue }
                    known = (name == "run_test.sh" || name == "run_regression.sh" || name == "run_apparatus.sh" || name == "seed_campaign.sh" || name == "catalog_pass.sh" || name == "run_shipped_programs.sh")
                    if (!known) { print name ": no sealed path: it compiles on the bench: " line; continue }
                    md = after("--manifest-md5")
                    if (name == "run_test.sh") {
                        bin = after("--download-only")
                        if (bin == "") { print "run_test.sh without --download-only compiles on the bench: " line; continue }
                        man = dirof(dirof(bin)) "/manifest.tsv"
                    } else {
                        man = after("--manifest")
                        if (man == "") { print name " without --manifest compiles on the bench: " line; continue }
                    }
                    if (length(md) != 32 || md !~ /^[0-9a-f]+$/) { print name " without --manifest-md5 <32 hex>: " line; continue }
                    if (!(man in pin)) { print name ": the sheet has no preflight row | `" man "` | `<md5>` | for its manifest: " line; continue }
                    if (pin[man] != md) { print name ": --manifest-md5 " md " is not the preflight row of " man " (" pin[man] "): " line; continue }
                }
            }
        }'
}

# prints_totals_undeclared <repo-relative file>: status 0 when the file calls ShowTestEndCounts() and never calls
# declareSuite(). Comments (a single quote outside a string starts one; a { outside a string opens a block comment,
# which nests and may span lines) and the PUB/PRI definition lines are not calls. #ifdef arms are not told apart.
prints_totals_undeclared() {
    [ -f "$ROOT/$1" ] || return 1
    awk '
        {
            s = $0; q = 0; out = ""
            for (i = 1; i <= length(s); i++) {
                c = substr(s, i, 1)
                if (bd > 0) {
                    if (c == "{") bd++
                    else if (c == "}") bd--
                    continue
                }
                if (c == "\"") q = !q
                if (!q && c == "\047") break
                if (!q && c == "{") { bd++; continue }
                out = out c
            }
            if (out ~ /^[ \t]*(PUB|PRI)[ \t]/) next
            if (out ~ /ShowTestEndCounts[ \t]*\(/) totals = 1
            if (out ~ /declareSuite[ \t]*\(/) declared = 1
        }
        END { exit !(totals && !declared) }' "$ROOT/$1"
}

# sheet_cap_record <sheet>: refuses (exit 1) a sheet whose suites have no recorded pass of the DEBUG-data gate for the
# current source scope, compiler and checker (tools/lib_cap_record.sh). The suites are the ones the flip hook checks
# (tools/baton_pre_flip_hook.sh): every SD_RT_*_tests.spin2 name in the sheet, or all of them when it names none.
# A record is written by a green tools/check_debug_cap.sh run at a clean source scope, which is what a flip then reuses.
sheet_cap_record() {
    local sheet="$1" suites suite sha dirty missing=""
    . "$ROOT/tools/lib_scope.sh" || { echo "check_suite_audits: cannot source lib_scope.sh" >&2; cannot; return 0; }
    . "$ROOT/tools/lib_cap_record.sh" || { echo "check_suite_audits: cannot source lib_cap_record.sh" >&2; cannot; return 0; }
    scope_load "$ROOT" || { cannot; return 0; }
    CAP_ROOT="$ROOT"
    dirty=$(cap_scope_dirty "${SOURCE_SCOPE[@]}")
    if [ -n "$dirty" ]; then
        echo "check_suite_audits: the source scope (${SOURCE_SCOPE_JOINED}) is not clean, so no DEBUG-data gate record holds for it:" >&2
        printf '%s\n' "$dirty" >&2
        refuse; return 0
    fi
    sha=$(cap_scope_sha "${SOURCE_SCOPE[@]}")
    if [ -z "$sha" ]; then
        echo "check_suite_audits: git gave no commit for the source scope" >&2; cannot; return 0
    fi
    cap_key "$ROOT/tools" "$sha"
    if [ -z "$CAP_COMPILER" ]; then
        echo "check_suite_audits: the compiler version is unreadable (pnut-ts --version), so no DEBUG-data gate record can match" >&2
        refuse; return 0
    fi
    suites=$(grep -o 'SD_RT_[a-z0-9_]*_tests\.spin2' "$sheet" | sort -u || true)
    if [ -z "$suites" ]; then
        cap_record_matches "$ROOT/tools" ALL-SUITES || missing="$missing
  tools/check_debug_cap.sh --suites"
    else
        for suite in $suites; do
            cap_record_matches "$ROOT/tools" "$suite" || missing="$missing
  tools/check_debug_cap.sh src/regression-tests/$suite"
        done
    fi
    if [ -n "$missing" ]; then
        echo "check_suite_audits: the sheet has no recorded DEBUG-data gate pass for the current source scope ($sha), compiler (${CAP_COMPILER}) and checker; run, then seal again:" >&2
        printf '%s\n' "$missing" | grep . >&2
        refuse
    fi
}

# The predecessor-heading rule (the function called at its rule_done step): refuses (exit 1) a sheet whose heading "# CROSSING <N> ..." names a crossing whose
# predecessor, N-1, has no second-level heading in the process-velocity audit that reads the review label, a dash, and "crossing <N-1>" (the label is spelled in the grep below; the dash a
# hyphen, an en dash or an em dash; text after the number is allowed, a longer number is not the same crossing). Only
# the visit being sent is read: the sheet up to its first "# DONE" or "# (WITHDRAWN" line. The first "#" or "##"
# heading of that text holding the word crossing (any case) must be the "# CROSSING <N>" form, or the sheet is refused
# as a crossing it cannot read. A sheet with no such heading is not judged by this rule.
sheet_retrospective() {
    local sheet="$1" visit first n prev audit="$ROOT/DOCs/Analysis/PROCESS-VELOCITY-AUDIT-2026-11-12.md"
    visit=$(awk '/^# (DONE|\(WITHDRAWN)/ { exit } { print }' "$sheet")
    first=$(printf '%s\n' "$visit" | grep -iE '^##? .*crossing' | head -1 || true)
    [ -n "$first" ] || return 0
    if ! printf '%s\n' "$first" | grep -qE '^# CROSSING [0-9]+([^0-9].*)?$'; then
        echo "check_suite_audits: the sheet has a heading naming a crossing that is not the form '# CROSSING <number> ...', so its previous crossing cannot be read: $first" >&2
        refuse; return 0
    fi
    n=$(printf '%s\n' "$first" | sed -E 's/^# CROSSING ([0-9]+).*$/\1/')
    prev=$((10#$n - 1))
    if [ ! -r "$audit" ] || ! LC_ALL=C grep -qE "^## Retrospective (-|–|—) crossing $prev([^0-9].*)?\$" "$audit"; then
        echo "check_suite_audits: the sheet is crossing $n, and crossing $prev has no retrospective ('## Retrospective — crossing $prev' in ${audit#"$ROOT"/}); write it before this sheet is sent" >&2
        refuse
    fi
}

# sheet_apparatus <visit text>: refuses (exit 1) a visit whose bench runs would stand on a framework the apparatus has not
# proven (FRAMEWORK PROOF in the header). The framework digest and the stamp's state come from tools/lib_verdict.sh
# (rv_framework_digest, rv_apparatus_status), the same functions the sweep prints its "framework NOT PROVEN" line from,
# read on the stamp run_apparatus.sh writes (tools/logs/apparatus_green.txt). A visit with no bench runner line runs
# nothing on the framework and is not judged; with a green stamp it is accepted as it stands; with any other stamp it is
# accepted when at least one of its bench runner lines is run_apparatus.sh with no --only, wherever that line stands, and
# is refused otherwise, the refusal showing the visit's first bench line. Exit 2 when lib_verdict.sh cannot be read.
sheet_apparatus() {
    local first state note full
    first=$(printf '%s\n' "$1" | sealed_rule_awk list | head -1)
    [ -n "$first" ] || return 0
    [ -r "$ROOT/tools/lib_verdict.sh" ] || { echo "check_suite_audits: cannot read tools/lib_verdict.sh, so the framework's proof cannot be read" >&2; cannot; return 0; }
    state=$( . "$ROOT/tools/lib_verdict.sh" >/dev/null 2>&1 || exit 2
             rv_apparatus_status "$ROOT/tools/logs/apparatus_green.txt" "$(rv_framework_digest "$ROOT")"
             printf '%s\t%s' "$RV_APP_STATE" "$RV_APP_NOTE" ) || { echo "check_suite_audits: cannot source tools/lib_verdict.sh" >&2; cannot; return 0; }
    note="${state#*"$TAB"}"; state="${state%%"$TAB"*}"
    [ "$state" = green ] && return 0
    full=$(printf '%s\n' "$1" | sealed_rule_awk list | awk -F '\t' '$1 == "run_apparatus.sh" && $2 == 0 { n++ } END { print n + 0 }')
    [ "$full" -gt 0 ] && return 0
    echo "check_suite_audits: the framework is not proven ($state: $note), and no bench run of the visit is a full run_apparatus.sh (one with no --only, which is what writes the stamp). Put a full apparatus run somewhere in the visit:" >&2
    printf '  first bench line: %s\n' "$(printf '%s\n' "$first" | cut -f3-)" >&2
    refuse
}

# sheet_lookalikes <sheet>: refuses (exit 1) a sheet whose visit names a look-alike card without the mark that tells it
# from its twin, or a card whose mark is not recorded; exit 2 when the look-alike table cannot be read (LOOK-ALIKES in the
# header). The table is the rows after "| Look-alikes | Card | Mark | Source |": the card cell holds one or more `$PSN`,
# the mark cell begins VIOLET or UNMARKED, or says "mark not recorded".
# The plan is read from the project; only tools/test_check_suite_audits.sh, which sets both variables, may point the rule
# at another file, so no ordinary environment redirects a gate to a table of its own.
LOOKALIKE_PLAN="$ROOT/DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md"
if [ "${CHECK_SUITE_AUDITS_SELFTEST:-}" = "1" ] && [ -n "${CHECK_SUITE_AUDITS_TEST_PLAN:-}" ]; then
    LOOKALIKE_PLAN="$CHECK_SUITE_AUDITS_TEST_PLAN"
fi
sheet_lookalikes() {
    local sheet="$1" table found
    if [ ! -r "$LOOKALIKE_PLAN" ]; then
        echo "check_suite_audits: cannot read the look-alike table's plan '$LOOKALIKE_PLAN'" >&2; cannot; return 0
    fi
    table=$(awk -F'|' '
        /^\| Look-alikes \|/ { on = 1; next }
        on && !/^\|/ { exit }
        on && /^\|[-: |]+\|$/ { next }
        on {
            low = tolower($4); mark = "none"
            if (low ~ /^ *violet/) mark = "violet"
            else if (low ~ /^ *unmarked/) mark = "unmarked"
            s = $3
            while (match(s, /[$][0-9A-Fa-f_]+/)) {
                psn = substr(s, RSTART + 1, RLENGTH - 1); gsub(/_/, "", psn)
                print toupper(psn) ":" mark
                s = substr(s, RSTART + RLENGTH)
            }
        }' "$LOOKALIKE_PLAN" | tr '\n' ' ')
    if [ -z "$table" ]; then
        echo "check_suite_audits: no look-alike table (a row '| Look-alikes | Card | Mark | Source |' and its rows) in $LOOKALIKE_PLAN" >&2; cannot; return 0
    fi
    found=$(awk '/^# (DONE|\(WITHDRAWN)/ { exit } { print }' "$sheet" | awk -v tbl="$table" '
        # ntok: the words in txt (the separators of a table row, the quotes and the brackets are not words)
        function ntok(txt,   n, parts, k, c) {
            n = split(txt, parts, /[ \t|,()`"*<>]+/); c = 0
            for (k = 1; k <= n; k++) if (parts[k] != "") c++
            return c
        }
        function clausebreak(txt) { return (txt ~ /;/ || txt ~ /[.!?]([ \t]|$)/) }
        # gapdist: the words between a mark [a1,a2) and a PSN [b1,b2) of the line, 999 across a clause break
        function gapdist(a1, a2, b1, b2,   between) {
            if (a2 <= b1) between = substr(L2, a2, b1 - a2)
            else if (b2 <= a1) between = substr(L2, b2, a1 - b2)
            else return 0
            if (clausebreak(between)) return 999
            return ntok(between)
        }
        # ncell: the number of table cell separators before position pos of the line
        function ncell(pos,   t, c) {
            t = substr(L2, 1, pos - 1); c = gsub(/[|]/, "", t)
            return c
        }
        function addpsn(s, e, p) { np++; PS[np] = s; PE[np] = e; PV[np] = p }
        # lastrest: the text after the last match of re in txt, or "\001" when there is none
        function lastrest(txt, re,   rest, found) {
            found = 0; rest = txt
            while (match(rest, re)) { found = 1; rest = substr(rest, RSTART + RLENGTH) }
            return found ? rest : "\001"
        }
        # excluded: the line says PSN number p is not in the visit. The phrase must apply to that PSN: it follows the
        # PSN directly ("<PSN> is not in this visit", "<PSN>, which is not seated") or it leads into the PSN within a
        # few words with nothing between that starts another thought ("never seat the Lexar <PSN>").
        function excluded(p,   nxt, fol, pre, cs, k, rest) {
            nxt = (p < np) ? PS[p + 1] : length(L2) + 1
            fol = tolower(substr(L2, PE[p], nxt - PE[p]))
            if (fol ~ /^[`"),(: -]*((which|that)[ ]+)?(is|are|stays|stay|remains)?[ ]*(not|never)[ ]+(in[ ]+(this|the|that)[ ]+(visit|sheet|run|pass|crossing)|seated|seat|on[ ]+(this|the)[ ]+sheet|part[ ]+of[ ]+this[ ]+visit)/) return 1
            if (fol ~ /^[`"),(: -]*((which|that)[ ]+)?(is|are|stays|stay|remains)[ ]+(excluded|left out|omitted|skipped)/) return 1
            pre = tolower(substr(L2, 1, PS[p] - 1))
            if (p > 1) pre = tolower(substr(L2, PE[p - 1], PS[p] - PE[p - 1]))
            cs = 0
            for (k = length(pre); k >= 1; k--) if (substr(pre, k, 1) == ";") { cs = k; break }
            pre = substr(pre, cs + 1)
            rest = lastrest(pre, "(do not|dont|never|must not|will not|not to|cannot|can.t|does not)[ ]+(seat|use|include|install|load)[ ]+")
            if (rest != "\001" && !clausebreak(rest) && ntok(rest) <= 7 && rest !~ /(^|[ ])(but|except|only|and|then|before|after|unless)([ ]|$)/) return 1
            rest = lastrest(pre, "(excluding|omitting|leaving out)[ ]+")
            if (rest != "\001" && !clausebreak(rest) && ntok(rest) <= 7 && rest !~ /(^|[ ])(but|except|only|and|then|before|after|unless)([ ]|$)/) return 1
            if (pre ~ /^[ \t>*-]*(not seated|excluded|not in this visit|left out|not on this sheet)[: -]*[^;.]*$/) return 1
            return 0
        }
        function judge(line, nr,   rest, off, s, e, len, tokraw, hex, i, j, h, gap, dollar, nt, kind, prev, neg, m, p, d, best, bi, tie, need, wrong, a, ok, ell, ok2, cand, isrow, distinct, nounmod, key, hv, hu, hneed, hwrong) {
            L2 = line
            gsub(/0[xX]/, "$", L2)
            gsub(/[Pp][Ss][Nn][:#= ]*/, " ", L2)
            LOW = tolower(L2)
            np = 0; nm = 0; nt = 0
            delete PS; delete PE; delete PV; delete MS; delete ME; delete MK; delete MN; delete AD; delete AM; delete SEEN
            delete TS; delete TE; delete TH; delete TD
            rest = L2; off = 0
            while (match(rest, /[$]?[0-9A-Fa-f_]+/)) {
                s = off + RSTART; len = RLENGTH; e = s + len
                tokraw = substr(rest, RSTART, RLENGTH)
                off += RSTART + RLENGTH - 1
                rest = substr(rest, RSTART + RLENGTH)
                if ((s > 1 && substr(L2, s - 1, 1) ~ /[A-Za-z0-9\/]/) || substr(L2, e, 1) ~ /[A-Za-z0-9\/]/) continue
                hex = tokraw; gsub(/[$_]/, "", hex); hex = toupper(hex)
                if (hex == "") continue
                dollar = (substr(tokraw, 1, 1) == "$")
                if (s > 3 && (substr(L2, s - 3, 3) == "..." || substr(L2, s - 3, 3) == "\342\200\246")) dollar = 1
                if (s > 7 && substr(LOW, s - 7, 7) == "ending ") dollar = 1
                nt++; TS[nt] = s; TE[nt] = e; TH[nt] = hex; TD[nt] = dollar
            }
            i = 1
            while (i <= nt) {
                h = TH[i]
                if (length(h) == 8) {
                    if (h in mark) addpsn(TS[i], TE[i], h)
                    i++; continue
                }
                if (length(h) == 4 && i < nt && length(TH[i + 1]) == 4 && substr(L2, TS[i + 1], 1) != "$") {
                    gap = substr(L2, TE[i], TS[i + 1] - TE[i])
                    if (gap ~ /^[ -]+$/ && length(gap) <= 3 && ((h TH[i + 1]) in mark)) {
                        addpsn(TS[i], TE[i + 1], h TH[i + 1])
                        i += 2; continue
                    }
                }
                if (length(h) == 4 && (h ~ /[A-F]/ || TD[i])) {
                    for (cand in mark) if (substr(cand, 5) == h) addpsn(TS[i], TE[i], cand)
                }
                i++
            }
            if (np == 0) return
            rest = LOW; off = 0
            while (match(rest, /un-?marked|violet/)) {
                s = off + RSTART; len = RLENGTH
                kind = (substr(rest, RSTART, 2) == "un") ? "unmarked" : "violet"
                off += RSTART + RLENGTH - 1
                rest = substr(rest, RSTART + RLENGTH)
                if (s > 1 && substr(LOW, s - 1, 1) ~ /[a-z]/) continue
                prev = substr(LOW, 1, s - 1)
                neg = (prev ~ /(^|[^a-z])(not|no|non|never|without|nor|isn.t|aren.t|wasn.t)[ -]+((a|an|the|really|quite|any)[ ]+)?$/ || prev ~ /(^|[^a-z])(un|non)-?$/)
                nm++; MS[nm] = s; ME[nm] = s + len; MK[nm] = kind; MN[nm] = neg
            }
            # a table row naming one look-alike PSN is judged by its cells: every mark of the row is for that PSN
            isrow = (line ~ /^[ \t]*\|/); distinct = 0
            for (p = 1; p <= np; p++) if (!(PV[p] in SEEN)) { SEEN[PV[p]] = 1; distinct++ }
            for (m = 1; m <= nm; m++) {
                if (MN[m]) continue
                nounmod = (substr(LOW, ME[m]) ~ /^[ ]+(card|one|sd|microsd|sample|specimen|twin|unit|copy|sibling|pair)([^a-z]|$)/)
                if (isrow && distinct == 1) {
                    for (p = 1; p <= np; p++) { key = p SUBSEP MK[m]; AD[key] = 0; AM[key] = 0 }
                    continue
                }
                best = 999; bi = 0; tie = 0
                for (p = 1; p <= np; p++) {
                    d = gapdist(MS[m], ME[m], PS[p], PE[p])
                    # in a row naming several PSNs a mark of the same cell as a PSN is nearer to it than one of another cell
                    if (isrow && d < 999 && ncell(MS[m]) != ncell(PS[p])) d += 0.5
                    if (d < best) { best = d; bi = p; tie = 0 }
                    else if (d == best && d < 999) tie = 1
                }
                if (bi > 0 && best <= 6.5 && !tie) {
                    key = bi SUBSEP MK[m]
                    if (!(key in AD)) { AD[key] = best; AM[key] = nounmod }
                    else { if (best < AD[key]) AD[key] = best; AM[key] = (AM[key] && nounmod) }
                }
            }
            for (p = 1; p <= np; p++) {
                if (excluded(p)) continue
                if (mark[PV[p]] == "none") {
                    printf "  line %d: $%s has no mark recorded, so it goes on no sheet: %s\n", nr, PV[p], line
                    continue
                }
                need = mark[PV[p]]; wrong = (need == "violet") ? "unmarked" : "violet"
                hv = ((p SUBSEP "violet") in AD); hu = ((p SUBSEP "unmarked") in AD)
                # both marks near one PSN: the nearer one is the one for it when the farther one only describes
                # another card ("the unmarked card")
                if (hv && hu) {
                    if (AD[p SUBSEP "violet"] < AD[p SUBSEP "unmarked"] && AM[p SUBSEP "unmarked"]) hu = 0
                    else if (AD[p SUBSEP "unmarked"] < AD[p SUBSEP "violet"] && AM[p SUBSEP "violet"]) hv = 0
                }
                hneed = (need == "violet") ? hv : hu; hwrong = (need == "violet") ? hu : hv
                if (!hneed || hwrong)
                    printf "  line %d: $%s is %s and the line does not say so next to it (the mark stands in the same clause within six words, or in the same table row, not negated): %s\n", nr, PV[p], toupper(need), line
            }
        }
        BEGIN { n = split(tbl, t, " "); for (i = 1; i <= n; i++) { split(t[i], kv, ":"); mark[kv[1]] = kv[2] } }
        /^[ \t]*(```|~~~)/ {
            kind = ($0 ~ /^[ \t]*```/) ? "`" : "~"
            if (fence == "") { fence = kind; fline = NR } else if (fence == kind) fence = ""
            next
        }
        fence != "" { next }
        /^[ \t]*(\.\/|tools\/|bash |sh |cd |[$] )/ { next }
        { judge($0, NR) }
        END { if (fence != "") printf "  line %d: a code fence opened here is never closed, so the lines after it cannot be read as card-naming lines\n", fline }')
    if [ -n "$found" ]; then
        echo "check_suite_audits: the sheet names a look-alike card without its mark (DOCs/Plans/V1.8.0-CATALOG-PASS-PLAN.md, 'Telling the look-alikes apart'); name it by brand, model, capacity and mark, then the PSN:" >&2
        printf '%s\n' "$found" >&2
        refuse
    fi
}

# place_src <source> <manifest content> <sheet line> <how the line names the source>: places one source a sheet line
# runs (SEALED SOURCES in the header), for mode_sheet, whose lists it adds to: dl_rel (a release tree's program, placed by
# release_place), dl_src (a suite, an apparatus program, a roster file or an object of a judged program, judged with the
# sheet) or dl_bad (none of them, the line and the reason). It reads mode_sheet's files, roster_list and rel_trees_lower.
place_src() {
    local src="$1" content="$2" dl_line="$3" lead="$4" sbase
    case "$(printf '%s' "$src" | LC_ALL=C tr '[:upper:]' '[:lower:]')" in
        "$rel_trees_lower"*)
            if release_place "$src" "$content"; then
                dl_rel="$dl_rel
$src$TAB$REL_NOTE"
                # in source form the path is placed and the row is not there to read: the rule waits for the seal
                if [ "$content" = "@unsealed" ]; then
                    echo "check_suite_audits: $src is placed by its path; its manifest row's content is judged at the seal ($REL_NOTE)" >&2
                    RULE_NEEDS=1
                fi
            else
                dl_bad="$dl_bad
  $dl_line   [$lead, a release tree's source that is not placed: $REL_WHY]"
            fi
            return 0 ;;
    esac
    sbase=$(basename "$src")
    if printf '%s\n' "$sbase" | grep -q -E '^SD_RT_[A-Za-z0-9_]+_tests\.spin2$' \
        || printf '%s\n' "$src" | grep -q -E "^$APPARATUS_DIR/RT_apparatus_" \
        || printf '%s\n' "$roster_list" | grep -qxF -- "$src" \
        || printf '%s\n' "$files" | grep -qxF -- "$src"; then
        dl_src="$dl_src
$src"
    else
        dl_bad="$dl_bad
  $dl_line   [$lead, which is not a suite, an apparatus program, a roster file or an object of a judged program]"
    fi
}

# mode_bench <sheet>: every bench runner invocation of the visit, in sheet order, as
# "<sheet line><TAB><runner><TAB><1 when it carries --only, else 0><TAB><the line>", found as the sealed rule and the
# framework rule find them (sealed_rule_awk). Lines are read as written (a trailing backslash is not joined), so the
# number is the sheet's. Exit 0; 2 when the sheet cannot be read.
mode_bench() {
    if [ ! -r "$1" ]; then
        echo "check_suite_audits: cannot read the sheet '$1'" >&2; exit 2
    fi
    tr -d '\r' < "$1" | awk '/^# (DONE|\(WITHDRAWN)/ { exit } { print }' | sealed_rule_awk listn
    exit 0
}

mode_sheet() {
    local sheet="$1" toks tok files f base stem text listed smoke_steps unsealed undeclared
    local marked survey_text main_text survey_toks survey_files survey_bad
    local mrow content dl_rel rel_trees_lower
    if [ ! -r "$sheet" ]; then
        echo "check_suite_audits: cannot read the sheet '$sheet'" >&2; exit 2
    fi
    # A sheet saved with CRLF line ends is read as the same sheet with LF: a trailing CR would sit in every last word
    # of every line (a runner's last option, a --only list, a heading).
    if grep -q "$(printf '\r')" "$sheet"; then
        CRLF_COPY="$(mktemp "${TMPDIR:-/tmp}/check_suite_audits_sheet.XXXXXX")" || exit 2
        trap 'rm -f "$CRLF_COPY"' EXIT
        tr -d '\r' < "$sheet" > "$CRLF_COPY"
        sheet="$CRLF_COPY"
    fi
    sheet_retrospective "$sheet"
    rule_done retrospective
    sheet_lookalikes "$sheet"
    rule_done look-alikes
    if [ "$SHEET_UNSEALED" -eq 1 ]; then
        # The record a sheet needs is read from the suite sources it names, and a seal turns each run_test.sh source
        # into its sealed binary: the rule is judged on the sheet as it will read then.
        SEALED_VIEW="$(mktemp "${TMPDIR:-/tmp}/check_suite_audits_view.XXXXXX")" || exit 2
        trap 'rm -f "$CRLF_COPY" "$SEALED_VIEW"' EXIT
        sed -E 's/(run_test\.sh[[:space:]]+[^[:space:]`]*)\.spin2/\1.bin/g' "$sheet" > "$SEALED_VIEW"
        sheet_cap_record "$SEALED_VIEW"
        if [ "$RULE_REFUSED" -eq 1 ]; then
            echo "check_suite_audits: (the record is the one the sheet needs once sealed, when each run_test.sh source reads as its sealed binary)" >&2
        fi
    else
        sheet_cap_record "$sheet"
    fi
    rule_done debug-data
    # Only the visit being sent is judged: the sheet up to its first finished or withdrawn block ("# DONE ..." or
    # "# (WITHDRAWN ..."), which are kept below the current one for reference and are not run again.
    # A line ending in a backslash is joined to the next one (the shell reads them as one command line), except that a
    # heading is never joined into the line above it.
    text=$(awk '
        /^# (DONE|\(WITHDRAWN)/ { exit }
        {
            s = $0
            if (pend && s ~ /^#/) { print acc; pend = 0 }
            if (pend) s = acc " " s
            if (s ~ /\\[ \t]*$/) { sub(/\\[ \t]*$/, "", s); acc = s; pend = 1; next }
            pend = 0
            print s
        }
        END { if (pend) print acc }' "$sheet")
    # The smoke suite has a build (no register tier) with no gate on the target, and tools/run_test.sh has none: the
    # card gate is tools/run_regression.sh's. A line that holds both run_test.sh and the smoke suite is refused.
    smoke_steps=$(printf '%s\n' "$text" | grep -n -E 'run_test\.sh.*SD_RT_smoke_tests|SD_RT_smoke_tests.*run_test\.sh' || true)
    if [ -n "$smoke_steps" ]; then
        echo "check_suite_audits: the sheet runs SD_RT_smoke_tests through run_test.sh; it must run through run_regression.sh (--only smoke), which holds the card gate. A --flags <set> line also runs it, and this gate judges such a line as the whole roster:" >&2
        printf '%s\n' "$smoke_steps" | sed 's/^/  sheet line /' >&2
        refuse
    fi
    rule_done smoke
    # The sealed rule: the bench compiles nothing, so every bench runner line runs from a seal (SEALED LINES in the
    # header), and its --manifest-md5 is the md5 the sheet's own preflight table gives that manifest.
    unsealed=$(printf '%s\n' "$text" | sealed_rule_awk)
    if [ "$SHEET_UNSEALED" -eq 1 ] && [ -n "$unsealed" ]; then
        # A line still in source form (no --download-only, no --manifest) is what a seal rewrites: it is counted, not
        # refused. Every other finding of the rule stands on the sheet as it is.
        source_form=$(printf '%s\n' "$unsealed" | grep -c -E '^[A-Za-z0-9_.]+ without (--download-only|--manifest) compiles on the bench: ' || true)
        unsealed=$(printf '%s\n' "$unsealed" | grep -v -E '^[A-Za-z0-9_.]+ without (--download-only|--manifest) compiles on the bench: ' || true)
        if [ "$source_form" -gt 0 ]; then
            echo "check_suite_audits: $source_form bench runner line(s) are in source form; that each runs from a seal the sheet pins (--download-only or --manifest, and the preflight row's --manifest-md5) is judged at the seal" >&2
            RULE_NEEDS=1
        fi
    fi
    if [ -n "$unsealed" ]; then
        echo "check_suite_audits: the sheet holds bench runner lines that do not run from a seal the sheet pins:" >&2
        printf '%s\n' "$unsealed" | sed 's/^/  /' >&2
        refuse
    fi
    rule_done sealed-lines
    sheet_apparatus "$text"
    rule_done framework-proof
    # A survey block ("^#+ .*SURVEY RUN" heading, to the next heading of the same or a higher level) holds suites run
    # for evidence only. Each line is marked S (inside one) or M (outside), and the two texts are split apart.
    # A run_regression.sh line names its suites by their short names after --only (--only smoke,fsck): each is
    # appended to the line as its SD_RT_<name>_tests token, so it is judged where the line stands, a survey suite
    # inside a survey block and a certification suite outside one. A name already written in full is on the line.
    # The runner takes the last --only on a command line; the gate reads every one, strips quotes and trailing
    # punctuation, and refuses the sheet (exit 1) when an element left is not a plain name. A command line with no
    # --only that runs suites (anything but --compile-only, --reformat-only and --help) stands for the runner's whole
    # roster: every suite of its SUITES array, plus the suites its --include-format block adds (roster_optin) with that option. An invocation is the
    # runner's name written as a path (./ or tools/), after bash or sh, at the start of a line, or followed by an option.
    # A command line with --set <A|B|C> stands instead for that run set's suites, read from the runner's _run_set_suites()
    # (roster_set): every --set on the line is judged, as every --only is. The sheet is refused (exit 1) for every --set
    # line the runner refuses by its options alone: --set with --only, --layer or --flags, no set or one other than A, B
    # or C, and set C without --include-format. It is refused too when the runner states no list for the set, or the
    # list holds a name that is not a roster suite (its SUITES array or --include-format block): the set would not be
    # what the runner runs.
    sweep_optin=$(roster_optin 2>/dev/null | tr '\n' ' ' || true)
    sweep_base=$(roster_suites 2>/dev/null | sed 's/\.spin2$//' | awk -v optin=" $sweep_optin" 'index(optin, " " $0 " ") == 0' | tr '\n' ' ' || true)
    set_a=$(roster_set A 2>/dev/null || true)
    set_b=$(roster_set B 2>/dev/null || true)
    set_c=$(roster_set C 2>/dev/null || true)
    marked=$(printf '%s\n' "$text" | awk -v base="$sweep_base" -v optin="$sweep_optin" -v seta="$set_a" -v setb="$set_b" -v setc="$set_c" '
        function trimsp(s) { sub(/^[ \t]+/, "", s); sub(/[ \t]+$/, "", s); return s }
        function isq(c) { return (c == "\"" || c == "\047") }
        function stripq(s,   c) {
            s = trimsp(s)
            while (length(s) > 0 && (isq(substr(s, 1, 1)) || substr(s, 1, 1) == "(" || substr(s, 1, 1) == "[")) s = trimsp(substr(s, 2))
            while (length(s) > 0) {
                c = substr(s, length(s), 1)
                if (isq(c) || index(".,;:)]}*!?", c) > 0) s = trimsp(substr(s, 1, length(s) - 1))
                else break
            }
            return s
        }
        function judge(line,   rest, consumed, before, seg, cut, p, isinv, tk, nt, j, t, arg, qc, k, closed, cl, n, el, i, e, incf, skip, hasonly, extra, hasset, setnames, haslayer, hasflags, sn, s, sl, se, m) {
            extra = ""; BADMSG = ""; hasonly = 0; incf = 0; skip = 0; hasset = 0; setnames = ""; haslayer = 0; hasflags = 0
            rest = line
            while (match(rest, /run_regression\.sh/)) {
                consumed = length(line) - length(rest)
                before = substr(line, 1, consumed + RSTART - 1)
                seg = substr(rest, RSTART + RLENGTH)
                rest = seg
                cut = length(seg) + 1
                p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                seg = substr(seg, 1, cut - 1)
                nt = split(seg, tk, /[ \t]+/)
                isinv = 0
                if (before ~ /(\.\/|\/)$/ || before ~ /(^|[ \t`(])(bash|sh)([ \t]+(--|--?[A-Za-z][A-Za-z0-9_-]*|[-+]o[ \t]+[A-Za-z]+))*[ \t]+$/ || before ~ /^[ \t`$>]*$/) isinv = 1
                for (j = 1; j <= nt; j++) if (tk[j] ~ /^--?[A-Za-z]/) isinv = 1
                if (!isinv) continue
                hasonly = 0; incf = 0; skip = 0; hasset = 0; setnames = ""; haslayer = 0; hasflags = 0
                for (j = 1; j <= nt; j++) {
                    t = tk[j]
                    if (t == "") continue
                    if (t == "--include-format") incf = 1
                    else if (t == "--layer" || substr(t, 1, 8) == "--layer=") haslayer = 1
                    else if (t == "--flags" || substr(t, 1, 8) == "--flags=") hasflags = 1
                    else if (t == "--set" || substr(t, 1, 6) == "--set=") {
                        hasset = 1
                        if (t != "--set") { BADMSG = t " is a form the runner refuses: write --set " stripq(substr(t, 7)); return "" }
                        arg = ""
                        for (j = j + 1; j <= nt; j++) if (tk[j] != "") { arg = tk[j]; break }
                        arg = stripq(arg)
                        if (arg == "" || substr(arg, 1, 1) == "-") { BADMSG = "--set names no run set"; return "" }
                        if (arg !~ /^[ABC]$/) { BADMSG = "--set [" arg "] is not a run set (A, B or C)"; return "" }
                        setnames = setnames " " arg
                    }
                    else if (t == "--compile-only" || t == "--reformat-only" || t == "--help" || t == "-h") skip = 1
                    else if (t == "--only" || substr(t, 1, 7) == "--only=") {
                        hasonly = 1
                        if (t == "--only") {
                            arg = ""
                            for (j = j + 1; j <= nt; j++) if (tk[j] != "") { arg = tk[j]; break }
                        } else arg = substr(t, 8)
                        if (arg == "") { BADMSG = "--only names no list"; return "" }
                        qc = substr(arg, 1, 1)
                        if (isq(qc)) {
                            closed = (index(substr(arg, 2), qc) > 0)
                            for (k = j + 1; !closed && k <= nt; k++) {
                                arg = arg " " tk[k]; j = k
                                if (index(tk[k], qc) > 0) closed = 1
                            }
                            if (!closed) { BADMSG = "--only has an unterminated quote"; return "" }
                        }
                        cl = stripq(arg)
                        if (cl == "") { BADMSG = "--only names no list"; return "" }
                        n = split(cl, el, ",")
                        for (i = 1; i <= n; i++) {
                            e = stripq(el[i])
                            if (e !~ /^[A-Za-z0-9_]+$/) { BADMSG = "--only element [" e "] is not a suite name"; return "" }
                            if (e !~ /^SD_RT_/) extra = extra " SD_RT_" e "_tests"
                        }
                    }
                }
                if (hasset) {
                    if (hasonly) { BADMSG = "--set with --only, which the runner refuses: give one selection"; return "" }
                    if (haslayer) { BADMSG = "--set with --layer, which the runner refuses: give one selection"; return "" }
                    if (hasflags) { BADMSG = "--set with --flags, which the runner refuses: a flag build chooses its own suites"; return "" }
                    n = split(setnames, sn, " ")
                    for (i = 1; i <= n; i++) {
                        s = sn[i]
                        if (s == "C" && !incf) { BADMSG = "--set C without --include-format, which the runner refuses: set C holds the format and fsck suites, which erase the card"; return "" }
                        sl = (s == "A") ? seta : ((s == "B") ? setb : setc)
                        if (trimsp(sl) == "") { BADMSG = "--set " s " needs the run sets, and tools/run_regression.sh states no list for set " s; return "" }
                        m = split(sl, se, ",")
                        for (k = 1; k <= m; k++) {
                            e = trimsp(se[k])
                            if (e !~ /^[A-Za-z0-9_]+$/) { BADMSG = "run set " s " of tools/run_regression.sh holds [" e "], which is not a suite name"; return "" }
                            if (index(" " base " " optin " ", " SD_RT_" e "_tests ") == 0) { BADMSG = "run set " s " of tools/run_regression.sh names [" e "], which is no roster suite"; return "" }
                            if (!skip) extra = extra " SD_RT_" e "_tests"
                        }
                    }
                }
                if (!hasonly && !hasset && !skip) {
                    if (base == "") { BADMSG = "a run with no --only needs the roster, and tools/run_regression.sh has none"; return "" }
                    extra = extra " " base
                    if (incf) extra = extra " " optin
                }
            }
            return extra
        }
        /^#+ / {
            lvl = 0; while (substr($0, lvl + 1, 1) == "#") lvl++
            if (insv && lvl <= svl) insv = 0
            if (!insv && $0 ~ /^#+ .*SURVEY RUN/) { insv = 1; svl = lvl }
        }
        {
            line = $0
            if (line ~ /run_regression\.sh/) {
                x = judge(line)
                if (BADMSG != "") { print "B " BADMSG ": " line; next }
                line = line x
            }
            print (insv ? "S " : "M ") line
        }')
    survey_bad=$(printf '%s\n' "$marked" | sed -n 's/^B //p')
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: the sheet holds a run_regression.sh line whose suites cannot be read, so they cannot be judged:" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  sheet line: /' >&2
        refuse
    fi
    rule_done only-lists
    survey_text=$(printf '%s\n' "$marked" | sed -n 's/^S //p')
    main_text=$(printf '%s\n' "$marked" | sed -n 's/^M //p')
    survey_bad=$(printf '%s\n' "$survey_text" | grep -E 'SD_RT_[A-Za-z0-9_]+_tests' | grep -F 'run_test.sh' || true)
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: a survey block runs a suite through run_test.sh; every survey suite must run through run_regression.sh (the host card gate):" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  survey line: /' >&2
        refuse
    fi
    survey_bad=$(printf '%s\n' "$survey_text" | grep -E 'SD_RT_[A-Za-z0-9_]+_tests' | grep -v -F 'run_regression.sh' || true)
    if [ -n "$survey_bad" ]; then
        echo "check_suite_audits: a survey block line names a suite and no runner; every survey suite must run through run_regression.sh (the host card gate):" >&2
        printf '%s\n' "$survey_bad" | sed 's/^/  survey line: /' >&2
        refuse
    fi
    rule_done survey
    survey_toks=$(printf '%s\n' "$survey_text" | grep -o -E 'SD_RT_[A-Za-z0-9_]+_tests' | sort -u)
    # what is judged: everything outside survey blocks, and a survey block's non-suite names (apparatus, roster, runners)
    text=$(printf '%s\n%s\n' "$main_text" "$(printf '%s\n' "$survey_text" | sed -E 's/SD_RT_[A-Za-z0-9_]+_tests//g')")
    files=""
    toks=$(printf '%s\n' "$text" | grep -o -E 'SD_RT_[A-Za-z0-9_]+_tests|RT_apparatus_[A-Za-z0-9]+(_[A-Za-z0-9]+)*' | sort -u)
    while IFS= read -r tok; do
        [ -n "$tok" ] || continue
        case "$tok" in
            SD_RT_*) files="$files
$SUITE_DIR/$tok.spin2" ;;
            *)       files="$files
$APPARATUS_DIR/$tok.spin2" ;;
        esac
    done <<EOF
$toks
EOF
    # a roster file the sheet names by its file name, or by that name without its extension
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        base=$(basename "$f"); stem="${base%.*}"
        if printf '%s\n' "$text" | grep -q -w -F -- "$stem"; then
            files="$files
$f"
        fi
    done <<EOF
$(roster_files)
EOF
    # A runner the sheet names stands for every program it runs: catalog_pass.sh for each binary its --list-binaries
    # prints (a suite, a utility or an instrument), run_apparatus.sh for every apparatus program.
    if printf '%s\n' "$text" | grep -q -w -F -- "catalog_pass.sh"; then
        if [ ! -x "$ROOT/tools/catalog_pass.sh" ] || ! listed=$(cd "$ROOT/tools" && ./catalog_pass.sh --list-binaries 2>/dev/null); then
            echo "check_suite_audits: the sheet names catalog_pass.sh, and its --list-binaries could not be read" >&2
            cannot; listed=""
        fi
        while IFS= read -r f; do
            [ -n "$f" ] || continue
            f="${f#../}"
            files="$files
${f%.bin}.spin2"
        done <<EOF
$listed
EOF
    fi
    if printf '%s\n' "$text" | grep -q -w -F -- "run_apparatus.sh"; then
        for f in "$ROOT/$APPARATUS_DIR"/RT_apparatus_*.spin2; do
            [ -f "$f" ] && files="$files
$APPARATUS_DIR/$(basename "$f")"
        done
    fi
    # Every program is judged on the objects it includes, and on the objects those include: an OBJ line
    # name : "file" (compile_one.sh's rule, matched loosely, so an error only adds a file). The driver is left
    # out, because it is what the programs test, not part of any instrument.
    files=$(obj_closure "$files")
    # Every sealed download resolves to its source: the line "run_test.sh --download-only <seal>/NNNN/<name>.bin" is
    # looked up in <seal>/manifest.tsv (from tools/, as the sheet's own commands run), the row whose file is
    # NNNN/<name>.bin, column src. The source is judged with the sheet. A manifest or row that cannot be found, or a
    # source that is not a suite, an apparatus program, a roster file or a file already in the judged set, refuses the
    # sheet: a program the gate cannot place is one it did not judge.
    # A source in the release trees' place (in any letter case, whatever its file name) is never judged against the
    # ledger: release_place places it from its manifest row and tools/release_tree_edits.json, or says which condition
    # failed. A placed one is listed as a RELEASE line and joins neither the judged files nor the counts.
    dl_bad=""; dl_src=""; dl_rel=""
    . "$ROOT/tools/lib_scope.sh" || { echo "check_suite_audits: cannot source lib_scope.sh" >&2; exit 2; }
    rel_trees_lower=$(printf '%s' "$SEAL_RELEASE_TREES" | LC_ALL=C tr '[:upper:]' '[:lower:]')
    dl_lines=$(printf '%s\n' "$text" | awk '
        {
            line = $0; rest = line
            while (match(rest, /run_test\.sh/)) {
                seg = substr(rest, RSTART + RLENGTH); rest = seg
                cut = length(seg) + 1
                p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                nt = split(substr(seg, 1, cut - 1), tk, /[ \t]+/)
                build = 0; bin = ""
                for (j = 1; j <= nt; j++) {
                    if (tk[j] == "--build-only") build = 1
                    if (tk[j] == "--download-only" && j < nt) bin = tk[j + 1]
                }
                gsub(/[`"\047,.)]+$/, "", bin); gsub(/^[`"\047(]+/, "", bin)
                if (bin != "" && !build) printf "%s\t%s\n", bin, line
            }
        }')
    roster_list=$(roster_files)
    while IFS="$TAB" read -r bin dl_line; do
        [ -n "$bin" ] || continue
        mfile=$(basename "$bin"); mnum=$(basename "$(dirname "$bin")")
        mpath="$(dirname "$(dirname "$bin")")/manifest.tsv"
        case "$mpath" in /*) ;; *) mpath="$ROOT/tools/$mpath" ;; esac
        if [ "$(dirname "$bin")" = "." ] || [ ! -r "$mpath" ]; then
            dl_bad="$dl_bad
  $dl_line   [no manifest at $mpath for $bin]"
            continue
        fi
        mrow=$(awk -F'\t' -v f="$mnum/$mfile" '/^[ \t]*#/ { next } $1 == f { print $5 "\t" $6; exit }' "$mpath")
        src="${mrow%%$TAB*}"; content="${mrow#*$TAB}"
        if [ -z "$src" ]; then
            dl_bad="$dl_bad
  $dl_line   [$mpath has no row for $mnum/$mfile]"
            continue
        fi
        place_src "$src" "$content" "$dl_line" "$bin is built from $src"
    done <<EOF
$dl_lines
EOF
    # --unsealed: a run_test.sh command still in source form names its source itself (its first word, a path from
    # tools/, where the sheet's commands run). It is placed as its sealed binary will be, by that path; a release
    # tree's source has no manifest row yet, so its row's content is left to the seal.
    if [ "$SHEET_UNSEALED" -eq 1 ]; then
        src_lines=$(printf '%s\n' "$text" | awk '
            {
                line = $0; rest = line
                while (match(rest, /run_test\.sh[ \t]+/)) {
                    seg = substr(rest, RSTART + RLENGTH); rest = seg
                    cut = length(seg) + 1
                    p = index(seg, "`");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "&&"); if (p > 0 && p < cut) cut = p
                    p = index(seg, ";");  if (p > 0 && p < cut) cut = p
                    p = index(seg, "|");  if (p > 0 && p < cut) cut = p
                    nt = split(substr(seg, 1, cut - 1), tk, /[ \t]+/)
                    other = 0
                    for (j = 1; j <= nt; j++) if (tk[j] == "--build-only" || tk[j] == "--download-only") other = 1
                    if (!other && tk[1] ~ /\.spin2$/) printf "%s\t%s\n", tk[1], line
                }
            }')
        while IFS="$TAB" read -r spath dl_line; do
            [ -n "$spath" ] || continue
            case "$spath" in
                "<ROOT>"/*) src="${spath#"<ROOT>"/}" ;;
                "$ROOT"/*)  src="${spath#"$ROOT"/}" ;;
                ../*)       src="${spath#../}" ;;
                /*)         src="$spath" ;;
                *)          src="tools/$spath" ;;
            esac
            place_src "$src" "@unsealed" "$dl_line" "the command's source is $src"
        done <<EOF
$src_lines
EOF
    fi
    dl_bad=$(printf '%s\n' "$dl_bad" | grep . || true)
    if [ -n "$dl_bad" ]; then
        echo "check_suite_audits: the sheet downloads sealed binaries whose source the gate cannot place (each resolved through its seal's manifest.tsv, column src):" >&2
        printf '%s\n' "$dl_bad" >&2
        if [ "$SHEET_ALL" -eq 1 ]; then
            echo "check_suite_audits: a source is placed as a suite (SD_RT_*_tests), an apparatus program, a file with a '#roster' line in tools/suite_audit_ledger.tsv, an object of a judged program, or a program on its release tag's sealable list (tools/release_tree_edits.json); place each, or take its step off the sheet" >&2
        fi
        refuse
    fi
    rule_done placement
    if [ -n "$dl_src" ]; then
        files=$(obj_closure "$files
$dl_src")
    fi
    dl_rel=$(printf '%s\n' "$dl_rel" | grep . | sort -u || true)
    # Every suite and apparatus program runs on the framework, so a sheet that names one is judged on it too.
    if printf '%s\n' "$files" | grep -q -E "^($SUITE_DIR|$APPARATUS_DIR)/(SD_RT_|RT_apparatus_)"; then
        for f in "$ROOT/$SUITE_DIR"/isp_rt_*.spin2; do
            [ -f "$f" ] && files="$files
$SUITE_DIR/$(basename "$f")"
        done
    fi
    files=$(printf '%s\n' "$files" | grep . | sort -u)
    # the survey-only suites: named in a survey block and nowhere that is judged
    survey_files=""
    while IFS= read -r tok; do
        [ -n "$tok" ] || continue
        if ! printf '%s\n' "$files" | grep -qxF -- "$SUITE_DIR/$tok.spin2"; then
            survey_files="$survey_files
$SUITE_DIR/$tok.spin2"
        fi
    done <<EOF
$survey_toks
EOF
    survey_files=$(printf '%s\n' "$survey_files" | grep . || true)
    # A program the sheet names (judged or survey) that prints the totals line and never declares is refused: the
    # host's reading scores it "EXPECT: undeclared" and the runner exits 5, whatever it passed.
    # The rule also covers every diagnostic the sheet names by its file stem as a word (a path, a .spin2 name, or a
    # sealed <seal>/NNNN/<stem>.bin), whether or not anything above resolved it. Only this rule widens: these programs
    # are not added to the audit-judged files.
    named_diag=""
    for f in "$ROOT/diagnostic-tests"/*.spin2; do
        [ -f "$f" ] || continue
        base=$(basename "$f"); stem="${base%.*}"
        if printf '%s\n' "$text" | grep -q -w -F -- "$stem"; then
            named_diag="$named_diag
diagnostic-tests/$base"
        fi
    done
    undeclared=""
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        case "$f" in
            "$APPARATUS_DIR"/RT_apparatus_*.spin2) continue ;;
        esac
        if prints_totals_undeclared "$f"; then
            undeclared="$undeclared
  $f"
        fi
    done <<EOF
$(printf '%s\n%s\n%s\n' "$files" "$survey_files" "$named_diag" | grep . | sort -u)
EOF
    undeclared=$(printf '%s\n' "$undeclared" | grep . || true)
    if [ -n "$undeclared" ]; then
        echo "check_suite_audits: the sheet names programs that print the totals line (ShowTestEndCounts) and never call declareSuite(); the host scores such a run \"EXPECT: undeclared\" and run_test.sh exits 5. Make each declare, as a suite does (apparatus probes are excepted):" >&2
        printf '%s\n' "$undeclared" >&2
        refuse
    fi
    rule_done undeclared
    if [ -z "$files" ]; then
        echo "sheet $sheet names no regression suite, no apparatus program and no roster file"
        report_release "$dl_rel"
        report_survey "$survey_files"
        print_counts
        finish
    fi
    echo "sheet $sheet names $(printf '%s\n' "$files" | wc -l | tr -d ' ') suite, apparatus program or roster file(s)"
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        report_once "$f"
    done <<EOF
$files
EOF
    report_release "$dl_rel"
    report_survey "$survey_files"
    print_counts
    finish
}

mode_diff() {
    local file rows f kind commit doc outcome note sha latest="" latest_kind="" latest_doc="" at
    file="$(rel_path "$1")"
    rows=$(rows_for "$file")
    if [ -z "$rows" ]; then
        echo "check_suite_audits: $file has no audit on record; there is no commit to diff against (read the whole file)" >&2
        exit 1
    fi
    while IFS="$TAB" read -r f kind commit doc outcome note; do
        [ -n "$f" ] || continue
        if ! sha=$(resolve_commit "$commit"); then
            echo "check_suite_audits: ledger row for $file ($doc): git cannot resolve commit '$commit'" >&2
            LEDGER_FAULT=1
            continue
        fi
        if [ -z "$latest" ] || [ "$(later "$latest" "$sha")" = "$sha" ]; then
            latest="$sha"; latest_kind="$kind"; latest_doc="$doc"
        fi
    done <<EOF
$rows
EOF
    if [ -z "$latest" ]; then
        echo "check_suite_audits: no row for $file has a commit git can resolve" >&2
        exit 2
    fi
    at=$(gitr rev-parse --short=7 "$latest")
    echo "# $file since $at (the latest audit row: $latest_kind, $latest_doc)"
    gitr diff "$latest" -- "$file"
    exit 0
}

# ---- main ---------------------------------------------------------------------------------------------
check_ledger || exit 2
if ! gitr rev-parse --git-dir >/dev/null 2>&1; then
    echo "check_suite_audits: $ROOT is not a git work tree" >&2; exit 2
fi

case "${1:-}" in
    "")        [ $# -eq 0 ] || usage; mode_all ;;
    --sheet)
        [ $# -ge 2 ] || usage
        SHEET_FILE="$2"; shift 2
        while [ $# -gt 0 ]; do
            case "$1" in
                --all)         SHEET_ALL=1 ;;
                --unsealed)    SHEET_ALL=1; SHEET_UNSEALED=1 ;;
                --bench-lines) SHEET_BENCH=1 ;;
                *)             usage ;;
            esac
            shift
        done
        if [ "$SHEET_BENCH" -eq 1 ]; then
            [ "$SHEET_ALL" -eq 0 ] || usage
            mode_bench "$SHEET_FILE"
        fi
        mode_sheet "$SHEET_FILE" ;;
    --diff)    [ $# -eq 2 ] || usage; mode_diff "$2" ;;
    *)         usage ;;
esac
