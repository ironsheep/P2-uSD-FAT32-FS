#!/usr/bin/env bash
#
# check_suite_declarations.sh — check, from the source, that each regression suite's
# card-dependent declarations agree with its own card-dependent list.
#
# WHY THIS EXISTS. A suite declares to isp_rt_utilities.spin2 what it runs: declareSuite() takes the
# test count and the list of card-dependent tests (a DAT LONG of "N + utils.NEEDS_*" entries), and
# declareListedChecks(N, ...) then declares the run of each listed test. When a test is inserted
# or re-enabled, the numbers of every later test move; the list is easy to renumber and the
# declareListedChecks() calls are easy to miss. The runtime then refuses the run ("CARD-DEPENDENT RUN
# REFUSED: test #N") and fails the suite's "suite declaration valid" tests, but only on the board,
# after a flash and a run. This script finds the same mismatch at the desk.
#
# THE RULES IT HOLDS, TAKEN FROM THE RUNTIME (declareSuite() and declareListedChecks()):
#   1. Every declareListedChecks(N, ...) names a test that is on the list passed to declareSuite()
#      (entryOf(N) must be non-zero), where N is the entry's value masked to its test-number bits,
#      which is the leading integer of the entry "N + utils.NEEDS_...".
#   2. No test is declared twice (rowOfListed(N) must be -1).
#   3. Every N, in the list and in the calls, is between 1 and EXPECT_TESTS (the list's own bound
#      is declareSuite()'s; a call's is implied by rule 1).
#   Also taken from declareSuite(): the list's numbers are strictly ascending, and the list is
#   shorter than EXPECT_TESTS (one test must always run).
#
# WHAT IT READS. Every .spin2 under src/regression-tests/ (apparatus/ and TestCard/ included) and
# diagnostic-tests/ that calls declareSuite(), plus every SD_RT_*_tests.spin2. The isp_* libraries and
# the driver's own files (micro_sd_fat32_fs*) are left out: they are not programs. The rules above are
# applied to each that declares, except that an apparatus probe's disagreements are printed as NOTE and
# never fail the run: a probe's build arms hand the runtime declarations that break one rule each, on
# purpose, and tools/run_apparatus.sh judges those refusals against each arm's .expect.
#
# UNDECLARED. A program in that set that calls ShowTestEndCounts() (prints the totals line) and never
# declareSuite() is printed as "UNDECLARED <path>", with a count at the end. It does not fail this run:
# the host's reading of a transcript scores such a program "EXPECT: undeclared" (tools/lib_verdict.sh),
# except an apparatus probe, and the hard refusal belongs where a program is sent to the bench, at
# tools/check_suite_audits.sh --sheet, which refuses a sheet naming one. Most of the diagnostics are
# one-off probes that no sheet names, so failing the tree-wide run on them would fail every run for a
# reason nobody can act on; this line keeps the list in view. A call is a line outside a comment that
# is not a PUB/PRI definition. A comment is a single-quote line comment or a { } block (a {{ }} doc block
# included), which may span lines and nests; a { or ' inside a string literal opens none. Preprocessor
# arms (#ifdef) are not told apart, so a declareSuite() in one arm counts for every arm.
#
# THE CLAIM IT MAKES, AND NO MORE. "In every program that declares a suite, the numbers declared match
# the list by the rules above, and every program that prints the totals without declaring is listed."
# It does not say a number names the RIGHT test (that needs the test's
# own title and the run order), and it does not check the check counts. A number may be a literal,
# a CON constant (every definition of it is read, so a build arm that defines it twice is
# covered) or the variable of the enclosing "repeat v from A to B" (read as that whole range,
# once). Preprocessor arms are all read, never chosen, and EXPECT_TESTS is the largest value any
# arm gives it. A call number it cannot resolve, or a list it cannot read, FAILS: it is never
# skipped. A suite with no
# declareListedChecks() call and no list passes; a call with no list fails.
#
# ⛔ EVERY RUN TESTS ITSELF FIRST. Before the suites are read, the same check runs on a scratch
# suite that is good (must pass; its list spans two lines) and on scratch suites that are bad
# (a number off the list, a number twice, a number above EXPECT_TESTS, a number below 1, an
# unreadable call number, and a list out of order; each must fail). A wrong verdict exits 2 and
# measures nothing.
#
# Usage (from anywhere):
#   ./check_suite_declarations.sh              # self-test, then every suite
#   ./check_suite_declarations.sh --selftest   # self-test only
# Exit: 0 all agree, 1 at least one suite disagrees, 2 the self-test failed.

set -u

TOOLS_DIR="$(cd "$(dirname "$0")" && pwd)"
SUITE_DIR="$(cd "$TOOLS_DIR/../src/regression-tests" && pwd)"
DIAG_DIR="$(cd "$TOOLS_DIR/../diagnostic-tests" && pwd)"

# check_suite <file>: prints one "FAIL file:line message" per defect and one "ok" line when none.
# Returns 0 when the suite holds, 1 when not.
check_suite() {
    local file="$1" name
    name="$(basename "$file")"
    awk -v NAME="$name" '
    function trim(s) { gsub(/^[ \t]+|[ \t]+$/, "", s); return s }
    function bad(ln, msg) { printf "FAIL  %s:%d %s\n", NAME, ln, msg; nbad++ }
    # strip comments: a single quote outside a string starts a line comment; a { outside a string opens a block
    # comment (a {{ doc block is two levels of it), which nests, may span lines (bd carries the depth to the next
    # line) and ends at its matching }
    function nocomment(s,    i, c, q, out) {
        q = 0; out = ""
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
        return out
    }
    # split text on commas at parenthesis depth 0 into elem[1..n]
    function splitTop(s, elem,    i, c, d, n, cur) {
        d = 0; n = 0; cur = ""
        for (i = 1; i <= length(s); i++) {
            c = substr(s, i, 1)
            if (c == "(") d++
            if (c == ")") d--
            if (c == "," && d == 0) { elem[++n] = trim(cur); cur = "" } else cur = cur c
        }
        if (trim(cur) != "") elem[++n] = trim(cur)
        return n
    }
    # the integer values a token can take: a literal, or a CON constant (every definition of it,
    # since a build arm may define it again); returns the count, values in vals[1..n], 0 when unreadable
    function valuesOf(tok, vals,    k) {
        if (tok ~ /^[0-9]+$/) { vals[1] = tok + 0; return 1 }
        if (tok in symN) { for (k = 1; k <= symN[tok]; k++) vals[k] = symV[tok, k]; return symN[tok] }
        return 0
    }
    BEGIN { bd = 0; nbad = 0; expTests = -1; listName = ""; nCalls = 0; inList = 0; nList = 0; rvar = "" }
    {
        line = nocomment($0)
        # CON constant = <integer>: every one is kept, EXPECT_TESTS among them
        if (line ~ /^[ \t]*[A-Z][A-Za-z0-9_]*[ \t]*=[ \t]*[0-9]+[ \t]*$/) {
            v = line; sub(/^[^=]*=/, "", v); v = trim(v)
            k = line; sub(/[ \t]*=.*$/, "", k); k = trim(k)
            symV[k, ++symN[k]] = v + 0
            if (k == "EXPECT_TESTS" && v + 0 > expTests) expTests = v + 0
        }
        else if (line ~ /^[ \t]*EXPECT_TESTS[ \t]*=/) bad(NR, "EXPECT_TESTS is not a literal integer: " line)
        # repeat <var> from <lo> to <hi>: what a variable in a call may stand for
        if (line ~ /^[ \t]*repeat[ \t]+[A-Za-z_][A-Za-z0-9_]*[ \t]+from[ \t]+[0-9]+[ \t]+to[ \t]+[0-9]+[ \t]*$/) {
            split(trim(line), rp, /[ \t]+/); rvar = rp[2]; rlo = rp[4] + 0; rhi = rp[6] + 0; rline = NR
        } else if (line ~ /^[ \t]*(PRI|PUB)[ \t]/) rvar = ""
        # declareSuite(tests, checks, @list | 0)
        if (line ~ /utils\.declareSuite[ \t]*\(/ && !/PUB/) {
            v = line; sub(/^.*declareSuite[ \t]*\(/, "", v); sub(/\)[^)]*$/, "", v)
            m = splitTop(v, parts)
            if (m != 3) bad(NR, "declareSuite() does not take three arguments here")
            else { listName = parts[3]; sub(/^@/, "", listName); suiteLine = NR }
        }
        # declareListedChecks(N, ...)
        if (line ~ /utils\.declareListedChecks[ \t]*\(/) {
            v = line; sub(/^.*declareListedChecks[ \t]*\(/, "", v)
            m = splitTop(v, parts)
            n = parts[1]
            nCalls++; callN[nCalls] = n; callLine[nCalls] = NR
            callGroup[nCalls] = (rvar != "" && n == rvar) ? rline : 0
            if (callGroup[nCalls]) { grpLo[rline] = rlo; grpHi[rline] = rhi }
        }
        # the list: the label line, then following lines that start with LONG
        # (every labelled LONG block is kept, so the list may sit before or after declareSuite())
        if (line ~ /^[A-Za-z_][A-Za-z0-9_]*[ \t]+LONG[ \t]/) {
            lbl = line; sub(/[ \t].*$/, "", lbl); inList = lbl
            blkLine[lbl] = NR; text = line; sub(/^[^ \t]+[ \t]+LONG/, "", text); blk[lbl] = text; next
        }
        if (inList != 0) {
            if (line ~ /^#/) next                 # a preprocessor line inside the list: every arm is read
            if (line ~ /^[ \t]+LONG[ \t]/) { t = line; sub(/^[ \t]+LONG/, "", t); blk[inList] = blk[inList] "," t; next }
            inList = 0
        }
    }
    END {
        # parse the accumulated list text
        acc = blk[listName]; listLine = blkLine[listName]
        if (listName != "" && listName != "0") {
            if (acc == "") bad(suiteLine, "the list " listName " passed to declareSuite() was not found as a DAT LONG")
            else {
                ne = splitTop(acc, el); prior = 0; terminated = 0
                for (i = 1; i <= ne; i++) {
                    e = el[i]
                    if (e == "0") { terminated = 1; break }
                    if (e !~ /^[A-Za-z0-9_]+([ \t]*\+|[ \t]*$)/) { bad(listLine, "list element is not N + utils.NEEDS_...: " e); continue }
                    tok = e; sub(/[ \t]*\+.*$/, "", tok)
                    nv = valuesOf(tok, vv)
                    if (nv == 0) { bad(listLine, "list number is not an integer or a CON constant: " tok); continue }
                    inlistTok[tok] = 1
                    for (k = 1; k <= nv; k++) {
                        if (vv[k] < 1 || (expTests > 0 && vv[k] > expTests)) bad(listLine, "list number " vv[k] " is outside 1.." expTests)
                        inlist[vv[k]] = 1
                    }
                    if (nv == 1) {
                        if (vv[1] <= prior) bad(listLine, "list number " vv[1] " is not above the one before it (" prior ")")
                        prior = vv[1]
                    }
                    nListed++
                }
                if (!terminated) bad(listLine, "the list has no 0 terminator")
                if (expTests > 0 && nListed >= expTests) bad(listLine, "the list holds " nListed " tests of " expTests ": one must always run")
            }
        }
        if (nCalls > 0 && (listName == "" || listName == "0")) bad(callLine[1], "declareListedChecks() is called but declareSuite() was given no list")
        for (c = 1; c <= nCalls; c++) {
            n = callN[c]; g = callGroup[c]
            # the numbers this call may declare: a loop variable stands for its loop range, once per loop
            if (g) {
                if (g in grpDone) continue
                grpDone[g] = 1; nv = 0
                for (k = grpLo[g]; k <= grpHi[g]; k++) vv[++nv] = k
            } else {
                nv = valuesOf(n, vv)
                if (nv == 0) { bad(callLine[c], "declareListedChecks number is not an integer, a CON constant or a repeat variable: " n); continue }
            }
            for (k = 1; k <= nv; k++) {
                n2 = vv[k]
                if (n2 < 1 || (expTests > 0 && n2 > expTests)) bad(callLine[c], "declareListedChecks(" n2 ") is outside 1.." expTests)
                if (!(n2 in inlist)) bad(callLine[c], "declareListedChecks(" n2 ") names a test that is not on the card-dependent list")
            }
            if (!g && nv > 1) {                       # a constant a build arm defines twice is one test, by its name
                if (n in seen) bad(callLine[c], "declareListedChecks(" n ") is declared twice (first at line " seen[n] ")")
                else seen[n] = callLine[c]
            }
            for (k = 1; k <= nv; k++) {
                if (g || nv == 1) {
                    if (vv[k] in seenNum && seenNum[vv[k]] != c) bad(callLine[c], "declareListedChecks covers test " vv[k] " already declared at line " callLine[seenNum[vv[k]]])
                    else seenNum[vv[k]] = c
                }
            }
        }
        if (nbad == 0) printf "ok    %-36s list %d tests, %d declared, EXPECT_TESTS %d\n", NAME, nListed + 0, nCalls, expTests
        exit (nbad > 0)
    }' "$file"
}

# prints_totals <file>: prints "undeclared" when the file calls ShowTestEndCounts() and never declareSuite(),
# "declared" when it calls declareSuite(), and "none" otherwise. A comment (a single quote outside a string
# starts one; a { outside a string opens a block comment, which nests and may span lines) and a PUB/PRI definition
# line are not calls.
prints_totals() {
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
        END { print (declared ? "declared" : (totals ? "undeclared" : "none")) }' "$1"
}

# A scratch suite: $1 = list lines, $2 = declareListedChecks lines, $3 = EXPECT_TESTS
write_scratch() {
    printf '  EXPECT_TESTS         = %s\n' "$3" > "$1.spin2"
    printf '%s\n' "cardDependentTests LONG 3 + utils.NEEDS_CARD_STATE, 5 + utils.NEEDS_CMD23" \
        "                    LONG ${4:-7 + utils.NEEDS_VOLUME}, 0" >> "$1.spin2"
    printf '    utils.declareSuite(EXPECT_TESTS, 10, @cardDependentTests)\n' >> "$1.spin2"
    printf '%s\n' "$2" >> "$1.spin2"
}

selftest() {
    local dir rc=0 good bad
    dir="$(mktemp -d)" || { echo "SELFTEST: cannot make a scratch directory" >&2; return 1; }
    good='    utils.declareListedChecks(3, 1, 1, 0, 0)   '"' a comment, with a comma, in it"'
    utils.declareListedChecks(5, 2, 2, 0, 0)
    utils.declareListedChecks(7, 2, 2, 0, 0)'
    write_scratch "$dir/good" "$good" 12
    check_suite "$dir/good.spin2" >/dev/null || { echo "SELFTEST: a good suite (list on two lines) was failed" >&2; rc=1; }

    write_scratch "$dir/off"    '    utils.declareListedChecks(4, 1, 1, 0, 0)' 12
    check_suite "$dir/off.spin2"  >/dev/null && { echo "SELFTEST: a number off the list was passed" >&2; rc=1; }
    write_scratch "$dir/twice"  '    utils.declareListedChecks(3, 1, 1, 0, 0)
    utils.declareListedChecks(3, 1, 1, 0, 0)' 12
    check_suite "$dir/twice.spin2" >/dev/null && { echo "SELFTEST: a number declared twice was passed" >&2; rc=1; }
    write_scratch "$dir/above"  '    utils.declareListedChecks(3, 1, 1, 0, 0)' 6
    check_suite "$dir/above.spin2" >/dev/null && { echo "SELFTEST: a list number above EXPECT_TESTS was passed" >&2; rc=1; }
    write_scratch "$dir/zero"   '    utils.declareListedChecks(0, 1, 1, 0, 0)' 12
    check_suite "$dir/zero.spin2" >/dev/null && { echo "SELFTEST: a number below 1 was passed" >&2; rc=1; }
    write_scratch "$dir/name"   '    utils.declareListedChecks(FIRST, 1, 1, 0, 0)' 12
    check_suite "$dir/name.spin2" >/dev/null && { echo "SELFTEST: an unreadable number was passed" >&2; rc=1; }
    write_scratch "$dir/order"  '    utils.declareListedChecks(3, 1, 1, 0, 0)' 12 '4 + utils.NEEDS_VOLUME'
    check_suite "$dir/order.spin2" >/dev/null && { echo "SELFTEST: a list out of order was passed" >&2; rc=1; }
    # the second line of the list is the only place the failing number is: it must be read
    write_scratch "$dir/second" '    utils.declareListedChecks(9, 1, 1, 0, 0)' 12
    check_suite "$dir/second.spin2" >/dev/null && { echo "SELFTEST: a number on neither list line was passed" >&2; rc=1; }

    # the UNDECLARED detection: a program that prints the totals and never declares, one that declares, one
    # whose only mention is a definition or a comment, and one whose call follows a quote inside a string
    printf '    utils.ShowTestEndCounts(0, 0)\n' > "$dir/un.spin2"
    [ "$(prints_totals "$dir/un.spin2")" = undeclared ] || { echo "SELFTEST: a program printing totals with no declareSuite() was not found undeclared" >&2; rc=1; }
    printf '    utils.declareSuite(3, 5, 0)\n    utils.ShowTestEndCounts(0, 0)\n' > "$dir/de.spin2"
    [ "$(prints_totals "$dir/de.spin2")" = declared ] || { echo "SELFTEST: a declaring program was not found declared" >&2; rc=1; }
    printf "PUB ShowTestEndCounts(a, b)\n    ' utils.ShowTestEndCounts(0, 0) in a comment\n" > "$dir/no.spin2"
    [ "$(prints_totals "$dir/no.spin2")" = none ] || { echo "SELFTEST: a definition and a comment were counted as a call" >&2; rc=1; }
    printf '    debug("it'"'"'s")\n    utils.ShowTestEndCounts(0, 0)\n' > "$dir/qu.spin2"
    [ "$(prints_totals "$dir/qu.spin2")" = undeclared ] || { echo "SELFTEST: a call after a quote inside a string was missed" >&2; rc=1; }
    printf "    ' utils.declareSuite(3, 5, 0)\n    utils.ShowTestEndCounts(0, 0)\n" > "$dir/cm.spin2"
    [ "$(prints_totals "$dir/cm.spin2")" = undeclared ] || { echo "SELFTEST: a declareSuite() in a comment was counted as a declaration" >&2; rc=1; }
    # block comments: { }, {{ }} and one spanning lines (nested) hide a declareSuite(); one hiding the only
    # ShowTestEndCounts() makes the program none; a { inside a string opens nothing
    printf '    { utils.declareSuite(3, 5, 0) }\n    utils.ShowTestEndCounts(0, 0)\n' > "$dir/b1.spin2"
    [ "$(prints_totals "$dir/b1.spin2")" = undeclared ] || { echo "SELFTEST: a declareSuite() inside { } was counted as a declaration" >&2; rc=1; }
    printf '    {{ utils.declareSuite(3, 5, 0) }}\n    utils.ShowTestEndCounts(0, 0)\n' > "$dir/b2.spin2"
    [ "$(prints_totals "$dir/b2.spin2")" = undeclared ] || { echo "SELFTEST: a declareSuite() inside {{ }} was counted as a declaration" >&2; rc=1; }
    printf '{{ a doc block\n    utils.declareSuite(3, 5, 0)\n  { nested }\n    utils.declareSuite(3, 5, 0)\n}}\n    utils.ShowTestEndCounts(0, 0)\n' > "$dir/b3.spin2"
    [ "$(prints_totals "$dir/b3.spin2")" = undeclared ] || { echo "SELFTEST: a declareSuite() inside a multi-line block was counted as a declaration" >&2; rc=1; }
    printf '{\n    utils.ShowTestEndCounts(0, 0)\n}\n' > "$dir/b4.spin2"
    [ "$(prints_totals "$dir/b4.spin2")" = none ] || { echo "SELFTEST: a ShowTestEndCounts() inside a multi-line block was counted as a call" >&2; rc=1; }
    printf '    debug("{")\n    utils.declareSuite(3, 5, 0)\n' > "$dir/b5.spin2"
    [ "$(prints_totals "$dir/b5.spin2")" = declared ] || { echo "SELFTEST: a { inside a string was read as a block comment" >&2; rc=1; }
    # the declaration check reads past a block too: a bad call inside one is not a call
    write_scratch "$dir/blk" '    utils.declareListedChecks(3, 1, 1, 0, 0)
    {
    utils.declareListedChecks(4, 1, 1, 0, 0)
    }
    {{ utils.declareListedChecks(4, 1, 1, 0, 0) }}' 12
    check_suite "$dir/blk.spin2" >/dev/null || { echo "SELFTEST: a bad declareListedChecks() inside a block comment was counted" >&2; rc=1; }

    rm -rf "$dir"
    return $rc
}

if ! selftest; then
    echo "VERDICT: NO VERDICT — the self-test failed, so this check cannot be trusted to fail." >&2
    exit 2
fi
echo "self-test: good suite passed; off-list, twice, above-bound, below-1, unreadable and out-of-order each failed; undeclared, declared, definition-or-comment, quote-in-string and block-comment cases each read right"
[ "${1:-}" = "--selftest" ] && exit 0

echo
fails=0
count=0
undeclared=0
# every program that declares (or is named SD_RT_*_tests) and every program that prints the totals, anywhere under
# the regression tests (apparatus and test-card included) and the diagnostics; the isp_* libraries and the driver's
# own files are not programs
while IFS= read -r f; do
    [ -n "$f" ] || continue
    kind=$(prints_totals "$f")
    case "$(basename "$f")" in
        SD_RT_*_tests.spin2) is_suite=1 ;;
        *) is_suite=0 ;;
    esac
    if [ "$kind" = undeclared ]; then
        echo "UNDECLARED $f"
        undeclared=$((undeclared + 1))
    elif [ "$kind" = declared ] || [ "$is_suite" -eq 1 ]; then
        case "$f" in
            "$SUITE_DIR"/apparatus/*)
                # a probe's build arms hand the runtime declarations that break one rule each, on purpose, and
                # tools/run_apparatus.sh judges the refusals against the arm's own .expect: a disagreement
                # here is printed as a NOTE and does not fail the run
                check_suite "$f" | sed 's/^FAIL /NOTE /' ;;
            *)
                count=$((count + 1))
                check_suite "$f" || fails=$((fails + 1)) ;;
        esac
    fi
done <<EOF
$(find "$SUITE_DIR" "$DIAG_DIR" -name '*.spin2' ! -name 'isp_*' ! -name 'micro_sd_fat32_fs*' | sort)
EOF

echo
echo "UNDECLARED: $undeclared program(s) print the totals line and never call declareSuite()"
if [ "$count" -eq 0 ]; then
    echo "VERDICT: NOT MEASURED — no program that declares a suite found in $SUITE_DIR or $DIAG_DIR"
    exit 1
fi
if [ "$fails" -eq 0 ]; then
    echo "VERDICT: every one of $count declaring programs declares only numbers on its own card-dependent list, each once."
    exit 0
fi
echo "VERDICT: $fails of $count declaring programs declare a number the runtime refuses. Renumber the declareListedChecks() calls to the list."
exit 1
