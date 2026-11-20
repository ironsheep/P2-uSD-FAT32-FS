#!/usr/bin/env bash
#
# check_doc_counts.sh — report where documented counts have drifted from reality.
#
# Counts of things in the repository (suites, tests, structural checks) get
# written into several documents and then quietly go stale. This script measures
# the real numbers and prints them beside the documented ones so bumping them is
# a 30-second job at release time instead of an audit.
#
# It never edits anything and never needs hardware. Run it from tools/.
#
# Convention this supports: documented counts carry a version stamp — "471 tests
# across 26 suites (as of v1.6.1)" — rather than a bare number or a vague floor.
# A stamped exact number is precise and obviously datable; a floor ("at least
# 465") is unfalsifiable and tells a reader nothing they can act on. When this
# script reports drift, update the number AND the stamp together.
#
# Sample transcripts in documents are a different case and are NOT checked here:
# they are captured artifacts, stamped with the card and date they came from, so
# their contents cannot go stale. Re-capture them when a utility's output format
# changes, not on a schedule.
#
# ⭐⭐ CONSISTENCY IS NOT TRUTH. Taking the test total FROM the suite README's Grand Total
# row and comparing every other copy against it would let a number that is uniformly wrong
# in all five places pass cleanly, which is precisely the failure mode a five-copy count
# has: suites can grow without their row moving, and such a check reports green on that
# same tree.
#
# Two checks close that, and both compare the document against something that is not
# another copy of the document:
#
#   * ROWS vs SUBTOTALS. The comment above the total's extraction claimed the grand total
#     was "verified against the sum of the per-suite rows in the same table". NO CODE DID
#     THAT. The rows sum to 658; the table says 635. A stated check that does not exist is
#     worse than an absent one, because it is read as coverage.
#   * ROWS vs SOURCE. `derive_test_counts.py` counts `startTest` call sites through each
#     suite's call graph. Exact where no startTest is reached inside a `repeat`, and
#     reported as a LOWER BOUND where one is -- the bound is printed rather than smoothed
#     away, because a bound presented as a total is how this whole class of drift starts.
#
# ⛔ NEITHER CHECK EDITS A NUMBER. The counts move ONCE, at release, from a fully green
# certification transcript. While any suite is red, its documented tests are unverified, and
# correcting the visible rows now would manufacture a NEW wrong total with more confidence
# behind it. These checks exist to make that release step mechanical, not to pre-empt it.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

drift=0

# ---- measure reality -------------------------------------------------------

SUITES_ON_DISK=$(ls src/regression-tests/SD_RT_*_tests.spin2 2>/dev/null | wc -l | tr -d ' ')

# Test total: the suite README's own grand-total row is the project's authority.
# Verify it against the sum of the per-suite rows in the same table.
README_TOTAL=$(grep -oE '\*\*Grand Total \([0-9]+ suites\)\*\* \| \*\*[0-9]+\*\*' \
    src/regression-tests/README.md 2>/dev/null | grep -oE '[0-9]+\*\*$' | tr -d '*')
README_SUITES=$(grep -oE '\*\*Grand Total \([0-9]+ suites\)\*\*' \
    src/regression-tests/README.md 2>/dev/null | grep -oE '[0-9]+')

# Structural checks the audit/fsck engine has. Each is a call site of auditRunTest() or of
# auditDamageTest() (a check whose failure is damage; it records through auditRunTest()), and
# each prints [PASS] or [FAIL] and counts toward "Structural checks: N pass". Match call sites
# only -- `auditRunTest(@"...")`, `auditDamageTest(@"...")` -- so the PRI definitions and the
# call inside auditDamageTest() are not counted. The guide shows what a CLEAN volume prints,
# so a site whose result argument is the literal `false` is not counted: it can only print
# [FAIL] (a refused volume, or the failing alternative of a check another site passes), so
# a clean volume never reaches it and it never adds to "N pass".
AUDIT_CHECKS=$(grep -E '(auditRunTest|auditDamageTest)\(@' src/UTILS/isp_fsck_utility.spin2 2>/dev/null \
    | grep -cvE ',[[:space:]]*false\)')

# Suites enumerated in the release workflow.
WORKFLOW_SUITES=$(grep -c 'regression-tests/SD_RT_' .github/workflows/release.yml 2>/dev/null)

report() {
    local label="$1" actual="$2" documented="$3" where="$4"
    if [[ "$actual" == "$documented" ]]; then
        printf "  ${GREEN}OK${NC}     %-26s %-6s %s\n" "$label" "$actual" "$where"
    else
        printf "  ${RED}DRIFT${NC}  %-26s actual %-6s documented %-6s %s\n" \
            "$label" "$actual" "$documented" "$where"
        drift=$((drift + 1))
    fi
}

echo ""
echo -e "${CYAN}Documented counts vs reality${NC}"
echo ""

report "suite count" "$SUITES_ON_DISK" "$README_SUITES" "src/regression-tests/README.md"
report "suites in release.yml" "$SUITES_ON_DISK" "$WORKFLOW_SUITES" ".github/workflows/release.yml"

# Every place the test total is repeated.
#
# SCAN SET includes .release/ -- those README variants are what release.yml copies
# into the shipped bundle, so they are the ones a user actually reads. Leaving them
# out of the scan lets them drift away from the tracked tree's counts.
#
# PATTERN allows intervening words ("471 automated tests"), because requiring
# "NNN tests" adjacency is what let that drift through a green run of this script.
DOC_SET=(README.md DOCs/*.md src/regression-tests/README.md
         .release/README.md .release/src/README.md .release/src/*/README.md)

while IFS=: read -r file line _; do
    [[ -z "$file" ]] && continue
    n=$(sed -n "${line}p" "$file" | grep -oE '[0-9]{3,}( [a-z]+)* tests?' | grep -oE '^[0-9]+' | head -1)
    [[ -z "$n" ]] && continue
    # HISTORICAL-RECORD EXEMPTION. A line marked <!-- doc-count: historical --> states
    # what a PAST release was certified at, not the current inventory. Forcing those to
    # the live number would make the record false -- v1.7.0 really was certified at 574
    # tests across 27 suites, and a later suite addition does not change that. The marker
    # is an HTML comment, so it is invisible in rendered Markdown.
    sed -n "${line}p" "$file" | grep -q 'doc-count: historical' && continue
    report "test total" "$README_TOTAL" "$n" "$file:$line"
done < <(grep -rnE '[0-9]{3,}( [a-z]+)* tests?' "${DOC_SET[@]}" 2>/dev/null)

# Every place the SUITE count is repeated in prose ("27 test suites", "27 test files").
while IFS=: read -r file line _; do
    [[ -z "$file" ]] && continue
    n=$(sed -n "${line}p" "$file" | grep -oE '[0-9]{1,3} test (suites|files)' | grep -oE '^[0-9]+' | head -1)
    [[ -z "$n" ]] && continue
    sed -n "${line}p" "$file" | grep -q 'doc-count: historical' && continue
    report "suite count" "$SUITES_ON_DISK" "$n" "$file:$line"
done < <(grep -rnE '[0-9]{1,3} test (suites|files)' "${DOC_SET[@]}" 2>/dev/null)

# ---- rows vs subtotals: the check the comment above claimed and did not perform -----
SUITE_README="src/regression-tests/README.md"
# NO `bc`: the bench runs these on macOS and the container has no bc either. awk sums it.
# ⛔ AND A DISCOVERY FAILURE IS NOT A ZERO. If the table shape changes under this pattern
# the sum would silently become 0 and report as drift against 635 -- a real-looking finding
# with no measurement behind it. The awk exits non-zero on an empty match instead, and the
# section says outright that it did not run.
ROW_STATS=$(grep -oE '^\| \*\*[^|]+\*\* \|[^|]*\| *[0-9]+ *\|$' "$SUITE_README" 2>/dev/null \
    | grep -vi 'Total' | grep -oE '[0-9]+ *\|$' | tr -d ' |' \
    | awk '{ s += $1; n++ } END { if (n == 0) exit 3; printf "%d %d", s, n }')
if [[ -z "$ROW_STATS" ]]; then
    ROW_SUM=""
    echo -e "  ${RED}NOT RUN${NC} table rows vs grand total -- no per-suite rows matched in $SUITE_README."
    echo    "         The table's shape changed under this pattern. This is NOT agreement."
    drift=$((drift + 1))
else
    ROW_SUM=${ROW_STATS% *}; ROW_N=${ROW_STATS#* }
    report "table rows vs grand total" "$ROW_SUM" "$README_TOTAL" \
           "$SUITE_README ($ROW_N per-suite rows summed)"
fi

# ---- rows vs source: derived from the suites themselves -----------------------------
echo ""
echo -e "${CYAN}Documented per-suite rows vs the count derived from source${NC}"
echo ""
DERIVED_OUT=$("$SCRIPT_DIR/derive_test_counts.py" 2>/dev/null)
if [[ -z "$DERIVED_OUT" ]]; then
    echo -e "  ${RED}derive_test_counts.py produced nothing -- the derivation did not run,${NC}"
    echo    "  which is NOT the same as agreeing. Treat this section as unchecked."
    drift=$((drift + 1))
else
    DERIVED_TOTAL=$(echo "$DERIVED_OUT" | awk -F'\t' '$1 == "TOTAL" { print $2 }')
    DERIVED_KIND=$(echo "$DERIVED_OUT" | awk -F'\t' '$1 == "TOTAL" { print $3 }')
    if [[ -z "$ROW_SUM" ]]; then
        printf "  ${YELLOW}SKIP${NC}   %-26s derived %-6s (no row sum to compare against)\n" \
               "rows vs source" "$DERIVED_TOTAL"
    elif [[ "$DERIVED_TOTAL" == "$ROW_SUM" ]]; then
        printf "  ${GREEN}OK${NC}     %-26s %-6s %s\n" "rows vs source" "$DERIVED_TOTAL" \
               "$SUITE_README (derived total, $DERIVED_KIND)"
    else
        printf "  ${RED}DRIFT${NC}  %-26s derived %-6s rows %-6s %s\n" \
               "rows vs source" "$DERIVED_TOTAL" "$ROW_SUM" "$SUITE_README ($DERIVED_KIND)"
        drift=$((drift + 1))
    fi
    if [[ "$DERIVED_KIND" == "bound" ]]; then
        echo    "         The derived figure is a LOWER BOUND: at least one suite reaches a"
        echo    "         startTest inside a repeat, so its contribution cannot be derived"
        echo    "         statically. A card tally may legitimately exceed it; it must never"
        echo    "         fall below it."
    fi
fi
echo ""

report "structural checks" "$AUDIT_CHECKS" \
    "$(grep -oE 'Structural checks: [0-9]+ pass' DOCs/SD-CARD-UTILITIES.md 2>/dev/null | grep -oE '[0-9]+' | head -1)" \
    "DOCs/SD-CARD-UTILITIES.md"

echo ""
if [[ $drift -eq 0 ]]; then
    echo -e "${GREEN}No drift — documented counts match reality.${NC}"
else
    echo -e "${YELLOW}${drift} drifted count(s). Update the number and its \"as of vX.Y.Z\" stamp together.${NC}"
fi
echo ""

# Counts are advisory, not a build gate: exit 0 either way so this can run in a
# release checklist without failing it.
exit 0
