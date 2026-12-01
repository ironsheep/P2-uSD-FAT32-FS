#!/bin/bash
#
# test_seal.sh -- the sealed binaries, proved with known answers and no hardware: lib_seal.sh's seal_open, seal_add,
# seal_close and seal_bench_check, run_test.sh --download-only's use of a seal, seal_build.sh's reading of a sheet,
# run_apparatus.sh --seal and --manifest, and run_regression.sh --manifest's check before the card.
#
# Usage:  tools/test_seal.sh
#
# It builds a scratch project (a git repository holding placeholder sources, the apparatus's .expect files and probe
# sources, and copies of the tools a seal uses, with a stub check_single_driver.sh that passes unless STUB_SD_FAIL is
# set), with stub pnut-ts and pnut-term-ts on PATH. The compiler writes a .bin named by its program and -D symbols and a
# listing with a CLKFREQ line, fails when STUB_FAIL is set, and appends a line to the file STUB_EDIT names when that is
# set (a source edited while a build runs). The terminal logs its call and writes a headless log of the shape the real
# one writes (a session header, a CLOCK line, END_SESSION and the terminal's end-marker line) into ./logs/, so the log
# run_test.sh keeps can be read for the BINARY and BUILD lines it adds.
#
# EVERY CASE IS A PAIR, SO EACH IS SHOWN ABLE TO FAIL. A refusal case is run on its fault and on a control that differs
# only by the fault's absence, and the two must give different answers: a check that refuses both, or accepts both,
# fails the pair. The cases:
#   seal_open      a tree with uncommitted source, or an untracked file in tools/, is refused; the committed tree opens
#                  a seal and writes its header with gate=single-driver; a tree whose single-driver check fails is
#                  refused and gets no header; a seal opened at another commit is refused, the same commit is accepted
#   seal_add       a build that fails is not sealed, one that builds is, with the clock and -D symbols of its build; a
#                  build the seal holds is "sealed already" and not built again, but one whose sealed binary is not its
#                  row's md5 is refused as a damaged seal; a -D X=Y form, and a source outside the seal scope, are
#                  refused; a source edited during the build is refused (the tree changed while sealing) and adds no row
#   seal_close     a tree changed since the seal was opened is refused, the unchanged tree is accepted
#   seal_bench_check  a good seal at its md5 is accepted; another md5, a dirty seal (dirty=1), a seal with no
#                  gate=single-driver, a tree with an uncommitted edit or an untracked file in the seal scope, a git
#                  status that fails (an unreadable index, a tools edit pending), and a seal whose seal scope has moved
#                  on (a later commit) are each refused
#   run_test.sh --download-only  a binary that is its row's md5, under the manifest's md5, reaches the terminal, and the
#                  log it keeps records BINARY (the row's md5 and source) and BUILD (the row's clock and -D set); a
#                  changed binary, another --expect-md5, another --manifest-md5, a binary with no row, a tree with an
#                  uncommitted edit, a dirty seal and a stale seal are each refused with exit 6, never reach the terminal, and leave a
#                  log with the REFUSED line; no --manifest-md5 is a usage error (64)
#   seal_build.sh  a sheet that names a runner with no sealed path is refused (exit 1), the same sheet without it is
#                  sealed (exit 0) and prints the manifest's preflight row and each run_test.sh step's download command
#                  with the manifest's md5; a span or fenced line naming a runner that is compound (&&), behind a cd or
#                  an assignment, or prose, is refused as NOT CONSUMED, and so is a line naming one that no span or
#                  fence of the reader consumes (a ``...`` span, a span across two lines, a ~~~ or four-backtick
#                  fence's line, an indented block, a bare table cell, <code>), each against the clean sheet; a pin
#                  row's pin is not read as a step, and a further runner span on it is; a catalog_pass.sh identity-pass
#                  line (--identity --position N) is sealed as the census alone and printed pinned with its position
#   a download never starts pnut-ts, not even for its version
#   a restore replay under --manifest  the suite times out owing one sector: the replay's card gate (a sealed
#                  download) runs before the plan is written, the vehicle is built from the written plan and writes
#                  the sector back, and the plan is left as the tree holds it, so the seal still passes its check
#   run_apparatus.sh --seal and --manifest  two arms sealed by the container's mode, then run from the seal: each a
#                  download of its row with its md5 and the manifest's, nothing compiled; another manifest md5 runs
#                  nothing (exit 2)
#   run_regression.sh --manifest  a seal holding every binary the run needs passes the check before the card (the run
#                  goes on to the card gate, which the stub terminal cannot answer: exit 20), a seal lacking one is
#                  refused (exit 1) with the missing binary named, no --manifest-md5 is refused (exit 1)
#
# Exit: 0 every check passed | 1 a check failed | 2 the scratch project could not be made
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
W="$(mktemp -d "${TMPDIR:-/tmp}/test_seal.XXXXXX")" || { echo "test_seal: no scratch directory"; exit 2; }
trap 'rm -rf "$W"' EXIT
. "$HERE/lib_test.sh" || { echo "test_seal: cannot source lib_test.sh"; exit 2; }

# --- the scratch project ---------------------------------------------------------------------
P="$W/proj"
T="$P/tools"
STUB="$W/stub"
mkdir -p "$T" "$P/.claude" "$P/src/UTILS" "$P/src/regression-tests/apparatus" "$P/diagnostic-tests" "$W/bin" "$STUB" || exit 2
for f in run_test.sh lib_verdict.sh lib_baton.sh lib_seal.sh lib_scope.sh run_regression.sh seal_build.sh run_apparatus.sh \
         catalog_pass.sh; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "test_seal: cannot copy $f"; exit 2; }
done
cp "$REAL_ROOT/.claude/baton-flip.conf" "$P/.claude/baton-flip.conf" || exit 2   # the one scope declaration
for k in src/UTILS/SD_card_identify src/UTILS/SD_FAT32_audit src/UTILS/SD_format_card \
         src/regression-tests/SD_RT_defrag_tests src/regression-tests/SD_RT_mount_tests diagnostic-tests/SD_card_census; do
    echo "' placeholder for $k" > "$P/$k.spin2"
done
# a program that holds the formatter's object, without being the formatter
printf "' placeholder\n    fmt : \"isp_format_utility\"\n" > "$P/src/UTILS/SD_format_probe.spin2"
# the apparatus: its .expect files and probe sources, and the framework sources its static checks read
cp "$REAL_ROOT"/src/regression-tests/apparatus/*.expect "$REAL_ROOT"/src/regression-tests/apparatus/*.spin2 \
    "$P/src/regression-tests/apparatus/" || { echo "test_seal: cannot copy the apparatus"; exit 2; }
cp "$REAL_ROOT"/src/regression-tests/isp_rt_*.spin2 "$REAL_ROOT/src/regression-tests/isp_bus_monitor.spin2" \
    "$P/src/regression-tests/" || { echo "test_seal: cannot copy the framework sources"; exit 2; }
cp "$REAL_ROOT/src/isp_stack_check.spin2" "$REAL_ROOT/src/micro_sd_fat32_fs.spin2" "$P/src/" || { echo "test_seal: cannot copy the driver"; exit 2; }
# the one suite an apparatus arm builds (its negative arms' symbols are read from it)
cp "$REAL_ROOT/src/regression-tests/SD_RT_mount_tests.spin2" "$P/src/regression-tests/" || { echo "test_seal: cannot copy the mount suite"; exit 2; }
# the restore replay: its scripts, the write-back vehicle, the empty plan the tree holds, and a whole identify of a
# card the gate permits (the catalog generator's fixture) with its CID as a RESTORE-CARD line carries it
for f in card_gate.py catalog_generate.py restore_replay.py; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "test_seal: cannot copy $f"; exit 2; }
done
mkdir -p "$P/diagnostic-tests/restore" "$W/fx"
echo "' placeholder for the write-back vehicle" > "$P/diagnostic-tests/SD_sector_restore.spin2"
python3 -I "$T/restore_replay.py" empty "$P/diagnostic-tests/restore/SD_sector_restore_plan.spin2" >/dev/null || { echo "test_seal: cannot write the empty plan"; exit 2; }
python3 -I "$REAL_ROOT/tools/test_catalog_generate.py" emit-fixtures "$W/fx" >/dev/null 2>&1 || { echo "test_seal: cannot emit the identify fixture"; exit 2; }
cp "$W/fx/ident_violet.log" "$STUB/ident.log" || exit 2
grep -a 'REG-CID:' "$STUB/ident.log" | head -1 | sed 's/.*REG-CID: *//' | tr -d ' $' > "$STUB/ident.cid"
echo "$P/diagnostic-tests/restore/SD_sector_restore_plan.spin2" > "$STUB/plan_path"
printf '*.bin\n*.lst\nlogs/\n.pnut-cache/\n__pycache__/\n' > "$P/.gitignore"   # the project's own generated-file rules
printf '#!/bin/sh\n[ -z "${STUB_SD_FAIL:-}" ] || { echo "stub: a target links two drivers"; exit 1; }\necho "single driver: ok (stub)"\n' > "$T/check_single_driver.sh"
cat > "$W/bin/pnut-ts" <<'EOF'
#!/bin/sh
[ "$1" = "--version" ] && { echo "version" >> "$STUB/pnut_versions.txt"; echo "PNut-TS: v1.55.12"; exit 0; }
echo "pnut-ts $*" >> "$STUB/pnut_calls.txt"
[ -z "${STUB_EDIT:-}" ] || echo "' edited during the build" >> "$STUB_EDIT"
[ -z "${STUB_FAIL:-}" ] || { echo "stub: compile failed"; exit 1; }
defs=""; prev=""
for a; do [ "$prev" = "-D" ] && defs="$defs $a"; prev="$a"; last="$a"; done
printf 'STUBBIN %s%s\n' "$(basename "$last" .spin2)" "$defs" > "${last%.spin2}.bin"
printf 'CLKFREQ: 320_000_000\n' > "${last%.spin2}.lst"
exit 0
EOF
cat > "$W/bin/pnut-term-ts" <<'EOF'
#!/bin/sh
echo "term $*" >> "$STUB/term_calls.txt"
n=$(cat "$STUB/term_n" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB/term_n"
mkdir -p logs
# STUB_TERM_SCRIPT=1: a card that answers. The identify prints a whole identify ($STUB/ident.log), the defrag suite
# prints one sector's RESTORE set and times out (exit 124) owing it, and the write-back vehicle records the plan it
# was built with ($STUB/plan_at_vehicle) and writes the sector back and reads it back equal.
if [ -n "${STUB_TERM_SCRIPT:-}" ]; then
    prog=""; prev=""
    for a; do [ "$prev" = "-r" ] && prog="$(basename "$a" .bin)"; prev="$a"; done
    case "$prog" in
        SD_card_identify)
            { cat "$STUB/ident.log"; echo "[2026-11-24T10:00:00.900] Cog0  STUBRUN $n"; } > "logs/headless_stub_$n.log"
            exit 0 ;;
        SD_RT_defrag_tests)
            {
                echo "=== Headless Mode Session Started at 2026-11-24T10:00:00.000 ==="
                echo "[2026-11-24T10:00:00.010] [SYSTEM] Download completed successfully"
                echo "[2026-11-24T10:00:00.100] Cog1  CLOCK: clkfreq=300000000"
                echo "[2026-11-24T10:00:00.200] Cog1  RESTORE-CARD cid=$(cat "$STUB/ident.cid")"
                for off in 0 64 128 192 256 320 384 448; do
                    echo "[2026-11-24T10:00:00.300] Cog1  RESTORE lba=2000 off=$off bytes=$(printf 'AB%.0s' $(seq 1 64))"
                done
                echo "[2026-11-24T10:02:00.000] [SYSTEM] Timeout expired"
            } > "logs/headless_stub_$n.log"
            exit 124 ;;
        SD_sector_restore)
            cp "$(cat "$STUB/plan_path")" "$STUB/plan_at_vehicle"
            {
                echo "=== Headless Mode Session Started at 2026-11-24T10:00:00.000 ==="
                echo "[2026-11-24T10:00:00.100] Cog0  CLOCK: 300000000"
                echo "[2026-11-24T10:00:00.200] Cog0  RESTORE-WRITE lba=2000 status=0"
                echo "[2026-11-24T10:00:00.300] Cog0  RESTORE-VERIFY lba=2000 MATCH"
                echo "[2026-11-24T10:00:00.400] Cog0  RESTORE-DONE planned=1 written=1 matched=1"
                echo "[2026-11-24T10:00:00.500] Cog0  stop() status 0"
                echo "[2026-11-24T10:00:00.600] Cog0  END_SESSION"
                echo '[2026-11-24T10:00:00.700] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown'
            } > "logs/headless_stub_$n.log"
            exit 0 ;;
    esac
fi
{
    echo "=== Headless Mode Session Started at 2026-11-24T10:00:00.000 ==="
    echo "[2026-11-24T10:00:00.010] [SYSTEM] Starting download: stub.bin to RAM"
    echo "[2026-11-24T10:00:00.100] Cog0  CLOCK: 300000000"
    echo "[2026-11-24T10:00:00.200] Cog0  END_SESSION"
    echo '[2026-11-24T10:00:00.300] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown'
} > "logs/headless_stub_$n.log"
exit 0
EOF
chmod +x "$W/bin/pnut-ts" "$W/bin/pnut-term-ts" "$T"/*.sh
export PATH="$W/bin:$PATH" STUB
gitc() { git -C "$P" -c user.email=selftest@example.invalid -c user.name=selftest "$@"; }
gitc init -q . && gitc add -A && gitc commit -q -m init || { echo "test_seal: cannot make the scratch repository"; exit 2; }

. "$T/lib_seal.sh" || { echo "test_seal: cannot source lib_seal.sh"; exit 2; }
compiles() { grep -c '^pnut-ts' "$STUB/pnut_calls.txt" 2>/dev/null || echo 0; }
termed() { [ -s "$STUB/term_calls.txt" ] && echo reached || echo never; }
mmd5() { _seal_md5 "$1"; }
logof() { printf '%s\n' "$1" | tr -d '\033' | sed -n 's/^.*Log file: //p' | sed 's/\[[0-9;]*m$//' | tail -1; }

# pair <name> <fault answer> <control answer>: the two must differ (each answer is already checked on its own)
pair() {
    if [ "$2" != "$3" ]; then ok; else bad "$1: the fault and its control both gave [$2] -- the check cannot tell them apart"; fi
}

# --- seal_open ---------------------------------------------------------------------------------
SEAL="$T/logs/seal/x"
echo "' edit" >> "$P/src/regression-tests/SD_RT_mount_tests.spin2"
seal_open "$SEAL" "$P"; R1=$?
expect_eq "seal_open refuses a tree with uncommitted source" "$R1" 1
expect_has "the refusal says why" "${SEAL_WHY:-}" "uncommitted"
expect_eq "a refused seal_open writes no manifest" "$([ -e "$SEAL/manifest.tsv" ] && echo written || echo none)" none
gitc checkout -q -- src/regression-tests/SD_RT_mount_tests.spin2
echo "# stray" > "$T/stray.sh"
seal_open "$SEAL" "$P"; R1=$?
rm -f "$T/stray.sh"
expect_eq "seal_open refuses a tree with an untracked file in tools/" "$R1" 1
expect_has "that refusal names the file" "${SEAL_WHY:-}" "tools/stray.sh"
STUB_SD_FAIL=1 seal_open "$SEAL" "$P"; R3=$?
expect_eq "seal_open refuses a tree whose single-driver check fails" "$R3" 1
expect_has "that refusal names the check" "${SEAL_WHY:-}" "check_single_driver.sh failed"
expect_eq "a tree that fails the single-driver check gets no header" "$([ -e "$SEAL/manifest.tsv" ] && echo written || echo none)" none
seal_open "$SEAL" "$P"; R2=$?
expect_eq "seal_open opens a seal on the committed tree" "$R2" 0
pair "seal_open: uncommitted source against committed" "$R1" "$R2"
pair "seal_open: a failing single-driver check against a passing one" "$R3" "$R2"
seal_scope_load "$P" 2>/dev/null   # the seal scope, from its one declaration (lib_scope.sh, which seal_open sourced)
expect_has "the header names the commit, the seal scope's commit, the compiler, dirty=0 and the gate" "$(head -1 "$SEAL/manifest.tsv")" \
    "# seal head=$(gitc rev-parse HEAD) scope=$(gitc log -1 --format=%H -- "${SEAL_PATHS[@]}") pnut=v1.55.12 dirty=0 gate=single-driver made="
cp "$SEAL/manifest.tsv" "$W/manifest.good"
sed "s/head=[0-9a-f]*/head=$(printf '%040d' 7)/" "$W/manifest.good" > "$SEAL/manifest.tsv"
seal_open "$SEAL" "$P"; R1=$?
cp "$W/manifest.good" "$SEAL/manifest.tsv"
seal_open "$SEAL" "$P"; R2=$?
expect_eq "seal_open refuses a seal opened at another commit" "$R1" 1
expect_eq "seal_open accepts a seal opened at this commit" "$R2" 0
pair "seal_open: another commit against this one" "$R1" "$R2"

# --- seal_add ----------------------------------------------------------------------------------
SRC="$P/src/regression-tests/SD_RT_mount_tests.spin2"
STUB_FAIL=1 seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D SD_TEST_CLK_300 >/dev/null; R1=$?
seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D SD_TEST_CLK_300 -D FOO >/dev/null; R2=$?
expect_eq "seal_add does not seal a build that fails" "$R1" 1
expect_eq "seal_add seals a build that builds" "$R2" 0
pair "seal_add: a failing build against a good one" "$R1" "$R2"
expect_eq "the failed build left no row" "$(_seal_rows "$SEAL/manifest.tsv" | grep -c . )" 1
ROW="$(_seal_rows "$SEAL/manifest.tsv")"
expect_has "the row holds the clock the clock symbol asked for and the build's -D symbols in order" "$ROW" \
    "	300000000	SD_TEST_CLK_300,FOO	src/regression-tests/SD_RT_mount_tests.spin2	-"
seal_find "$SEAL/manifest.tsv" src/regression-tests/SD_RT_mount_tests.spin2 "FOO,SD_TEST_CLK_300"; R1=$?
expect_eq "the row is found by its source and its -D set, in any order" "$R1" 0
expect_eq "the sealed binary is the row's md5" "$(_seal_md5 "$SEAL_BIN")" "$SEAL_MD5"
seal_find "$SEAL/manifest.tsv" src/regression-tests/SD_RT_mount_tests.spin2 "FOO"; R2=$?
expect_eq "another -D set is not that row" "$R2" 1
pair "seal_find: its -D set against another" "$R1" "$R2"
BEFORE="$(compiles)"
OUT="$(seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D FOO -D SD_TEST_CLK_300)"; R2=$?
expect_has "a build the seal holds is sealed already" "$OUT" "sealed already"
expect_eq "and is not built again" "$(compiles)" "$BEFORE"
seal_find "$SEAL/manifest.tsv" src/regression-tests/SD_RT_mount_tests.spin2 "FOO,SD_TEST_CLK_300"
cp "$SEAL_BIN" "$W/bin.keep"; echo damaged >> "$SEAL_BIN"
seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D FOO -D SD_TEST_CLK_300 >/dev/null; R1=$?
cp "$W/bin.keep" "$SEAL_BIN"
expect_eq "a sealed-already build whose binary is not its row's md5 is refused" "$R1" 1
expect_has "that refusal calls the seal damaged" "${SEAL_WHY:-}" "the seal is damaged"
pair "seal_add: a damaged sealed-already binary against an intact one" "$R1" "$R2"
seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D FOO=1 >/dev/null; R1=$?
expect_eq "a -D X=Y form is refused" "$R1" 1
expect_has "that refusal names the word" "${SEAL_WHY:-}" "FOO=1"
seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -DFOO >/dev/null; R1=$?
expect_eq "a joined -DFOO form is refused, never dropped" "$R1" 1
expect_has "that refusal names the word" "${SEAL_WHY:-}" "-DFOO"
mkdir -p "$P/outside"; echo "' placeholder" > "$P/outside/x.spin2"
seal_add "$SEAL" "$P" "$T/run_test.sh" "$P/outside/x.spin2" - >/dev/null; R1=$?
rm -rf "$P/outside"
expect_eq "a source outside the seal scope is refused" "$R1" 1
expect_has "that refusal says so" "${SEAL_WHY:-}" "outside the seal scope"
ROWS_BEFORE="$(_seal_rows "$SEAL/manifest.tsv" | grep -c .)"
STUB_EDIT="$P/src/UTILS/SD_card_identify.spin2" seal_add "$SEAL" "$P" "$T/run_test.sh" "$SRC" - -D BAR >/dev/null; R1=$?
WHY1="${SEAL_WHY:-}"
seal_close "$SEAL" "$P"; R3=$?
gitc checkout -q -- src/UTILS/SD_card_identify.spin2
seal_close "$SEAL" "$P"; R4=$?
expect_eq "a source edited during the build is not sealed" "$R1" 1
expect_has "that refusal says the tree changed while sealing" "$WHY1" "the tree changed while sealing"
expect_eq "and adds no row" "$(_seal_rows "$SEAL/manifest.tsv" | grep -c .)" "$ROWS_BEFORE"
expect_eq "seal_close refuses a tree changed since the seal was opened" "$R3" 1
expect_eq "seal_close accepts the tree the seal was opened on" "$R4" 0
pair "seal_close: a changed tree against the sealed one" "$R3" "$R4"

# --- seal_bench_check ----------------------------------------------------------------------------
M="$SEAL/manifest.tsv"
seal_bench_check "$M" "$P" "$(mmd5 "$M")"; R2=$?
expect_eq "seal_bench_check accepts the tree's own clean seal at its md5" "$R2" 0
seal_bench_check "$M" "$P" ffffffffffffffffffffffffffffffff; R1=$?
expect_eq "seal_bench_check refuses a manifest that is not the md5 the sheet gives" "$R1" 1
pair "seal_bench_check: another md5 against its own" "$R1" "$R2"
mkdir -p "$W/dirty" "$W/nogate"
sed 's/ dirty=0 / dirty=1 /' "$M" > "$W/dirty/manifest.tsv"
seal_bench_check "$W/dirty/manifest.tsv" "$P" "$(mmd5 "$W/dirty/manifest.tsv")"; R1=$?
expect_eq "seal_bench_check refuses a dirty seal" "$R1" 1
expect_has "the refusal names dirty=1" "${SEAL_WHY:-}" "dirty=1"
pair "seal_bench_check: dirty against clean" "$R1" "$R2"
sed 's/ gate=single-driver / gate=none /' "$M" > "$W/nogate/manifest.tsv"
seal_bench_check "$W/nogate/manifest.tsv" "$P" "$(mmd5 "$W/nogate/manifest.tsv")"; R1=$?
expect_eq "seal_bench_check refuses a seal with no single-driver gate" "$R1" 1
pair "seal_bench_check: no gate against the gate" "$R1" "$R2"
echo "' edit" >> "$P/src/regression-tests/SD_RT_mount_tests.spin2"
seal_bench_check "$M" "$P" "$(mmd5 "$M")"; R1=$?
gitc checkout -q -- src/regression-tests/SD_RT_mount_tests.spin2
expect_eq "seal_bench_check refuses a tree with an uncommitted edit in the seal scope" "$R1" 1
pair "seal_bench_check: an uncommitted edit against none" "$R1" "$R2"
echo "# stray" > "$T/stray.sh"
seal_bench_check "$M" "$P" "$(mmd5 "$M")"; R1=$?
rm -f "$T/stray.sh"
expect_eq "seal_bench_check refuses a tree with an untracked file in tools/" "$R1" 1
pair "seal_bench_check: an untracked tool against none" "$R1" "$R2"
cp "$P/.git/index" "$W/index.keep"; echo "not an index" > "$P/.git/index"
echo "# pending" >> "$T/lib_verdict.sh"
seal_bench_check "$M" "$P" "$(mmd5 "$M")"; R1=$?
WHY1="${SEAL_WHY:-}"
cp "$W/index.keep" "$P/.git/index"; gitc checkout -q -- tools/lib_verdict.sh
expect_eq "seal_bench_check refuses when git status fails (never read as clean)" "$R1" 1
expect_has "that refusal says git status failed" "$WHY1" "git status failed"
pair "seal_bench_check: a failing git status against a working one" "$R1" "$R2"

# --- run_test.sh --download-only ---------------------------------------------------------------------
seal_find "$M" src/regression-tests/SD_RT_mount_tests.spin2 "FOO,SD_TEST_CLK_300"
BIN="$SEAL_BIN"; MD5="$SEAL_MD5"; MM="$(mmd5 "$M")"
rm -f "$STUB/term_calls.txt" "$STUB/pnut_versions.txt"; BEFORE="$(compiles)"
OUT="$("$T/run_test.sh" --download-only "$BIN" --expect-md5 "$MD5" --manifest-md5 "$MM" -t 30 2>&1)"; OKRC=$?
T2="$(termed)"
expect_eq "a binary that is its row's md5 reaches the terminal" "$T2" reached
expect_eq "a download compiles nothing" "$(compiles)" "$BEFORE"
expect_eq "a download never starts pnut-ts, not even for its version (the bench check included)" \
    "$(grep -c . "$STUB/pnut_versions.txt" 2>/dev/null || echo 0)" 0
expect_has "the clock is the row's" "$OUT" "Clock:   300000000 Hz (the manifest row's"
KEPT="$(logof "$OUT")"
expect_has "the kept log records the binary by the row's md5 and source" "$(cat "$KEPT" 2>/dev/null)" \
    "[SYSTEM] run_test.sh BINARY md5=$MD5 file="
expect_has "the BINARY line names the row's source" "$(grep -a 'run_test.sh BINARY' "$KEPT" 2>/dev/null)" "src=src/regression-tests/SD_RT_mount_tests.spin2"
expect_has "the kept log records the row's build: its clock and -D set" "$(cat "$KEPT" 2>/dev/null)" \
    "[SYSTEM] run_test.sh BUILD clock_hz=300000000 defines=SD_TEST_CLK_300,FOO"
# the runner's own verdict is the last line of its log, its exit= is the code the script returned, and the line changes
# no verdict: the log read by the verdict functions with the line and without it gives that same code
expect_eq "the kept log ends with the runner's VERDICT line" "$(tail -1 "$KEPT" | grep -ao 'run_test.sh VERDICT .*')" "run_test.sh VERDICT pass exit=$OKRC"
grep -av 'run_test.sh VERDICT' "$KEPT" > "$W/kept_noverdict.log"
verdict_of() {   # verdict_of <log>: the exit code the verdict functions give the log, for a terminal that exited 0
    ( . "$T/lib_verdict.sh"; rv_scan_markers "$1"; rv_completion "$1"; rv_rt_exit 0; echo "$RV_EXIT" )
}
expect_eq "the VERDICT line changes no verdict: the log with it reads as the exit code returned" "$(verdict_of "$KEPT")" "$OKRC"
expect_eq "and the log without it reads the same" "$(verdict_of "$W/kept_noverdict.log")" "$OKRC"
# refused_case <title> <args...>: run_test.sh --download-only with those args must refuse with exit 6 before the
# terminal, and its log must hold the REFUSED line
refused_case() {
    local title="$1" out rc log
    shift
    rm -f "$STUB/term_calls.txt"
    out="$("$T/run_test.sh" --download-only "$@" 2>&1)"; rc=$?
    expect_eq "$title: refused with exit 6" "$rc" 6
    expect_eq "$title: never reaches the terminal" "$(termed)" never
    log="$(logof "$out")"
    expect_has "$title: its log holds the REFUSED line" "$(cat "$log" 2>/dev/null)" "[SYSTEM] run_test.sh REFUSED:"
    expect_has "$title: its log ends with the VERDICT line" "$(tail -1 "$log" 2>/dev/null)" "[SYSTEM] run_test.sh VERDICT refused exit=6"
    pair "--download-only: $title against the row's own" "$rc" "$OKRC"
    REFUSED_OUT="$out"
}
echo tampered >> "$BIN"
refused_case "a binary that is not its row's md5" "$BIN" --expect-md5 "$(_seal_md5 "$BIN")" --manifest-md5 "$MM"
expect_has "that refusal names the row's md5" "$REFUSED_OUT" "is not its manifest row's $MD5"
cp "$W/bin.keep" "$BIN"
refused_case "another --expect-md5" "$BIN" --expect-md5 00000000000000000000000000000000 --manifest-md5 "$MM"
refused_case "another --manifest-md5" "$BIN" --expect-md5 "$MD5" --manifest-md5 ffffffffffffffffffffffffffffffff
mkdir -p "$SEAL/0099"; cp "$BIN" "$SEAL/0099/"
refused_case "a binary with no row" "$SEAL/0099/$(basename "$BIN")" --expect-md5 "$MD5" --manifest-md5 "$MM"
rm -rf "$SEAL/0099"
echo "' edit" >> "$P/src/regression-tests/SD_RT_defrag_tests.spin2"
refused_case "a tree with an uncommitted source edit" "$BIN" --expect-md5 "$MD5" --manifest-md5 "$MM"
gitc checkout -q -- src/regression-tests/SD_RT_defrag_tests.spin2
cp "$M" "$W/manifest.keep"; sed 's/ dirty=0 / dirty=1 /' "$W/manifest.keep" > "$M"
refused_case "a dirty seal (dirty=1)" "$BIN" --expect-md5 "$MD5" --manifest-md5 "$(mmd5 "$M")"
cp "$W/manifest.keep" "$M"
"$T/run_test.sh" --download-only "$BIN" --expect-md5 "$MD5" >/dev/null 2>&1; R1=$?
expect_eq "--download-only with no --manifest-md5 is a usage error (64)" "$R1" 64
rm -rf "$SEAL"    # seal_build makes it again below

# --- seal_build.sh -------------------------------------------------------------------------------------
printf '# a sheet\n| A1 | identify | `./run_test.sh ../src/UTILS/SD_card_identify.spin2 -t 40` |\n| A2 | defrag | `./run_regression.sh --only defrag --log ../tools/logs/x.log` |\n' > "$W/sheet.md"
printf '| `logs/seal/x/manifest.tsv` | `0123456789abcdef0123456789abcdef` |\n' >> "$W/sheet.md"
cp "$W/sheet.md" "$W/sheet_bad.md"
printf '| A3 | sweep | `./run_spi_sweep.sh x` |\n' >> "$W/sheet_bad.md"
printf '# DONE -- an earlier visit\n| Z1 | old | `./run_spi_sweep.sh x` |\n' >> "$W/sheet.md"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_bad.md" --card 00000F14 --out "$W/seal_bad" 2>&1)"; R1=$?
OUT2="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet.md" --card 00000F14 --out "$SEAL" 2>&1)"; R2=$?
expect_eq "seal_build refuses a sheet that names a runner with no sealed path" "$R1" 1
expect_has "the refusal names the runner" "$OUT" "NOT SEALABLE: run_spi_sweep.sh"
expect_eq "seal_build seals the same sheet without it (a DONE block and a pin row are not read as steps)" "$R2" 0
pair "seal_build: an unsealed runner against none" "$R1" "$R2"
SMM="$(_seal_md5 "$SEAL/manifest.tsv")"
expect_has "seal_build prints the manifest's preflight row" "$OUT2" "| \`logs/seal/x/manifest.tsv\` | \`$SMM\` |"
seal_find "$SEAL/manifest.tsv" src/UTILS/SD_card_identify.spin2 ""
expect_has "seal_build prints each run_test.sh step's download command, with the manifest's md5" "$OUT2" \
    "./run_test.sh --download-only logs/seal/x/$SEAL_FILE --expect-md5 $SEAL_MD5 --manifest-md5 $SMM -t 40"
expect_has "seal_build prints the run_regression.sh line pinned to the manifest" "$OUT2" \
    "./run_regression.sh --only defrag --log ../tools/logs/x.log --manifest logs/seal/x/manifest.tsv --manifest-md5 $SMM"
expect_has "seal_build's header records the single-driver gate" "$(head -1 "$SEAL/manifest.tsv")" " gate=single-driver "
for k in src/UTILS/SD_FAT32_audit.spin2 src/regression-tests/SD_RT_defrag_tests.spin2; do
    seal_find "$SEAL/manifest.tsv" "$k" ""
    expect_eq "seal_build sealed what the run_regression.sh line downloads: $k" "$?" 0
done
seal_find "$SEAL/manifest.tsv" src/UTILS/SD_format_card.spin2 \
    "FORMAT_EXPECT_CID,FORMAT_PSN_0_0,FORMAT_PSN_1_0,FORMAT_PSN_2_0,FORMAT_PSN_3_0,FORMAT_PSN_4_0,FORMAT_PSN_5_F,FORMAT_PSN_6_1,FORMAT_PSN_7_4"
expect_eq "seal_build sealed the formatter's bench build for the --card" "$?" 0
# an identity-pass line names a holder position, not a PSN: it seals the census alone, and runs from that seal
printf '# an identity sheet\n| B1 | position 3 | `./catalog_pass.sh --identity --position 3` |\n' > "$W/sheet_id.md"
rm -rf "$W/seal_id"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_id.md" --card 00000F14 --out "$W/seal_id" 2>&1)"; R1=$?
expect_eq "seal_build seals an identity-pass line" "$R1" 0
expect_eq "seal_build: the identity-pass seal holds one row" "$(grep -vc '^#' "$W/seal_id/manifest.tsv" 2>/dev/null)" 1
seal_find "$W/seal_id/manifest.tsv" diagnostic-tests/SD_card_census.spin2 "CENSUS_ONESHOT,SD_DBG_HSPEED"
expect_eq "seal_build: that row is the census as the catalog pass builds it" "$?" 0
expect_has "seal_build prints the identity line pinned to its seal, its position kept" "$OUT" \
    "--manifest-md5 $(_seal_md5 "$W/seal_id/manifest.tsv") --identity --position 3"
expect_lacks "seal_build seals no formatter for an identity line (no PSN is read from the position)" "$(cat "$W/seal_id/manifest.tsv")" "SD_format_card"
# the identity summary is written at the desk from transcripts: its line runs nothing on the bench and is not sealed
printf '# a summary sheet\n| B2 | summary | `./catalog_pass.sh --identity-summary` |\n' > "$W/sheet_sum.md"
rm -rf "$W/seal_sum"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_sum.md" --card 00000F14 --out "$W/seal_sum" 2>&1)"; R1=$?
expect_eq "seal_build accepts an --identity-summary line" "$R1" 0
expect_has "seal_build says an --identity-summary line runs nothing on the bench" "$OUT" "runs nothing on the bench"
expect_eq "seal_build seals nothing for an --identity-summary line" "$(grep -vc '^#' "$W/seal_sum/manifest.tsv" 2>/dev/null || true)" 0
pair "seal_build: an --identity-summary line against an identity-pass line" \
    "$(grep -vc '^#' "$W/seal_sum/manifest.tsv" 2>/dev/null || true)" "$(grep -vc '^#' "$W/seal_id/manifest.tsv" 2>/dev/null)"
# --card is needed only by a sheet line that builds a formatter: a sheet of run_test.sh lines seals without one
printf '# a sheet with no formatter\n| C1 | identify | `./run_test.sh ../src/UTILS/SD_card_identify.spin2 -t 40` |\n' > "$W/sheet_nocard.md"
rm -rf "$W/seal_nocard"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_nocard.md" --out "$W/seal_nocard" 2>&1)"; R1=$?
expect_eq "seal_build seals a sheet that runs no formatter without --card" "$R1" 0
expect_eq "seal_build: that seal holds the one program" "$(grep -vc '^#' "$W/seal_nocard/manifest.tsv" 2>/dev/null)" 1
# a run_test.sh step on the formatter is refused with no card identity in its -D words, and sealed with them; a
# program that only holds isp_format_utility is not the formatter and is sealed as any program is
FMT_D="-D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0 -D FORMAT_PSN_1_0 -D FORMAT_PSN_2_0 -D FORMAT_PSN_3_0 -D FORMAT_PSN_4_0 -D FORMAT_PSN_5_F -D FORMAT_PSN_6_1 -D FORMAT_PSN_7_4"
fmt_case() {   # fmt_case <title> <source> <-D words> <expected rc>
    printf '# a formatter sheet\n| F1 | format | `./run_test.sh ../%s %s -t 40` |\n' "$2" "$3" > "$W/sheet_fmt.md"
    rm -rf "$W/seal_fmt"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_fmt.md" --out "$W/seal_fmt" 2>&1)"; FMT_RC=$?
    expect_eq "seal_build: $1: exit" "$FMT_RC" "$4"
}
fmt_case "the formatter with no card identity is refused" src/UTILS/SD_format_card.spin2 "" 1
expect_has "seal_build: and says the step carries no card identity" "$OUT" "carries no card identity"
fmt_case "a program that only holds isp_format_utility (its own card gate) is sealed without card identity" src/UTILS/SD_format_probe.spin2 "-D SD_PINS_EXTERNAL" 0
fmt_case "the formatter with only some of the identity is refused" src/UTILS/SD_format_card.spin2 "-D FORMAT_EXPECT_CID" 1
fmt_case "the formatter with its card identity is sealed" src/UTILS/SD_format_card.spin2 "$FMT_D" 0
# a run_regression.sh line that formats is refused when no --card names a formatter to seal (its own refusal)
printf '# a regression sheet\n| F2 | sweep | `./run_regression.sh --only defrag --include-format` |\n' > "$W/sheet_rrfmt.md"
rm -rf "$W/seal_rrfmt"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rrfmt.md" --out "$W/seal_rrfmt" 2>&1)"; R1=$?
expect_eq "seal_build refuses a formatting run_regression.sh line without --card" "$R1" 1
expect_has "seal_build: and the refusal is run_regression.sh's own NOT SEALED line" "$OUT" "no --seal-card names one"
# a campaign line always reformats, so it is not sealed without a card
printf '# a campaign sheet\n| C2 | campaign | `./seed_campaign.sh --only x` |\n' > "$W/sheet_nocard_sc.md"
rm -rf "$W/seal_nocard_sc"
OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_nocard_sc.md" --out "$W/seal_nocard_sc" 2>&1)"; R1=$?
expect_eq "seal_build refuses a seed_campaign.sh line without --card" "$R1" 1
expect_has "seal_build says the campaign needs --card" "$OUT" "give --card for each card it may run on"
# the parser fails closed: each variant, appended to the clean sheet, is refused as NOT CONSUMED and named
parse_case() {   # parse_case <title> <text appended to the clean sheet> <what the refusal names> [<its word>]
    local out rc word="${4:-NOT CONSUMED}"
    head -4 "$W/sheet.md" > "$W/sheet_v.md"
    printf '%s\n' "$2" >> "$W/sheet_v.md"
    rm -rf "$W/seal_v"
    out="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_v.md" --card 00000F14 --out "$W/seal_v" 2>&1)"; rc=$?
    expect_eq "seal_build: $1 is refused" "$rc" 1
    expect_has "seal_build: $1 is named $word" "$out" "$word"
    expect_has "seal_build: the refusal of $1 quotes it" "$out" "$3"
    pair "seal_build: $1 against the clean sheet" "$rc" "$R2"
}
parse_case "a compound span (&&)" '| A4 | x | `./run_test.sh ../src/UTILS/SD_card_identify.spin2 -t 40 && ./run_spi_sweep.sh` |' "&& ./run_spi_sweep.sh"
parse_case "a span behind a cd" '| A4 | x | `cd tools && ./run_regression.sh --only defrag` |' "cd tools"
parse_case "a span behind an assignment" '| A4 | x | `TIMEOUT_SCALE=2 ./run_regression.sh --only defrag` |' "TIMEOUT_SCALE=2"
parse_case "a fenced line" "$(printf '```\nbash run_test.sh ../src/UTILS/SD_card_identify.spin2\n```')" "bash run_test.sh"
parse_case "a prose span naming a .spin2" 'Then load `SD_RT_mount_tests.spin2` by hand.' "SD_RT_mount_tests.spin2"
# the forms a reader could pass by: each names a runner on a line no span or fence of this reader consumes
parse_case "a double-backtick span" '| A4 | x | ``./run_spi_sweep.sh --fast`` |' "run_spi_sweep.sh --fast"
parse_case "a span across two lines" "$(printf '| A4 | x | `./run_spi_sweep.sh\n--fast` |')" "run_spi_sweep.sh"
parse_case "an extra runner span on a pin row" '| `logs/seal/x/manifest.tsv` | `0123456789abcdef0123456789abcdef` | `./run_spi_sweep.sh` |' "run_spi_sweep.sh" "NOT SEALABLE"
parse_case "a ~~~ fence" "$(printf '~~~\nbash run_spi_sweep.sh\n~~~')" "bash run_spi_sweep.sh"
parse_case "a four-backtick fence" "$(printf '````\nbash run_spi_sweep.sh\n````')" "bash run_spi_sweep.sh"
parse_case "an indented block" '    ./run_spi_sweep.sh --fast' "./run_spi_sweep.sh --fast"
parse_case "a bare table cell" '| A4 | x | ./run_spi_sweep.sh --fast |' "./run_spi_sweep.sh --fast"
parse_case "a <code> span" '| A4 | x | <code>./run_spi_sweep.sh</code> |' "<code>./run_spi_sweep.sh</code>"

# --- run_apparatus.sh --seal and --manifest ----------------------------------------------------------------
ASEAL="$T/logs/seal/app"
OUT="$(cd "$T" && ./run_apparatus.sh --seal "$ASEAL" --only RT_apparatus_guard --only RT_apparatus_guard.control 2>&1)"; R1=$?
expect_eq "run_apparatus --seal seals the arms asked for" "$R1" 0
[ "$R1" -eq 0 ] || printf '%s\n' "$OUT" | tail -12 | sed 's/^/    run_apparatus: /'
for s in "" CONTROL; do
    seal_find "$ASEAL/manifest.tsv" src/regression-tests/apparatus/RT_apparatus_guard.spin2 "$s"
    expect_eq "run_apparatus --seal sealed RT_apparatus_guard${s:+ with -D $s}" "$?" 0
done
expect_has "run_apparatus --seal's header records the single-driver gate" "$(head -1 "$ASEAL/manifest.tsv" 2>/dev/null)" " gate=single-driver "
AMM="$(_seal_md5 "$ASEAL/manifest.tsv")"
rm -f "$STUB/term_calls.txt"; BEFORE="$(compiles)"
OUT="$(cd "$T" && ./run_apparatus.sh --manifest "$ASEAL/manifest.tsv" --manifest-md5 "$AMM" --only RT_apparatus_guard --only RT_apparatus_guard.control 2>&1)"
expect_eq "run_apparatus --manifest compiles nothing" "$(compiles)" "$BEFORE"
expect_eq "run_apparatus --manifest downloads each arm" "$(grep -c '^term ' "$STUB/term_calls.txt" 2>/dev/null)" 2
seal_find "$ASEAL/manifest.tsv" src/regression-tests/apparatus/RT_apparatus_guard.spin2 CONTROL
expect_has "each arm is a download of its row with its md5 and the manifest's" "$OUT" \
    "run_test.sh --download-only $SEAL_BIN --expect-md5 $SEAL_MD5 --manifest-md5 $AMM"
rm -f "$STUB/term_calls.txt"
OUT="$(cd "$T" && ./run_apparatus.sh --manifest "$ASEAL/manifest.tsv" --manifest-md5 ffffffffffffffffffffffffffffffff --only RT_apparatus_guard 2>&1)"; R1=$?
expect_eq "run_apparatus --manifest at another md5 runs nothing (exit 2)" "$R1" 2
expect_eq "and reaches no terminal" "$(termed)" never
rm -rf "$ASEAL"

# --- run_regression.sh --manifest: the check before the card ----------------------------------------------
OUT="$(cd "$T" && ./run_regression.sh --only defrag --manifest "$SEAL/manifest.tsv" --manifest-md5 "$SMM" 2>&1)"; R2=$?
expect_eq "a seal holding the run's binaries passes to the card gate (exit 20: the stub terminal answers nothing)" "$R2" 20
expect_has "the check before the card passed" "$OUT" "Sealed binaries: every suite and vehicle of this run is in the manifest"
OUT="$(cd "$T" && ./run_regression.sh --only defrag --manifest "$SEAL/manifest.tsv" 2>&1)"; R1=$?
expect_eq "run_regression --manifest with no --manifest-md5 is refused (exit 1)" "$R1" 1
expect_has "that refusal asks for the md5" "$OUT" "--manifest needs --manifest-md5"
cp "$SEAL/manifest.tsv" "$W/manifest.full"
grep -v SD_RT_defrag_tests "$W/manifest.full" > "$SEAL/manifest.tsv"
OUT="$(cd "$T" && ./run_regression.sh --only defrag --manifest "$SEAL/manifest.tsv" --manifest-md5 "$(_seal_md5 "$SEAL/manifest.tsv")" 2>&1)"; R1=$?
cp "$W/manifest.full" "$SEAL/manifest.tsv"
expect_eq "a seal lacking a suite is refused before the card (exit 1)" "$R1" 1
expect_has "the refusal names the missing suite" "$OUT" "src/regression-tests/SD_RT_defrag_tests.spin2: no row"
pair "run_regression --manifest: a missing suite against every suite" "$R1" "$R2"

# --- run_regression.sh --manifest: a restore replay ------------------------------------------------------------
# The suite times out owing one sector. The replay's card gate is a sealed download, so it must run before the plan (a
# tracked file in the seal scope) is written: the gate passes, the plan is written, the vehicle is built from it and
# writes the sector back, and the plan is emptied to the file the tree holds.
PLANF="$P/diagnostic-tests/restore/SD_sector_restore_plan.spin2"
rm -f "$STUB/term_calls.txt" "$STUB/plan_at_vehicle"
OUT="$(cd "$T" && STUB_TERM_SCRIPT=1 ./run_regression.sh --only defrag --no-reformat --no-preflight \
    --manifest "$SEAL/manifest.tsv" --manifest-md5 "$SMM" 2>&1)"
expect_has "a replay under --manifest writes the owed sector back" "$OUT" "Restored and read back equal: SD_RT_defrag_tests, lba 2000"
case "$OUT" in *"Restored and read back equal"*) ;; *) printf '%s\n' "$OUT" | tail -30 | sed 's/^/    run_regression: /' ;; esac
expect_lacks "the replay's card gate is not refused by the seal" "$OUT" "the seal refused the identity program"
expect_eq "the replay's gate is a second identify, after the suite" \
    "$(sed -n 's/.*-r \([^ ]*\).*/\1/p' "$STUB/term_calls.txt" 2>/dev/null | head -4 | xargs -n1 basename 2>/dev/null | tr '\n' ' ')" \
    "SD_card_identify.bin SD_RT_defrag_tests.bin SD_card_identify.bin SD_sector_restore.bin "
expect_has "the vehicle was built from the written plan, holding the owed lba" "$(cat "$STUB/plan_at_vehicle" 2>/dev/null)" "2000"
gitc diff --quiet -- diagnostic-tests/restore/SD_sector_restore_plan.spin2; R1=$?
expect_eq "after the replay the plan is the file the tree holds (the seal scope is clean again)" "$R1" 0
seal_bench_check "$SEAL/manifest.tsv" "$P" "$SMM"; R1=$?
expect_eq "and the seal still passes the bench check" "$R1" 0
[ "$R1" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"

# --- the seal scope moved on (last: it commits) ---------------------------------------------------
seal_bench_check "$SEAL/manifest.tsv" "$P" "$SMM"; R2=$?
echo "' edit" >> "$P/src/regression-tests/SD_RT_mount_tests.spin2"
gitc commit -q -am "source moves on"
seal_bench_check "$SEAL/manifest.tsv" "$P" "$SMM"; R1=$?
expect_eq "seal_bench_check accepts the seal before the source moves" "$R2" 0
expect_eq "seal_bench_check refuses a seal whose seal scope has moved on" "$R1" 1
expect_has "the refusal names both commits" "${SEAL_WHY:-}" "and the tree's last changed at"
pair "seal_bench_check: scope moved against unmoved" "$R1" "$R2"
seal_find "$SEAL/manifest.tsv" src/UTILS/SD_card_identify.spin2 ""
refused_case "a stale seal (the scope moved on)" "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$SMM"
OUT="$(cd "$T" && ./run_regression.sh --only defrag --manifest "$SEAL/manifest.tsv" --manifest-md5 "$SMM" 2>&1)"
expect_has "run_regression --manifest refuses the moved seal too" "$OUT" "REFUSING TO RUN -- the seal cannot be run here"

echo "test_seal: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
