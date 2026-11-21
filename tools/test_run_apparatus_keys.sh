#!/bin/bash
#
# test_run_apparatus_keys.sh -- run_apparatus.sh's .expect key check (THE KEYS EACH .expect STATES in
# its header) refuses each malformed line it exists to refuse, and passes a well-formed apparatus.
#
# Usage:  bash tools/test_run_apparatus_keys.sh
#
# It never touches the real tree. It builds a scratch project in a temp directory: a copy of
# run_apparatus.sh and lib_verdict.sh in tools/, every apparatus program and .expect, and the
# framework sources the build check reads (src/regression-tests/*.spin2, src/isp_stack_check.spin2,
# src/micro_sd_fat32_fs.spin2). Each case rewrites one copied .expect, runs the copied
# run_apparatus.sh --list (which runs every static check and touches no hardware), and puts the
# copy back from the real file.
#
# Cases:
#   baseline    the copied apparatus as it stands passes: exit 0, no EXPECT line
#   unknown     a misspelled key (failed_test=) is refused: exit 1, "unknown key [failed_test]"
#   empty       a required key with no value (totals=) is refused: "totals= is stated with no value"
#   empty host  host_expect= with only a space is refused the same way
#   empty tab   totals= with only a tab is refused the same way: a tab is no value, as a space is
#   empty vt    totals= with only a vertical tab is refused the same way
#   empty cr    totals= with only a carriage return before the line's own is refused the same way
#   twice       a key stated twice (hang=) is refused: "hang= is stated twice"
#   needles     lines= of only '|' and spaces is refused: "lines= is stated with nothing to find"
#   needles tab lines= of only '|' and tabs is refused the same way
#   needles cr  lines= of only '|' and a carriage return inside the line is refused the same way
#   needles host  host_expect= of only '|' and a space, and host_clock= of only '|' and a vertical
#               tab, are refused the same way: every needle key is held to the rule, not only lines=
#   one blank needle  beside a real needle, a needle of only whitespace is refused, "<key>= holds a
#               needle of only whitespace": lines= with a vertical tab, host_expect= with a space,
#               host_clock= with a carriage return, and lines= with a form feed
#   no '='      a line with no '=' is refused: "is neither a '#' comment nor <key>=<value>"
#   blank       a line of spaces, a line of a tab, a line of a vertical tab and a line of a form feed
#               are blank, as an empty line is: exit 0
#   real needles  lines=, host_expect= and host_clock= of real needles, one with a space inside it
#               and one led by a space, are accepted: exit 0
#   may be empty  not_run= with no value, a may-be-empty key the target does not already state,
#               is accepted: exit 0
#   portability this test holds none of the constructs bash 3.2 lacks
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
W="$(mktemp -d "${TMPDIR:-/tmp}/run_apparatus_keys_test.XXXXXX")" || { echo "cannot make a temp directory"; exit 2; }
trap 'rm -rf "$W"' EXIT

. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }

SD=src/regression-tests
APP=$SD/apparatus
P="$W/p"
TARGET=RT_apparatus_cogs.control.expect                 # the .expect each case rewrites; it states lines= and not not_run=
TAB=$'\t'
VT=$'\v'                                                # [[:space:]] holds these three and [[:blank:]] does not
CR=$'\r'
FF=$'\f'

mkdir -p "$P/tools" "$P/$APP" || exit 2
cp "$REAL_ROOT/tools/run_apparatus.sh" "$REAL_ROOT/tools/lib_verdict.sh" "$P/tools/" || exit 2
cp "$REAL_ROOT/$SD"/*.spin2 "$P/$SD/" || exit 2
cp "$REAL_ROOT/$APP"/*.spin2 "$REAL_ROOT/$APP"/*.expect "$P/$APP/" || exit 2
cp "$REAL_ROOT/src/isp_stack_check.spin2" "$REAL_ROOT/src/micro_sd_fat32_fs.spin2" "$P/src/" || exit 2
[ -f "$P/$APP/$TARGET" ] || { echo "no $TARGET in the apparatus"; exit 2; }

# run_list: runs the copied run_apparatus.sh --list; sets OUT and RC
run_list() {
    OUT=$( cd "$P/tools" && bash ./run_apparatus.sh --list 2>&1 )
    RC=$?
}
# restore: the target back as the real tree holds it
restore() {
    cp "$REAL_ROOT/$APP/$TARGET" "$P/$APP/$TARGET"
}
# expect_line_out <name> <fragment>: an EXPECT line of the run names the target and holds the fragment
expect_line_out() {
    local line
    line=$(printf '%s\n' "$OUT" | grep -F "EXPECT   ${TARGET%.expect}: " | grep -F -- "$2" | head -1)
    if [ -n "$line" ]; then ok; else bad "$1: no EXPECT line for ${TARGET%.expect} holding [$2] in: $(printf '%s\n' "$OUT" | grep -v '^+ ' | head -c 1500)"; fi
}
# refused <name> <fragment>: the run fails, with that EXPECT line
refused() {
    run_list
    expect_eq "$1: exit" "$RC" "1"
    expect_line_out "$1" "$2"
    restore
}
# accepted <name>: the run passes, with no EXPECT line
accepted() {
    run_list
    expect_eq "$1: exit" "$RC" "0"
    expect_lacks "$1: no EXPECT line" "$OUT" "EXPECT   "
    restore
}

accepted "baseline"

printf 'failed_test=3\n' >> "$P/$APP/$TARGET"
refused "unknown" "unknown key [failed_test]"

sed 's/^totals=.*/totals=/' "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "empty" "totals= is stated with no value"

printf 'host_expect= \n' >> "$P/$APP/$TARGET"
refused "empty host" "host_expect= is stated with no value"

sed "s/^totals=.*/totals=$TAB/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "empty tab" "totals= is stated with no value"

sed "s/^totals=.*/totals=$VT/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "empty vt" "totals= is stated with no value"

sed "s/^totals=.*/totals=$CR$CR/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "empty cr" "totals= is stated with no value"

printf 'hang=none\n' >> "$P/$APP/$TARGET"
refused "twice" "hang= is stated twice"

sed 's/^lines=.*/lines=| | |/' "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "needles" "lines= is stated with nothing to find"

sed "s/^lines=.*/lines=$TAB|$TAB/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "needles tab" "lines= is stated with nothing to find"

sed "s/^lines=.*/lines=|$CR|/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "needles cr" "lines= is stated with nothing to find"

grep -qE '^host_(expect|clock)=' "$P/$APP/$TARGET" && bad "needles host: $TARGET already states host_expect= or host_clock=, so the cases below would read the first"
printf 'host_expect=| |\n' >> "$P/$APP/$TARGET"
refused "needles host_expect" "host_expect= is stated with nothing to find"

printf 'host_clock=|%s|\n' "$VT" >> "$P/$APP/$TARGET"
refused "needles host_clock" "host_clock= is stated with nothing to find"

sed "s/^lines=.*/lines=COG MAP|$VT/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "one blank needle lines vt" "lines= holds a needle of only whitespace"

printf 'host_expect=a real needle| \n' >> "$P/$APP/$TARGET"
refused "one blank needle host_expect space" "host_expect= holds a needle of only whitespace"

printf 'host_clock=a real needle|%s|another\n' "$CR" >> "$P/$APP/$TARGET"
refused "one blank needle host_clock cr" "host_clock= holds a needle of only whitespace"

sed "s/^lines=.*/lines=$FF|COG MAP/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
refused "one blank needle lines ff" "lines= holds a needle of only whitespace"

printf 'this line names no key\n' >> "$P/$APP/$TARGET"
refused "no '='" "is neither a '#' comment nor <key>=<value>"

printf '   \n\t\n%s\n%s\n\n' "$VT" "$FF" >> "$P/$APP/$TARGET"
accepted "blank"

sed "s/^lines=.*/lines=COG MAP| leading space|/" "$REAL_ROOT/$APP/$TARGET" > "$P/$APP/$TARGET"
printf 'host_expect=a real needle\nhost_clock=||clock reading\n' >> "$P/$APP/$TARGET"
accepted "real needles"

grep -q '^not_run=' "$P/$APP/$TARGET" && bad "may be empty: $TARGET already states not_run=, so the case would change nothing"
printf 'not_run=\n' >> "$P/$APP/$TARGET"
accepted "may be empty"

# portability: bash 3.2 lacks these; this test must hold none
BANNED='declare -'"A|mapfile|readarray|\\$\\{[A-Za-z_0-9]+(,,|\\^\\^|@L|@U)|<\\(|&>>|\\|&"
hits=$(grep -nE "$BANNED" "$HERE/test_run_apparatus_keys.sh" | grep -v 'BANNED=' | grep -v '^[0-9]*:#' || true)
if [ -z "$hits" ]; then ok; else bad "portability: test_run_apparatus_keys.sh holds a construct bash 3.2 lacks: $hits"; fi

echo "test_run_apparatus_keys: $PASS checks passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
