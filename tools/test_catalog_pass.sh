#!/bin/bash
#
# test_catalog_pass.sh -- the catalog runner's policy, proved with stubs and no hardware.
#
# Usage:  tools/test_catalog_pass.sh
#
# It builds a scratch project (a copy of the runner, its libraries, the roster and the expectation table in a
# directory named tools/, a git repository holding placeholder sources, a stub run_test.sh, a stub compile_one.sh
# and stub pnut-ts / pnut-term-ts on PATH), then drives catalog_pass.sh through the cases below. The stub
# run_test.sh pops the next scripted outcome (an exit code and a transcript from test_catalog_generate.py's fixtures)
# for the program it is asked to run, and logs every call, so each case can assert what ran, in what order, and what
# did not run.
#
# Cases: dry runs (violet, a counterfeit, a never-format PSN, a cannot-run card) run nothing; a PSN mismatch aborts
# before the format; a never-format card, seated, is refused before the format; the happy path; a red suite triggers a
# reformat and the run continues; run_test.sh exit 1 and 2 stop the visit; a counterfeit adds the capacity check, its
# CRC failures are premise-invalid, and step 7 follows a reformat; a hang with an answering card reformats and goes
# on; a hang with a silent card skips the rest; a silent card at step 1 stops there; a moved md5, a wrong pnut-ts and
# a dirty tree refuse the visit; the md5 table is written by the runner's own mode; --census-only runs the identity
# confirmation and the census and nothing else, refuses a mismatch first, and follows a census hang with no reformat.
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
W="$(mktemp -d "${TMPDIR:-/tmp}/catalog_pass_test.XXXXXX")"
trap 'rm -rf "$W"' EXIT

LT_SHOW_BYTES=600
. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }

# --- the scratch project ---------------------------------------------------------------------
P="$W/proj"
T="$P/tools"
STUB="$W/stub"
mkdir -p "$T" "$P/.claude" "$P/DOCs/cards" "$W/bin" "$STUB/q" "$STUB/default" "$STUB/fixtures"
for f in catalog_pass.sh catalog_generate.py catalog_expect.json lib_verdict.sh lib_scope.sh run_regression.sh sheet_md5_table.sh; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "cannot copy $f"; exit 1; }
done
cp "$REAL_ROOT/DOCs/cards/CARD-STATE.md" "$REAL_ROOT/DOCs/cards/CARD-STATE-NOTES.md" "$P/DOCs/cards/"
cp "$REAL_ROOT/tools/lib_baton.sh" "$T/lib_baton.sh" || { echo "cannot copy lib_baton.sh"; exit 1; }
cp "$REAL_ROOT/tools/run_test.sh" "$T/run_test_real.sh" || { echo "cannot copy run_test.sh"; exit 1; }   # the real one, for the build-pin cases
chmod +x "$T/catalog_pass.sh" "$T/sheet_md5_table.sh" "$T/run_test_real.sh"
cp "$REAL_ROOT/.claude/baton-flip.conf" "$P/.claude/baton-flip.conf"   # the one scope declaration, never a copy of its value
printf '*.bin\nlogs/\n' > "$P/.gitignore"
for k in src/UTILS/SD_card_identify src/UTILS/SD_format_card src/regression-tests/SD_RT_crc_validation_tests \
         src/regression-tests/SD_RT_register_tests src/regression-tests/SD_RT_multiblock_tests \
         src/regression-tests/SD_RT_raw_sector_tests src/regression-tests/SD_RT_mount_tests \
         src/regression-tests/SD_RT_error_injection_tests diagnostic-tests/SD_card_census diagnostic-tests/SD_hs_load_arm \
         diagnostic-tests/SD_capacity_check; do
    mkdir -p "$P/$(dirname "$k")"
    echo "' placeholder for $k" > "$P/$k.spin2"
done

# No compile_one.sh is made: the runner must not call it (it needs bash 4). A call would fail the build and every case.

# stub run_test.sh: the binary's content names the program and its defines, so an md5 is stable and per-program.
#   --build-only   writes the binary, prints "BUILD-ONLY: <path> md5=<hex>", exits 0 (not counted as a run)
#   --expect-md5   compares the binary it builds with the hash, and exits 2 with a REFUSED line, before the "download",
#                  when they differ; STUB_DRIFT=<program> makes that program's build differ from the build-only one
# Otherwise it pops the scripted outcome for the program it is asked to run.
cat > "$T/run_test.sh" <<'EOF'
#!/bin/bash
SD="$(cd "$(dirname "$0")" && pwd)"
src="$1"; shift
base="$(basename "$src" .spin2)"
defs=""; bo=0; want=""
while [ $# -gt 0 ]; do
    case "$1" in -t) shift 2 ;; -D) defs="$defs $2"; shift 2 ;; --build-only) bo=1; shift ;; --expect-md5) want="$2"; shift 2 ;; *) shift ;; esac
done
drift=""
[ "$bo" -eq 1 ] || { [ "${STUB_DRIFT:-}" != "$base" ] || drift=" drifted"; }
printf 'BIN %s%s%s\n' "$base" "$defs" "$drift" > "${src%.spin2}.bin"
have="$(md5sum "${src%.spin2}.bin" | cut -c1-32)"
if [ "$bo" -eq 1 ]; then
    echo "BUILD-ONLY: ${src%.spin2}.bin md5=$have"
    exit 0
fi
n=$(cat "$STUB/count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB/count"
echo "$base$defs" >> "$STUB/calls.txt"
echo "$base$defs --expect-md5 ${want:-NONE}" >> "$STUB/args.txt"
if [ -n "$want" ] && [ "$want" != "$have" ]; then
    printf '\033[0;31m=== REFUSED: built binary md5 %s is not the expected %s -- nothing was downloaded ===\033[0m\n' "$have" "$want"
    exit 2
fi
q="$STUB/q/$base"
if [ -s "$q" ]; then
    line="$(head -1 "$q")"; tail -n +2 "$q" > "$q.t"; mv "$q.t" "$q"
else
    line="$(cat "$STUB/default/$base")"
fi
set -- $line
code="$1"; logname="$2"
mkdir -p "$SD/logs"
if [ "$logname" != none ]; then
    cp "$STUB/fixtures/$logname" "$SD/logs/${base}_stub$n.log"
    printf '\033[0;36mLog file: %s\033[0m\n' "$SD/logs/${base}_stub$n.log"
fi
exit "$code"
EOF
chmod +x "$T/run_test.sh"

# stub pnut-ts: --version, or a compile whose last argument is the .spin2: writes the .bin beside it, named by the program
cat > "$W/bin/pnut-ts" <<'EOF'
#!/bin/sh
[ "$1" = "--version" ] && { echo "${PNUT_STUB_VERSION:-PNut-TS: v1.55.12}"; exit 0; }
for last; do :; done
case "$last" in *.spin2) printf 'STUBBIN %s\n' "$(basename "$last" .spin2)" > "${last%.spin2}.bin" ;; esac
exit 0
EOF
# stub pnut-term-ts: --version, or a download that is only logged
cat > "$W/bin/pnut-term-ts" <<'EOF'
#!/bin/sh
[ "$1" = "--version" ] && { echo "${PNUT_STUB_VERSION:-PNut-TS: v1.55.12}"; exit 0; }
echo "term $*" >> "$STUB/term_calls.txt"
exit 0
EOF
chmod +x "$W/bin/pnut-ts" "$W/bin/pnut-term-ts"
export PATH="$W/bin:$PATH"
export STUB

python3 -I "$REAL_ROOT/tools/test_catalog_generate.py" emit-fixtures "$STUB/fixtures" || { echo "cannot emit fixtures"; exit 1; }

git -C "$P" init -q . && git -C "$P" add -A >/dev/null 2>&1 && \
    git -C "$P" -c user.name=t -c user.email=t@t commit -q -m scratch >/dev/null 2>&1 || { echo "git setup failed"; exit 1; }

# the expected-md5 table, from the runner's own mode (this is the mode the container uses)
TABLE_OUT="$("$T/catalog_pass.sh" --write-md5-table 2>&1)"; TABLE_RC=$?
expect_eq "--write-md5-table exits 0" "$TABLE_RC" 0
expect_has "--write-md5-table names the source and pnut-ts" "$TABLE_OUT" "pnut-ts v1.55.12"
expect_has "table header carries the FULL source sha" "$(head -1 "$T/catalog_md5_expected.md")" "source-sha=$(git -C "$P" log --format=%H -1) "
expect_eq "the full sha is 40 hex digits" "$(head -1 "$T/catalog_md5_expected.md" | sed -n 's/^<!-- catalog-md5-table source-sha=\([0-9a-f]*\) .*/\1/p' | tr -d '\n' | wc -c | tr -d ' ')" 40
expect_eq "table holds the 11 binaries" "$(grep -c '^| `\.\./' "$T/catalog_md5_expected.md")" 11
expect_has "the census is in the table under its define" "$(cat "$T/catalog_md5_expected.md")" "SD_card_census.bin"
expect_eq "census md5 is the -D CENSUS_ONESHOT -D SD_DBG_HSPEED build" \
    "$(grep 'SD_card_census.bin' "$T/catalog_md5_expected.md" | sed 's/.*| `\([0-9a-f]*\)` |$/\1/')" \
    "$(printf 'BIN SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED\n' | md5sum | cut -c1-32)"
expect_eq "--list-binaries lists 11" "$("$T/catalog_pass.sh" --list-binaries | wc -l | tr -d ' ')" 11

# --- scenario plumbing ------------------------------------------------------------------------
reset() {
    rm -rf "$STUB/q" "$STUB/default" "$STUB/calls.txt" "$STUB/args.txt" "$STUB/term_calls.txt" "$STUB/count" "$T/logs" "$P/tools/logs"
    unset STUB_DRIFT
    mkdir -p "$STUB/q" "$STUB/default"
    # a healthy card: violet by default
    printf '0 ident_violet.log\n' > "$STUB/default/SD_card_identify"
    printf '0 format_ok.log\n' > "$STUB/default/SD_format_card"
    for s in crc_validation register multiblock raw_sector mount error_injection; do
        printf '0 suite_pass.log\n' > "$STUB/default/SD_RT_${s}_tests"
    done
    printf '0 census_yes.log\n' > "$STUB/default/SD_card_census"
    printf '0 load_ok.log\n' > "$STUB/default/SD_hs_load_arm"
    printf '0 cap_ok.log\n' > "$STUB/default/SD_capacity_check"
}
queue() { echo "$2" >> "$STUB/q/$1"; }       # queue <program base> "<exit> <log>"
calls() { [ -f "$STUB/calls.txt" ] && tr '\n' ' ' < "$STUB/calls.txt" || echo ""; }
run() {   # run <args...>: sets OUTTXT and RC
    OUTTXT="$("$T/catalog_pass.sh" "$@" 2>&1)"; RC=$?
}
canary() { cat "$T/logs/catalog/$1/CANARY" 2>/dev/null; }

# --- dry runs run nothing ---------------------------------------------------------------------
reset
run --dry-run '$00000F14'
expect_eq "dry run violet exits 0" "$RC" 0
expect_has "dry run names violet" "$OUTTXT" "Gigastone \"Camera Plus\" 64GB SDXC"
expect_has "dry run lists the census with its define" "$OUTTXT" "-D CENSUS_ONESHOT"
expect_has "dry run lists the census with the trace define" "$OUTTXT" "-D SD_DBG_HSPEED"
expect_has "dry run says every step passes --expect-md5" "$OUTTXT" "--expect-md5"
for spelling in '$0000_0F14' 0x00000F14 0xf14 0X0000_0f14 f14 '$f14'; do
    run --dry-run "$spelling"
    expect_eq "PSN spelling $spelling is accepted" "$RC" 0
    expect_has "PSN spelling $spelling names the violet card" "$OUTTXT" "Gigastone \"Camera Plus\" 64GB SDXC"
done
expect_has "dry run takes the mount timeout from the roster" "$OUTTXT" "SD_RT_mount_tests.spin2 -t 600"
expect_has "dry run skips the capacity check for a genuine card" "$OUTTXT" "6b  SKIPPED: not a counterfeit"
expect_has "dry run says nothing was executed" "$OUTTXT" "DRY RUN: nothing was executed"
expect_eq "dry run calls nothing" "$(calls)" ""
run --dry-run 000001F4
expect_eq "dry run counterfeit exits 0" "$RC" 0
expect_has "counterfeit (SD_SPEC 1): step 5 is planned, the driver asks it" "$OUTTXT" "5   high-speed load arm"
expect_lacks "counterfeit (SD_SPEC 1): step 5 is not skipped as no-CMD6" "$OUTTXT" "SD 1.0x"
expect_has "counterfeit: August never asked it, no baseline" "$OUTTXT" "August never asked this card"
expect_has "counterfeit: the flag is no_cmd6=0" "$OUTTXT" "no_cmd6=0"
expect_has "counterfeit: capacity check added" "$OUTTXT" "6b  capacity check"
expect_has "counterfeit: dummy-CRC rule printed" "$OUTTXT" "dummy-CRC"
expect_has "counterfeit: flag sources printed" "$OUTTXT" "COUNTERFEIT-CARDS.md Known examples"
run --dry-run 00000E2F
expect_eq "never-format PSN is refused in a dry run" "$RC" 20
expect_has "never-format refusal says so" "$OUTTXT" "never-format"
run --dry-run 0000058F
expect_eq "a card that cannot run is refused" "$RC" 20
run --dry-run 12345678
expect_eq "an unlisted PSN is refused" "$RC" 20
run --dry-run 'xyz'
expect_eq "a malformed PSN is a usage error" "$RC" 64
run --dry-run 5BFECCD8
expect_has "the conditional card plans step 1 only" "$OUTTXT" "conditional card; step 1 only"
expect_eq "no dry run called the stub" "$(calls)" ""

# --- refusals before anything writes ----------------------------------------------------------
reset
run '$00000E2F'
expect_eq "never-format PSN refused for a real run" "$RC" 20
expect_eq "never-format PSN: nothing ran" "$(calls)" ""
expect_eq "never-format PSN: no folder was made" "$([ -d "$T/logs/catalog/00000E2F" ] && echo yes || echo no)" no

reset
queue SD_card_identify "0 ident_other.log"      # the card seated is 000001C7, the argument says 00000F14
run '$00000F14'
expect_eq "PSN mismatch exits 20" "$RC" 20
expect_eq "PSN mismatch: only the cold identify ran" "$(calls)" "SD_card_identify "
expect_has "PSN mismatch is a CANARY" "$(canary 00000F14)" "PSN-MISMATCH"

reset
queue SD_card_identify "0 ident_never.log"      # the seated card is the never-format $00000E2F
run '$00000F14'
expect_eq "a seated never-format card exits 20" "$RC" 20
expect_eq "a seated never-format card: nothing but the identify ran" "$(calls)" "SD_card_identify "

reset
queue SD_card_identify "0 ident_none.log"
run '$00000F14'
expect_eq "no answer at step 1 exits 10" "$RC" 10
expect_eq "no answer at step 1: nothing else ran" "$(calls)" "SD_card_identify "
expect_has "no answer at step 1 is recorded" "$(canary 00000F14)" "did not answer the cold identify"

reset
mv "$T/catalog_md5_expected.md" "$W/table.keep"
run '$00000F14'
expect_eq "no md5 table refuses" "$RC" 20
expect_eq "no md5 table: nothing ran" "$(calls)" ""
cp "$W/table.keep" "$T/catalog_md5_expected.md"

reset
sed 's/`[0-9a-f]\{32\}` |$/`00000000000000000000000000000000` |/' "$T/catalog_md5_expected.md" > "$W/table.bad"
run --md5-table "$W/table.bad" '$00000F14'
expect_eq "a moved md5 refuses" "$RC" 20
expect_has "the refusal names the binary" "$OUTTXT" "md5 differs"
expect_eq "a moved md5: nothing ran on the card" "$(calls)" ""

reset
PNUT_STUB_VERSION="PNut-TS: v1.55.11" run '$00000F14'
expect_eq "a wrong pnut-ts refuses" "$RC" 20
expect_has "the refusal names the pin" "$OUTTXT" "v1.55.12"
expect_eq "a wrong pnut-ts: nothing ran" "$(calls)" ""

reset
echo "' edited" >> "$P/src/UTILS/SD_card_identify.spin2"
run '$00000F14'
expect_eq "a dirty source tree refuses" "$RC" 20
expect_has "the refusal names uncommitted changes" "$OUTTXT" "uncommitted"
git -C "$P" checkout -q -- src/UTILS/SD_card_identify.spin2

# --- the happy path ---------------------------------------------------------------------------
reset
run '$00000F14'
expect_eq "happy path exits 0" "$RC" 0
expect_eq "happy path order" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_hs_load_arm SD_format_card SD_RT_error_injection_tests SD_card_identify "
D="$T/logs/catalog/00000F14"
expect_eq "happy path: census built with both defines" "$(grep -c '^SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED$' "$STUB/calls.txt")" 1
expect_eq "happy path: every step passed --expect-md5 with a hash" "$(grep -c -- '--expect-md5 [0-9a-f]\{32\}$' "$STUB/args.txt")" "$(grep -c . "$STUB/args.txt")"
expect_lacks "happy path: no step ran without an expected md5" "$(cat "$STUB/args.txt")" "NONE"
expect_has "happy path: the census step carries its hash" "$(grep '^SD_card_census' "$STUB/args.txt")" "--expect-md5 $(printf 'BIN SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED\n' | md5sum | cut -c1-32)"
expect_has "happy path: the run log ends with one CANARY count and one PREMISE-INVALID count" "$(tail -3 "$D/run.log")" "CANARY lines: 0; PREMISE-INVALID: 0"
expect_eq "happy path: no canary" "$(cat "$D/CANARY" | wc -l | tr -d ' ')" 0
expect_eq "happy path: steps.tsv has a row per step run (1,2,3a-e,4,5,6,7) and the skipped 6b" \
    "$(grep -c . "$D/steps.tsv")" 14
expect_has "steps.tsv records the census clock" "$(grep -P '^4\t' "$D/steps.tsv" 2>/dev/null || grep '^4	' "$D/steps.tsv")" "320000000"
expect_eq "every transcript was kept" "$(ls "$D"/*.log | wc -l | tr -d ' ')" 13
expect_has "build.txt records the source sha" "$(cat "$D/build.txt")" "source_sha="
expect_eq "md5.tsv has the 11 binaries" "$(grep -c . "$D/md5.tsv")" 12
# a reformat followed the load arm (always): the second format call is after SD_hs_load_arm
seq_str="$(tr '\n' ' ' < "$STUB/calls.txt")"
expect_lacks "happy path: no reformat after a green run except the one the load arm forces" "${seq_str%SD_hs_load_arm*}" "SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_format_card"

# --- --census-only: the identity confirmation, then the census and nothing else ----------------
reset
run --census-only '$00000F14'
expect_eq "census-only exits 0" "$RC" 0
expect_eq "census-only: the cold identify, then the census, and nothing else ran" "$(calls)" \
    "SD_card_identify SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED "
D="$T/logs/catalog/00000F14"
expect_has "census-only: the identity was confirmed before the census" "$(cat "$D/run.log")" "identity confirmed: \$00000F14"
expect_eq "census-only: the census passed --expect-md5 with a hash" "$(grep -c -- '^SD_card_census.*--expect-md5 [0-9a-f]\{32\}$' "$STUB/args.txt")" 1
expect_eq "census-only: steps.tsv has steps 1 and 4 run and every other step skipped" \
    "$(grep -c '	ran	' "$D/steps.tsv") $(grep -c '	skipped	.*census-only run' "$D/steps.tsv")" "2 10"
expect_has "census-only: build.txt records the mode" "$(cat "$D/build.txt")" "mode=census-only"
expect_has "census-only: the run says nothing was written" "$OUTTXT" "nothing was written to the card"
reset
queue SD_card_identify "0 ident_other.log"
run --census-only '$00000F14'
expect_eq "census-only: a PSN mismatch is refused before the census" "$RC" 20
expect_eq "census-only: a PSN mismatch runs only the identify" "$(calls)" "SD_card_identify "
reset
queue SD_card_census "3 suite_hang.log"
run --census-only '$00000F14'
expect_eq "census-only: a census hang does not stop with a wedge" "$RC" 0
expect_eq "census-only: a census hang is never followed by an identify or a reformat" "$(calls)" \
    "SD_card_identify SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED "
expect_has "census-only: the hang is a CANARY" "$(canary 00000F14)" "exit 3"
reset
run --dry-run --census-only '$00000F14'
expect_eq "census-only dry run exits 0" "$RC" 0
expect_has "census-only dry run plans the census" "$OUTTXT" "4   census"
expect_has "census-only dry run names what it does not run" "$OUTTXT" "NOT RUN: --census-only"
expect_lacks "census-only dry run plans no format" "$OUTTXT" "2   format"
expect_eq "census-only dry run calls nothing" "$(calls)" ""

# --- a red suite triggers a reformat and the run continues -------------------------------------
reset
queue SD_RT_register_tests "5 suite_fail.log"
run '$00000F14'
expect_eq "a red suite does not stop the visit" "$RC" 0
expect_eq "red suite: reformat before the next writing step, run goes on" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_format_card SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_hs_load_arm SD_format_card SD_RT_error_injection_tests SD_card_identify "
expect_has "red suite: a CANARY names the failed test" "$(canary 00000F14)" "step 3b: FAIL in test(s) #4"
queue SD_RT_error_injection_tests "4 suite_pass.log"
# exit 4 (terminal anomaly) is a canary too
reset
queue SD_RT_multiblock_tests "4 suite_pass.log"
run '$00000F14'
expect_eq "exit 4 goes on" "$RC" 0
expect_has "exit 4 is a CANARY" "$(canary 00000F14)" "exit 4"

# --- exit 1 and 2 stop the visit ---------------------------------------------------------------
reset
queue SD_RT_raw_sector_tests "1 none"
run '$00000F14'
expect_eq "exit 1 stops the visit with 30" "$RC" 30
expect_eq "exit 1: nothing ran after the failing step" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests "
expect_has "exit 1 is recorded" "$(canary 00000F14)" "INFRASTRUCTURE"
reset
queue SD_card_census "2 none"
run '$00000F14'
expect_eq "exit 2 stops the visit with 30" "$RC" 30
expect_lacks "exit 2: the load arm never ran" "$(calls)" "SD_hs_load_arm"
reset
queue SD_format_card "1 none"
run '$00000F14'
expect_eq "exit 1 in the format stops the visit" "$RC" 30
expect_eq "exit 1 in the format: no suite ran" "$(calls)" "SD_card_identify SD_format_card "

# --- a counterfeit -----------------------------------------------------------------------------
reset
printf '0 ident_lerdisk.log\n' > "$STUB/default/SD_card_identify"
printf '0 census_decline.log\n' > "$STUB/default/SD_card_census"
queue SD_RT_crc_validation_tests "5 suite_fail.log"
queue SD_RT_error_injection_tests "5 suite_fail.log"
run '$000001F4'
expect_eq "counterfeit exits 0" "$RC" 0
expect_eq "counterfeit: no load arm, capacity check and reformats in place" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_format_card SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_RT_error_injection_tests SD_format_card SD_capacity_check SD_format_card SD_card_identify "
D="$T/logs/catalog/000001F4"
expect_has "dummy-CRC: crc_validation failure is premise-invalid" "$(cat "$D/PREMISE-INVALID" 2>/dev/null)" "step 3a"
expect_lacks "dummy-CRC: and not a canary" "$(canary 000001F4)" "step 3a: FAIL"
expect_has "dummy-CRC: the CRC title in error_injection is premise-invalid" "$(cat "$D/PREMISE-INVALID")" "step 6"
expect_has "step 5 skipped because the census did not switch (not because of the SD_SPEC)" "$(grep '^5	' "$D/steps.tsv")" "did not switch and verify"
expect_lacks "no canary on the class of a card August never asked" "$(canary 000001F4)" "high-speed result"

# --- an SD_SPEC 1 counterfeit that switches and verifies gets its load arm ---------------------------------
reset
printf '0 ident_lerdisk.log\n' > "$STUB/default/SD_card_identify"
run '$000001F4'
expect_eq "counterfeit that switches exits 0" "$RC" 0
expect_has "counterfeit that switched: the load arm ran" "$(calls)" "SD_hs_load_arm"
expect_has "counterfeit that switched: capacity check too" "$(calls)" "SD_capacity_check"
expect_lacks "no canary on the class" "$(canary 000001F4)" "high-speed result"

# --- an SD_SPEC 0 card is never asked: step 5 skipped as no CMD6 ----------------------------------------
reset
printf '0 census_spec0.log\n' > "$STUB/default/SD_card_census"
run '$00000F14'
expect_eq "SD_SPEC 0 census exits 0" "$RC" 0
expect_lacks "SD_SPEC 0: no load arm" "$(calls)" "SD_hs_load_arm"
expect_has "SD_SPEC 0: skipped as SD 1.0x, no CMD6" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"

# --- a hang ------------------------------------------------------------------------------------
reset
queue SD_RT_mount_tests "3 suite_hang.log"
run '$00000F14'
expect_eq "a hang with an answering card goes on" "$RC" 0
expect_eq "hang: identify, reformat, then the rest" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests SD_card_identify SD_format_card SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_hs_load_arm SD_format_card SD_RT_error_injection_tests SD_card_identify "
expect_has "hang is a CANARY" "$(canary 00000F14)" "exit 3"

reset
queue SD_RT_mount_tests "3 suite_hang.log"
queue SD_card_identify "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"      # the cold identify answers; the identify after the hang does not
printf '5 ident_none.log\n' > "$STUB/default/SD_card_identify"
run '$00000F14'
expect_eq "a hang with a silent card exits 10" "$RC" 10
expect_eq "silent card: the remaining steps were skipped" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests SD_card_identify "
expect_has "the skip is recorded" "$(canary 00000F14)" "does not answer after the hang"

# --- a format that fails twice -------------------------------------------------------------------
reset
queue SD_format_card "0 format_fail.log"
queue SD_format_card "0 format_fail.log"
run '$00000F14'
expect_eq "two failed formats do not stop the visit" "$RC" 0
expect_lacks "two failed formats: no writing suite ran" "$(calls)" "SD_RT_"
expect_has "the census still ran (read-only)" "$(calls)" "SD_card_census"

# --- a conditional card -------------------------------------------------------------------------
reset
printf '0 ident_violet.log\n' > "$STUB/default/SD_card_identify"
sed 's/00000F14/5BFECCD8/g' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_max.log"
printf '0 ident_max.log\n' > "$STUB/default/SD_card_identify"
run '$5BFECCD8'
expect_eq "the conditional card exits 0 with step 1 only" "$RC" 0
expect_eq "conditional: cold identify only" "$(calls)" "SD_card_identify "

# --- an earlier folder is moved aside, never overwritten ---------------------------------------------
reset
run '$00000F14'
run '$00000F14'
expect_eq "the earlier seating was kept" "$(ls "$T/logs/catalog/_superseded" | grep -c '^00000F14-')" 1

# --- build pinning: the binary that is downloaded is the one the table names ----------------------------------------
reset
run '$00000F14'
D="$T/logs/catalog/00000F14"
expect_has "the pre-flight build is run_test.sh --build-only" "$(cat "$D/build-census.txt")" "BUILD-ONLY: "
expect_eq "no compile_one.sh was needed (bash 3.2 has no associative arrays)" "$([ -e "$T/compile_one.sh" ] && echo present || echo absent)" absent

reset
STUB_DRIFT=SD_RT_mount_tests run '$00000F14'
expect_eq "a step whose own build is not the table's stops the visit with 30" "$RC" 30
expect_has "the refusal is recorded as a binary md5 mismatch" "$(canary 00000F14)" "BINARY-MD5-MISMATCH"
expect_eq "the visit stopped at the refused step" "$(calls)" \
    "SD_card_identify SD_format_card SD_RT_crc_validation_tests SD_RT_register_tests SD_RT_multiblock_tests SD_RT_raw_sector_tests SD_RT_mount_tests "

# --- the real run_test.sh: --build-only and --expect-md5 -------------------------------------------------------------
reset
CSRC="$P/diagnostic-tests/SD_card_census.spin2"
WANT_MD5="$(printf 'STUBBIN SD_card_census\n' | md5sum | cut -c1-32)"
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --build-only -D CENSUS_ONESHOT 2>&1)"; RC=$?
expect_eq "run_test.sh --build-only exits 0" "$RC" 0
expect_has "run_test.sh --build-only prints the binary's path and md5" "$OUTTXT" "BUILD-ONLY: $P/diagnostic-tests/SD_card_census.bin md5=$WANT_MD5"
expect_lacks "run_test.sh --build-only downloads nothing" "$OUTTXT" "Running test"
expect_eq "run_test.sh --build-only never starts the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --expect-md5 00000000000000000000000000000000 2>&1)"; RC=$?
expect_eq "run_test.sh --expect-md5 mismatch exits 2 (the binary never reached the P2)" "$RC" 2
expect_has "the mismatch is a REFUSED line naming both hashes" "$OUTTXT" "REFUSED: built binary md5 $WANT_MD5 is not the expected 00000000000000000000000000000000"
expect_lacks "a refused binary is never downloaded: no run starts" "$OUTTXT" "Running test"
expect_eq "a refused binary: the terminal was never started" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --build-only --expect-md5 00000000000000000000000000000000 2>&1)"; RC=$?
expect_eq "--build-only with a wrong --expect-md5 exits 2" "$RC" 2
expect_lacks "--build-only with a wrong --expect-md5 prints no BUILD-ONLY line" "$OUTTXT" "BUILD-ONLY:"
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --expect-md5 "$(printf '%s' "$WANT_MD5" | tr a-f A-F)" 2>&1)"
expect_lacks "a matching hash (either case) is not refused" "$OUTTXT" "REFUSED"
expect_has "a matching hash goes on to the run" "$OUTTXT" "Running test"
expect_has "a matching hash reaches the terminal" "$(cat "$STUB/term_calls.txt" 2>/dev/null)" "--headless"
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --expect-md5 xyz 2>&1)"; RC=$?
expect_eq "a malformed --expect-md5 is a usage error" "$RC" 64

# --- checkers that fail are recorded, never silenced --------------------------------------------------------------
reset
cp "$T/catalog_generate.py" "$W/catalog_generate.real"
cat > "$T/catalog_generate.py" <<'EOF'
import os, subprocess, sys
args = sys.argv[1:]
if args[:1] == ["check-step"] and args[args.index("--step") + 1] == "3b":
    sys.stderr.write("boom: injected failure\n")
    sys.exit(2)
if args[:1] == ["facts"] and args[args.index("--step") + 1] == "3c":
    sys.exit(0)
sys.exit(subprocess.call([sys.executable, "-I", os.environ["REAL_GEN"]] + args))
EOF
REAL_GEN="$REAL_ROOT/tools/catalog_generate.py" run '$00000F14'
cp "$W/catalog_generate.real" "$T/catalog_generate.py"
expect_eq "a failing checker does not stop the visit" "$RC" 0
expect_has "a check-step that exits non-zero is a CANARY with its stderr" "$(canary 00000F14)" "checker failed on step 3b: exit 2: boom: injected failure"
expect_has "a facts call that prints nothing is a CANARY" "$(canary 00000F14)" "checker failed on step 3c: no output"

# --- an identify after a hang that is the harness failing is infrastructure, not "no answer" ------------------------------
for code in 1 2 64; do
    reset
    queue SD_RT_mount_tests "3 suite_hang.log"
    queue SD_card_identify "0 ident_violet.log"
    queue SD_card_identify "$code none"
    run '$00000F14'
    expect_eq "exit $code in the identify after a hang stops the visit with 30" "$RC" 30
    expect_has "exit $code in the identify after a hang is infrastructure" "$(canary 00000F14)" "INFRASTRUCTURE"
    expect_lacks "exit $code in the identify after a hang is not a silent card" "$(canary 00000F14)" "does not answer after the hang"
done
reset
queue SD_RT_raw_sector_tests "64 none"
run '$00000F14'
expect_eq "run_test.sh exit 64 stops the visit with 30" "$RC" 30
expect_has "run_test.sh exit 64 is infrastructure" "$(canary 00000F14)" "INFRASTRUCTURE"

# --- a load arm that cannot re-establish what the census verified ----------------------------------------------------------
reset
queue SD_hs_load_arm "0 load_skipped.log"
run '$00000F14'
expect_eq "a skipped load arm does not stop the visit" "$RC" 0
expect_has "a skipped load arm behind a verified census is a CANARY" "$(canary 00000F14)" "load arm could not re-establish high speed"

# --- dummy-CRC cards: only a CRC-titled failure is premise-invalid -------------------------------------------------------------
reset
printf '0 ident_lerdisk.log\n' > "$STUB/default/SD_card_identify"
printf '0 census_decline.log\n' > "$STUB/default/SD_card_census"
queue SD_RT_crc_validation_tests "5 suite_fail_other.log"
run '$000001F4'
expect_has "a non-CRC failure in the CRC suite of a dummy-CRC card is a CANARY" "$(canary 000001F4)" "step 3a: FAIL in test(s) #9"
expect_eq "a non-CRC failure there is not premise-invalid" "$(cat "$T/logs/catalog/000001F4/PREMISE-INVALID" 2>/dev/null | grep -c 'step 3a')" 0

echo "test_catalog_pass: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
