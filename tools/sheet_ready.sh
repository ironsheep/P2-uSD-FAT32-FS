#!/usr/bin/env bash
#
# sheet_ready.sh -- is this run sheet ready to be sealed and sent? Every check that can refuse a sheet between "draft
# written" and "baton flipped", run in one pass on the sheet in its source form, with every refusal reported at once.
# It builds nothing, opens no seal and changes nothing in the tree: it is run by the authoring side before the seal, so
# that the seal, the sheet gate and the flip each find nothing left to refuse.
#
# Usage (from tools/, or by absolute path):
#   ./sheet_ready.sh --sheet FILE [--card PSN]... [--out DIR] [--allow-dirty]
#     --sheet FILE   the run sheet, its commands in source form (./run_test.sh <source>.spin2 ...). Only the visit being
#                    sent is read: the sheet up to its first "# DONE" or "# (WITHDRAWN" heading. A sheet already sealed
#                    is read too, and the checks a seal settles are then judged, not deferred
#     --card PSN     a card the visit may format, as 8 hex digits; repeatable; passed to seal_build.sh as given
#     --out DIR      the seal directory the seal will use (seal_build.sh's --out), to say whether a seal already there
#                    is this tree's
#     --allow-dirty  passed to seal_build.sh: a desk test of a tree whose seal scope is not committed
#
# WHAT IT RUNS. No rule is written here but the three sheet-shape rules at the end; every other check is its owner's own
# code, asked to report every refusal and to stop before anything is built:
#   tools/seal_build.sh --check-lines     the seal's line reader over the whole visit: each runner line is consumed, or
#                                         refused as a seal would refuse it (named outside a span, compound, not a
#                                         ./<runner> command, an option a sealed step cannot carry); the formatter's
#                                         card symbols; what seal_add refuses before a build (lib_seal.sh
#                                         seal_add_check: the source's spelling and place, a release tree held to its
#                                         tag, its program on the tag's sealable list, the formatter's guard); a runner
#                                         with no sealed path; the cards a formatting line needs (--card), asked of
#                                         run_regression.sh --seal-check; the catalog's pinned compiler, asked of
#                                         catalog_pass.sh --seal-check (PINNED_PNUT against pnut-ts --version); the tree
#                                         a seal needs (lib_seal.sh seal_tree_ready: the seal scope clean and committed,
#                                         the compiler answering) and a seal already at --out
#   tools/release_tree.sh <tag> --check   each release tree a command builds from is made and current, and nothing is
#                                         made. The tags are those of the commands the line reader above classed as
#                                         release sources (its records' "tag:" lines): a tree named in prose or in a
#                                         table cell that is no command asks for none
#   tools/check_suite_audits.sh --sheet FILE --unsealed
#                                         every --sheet rule, none ending the run: the previous crossing's
#                                         review heading, the look-alike marks, the DEBUG-data gate's record for the
#                                         source scope and compiler (the command to run is named, never run), the smoke
#                                         rule, the sealed-lines rule, the framework's proof, the --only lists, the
#                                         survey block, the placement of every command's source (suite, apparatus,
#                                         roster, release), the undeclared programs, the audit state of each file
#   tools/check_suite_audits.sh --sheet FILE --bench-lines
#                                         the visit's bench runner lines, for the last sheet-shape rule
#   tools/baton_pre_flip_hook.sh          the flip's own preconditions, by its own code: the source scope committed
#                                         and nothing staged, the sheet's "Compiler pin:" line against the installed
#                                         compiler in the form the hook compares, and every "Build SHA" line. It is run
#                                         from a copy beside a stand-in for check_debug_cap.sh that measures nothing,
#                                         so no compile can start; the DEBUG-data record is the check above. The hook
#                                         stops at its first refusal, so it is run once for each of the three rows,
#                                         with what stands before the row's check answered for it: for the pin, a git
#                                         that answers the hook's two questions about the tree's state with nothing;
#                                         for the Build SHA, that git and a copy of the sheet without its "Compiler
#                                         pin:" lines. So one run reports all three, whatever the first refuses. A
#                                         sheet with no "Compiler pin:" line, or no "Build SHA" line, gives the flip
#                                         nothing to compare: the row reads NOT-PRESENT, which is the hook's own
#                                         finding (it passes no pin beside a compiler that reports nothing, and it
#                                         says when it found no Build SHA line)
#
# THE SHEET-SHAPE RULES (the bench overlay's "D10 seal"), the only rules this file owns:
#   kind        the visit says whether it is discovery or certification: in its "# CROSSING <N> ..." heading (the first
#               "# " heading when there is none), or as "This visit is discovery." (or "certification") in the lines
#               under it, before the next heading or table
#   left out    the visit names the discovery still open ahead of it: a line holding "Left out on purpose" or
#               "Discovery still open"
#   last step   on a discovery sheet, no bench run stands after the last card block. The block table is the visit's
#               last table whose header row begins "| block |" and has a "steps" column; a step is the first cell of a
#               table row that holds a bench runner line. Refused: a bench runner line in such a row whose step no
#               block's steps cell names, and a bench runner line after the block table that stands in no table row.
#               Whether one of the last block's own steps is a "long run" is not judged here: its runner lines are
#               listed for a human to read, and the check's verdict says so (OK+READ)
#
# WHAT IT PRINTS. A table, one row per check: OK, REFUSED, NEEDS-SEAL (the check, or the part of it named below the
# table, can only be judged when the seal is made: check_single_driver.sh, the builds, the sealed form of each bench
# line, a release row's content), NOT-RUN(<why>), NOT-PRESENT (the sheet has no line for the flip to compare: not a
# refusal, and not a pass), or OK+READ. Then every refusal in full, with its sheet line and text,
# its rule and the edit or command that clears it; then what is judged at the seal, and what a human reads; then one
# summary line.
#
# Exit: 0 nothing refused | 1 at least one check refused | 2 nothing refused, and a check could not judge (a tool or a
#       file it reads is missing or unreadable) | 64 usage
#
# Bash 3.2 clean: no mapfile, no associative arrays.

set -u

TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$TOOLS/.." && pwd)"
TAB="$(printf '\t')"

usage() {
    sed -n '/^# Usage/,/^#$/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//' >&2
    exit 64
}

SHEET=""
PASS=()             # the words passed through to seal_build.sh
while [[ $# -gt 0 ]]; do
    case "$1" in
        --sheet) [[ -n "${2:-}" ]] || usage; SHEET="$2"; shift 2 ;;
        --card)
            [[ "${2:-}" =~ ^[0-9A-Fa-f]{8}$ ]] || { echo "sheet_ready: --card needs a PSN of 8 hex digits; got '${2:-}'" >&2; exit 64; }
            PASS+=(--card "$2"); shift 2 ;;
        --out) [[ -n "${2:-}" ]] || usage; PASS+=(--out "$2"); shift 2 ;;
        --allow-dirty) PASS+=(--allow-dirty); shift ;;
        -h|--help) usage ;;
        *) echo "sheet_ready: unknown option $1" >&2; usage ;;
    esac
done
[[ -n "$SHEET" ]] || usage
if [[ ! -r "$SHEET" ]]; then
    echo "sheet_ready: cannot read the sheet $SHEET" >&2
    exit 2
fi
SHEET="$(cd "$(dirname "$SHEET")" && pwd)/$(basename "$SHEET")"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/sheet_ready.XXXXXX")" || { echo "sheet_ready: cannot make a working directory" >&2; exit 2; }
trap 'rm -rf "${WORK:?}"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# The visit: the sheet up to its first finished or withdrawn block, line ends as LF. Its line numbers are the sheet's.
tr -d '\r' < "$SHEET" | awk '/^# (DONE|\(WITHDRAWN)/ { exit } { print }' > "$WORK/visit"

# --- the report's parts -------------------------------------------------------------------------------------------------
ROW_NAME=(); ROW_OWNER=(); ROW_VERDICT=()
N_REFUSED=0         # checks refused
N_NEEDS=0           # checks judged, wholly or in part, at the seal
N_CANNOT=0          # checks that could not judge
N_HUMAN=0           # checks a human finishes
N_ABSENT=0          # checks whose line the sheet does not have
: > "$WORK/refusals"; : > "$WORK/needs"; : > "$WORK/human"

# row <check> <owner> <verdict>
row() {
    ROW_NAME+=("$1"); ROW_OWNER+=("$2"); ROW_VERDICT+=("$3")
    case "$3" in
        REFUSED*)    N_REFUSED=$((N_REFUSED + 1)) ;;
        NEEDS-SEAL*) N_NEEDS=$((N_NEEDS + 1)) ;;
        OK+READ*)    N_HUMAN=$((N_HUMAN + 1)) ;;
        NOT-PRESENT*) N_ABSENT=$((N_ABSENT + 1)) ;;
    esac
}

# cannot_row <check> <owner> <why>: a check that could not judge
cannot_row() {
    row "$1" "$2" "NOT-RUN($3)"
    N_CANNOT=$((N_CANNOT + 1))
}

# refusal <check> <owner>: one refusal, its text on stdin, as the tool gave it
refusal() {
    {
        echo ""
        echo "[$1]  (rule of $2)"
        sed 's/^/    /'
    } >> "$WORK/refusals"
}

# with_lines: stdin to stdout, and after each line that quotes a line of the visit (16 characters or more, trimmed), the
# number of that sheet line, so that a tool's message that shows only the line's text names its place too
with_lines() {
    awk -v visit="$WORK/visit" '
        BEGIN {
            while ((getline l < visit) > 0) {
                n++
                gsub(/^[ \t]+|[ \t]+$/, "", l)
                if (length(l) >= 16) S[n] = l
            }
        }
        {
            print
            nums = ""
            for (i = 1; i <= n; i++) if ((i in S) && index($0, S[i]) > 0) nums = nums (nums == "" ? "" : ", ") i
            if (nums != "") print "      ^ sheet line " nums
        }'
}

# --- the seal's line reader, and what a seal needs of the tree -------------------------------------------------------------
SB="tools/seal_build.sh --check-lines"
CL_OK=0
if [[ ! -x "$TOOLS/seal_build.sh" ]]; then
    CL_WHY="tools/seal_build.sh is not there to run"
else
    CL_RC=0
    "$TOOLS/seal_build.sh" --check-lines --sheet "$SHEET" ${PASS[@]+"${PASS[@]}"} > "$WORK/cl" 2>&1 || CL_RC=$?
    if [[ $CL_RC -le 1 ]] && grep -q "^ITEM$TAB" "$WORK/cl"; then
        CL_OK=1
    else
        CL_WHY="seal_build.sh --check-lines exit $CL_RC: $(tail -1 "$WORK/cl")"
    fi
fi

# cl_count <verdict> <class>...: the number of --check-lines records of those classes with that verdict
cl_count() {
    local v="$1"
    shift
    awk -F '\t' -v v="$v" -v classes=" $* " '$1 == "ITEM" && $4 == v && index(classes, " " $3 " ") > 0 { n++ } END { print n + 0 }' "$WORK/cl"
}

# cl_show <verdict> <class>...: those records, each as its sheet line and text, then its why and fix lines
cl_show() {
    local v="$1"
    shift
    awk -F '\t' -v v="$v" -v classes=" $* " '
        $1 == "ITEM" { on = ($4 == v && index(classes, " " $3 " ") > 0); if (on) print ($2 == "-" ? "" : "sheet line " $2 ": ") $5; next }
        on && /^  (why|fix): / { print }' "$WORK/cl"
}

# cl_row <check> <class>...: one row from the records of those classes: REFUSED with its refusals listed, NEEDS-SEAL
# with what waits listed, or OK
cl_row() {
    local name="$1" r s
    shift
    if [[ $CL_OK -ne 1 ]]; then cannot_row "$name" "$SB" "$CL_WHY"; return; fi
    r="$(cl_count REFUSED "$@")"; s="$(cl_count NEEDS-SEAL "$@")"
    if [[ "$r" -gt 0 ]]; then
        row "$name" "$SB" "REFUSED ($r)"
        cl_show REFUSED "$@" | refusal "$name" "$SB"
    elif [[ "$s" -gt 0 ]]; then
        row "$name" "$SB" "NEEDS-SEAL ($s)"
        { echo "[$name]"; cl_show NEEDS-SEAL "$@" | sed 's/^/    /'; } >> "$WORK/needs"
    else
        row "$name" "$SB" "OK"
    fi
}

cl_row "runner lines are read by the seal (consumed)" not-consumed
cl_row "the formatter's lines carry their card symbols" formatter-symbols
cl_row "the cards a formatting line needs (--card)" card
cl_row "each source is one a seal builds" source
cl_row "release sources: tree held to its tag, program sealable" release
cl_row "every runner has a sealed path (no bench compile)" no-sealed-path
if [[ $CL_OK -eq 1 && "$(cl_count REFUSED compiler-pin catalog-line)" -eq 0 ]] && ! grep -q 'catalog_pass.sh --seal-check: ' "$WORK/cl"; then
    row "the catalog's compiler pin (PINNED_PNUT)" "tools/catalog_pass.sh --seal-check" "NOT-RUN(no catalog_pass.sh line of the visit seals anything)"
else
    cl_row "the catalog's compiler pin (PINNED_PNUT)" compiler-pin catalog-line
fi
cl_row "the tree a seal needs (seal scope clean and committed)" tree
cl_row "a seal already at --out is this tree's" seal-dir
cl_row "runners sealed by their own --seal read their options" consumed
cl_row "check_single_driver.sh (a new seal's gate)" gate
row "the builds, and the tree unchanged while they run" "tools/seal_build.sh" "NEEDS-SEAL"
{
    echo "[the builds, and the tree unchanged while they run]"
    echo "    every binary is built by run_test.sh --build-only at the seal; a release build's .map is read for one driver;"
    echo "    the seal's close holds the tree to its header"
} >> "$WORK/needs"

# --- each release tree a command names ---------------------------------------------------------------------------------------
# The tags are the seal's line reader's: the "tag:" line of each of its records of class release, which it writes for a
# command whose source it placed in a release tree. Prose or a table cell that names a tree is no command, and asks for
# no tree.
RT="tools/release_tree.sh <tag> --check"
if [[ $CL_OK -ne 1 ]]; then
    cannot_row "release trees are made and current" "$RT" "the release sources are the seal's line reader's to name, and it did not run: $CL_WHY"
elif [[ ! -x "$TOOLS/release_tree.sh" ]]; then
    cannot_row "release trees are made and current" "$RT" "tools/release_tree.sh is not there to run"
else
    TAGS="$(awk -F '\t' '
        $1 == "ITEM" { on = ($3 == "release"); next }
        on && /^  tag: / { print substr($0, 8) }' "$WORK/cl" | LC_ALL=C sort -u)"
    if [[ -z "$TAGS" ]]; then
        row "release trees are made and current" "$RT" "NOT-RUN(no command of the visit builds a source of a release tree)"
    else
        rt_bad=0
        for tag in $TAGS; do
            rt_rc=0
            "$TOOLS/release_tree.sh" "$tag" --check > "$WORK/rt" 2>&1 || rt_rc=$?
            if [[ $rt_rc -ne 0 ]]; then
                rt_bad=$((rt_bad + 1))
                {
                    echo "release tree $tag (exit $rt_rc):"
                    sed 's/^/  /' "$WORK/rt"
                    echo "  fix: as the line above says; a tree that is not made is made by ./release_tree.sh $tag (it writes under tools/logs/, which git ignores)"
                } | refusal "release trees are made and current" "tools/release_tree.sh $tag --check"
            fi
        done
        if [[ $rt_bad -gt 0 ]]; then
            row "release trees are made and current" "$RT" "REFUSED ($rt_bad)"
        else
            row "release trees are made and current" "$RT" "OK ($(printf '%s' "$TAGS" | tr '\n' ' '))"
        fi
    fi
fi

# --- every --sheet rule of the sheet gate ----------------------------------------------------------------------------------
CSA="tools/check_suite_audits.sh --sheet --unsealed"
CSA_RC=0
if [[ ! -x "$TOOLS/check_suite_audits.sh" ]]; then
    CSA_RC=127
    echo "tools/check_suite_audits.sh is not there to run" > "$WORK/csa"
else
    "$TOOLS/check_suite_audits.sh" --sheet "$SHEET" --unsealed > "$WORK/csa" 2>&1 || CSA_RC=$?
fi

# csa_block <rule>: the gate's output for one rule, the lines before its "RULE <rule>: ..." line and after the one before
csa_block() {
    awk -v want="$1:" '
        /^RULE [a-z-]+: / { if ($2 == want) { printf "%s", buf; exit } buf = ""; next }
        { buf = buf $0 "\n" }' "$WORK/csa"
}

# csa_row <rule> <check>
csa_row() {
    local v
    v="$(sed -n "s/^RULE $1: //p" "$WORK/csa" | head -1)"
    case "$v" in
        OK) row "$2" "$CSA" "OK" ;;
        REFUSED)
            row "$2" "$CSA" "REFUSED"
            csa_block "$1" | with_lines | refusal "$2" "tools/check_suite_audits.sh --sheet, rule $1" ;;
        NEEDS-SEAL)
            row "$2" "$CSA" "NEEDS-SEAL"
            { echo "[$2]"; csa_block "$1" | sed 's/^/    /'; } >> "$WORK/needs" ;;
        CANNOT-JUDGE)
            cannot_row "$2" "$CSA" "$(csa_block "$1" | head -1)" ;;
        *)
            cannot_row "$2" "$CSA" "the gate ended (exit $CSA_RC) before this rule: $(grep -v '^RULE ' "$WORK/csa" | tail -1)" ;;
    esac
}

csa_row retrospective   "the previous crossing has its retrospective"
csa_row look-alikes     "look-alike cards are named with their mark"
csa_row debug-data      "DEBUG-data gate record for this scope and compiler"
csa_row smoke           "the smoke suite runs only through run_regression.sh"
csa_row sealed-lines    "bench lines run from a seal the sheet pins"
csa_row framework-proof "the framework is proven, or the visit proves it"
csa_row only-lists      "run_regression.sh --only lists and --set names can be read"
csa_row survey          "survey block lines run through run_regression.sh"
csa_row placement       "every command's source is placed"
csa_row undeclared      "every program that prints totals declares"
csa_row audit-state     "every judged file is CLEAN in the audit ledger"

# --- the flip's own preconditions, by the hook's own code ---------------------------------------------------------------------
HOOK="tools/baton_pre_flip_hook.sh"
H_SCOPE="the source scope is committed, nothing staged (flip)"
H_PIN="the sheet's Compiler pin line is the installed compiler"
H_SHA="the sheet's Build SHA lines build the source in scope"

# run_hook <sheet> [<directories put first on PATH>]: the hook's output in $WORK/hook, its exit as the status. It runs
# from $WORK/hook.d, beside a check_debug_cap.sh that measures nothing, so its DEBUG-data step starts no compile whatever
# record is on disk.
run_hook() {
    ( cd "$ROOT" && PATH="${2:+$2:}$PATH" SHEET_READY_GIT="$HOOK_GIT" BATON_FLIP_RUN_SHEET="$1" BATON_FLIP_SCOPE_SHA="$HOOK_SHA" \
        sh "$WORK/hook.d/baton_pre_flip_hook.sh" "${SOURCE_SCOPE[@]}" ) > "$WORK/hook" 2>&1
}

# The hook stops at its first refusal, and its checks stand in the order scope, compiler pin, Build SHA. Each is reached
# on its own by running the hook's own code with what stands before the check answered for it, never by a second
# reading of the sheet:
#   scope       the hook as the flip runs it
#   pin         past the scope check: $WORK/shim.git is git for everything but the hook's two questions about the tree's
#               state (git status --porcelain, git diff --cached), which it answers with nothing. Whether the sheet has
#               a pin line is the hook's answer too: beside a pnut-ts that reports nothing ($WORK/shim.nopnut) the hook
#               refuses every pin it reads, and passes the step only when it read none
#   Build SHA   past the scope check and the pin's: the same git, on a copy of the sheet without its "Compiler pin:"
#               lines. The hook says itself when the sheet has no Build SHA line
hook_why=""
if [[ ! -r "$TOOLS/baton_pre_flip_hook.sh" ]]; then
    hook_why="$HOOK is not in this tree"
elif ! . "$TOOLS/lib_scope.sh" 2>/dev/null; then
    hook_why="tools/lib_scope.sh cannot be sourced, so the source scope is unknown"
elif ! scope_load "$ROOT" 2> "$WORK/scope.err"; then
    hook_why="the source scope cannot be read: $(head -1 "$WORK/scope.err")"
else
    HOOK_GIT="$(command -v git)"
    HOOK_SHA="$(git -C "$ROOT" log -1 --format=%h -- "${SOURCE_SCOPE[@]}" 2>/dev/null)"
    [[ -n "$HOOK_SHA" ]] || hook_why="git names no commit for the source scope"
    mkdir "$WORK/hook.d" "$WORK/shim.git" "$WORK/shim.nopnut" && cp "$TOOLS/baton_pre_flip_hook.sh" "$TOOLS/lib_cap_record.sh" "$TOOLS/lib_timeout.sh" "$WORK/hook.d/" 2>/dev/null \
        || hook_why="the hook and the two libraries it reads cannot be copied"
    printf '#!/bin/sh\necho "sheet_ready: the DEBUG-data gate is not run here; its record is the check above"\nexit 0\n' > "$WORK/hook.d/check_debug_cap.sh"
    printf '%s\n' '#!/bin/sh' \
        'if [ "${1:-}" = status ] && [ "${2:-}" = --porcelain ]; then exit 0; fi' \
        'if [ "${1:-}" = diff ] && [ "${2:-}" = --cached ]; then exit 0; fi' \
        'exec "$SHEET_READY_GIT" "$@"' > "$WORK/shim.git/git"
    printf '#!/bin/sh\nexit 0\n' > "$WORK/shim.nopnut/pnut-ts"
    chmod +x "$WORK/hook.d/check_debug_cap.sh" "$WORK/shim.git/git" "$WORK/shim.nopnut/pnut-ts" 2>/dev/null
fi
if [[ -n "$hook_why" ]]; then
    cannot_row "$H_SCOPE" "$HOOK" "$hook_why"
    row "$H_PIN" "$HOOK" "NOT-RUN(as the row above)"
    row "$H_SHA" "$HOOK" "NOT-RUN(as the row above)"
else
    # the scope
    h_rc=0
    run_hook "$SHEET" || h_rc=$?
    if grep -q -E 'the source scope is not clean|staged but uncommitted' "$WORK/hook"; then
        row "$H_SCOPE" "$HOOK" "REFUSED"
        { cat "$WORK/hook"; echo "fix: commit the source scope (git status --short -- ${SOURCE_SCOPE[*]}), and leave nothing staged (git diff --cached --name-only)"; } | refusal "$H_SCOPE" "$HOOK"
    elif [[ $h_rc -eq 0 ]] || grep -q -E 'the sheet pins|Build SHA' "$WORK/hook"; then
        row "$H_SCOPE" "$HOOK" "OK"
    else
        cannot_row "$H_SCOPE" "$HOOK" "the hook ended exit $h_rc: $(tail -1 "$WORK/hook")"
    fi
    # the compiler pin
    h_rc=0
    run_hook "$SHEET" "$WORK/shim.git:$WORK/shim.nopnut" || h_rc=$?
    if grep -q 'the sheet pins' "$WORK/hook"; then
        h_rc=0
        run_hook "$SHEET" "$WORK/shim.git" || h_rc=$?
        if grep -q 'the sheet pins' "$WORK/hook"; then
            row "$H_PIN" "$HOOK" "REFUSED"
            grep -v '^sheet_ready: ' "$WORK/hook" | refusal "$H_PIN" "$HOOK"
        elif [[ $h_rc -eq 0 ]] || grep -q 'Build SHA' "$WORK/hook"; then
            row "$H_PIN" "$HOOK" "OK"
        else
            cannot_row "$H_PIN" "$HOOK" "the hook ended exit $h_rc: $(tail -1 "$WORK/hook")"
        fi
    elif [[ $h_rc -eq 0 ]] || grep -q 'Build SHA' "$WORK/hook"; then
        row "$H_PIN" "$HOOK" "NOT-PRESENT (no 'Compiler pin:' line: the flip has no compiler to compare)"
    else
        cannot_row "$H_PIN" "$HOOK" "the hook ended exit $h_rc: $(tail -1 "$WORK/hook")"
    fi
    # the Build SHA lines
    grep -v '^Compiler pin:' "$SHEET" > "$WORK/sheet-nopin.md"
    h_rc=0
    run_hook "$WORK/sheet-nopin.md" "$WORK/shim.git" || h_rc=$?
    if [[ $h_rc -eq 0 ]] && grep -q 'the sheet has no Build SHA line' "$WORK/hook"; then
        row "$H_SHA" "$HOOK" "NOT-PRESENT (no 'Build SHA' line: the flip has no build to compare)"
    elif [[ $h_rc -eq 0 ]]; then
        row "$H_SHA" "$HOOK" "OK"
    elif grep -q 'Build SHA' "$WORK/hook"; then
        row "$H_SHA" "$HOOK" "REFUSED"
        grep -v '^sheet_ready: ' "$WORK/hook" | refusal "$H_SHA" "$HOOK"
    else
        cannot_row "$H_SHA" "$HOOK" "the hook ended exit $h_rc: $(tail -1 "$WORK/hook")"
    fi
fi

# --- the sheet-shape rules ("D10 seal") ----------------------------------------------------------------------------------------
D10="tools/sheet_ready.sh (D10 seal)"

# kind: the visit's heading, or the lines under it before the next heading or table, say discovery or certification
HEAD_N="$(grep -n -m1 -E '^# CROSSING ' "$WORK/visit" | cut -d: -f1)"
[[ -n "$HEAD_N" ]] || HEAD_N="$(grep -n -m1 -E '^# ' "$WORK/visit" | cut -d: -f1)"
KIND=""
if [[ -z "$HEAD_N" ]]; then
    row "the visit says discovery or certification" "$D10" "REFUSED"
    {
        echo "the visit has no '# ' heading"
        echo "  why: a sheet that is discovery says so in its heading, so its reds are findings, not verdicts"
        echo "  fix: head the visit '# CROSSING <N> -- ...' and write 'This visit is discovery.' (or 'certification') under it"
    } | refusal "the visit says discovery or certification" "$D10"
else
    HEAD_TEXT="$(sed -n "${HEAD_N}p" "$WORK/visit")"
    UNDER="$(awk -v h="$HEAD_N" 'NR > h && (/^#/ || /^\|/ || NR > h + 12) { exit } NR > h { print }' "$WORK/visit")"
    said="$(printf '%s\n%s\n' "$HEAD_TEXT" "$UNDER" | grep -i -o -E 'this (visit|sheet|crossing) is (a )?(discovery|certification)' | head -1 | tr '[:upper:]' '[:lower:]')"
    case "$said" in
        *discovery) KIND=discovery ;;
        *certification) KIND=certification ;;
        *)
            hd="$(printf '%s' "$HEAD_TEXT" | grep -i -c -w 'discovery' || true)"
            hc="$(printf '%s' "$HEAD_TEXT" | grep -i -c -w 'certification' || true)"
            if [[ "$hd" -gt 0 && "$hc" -eq 0 ]]; then KIND=discovery; fi
            if [[ "$hc" -gt 0 && "$hd" -eq 0 ]]; then KIND=certification; fi ;;
    esac
    if [[ -n "$KIND" ]]; then
        row "the visit says discovery or certification" "$D10" "OK ($KIND)"
    else
        row "the visit says discovery or certification" "$D10" "REFUSED"
        {
            echo "sheet line $HEAD_N: $HEAD_TEXT"
            echo "  why: neither the heading nor the lines under it (to the next heading or table) say whether the visit is discovery or certification; a sheet that is discovery says so, so its reds are findings, not verdicts"
            echo "  fix: put the word in the heading, or write '**This visit is discovery.**' (or 'certification') directly under it"
        } | refusal "the visit says discovery or certification" "$D10"
    fi
fi

# left out: the discovery still open ahead of the visit is named
LEFT_N="$(grep -n -m1 -i -E 'left out on purpose|discovery still open' "$WORK/visit" | cut -d: -f1)"
if [[ -n "$LEFT_N" ]]; then
    if [[ "$KIND" == certification ]]; then
        row "the visit names the discovery still open" "$D10" "OK+READ (sheet line $LEFT_N)"
        {
            echo "[the visit names the discovery still open]"
            echo "    a certification visit is sealed only when the discovery still open is none: read sheet line $LEFT_N and what follows it"
        } >> "$WORK/human"
    else
        row "the visit names the discovery still open" "$D10" "OK (sheet line $LEFT_N)"
    fi
else
    row "the visit names the discovery still open" "$D10" "REFUSED"
    {
        echo "the visit holds no line with 'Left out on purpose' or 'Discovery still open'"
        echo "  why: before the seal, the sheet names the discovery still open ahead of it (burn-down seatings, survey runs, configuration builds not yet run)"
        echo "  fix: add a paragraph '**Left out on purpose:** ...' naming each; on a certification sheet the list is empty: '**Discovery still open:** none'"
    } | refusal "the visit names the discovery still open" "$D10"
fi

# last step: on a discovery sheet no bench run stands after the last card block
LAST="a discovery sheet's last step is the hand-back"
if [[ "$KIND" != discovery ]]; then
    row "$LAST" "$D10" "NOT-RUN($([[ -n "$KIND" ]] && echo "the visit is $KIND: the rule is a discovery sheet's" || echo "the visit's kind is not known"))"
elif ! "$TOOLS/check_suite_audits.sh" --sheet "$SHEET" --bench-lines > "$WORK/bench" 2> "$WORK/bench.err"; then
    cannot_row "$LAST" "$D10" "check_suite_audits.sh --bench-lines failed: $(tail -1 "$WORK/bench.err")"
else
    # the block table's rows: "<sheet line><TAB><block><TAB><its steps cell>"
    awk '
        function trim(s) { gsub(/^[ \t*`]+|[ \t*`]+$/, "", s); return s }
        /^\|/ {
            n = split($0, c, "|")
            if (!intable) {
                intable = 1; isblock = 0; stepcol = 0
                if (tolower(trim(c[2])) == "block") {
                    for (i = 2; i < n; i++) if (tolower(c[i]) ~ /steps/) stepcol = i
                    if (stepcol) { isblock = 1; nrows = 0 }
                }
                next
            }
            if ($0 ~ /^\|[-: |]+\|?[ \t]*$/) next
            if (isblock) { nrows++; RL[nrows] = NR; RID[nrows] = trim(c[2]); RST[nrows] = c[stepcol] }
            next
        }
        { intable = 0 }
        END { for (i = 1; i <= nrows; i++) print RL[i] "\t" RID[i] "\t" RST[i] }' "$WORK/visit" > "$WORK/blocks"
    if [[ ! -s "$WORK/blocks" ]]; then
        row "$LAST" "$D10" "OK+READ (no block table found)"
        {
            echo "[$LAST]"
            echo "    the visit has no table whose header row begins '| block |' and has a 'steps' column, so no bench line can"
            echo "    be tied to a card block. Read the end of the sheet: no run stands after the last card seating. Its last bench lines:"
            tail -3 "$WORK/bench" | awk -F '\t' '{ print "    sheet line " $1 ": " $4 }'
        } >> "$WORK/human"
    else
        awk -F '\t' -v rows="$WORK/blocks" '
            function trim(s) { gsub(/^[ \t*`]+|[ \t*`]+$/, "", s); return s }
            BEGIN {
                while ((getline l < rows) > 0) {
                    split(l, f, "\t"); nb++; ROWOF[f[1]] = nb; BLINE[nb] = f[1]
                    m = split(f[3], t, /[ \t,;()`*]+/)
                    for (i = 1; i <= m; i++) if (t[i] != "") { TOK[t[i]] = 1; OWNER[t[i]] = nb }
                }
            }
            {
                n = $1; line = $4; id = ""
                if (n in ROWOF) { print ((ROWOF[n] == nb) ? "LAST" : "STEP") "\t" n "\t" line; next }
                if (line ~ /^\|/) { split(line, c, "|"); id = trim(c[2]) }
                if (id != "") {
                    if (!(id in TOK)) print "ORPHAN\t" n "\t" line
                    else print ((OWNER[id] == nb) ? "LAST" : "STEP") "\t" n "\t" line
                }
                else if (n > BLINE[nb]) print "AFTER\t" n "\t" line
                else print "LOOSE\t" n "\t" line
            }' "$WORK/bench" > "$WORK/steps"
        n_bad="$(grep -c -E "^(ORPHAN|AFTER)$TAB" "$WORK/steps" || true)"
        last_row="$(tail -1 "$WORK/blocks")"
        last_line="${last_row%%"$TAB"*}"
        if [[ "$n_bad" -gt 0 ]]; then
            row "$LAST" "$D10" "REFUSED ($n_bad)"
            {
                awk -F '\t' '
                    $1 == "ORPHAN" { print "sheet line " $2 ": " $3; print "  why: a bench runner line in a step row whose step no card block names in its steps cell: a run that belongs to no seating" }
                    $1 == "AFTER"  { print "sheet line " $2 ": " $3; print "  why: a bench runner line after the block table, in no step row: a run after the last card block" }' "$WORK/steps"
                echo "  fix: a discovery sheet ends at the hand-back. Name the step in the steps cell of the block it runs in, or take the run off this sheet and plan it after the hand-back, on its own sheet"
            } | refusal "$LAST" "$D10"
        else
            row "$LAST" "$D10" "OK+READ (no run outside a card block)"
        fi
        {
            echo "[$LAST]"
            echo "    no step of the last card block is judged a long run here. The last block is sheet line $last_line:"
            echo "      $(sed -n "${last_line}p" "$WORK/visit")"
            echo "    its bench runner lines, to be read (an overnight sweep, a configuration batch or a certification run does not stay):"
            awk -F '\t' '$1 == "LAST" { print "      sheet line " $2 ": " $3; n++ } END { if (!n) print "      (none found by its step names)" }' "$WORK/steps"
            if grep -q "^LOOSE$TAB" "$WORK/steps"; then
                echo "    bench runner lines before the block table that stand in no step row (tie each to a block by reading):"
                awk -F '\t' '$1 == "LOOSE" { print "      sheet line " $2 ": " $3 }' "$WORK/steps"
            fi
        } >> "$WORK/human"
    fi
fi

# --- the report -------------------------------------------------------------------------------------------------------------------
echo "sheet_ready: $SHEET"
echo "             the visit is its first $(wc -l < "$WORK/visit" | tr -d ' ') line(s); nothing is built, no seal is opened"
echo ""
printf '  %-58s %-48s %s\n' "CHECK" "ITS OWNER" "VERDICT"
i=0
while [[ $i -lt ${#ROW_NAME[@]} ]]; do
    printf '  %-58s %-48s %s\n' "${ROW_NAME[$i]}" "${ROW_OWNER[$i]}" "${ROW_VERDICT[$i]}"
    i=$((i + 1))
done
if [[ -s "$WORK/refusals" ]]; then
    echo ""
    echo "REFUSALS -- each with its sheet line, its reason and what clears it"
    cat "$WORK/refusals"
fi
echo ""
echo "JUDGED AT THE SEAL -- not judged here, and not passed"
sed 's/^/  /' "$WORK/needs"
if [[ -s "$WORK/human" ]]; then
    echo ""
    echo "FOR A HUMAN TO READ -- what OK+READ leaves open"
    sed 's/^/  /' "$WORK/human"
fi
echo ""
SUMMARY="$N_REFUSED check(s) refused, $N_NEEDS judged at the seal, $N_CANNOT could not judge, $N_ABSENT not present, $N_HUMAN for a human to read"
if [[ $N_REFUSED -gt 0 ]]; then
    echo "sheet_ready: NOT READY -- $SUMMARY"
    exit 1
fi
if [[ $N_CANNOT -gt 0 ]]; then
    echo "sheet_ready: NOT JUDGED -- $SUMMARY"
    exit 2
fi
echo "sheet_ready: READY TO SEAL -- $SUMMARY"
exit 0
