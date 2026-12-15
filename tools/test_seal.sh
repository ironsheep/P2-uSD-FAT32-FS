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
# set (a source edited while a build runs). Given --map it writes a .map with STUB_DECLS declarations and STUB_IMAGES
# images of the driver (default 1 each), another format with STUB_MAP_FORMAT set, none with STUB_NO_MAP set, another image than the build's with STUB_MAP_DIFF set. The terminal logs its call and writes a headless log of the shape the real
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
#   release trees  (release_tree.sh, and the tag=<tag>@<8 hex>[,seed=<edits>] content; the scratch repository's tag
#                  v1.6.1 holds the real v1.6.1 formatter object and identify, audit and formatter programs, read from the
#                  real repository, so the tag's edits, psn_guard then bench_clock, are applied to the text they were
#                  written against) a tree is made with its marker and its edits, found again
#                  when made, refused when its edits are not the ones asked for or its tag is not there; a row is sealed
#                  with the tree's content, found by its source, set and content, and by its file; content naming another
#                  commit, leaving out the tree's edit, naming an edit it lacks, or naming another tree is refused at the
#                  seal; a marker of another commit, a missing marker, a marker cut short, with a key twice or a foreign
#                  line or upper-case hex, a row naming another commit or edit list than the unchanged marker, and a
#                  moved tag are refused by seal_bench_check, at the seal and by run_test.sh --download-only (exit 6); a
#                  tree's files changed after it was made (a source, a copied script) are refused by the marker's digest
#                  at the bench, at the seal and when the tree is asked for again, while a build's .bin and .lst are not
#                  read; a tree whose tools/ is a stale copy is refused at the seal; a release row is built only by its
#                  tree's own run_test.sh (the compiler's include paths are the tree's) and never as seed=; a tree is
#                  rebuilt from the commit (git archive, this tree's tools, the edits) and held to it, so a hand-made tree
#                  under a matching hand-written marker, a tree from older edit text (edits_md5), a changed tools/ script
#                  and a .DS_Store are refused, and the refusal names the files that differ; a release tree seals only the
#                  programs its tag lists (every other path, a tag with no list, a source off the list at the bench), and
#                  a listed program that reaches the formatter's object is refused too; a build whose second compile with
#                  --map shows other than one driver (two copies, none, another format, no .map) is refused, and a tree
#                  file changed during the build is found by the check after it; a formatter from a tree without the
#                  guard edit is refused, and one whose object (comments left out) lacks the guard call as the whole body
#                  of an if ok after initCardOnly inside one #ifdef FORMAT_EXPECT_CID before the first write of doFormat()
#                  and of doFormatCog() (removed, commented, in a { } block, after the write, before the real init, in
#                  another method, under if false or #ifndef), the never-format constant, its comparison or its reason
#                  string in both paths is refused, the guarded one sealed; seal_build.sh seals a sheet of release-tree
#                  lines and refuses the unguarded formatter, a source in no release tree, a source off the list, and a
#                  directory with no marker, saying why; release_tree.sh leaves no working directory after a refusal; a
#                  source is refused at the seal unless it is spelled as its directory lists it (Logs/, TOOLS/, Release-,
#                  sd_format_card.spin2), a path class is read in lower case (a release source with content - is refused at
#                  the seal and at the bench), the formatter's card symbols are required of the list's guarded program
#                  whatever its name, a tag moved from the commit tools/release_tree_edits.json pins is refused at the
#                  tree's making, the seal and the bench, a --map compile that makes another image is refused, a tree is
#                  refused (release tree, tag, an edit's result and the live tree of a seal row, in the source scope
#                  and tools/lib/) that holds a symbolic link (rule g) or a FILE directive that is not in the one form
#                  (label, FILE, one double-quoted name: rule e, which is every comma-split, hex, numeric, symbol or
#                  continued spelling), whose name is empty (d), not a plain name (b), ends in .bin, .lst or .map in any
#                  case (a), is not a regular file beside its source (c) or is not the only file of that name in any case (f);
#                  comments are read as pnut-ts reads them (a doc comment ends at the first }}, { } nests), a ... line is
#                  joined, and a source is read whatever the case of its suffix; the one form with a unique file beside its
#                  source is accepted end to end, an edit or a listed program outside src/ is refused, edits_md5 has known
#                  answers, the never-format reason string is counted per format path, and the guard's block moved after
#                  the first write and strings holding ' { } near the guard are read as the check says; bench_clock gives each
#                  of the three programs the clock of -D RELEASE_CLK_250 or -D RELEASE_CLK_350 (read through a model of the
#                  preprocessor, as the stub compiler preprocesses nothing), the release's own clock with neither, a refusal
#                  with both, and its targets must each occur once (a file where one does not is refused whole); a sheet
#                  line carrying a clock symbol is sealed as a release-tree row; release trees are made
#                  under tools/logs/release-trees/<tag>/, apart from the seeded-fault trees of tools/logs/seed/, so the three
#                  seeded-fault trees named release-* are sealed with seed= and pass the bench check while a release-trees
#                  source with seed= or - is refused; a source is refused when a component is a symbolic link, when a .. follows
#                  a link, or when its name is not an entry of its directory (told from a name that is not there), without ls;
#                  the bench refuses a tools/logs/ row with content - and accepts one with seed=; release_tree.sh does not find a
#                  tree made with other copies of run_test.sh or lib_*.sh; every shape of the FILE directive is found (a joined
#                  quote, a local label) and look-alikes are not; an object name that cannot be read refuses (2); an interrupt
#                  or termination of the map compile or the rebuild ends the caller; the map compile times out
#   run_regression.sh --manifest  a seal holding every binary the run needs passes the check before the card (the run
#                  goes on to the card gate, which the stub terminal cannot answer: exit 20), a seal lacking one is
#                  refused (exit 1) with the missing binary named, no --manifest-md5 is refused (exit 1)
#   run_regression.sh --set  a --set A run passes the check before the card against a seal made from the whole roster
#                  with --include-format, its banner naming the selection every suite of set A and holding no format or
#                  fsck suite, and is refused against a seal made from --set B, a set A suite named; --set A with
#                  --layer or --only, --set D and --set C without --include-format are each refused (exit 1) with the
#                  rule named, against --set A accepted; a suite added to the roster and to no run set refuses a run
#                  with and without --set, against the same runner without it (the stub tree holds a placeholder for
#                  every suite of the real tree)
#
# Exit: 0 all checks held | 1 a check found a fault | 2 the scratch project could not be made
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
for f in run_test.sh lib_verdict.sh lib_baton.sh lib_seal.sh lib_scope.sh lib_timeout.sh run_regression.sh seal_build.sh run_apparatus.sh \
         catalog_pass.sh; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "test_seal: cannot copy $f"; exit 2; }
done
cp "$REAL_ROOT/.claude/baton-flip.conf" "$P/.claude/baton-flip.conf" || exit 2   # the one scope declaration
for k in src/UTILS/SD_card_identify src/UTILS/SD_FAT32_audit src/UTILS/SD_format_card \
         src/regression-tests/SD_RT_defrag_tests src/regression-tests/SD_RT_mount_tests diagnostic-tests/SD_card_census; do
    echo "' placeholder for $k" > "$P/$k.spin2"
done
# a placeholder for every suite of the real tree, so any selection of the copied runner (a run set, the whole roster with
# --include-format) can be sealed; the mount suite is copied whole below
for k in "$REAL_ROOT"/src/regression-tests/SD_RT_*_tests.spin2; do
    k="${k##*/}"
    [ -e "$P/src/regression-tests/$k" ] || echo "' placeholder for src/regression-tests/${k%.spin2}" > "$P/src/regression-tests/$k"
done
# a program that holds the formatter's object, without being the formatter
printf "' placeholder\n    fmt : \"isp_format_utility\"\n" > "$P/src/UTILS/SD_format_probe.spin2"
# the apparatus: its .expect files and probe sources, the data file a probe source includes with FILE (which the seal's
# digest reads and the tag's git archive carries), and the framework sources its static checks read
cp "$REAL_ROOT"/src/regression-tests/apparatus/*.expect "$REAL_ROOT"/src/regression-tests/apparatus/*.spin2 \
    "$REAL_ROOT"/src/regression-tests/apparatus/*.pattern \
    "$P/src/regression-tests/apparatus/" || { echo "test_seal: cannot copy the apparatus"; exit 2; }
cp "$REAL_ROOT"/src/regression-tests/isp_rt_*.spin2 "$REAL_ROOT/src/regression-tests/isp_bus_monitor.spin2" \
    "$P/src/regression-tests/" || { echo "test_seal: cannot copy the framework sources"; exit 2; }
cp "$REAL_ROOT/src/isp_stack_check.spin2" "$REAL_ROOT/src/micro_sd_fat32_fs.spin2" "$P/src/" || { echo "test_seal: cannot copy the driver"; exit 2; }
# the one suite an apparatus arm builds (its negative arms' symbols are read from it)
cp "$REAL_ROOT/src/regression-tests/SD_RT_mount_tests.spin2" "$P/src/regression-tests/" || { echo "test_seal: cannot copy the mount suite"; exit 2; }
# the restore replay: its scripts, the write-back vehicle, the empty plan the tree holds, and a whole identify of a
# card the gate permits (the catalog generator's fixture) with its CID as a RESTORE-CARD line carries it
for f in card_gate.py catalog_generate.py restore_replay.py release_tree.sh release_tree_edit.py release_tree_edits.json; do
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
[ "$1" = "--version" ] && { echo "version" >> "$STUB/pnut_versions.txt"; echo "PNut-TS: v1.55.13"; exit 0; }
echo "pnut-ts $*" >> "$STUB/pnut_calls.txt"
[ -z "${STUB_EDIT:-}" ] || echo "' edited during the build" >> "$STUB_EDIT"
[ -z "${STUB_FAIL:-}" ] || { echo "stub: compile failed"; exit 1; }
defs=""; prev=""
for a; do [ "$prev" = "-D" ] && defs="$defs $a"; prev="$a"; last="$a"; done
printf 'STUBBIN %s%s\n' "$(basename "$last" .spin2)" "$defs" > "${last%.spin2}.bin"
printf 'CLKFREQ: 320_000_000\n' > "${last%.spin2}.lst"
# --map: a .map of the shape the single-driver check parses, with STUB_DECLS declarations of the driver (default 1) and
# STUB_IMAGES images of it (default 1); STUB_MAP_FORMAT=old writes a section list that is not that shape, STUB_NO_MAP none
case " $* " in
    *" --map "*)
        # an interrupted or hung compile leaves a partial .map behind, so the cleanup is what removes it
        { [ -z "${STUB_INT_MAP:-}" ] && [ -z "${STUB_SLOW_MAP:-}" ]; } || echo "partial" > "${last%.spin2}.map"
        [ -z "${STUB_INT_MAP:-}" ] || kill -s INT $$
        [ -z "${STUB_SLOW_MAP:-}" ] || exec sleep 3
        [ -z "${STUB_MAP_DIFF:-}" ] || echo "map compile differs" >> "${last%.spin2}.bin"
        [ -z "${STUB_NO_MAP:-}" ] || exit 0
        m="${last%.spin2}.map"
        if [ -n "${STUB_MAP_FORMAT:-}" ]; then printf '=== OBJECT HIERARCHY ===\nmicro_sd_fat32_fs\n' > "$m"; exit 0; fi
        {
            echo "=== OBJECT TREE ==="
            echo "  Instance Image Source Overrides"
            i=1; while [ "$i" -le "${STUB_DECLS:-1}" ]; do echo "  D$i 1 micro_sd_fat32_fs.spin2 -"; i=$((i + 1)); done
            echo "=== MEMORY LAYOUT ==="
            echo "  Images"
            echo "  Range Size Image Source Instances"
            i=1; while [ "$i" -le "${STUB_IMAGES:-1}" ]; do echo "  0-1 2 $i micro_sd_fat32_fs.spin2 D$i"; i=$((i + 1)); done
            echo "  VAR blocks"
        } > "$m" ;;
esac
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
    "# seal head=$(gitc rev-parse HEAD) scope=$(gitc log -1 --format=%H -- "${SEAL_PATHS[@]}") pnut=v1.55.13 dirty=0 gate=single-driver made="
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
expect_lacks "a row of the tree's own content has no content= on the BINARY line" "$(grep -a 'run_test.sh BINARY' "$KEPT" 2>/dev/null)" "content="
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
# the formatter's name is read in lower case: a case-insensitive file system gives the formatter under another spelling
fmt_case "the formatter spelled sd_format_card.spin2 with no card identity is refused" src/UTILS/sd_format_card.spin2 "" 1
expect_has "seal_build: and says the step carries no card identity (the name is read in lower case)" "$OUT" "carries no card identity"
fmt_case "the formatter spelled Sd_Format_Card.spin2 with no card identity is refused" src/UTILS/Sd_Format_Card.spin2 "" 1
expect_has "seal_build: that refusal too is the card identity's" "$OUT" "carries no card identity"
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

# --- run_regression.sh --set: what a seal covers, and the refusals -----------------------------------------------
# A seal holds what the invocation it was made from downloads: one made from the whole roster with --include-format
# holds every run set's suites, and one made from --set B holds none of set A's.
RSEAL="$T/logs/seal/roster"; BSEAL="$T/logs/seal/setb"
OUT="$(cd "$T" && ./run_regression.sh --include-format --seal "$RSEAL" --seal-card 00000F14 2>&1)"; R1=$?
expect_eq "run_regression --seal seals the whole roster with --include-format" "$R1" 0
[ "$R1" -eq 0 ] || printf '%s\n' "$OUT" | tail -12 | sed 's/^/    run_regression: /'
OUT="$(cd "$T" && ./run_regression.sh --set B --seal "$BSEAL" --seal-card 00000F14 2>&1)"; R1=$?
expect_eq "run_regression --seal seals set B" "$R1" 0
[ "$R1" -eq 0 ] || printf '%s\n' "$OUT" | tail -12 | sed 's/^/    run_regression: /'
expect_eq "the set B seal holds no set A suite" "$(grep -c 'SD_RT_smoke_tests' "$BSEAL/manifest.tsv" 2>/dev/null)" 0
OUT="$(cd "$T" && ./run_regression.sh --set A --include-format --manifest "$RSEAL/manifest.tsv" \
    --manifest-md5 "$(_seal_md5 "$RSEAL/manifest.tsv")" 2>&1)"; R2=$?
expect_eq "a --set A run against a whole-roster seal passes to the card gate (exit 20: the stub terminal answers nothing)" "$R2" 20
expect_has "its check before the card passed" "$OUT" "Sealed binaries: every suite and vehicle of this run is in the manifest"
expect_has "its banner calls the selection every suite of set A" "$OUT" "every suite of set A, under no build arm"
expect_has "and says the selection holds no format or fsck suite, though --include-format is given" "$OUT" "Format+fsck: none in this selection"
OUT="$(cd "$T" && ./run_regression.sh --set A --manifest "$BSEAL/manifest.tsv" --manifest-md5 "$(_seal_md5 "$BSEAL/manifest.tsv")" 2>&1)"; R1=$?
expect_eq "a --set A run against a seal made from --set B is refused before the card (exit 1)" "$R1" 1
expect_has "the refusal names a set A suite the seal lacks" "$OUT" "src/regression-tests/SD_RT_smoke_tests.spin2: no row"
pair "run_regression --manifest: --set A against a set B seal and against a whole-roster seal" "$R1" "$R2"
# each refusal of --set, read by --seal-check, which meets every refusal a --seal of the invocation meets and builds
# nothing; its control is --set A, accepted
OUT="$(cd "$T" && ./run_regression.sh --set A --seal-check --seal-card 00000F14 2>&1)"; R2=$?
expect_eq "run_regression --set A --seal-check is accepted" "$R2" 0
set_refused() {   # set_refused <title> <what the refusal says> <options...>
    local title="$1" says="$2" out rc
    shift 2
    out="$(cd "$T" && ./run_regression.sh "$@" --seal-check --seal-card 00000F14 2>&1)"; rc=$?
    expect_eq "run_regression $title is refused (exit 1)" "$rc" 1
    expect_has "run_regression $title: the refusal names the rule" "$out" "$says"
    pair "run_regression $title against --set A" "$rc" "$R2"
}
set_refused "--set A --layer L0" "--set and --layer cannot be combined" --set A --layer L0
set_refused "--set A --only mount" "--set and --only cannot be combined" --set A --only mount
set_refused "--set D" "--set takes A, B or C" --set D
set_refused "--set C without --include-format" "--set C holds the format and fsck suites, which erase the card" --set C
# a suite added to the roster and to no run set refuses every run, with --set or without it
cp "$T/run_regression.sh" "$W/rr.orig"
awk '{ print } /^SUITES=\(/ && !done { print "    \"SD_RT_noset_tests.spin2:60\""; done = 1 }' "$W/rr.orig" > "$T/run_regression.sh"
OUT="$(cd "$T" && ./run_regression.sh --seal-check --seal-card 00000F14 2>&1)"; R1=$?
OUT2="$(cd "$T" && ./run_regression.sh --set A --seal-check --seal-card 00000F14 2>&1)"; R3=$?
gitc checkout -q -- tools/run_regression.sh
(cd "$T" && ./run_regression.sh --seal-check --seal-card 00000F14 >/dev/null 2>&1); R4=$?
expect_eq "a suite in the roster and in no run set refuses a run (exit 1)" "$R1" 1
expect_has "that refusal says the run sets do not hold every roster suite" "$OUT" "the run sets do not hold every roster suite exactly once"
expect_has "and names the suite" "$OUT" "SD_RT_noset_tests.spin2"
expect_eq "it refuses a --set A run too (exit 1)" "$R3" 1
expect_has "with the same refusal" "$OUT2" "the run sets do not hold every roster suite exactly once"
expect_eq "the same runner without that suite is accepted" "$R4" 0
pair "run_regression: a suite in no run set against none" "$R1" "$R4"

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

# --- release trees (last: they commit and tag) ------------------------------------------------------
# A tag of the scratch repository holds the real v1.6.1 formatter object and the real v1.6.1 identify, audit and
# formatter programs, so the tag's edits (psn_guard, then bench_clock) are applied to the text they were written
# against. v1.6.2 is a second tag of the same commit, which carries no edit.
if ! git -C "$REAL_ROOT" show "v1.6.1:src/UTILS/isp_format_utility.spin2" > "$P/src/UTILS/isp_format_utility.spin2" 2>/dev/null; then
    bad "the real repository has no tag v1.6.1 holding src/UTILS/isp_format_utility.spin2 (the release-tree cases read it)"
else
    for prog in SD_card_identify SD_FAT32_audit SD_format_card; do
        git -C "$REAL_ROOT" show "v1.6.1:src/UTILS/$prog.spin2" > "$P/src/UTILS/$prog.spin2" 2>/dev/null \
            || bad "the real repository has no tag v1.6.1 holding src/UTILS/$prog.spin2 (the release-tree cases read it)"
    done
    # programs that reach the formatter's object, directly and through another object, and one that only names it in a
    # comment; the tag's own tools/run_test.sh carries a line this tree's does not (put back by the commit after the tags)
    mkdir -p "$P/src/DEMO"
    printf "' placeholder\n    fmt : \"isp_format_utility\"\n" > "$P/src/DEMO/SD_demo_shell.spin2"
    printf "' placeholder\n    f : \"isp_format_utility\"\n" > "$P/src/regression-tests/isp_rt_wrap.spin2"
    printf "' placeholder\n    w : \"isp_rt_wrap\"\n" > "$P/src/regression-tests/SD_RT_format_tests.spin2"
    printf "' placeholder\n    w : \"isp_rt_wrap\"\n" > "$P/diagnostic-tests/SD_diag_fsck_window_test.spin2"
    printf "' placeholder, which only says: fmt : \"isp_format_utility\"\n" > "$P/src/UTILS/SD_comment_mention.spin2"
    echo "# a line the tag's run_test.sh has and this tree's does not" >> "$T/run_test.sh"
    # v1.6.2's sealable list (the real file lists v1.6.1 only): the three programs, the probe that reaches the formatter's
    # object and the program that only names it in a comment, so each of those can be told from a program off the list
    python3 -I -c 'import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["sealable"]["v1.6.2"] = {"programs": ["src/UTILS/SD_card_identify.spin2", "src/UTILS/SD_FAT32_audit.spin2", "src/UTILS/SD_format_card.spin2", "src/UTILS/SD_format_probe.spin2", "src/UTILS/SD_comment_mention.spin2"], "guarded": "src/UTILS/SD_format_card.spin2", "guard_object": "src/UTILS/isp_format_utility.spin2"}
# v1.6.4: the guard edit alone, and a guarded program that is not named SD_format_card (the probe)
d["sealable"]["v1.6.4"] = {"programs": ["src/UTILS/SD_card_identify.spin2", "src/UTILS/SD_format_probe.spin2"], "guarded": "src/UTILS/SD_format_probe.spin2", "guard_object": "src/UTILS/isp_format_utility.spin2"}
d["tags"]["v1.6.4"] = {"psn_guard": json.loads(json.dumps(d["tags"]["v1.6.1"]["psn_guard"]))}
json.dump(d, open(p, "w"), indent=2)' "$T/release_tree_edits.json"
    gitc add -A && gitc commit -q -m "release content" && gitc tag v1.6.1 && gitc tag v1.6.2 && gitc tag v1.6.4
    gitc checkout -q HEAD~1 -- tools/run_test.sh && gitc commit -q -m "tools as they were"
    RSHA="$(gitc rev-parse 'v1.6.1^{commit}')"
    # the tags' pins are in the tracked manifest (the real one pins v1.6.1 to the real commit; the scratch tags name this commit)
    pin_tags() {   # pin_tags <40 hex> <tag>...: the manifest pins each tag's sealable list to the commit (committed, so the tree stays clean)
        local sha="$1"
        shift
        python3 -I -c 'import json, sys
p = sys.argv[1]
d = json.load(open(p))
for t in sys.argv[3:]:
    d["sealable"][t]["commit"] = sys.argv[2]
json.dump(d, open(p, "w"), indent=2)' "$T/release_tree_edits.json" "$sha" "$@"
        gitc commit -q -am "pins $*"
    }
    pin_tags "$RSHA" v1.6.1 v1.6.2 v1.6.4
    RC1="tag=v1.6.1@${RSHA:0:8},seed=psn_guard,bench_clock"
    RC2="tag=v1.6.2@${RSHA:0:8}"
    RT1="$P/tools/logs/release-trees/v1.6.1"
    RT2="$P/tools/logs/release-trees/v1.6.2"
    RREL="tools/logs/release-trees/v1.6.1/src/UTILS"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R1=$?
    expect_eq "release_tree.sh makes the tree of a tag" "$R1" 0
    RDIG="$(seal_tree_digest "$RT1")"
    REDM5="$(python3 -I "$T/release_tree_edit.py" --edits-md5 v1.6.1 psn_guard bench_clock)"
    expect_eq "the tag carries two edits, psn_guard first and bench_clock after it" "$(python3 -I "$T/release_tree_edit.py" --list v1.6.1 | tr '\n' ' ')" "psn_guard bench_clock "
    expect_eq "its marker names the tag, the commit the tag names, the edits the tag carries in order, those edits' text md5 and the tree's digest" "$(cat "$RT1/.release-tree" 2>/dev/null | tr '\n' ' ')" "tag=v1.6.1 sha=$RSHA edits=psn_guard,bench_clock edits_md5=$REDM5 digest=$RDIG "
    expect_eq "the md5 of psn_guard alone is another one" "$([ "$(python3 -I "$T/release_tree_edit.py" --edits-md5 v1.6.1 psn_guard)" != "$REDM5" ] && echo differs || echo same)" differs
    expect_eq "so is the md5 of the two edits in the other order" "$([ "$(python3 -I "$T/release_tree_edit.py" --edits-md5 v1.6.1 bench_clock psn_guard)" != "$REDM5" ] && echo differs || echo same)" differs
    expect_eq "the edit text's md5 is 32 lower-case hex digits" "$(printf '%s' "$REDM5" | grep -cE '^[0-9a-f]{32}$' || true)" 1
    expect_eq "the md5 of no edits is another one" "$([ "$(python3 -I "$T/release_tree_edit.py" --edits-md5 v1.6.1)" != "$REDM5" ] && echo differs || echo same)" differs
    expect_has "the digest is 32 lower-case hex digits" "$RDIG" "$(printf '%s' "$RDIG" | grep -E '^[0-9a-f]{32}$' || echo NOT-HEX)"
    expect_has "the tag's edit is in the tree's formatter object" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2" 2>/dev/null)" "PRI cardPermitted()"
    expect_has "the edit guards the format cog's path too" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2" 2>/dev/null)" "ok := cardPermittedCog()"
    expect_has "the edit refuses the never-format card before the serial number match" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2" 2>/dev/null)" "FORMAT-REFUSED reason=never-format"
    expect_has "the edit's generated symbols are there (position 7, digit F)" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2" 2>/dev/null)" "#ifdef FORMAT_PSN_7_F"
    gitc show v1.6.1:tools/run_test.sh > "$W/run_test.tag"
    expect_eq "the tag's own tools/run_test.sh is not this tree's (the case below can tell them apart)" "$(cmp -s "$T/run_test.sh" "$W/run_test.tag" && echo same || echo other)" other
    expect_eq "the tree's tools/ is this tree's run_test.sh" "$(cmp -s "$T/run_test.sh" "$RT1/tools/run_test.sh" && echo same || echo other)" same
    expect_eq "and not the tag's" "$(cmp -s "$W/run_test.tag" "$RT1/tools/run_test.sh" && echo same || echo other)" other
    gitc show v1.6.1:src/UTILS/SD_comment_mention.spin2 > "$W/mention.tag"
    expect_eq "a file no edit names is the tag's own" "$(_seal_md5 "$W/mention.tag")" "$(_seal_md5 "$RT1/src/UTILS/SD_comment_mention.spin2")"
    gitc show v1.6.1:src/UTILS/SD_card_identify.spin2 > "$W/ident.tag"
    expect_eq "a program the clock edit names is not the tag's own" "$([ "$(_seal_md5 "$W/ident.tag")" != "$(_seal_md5 "$RT1/src/UTILS/SD_card_identify.spin2")" ] && echo differs || echo same)" differs
    # the tree's programs as made, for the cases that change one and put it back
    cp "$RT1/src/UTILS/SD_card_identify.spin2" "$W/ident.made"
    cp "$RT1/src/UTILS/SD_FAT32_audit.spin2" "$W/audit.made"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R2=$?
    expect_eq "a tree made already is found, not made again" "$R2" 0
    expect_has "and says so" "$OUT" "made already"
    "$T/release_tree.sh" v1.6.1 --no-edits >/dev/null 2>&1; R3=$?
    expect_eq "a tree whose edits are not the ones asked for is refused, and left" "$R3" 1
    expect_eq "the refused tree is still there" "$([ -f "$RT1/.release-tree" ] && echo there || echo gone)" there
    "$T/release_tree.sh" v0.0.0 >/dev/null 2>&1; R4=$?
    expect_eq "a tag that does not exist is refused" "$R4" 1
    pair "release_tree.sh: a refused request against a served one" "$R3" "$R2"
    # a tree whose copied tools are not this tree's now is not found made: its files are its marker's digest, and its
    # build command and library are older than the ones that would seal from it
    cp "$T/lib_verdict.sh" "$W/lib_verdict.keep"
    echo "# a later line of this tree's library" >> "$T/lib_verdict.sh"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R3=$?
    cp "$W/lib_verdict.keep" "$T/lib_verdict.sh"
    OUT2="$("$T/release_tree.sh" v1.6.1 2>&1)"; R2=$?
    expect_eq "a tree whose lib_verdict.sh is not this tree's now is refused, not found made" "$R3" 1
    expect_has "that refusal names the stale script" "$OUT" "its tools/lib_verdict.sh is not this tree's tools/lib_verdict.sh"
    expect_has "and says how to remake the tree" "$OUT" "rm -rf $RT1 && $T/release_tree.sh v1.6.1"
    expect_lacks "and does not say made already" "$OUT" "made already"
    expect_eq "the same tree is found made once the tools are the same again" "$R2" 0
    expect_has "and says so" "$OUT2" "made already"
    pair "release_tree.sh: a stale copy of the tools against the same tools" "$R3" "$R2"
    cp "$T/run_test.sh" "$W/run_test.keep"
    echo "# a later line of this tree's build command" >> "$T/run_test.sh"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R3=$?
    cp "$W/run_test.keep" "$T/run_test.sh"
    expect_eq "a tree whose run_test.sh is not this tree's now is refused too" "$R3" 1
    expect_has "and the refusal names run_test.sh" "$OUT" "its tools/run_test.sh is not this tree's tools/run_test.sh"
    expect_eq "the tree is left as it is" "$([ -f "$RT1/.release-tree" ] && echo there || echo gone)" there
    "$T/release_tree.sh" v1.6.2 >/dev/null 2>&1
    expect_eq "a tag with no edits makes a tree with an empty edit list" "$(sed -n 's/^edits=//p' "$RT2/.release-tree")" ""
    expect_eq "release_tree.sh leaves no working directory behind" "$(ls -d "$T"/logs/release-trees/.release-* 2>/dev/null | grep -c . || true)" 0
    # a failure after the working directory is made leaves none of it: a tag whose commit holds no src/
    NOSRC="$(gitc commit-tree "$(gitc mktree </dev/null)" -m "no src")"
    gitc tag v0.0.1 "$NOSRC"
    OUT="$("$T/release_tree.sh" v0.0.1 2>&1)"; R3=$?
    expect_eq "release_tree.sh refuses a tag whose commit holds no src/" "$R3" 1
    expect_has "and says it refused" "$OUT" "REFUSED"
    expect_eq "a refusal after the working directory was made leaves no .release-* directory" "$(ls -d "$T"/logs/release-trees/.release-* 2>/dev/null | grep -c . || true)" 0
    expect_eq "and no tree" "$([ -e "$T/logs/release-trees/v0.0.1" ] && echo there || echo none)" none
    pair "release_tree.sh: a refusal after its working directory was made against a tree made" "$R3" "$R2"
    # the cog path prints the serial number it permits in the form the sync path prints, which catalog_pass.sh reads
    expect_has "the cog path prints FORMAT-PERMITTED as \$XXXX_XXXX (two four-digit halves)" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2")" 'fifo.putFmt2(@"FORMAT-PERMITTED expect=$%4.4x_%4.4x", EXPECT_PSN >> 16, EXPECT_PSN & $FFFF)'
    expect_lacks "and not as an unpadded %x" "$(cat "$RT1/src/UTILS/isp_format_utility.spin2")" 'expect=%x'
    expect_lacks "no serial number of the cog path prints as an unpadded %x" "$(grep -E 'fifo\.putFmt[0-9]\(@"[^"]*serial number is' "$RT1/src/UTILS/isp_format_utility.spin2")" 'is %x'

    # a tree whose files are not the digest its marker records is not "made already", whatever tag, commit and edits say
    echo "' changed after the tree was made" >> "$RT1/src/UTILS/SD_card_identify.spin2"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R3=$?
    expect_eq "a tree with a changed source is refused, not found made already" "$R3" 1
    expect_has "that refusal gives the digest it finds" "$OUT" "its files are digest"
    cp "$W/ident.made" "$RT1/src/UTILS/SD_card_identify.spin2"
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R2=$?
    expect_eq "the tree is found made again once the source is as it was made" "$R2" 0
    pair "release_tree.sh: a changed source against the tag's own" "$R3" "$R2"
    # a build leaves .bin and .lst beside a source, and the digest does not read them
    echo "stub binary" > "$RT1/src/UTILS/SD_card_identify.bin"; echo "stub listing" > "$RT1/src/UTILS/SD_card_identify.lst"
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R2=$?
    rm -f "$RT1/src/UTILS/SD_card_identify.bin" "$RT1/src/UTILS/SD_card_identify.lst"
    expect_eq "a build's .bin and .lst in src/ are not read by the digest" "$R2" 0
    echo "stub map" > "$RT1/src/UTILS/SD_card_identify.map"
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R2=$?
    rm -f "$RT1/src/UTILS/SD_card_identify.map"
    expect_eq "a build's .map in src/ is not read by the digest either" "$R2" 0
    echo "stub note" > "$RT1/src/UTILS/SD_card_identify.txt"
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R3=$?
    rm -f "$RT1/src/UTILS/SD_card_identify.txt"
    expect_eq "while another file in src/ is read (refused)" "$R3" 1
    pair "digest: a .map in src/ against a .txt" "$R3" "$R2"
    # the tree is the tag's src/ and this tree's tools/, the scope the rebuild archives: nothing else of the tag is in it
    expect_eq "the tree holds src/, tools/ and the marker, and no other directory of the tag" "$(ls -A "$RT1" | tr '\n' ' ')" ".release-tree src tools "
    # the one owner of the trees' place: lib_scope.sh's SEAL_RELEASE_TREES, not a path written in release_tree.sh or lib_seal.sh
    expect_eq "release_tree.sh names no tree place of its own (code lines holding logs/seed or release-trees)" "$(grep -v '^[[:space:]]*#' "$T/release_tree.sh" | grep -c 'logs/seed\|release-trees' || true)" 0
    expect_eq "lib_seal.sh names none either" "$(grep -v '^[[:space:]]*#' "$T/lib_seal.sh" | grep -c 'logs/seed\|release-trees' || true)" 0
    expect_eq "and lib_scope.sh holds the release trees' place once" "$(grep -c '^SEAL_RELEASE_TREES=' "$T/lib_scope.sh")" 1
    # the runners that print a refusal read it where it is set: seal_src_rel_set, called directly, and never seal_src_rel in
    # $(...), which keeps SEAL_WHY in the subshell
    expect_eq "no runner takes a source's relative path through seal_src_rel in \$(...)" "$(grep -v '^[[:space:]]*#' "$T/run_regression.sh" "$T/run_apparatus.sh" "$REAL_ROOT/tools/run_shipped_programs.sh" | grep -c 'seal_src_rel \|seal_src_rel)' || true)" 0
    expect_eq "each of them calls seal_src_rel_set" "$(grep -c 'seal_src_rel_set' "$T/run_regression.sh" "$T/run_apparatus.sh" "$REAL_ROOT/tools/run_shipped_programs.sh" | awk -F: '$2 > 0 { n++ } END { print n + 0 }')" 3
    seal_src_rel_set "$P" "$W/outside.spin2"; R1=$?
    expect_eq "seal_src_rel_set refuses a source outside the root" "$R1" 1
    expect_has "and sets the reason where the caller reads it" "${SEAL_WHY:-}" "is not a file under $P"
    expect_eq "with no relative path" "${SEAL_REL:-none}" none
    seal_src_rel_set "$P" "$P/src/UTILS/SD_card_identify.spin2"; R2=$?
    expect_eq "and sets the relative path of one inside it, with no reason" "$R2$SEAL_REL${SEAL_WHY:-}" "0src/UTILS/SD_card_identify.spin2"
    pair "seal_src_rel_set: a source outside the root against one inside" "$R1" "$R2"
    # a FILE directive in src/: the digest would not see a .bin it names, so the tree is not digested
    mkdir -p "$W/fd/src/UTILS"
    printf "' a comment: file \"x.bin\"\nDAT\n    debug(\"cannot open file \", z)\n    blob  file \"x.bin\"\n" > "$W/fd/src/UTILS/a.spin2"
    printf "' a comment: file \"x.bin\"\nPUB main()\n    s := \"in a string: file \\\"y.bin\\\"\"\n    { file \"z.bin\" }\n" > "$W/fd/src/UTILS/b.spin2"
    _seal_file_directive "$W/fd" >/dev/null; R1=$?
    rm -f "$W/fd/src/UTILS/a.spin2"
    _seal_file_directive "$W/fd" >/dev/null; R2=$?
    expect_eq "a FILE directive in a source of src/ is found (a label before it, comments and strings aside)" "$R1" 0
    expect_eq "a comment, a { } block and a string that say file \"x\" are not a directive" "$R2" 1
    pair "FILE directive: one against none" "$R1" "$R2"
    # the source scope unread: the rule scans the scope, so a scan of nothing must refuse the tree, not pass it. The
    # library's own tree is pointed at one with no scope declaration, in a subshell, so nothing here keeps the change.
    mkdir -p "$W/noscope/tools"
    OUT="$( SOURCE_SCOPE=(); SOURCE_SCOPE_JOINED=""; _SEAL_LIB_DIR="$W/noscope/tools"; _seal_file_directive "$W/fd"; echo "rc=$?" )"
    R1="${OUT##*rc=}"
    R2="$( _seal_file_directive "$W/fd" >/dev/null; echo $? )"
    expect_eq "with the source scope unreadable, the FILE rule refuses the tree" "$R1" 0
    expect_has "and says nothing was scanned" "$OUT" "NOTHING SCANNED"
    expect_eq "and with it read, the same tree holds nothing it refuses" "$R2" 1
    pair "FILE rule: the scope unread against read" "$R1" "$R2"
    # run_regression.sh, when it cannot read the scope, empties SOURCE_SCOPE but sets SOURCE_SCOPE_JOINED to words: the
    # rule goes by the paths, so that state refuses too, and so does a scope that names no directory of the tree
    R1="$( SOURCE_SCOPE=(); SOURCE_SCOPE_JOINED="scope unknown"; _SEAL_LIB_DIR="$W/noscope/tools"; _seal_file_directive "$W/fd" >/dev/null; echo $? )"
    expect_eq "a scope emptied with its joined form set to words refuses the tree" "$R1" 0
    R1="$( SOURCE_SCOPE=("nowhere/"); SOURCE_SCOPE_JOINED="nowhere/"; _seal_file_directive "$W/fd" >/dev/null; echo $? )"
    expect_eq "a scope that names no directory of the tree refuses it" "$R1" 0
    pair "FILE rule: a scope naming no directory of the tree against the real one" "$R1" "$R2"
    # the forms of the directive: a name joined to its quote, a local label before it, no label, other case; and the
    # look-alikes that are not one (a longer name, the word inside a string, a comment, a { } block)
    # The tree holds files of every name the cases give beside the source, so a refusal of such a name is the rule's and not
    # the absence of the file; ok.dat, the one a directive may name, is a regular file the digest reads. An optional fourth
    # word is the letter of the rule that must refuse the line.
    # The refusing rule is pinned as the second line's own head ("rule x:"), so a case cannot pass by another rule's refusal.
    # FILE_SRC is the name of the source the line is put in (a.spin2 unless a case says another).
    FILE_SRC="a.spin2"
    file_case() {   # file_case <title> <expected: found|clear> <the line(s)> [<rule letter>]
        rm -rf "$W/fd2"
        mkdir -p "$W/fd2/src/UTILS"
        for fcf in ok.dat x.bin x.lst x.map X.BIN x.Lst X.MAP; do printf 'data\n' > "$W/fd2/src/UTILS/$fcf"; done
        printf 'DAT\n%s\n' "$3" > "$W/fd2/src/UTILS/$FILE_SRC"
        FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
        expect_eq "_seal_file_directive: $1" "$([ "$FR" -eq 0 ] && echo found || echo clear)" "$2"
        if [[ -n "${4:-}" ]]; then expect_eq "  refused by rule $4 and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule $4:"; fi
        FILE_LAST="$FR"
    }
    # the one form: an optional label, FILE in any case, blanks, one double-quoted plain name, optional blanks and a comment
    file_case "FILE of an existing digested file beside the source" clear '    pat   FILE "ok.dat"'; R3="$FILE_LAST"
    file_case "a label in the first column" clear 'pat FILE "ok.dat"'
    file_case "no label" clear '    FILE "ok.dat"'
    file_case "a local label with a dot" clear '.blob   file "ok.dat"'
    file_case "lower and mixed case, blanks after" clear '    pat   fIlE   "ok.dat"   '
    file_case "a ' comment after it (even one that says x.bin)" clear "    pat FILE \"ok.dat\" ' not file \"x.bin\""
    file_case "a { } comment after it" clear '    pat FILE "ok.dat" { x.bin }'
    file_case "the line continued with ... before the name (joined, then judged)" clear "$(printf '    pat FILE ...\n"ok.dat"')"
    file_case "what follows a ... on its line is dropped, as pnut-ts drops it" clear '    pat FILE "ok.dat" ... FILE "x.bin"'
    # every other line that holds the word FILE is refused by rule e: nothing but the one form is read
    file_case "no blank between FILE and the quote" found '    pat FILE"ok.dat"' e; R1="$FILE_LAST"
    file_case "file\"x\" with a label and no blank" found '    blob  file"x.bin"' e
    file_case "a local label joined to the word by a dot" found '    .file "x.bin"' e
    file_case "after another statement on the line" found '    long 0 : FILE "ok.dat"' e
    file_case "an allowed FILE and a refused one on the line" found '    file "ok.dat" : file "x.map"' e
    file_case "a second operand: the string split in two by a comma (names x.bin)" found '    pat FILE "x.b", "in"' e
    file_case "a string and a hex character (names x.bin)" found '    pat FILE "x.bi", $6E' e
    file_case "all numbers, one character each (names x.bin)" found '    pat FILE 120,46,98,105,110' e
    file_case "a CON symbol for the name" found '    pat FILE NAME_OF_THE_FILE' e
    file_case "a name and a second name" found '    pat FILE "ok.dat", "ok.dat"' e
    file_case "an unterminated quote" found '    pat FILE "ok.dat' e
    file_case "the word FILE alone" found '    pat FILE' e
    file_case "two FILE words with the first as the label" found '    file FILE "ok.dat"' e
    file_case "a continuation that brings in a second operand" found "$(printf '    pat FILE "ok.dat" ...\n, "in"')" e
    file_case "a comment between FILE and the name is not a name" found '    pat FILE { c } , "x.bin"' e
    # a FILE that is split across lines is joined before it is judged, so the name it spells is judged
    file_case "a continuation line, then the name x.bin" found "$(printf '    pat FILE ...\n"x.bin"')" a
    file_case "two continuation lines, one of them only ..." found "$(printf '    pat FILE ...\n  ...\n"x.bin"')" a
    file_case "a comment closed before the name does not hide it" found "$(printf '    pat FILE ... { c }\n   "x.bin"')" a
    # the comment rules are pnut-ts's: a doc comment {{ }} ends at the first }} and nothing in it nests; { } nests
    file_case "a lone { in a doc comment, then a refused FILE" found "$(printf '{{ a lone brace { in a doc comment }}\n    b FILE "x.bin"')" a
    file_case "a lone { in a doc comment that runs over lines" found "$(printf '{{ a lone brace {\n  more }}\n    b FILE "x.bin"')" a
    file_case "a doc comment that holds { } pairs and a lone }" found "$(printf '{{ { } } }}\n    b FILE "x.bin"')" a
    file_case "a single } does not close a doc comment: the FILE is inside it" clear "$(printf '{{ x }\n    b FILE "x.bin"\n}}')"
    file_case "a { } comment nests: a FILE inside the outer one is a comment" clear "$(printf '{ one { two }\n    b FILE "x.bin"\n}')"
    file_case "a { } comment closes at its own depth: the FILE after it is code" found "$(printf '{ one { two } three }\n    b FILE "x.bin"')" a
    file_case "a { in a string is no comment" found "$(printf '    s := "{"\n    b FILE "x.bin"')" a
    file_case "a comment between FILE and the quote leaves a blank, not a joined name" found '    b FILE{ c }"x.bin"' a
    file_case "code after a comment on the line" found '    { c } b FILE "x.bin"' a
    # the names that the digest does not read: a suffix it leaves out, in any case
    file_case "FILE \"x.bin\"" found '    b file "x.bin"' a; R4="$FILE_LAST"
    file_case "FILE \"x.lst\"" found '    b file "x.lst"' a
    file_case "FILE \"x.map\"" found '    b file "x.map"' a
    file_case "FILE \"X.BIN\"" found '    b file "X.BIN"' a
    file_case "FILE \"x.Lst\"" found '    b file "x.Lst"' a
    file_case "FILE \"X.MAP\"" found '    b file "X.MAP"' a
    # the names that are not plain: rule b
    file_case "FILE \"../x\"" found '    b file "../x"' b; R5="$FILE_LAST"
    file_case "FILE \"..\"" found '    b file ".."' b
    file_case "FILE \"a/../x\"" found '    b file "a/../x"' b
    file_case "FILE \"/abs\"" found '    b file "/abs"' b
    file_case "FILE \"/abs/ok.dat\"" found '    b file "/abs/ok.dat"' b
    file_case "FILE \"a\\b\"" found '    b file "a\b"' b
    file_case "FILE \"sub/ok.dat\" (a directory part is not resolved)" found '    b file "sub/ok.dat"' b
    file_case "FILE \".hidden\"" found '    b file ".hidden"' b
    file_case "FILE \"-x\"" found '    b file "-x"' b
    file_case "FILE \"a b\"" found '    b file "a b"' b
    file_case "FILE \"ok.dat:x\"" found '    b file "ok.dat:x"' b
    file_case "FILE \"ok*\"" found '    b file "ok*"' b
    # the names that name no regular file beside the source: rule c
    file_case "FILE of a name that does not exist" found '    b file "missing.dat"' c; R6="$FILE_LAST"
    # a name that cannot be read: rule d
    file_case "an empty name" found '    b file ""' d
    file_case "a tab in the name" found "$(printf '    b file "ok\tdat"')" d
    pair "FILE directive: an existing digested file against x.bin" "$R4" "$R3"
    pair "FILE directive: ../x against an existing digested file" "$R5" "$R3"
    pair "FILE directive: a missing file against an existing digested file" "$R6" "$R3"
    pair "FILE directive: a name with no blank before its quote against the one form" "$R1" "$R3"
    # rule c: a directory of the name is not a regular file; the directory is the including source's, so a file of another
    # directory of src/ is not beside it
    file_case "FILE of a name that is a directory" found '    b file "adir.dat"' c
    mkdir -p "$W/fd2/src/UTILS/adir.dat" "$W/fd2/src/other"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a directory named like the file is not a regular file beside the source" "$FR" 0
    expect_eq "  refused by rule c and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule c:"
    rm -rf "$W/fd2"
    mkdir -p "$W/fd2/src/UTILS" "$W/fd2/src/other"
    printf 'data\n' > "$W/fd2/src/other/only_there.dat"
    printf 'DAT\n    b file "only_there.dat"\n' > "$W/fd2/src/UTILS/a.spin2"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a file of another directory of src/ is not beside the source" "$FR" 0
    expect_eq "  refused by rule c and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule c:"
    # the name is resolved beside the source holding the directive, wherever that is in src/ (and unique)
    printf 'DAT\n    long 0\n' > "$W/fd2/src/UTILS/a.spin2"
    printf 'DAT\n    b file "only_there.dat"\n' > "$W/fd2/src/other/c.spin2"
    _seal_file_directive "$W/fd2" >/dev/null; FR=$?
    expect_eq "_seal_file_directive: a file beside the source that holds the directive is allowed in another directory" "$FR" 1
    # rule f: the name must be the only entry of its name (in any case) under the source scope and tools/lib/, whichever
    # folder pnut-ts searches, so a second file of the name anywhere in them refuses the directive
    printf 'data\n' > "$W/fd2/src/UTILS/only_there.dat"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a second file of the same name in another directory of src/ is refused" "$FR" 0
    expect_eq "  refused by rule f and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule f:"
    rm -f "$W/fd2/src/UTILS/only_there.dat"
    printf 'data\n' > "$W/fd2/src/UTILS/ONLY_There.DAT"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: the same name in another case is another file of that name (refused)" "$FR" 0
    expect_eq "  refused by rule f and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule f:"
    rm -f "$W/fd2/src/UTILS/ONLY_There.DAT"
    mkdir -p "$W/fd2/diagnostic-tests"
    printf 'data\n' > "$W/fd2/diagnostic-tests/only_there.dat"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: the same name in diagnostic-tests/ is refused" "$FR" 0
    expect_eq "  refused by rule f and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule f:"
    rm -f "$W/fd2/diagnostic-tests/only_there.dat"
    mkdir -p "$W/fd2/tools/lib"
    printf 'data\n' > "$W/fd2/tools/lib/only_there.dat"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: the same name in tools/lib/ (pnut-ts searches ./lib) is refused" "$FR" 0
    expect_eq "  refused by rule f and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule f:"
    rm -f "$W/fd2/tools/lib/only_there.dat"
    _seal_file_directive "$W/fd2" >/dev/null; FR=$?
    expect_eq "_seal_file_directive: the same tree with the one file is allowed again" "$FR" 1
    # a source in diagnostic-tests/ is read too, and the data file beside it is allowed when it is the only one
    printf 'DAT\n    b file "x.bin"\n' > "$W/fd2/diagnostic-tests/d.spin2"
    printf 'data\n' > "$W/fd2/diagnostic-tests/x.bin"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a refused FILE in a source of diagnostic-tests/ is found" "$FR" 0
    expect_has "  and it names that source" "$FOUT" "diagnostic-tests/d.spin2: b file \"x.bin\""
    printf 'DAT\n    b file "d.dat"\n' > "$W/fd2/diagnostic-tests/d.spin2"
    printf 'data\n' > "$W/fd2/diagnostic-tests/d.dat"
    _seal_file_directive "$W/fd2" >/dev/null; FR=$?
    expect_eq "_seal_file_directive: an allowed FILE beside a source of diagnostic-tests/ is clear" "$FR" 1
    # rule g: a symbolic link in the tree is refused whole, whatever the directive says (even none)
    printf 'DAT\n    long 0\n' > "$W/fd2/diagnostic-tests/d.spin2"
    ln -s ok.dat "$W/fd2/src/UTILS/lnk.dat"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a symbolic link in src/ is refused though no source holds a FILE directive" "$FR" 0
    expect_eq "  refused by rule g and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule g:"
    expect_has "  naming the link" "$FOUT" "src/UTILS/lnk.dat: a symbolic link"
    rm -f "$W/fd2/src/UTILS/lnk.dat"
    mkdir -p "$W/linktarget"
    ln -s "$W/linktarget" "$W/fd2/diagnostic-tests/lnkdir"
    FOUT="$(_seal_file_directive "$W/fd2")"; FR=$?
    expect_eq "_seal_file_directive: a symbolic link to a directory in diagnostic-tests/ is refused" "$FR" 0
    expect_eq "  refused by rule g and no other" "$(printf '%s\n' "$FOUT" | sed -n 2p | cut -c1-7)" "rule g:"
    rm -f "$W/fd2/diagnostic-tests/lnkdir"
    _seal_file_directive "$W/fd2" >/dev/null; FR=$?
    pair "FILE directive: a symbolic link against none" 0 "$FR"
    # B4: a source is any name ending in .spin2 or .spin in any case (pnut-ts: toLowerCase().endsWith)
    rm -rf "$W/fd2"
    FILE_SRC="a.SPIN2"
    file_case "a source whose suffix is in upper case is read" found '    b file "x.bin"' a; R1="$FILE_LAST"
    FILE_SRC="a.Spin"
    file_case "a source ending in .Spin is read" found '    b file "x.bin"' a
    FILE_SRC="a.spin2"
    file_case "the same line in a.spin2" found '    b file "x.bin"' a
    FILE_SRC="a.txt"
    file_case "the same line in a file that is no source is not read" clear '    b file "x.bin"'; R2="$FILE_LAST"
    FILE_SRC="a.spin2"
    pair "FILE directive: a source in a .txt against one in a .SPIN2" "$R1" "$R2"
    file_case "a longer name that ends in file is not it" clear '    myfile "x"'; R2="$FILE_LAST"
    file_case "a longer name that begins with file is not it" clear '    filename "x"'
    file_case "the word inside a string is not it" clear '    debug("open file ", z)'
    file_case "the word before a string's closing quote is not it" clear '    s := "a file"'
    file_case "a comment is not read" clear "    long 0 ' file \"x.bin\""
    pair "FILE directive: file\"x\" against myfile \"x\"" "$R1" "$R2"
    rm -rf "$W/fd2"
    # the release tree holds the logger probe, whose one FILE directive names a data file beside it (the form the seal allows):
    # the tree is made by release_tree.sh and accepted by the seal's check with it in
    expect_eq "the release tree of the tag holds the logger probe's FILE directive" "$(_seal_code_lines "$RT1/src/regression-tests/apparatus/RT_apparatus_logger.spin2" | grep -ciE '^[[:space:]]*pattern[[:space:]]+FILE[[:space:]]+"RT_apparatus_logger.pattern"$' || true)" 1
    expect_eq "and the data file beside it" "$([ -f "$RT1/src/regression-tests/apparatus/RT_apparatus_logger.pattern" ] && echo there || echo gone)" there
    _seal_file_directive "$RT1" >/dev/null; R2=$?
    expect_eq "the tree's one FILE directive (the allowed form, a unique file beside its source) is clear" "$R2" 1
    seal_release_check "$P" "$RC1" live; R3=$?
    expect_eq "seal_release_check accepts the release tree with that FILE directive in it" "$R3" 0
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R4=$?
    expect_eq "release_tree.sh finds the tree with that FILE directive in it made" "$R4" 0
    cp "$RT1/src/UTILS/SD_card_identify.spin2" "$W/ident.keep"
    printf 'DAT\n    blob  file "x.bin"\n' >> "$RT1/src/UTILS/SD_card_identify.spin2"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    cp "$W/ident.keep" "$RT1/src/UTILS/SD_card_identify.spin2"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "a release tree with a FILE directive in src/ is refused by the seal's check" "$R1" 1
    expect_has "that refusal names the directive, the file and the rule" "$WHY1" "$RT1 holds a FILE directive or a symbolic link the seal cannot vouch for (src/UTILS/SD_card_identify.spin2: blob  file \"x.bin\"; rule a: the name ends in .bin, a suffix the digest leaves out (*.bin, *.lst, *.map), so the file would be pulled into the program unread): a tree with one is not sealed"
    expect_eq "and the tree as made is accepted" "$R2" 0
    pair "seal_release_check: a FILE directive against none" "$R1" "$R2"
    # a FILE in a form the seal does not read is refused too (a second operand names x.bin)
    printf 'DAT\n    blob  file "x.b", "in"\n' >> "$RT1/src/UTILS/SD_card_identify.spin2"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    cp "$W/ident.keep" "$RT1/src/UTILS/SD_card_identify.spin2"
    expect_eq "a release tree with a FILE directive of two operands is refused by the seal's check" "$R1" 1
    expect_has "that refusal names rule e" "$WHY1" "src/UTILS/SD_card_identify.spin2: blob  file \"x.b\", \"in\"; rule e: the line holds the word FILE and is not in the one form the seal reads"
    # a symbolic link in the tree is refused by the seal's check, and the tree as made is not
    ln -s SD_card_identify.spin2 "$RT1/src/UTILS/SD_link.spin2"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    rm -f "$RT1/src/UTILS/SD_link.spin2"
    expect_eq "a release tree with a symbolic link in src/ is refused by the seal's check" "$R1" 1
    expect_has "that refusal names the link and rule g" "$WHY1" "src/UTILS/SD_link.spin2: a symbolic link; rule g:"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "and the tree without it is accepted" "$R2" 0
    # the live tree a seal row is built from gets the same check (seal_add_check): a refused FILE directive, a form the seal does
    # not read, a symbolic link; the logger probe's allowed directive is in this tree already, and the row is let through with it
    LIVESRC="$P/src/UTILS/SD_card_identify.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R2=$?
    expect_eq "seal_add_check accepts a live source of a tree whose one FILE directive is allowed" "$R2" 0
    printf 'DAT\n    blob  file "x.bin"\n' > "$P/src/UTILS/SD_livefile.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R1=$?
    WHY1="${SEAL_WHY:-}"
    expect_eq "seal_add_check refuses a live source of a tree with a refused FILE directive in src/" "$R1" 1
    expect_has "that refusal names the directive and the rule, as the release check does" "$WHY1" "$P holds a FILE directive or a symbolic link the seal cannot vouch for (src/UTILS/SD_livefile.spin2: blob  file \"x.bin\"; rule a: the name ends in .bin, a suffix the digest leaves out (*.bin, *.lst, *.map), so the file would be pulled into the program unread): a tree with one is not sealed"
    printf 'DAT\n    blob  file "x.b", "in"\n' > "$P/src/UTILS/SD_livefile.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R3=$?
    expect_eq "so does a FILE directive in a form the seal does not read" "$R3" 1
    expect_has "  by rule e" "${SEAL_WHY:-}" "rule e:"
    rm -f "$P/src/UTILS/SD_livefile.spin2"
    mkdir -p "$P/diagnostic-tests"
    printf 'DAT\n    blob  file "x.lst"\n' > "$P/diagnostic-tests/SD_livefile.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R3=$?
    expect_eq "so does one in a source of diagnostic-tests/" "$R3" 1
    expect_has "  naming it" "${SEAL_WHY:-}" "diagnostic-tests/SD_livefile.spin2: blob  file \"x.lst\"; rule a:"
    rm -f "$P/diagnostic-tests/SD_livefile.spin2"
    ln -s SD_card_identify.spin2 "$P/src/UTILS/SD_livelink.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R3=$?
    expect_eq "so does a symbolic link in src/" "$R3" 1
    expect_has "  by rule g" "${SEAL_WHY:-}" "src/UTILS/SD_livelink.spin2: a symbolic link; rule g:"
    rm -f "$P/src/UTILS/SD_livelink.spin2"
    seal_add_check "$P" "$T/run_test.sh" "$LIVESRC" - >/dev/null; R2=$?
    expect_eq "and the tree without them is accepted again" "$R2" 0
    pair "seal_add_check: a live tree with a refused FILE directive against one without" "$R1" "$R2"
    # a tag whose commit holds one is not made into a tree (no tag list, so no pin: the FILE check alone refuses it)
    printf 'DAT\n    blob  file "x.bin"\n' > "$W/filedir.spin2"
    FDBLOB="$(gitc hash-object -w "$W/filedir.spin2")"
    FDTREE="$(GIT_INDEX_FILE="$W/fd.idx" gitc read-tree HEAD && GIT_INDEX_FILE="$W/fd.idx" gitc update-index --add --cacheinfo "100644,$FDBLOB,src/UTILS/SD_filedir.spin2" && GIT_INDEX_FILE="$W/fd.idx" gitc write-tree)"
    FDCOMMIT="$(gitc commit-tree "$FDTREE" -p HEAD -m "a source with a FILE directive")"
    gitc tag v1.6.5 "$FDCOMMIT"
    OUT="$("$T/release_tree.sh" v1.6.5 2>&1)"; R1=$?
    expect_eq "release_tree.sh refuses a tag whose src/ holds a FILE directive" "$R1" 1
    expect_has "and says so, with the file, the line and the rule" "$OUT" "release_tree: REFUSED -- v1.6.5's src/ holds a FILE directive or a symbolic link the seal cannot vouch for (src/UTILS/SD_filedir.spin2: blob  file \"x.bin\"; rule a: the name ends in .bin, a suffix the digest leaves out (*.bin, *.lst, *.map), so the file would be pulled into the program unread)"
    expect_eq "and leaves no tree and no working directory" "$(ls -d "$T"/logs/release-trees/v1.6.5 "$T"/logs/release-trees/.release-* 2>/dev/null | grep -c . || true)" 0
    # a FILE directive an edit of the tag writes into src/ is refused when the tree is made (v1.6.6: no sealable list, so no pin;
    # its one edit adds a refused directive to a source the tag holds)
    cp "$T/release_tree_edits.json" "$W/edits.keep"
    python3 -I -c 'import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["tags"]["v1.6.6"] = {"filebin": {"steps": [{"file": "src/UTILS/SD_comment_mention.spin2", "target": "placeholder, which only says", "replacement": "DAT\n    blob  FILE \"x.bin\"\n'"'"' placeholder, which only says"}]}}
json.dump(d, open(p, "w"), indent=2)' "$T/release_tree_edits.json"
    gitc tag v1.6.6
    OUT="$("$T/release_tree.sh" v1.6.6 2>&1)"; R1=$?
    cp "$W/edits.keep" "$T/release_tree_edits.json"
    expect_eq "release_tree.sh refuses a tag whose edit writes a FILE directive into src/" "$R1" 1
    expect_has "and says the edit did, with the file, the line and the rule" "$OUT" "release_tree: REFUSED -- the edits of v1.6.6 leave a FILE directive or a symbolic link the seal cannot vouch for in src/ (src/UTILS/SD_comment_mention.spin2: blob  FILE \"x.bin\"; rule a: the name ends in .bin, a suffix the digest leaves out (*.bin, *.lst, *.map), so the file would be pulled into the program unread)"
    expect_eq "and leaves no tree and no working directory for it" "$(ls -d "$T"/logs/release-trees/v1.6.6 "$T"/logs/release-trees/.release-* 2>/dev/null | grep -c . || true)" 0
    # the edit tool takes no step or listed program outside src/ (the tree's tools/ is this tree's, and the rebuild reads src/ only)
    mkdir -p "$W/edit_scope"
    cp "$T/release_tree_edit.py" "$W/edit_scope/"
    for bad in tools/run_test.sh src/../tools/run_test.sh ./src/a.spin2 /src/a.spin2 diagnostic-tests/a.spin2 src/; do
        printf '{"generators": {}, "tags": {"t": {"e": {"steps": [{"file": "%s", "target": "A", "replacement": "B"}]}}}}\n' "$bad" > "$W/edit_scope/release_tree_edits.json"
        python3 -I "$W/edit_scope/release_tree_edit.py" --edits-md5 t e >/dev/null 2>&1; R1=$?
        expect_eq "release_tree_edit.py refuses an edit whose file is [$bad], not a file under src/" "$R1" 1
    done
    printf '{"generators": {}, "tags": {"t": {"e": {"steps": [{"file": "src/a.spin2", "target": "A", "replacement": "B"}]}}}}\n' > "$W/edit_scope/release_tree_edits.json"
    python3 -I "$W/edit_scope/release_tree_edit.py" --edits-md5 t e >/dev/null 2>&1; R2=$?
    expect_eq "and accepts the same edit on src/a.spin2" "$R2" 0
    pair "release_tree_edit.py: a step outside src/ against one under it" "$R1" "$R2"
    mkdir -p "$W/edit_scope/tree/src" "$W/edit_scope/tree/tools"
    echo "A" > "$W/edit_scope/tree/tools/x.spin2"
    printf '{"generators": {}, "tags": {"t": {"e": {"steps": [{"file": "tools/x.spin2", "target": "A", "replacement": "B"}]}}}}\n' > "$W/edit_scope/release_tree_edits.json"
    python3 -I "$W/edit_scope/release_tree_edit.py" t "$W/edit_scope/tree" >/dev/null 2>&1; R1=$?
    expect_eq "release_tree_edit.py applies no edit to a file outside src/ (refused, the file is as it was)" "$R1$(cat "$W/edit_scope/tree/tools/x.spin2")" "1A"
    # the sealable list: its programs are under src/, and it pins a commit
    printf '{"generators": {}, "tags": {}, "sealable": {"t": {"programs": ["tools/a.spin2"], "guarded": "tools/a.spin2", "guard_object": "src/o.spin2", "commit": "%s"}}}\n' "$RSHA" > "$W/edit_scope/release_tree_edits.json"
    python3 -I "$W/edit_scope/release_tree_edit.py" --sealable t >/dev/null 2>&1; R1=$?
    printf '{"generators": {}, "tags": {}, "sealable": {"t": {"programs": ["src/a.spin2"], "guarded": "src/a.spin2", "guard_object": "src/o.spin2"}}}\n' > "$W/edit_scope/release_tree_edits.json"
    python3 -I "$W/edit_scope/release_tree_edit.py" --sealable t >/dev/null 2>&1; R3=$?
    printf '{"generators": {}, "tags": {}, "sealable": {"t": {"programs": ["src/a.spin2"], "guarded": "src/a.spin2", "guard_object": "src/o.spin2", "commit": "%s"}}}\n' "$RSHA" > "$W/edit_scope/release_tree_edits.json"
    python3 -I "$W/edit_scope/release_tree_edit.py" --sealable t >/dev/null 2>&1; R2=$?
    python3 -I "$W/edit_scope/release_tree_edit.py" --sealable nolist >/dev/null 2>&1; R4=$?
    expect_eq "a sealable list naming a program outside src/ is refused" "$R1" 1
    expect_eq "a sealable list that pins no commit is refused" "$R3" 1
    expect_eq "a list of src/ programs with a pinned commit is accepted" "$R2" 0
    expect_eq "a tag with no list is exit 3 (not the refusals' 1)" "$R4" 3
    pair "release_tree_edit.py: a list outside src/ against one under it" "$R1" "$R2"
    pair "release_tree_edit.py: a list with no pin against one with" "$R3" "$R2"
    # a known answer for the edits' md5: the text of this manifest's edit is the JSON below (sorted keys, "," and ":" and no other
    # white space, non-ASCII as \u escapes), whose md5 was taken with md5sum of that exact text and written here
    mkdir -p "$W/kat"
    cp "$T/release_tree_edit.py" "$W/kat/"
    printf '%s\n' '{"generators": {"G": {"positions": 2, "digits": "01", "per_digit": "d{p}{d}", "per_position": "p{p}"}, "UNUSED": {"positions": 1, "digits": "0", "per_digit": "x", "per_position": "y"}}, "tags": {"t1": {"e1": {"description": "ignored", "steps": [{"file": "src/a.spin2", "target": "A", "replacement": "B'"$(printf '\303\251')"'@G@"}]}, "e2": {"steps": [{"file": "src/b.spin2", "target": "C", "replacement": "D"}]}}}}' > "$W/kat/release_tree_edits.json"
    expect_eq "edits_md5 of one edit with a generator and a non-ASCII character is the known answer" "$(python3 -I "$W/kat/release_tree_edit.py" --edits-md5 t1 e1)" a19dd652bdeb98ca5798ec2d8e0acb7d
    expect_eq "edits_md5 of two edits (order as named) is the known answer" "$(python3 -I "$W/kat/release_tree_edit.py" --edits-md5 t1 e1 e2)" e321ca6a1860b71526fd1cd5aea22a6c
    expect_eq "edits_md5 of no edit is the known answer" "$(python3 -I "$W/kat/release_tree_edit.py" --edits-md5 t1)" 8f8155a76d6d9ab94645c84b4beaa4a8
    expect_eq "edits_md5 of the edits in the other order is another one" "$([ "$(python3 -I "$W/kat/release_tree_edit.py" --edits-md5 t1 e2 e1)" != "$(python3 -I "$W/kat/release_tree_edit.py" --edits-md5 t1 e1 e2)" ] && echo differs || echo same)" differs
    # the edit tool: an unusable manifest is exit 2, and a refused edit writes nothing
    mkdir -p "$W/edit_bad" "$W/edit_tree/src/UTILS"
    cp "$T/release_tree_edit.py" "$W/edit_bad/"; echo "{ not json" > "$W/edit_bad/release_tree_edits.json"
    python3 -I "$W/edit_bad/release_tree_edit.py" --list v1.6.1 >/dev/null 2>&1; R1=$?
    python3 -I "$T/release_tree_edit.py" --list v1.6.1 >/dev/null 2>&1; R2=$?
    expect_eq "release_tree_edit.py exits 2 on a manifest it cannot read" "$R1" 2
    pair "release_tree_edit.py: an unreadable manifest against a readable one" "$R1" "$R2"
    printf 'OBJ\n\n    sd   : "micro_sd_fat32_fs"\n' > "$W/edit_tree/src/UTILS/isp_format_utility.spin2"
    cp "$W/edit_tree/src/UTILS/isp_format_utility.spin2" "$W/edit_tree.keep"
    python3 -I "$T/release_tree_edit.py" v1.6.1 "$W/edit_tree" >/dev/null 2>&1; R1=$?
    expect_eq "release_tree_edit.py refuses an edit whose later step does not apply" "$R1" 1
    expect_eq "and writes nothing of the steps before it" "$(cmp -s "$W/edit_tree.keep" "$W/edit_tree/src/UTILS/isp_format_utility.spin2" && echo untouched || echo written)" untouched

    # bench_clock: each of the three programs takes its clock from -D RELEASE_CLK_250 or -D RELEASE_CLK_350. The stub
    # compiler preprocesses nothing, so pp_active reads a file as the preprocessor does for the directives these programs
    # use (#ifdef, #ifndef, #elseifdef, #else, #endif, #define, #error): the lines it keeps, or an error message and exit 1.
    pp_active() {   # pp_active <file> [<symbol>...]
        python3 -I -c '
import sys
path, defined = sys.argv[1], set(sys.argv[2:])
stack = []
out = []
def live():
    return all(s[1] for s in stack)
for line in open(path, encoding="utf-8").read().split("\n"):
    t = line.strip()
    if not t.startswith("#"):
        if live():
            out.append(line)
        continue
    words = t[1:].split()
    d = words[0] if words else ""
    if d in ("ifdef", "ifndef"):
        hit = (words[1] in defined) == (d == "ifdef")
        stack.append([hit, hit])
    elif d == "elseifdef":
        taken = stack[-1][0]
        hit = (not taken) and words[1] in defined
        stack[-1] = [taken or hit, hit]
    elif d == "else":
        stack[-1] = [True, not stack[-1][0]]
    elif d == "endif":
        stack.pop()
    elif d == "define" and live():
        defined.add(words[1])
    elif d == "error" and live():
        print("ERROR: " + t)
        sys.exit(1)
print("\n".join(out))' "$@"
    }
    clk_of() {   # clk_of <file> [<symbol>...]: the _CLKFREQ the preprocessor leaves in the file, or "refused" on an active #error
        local kept
        kept="$(pp_active "$@")" || { echo refused; return 0; }
        printf '%s\n' "$kept" | sed -n 's/^ *_CLKFREQ *= *\([0-9_]*\).*/\1/p' | tr -d _
    }
    for spec in SD_card_identify:350000000 SD_FAT32_audit:320000000 SD_format_card:270000000; do
        prog="${spec%%:*}"
        relclk="${spec#*:}"
        gitc show "v1.6.1:src/UTILS/$prog.spin2" > "$W/clk.tag"
        BCF="$RT1/src/UTILS/$prog.spin2"
        expect_eq "bench_clock: the tag's own $prog has the clock the release has" "$(clk_of "$W/clk.tag")" "$relclk"
        expect_eq "bench_clock: $prog with neither symbol keeps the release's clock" "$(clk_of "$BCF")" "$relclk"
        expect_eq "bench_clock: $prog with RELEASE_CLK_250 is 250 MHz" "$(clk_of "$BCF" RELEASE_CLK_250)" 250000000
        expect_eq "bench_clock: $prog with RELEASE_CLK_350 is 350 MHz" "$(clk_of "$BCF" RELEASE_CLK_350)" 350000000
        expect_eq "bench_clock: $prog with both symbols is refused by an #error" "$(clk_of "$BCF" RELEASE_CLK_250 RELEASE_CLK_350)" refused
        expect_has "bench_clock: and that #error says which symbols" "$(pp_active "$BCF" RELEASE_CLK_250 RELEASE_CLK_350)" "Only one of RELEASE_CLK_250 and RELEASE_CLK_350 may be defined"
        expect_eq "bench_clock: the tag's own $prog is not refused by a clock symbol it does not read" "$(clk_of "$W/clk.tag" RELEASE_CLK_250 RELEASE_CLK_350)" "$relclk"
        # with neither symbol the program is the release's own, apart from the preprocessor lines and the two comment lines
        pp_active "$W/clk.tag" | grep -v '^$' > "$W/clk.tag.kept"
        pp_active "$BCF" | grep -vF -e "' The bench build's clock:" -e "' neither symbol the program keeps" | grep -v '^$' > "$W/clk.tree.kept"
        expect_eq "bench_clock: $prog with neither symbol is the release's program apart from the preprocessor lines" "$(cmp -s "$W/clk.tag.kept" "$W/clk.tree.kept" && echo same || echo other)" same
    done
    # the edit's targets: each occurs once in its file of the tag, and a file where one does not is refused whole
    rm -rf "$W/clk_tree"; mkdir -p "$W/clk_tree/src/UTILS"
    for prog in SD_card_identify SD_FAT32_audit SD_format_card; do
        gitc show "v1.6.1:src/UTILS/$prog.spin2" > "$W/clk_tree/src/UTILS/$prog.spin2"
        cp "$W/clk_tree/src/UTILS/$prog.spin2" "$W/clk_tree/$prog.keep"
    done
    python3 -I "$T/release_tree_edit.py" v1.6.1 "$W/clk_tree" bench_clock >/dev/null 2>&1; R2=$?
    expect_eq "release_tree_edit.py applies bench_clock to the tag's three programs" "$R2" 0
    expect_eq "and the three are the files of the tree release_tree.sh made" "$(for prog in SD_card_identify SD_FAT32_audit SD_format_card; do cmp -s "$W/clk_tree/src/UTILS/$prog.spin2" "$RT1/src/UTILS/$prog.spin2" && echo same || echo other; done | tr '\n' ' ')" "same same same "
    for prog in SD_card_identify SD_FAT32_audit SD_format_card; do
        cp "$W/clk_tree/$prog.keep" "$W/clk_tree/src/UTILS/$prog.spin2"
    done
    grep -v '_CLKFREQ' "$W/clk_tree/SD_format_card.keep" > "$W/clk_tree/src/UTILS/SD_format_card.spin2"
    OUT="$(python3 -I "$T/release_tree_edit.py" v1.6.1 "$W/clk_tree" bench_clock 2>&1)"; R1=$?
    expect_eq "release_tree_edit.py refuses bench_clock when a target is not in its file" "$R1" 1
    expect_has "that refusal says the target occurs 0 times, in the file" "$OUT" "its target occurs 0 time(s) in src/UTILS/SD_format_card.spin2, not exactly once"
    expect_eq "and writes nothing to the programs before it" "$(for prog in SD_card_identify SD_FAT32_audit; do cmp -s "$W/clk_tree/$prog.keep" "$W/clk_tree/src/UTILS/$prog.spin2" && echo untouched || echo written; done | tr '\n' ' ')" "untouched untouched "
    cp "$W/clk_tree/SD_format_card.keep" "$W/clk_tree/src/UTILS/SD_format_card.spin2"
    { cat "$W/clk_tree/SD_FAT32_audit.keep"; grep '_CLKFREQ' "$W/clk_tree/SD_FAT32_audit.keep"; } > "$W/clk_tree/src/UTILS/SD_FAT32_audit.spin2"
    cp "$W/clk_tree/SD_card_identify.keep" "$W/clk_tree/src/UTILS/SD_card_identify.spin2"
    OUT="$(python3 -I "$T/release_tree_edit.py" v1.6.1 "$W/clk_tree" bench_clock 2>&1)"; R3=$?
    expect_eq "release_tree_edit.py refuses bench_clock when a target occurs twice in its file" "$R3" 1
    expect_has "that refusal says the target occurs 2 times, in the file" "$OUT" "its target occurs 2 time(s) in src/UTILS/SD_FAT32_audit.spin2, not exactly once"
    expect_eq "and writes nothing to the programs before it" "$(cmp -s "$W/clk_tree/SD_card_identify.keep" "$W/clk_tree/src/UTILS/SD_card_identify.spin2" && echo untouched || echo written)" untouched
    pair "release_tree_edit.py: bench_clock on a target found twice against once" "$R3" "$R2"

    RSEAL="$T/logs/seal/rel"
    seal_open "$RSEAL" "$P" || echo "    seal_open: ${SEAL_WHY:-}"
    RM="$RSEAL/manifest.tsv"
    rt_add_at() {   # rt_add_at <tree dir name> <path in the tree> <content> [<words>...]: seal_add of that source of that release tree
        local tree="$1" path="$2" content="$3"
        shift 3
        seal_add "$RSEAL" "$P" "$P/tools/logs/release-trees/${tree#release-}/tools/run_test.sh" "$P/tools/logs/release-trees/${tree#release-}/$path" "$content" "$@" >/dev/null
    }
    rt_add() {   # rt_add <tree dir name> <program> <content> [<words>...]: seal_add of that program of that release tree
        local tree="$1" prog="$2" content="$3"
        shift 3
        rt_add_at "$tree" "src/UTILS/$prog.spin2" "$content" "$@"
    }
    resign() {   # resign <tree dir>: the marker records the tree's files as they are now (a test's change to a tree stands alone)
        sed "s/^digest=.*/digest=$(seal_tree_digest "$1")/" "$1/.release-tree" > "$W/marker.resign" && cp "$W/marker.resign" "$1/.release-tree"
    }
    rt_add release-v1.6.1 SD_card_identify "$RC1"; R2=$?
    expect_eq "seal_add seals a release tree's program with the tree's content" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    seal_find "$RM" "$RREL/SD_card_identify.spin2" "" "$RC1"
    expect_eq "the row is found by its source, its -D set and its content" "$?" 0
    expect_eq "the row's content is the tag, its commit and the tree's edit" "$SEAL_CONTENT" "$RC1"
    seal_row_of_file "$RM" "$SEAL_FILE"
    expect_eq "the row is found by its file, whatever its content" "$?" 0
    seal_find "$RM" "$RREL/SD_card_identify.spin2" "" -
    expect_eq "the row is not found as one of the tree itself (content -)" "$?" 1
    seal_release_content "$P" "$RREL/SD_card_identify.spin2"; R1=$?
    expect_eq "seal_release_content gives the content the tree's marker holds" "$SEAL_REL_CONTENT" "$RC1"
    expect_eq "and succeeds" "$R1" 0
    # the build line records the sealed row's content: a source's build in the seal is the one command's own, from the tree
    expect_has "the build was made by the tree's own run_test.sh: its include paths are the tree's (-I ../ -I ./)" "$(grep -- ' -d -l ' "$STUB/pnut_calls.txt" | tail -1)" "-I ../ -I ./ "
    expect_has "and from the tree's source directory (the stub's arguments end in the program)" "$(grep -- ' -d -l ' "$STUB/pnut_calls.txt" | tail -1)" "SD_card_identify.spin2"
    expect_has "the row's .map compile took the same include paths, from the same directory" "$(grep -- ' --map ' "$STUB/pnut_calls.txt" | tail -1)" "-d --map -I ../ -I ./ -I ../DEMO/ -I ../regression-tests/ SD_card_identify.spin2"
    expect_eq "and left no .map beside the source" "$(ls "$RT1"/src/UTILS/*.map 2>/dev/null | grep -c . || true)" 0
    # this tree's run_test.sh, given the same source, reaches into this tree's src/: the paths differ, so the check above can fail
    ( cd "$T" && USE_CACHE=0 CACHE_VERIFY=0 ./run_test.sh "$RT1/src/UTILS/SD_card_identify.spin2" --build-only >/dev/null 2>&1 )
    expect_lacks "this tree's run_test.sh given the release source takes include paths that leave the release tree" "$(tail -1 "$STUB/pnut_calls.txt")" "-I ../ -I ./ "
    BEFORE="$(compiles)"
    seal_add "$RSEAL" "$P" "$T/run_test.sh" "$RT1/src/UTILS/SD_FAT32_audit.spin2" "$RC1" >/dev/null; R1=$?
    expect_eq "a release row built with this tree's run_test.sh is refused" "$R1" 1
    expect_has "that refusal names the tree's own run_test.sh" "${SEAL_WHY:-}" "built only by its tree's own tools/run_test.sh"
    expect_eq "and nothing was compiled" "$(compiles)" "$BEFORE"
    seal_add "$RSEAL" "$P" "$P/tools/logs/release-trees/v1.6.2/tools/run_test.sh" "$RT1/src/UTILS/SD_FAT32_audit.spin2" "$RC1" >/dev/null; R3=$?
    expect_eq "and so is one built with another release tree's run_test.sh" "$R3" 1
    rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_PINS_EXTERNAL; R2=$?
    expect_eq "the tree's own run_test.sh seals the same source" "$R2" 0
    pair "seal_add: this tree's run_test.sh against the release tree's own" "$R1" "$R2"
    # seed= is the seeded-fault trees' content: a release tree's source is sealed under tag=
    rt_add release-v1.6.1 SD_card_identify "seed=psn_guard"; R1=$?
    expect_eq "a release tree's source is refused seed= content" "$R1" 1
    expect_has "that refusal says the row is tag=" "${SEAL_WHY:-}" "not seed="
    pair "release content: seed= against tag=" "$R1" "$R2"
    OTHER8="$([ "${RSHA:0:1}" = 0 ] && echo 1 || echo 0)${RSHA:1:7}"
    rt_add release-v1.6.1 SD_card_identify "tag=v1.6.1@$OTHER8,seed=psn_guard"; R1=$?
    expect_eq "a row naming another commit than the tag's is refused" "$R1" 1
    pair "release content: another commit against the tag's own" "$R1" "$R2"
    rt_add release-v1.6.1 SD_card_identify "tag=v1.6.1@${RSHA:0:8}"; R1=$?
    expect_eq "a row that leaves out the tree's edit is refused" "$R1" 1
    expect_has "that refusal names the marker's edits" "${SEAL_WHY:-}" "records edits [psn_guard,bench_clock]"
    rt_add release-v1.6.1 SD_card_identify "tag=v1.6.1@${RSHA:0:8},seed=psn_guard"; R1=$?
    expect_eq "a row that names the first edit and leaves out the second is refused" "$R1" 1
    expect_has "that refusal names both the marker's edits and the row's" "${SEAL_WHY:-}" "records edits [psn_guard,bench_clock], and the row names [psn_guard]"
    rt_add release-v1.6.1 SD_card_identify "tag=v1.6.1@${RSHA:0:8},seed=bench_clock,psn_guard"; R1=$?
    expect_eq "a row that names the two edits in the other order is refused" "$R1" 1
    rt_add release-v1.6.1 SD_card_identify "$RC1,bogus"; R1=$?
    expect_eq "a row that names an edit the tree does not carry is refused" "$R1" 1
    rt_add release-v1.6.2 SD_card_identify "$RC1"; R1=$?
    expect_eq "a row whose source is in another release tree than its content names is refused" "$R1" 1
    rt_add release-v1.6.1 SD_FAT32_audit "$RC1"; R2=$?
    expect_eq "a second program of the tree is sealed" "$R2" 0

    # the marker is held to the tag at the seal and at the bench
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "seal_bench_check accepts a seal of release rows whose tree is the tag's" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    cp "$RT1/.release-tree" "$W/marker.keep"
    sed "s/^sha=.*/sha=$(printf '%040d' 5)/" "$W/marker.keep" > "$RT1/.release-tree"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_PINS_EXTERNAL; R3=$?
    WHY3="${SEAL_WHY:-}"
    cp "$W/marker.keep" "$RT1/.release-tree"
    expect_eq "seal_bench_check refuses a release tree whose marker commit is not the tag's" "$R1" 1
    expect_has "that refusal names the marker's commit" "$WHY1" "the tree is not the release"
    expect_eq "seal_add refuses to seal from a tree whose marker commit is not the tag's" "$R3" 1
    expect_has "that refusal names the marker's commit" "$WHY3" "the tree is not the release"
    pair "seal_bench_check: a marker of another commit against the tag's" "$R1" "$R2"
    mv "$RT1/.release-tree" "$W/marker.moved"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    cp "$W/marker.moved" "$RT1/.release-tree"
    expect_eq "seal_bench_check refuses a release row whose tree has no marker" "$R1" 1
    expect_has "that refusal says the tree has no marker" "$WHY1" "has no .release-tree marker"
    pair "seal_bench_check: no marker against a marker" "$R1" "$R2"
    # a marker cut short, with a key twice, or with a line that is not its own is not read as a marker
    bench_marker_case() {   # bench_marker_case <title> <the marker's text> <what the refusal names>
        printf '%s\n' "$2" > "$RT1/.release-tree"
        seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
        WHY1="${SEAL_WHY:-}"
        cp "$W/marker.keep" "$RT1/.release-tree"
        expect_eq "seal_bench_check refuses a marker $1" "$R1" 1
        expect_has "that refusal says so" "$WHY1" "$3"
        pair "seal_bench_check: a marker $1 against a whole one" "$R1" "$R2"
    }
    bench_marker_case "with no digest line (cut short)" "$(head -4 "$W/marker.keep")" "not a release-tree marker"
    bench_marker_case "with no edits_md5 line (a marker of the earlier form)" "$(grep -v '^edits_md5=' "$W/marker.keep")" "not a release-tree marker"
    bench_marker_case "with an upper-case edits_md5" "$(sed 's/^edits_md5=.*/edits_md5=ABCDEF0123456789ABCDEF0123456789/' "$W/marker.keep")" "not well formed"
    bench_marker_case "with its edits line twice" "$(cat "$W/marker.keep"; echo "edits=psn_guard")" "not a release-tree marker"
    bench_marker_case "with a line that is not its own" "$(cat "$W/marker.keep"; echo "extra=1")" "not a release-tree marker"
    bench_marker_case "with an upper-case digest" "$(sed 's/^digest=.*/digest=ABCDEF0123456789ABCDEF0123456789/' "$W/marker.keep")" "not well formed"
    bench_marker_case "with an upper-case commit" "$(sed "s/^sha=.*/sha=$(printf '%s' "$RSHA" | tr 'a-f' 'A-F')/" "$W/marker.keep")" "not well formed"
    # a row that disagrees with the tree's marker, which is itself unchanged
    OTHER8="$([ "${RSHA:0:1}" = 0 ] && echo 1 || echo 0)${RSHA:1:7}"
    sed "s/@${RSHA:0:8}/@$OTHER8/" "$RM" > "$W/m_sha8.tsv"
    seal_bench_check "$W/m_sha8.tsv" "$P" "$(mmd5 "$W/m_sha8.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses a row naming another commit than the tag's, with the marker unchanged" "$R1" 1
    expect_has "that refusal names both commits" "${SEAL_WHY:-}" "and the tag names"
    pair "seal_bench_check: a row of another commit against the tag's own" "$R1" "$R2"
    sed 's/,seed=psn_guard,bench_clock//' "$RM" > "$W/m_edits.tsv"
    seal_bench_check "$W/m_edits.tsv" "$P" "$(mmd5 "$W/m_edits.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses a row that leaves out the tree's edits, with the marker unchanged" "$R1" 1
    expect_has "that refusal names the marker's edits" "${SEAL_WHY:-}" "records edits [psn_guard,bench_clock]"
    pair "seal_bench_check: a row without the tree's edits against the tree's own" "$R1" "$R2"
    sed 's/,bench_clock//' "$RM" > "$W/m_edit1.tsv"
    seal_bench_check "$W/m_edit1.tsv" "$P" "$(mmd5 "$W/m_edit1.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses a row that leaves out the second of the tree's edits" "$R1" 1
    expect_has "that refusal names the marker's edits" "${SEAL_WHY:-}" "records edits [psn_guard,bench_clock]"
    pair "seal_bench_check: a row with one of the tree's edits against the tree's own" "$R1" "$R2"
    # upper-case hex in a row's content is not the tag's commit
    UP8="$(printf '%s' "${RSHA:0:8}" | tr 'a-f' 'A-F')"
    [ "$UP8" != "${RSHA:0:8}" ] || UP8=ABCDEF12
    seal_release_check "$P" "tag=v1.6.1@$UP8,seed=psn_guard"; R1=$?
    expect_eq "release content with an upper-case commit is refused" "$R1" 1
    expect_has "that refusal says the content is not well formed" "${SEAL_WHY:-}" "is not tag=<tag>@<8 hex digits>"
    # the tree's files are held to the marker's digest, at the bench and at the seal
    echo "' changed after the tree was made" >> "$RT1/src/UTILS/SD_FAT32_audit.spin2"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_INCLUDE_STACK_REPORT; R3=$?
    WHY3="${SEAL_WHY:-}"
    cp "$W/audit.made" "$RT1/src/UTILS/SD_FAT32_audit.spin2"
    expect_eq "seal_bench_check refuses a release tree with a changed source" "$R1" 1
    expect_has "that refusal names the digest" "$WHY1" "its marker records"
    expect_eq "seal_add seals nothing from a release tree with a changed source (any program of it)" "$R3" 1
    expect_has "that refusal names the digest" "$WHY3" "its marker records"
    pair "seal_bench_check: a changed source against the tree as made" "$R1" "$R2"
    echo "# changed" >> "$RT1/tools/lib_verdict.sh"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    cp "$T/lib_verdict.sh" "$RT1/tools/lib_verdict.sh"
    expect_eq "seal_bench_check refuses a release tree with a changed tools/ script" "$R1" 1
    pair "seal_bench_check: a changed tools/ script against the tree as made" "$R1" "$R2"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "and accepts the tree again once both are as made" "$R2" 0
    # a tree whose tools/ is a stale copy of this tree's (its marker re-made to match): the seal refuses it as a stale copy,
    # and the bench, which rebuilds the tree from the commit, refuses it too
    echo "# an older run_test.sh" >> "$RT1/tools/run_test.sh"
    resign "$RT1"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_INCLUDE_STACK_REPORT; R3=$?
    WHY3="${SEAL_WHY:-}"
    cp "$T/run_test.sh" "$RT1/tools/run_test.sh"; resign "$RT1"
    expect_eq "seal_bench_check refuses a re-made marker over other tools, which the digest alone passes" "$R1" 1
    expect_has "that refusal says the tree is not the tag's rebuilt tree and names the file" "$WHY1" "is not the tree the tag v1.6.1@${RSHA:0:8}"
    expect_has "and names the script that differs" "$WHY1" "tools/run_test.sh"
    expect_eq "seal_add refuses a release tree whose tools/ is not this tree's" "$R3" 1
    expect_has "that refusal calls the tree a stale copy" "$WHY3" "is a stale copy"
    cmp -s "$W/marker.keep" "$RT1/.release-tree"; R4=$?
    expect_eq "the marker is back as it was made" "$R4" 0
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_INCLUDE_STACK_REPORT; R2=$?
    expect_eq "and the tree is sealed from again once its tools/ are this tree's" "$R2" 0
    pair "seal_add: a stale tools/ copy against the tree's own" "$R3" "$R2"
    # a hand-made tree with a hand-written marker that matches it (digest and all) is not the tag's tree: the seal rebuilds
    # the tree from the commit and the edits, and a source that is not the tag's is found whatever the marker says
    echo "' a line the tag does not have" >> "$RT1/src/UTILS/SD_card_identify.spin2"
    resign "$RT1"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R3=$?
    WHY3="${SEAL_WHY:-}"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT; R4=$?
    WHY4="${SEAL_WHY:-}"
    cp "$W/ident.made" "$RT1/src/UTILS/SD_card_identify.spin2"
    cp "$W/marker.keep" "$RT1/.release-tree"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "a hand-made tree with a matching hand-written marker is refused by the seal's check" "$R1" 1
    expect_has "that refusal names the file that is not the tag's" "$WHY1" "src/UTILS/SD_card_identify.spin2"
    expect_has "and says the tree is not the tag's" "$WHY1" "is not the tree the tag"
    expect_eq "and by the bench's check" "$R3" 1
    expect_has "that refusal is the same" "$WHY3" "is not the tree the tag"
    expect_eq "and nothing is sealed from it" "$R4" 1
    expect_eq "the tree as made is accepted" "$R2" 0
    pair "seal_release_check: a hand-made tree against the tag's own" "$R1" "$R2"
    # the rebuild takes the commit and the edits from the marker, from a temporary directory it removes however it ends
    mkdir -p "$W/rb_tmp"
    TMPDIR="$W/rb_tmp" _seal_rebuild "$P" v1.6.1 "$RSHA" psn_guard,bench_clock "$RT1" > "$W/rb_ok.txt"
    TMPDIR="$W/rb_tmp" _seal_rebuild "$P" v1.6.1 "$RSHA" psn_guard "$RT1" > "$W/rb_one.txt"
    TMPDIR="$W/rb_tmp" _seal_rebuild "$P" v1.6.1 "$RSHA" bogus "$RT1" > "$W/rb_bad.txt"
    expect_eq "the rebuild of the tag's edits gives the digest of the tree as made" "$(sed -n '1s/^digest //p' "$W/rb_ok.txt")" "$(sed -n 's/^digest=//p' "$RT1/.release-tree")"
    expect_eq "the rebuild of the first edit alone is another tree" "$([ "$(sed -n '1s/^digest //p' "$W/rb_one.txt")" != "$(sed -n '1s/^digest //p' "$W/rb_ok.txt")" ] && echo differs || echo same)" differs
    expect_has "the rebuild of an edit the tag does not carry gives an error" "$(cat "$W/rb_bad.txt")" "error the edits bogus of v1.6.1 do not apply"
    expect_eq "neither leaves its temporary directory" "$(ls "$W/rb_tmp" | grep -c . || true)" 0
    # edit text that changed after the tree was made is not the text the marker records
    cp "$T/release_tree_edits.json" "$W/edits.keep"
    python3 -I -c 'import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["tags"]["v1.6.1"]["psn_guard"]["steps"][0]["replacement"] += "\n"
json.dump(d, open(p, "w"), indent=2)' "$T/release_tree_edits.json"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    "$T/release_tree.sh" v1.6.1 >/dev/null 2>&1; R3=$?
    cp "$W/edits.keep" "$T/release_tree_edits.json"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "a tree made from older edit text is refused once the edits' text has changed" "$R1" 1
    expect_has "that refusal names the marker's edits_md5 and the text now" "$WHY1" "records edits_md5 [$REDM5]"
    expect_eq "release_tree.sh does not find such a tree made already" "$R3" 1
    expect_eq "the tree is accepted again once the text is as it was" "$R2" 0
    pair "seal_release_check: older edit text against the text the tree was made from" "$R1" "$R2"
    # a .DS_Store a Finder leaves in the tree changes its digest, and the refusal names it
    : > "$RT1/src/UTILS/.DS_Store"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    rm -f "$RT1/src/UTILS/.DS_Store"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "a .DS_Store in the tree is refused (fail closed)" "$R1" 1
    expect_has "and the refusal names the file" "$WHY1" "src/UTILS/.DS_Store"
    expect_eq "the tree without it is accepted" "$R2" 0
    pair "seal_bench_check: a .DS_Store in the tree against none" "$R1" "$R2"
    # the tag-name check and the path check, each alone: a marker of the right commit and edits that names another tag
    # (v1.6.2 names the commit v1.6.1 does), and a source of another release tree under content that is itself good
    sed 's/^tag=.*/tag=v1.6.2/' "$W/marker.keep" > "$RT1/.release-tree"
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_release_content "$P" "$RREL/SD_card_identify.spin2"; R3=$?
    WHY3="${SEAL_WHY:-}"
    cp "$W/marker.keep" "$RT1/.release-tree"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "seal_release_check refuses a marker that names another tag, whose commit and edits are the row's" "$R1" 1
    expect_has "that refusal is the tag name's" "$WHY1" "names tag [v1.6.2], and the row names v1.6.1"
    expect_eq "seal_release_content refuses it too" "$R3" 1
    expect_has "that refusal is the tag name's" "$WHY3" "names tag [v1.6.2], and"
    pair "seal_release_check: a marker naming another tag against the row's own" "$R1" "$R2"
    rt_add release-v1.6.2 SD_card_identify "$RC1" -D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "a source of another release tree is refused though its content is the first tree's and good" "$R1" 1
    expect_has "that refusal is the path's" "$WHY1" "is not a source of the release tree"
    pair "release path: another tree's source against the content's own tree" "$R1" "$R2"
    gitc tag -f v1.6.1 "$RSHA~1" >/dev/null
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    gitc tag -f v1.6.1 "$RSHA" >/dev/null
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "seal_bench_check refuses a release row once its tag names another commit" "$R1" 1
    expect_has "that refusal says the tag names another commit now" "$WHY1" "the tag v1.6.1 names"
    expect_eq "and accepts it again when the tag names the commit the tree was made from" "$R2" 0
    pair "seal_bench_check: a moved tag against the tag in place" "$R1" "$R2"
    expect_has "that refusal is the pin's: the manifest pins the commit the tag was made at" "$WHY1" "pins it to $RSHA"
    # the pin is in the tracked manifest: a moved tag is refused at the seal, at the tree's making and (above) at the bench
    gitc tag -f v1.6.1 "$RSHA~1" >/dev/null
    seal_release_check "$P" "$RC1" live; R1=$?
    WHY1="${SEAL_WHY:-}"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT -D SD_ASSERT_PROBE; R3=$?
    WHY3="${SEAL_WHY:-}"
    OUT="$("$T/release_tree.sh" v1.6.1 2>&1)"; R4=$?
    gitc tag -f v1.6.1 "$RSHA" >/dev/null
    seal_release_check "$P" "$RC1" live; R2=$?
    expect_eq "seal_release_check refuses a release row once its tag is moved" "$R1" 1
    expect_has "that refusal names the pin" "$WHY1" "pins it to $RSHA"
    expect_eq "seal_add seals nothing from a moved tag's tree" "$R3" 1
    expect_has "that refusal names the pin" "$WHY3" "pins it to $RSHA"
    expect_eq "release_tree.sh does not find a moved tag's tree made already" "$R4" 1
    expect_has "and its refusal names the pin" "$OUT" "pins it to $RSHA"
    expect_eq "the tag back at the pinned commit is accepted" "$R2" 0
    pair "seal_release_check: a moved tag against the tag in place" "$R1" "$R2"
    # at the tree's making, from nothing: no tree is made for a moved tag
    rm -rf "$RT2"
    gitc tag -f v1.6.2 "$RSHA~1" >/dev/null
    OUT="$("$T/release_tree.sh" v1.6.2 2>&1)"; R1=$?
    gitc tag -f v1.6.2 "$RSHA" >/dev/null
    expect_eq "release_tree.sh makes no tree of a moved tag" "$R1" 1
    expect_has "and says the pin" "$OUT" "pins it to $RSHA"
    expect_eq "and leaves no tree and no working directory" "$(ls -d "$RT2" "$T"/logs/release-trees/.release-* 2>/dev/null | grep -c . || true)" 0
    "$T/release_tree.sh" v1.6.2 >/dev/null 2>&1; R2=$?
    expect_eq "the tag at the pinned commit is made into a tree" "$R2" 0
    pair "release_tree.sh: a moved tag against the pinned one" "$R1" "$R2"
    # a list that pins another commit than the tag names refuses the tag with nothing moved
    cp "$T/release_tree_edits.json" "$W/edits.pin.keep"
    python3 -I -c 'import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["sealable"]["v1.6.1"]["commit"] = "0" * 40
json.dump(d, open(p, "w"), indent=2)' "$T/release_tree_edits.json"
    seal_release_check "$P" "$RC1" live; R1=$?
    cp "$W/edits.pin.keep" "$T/release_tree_edits.json"
    expect_eq "a manifest that pins another commit than the tag names refuses the tree" "$R1" 1
    expect_has "that refusal names both" "${SEAL_WHY:-}" "pins it to 0000000000000000000000000000000000000000"

    # a release tree's formatter is never sealed without the card-identity refusal
    FMT_W="-D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0 -D FORMAT_PSN_1_0 -D FORMAT_PSN_2_0 -D FORMAT_PSN_3_0 -D FORMAT_PSN_4_0 -D FORMAT_PSN_5_F -D FORMAT_PSN_6_1 -D FORMAT_PSN_7_4"
    # shellcheck disable=SC2086
    rt_add release-v1.6.2 SD_format_card "$RC2" $FMT_W; R1=$?
    expect_eq "a release formatter from a tree without the guard edit is refused" "$R1" 1
    expect_has "that refusal names the edit" "${SEAL_WHY:-}" "psn_guard"
    # shellcheck disable=SC2086
    rt_add release-v1.6.2 SD_format_card "$RC2,seed=psn_guard" $FMT_W; R3=$?
    expect_eq "and so is one whose content claims an edit its tree does not carry" "$R3" 1
    # The formatter object's own reading, case by case: each case writes a changed copy of the object the edit made to
    # $W/fmtutil.case, and _seal_formatter_check (the check seal_add makes of the tree's object) reads it. A tree whose
    # object is changed is also refused by the rebuild, so the cases read the copy and not the tree.
    FMTF="$RT1/src/UTILS/isp_format_utility.spin2"
    cp "$FMTF" "$W/fmtutil.keep"
    FMTREL="$RREL/SD_format_card.spin2"
    FMTC="$W/fmtutil.case"
    _seal_formatter_check "$W/fmtutil.keep" "$FMTREL"; RFC=$?
    expect_eq "_seal_formatter_check accepts the object the edit made" "$RFC" 0
    [ "$RFC" -eq 0 ] || echo "    _seal_formatter_check: ${SEAL_WHY:-}"
    fmt_refused() {   # fmt_refused <title> <what the refusal names>: the check of the object a case wrote to $FMTC
        _seal_formatter_check "$FMTC" "$FMTREL"; R4=$?
        WHY4="${SEAL_WHY:-}"
        expect_eq "a release formatter $1 is refused" "$R4" 1
        expect_has "that refusal says what is missing" "$WHY4" "$2"
        pair "release formatter: $1 against the object as the edit made it" "$R4" "$RFC"
    }
    # the first block of a method, as the edit placed it
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { c = 1 } c { print } c && $0 == "#endif" { c = 0; d = 1 }' "$W/fmtutil.keep" > "$W/fmt.block"
    expect_eq "the block the cases move is the edit's five lines" "$(grep -c . "$W/fmt.block")" 5
    grep -vxF '        ok := cardPermitted()' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose tree does not call cardPermitted() in doFormat()" "does not call cardPermitted() between initCardOnly and the first write of doFormat()"
    R4A="$R4"
    grep -vxF '        ok := cardPermittedCog()' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose tree does not call cardPermittedCog() in doFormatCog()" "does not call cardPermittedCog() between initCardOnly and the first write of doFormatCog()"
    sed 's/^        ok := cardPermitted()$/        '"'"' ok := cardPermitted()/' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is a comment" "does not call cardPermitted() between"
    sed 's/^        ok := cardPermitted()$/        { ok := cardPermitted() }/' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is in a { } comment" "does not call cardPermitted() between"
    awk '$0 == "        ok := cardPermitted()" { held = 1; next } { print } $0 == "        ok := writeMBR()" && held { print "        ok := cardPermitted()"; held = 0 }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is after the first write" "does not call cardPermitted() between"
    awk '$0 == "        ok := cardPermittedCog()" { held = 1; next } { print } $0 == "        ok := writeMBR()" && held { print "        ok := cardPermittedCog()"; held = 0 }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermittedCog() is after the first write of doFormatCog()" "does not call cardPermittedCog() between initCardOnly and the first write of doFormatCog()"
    # the whole five-line block moved to just after the first write: the call is still the whole body of an if ok after
    # initCardOnly, inside one #ifdef the next line closes, and only its place against the write is wrong
    awk -v blk="$W/fmt.block" '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { s = 1; d = 1 } s { if ($0 == "#endif") s = 0; next } { print } m && d && !p && $0 == "        ok := writeMBR()" { while ((getline l < blk) > 0) print l; close(blk); p = 1 }' "$W/fmtutil.keep" > "$FMTC"
    expect_eq "the case's object holds the block after the first write of doFormat() (and not before it)" "$(awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && $0 == "        ok := writeMBR()" { w = NR } m && $0 == "        ok := cardPermitted()" { c = NR } END { print (w && c && c > w) ? "after" : "elsewhere" }' "$FMTC")" after
    fmt_refused "whose whole guard block is after the first write of doFormat()" "does not call cardPermitted() between"
    # string literals holding ' { and } near the guard are read as strings, not as a comment or a block: the object is accepted
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { d = 1; print "    debug(\"it\047s a { brace\")"; print "    debug(\"and a } brace, and a \047 quote\")" } { print }' "$W/fmtutil.keep" > "$FMTC"
    expect_eq "the case's object holds the two string lines before the guard" "$(grep -cE 'a \{ brace|and a \} brace' "$FMTC")" 2
    _seal_formatter_check "$FMTC" "$FMTREL"; R4=$?
    WHY4="${SEAL_WHY:-}"
    expect_eq "a release formatter with strings holding ' { and } before the guard is accepted (the strings are not comments)" "$R4" 0
    [ "$R4" -eq 0 ] || echo "    _seal_formatter_check: $WHY4"
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { d = 1; print "    brace := 1 { { {" } { print }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "with a { { { comment opened before the guard (the same braces outside a string)" "does not call cardPermitted() between"
    # the never-format refusal is counted per path: twice in the sync path and none in the cog path is not both paths
    awk 'index($0, "fifo.put(@\"FORMAT-REFUSED reason=never-format\")") { next } { print } index($0, "debug(\"FORMAT-REFUSED reason=never-format\")") { print }' "$W/fmtutil.keep" > "$FMTC"
    expect_eq "the case's object holds the reason string twice in all, in code" "$(_seal_code_lines "$FMTC" | grep -c 'FORMAT-REFUSED reason=never-format')" 2
    fmt_refused "whose never-format reason string is in the sync path twice and not in the cog path" "holds no never-format refusal in both paths"
    awk 'index($0, "debug(\"FORMAT-REFUSED reason=never-format\")") { next } { print } index($0, "fifo.put(@\"FORMAT-REFUSED reason=never-format\")") { print }' "$W/fmtutil.keep" > "$FMTC"
    expect_eq "the case's object holds the reason string twice in all, in code (the other way)" "$(_seal_code_lines "$FMTC" | grep -c 'FORMAT-REFUSED reason=never-format')" 2
    fmt_refused "whose never-format reason string is in the cog path twice and not in the sync path" "holds no never-format refusal in both paths"
    awk -v blk="$W/fmt.block" '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { s = 1; d = 1 } s { if ($0 == "#endif") s = 0; next } m && index($0, "sd.initCardOnly(") { while ((getline l < blk) > 0) print l; close(blk) } { print }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is before the real initCardOnly" "does not call cardPermitted() between"
    awk -v blk="$W/fmt.block" '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { s = 1; d = 1 } s { if ($0 == "#endif") s = 0; next } m && index($0, "sd.initCardOnly(") { print "    '"'"' ok := (sd.initCardOnly(pinCS, pinMOSI, pinMISO, pinSCK) >= 0)"; while ((getline l < blk) > 0) print l; close(blk) } { print }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call is before the real initCardOnly and after a commented one" "does not call cardPermitted() between"
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && $0 == "    ok := (sd.initCardOnly(pinCS, pinMOSI, pinMISO, pinSCK) >= 0)" { print "    '"'"' ok := (sd.initCardOnly(pinCS, pinMOSI, pinMISO, pinSCK) >= 0)"; next } { print }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose initCardOnly is a comment (the call follows no init)" "does not call cardPermitted() between"
    awk -v blk="$W/fmt.block" '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { s = 1; d = 1 } s { if ($0 == "#endif") s = 0; next } { print } /^PRI calculateParameters\(\)/ { while ((getline l < blk) > 0) print l; close(blk) }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is in another method" "does not call cardPermitted() between"
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } { if (m && $0 == "        ok := cardPermitted()" && prev == "    if ok") sub(/ok/, "false", prev); if (NR > 1) print prev; prev = $0 } END { print prev }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is under if false" "does not call cardPermitted() between"
    awk '/^(PUB|PRI) /{ m = ($2 == "doFormat()") } m && !d && $0 == "#ifdef FORMAT_EXPECT_CID" { d = 1; print "#ifndef FORMAT_EXPECT_CID"; next } { print }' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose call of cardPermitted() is under #ifndef" "does not call cardPermitted() between"
    sed 's/NEVER_FORMAT_PSN    = \$0000_0E2F/NEVER_FORMAT_PSN    = $0000_0E30/' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose never-format constant is another serial number" "does not define NEVER_FORMAT_PSN"
    sed "s/^\( *\)\(NEVER_FORMAT_PSN .*\)\$/\1' \2/" "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose never-format constant is a comment" "does not define NEVER_FORMAT_PSN"
    grep -vxF '    if guardPsn == NEVER_FORMAT_PSN' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose never-format comparison is dropped" "has no code line pair"
    sed 's/^    if guardPsn == NEVER_FORMAT_PSN$/    if guardPsn <> NEVER_FORMAT_PSN/' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose never-format comparison is inverted" "has no code line pair"
    sed "s/^\( *\)\(.*FORMAT-REFUSED reason=never-format.*\)\$/\1' \2/" "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose never-format reason string is only in comments" "holds no never-format refusal in both paths"
    sed "s/^\( *\)\(.*fifo.put(@\"FORMAT-REFUSED reason=never-format\").*\)\$/\1' \2/" "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose cog path has no never-format reason string in code" "holds no never-format refusal in both paths"
    sed 's/reason=never-format/reason=other/' "$W/fmtutil.keep" > "$FMTC"
    fmt_refused "whose tree's guard has no never-format refusal" "holds no never-format refusal"
    : > "$FMTC"
    fmt_refused "whose tree's formatter object is empty" "does not call cardPermitted()"
    # a tree whose object is changed and whose marker is re-made over the change is refused by the rebuild as well
    grep -vxF '        ok := cardPermittedCog()' "$W/fmtutil.keep" > "$FMTF"
    resign "$RT1"
    # shellcheck disable=SC2086
    rt_add release-v1.6.1 SD_format_card "$RC1" $FMT_W; R4=$?
    WHY4="${SEAL_WHY:-}"
    cp "$W/fmtutil.keep" "$FMTF"; cp "$W/marker.keep" "$RT1/.release-tree"
    expect_eq "a release tree whose formatter object lost its guard call, marker re-made over it, is refused at the seal" "$R4" 1
    expect_has "that refusal is the rebuild's, naming the object" "$WHY4" "src/UTILS/isp_format_utility.spin2"
    expect_eq "the object is back as the edit made it" "$(cmp -s "$W/fmtutil.keep" "$FMTF" && echo same || echo other)" same
    # the formatter's build must carry the card refusal's symbols
    rt_add release-v1.6.1 SD_format_card "$RC1"; R3=$?
    expect_eq "a release formatter built without -D FORMAT_EXPECT_CID is refused" "$R3" 1
    expect_has "that refusal names the symbol" "${SEAL_WHY:-}" "-D FORMAT_EXPECT_CID"
    # shellcheck disable=SC2086
    rt_add release-v1.6.1 SD_format_card "$RC1" $FMT_W; R2=$?
    expect_eq "the release formatter with the guard edit is sealed" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    pair "release formatter: without the guard edit against with it" "$R1" "$R2"
    pair "release formatter: a tree that does not call the guard in doFormat() against one that does" "$R4A" "$R2"
    pair "release formatter: built without the card symbols against with them" "$R3" "$R2"
    # the requirement for the card symbols is the list's guarded program's, whatever it is named: v1.6.4 guards the probe
    "$T/release_tree.sh" v1.6.4 >/dev/null 2>&1; R4=$?
    expect_eq "release_tree.sh makes the tree of a tag whose guarded program is not named SD_format_card" "$R4" 0
    RC4="tag=v1.6.4@${RSHA:0:8},seed=psn_guard"
    rt_add release-v1.6.4 SD_format_probe "$RC4"; R3=$?
    expect_eq "the guarded program of another name, built without -D FORMAT_EXPECT_CID, is refused" "$R3" 1
    expect_has "that refusal names the symbol" "${SEAL_WHY:-}" "-D FORMAT_EXPECT_CID"
    # shellcheck disable=SC2086
    rt_add release-v1.6.4 SD_format_probe "$RC4" $FMT_W; R4=$?
    expect_eq "and sealed with the card symbols" "$R4" 0
    [ "$R4" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    pair "release guarded program of another name: without the card symbols against with them" "$R3" "$R4"
    rt_add release-v1.6.4 SD_card_identify "$RC4"; R5=$?
    expect_eq "a program of that list that is not the guarded one needs no card symbols" "$R5" 0
    [ "$R5" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    # a source is named as it is on disk, and a path class is read in lower case (a case-insensitive file system gives one
    # file under several spellings): each spelling is refused at the seal, and the exact one, the control, is sealed
    RELP="tools/logs/release-trees/v1.6.1/src/UTILS/SD_card_identify.spin2"
    expect_eq "the exact spelling is on disk as spelled" "$(_seal_canon_spelling "$P" "$RELP" && echo yes || echo no)" yes
    BEFORE="$(compiles)"
    for sp in "tools/Logs/release-trees/v1.6.1/src/UTILS/SD_card_identify.spin2" "TOOLS/logs/release-trees/v1.6.1/src/UTILS/SD_card_identify.spin2" \
              "tools/logs/Release-Trees/v1.6.1/src/UTILS/SD_card_identify.spin2" "tools/logs/release-trees/v1.6.1/src/UTILS/sd_card_identify.spin2" \
              "tools/logs/release-trees/v1.6.1/src/UTILS/sd_format_card.spin2"; do
        _seal_canon_spelling "$P" "$sp"; R1=$?
        expect_eq "[$sp] is not an entry of its directory as spelled" "$R1" 1
        expect_has "and the refusal says so" "${SEAL_WHY:-}" "is not an entry of"
        pair "spelling: [$sp] against the exact one" "$R1" 0
        seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$P/$sp" "$RC1" >/dev/null; R2=$?
        expect_eq "seal_add refuses the source spelled [$sp]" "$R2" 1
        expect_has "and its reason is the spelling's" "${SEAL_WHY:-}" "is not an entry of"
        seal_src_rel "$P" "$P/$sp" >/dev/null 2>&1; R3=$?
        expect_eq "seal_src_rel names no source spelled [$sp]" "$R3" 1
    done
    seal_src_rel "$P" "$P/$RELP" >/dev/null 2>&1; R3=$?
    expect_eq "seal_src_rel names the exact spelling" "$R3" 0
    expect_eq "and none of the misspelled sources was compiled" "$(compiles)" "$BEFORE"
    # a name that is not there is told from one that is there under another spelling (a case-insensitive file system resolves
    # it): the Linux file system has no such pair, so a directory that can be searched and not listed stands for one
    _seal_canon_spelling "$P" "tools/logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2"; R1=$?
    WHY1="${SEAL_WHY:-}"
    expect_eq "a path with a component that is not there is refused" "$R1" 1
    expect_has "and the refusal says it does not exist" "$WHY1" "does not exist: [v9.9.9] is not an entry of"
    if [ "$(id -u)" != 0 ]; then
        mkdir -p "$W/perm/sub" && : > "$W/perm/sub/f.txt" && chmod 111 "$W/perm"
        _seal_canon_spelling "$W" "perm/sub/f.txt"; R2=$?
        WHY2="${SEAL_WHY:-}"
        chmod 755 "$W/perm"
        _seal_canon_spelling "$W" "perm/sub/f.txt"; R3=$?
        expect_eq "a component its directory cannot confirm, that resolves, is refused" "$R2" 1
        expect_has "and the refusal says another spelling of it resolves" "$WHY2" "is not spelled as it is on disk"
        expect_eq "and the same path once its directory can be listed is accepted" "$R3" 0
        pair "spelling: a resolving name its directory cannot confirm against one it lists" "$R2" "$R3"
        expect_eq "that refusal is not the does-not-exist one" "$(printf '%s' "$WHY2" | grep -c 'does not exist' || true)" 0
    fi
    # the spelling check reads no ls: a listing that is not the directory's (an ls function) changes nothing
    ls() { echo "tools"; }
    _seal_canon_spelling "$P" "$RELP"; R1=$?
    _seal_canon_spelling "$P" "tools/logs/Release-Trees/v1.6.1/src/UTILS/SD_card_identify.spin2"; R2=$?
    unset -f ls
    expect_eq "with an ls function that lists one name, the exact spelling is still accepted" "$R1" 0
    expect_eq "and another spelling is still refused" "$R2" 1
    # a name with a pattern character is not read (it would be a pattern, not a name)
    mkdir -p "$W/glob"; : > "$W/glob/a*b"; : > "$W/glob/axb"
    _seal_canon_spelling "$W" "glob/a*b"; R1=$?
    expect_eq "a component holding * is refused unread" "$R1" 1
    expect_has "and the refusal says why" "${SEAL_WHY:-}" "a character a source name may not hold"
    _seal_canon_spelling "$W" "glob/axb"; R2=$?
    expect_eq "while a plain name beside it is accepted" "$R2" 0
    pair "spelling: a pattern character against a plain name" "$R1" "$R2"
    # symbolic links: a source is named by real directories and files. A directory in src/ that is a link into a release tree,
    # a .. after a link, and a file that is a link to another (the formatter under another name) are each refused, and the
    # real path of each is the control
    ln -s ../tools/logs/release-trees/v1.6.1/src/UTILS "$P/src/lnkdir"
    seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$P/src/lnkdir/SD_card_identify.spin2" "$RC1" >/dev/null; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_add "$RSEAL" "$P" "$T/run_test.sh" "$P/src/lnkdir/SD_card_identify.spin2" - >/dev/null; R4=$?
    WHY4="${SEAL_WHY:-}"
    rm -f "$P/src/lnkdir"
    expect_eq "a symbolic link in src/ that points into a release tree is refused, whatever the content" "$R1$R4" 11
    expect_has "that refusal says the directory is not the path's real one" "$WHY1" "a symbolic link, or a .. after one"
    expect_has "and so does the one for content -" "$WHY4" "a symbolic link, or a .. after one"
    # a .. after a link: the logical path is this tree's file, and the real one another place's. The link sits in tools/logs/
    # and points three directories deep, so tools/logs/lnk/../../../src is this tree's src/ by name and elsewhere's by the file
    # system; the other link is in src/ and points into a release tree, so src/lnkdir/../UTILS is this tree's UTILS by name and
    # the release tree's by the file system
    mkdir -p "$W/elsewhere/a/b/c" "$W/elsewhere/src/UTILS"
    : > "$W/elsewhere/src/UTILS/SD_card_identify.spin2"
    ln -s "$W/elsewhere/a/b/c" "$T/logs/lnk"
    seal_add "$RSEAL" "$P" "$T/run_test.sh" "$T/logs/lnk/../../../src/UTILS/SD_card_identify.spin2" - >/dev/null; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_src_rel_set "$P" "$T/logs/lnk/../../../src/UTILS/SD_card_identify.spin2"; R2=$?
    WHY2="${SEAL_WHY:-}"
    rm -f "$T/logs/lnk"
    ln -s "$RT1/src/UTILS" "$P/src/lnkdir"
    seal_src_rel_set "$P" "$P/src/lnkdir/../UTILS/SD_card_identify.spin2"; R3=$?
    WHY3="${SEAL_WHY:-}"
    rm -f "$P/src/lnkdir"
    expect_eq "a path that climbs out of a symbolic link with .. is refused at the seal" "$R1" 1
    expect_eq "and by seal_src_rel_set" "$R2" 1
    expect_has "that refusal says the real directory is not the path's" "$WHY2" "does not name the directory it reads as"
    expect_has "and the seal's says the same" "$WHY1" "does not name the directory it reads as"
    expect_eq "a .. after a link into a release tree is refused too" "$R3" 1
    expect_has "that refusal says the same" "$WHY3" "does not name the directory it reads as"
    seal_src_rel_set "$P" "$P/src/UTILS/../UTILS/SD_card_identify.spin2"; R5=$?
    expect_eq "while a .. that crosses no link is read as the real path" "$R5" 0
    expect_eq "and gives the relative path" "$SEAL_REL" "src/UTILS/SD_card_identify.spin2"
    pair "symbolic links: a .. after a link against a plain .." "$R2" "$R5"
    pair "symbolic links: a .. after a link into a release tree against a plain .." "$R3" "$R5"
    # the formatter under another name, through a link: the program's name is the alias, the file is the formatter
    ln -s SD_format_card.spin2 "$P/src/UTILS/SD_fmt_alias.spin2"
    seal_add "$RSEAL" "$P" "$T/run_test.sh" "$P/src/UTILS/SD_fmt_alias.spin2" - >/dev/null; R1=$?
    WHY1="${SEAL_WHY:-}"
    rm -f "$P/src/UTILS/SD_fmt_alias.spin2"
    expect_eq "a source that is a link to another file (the formatter under another name) is refused" "$R1" 1
    expect_has "and the refusal names the link" "$WHY1" "symbolic link as a component ([SD_fmt_alias.spin2]"
    expect_eq "no link was left in src/" "$(ls -A "$P/src/UTILS" | grep -c 'alias\|lnkdir' || true)" 0
    # a source written with a .. that crosses no link is sealed under its plain relative path (the build is given root/rel)
    seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$RT1/src/UTILS/../UTILS/SD_card_identify.spin2" "$RC1" -D SD_PINS_EXTERNAL >/dev/null; R1=$?
    expect_eq "a source written with a harmless .. is sealed" "$R1" 0
    [ "$R1" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    seal_find "$RM" "$RREL/SD_card_identify.spin2" "SD_PINS_EXTERNAL" "$RC1"
    expect_eq "and its row names the plain path" "$?" 0
    # the lower-cased path decides the class (read on the relative path: another spelling of the generated directory is
    # not a source on a case-sensitive file system, and a symbolic link alias is refused above)
    seal_scope_load "$P"
    _seal_in_scope "tools/Logs/Release-Trees/v1.6.1/src/UTILS/SD_card_identify.spin2" - "$P"; R1=$?
    WHY1="${SEAL_WHY:-}"
    _seal_in_scope "tools/Logs/RELEASE-TREES/v1.6.1/src/UTILS/SD_card_identify.spin2" "seed=psn_guard" "$P"; R3=$?
    WHY3="${SEAL_WHY:-}"
    _seal_in_scope "tools/Logs/seal/rel/manifest.tsv" - "$P"; R4=$?
    WHY4="${SEAL_WHY:-}"
    expect_eq "a release source under another spelling of logs/ with content - is refused as a release source" "$R1" 1
    expect_has "that refusal says the source is in the release trees" "$WHY1" "(the release trees, in any case)"
    expect_eq "and with seed= content" "$R3" 1
    expect_has "that refusal says the source is in the release trees too" "$WHY3" "(the release trees, in any case)"
    expect_eq "a source under another spelling of logs/ is refused as generated (content -)" "$R4" 1
    expect_has "that refusal says the seal scope excludes it" "$WHY4" "which the seal scope excludes"
    seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$P/$RELP" - >/dev/null; R5=$?
    expect_eq "the exact spelling of a release source with content - is refused too" "$R5" 1
    expect_has "that refusal says the source is in the release trees" "${SEAL_WHY:-}" "(the release trees, in any case)"
    rt_add release-v1.6.1 SD_card_identify "$RC1" -D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT; R2=$?
    expect_eq "the release source with the tree's content is sealed (the control of the cases above)" "$R2" 0
    pair "release content: a release source with content - against with tag=" "$R5" "$R2"
    # the bench: a row whose source is in a release tree carries tag=, whatever the case of its path
    LCM="$W/m_noct.tsv"
    awk -F '\t' -v OFS='\t' '!/^#/ && !done && $6 ~ /^tag=/ { $6 = "-"; done = 1 } { print }' "$RM" > "$LCM"
    seal_bench_check "$LCM" "$P" "$(mmd5 "$LCM")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    awk -F '\t' -v OFS='\t' '!/^#/ && !done && $6 ~ /^tag=/ { $5 = "tools/logs/Release-Trees/" substr($5, length("tools/logs/release-trees/") + 1); $6 = "-"; done = 1 } { print }' "$RM" > "$LCM"
    seal_bench_check "$LCM" "$P" "$(mmd5 "$LCM")"; R3=$?
    WHY3="${SEAL_WHY:-}"
    awk -F '\t' -v OFS='\t' '!/^#/ && !done && $6 ~ /^tag=/ { $5 = "tools/Logs/RELEASE-TREES/" substr($5, length("tools/logs/release-trees/") + 1); $6 = "seed=psn_guard"; done = 1 } { print }' "$RM" > "$LCM"
    seal_bench_check "$LCM" "$P" "$(mmd5 "$LCM")"; R4=$?
    WHY4="${SEAL_WHY:-}"
    awk -F '\t' -v OFS='\t' '!/^#/ && !done && $6 ~ /^tag=/ { $5 = "tools/logs/Release-Trees/" substr($5, length("tools/logs/release-trees/") + 1); done = 1 } { print }' "$RM" > "$LCM"
    seal_bench_check "$LCM" "$P" "$(mmd5 "$LCM")"; R5=$?
    WHY5="${SEAL_WHY:-}"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "seal_bench_check refuses a row whose source is in a release tree and whose content is -" "$R1" 1
    expect_has "that refusal says the row is in the release trees" "$WHY1" "(the release trees, in any case)"
    expect_eq "and one whose path is spelled Release-Trees with content -" "$R3" 1
    expect_has "that refusal says the row is in the release trees" "$WHY3" "(the release trees, in any case)"
    expect_eq "and one under RELEASE-TREES with seed= content" "$R4" 1
    expect_has "that refusal says the row is in the release trees" "$WHY4" "(the release trees, in any case)"
    expect_eq "and a tag= row whose path is spelled Release-Trees (not the tag's tree)" "$R5" 1
    expect_eq "the seal's own rows are accepted" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    pair "seal_bench_check: a release source with content - against tag=" "$R1" "$R2"
    pair "seal_bench_check: a release source spelled Release-Trees against the tag's path" "$R5" "$R2"
    # the bench rule for the generated directory: a row in tools/logs/ with content - is refused, and the same row with seed=
    # is accepted (a seeded-fault tree's source)
    ROW_SEED="0099/SD_card_identify.bin	$(printf '%032d' 1)	320000000	-	tools/logs/seed/some-tree/src/UTILS/SD_card_identify.spin2	"
    { cat "$RM"; printf '%s%s\n' "$ROW_SEED" "-"; } > "$W/m_gen_dash.tsv"
    { cat "$RM"; printf '%s%s\n' "$ROW_SEED" "seed=some-edit"; } > "$W/m_gen_seed.tsv"
    seal_bench_check "$W/m_gen_dash.tsv" "$P" "$(mmd5 "$W/m_gen_dash.tsv")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_bench_check "$W/m_gen_seed.tsv" "$P" "$(mmd5 "$W/m_gen_seed.tsv")"; R3=$?
    expect_eq "seal_bench_check refuses a row in tools/logs/ with content -" "$R1" 1
    expect_has "and says the seal scope excludes it" "$WHY1" "which the seal scope excludes"
    expect_eq "and accepts the same row with seed= content" "$R3" 0
    [ "$R3" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    pair "seal_bench_check: a generated-directory row with - against seed=" "$R1" "$R3"
    # seeded-fault trees named release-*: they live in tools/logs/seed/, and are sealed and run on the bench as seeded
    # faults, whatever they are named, while a release tree's own place refuses seed= and - content
    MSEAL="$T/logs/seal/mut"
    seal_open "$MSEAL" "$P" || echo "    seal_open: ${SEAL_WHY:-}"
    MM="$MSEAL/manifest.tsv"
    for mut in release-frees-reservation-of-file-with-data release-sends-no-clocks release-leaves-pins-configured; do
        mkdir -p "$T/logs/seed/$mut/src/UTILS"
        echo "' mutant $mut" > "$T/logs/seed/$mut/src/UTILS/SD_card_identify.spin2"
        seal_add "$MSEAL" "$P" "$T/run_test.sh" "$T/logs/seed/$mut/src/UTILS/SD_card_identify.spin2" "seed=$mut" >/dev/null; R1=$?
        expect_eq "the seeded-fault tree $mut is sealed with seed=$mut" "$R1" 0
        [ "$R1" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
        seal_add "$MSEAL" "$P" "$T/run_test.sh" "$T/logs/seed/$mut/src/UTILS/SD_card_identify.spin2" - >/dev/null; R2=$?
        expect_eq "and is refused with content - (generated, as any seeded-fault tree)" "$R2" 1
        expect_has "that refusal is the generated directory's" "${SEAL_WHY:-}" "which the seal scope excludes"
        pair "seeded-fault tree $mut: seed= against content -" "$R2" "$R1"
    done
    seal_bench_check "$MM" "$P" "$(mmd5 "$MM")"; R1=$?
    expect_eq "seal_bench_check passes a seal holding the three release-* seeded-fault rows" "$R1" 0
    [ "$R1" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    expect_eq "and that seal holds all three rows" "$(_seal_rows "$MM" | grep -c . || true)" 3
    seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$RT1/src/UTILS/SD_card_identify.spin2" "seed=release-sends-no-clocks" >/dev/null; R2=$?
    expect_eq "a release tree's source is refused seed= content, whatever name the seed carries" "$R2" 1
    seal_add "$RSEAL" "$P" "$RT1/tools/run_test.sh" "$RT1/src/UTILS/SD_card_identify.spin2" - >/dev/null; R3=$?
    expect_eq "and content -" "$R3" 1
    pair "release trees' place: a release tree's source with seed= against a seeded-fault tree's" "$R2" "$R1"
    rm -rf "$T/logs/seed/release-frees-reservation-of-file-with-data" "$T/logs/seed/release-sends-no-clocks" "$T/logs/seed/release-leaves-pins-configured" "$MSEAL"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?   # the release seal is still the one the cases below hold to the list
    expect_eq "the release seal is still accepted after those cases" "$R2" 0
    # a release tree seals only the programs its tag lists (tools/release_tree_edits.json): a program that reaches the
    # formatter's object by any route, a diagnostic, a suite, a script of the tree's tools/ and every other source is refused
    # the tree holds src/ only (the digest and the rebuild read nothing else), so the paths outside it are put there for the case
    mkdir -p "$RT1/diagnostic-tests"
    cp "$P/diagnostic-tests/SD_diag_fsck_window_test.spin2" "$P/diagnostic-tests/SD_card_census.spin2" "$RT1/diagnostic-tests/"
    for rp in src/UTILS/SD_format_probe.spin2 src/DEMO/SD_demo_shell.spin2 src/regression-tests/SD_RT_format_tests.spin2 diagnostic-tests/SD_diag_fsck_window_test.spin2 \
              diagnostic-tests/SD_card_census.spin2 src/regression-tests/SD_RT_mount_tests.spin2 src/UTILS/SD_comment_mention.spin2 tools/run_test.sh; do
        rt_add_at release-v1.6.1 "$rp" "$RC1"; R4=$?
        expect_eq "a release tree's $rp, which its tag does not list, is refused" "$R4" 1
        expect_has "that refusal says the path is not on the sealable list" "${SEAL_WHY:-}" "$rp is not on the sealable list of release tree v1.6.1"
        pair "release program: $rp against a program on the list" "$R4" "$R2"
    done
    rm -rf "$RT1/diagnostic-tests"
    # SD_FAT32_audit and SD_card_identify are listed: each is accepted, in a build set it has not been sealed in
    for lp in SD_card_identify SD_FAT32_audit; do
        rt_add release-v1.6.1 "$lp" "$RC1" -D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT; R3=$?
        expect_eq "a listed release program ($lp) is sealed" "$R3" 0
        [ "$R3" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    done
    # a tag with no sealable list seals nothing of its tree (v1.6.3 names the commit of v1.6.1 and has no list)
    gitc tag v1.6.3 "$RSHA"
    "$T/release_tree.sh" v1.6.3 >/dev/null 2>&1
    rt_add release-v1.6.3 SD_card_identify "tag=v1.6.3@${RSHA:0:8}"; R4=$?
    expect_eq "a release tree of a tag with no sealable list is refused" "$R4" 1
    expect_has "that refusal says the tag has no list" "${SEAL_WHY:-}" "has no sealable list"
    pair "release program: a tag with no list against one with" "$R4" "$R3"
    # the second check: a listed program (v1.6.2 lists the probe) that reaches the formatter's object is refused too, and one
    # that only names the object in a comment is sealed
    rt_add release-v1.6.2 SD_format_probe "$RC2"; R4=$?
    expect_eq "a listed release program that reaches isp_format_utility is refused" "$R4" 1
    expect_has "that refusal names the formatter's object" "${SEAL_WHY:-}" "reaches isp_format_utility"
    rt_add release-v1.6.2 SD_comment_mention "$RC2"; R3=$?
    expect_eq "a listed release program that only names isp_format_utility in a comment is sealed" "$R3" 0
    [ "$R3" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    pair "release program: a listed one that reaches the formatter against one that does not" "$R4" "$R3"
    # _seal_reaches, read directly: comments are cut by the one comment reader (_seal_code_lines), and names are compared in lower case
    RD="$W/reach"
    mkdir -p "$RD/src/UTILS"
    reach_case() {   # reach_case <title> <expected: reaches|clear> <the program's text> [<name of a second file> <its text>]
        printf '%b' "$3" > "$RD/src/UTILS/x_prog.spin2"
        rm -f "$RD/src/UTILS/x_wrap.spin2"
        [ -z "${4:-}" ] || printf '%b' "$5" > "$RD/src/UTILS/$4"
        _seal_reaches "$RD" "$RD/src/UTILS/x_prog.spin2" isp_format_utility; RR=$?
        expect_eq "_seal_reaches: $1" "$([ "$RR" -eq 0 ] && echo reaches || echo clear)" "$2"
        REACH_LAST="$RR"
    }
    reach_case "a declaration of the object reaches it" reaches 'OBJ\n    fmt : "isp_format_utility"\n'; R1="$REACH_LAST"
    reach_case "a declaration in other case reaches it" reaches 'OBJ\n    fmt : "ISP_Format_Utility"\n'
    reach_case "a declaration with .spin2 reaches it" reaches 'OBJ\n    fmt : "isp_format_utility.spin2"\n'
    reach_case "a declaration after a string holding a brace reaches it" reaches 'PUB x()\n    t := "a { b"\nOBJ\n    fmt : "isp_format_utility"\n'
    reach_case "a declaration through another object, found whatever the case of its name, reaches it" reaches 'OBJ\n    w : "X_Wrap"\n' x_wrap.spin2 'OBJ\n    f : "isp_format_utility"\n'
    reach_case "a declaration only in a ' comment is clear" clear "' fmt : \"isp_format_utility\"\n"; R2="$REACH_LAST"
    reach_case "a declaration only in a { } block over lines is clear" clear 'PUB x()\n{\n    fmt : "isp_format_utility"\n}\n'
    reach_case "a declaration only in a {{ }} block with a ' inside is clear" clear "{{\n  it's: fmt : \"isp_format_utility\"\n}}\n"
    reach_case "a declaration only in a comment of another object is clear" clear 'OBJ\n    w : "X_Wrap"\n' x_wrap.spin2 "' f : \"isp_format_utility\"\n"
    pair "_seal_reaches: a declaration against a commented one" "$R1" "$R2"
    # an object name that cannot be read is refused, never skipped (2), so a program that may reach the formatter is not told
    # from one that does not; a plain name beside it, or no declaration at all, is read as before
    reach_case "an object name with a hyphen cannot be followed" clear 'OBJ\n    fmt : "isp-format-utility"\n'; R3="$REACH_LAST"
    expect_eq "that is refused (2), not skipped" "$R3" 2
    expect_has "and says the name is not plain" "${SEAL_WHY:-}" "is not a plain object name"
    reach_case "an object name with a path cannot be followed" clear 'OBJ\n    fmt : "../isp_format_utility"\n'
    expect_eq "that is refused (2) too" "$REACH_LAST" 2
    reach_case "an array declaration's name that cannot be read" clear 'OBJ\n    fmt[2] : "x y"\n'
    expect_eq "that is refused (2) too" "$REACH_LAST" 2
    reach_case "an empty name" clear 'OBJ\n    fmt : ""\n'
    expect_eq "that is refused (2) too" "$REACH_LAST" 2
    reach_case "an unreadable name in an object that is reached through another" clear 'OBJ\n    w : "x_wrap"\n' x_wrap.spin2 'OBJ\n    f : "bad name"\n'
    expect_eq "that is refused (2) too" "$REACH_LAST" 2
    reach_case "a string with a colon in a statement is not a declaration" clear 'PUB x()\n    debug("a: ", z)\n    y := "b: " + 1\n'
    expect_eq "that is read as before (clear, 1)" "$REACH_LAST" 1
    reach_case "an unreadable name only in a comment is clear" clear "' fmt : \"isp-format-utility\"\n"
    expect_eq "that is read as before (clear, 1)" "$REACH_LAST" 1
    pair "_seal_reaches: an unreadable name against a plain one that is clear" "$R3" "$R2"
    # the bench holds each row's source to the list too
    sed "s#UTILS/SD_card_identify.spin2#UTILS/SD_comment_mention.spin2#" "$RM" > "$W/m_list.tsv"
    seal_bench_check "$W/m_list.tsv" "$P" "$(mmd5 "$W/m_list.tsv")"; R1=$?
    WHY1="${SEAL_WHY:-}"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "seal_bench_check refuses a row whose source its tag does not list" "$R1" 1
    expect_has "that refusal says so" "$WHY1" "is not on the sealable list"
    expect_eq "and accepts the seal whose rows are listed" "$R2" 0
    pair "seal_bench_check: a source off the list against the seal's own" "$R1" "$R2"

    # a release build's .map is read for one driver (the stub's second compile writes the .map)
    SD_W="-D SD_PINS_EXTERNAL -D SD_INCLUDE_STACK_REPORT -D SD_ASSERT_PROBE"
    ROWS0="$(_seal_rows "$RM" | grep -c . || true)"
    # shellcheck disable=SC2086
    STUB_IMAGES=2 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R1=$?
    WHY1="${SEAL_WHY:-}"
    # shellcheck disable=SC2086
    STUB_DECLS=0 STUB_IMAGES=0 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R3=$?
    WHY3="${SEAL_WHY:-}"
    # shellcheck disable=SC2086
    STUB_MAP_FORMAT=old rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R4=$?
    WHY4="${SEAL_WHY:-}"
    # shellcheck disable=SC2086
    STUB_NO_MAP=1 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R5=$?
    WHY5="${SEAL_WHY:-}"
    # shellcheck disable=SC2086
    STUB_MAP_DIFF=1 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R6=$?
    WHY6="${SEAL_WHY:-}"
    expect_eq "a release build whose --map compile makes another image than the build is refused" "$R6" 1
    expect_has "that refusal says the map compile produced a different image" "$WHY6" "the map compile produced a different image"
    expect_eq "a release build's tree holds no .bin of the different image's row (the row's directory was never made)" "$(_seal_rows "$RM" | grep -c . || true)" "$ROWS0"
    expect_eq "the different-image refusal left no .map" "$(ls "$RT1"/src/UTILS/*.map 2>/dev/null | grep -c . || true)" 0
    expect_eq "a release build whose .map shows two copies of the driver is refused" "$R1" 1
    expect_has "that refusal names the copies" "$WHY1" "2 copies of micro_sd_fat32_fs"
    expect_eq "a .map that shows no driver is refused" "$R3" 1
    expect_has "that refusal says the parse failed" "$WHY3" "every program links the driver"
    expect_eq "a .map of another format is refused, not counted" "$R4" 1
    expect_has "that refusal names the format" "$WHY4" "is not the PNut-TS v1.55.8 .map format"
    expect_eq "a build that leaves no .map is refused" "$R5" 1
    expect_has "that refusal says no .map was made" "$WHY5" "made no .map"
    expect_eq "none of them added a row" "$(_seal_rows "$RM" | grep -c . || true)" "$ROWS0"
    expect_eq "and none left a .map beside the source" "$(ls "$RT1"/src/UTILS/*.map 2>/dev/null | grep -c . || true)" 0
    # shellcheck disable=SC2086
    STUB_DECLS=2 STUB_IMAGES=1 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" $SD_W; R2=$?
    expect_eq "two declarations merged into one image are one driver, and the build is sealed" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    seal_add: ${SEAL_WHY:-}"
    expect_eq "that added its row" "$(_seal_rows "$RM" | grep -c . || true)" "$((ROWS0 + 1))"
    pair "release build: two copies of the driver against one" "$R1" "$R2"
    pair "release build: no driver in the .map against one" "$R3" "$R2"
    pair "release build: a .map of another format against one" "$R4" "$R2"
    pair "release build: no .map against one" "$R5" "$R2"
    pair "release build: a --map compile of another image against one of the same image" "$R6" "$R2"
    # an interrupt or a termination during the map compile ends the caller (the status of the interrupt), leaves no .map and no
    # row; the same build uncut is sealed. The stub kills itself with INT on a --map compile
    ROWS0="$(_seal_rows "$RM" | grep -c . || true)"
    # shellcheck disable=SC2086
    OUT="$( ( STUB_INT_MAP=1 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_TEST_CLK_300; echo "survived $?" ) 2>&1 )"; R1=$?
    expect_eq "an interrupt during the map compile ends the sealing command with status 130" "$R1" 130
    expect_lacks "and the command does not go on" "$OUT" "survived"
    expect_eq "it added no row" "$(_seal_rows "$RM" | grep -c . || true)" "$ROWS0"
    expect_eq "and left no .map beside the source" "$(ls "$RT1"/src/UTILS/*.map 2>/dev/null | grep -c . || true)" 0
    OUT="$( ( rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_TEST_CLK_300; echo "survived $?" ) 2>&1 )"; R2=$?
    expect_eq "the same build uncut is sealed, and the command goes on" "$R2$OUT" "0survived 0"
    pair "interrupt: a map compile that is interrupted against one that is not" "$R1" "$R2"
    ( _seal_interrupted 143; echo "survived" ) >/dev/null 2>&1; R3=$?
    ( _seal_interrupted 1; echo "survived" ) >/dev/null 2>&1; R4=$?
    expect_eq "a termination (143) ends the caller with that status" "$R3" 143
    expect_eq "any other status returns" "$R4" 0
    # the rebuild's interrupt reaches the caller too: a rebuild cut by INT or TERM ends the check that asked for it
    ( _seal_rebuild() { return 130; }; seal_release_check "$P" "$RC1" live; echo "survived" ) >/dev/null 2>&1; R3=$?
    ( _seal_rebuild() { return 143; }; seal_release_check "$P" "$RC1" live; echo "survived" ) >/dev/null 2>&1; R4=$?
    ( _seal_rebuild() { echo "error stub"; return 0; }; seal_release_check "$P" "$RC1" live >/dev/null; echo "survived" ) >/dev/null 2>&1; R5=$?
    expect_eq "an interrupted rebuild ends the check with status 130" "$R3" 130
    expect_eq "a terminated rebuild ends it with 143" "$R4" 143
    expect_eq "a rebuild that only fails is a refusal, and the caller goes on" "$R5" 0
    pair "interrupt: an interrupted rebuild against a failed one" "$R3" "$R5"
    # the second compile is under the compile timeout ($TMO of lib_timeout.sh), and says so when it expires
    if [ -n "${TMO:-}" ]; then
        # shellcheck disable=SC2086
        TMO="timeout 1" STUB_SLOW_MAP=1 rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_TEST_CLK_300 -D FOO; R1=$?
        expect_eq "a map compile that outlasts the timeout is refused" "$R1" 1
        expect_has "and the refusal says it timed out" "${SEAL_WHY:-}" "timed out (timeout 1)"
        expect_eq "and left no .map and no row" "$(ls "$RT1"/src/UTILS/*.map 2>/dev/null | grep -c . || true)$(_seal_rows "$RM" | grep -c . || true)" "0$((ROWS0 + 1))"
    fi
    # a tree file changed during the build (the stub edits one) is found by the check after it
    # shellcheck disable=SC2086
    STUB_EDIT="$RT1/src/UTILS/SD_FAT32_audit.spin2" rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_INCLUDE_STACK_REPORT; R1=$?
    WHY1="${SEAL_WHY:-}"
    cp "$W/audit.made" "$RT1/src/UTILS/SD_FAT32_audit.spin2"
    rt_add release-v1.6.1 SD_FAT32_audit "$RC1" -D SD_INCLUDE_STACK_REPORT; R2=$?
    expect_eq "a release tree file edited during the build is refused" "$R1" 1
    expect_has "that refusal is the check after the build, naming the digest" "$WHY1" "after the build: "
    expect_has "and says the files are not the marker's" "$WHY1" "its marker records"
    expect_eq "the same build with the tree left alone is sealed" "$R2" 0
    pair "release build: a tree edited during it against one left alone" "$R1" "$R2"
    # shellcheck disable=SC2086
    seal_find_words "$RM" "$RREL/SD_format_card.spin2" "$FMT_W" "$RC1"
    expect_eq "the formatter's row is found by its words and content" "$?" 0
    expect_eq "its clock is the one the tree's build recorded" "$SEAL_CLOCK" 320000000
    # the bench holds the tag's formatter row to its card gate and to the guard's edit, not only the seal
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "seal_bench_check accepts the release formatter's row as sealed" "$R2" 0
    [ "$R2" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    LC_ALL=C awk -F '\t' -v OFS='\t' '!/^#/ && $5 ~ /SD_format_card[.]spin2$/ {
        s = "," $4 ","; gsub(/,FORMAT_EXPECT_CID,/, ",", s); sub(/^,/, "", s); sub(/,$/, "", s); $4 = (s == "" ? "-" : s)
    } { print }' "$RM" > "$W/fmt_nocid.tsv"
    seal_bench_check "$W/fmt_nocid.tsv" "$P" "$(mmd5 "$W/fmt_nocid.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses the release formatter's row without FORMAT_EXPECT_CID" "$R1" 1
    expect_has "that refusal names the symbol" "${SEAL_WHY:-}" "FORMAT_EXPECT_CID"
    pair "bench formatter row: no card gate against the gate" "$R1" "$R2"
    LC_ALL=C awk -F '\t' -v OFS='\t' '!/^#/ && $5 ~ /SD_format_card[.]spin2$/ { sub(/,seed=.*$/, "", $6) } { print }' \
        "$RM" > "$W/fmt_noseed.tsv"
    seal_bench_check "$W/fmt_noseed.tsv" "$P" "$(mmd5 "$W/fmt_noseed.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses the release formatter's row whose content names no edit" "$R1" 1
    pair "bench formatter row: no guard edit against the edit" "$R1" "$R2"
    # a tree made with no edit passes its own marker check, so only the formatter row's own check stands in the way
    URT="tools/logs/release-trees/v1.6.2/src/UTILS"
    { grep '^#' "$RM"; printf '0001/SD_format_card.bin\t%032d\t320000000\tFORMAT_EXPECT_CID\t%s\t%s\n' 0 \
        "$URT/SD_format_card.spin2" "$RC2"; } > "$W/fmt_unedited.tsv"
    seal_bench_check "$W/fmt_unedited.tsv" "$P" "$(mmd5 "$W/fmt_unedited.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses a formatter row from a tree that carries no guard edit" "$R1" 1
    expect_has "that refusal is the formatter row's own" "${SEAL_WHY:-}" "does not carry the guard's edit psn_guard"
    { grep '^#' "$RM"; printf '0001/SD_card_identify.bin\t%032d\t320000000\t-\t%s\t%s\n' 0 \
        "$URT/SD_card_identify.spin2" "$RC2"; } > "$W/id_unedited.tsv"
    seal_bench_check "$W/id_unedited.tsv" "$P" "$(mmd5 "$W/id_unedited.tsv")"; R2U=$?
    expect_eq "the same tree's identify row is accepted (it is not the formatter)" "$R2U" 0
    [ "$R2U" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    pair "bench: the unedited tree's formatter row against its identify row" "$R1" "$R2U"
    { grep '^#' "$RM"; printf '0001/SD_card_identify.bin\t%032d\t320000000\t\t%s\t%s\n' 0 \
        "$URT/SD_card_identify.spin2" "$RC2"; } > "$W/id_empty.tsv"
    seal_bench_check "$W/id_empty.tsv" "$P" "$(mmd5 "$W/id_empty.tsv")"; R1=$?
    expect_eq "seal_bench_check refuses a release row with an empty defines field" "$R1" 1
    expect_has "that refusal names the empty field" "${SEAL_WHY:-}" "empty defines"
    pair "bench: an empty defines field against a dash" "$R1" "$R2U"
    # a file of the tree replaced by a symbolic link to the same bytes is not the tree the marker records
    cp "$RT1/tools/run_test.sh" "$W/rt.keep"
    rm -f "$RT1/tools/run_test.sh"; ln -s "$T/run_test.sh" "$RT1/tools/run_test.sh"
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R1=$?
    rm -f "$RT1/tools/run_test.sh"; cp "$W/rt.keep" "$RT1/tools/run_test.sh"
    expect_eq "seal_bench_check refuses a release tree whose run_test.sh is a link to the same bytes" "$R1" 1
    seal_bench_check "$RM" "$P" "$(mmd5 "$RM")"; R2=$?
    expect_eq "the same tree with the file back is accepted" "$R2" 0
    pair "release tree: a linked file against the file" "$R1" "$R2"

    # run_test.sh --download-only of a release row
    RMM="$(mmd5 "$RM")"
    seal_find "$RM" "$RREL/SD_card_identify.spin2" "" "$RC1"
    rm -f "$STUB/term_calls.txt"
    OUT="$("$T/run_test.sh" --download-only "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$RMM" -t 30 2>&1)"; OKRC=$?
    expect_eq "a release row's binary reaches the terminal" "$(termed)" reached
    KEPT="$(logof "$OUT")"
    expect_has "the kept log names the release tree's source" "$(grep -a 'run_test.sh BINARY' "$KEPT" 2>/dev/null)" "src=$RREL/SD_card_identify.spin2"
    expect_has "and the row's content, whose edit list names the tree" "$(grep -a 'run_test.sh BINARY' "$KEPT" 2>/dev/null)" " content=$RC1"
    sed "s/^sha=.*/sha=$(printf '%040d' 5)/" "$W/marker.keep" > "$RT1/.release-tree"
    refused_case "a release row whose tree's marker is not the tag's" "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$RMM"
    cp "$W/marker.keep" "$RT1/.release-tree"
    refused_case "another --expect-md5 for a release row" "$SEAL_BIN" --expect-md5 00000000000000000000000000000000 --manifest-md5 "$RMM"

    # seal_build.sh: a sheet whose lines name the release tree's sources
    printf '# a release sheet\n| R1 | identify | `./run_test.sh logs/release-trees/v1.6.1/src/UTILS/SD_card_identify.spin2 -t 40` |\n| R2 | audit | `./run_test.sh logs/release-trees/v1.6.1/src/UTILS/SD_FAT32_audit.spin2 -t 40` |\n' > "$W/sheet_rel.md"
    printf '| R3 | format | `./run_test.sh logs/release-trees/v1.6.1/src/UTILS/SD_format_card.spin2 %s -t 40` |\n' "$FMT_D" >> "$W/sheet_rel.md"
    sed 's#release-trees/v1.6.1#release-trees/v1.6.2#g' "$W/sheet_rel.md" > "$W/sheet_rel_unguarded.md"
    rm -rf "$W/seal_rel" "$W/seal_rel2"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel.md" --out "$W/seal_rel" 2>&1)"; R2=$?
    expect_eq "seal_build seals a sheet of release-tree lines (identify, audit, the guarded formatter)" "$R2" 0
    [ "$R2" -eq 0 ] || printf '%s\n' "$OUT" | tail -12 | sed 's/^/    seal_build: /'
    expect_eq "seal_build: that seal holds the three programs" "$(grep -vc '^#' "$W/seal_rel/manifest.tsv" 2>/dev/null)" 3
    expect_eq "seal_build: every row carries the tree's content" "$(awk -F '\t' '!/^#/ && $6 == "'"$RC1"'" { n++ } END { print n + 0 }' "$W/seal_rel/manifest.tsv")" 3
    SRM="$(_seal_md5 "$W/seal_rel/manifest.tsv")"
    seal_find "$W/seal_rel/manifest.tsv" "$RREL/SD_card_identify.spin2" "" "$RC1"
    expect_has "seal_build prints the step's download command with the row's md5 and the manifest's" "$OUT" \
        "--download-only ${SEAL_BIN#"$T"/} --expect-md5 $SEAL_MD5 --manifest-md5 $SRM -t 40"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel_unguarded.md" --out "$W/seal_rel2" 2>&1)"; R1=$?
    expect_eq "seal_build refuses the same sheet from the tree without the guard edit" "$R1" 1
    expect_has "and says the formatter is not sealed without it" "$OUT" "psn_guard"
    pair "seal_build: a release formatter without the guard edit against with it" "$R1" "$R2"
    # a line that carries a clock symbol is a release-tree row of the tree's content, the formatter's with its card symbols too
    printf '# a release sheet\n| R7 | identify | `./run_test.sh logs/release-trees/v1.6.1/src/UTILS/SD_card_identify.spin2 -D RELEASE_CLK_350 -t 40` |\n| R8 | format | `./run_test.sh logs/release-trees/v1.6.1/src/UTILS/SD_format_card.spin2 -D RELEASE_CLK_250 %s -t 210` |\n' "$FMT_D" > "$W/sheet_rel_clk.md"
    rm -rf "$W/seal_rel_clk"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel_clk.md" --out "$W/seal_rel_clk" 2>&1)"; R1=$?
    expect_eq "seal_build seals release-tree lines that carry a clock symbol" "$R1" 0
    [ "$R1" -eq 0 ] || printf '%s\n' "$OUT" | tail -12 | sed 's/^/    seal_build: /'
    expect_eq "seal_build: that seal holds the two programs, each with the tree's content" "$(awk -F '\t' '!/^#/ && $6 == "'"$RC1"'" { n++ } END { print n + 0 }' "$W/seal_rel_clk/manifest.tsv")" 2
    # shellcheck disable=SC2086
    seal_find_words "$W/seal_rel_clk/manifest.tsv" "$RREL/SD_format_card.spin2" "-D RELEASE_CLK_250 $FMT_D" "$RC1"
    expect_eq "the formatter's row is found by its words, the clock symbol among them" "$?" 0
    seal_find_words "$W/seal_rel_clk/manifest.tsv" "$RREL/SD_card_identify.spin2" "-D RELEASE_CLK_350" "$RC1"
    expect_eq "the identify row is found by its clock symbol" "$?" 0
    seal_find_words "$W/seal_rel_clk/manifest.tsv" "$RREL/SD_card_identify.spin2" "-D RELEASE_CLK_250" "$RC1"
    expect_eq "and not by the other clock symbol" "$?" 1
    seal_bench_check "$W/seal_rel_clk/manifest.tsv" "$P" "$(_seal_md5 "$W/seal_rel_clk/manifest.tsv")"; R2C=$?
    expect_eq "seal_bench_check accepts that seal" "$R2C" 0
    [ "$R2C" -eq 0 ] || echo "    bench check: ${SEAL_WHY:-}"
    printf '# a sheet\n| R4 | identify | `./run_test.sh logs/release-trees/v0.0.0/src/UTILS/SD_card_identify.spin2 -t 40` |\n' > "$W/sheet_rel_none.md"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel_none.md" --out "$W/seal_rel3" 2>&1)"; R1=$?
    expect_eq "seal_build refuses a line whose source is in no release tree" "$R1" 1
    # a directory under the release trees that is no release tree (no marker): the refusal says why, in its own words
    mkdir -p "$T/logs/release-trees/v9.9.9/src/UTILS"; echo "' placeholder" > "$T/logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2"
    printf '# a sheet\n| R5 | identify | `./run_test.sh logs/release-trees/v9.9.9/src/UTILS/SD_card_identify.spin2 -t 40` |\n' > "$W/sheet_rel_nomarker.md"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel_nomarker.md" --out "$W/seal_rel4" 2>&1)"; R1=$?
    rm -rf "$T/logs/release-trees/v9.9.9"
    expect_eq "seal_build refuses a source in a directory that has no marker" "$R1" 1
    expect_has "and prints the reason, the missing marker" "$OUT" "NOT SEALED: "
    expect_has "that names the marker as not there" "$OUT" ".release-tree is not there"
    pair "seal_build: a release directory with no marker against a release tree" "$R1" "$R2"
    # a line naming a program that reaches the formatter's object from the tree is not sealed, and says so
    printf '# a sheet\n| R6 | demo shell | `./run_test.sh logs/release-trees/v1.6.1/src/DEMO/SD_demo_shell.spin2 -t 40` |\n' > "$W/sheet_rel_shell.md"
    OUT="$(cd "$T" && ./seal_build.sh --sheet "$W/sheet_rel_shell.md" --out "$W/seal_rel5" 2>&1)"; R1=$?
    expect_eq "seal_build refuses a release-tree program its tag does not list (this one reaches the formatter's object)" "$R1" 1
    expect_has "and says it is not on the sealable list" "$OUT" "is not on the sealable list of release tree v1.6.1"
    pair "seal_build: a release program off the list against the sheet of listed ones" "$R1" "$R2"
fi

echo "test_seal: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
