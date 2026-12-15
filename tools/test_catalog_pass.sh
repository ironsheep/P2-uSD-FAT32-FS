#!/bin/bash
#
# test_catalog_pass.sh -- the catalog runner's policy, proved with stubs and no hardware.
#
# Usage:  tools/test_catalog_pass.sh
#
# It builds a scratch project (a copy of the runner, its libraries, the roster and the expectation table in a
# directory named tools/, a git repository holding placeholder sources, a stub run_test.sh and stub pnut-ts /
# pnut-term-ts on PATH), then drives catalog_pass.sh through the cases below. The stub
# run_test.sh pops the next scripted outcome (an exit code and a transcript from test_catalog_generate.py's fixtures,
# or one this file derives from them) for the program it is asked to run, and logs every call, so each case can assert
# what ran, in what order, and what did not run. Every transcript the stub hands back carries a line of its own (the
# real ones carry timestamps), and a CLOCK line when the fixture has none, as every program prints one.
#
# Cases: dry runs (violet, a counterfeit, a never-format PSN in each layer, a cannot-run card) run nothing; a PSN
# mismatch, a CID that names another card, a never-format CID (the real $0000_0E2F row, a near miss, a CID carrying the
# never-format serial number), a bad CRC-7, a missing CID, a mid_match of 0 (this read's manufacturer ID is not the one
# the driver holds from init) and every incomplete step-1 transcript abort before the format;
# the happy path; a red suite triggers an identify, the gate and a reformat; run_test.sh exit 1, 2, 64 and others stop
# the visit; a counterfeit adds the capacity check; a hang with an answering card reformats and goes on; a hang with a
# silent card skips the rest; every step's transcript is compared with step 1's; a moved md5, a stale table, a dirty
# table, a dirty judging tool and a wrong pnut-ts refuse the visit; the folder moves when the visit ends (a full visit
# ending 0, 10 or 11 supersedes <PSN>/) and refused visits are kept apart; --census-only has a folder of its own; the
# md5 table is written by the runner's own mode; the
# real run_test.sh builds, pins the md5, quotes its cache directory and takes only a log this run made, and with
# --download-only downloads a sealed binary with nothing compiled, refusing (exit 6, nothing downloaded, a log holding
# the REFUSED line) one that is not --expect-md5 or its manifest row, a manifest that is not --manifest-md5, a dirty
# seal, a tree whose seal scope holds an uncommitted edit or an untracked tool, and a stale seal; a download with no
# --expect-md5 or no --manifest-md5 is a usage error. With --manifest and its --manifest-md5 the visit runs from a seal:
# its pre-flight is the seal's rows, every step a download pinned to its row and the manifest's md5, and a seal that
# lacks a program, holds another card's formatter, holds a binary that is not its row's md5, was sealed from other
# source or by another compiler refuses the visit before anything runs; a manifest changed during the visit stops it,
# a sealed binary refused at its step (exit 6) stops it as BINARY-REFUSED and is not retried, and the dry plan prints
# the download commands and whether the seal passes the bench check. --seal records the single-driver gate and refuses
# a tree that fails it, a compiler that is not the pin, and --dry-run or a second mode; lib_seal.sh is pinned with the
# judging code.
# The write gate: an identify that meets step 1's whole standard runs straight before every write (each format attempt,
# each suite, the load arm, the capacity check, every reformat), and every way it can fail (no answer, any exit but 0,
# another card, the never-format card, a transcript that is not whole) stops or blocks before the write. The formatter is
# built per card with its bench defines and pinned to the visit's own build; its FORMAT-REFUSED line is never retried
# but for the card table's bad-crc and degenerate of a CID that is not step 1's (a misread, retried once behind its own
# gate; of step 1's own CID every one of the table's words is a disagreement of the two gates and ends the visit), each
# of the table's words is routed by the runner, and a format that read the card without printing FORMAT-PERMITTED
# for the visit's PSN blocks every later write. An identify that answers but one of whose reads failed (the card gate's READ-FAILED) is the card's
# side failing, at step 1, at a write gate and at an identify after a hang, never an identity refusal. A
# never-format marker file that changes during the visit refuses it at step 1, at the next write gate or identify after a
# hang (a --census-only one too), or straight before the next write's own run_test.sh call.
# The pinned copies are what runs, a mid-visit edit to the tree changes nothing or stops the visit, the folder moves
# only when the visit ends, and run_regression.sh's reformat runs its own gate and the formatter's bench build.
# The identity pass (--identity --position N): the census alone runs, pinned as a visit's; a matched card, an unmatched
# one, a held PSN with another CID, a duplicate, a card that does not initialize, a census that hung and an
# infrastructure exit each end by their own code and folder; a position seated again supersedes its earlier record; the
# summary is written at every end; its usage errors and refusals run nothing; and --seal --identity seals the census
# alone, from which a seating runs with nothing compiled.
#
# Bash 3.2 clean.

set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
REAL_ROOT="$(cd "$HERE/.." && pwd)"
W="$(mktemp -d "${TMPDIR:-/tmp}/catalog_pass_test.XXXXXX")"
trap 'rm -rf "$W"' EXIT

LT_SHOW_BYTES=600
. "$HERE/lib_test.sh" || { echo "cannot source $HERE/lib_test.sh"; exit 2; }

# md5 of stdin: md5sum (Linux), else md5 -q (macOS)
md5s() { if command -v md5sum >/dev/null 2>&1; then md5sum | cut -c1-32; else md5 -q; fi; }

# --- the scratch project ---------------------------------------------------------------------
P="$W/proj"
T="$P/tools"
STUB="$W/stub"
mkdir -p "$T" "$P/.claude" "$P/DOCs/cards" "$W/bin" "$STUB/q" "$STUB/default" "$STUB/fixtures"
for f in catalog_pass.sh catalog_generate.py catalog_labels.py card_gate.py catalog_expect.json lib_verdict.sh lib_scope.sh lib_seal.sh run_regression.sh sheet_md5_table.sh; do
    cp "$REAL_ROOT/tools/$f" "$T/$f" || { echo "cannot copy $f"; exit 1; }
done
# the real sources: the card gate reads the never-format table from the project's own tree, and catalog_labels.py derives
# every field's driver methods from the driver and the programs' own sources (the programs below are only placeholders
# where the tree has none)
mkdir -p "$P/src" "$P/diagnostic-tests"
cp -R "$REAL_ROOT/src/." "$P/src/" || { echo "cannot copy src"; exit 1; }
cp -R "$REAL_ROOT/diagnostic-tests/." "$P/diagnostic-tests/" || { echo "cannot copy diagnostic-tests"; exit 1; }
find "$P/src" "$P/diagnostic-tests" \( -name '*.bin' -o -name '*.lst' \) -delete
[ -f "$P/src/regression-tests/isp_rt_cards.spin2" ] || { echo "cannot find isp_rt_cards.spin2"; exit 1; }
# the never-format marker files are fixture copies made here, never the tree's: generate --write rewrites those, and a
# self-test must not change its answer when it does. They hold a card row and no marker, as the tree's do.
printf '# Card state (fixture)\n\n| Card | PSN | HS |\n|---|---|---|\n| Gigastone "Camera Plus" 64GB SDXC | `$0000_0F14` | **yes** |\n' \
    > "$STUB/fixtures/CARD-STATE.md"
printf '# Card state notes (fixture)\n\n| PSN | Note |\n|---|---|\n| `$0000_01F4` | a counterfeit, held to its own row |\n' \
    > "$STUB/fixtures/CARD-STATE-NOTES.md"
cp "$STUB/fixtures/CARD-STATE.md" "$STUB/fixtures/CARD-STATE-NOTES.md" "$P/DOCs/cards/"
cp "$REAL_ROOT/tools/lib_baton.sh" "$T/lib_baton.sh" || { echo "cannot copy lib_baton.sh"; exit 1; }
cp "$REAL_ROOT/tools/run_test.sh" "$T/run_test_real.sh" || { echo "cannot copy run_test.sh"; exit 1; }   # the real one, for the build-pin cases
chmod +x "$T/catalog_pass.sh" "$T/sheet_md5_table.sh" "$T/run_test_real.sh"
cp "$REAL_ROOT/.claude/baton-flip.conf" "$P/.claude/baton-flip.conf"   # the one scope declaration, never a copy of its value
printf '*.bin\n*.lst\nlogs/\n.pnut-cache/\n' > "$P/.gitignore"
for k in src/UTILS/SD_card_identify src/UTILS/SD_format_card src/regression-tests/SD_RT_crc_validation_tests \
         src/regression-tests/SD_RT_register_tests src/regression-tests/SD_RT_multiblock_tests \
         src/regression-tests/SD_RT_raw_sector_tests src/regression-tests/SD_RT_mount_tests \
         src/regression-tests/SD_RT_error_injection_tests diagnostic-tests/SD_card_census diagnostic-tests/SD_hs_load_arm \
         diagnostic-tests/SD_capacity_check src/regression-tests/SD_RT_lifecycle_tests src/regression-tests/SD_RT_speed_tests \
         src/UTILS/SD_performance_benchmark; do
    mkdir -p "$P/$(dirname "$k")"
    [ -f "$P/$k.spin2" ] || echo "' placeholder for $k" > "$P/$k.spin2"
done

# No compile_one.sh is made: the runner must not call it (it needs bash 4). A call would fail the build and every case.

# stub check_single_driver.sh: the gate lib_seal.sh's seal_open runs before it writes a seal's header. It passes, unless
# STUB_SINGLE_DRIVER_FAIL=1, when it fails as the real one does on a second driver.
printf '#!/bin/sh\n[ "${STUB_SINGLE_DRIVER_FAIL:-}" != 1 ] || { echo "stub: two drivers"; exit 1; }\necho "single driver: ok (stub)"\n' > "$T/check_single_driver.sh"
chmod +x "$T/check_single_driver.sh"

# stub run_test.sh: the binary's content names the program and its defines, so an md5 is stable and per-program.
#   --build-only   writes the binary, prints "BUILD-ONLY: <path> md5=<hex>", exits 0 (not counted as a run)
#   --expect-md5   compares the binary it builds with the hash, and exits 2 with a REFUSED line, before the "download",
#                  when they differ; STUB_DRIFT=<program> makes that program's build differ from the build-only one
# Otherwise it pops the scripted outcome for the program it is asked to run. The transcript it hands back gets a CLOCK
# line when the fixture has none (STUB_NOCLOCK=<programs> leaves them out) and a line of its own that makes it unique
# (STUB_NOUNIQUE=<programs> leaves that out, so two steps can hand back the same bytes).
#   --download-only <bin>  a sealed binary: nothing is built; the program and its defines are read from the binary's own
#                  "BIN <program> <defines>" bytes (a stub build's), the md5 is the file's, and the call is logged with
#                  --download-only after the expected md5, then run as any other
cat > "$T/run_test.sh" <<'EOF'
#!/bin/bash
SD="$(cd "$(dirname "$0")" && pwd)"
md5s() { if command -v md5sum >/dev/null 2>&1; then md5sum | cut -c1-32; else md5 -q; fi; }
dl=""
if [ "$1" = "--download-only" ]; then dl="$2"; src="$2"; shift 2; else src="$1"; shift; fi
base="$(basename "$(basename "$src" .spin2)" .bin)"
defs=""; bo=0; want=""; mwant=""
while [ $# -gt 0 ]; do
    case "$1" in -t) shift 2 ;; -D) defs="$defs $2"; shift 2 ;; --build-only) bo=1; shift ;; --expect-md5) want="$2"; shift 2 ;; --manifest-md5) mwant="$2"; shift 2 ;; *) shift ;; esac
done
if [ -n "$dl" ]; then
    # as the real one: a download needs both md5s (64 without), and a manifest or binary that is not the md5 it is
    # given is REFUSED (exit 6) with nothing downloaded and the step counted
    { [ -n "$want" ] && [ "$want" != none ] && [ -n "$mwant" ]; } || { echo "stub: --download-only requires --expect-md5 and --manifest-md5"; exit 64; }
    if [ "$(md5s < "$(dirname "$(dirname "$dl")")/manifest.tsv")" != "$mwant" ]; then
        printf '\033[0;31m=== REFUSED: the manifest is not md5 %s -- nothing was downloaded ===\033[0m\n' "$mwant"
        exit 6
    fi
    defs="$(sed -n 's/^BIN [^ ]*//p' "$dl" | head -1)"
    have="$(md5s < "$dl")"
else
drift=""
[ "$bo" -eq 1 ] || { [ "${STUB_DRIFT:-}" != "$base" ] || drift=" drifted"; }
printf 'BIN %s%s%s\n' "$base" "$defs" "$drift" > "${src%.spin2}.bin"
have="$(md5s < "${src%.spin2}.bin")"
fi
if [ "$bo" -eq 1 ]; then
    # STUB_BO_HOOK_AT=<program> STUB_BO_HOOK=<command>: the command runs at that program's pre-flight build
    [ "${STUB_BO_HOOK_AT:-}" != "$base" ] || eval "$STUB_BO_HOOK"
    [ "${STUB_BO_FAIL:-}" != "$base" ] || { echo "stub: compile failed"; exit 1; }
    [ "${STUB_BO_LIE:-}" != "$base" ] || have="ffffffffffffffffffffffffffffffff"
    echo "BUILD-CLOCK: clock_hz=320000000 defines=$(printf '%s' "$defs" | sed 's/^ //; s/ /,/g')"
    echo "BUILD-ONLY: ${src%.spin2}.bin md5=$have"
    exit 0
fi
n=$(cat "$STUB/count" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB/count"
# STUB_HOOK_AT=<n> STUB_HOOK=<command>: the command runs at the n-th run (an edit made to the tree during a visit)
[ "${STUB_HOOK_AT:-}" != "$n" ] || eval "$STUB_HOOK"
echo "$base$defs" >> "$STUB/calls.txt"
echo "$base$defs --expect-md5 ${want:-NONE}${dl:+ --download-only}" >> "$STUB/args.txt"
if [ -n "$want" ] && [ "$want" != "$have" ]; then
    if [ -n "$dl" ]; then
        printf '\033[0;31m=== REFUSED: sealed binary md5 %s is not the expected %s -- nothing was downloaded ===\033[0m\n' "$have" "$want"
        exit 6
    fi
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
    dest="$SD/logs/${base}_stub$n.log"
    cp "$STUB/fixtures/$logname" "$dest"
    case " ${STUB_NOCLOCK:-} " in
        *" $base "*) ;;
        *) grep -aqE 'CLOCK: *(clkfreq=)?[0-9]' "$dest" || echo "[2026-11-20T10:00:00.000] Cog0  CLOCK: 300000000" >> "$dest" ;;
    esac
    case " ${STUB_NOUNIQUE:-} " in
        *" $base "*) ;;
        *) echo "[2026-11-20T10:00:00.000] Cog0  STUBRUN $n" >> "$dest" ;;
    esac
    printf '\033[0;36mLog file: %s\033[0m\n' "$dest"
fi
[ "$code" != 2 ] || printf '\033[0;31m  EXIT 2 CAUSE: partial-run -- the download completed and the log stops short of END_SESSION (stub)\033[0m\n'
exit "$code"
EOF
chmod +x "$T/run_test.sh"
# a date that answers FAKE_TS for the visit's folder stamp, so two visits can share one second.
# STUB_DATE_HOOK=<command>: once "$STUB/date_armed" exists, the command runs at the runner's next now_utc stamp, and
# the file is removed. After an identify that passes, the next stamp is the start of the step it clears, taken before
# that step's run_test.sh call: a STUB_HOOK that arms it at the identify's run makes an edit that lands after the
# identify's own checks and before the write's run_test.sh call.
REAL_DATE="$(command -v date)"
printf '#!/bin/sh\nif [ -n "${FAKE_TS:-}" ] && [ "$*" = "-u +%%y%%m%%d-%%H%%M%%S" ]; then echo "$FAKE_TS"; exit 0; fi\nif [ -n "${STUB_DATE_HOOK:-}" ] && [ -f "$STUB/date_armed" ] && [ "$*" = "-u +%%Y-%%m-%%dT%%H:%%M:%%SZ" ]; then rm -f "$STUB/date_armed"; eval "$STUB_DATE_HOOK"; fi\nexec %s "$@"\n' "$REAL_DATE" > "$W/bin/date"
chmod +x "$W/bin/date"

# stub pnut-ts: --version, or a compile whose last argument is the .spin2: writes the .bin beside it, named by the program.
# Given -l, it also writes the listing <name>.lst with its clock line, "CLKFREQ: 320_000_000", or with STUB_NO_LISTING=1
# writes none. STUB_ARGS_LOG=<file> records its arguments, one per line.
cat > "$W/bin/pnut-ts" <<'EOF'
#!/bin/sh
[ "$1" = "--version" ] && { echo "${PNUT_STUB_VERSION:-PNut-TS: v1.55.13}"; exit 0; }
[ -z "${STUB_ARGS_LOG:-}" ] || printf '%s\n' "$@" >> "$STUB_ARGS_LOG"
listing=0
for a; do [ "$a" = "-l" ] && listing=1; last="$a"; done
case "$last" in *.spin2)
    printf 'STUBBIN %s\n' "$(basename "$last" .spin2)" > "${last%.spin2}.bin"
    if [ "$listing" = 1 ] && [ -z "${STUB_NO_LISTING:-}" ]; then
        printf 'Spin2_v49\n\nCLKMODE:   $010013FB\nCLKFREQ: 320_000_000\nXINFREQ:  20_000_000\n' > "${last%.spin2}.lst"
    fi ;;
esac
exit 0
EOF
# stub pnut-term-ts: --version, or a download that is only logged
cat > "$W/bin/pnut-term-ts" <<'EOF'
#!/bin/sh
[ "$1" = "--version" ] && { echo "${PNUT_STUB_VERSION:-PNut-TS: v1.55.13}"; exit 0; }
echo "term $*" >> "$STUB/term_calls.txt"
exit 0
EOF
chmod +x "$W/bin/pnut-ts" "$W/bin/pnut-term-ts"
export PATH="$W/bin:$PATH"
export STUB

python3 -I "$REAL_ROOT/tools/test_catalog_generate.py" emit-fixtures "$STUB/fixtures" || { echo "cannot emit fixtures"; exit 1; }

# --- fixtures this file derives from the generator's ------------------------------------------------------
# mkfix <in> <out> [--from-psn P] [--psn P] [--cid-line-from FIXTURE] [--cid-psn P] [--set-byte i=HH]...
#   --psn         the serial number in every text line (from --from-psn, or the one the REG-CID line carries) and in the CID
#   --cid-psn     CID bytes 9-12 only; the text keeps its serial number
#   --cid-line-from  the REG-CID line is taken from another fixture
#   --set-byte    one CID byte; with --psn / --cid-psn / --set-byte the CRC-7 byte is computed again
mkfix() {
    REAL_TOOLS="$REAL_ROOT/tools" FIXDIR="$STUB/fixtures" python3 -I - "$@" <<'PY'
import os, re, sys
sys.path.insert(0, os.environ["REAL_TOOLS"])
import catalog_generate as cg
fx = os.environ["FIXDIR"]
args = sys.argv[1:]
src, dst, opts = args[0], args[1], args[2:]
if not src.endswith(".log"):
    src += ".log"
text = open(os.path.join(fx, src), encoding="latin-1").read()
rx = re.compile(r"REG-CID: ((?:\$[0-9A-Fa-f]{2} ?){16})")
want = {"from-psn": None, "psn": None, "cid-line-from": None, "cid-psn": None}
sets = []
i = 0
while i < len(opts):
    key = opts[i][2:]
    if key == "set-byte":
        idx, val = opts[i + 1].split("=")
        sets.append((int(idx), int(val, 16)))
    else:
        want[key] = opts[i + 1]
    i += 2
m = rx.search(text)
cid = [int(t[1:], 16) for t in m.group(1).split()] if m else None
if want["cid-line-from"]:
    other = rx.search(open(os.path.join(fx, want["cid-line-from"]), encoding="latin-1").read())
    cid = [int(t[1:], 16) for t in other.group(1).split()]
old = want["from-psn"] or ("%08X" % int.from_bytes(bytes(cid[9:13]), "big") if cid else None)
changed = False
if want["psn"] and old:
    new = want["psn"].upper()
    text = text.replace(old, new).replace("%s_%s" % (old[:4], old[4:]), "%s_%s" % (new[:4], new[4:]))
    if cid and not want["cid-line-from"]:
        cid[9:13] = list(int(new, 16).to_bytes(4, "big"))
        changed = True
if want["cid-psn"]:
    cid[9:13] = list(int(want["cid-psn"], 16).to_bytes(4, "big"))
    changed = True
for idx, val in sets:
    cid[idx] = val
    changed = True
if cid and (changed or want["cid-line-from"]):
    if changed:
        cid[15] = (cg.crc7(cid[:15]) << 1) | 1
    line = "REG-CID: " + " ".join("$%02X" % b for b in cid)
    text = rx.sub(line, text, count=1) if m else text
open(os.path.join(fx, dst), "w", encoding="latin-1").write(text)
PY
}

# permitted_line <ident fixture>: the bench build's FORMAT-PERMITTED line for the serial number of that identify's CID
# (bytes 9-12), as isp_format_utility.spin2 cardPermitted() prints it
permitted_line() {
    local d
    d="$(grep -a 'REG-CID:' "$STUB/fixtures/${1%.log}.log" | head -1 | sed 's/.*REG-CID: *//' | awk '{ print $10 $11 $12 $13 }' | tr -d '$')"
    echo "[2026-11-20T10:00:00.000] Cog0  FORMAT-PERMITTED expect=\$$(printf '%s' "$d" | cut -c1-4)_$(printf '%s' "$d" | cut -c5-8)"
}
# mkfmt <ident fixture> <out>: a formatter transcript that names the card of that identify (its REG-CID line), lets it
# through (its FORMAT-PERMITTED line) and says it succeeded
mkfmt() {
    {
        echo "[2026-11-20T10:00:00.000] Cog0  CLOCK: 270000000"
        grep -a 'REG-CID:' "$STUB/fixtures/${1%.log}.log" | head -1
        permitted_line "$1"
        echo "[2026-11-20T10:00:00.000] Cog0  Sectors/cluster: 32"
        echo "[2026-11-20T10:00:00.000] Cog0  FORMAT SUCCESSFUL"
    } > "$STUB/fixtures/$2"
}

mkfmt ident_violet fmt_violet.log
mkfmt ident_lerdisk fmt_lerdisk.log
mkfmt ident_other fmt_other.log
{ echo "[2026-11-20T10:00:00.000] Cog0  Sectors/cluster: 32"; echo "[2026-11-20T10:00:00.000] Cog0  FORMAT SUCCESSFUL"; } > "$STUB/fixtures/fmt_nocid.log"
# a format that failed after it named the card and let it through (the bench build prints the CID before it writes)
{ grep -a 'REG-CID:' "$STUB/fixtures/ident_violet.log" | head -1; permitted_line ident_violet; cat "$STUB/fixtures/format_fail.log"; } \
    > "$STUB/fixtures/format_fail_cid.log"
# a failed format whose REG-CID line is another card's, and one whose REG-CID line is damaged (15 bytes)
{ grep -a 'REG-CID:' "$STUB/fixtures/ident_other.log" | head -1; cat "$STUB/fixtures/format_fail.log"; } > "$STUB/fixtures/format_fail_other.log"
{ grep -a 'REG-CID:' "$STUB/fixtures/ident_violet.log" | head -1 | sed 's/ \$[0-9A-F][0-9A-F] *$//'; cat "$STUB/fixtures/format_fail.log"; } \
    > "$STUB/fixtures/format_fail_damaged.log"
# a successful format without the guard's line, and one whose guard holds another serial number
grep -av 'FORMAT-PERMITTED' "$STUB/fixtures/fmt_violet.log" > "$STUB/fixtures/fmt_unguarded.log"
sed 's/FORMAT-PERMITTED expect=\$0000_0F14/FORMAT-PERMITTED expect=$0000_01F4/' "$STUB/fixtures/fmt_violet.log" > "$STUB/fixtures/fmt_guard_other.log"
# mkrefused <ident fixture or none> <reason> <out>: the bench build's refusal before its first write
mkrefused() {
    {
        echo "[2026-11-20T10:00:00.000] Cog0  CLOCK: 270000000"
        if [ "$1" = none ]; then echo "[2026-11-20T10:00:00.000] Cog0  CID-READ: status=-7"
        else grep -a 'REG-CID:' "$STUB/fixtures/${1%.log}.log" | head -1; fi
        echo "[2026-11-20T10:00:00.000] Cog0  FORMAT-REFUSED reason=$2"
        echo "[2026-11-20T10:00:00.000] Cog0  ERROR: the card is not the one this build may format"
        echo "[2026-11-20T10:00:00.000] Cog0  Nothing was written to the card."
        echo "[2026-11-20T10:00:00.000] Cog0  FORMAT FAILED!"
    } > "$STUB/fixtures/$3"
}
mkrefused ident_other wrong-card fmt_refused_wrong.log
mkrefused ident_violet never-format fmt_refused_never.log
mkrefused none unread fmt_refused_unread.log
# the card table's own words, as cardPermitted() prints refusalToken()'s answer
for w in never-format-row never-format-psn near-miss bad-table; do
    mkrefused ident_violet "$w" "fmt_refused_$w.log"
done
# bad-crc and degenerate as a misread: the CID the formatter read is not step 1's, and fails as its word says (the violet
# CID with byte 15 wrong; the violet CID with manufacturer ID $FF and its CRC-7 computed again)
sed 's/\(REG-CID: .*\) \$4D/\1 $4F/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_cid_badcrc.log"
mkfix ident_violet ident_cid_mid_ff.log --set-byte 0=FF
mkrefused ident_cid_badcrc bad-crc fmt_refused_bad-crc.log
mkrefused ident_cid_mid_ff degenerate fmt_refused_degenerate.log
# the same words for step 1's own CID, which the card gate permitted: the host and target gates disagree
for w in bad-crc degenerate; do
    mkrefused ident_violet "$w" "fmt_refused_same_$w.log"
done
# an identify that answers, names the card, and one of whose reads failed (READ-FAILED): the SD Status read
sed 's/sdstatus=0/sdstatus=-2/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_sdstatus.log"
# an identify whose CID read failed, as SD_card_identify prints it: a CID-READ line in place of REG-CID, no serial
# number printed anywhere, and answers=0 (answers is 1 only when L1 was printed)
sed -e 's/REG-CID: .*/CID-READ: status=-7/' -e 's/ID-READ: cid=0/ID-READ: cid=-7/' -e 's/mid_match=1/mid_match=0/' \
    -e 's/IDENTIFY-RESULT: answers=1/IDENTIFY-RESULT: answers=0/' \
    "$STUB/fixtures/ident_violet.log" | grep -avE 'L1:|CATALOG-CARD:|CARD-ID:|SILICON-KEY:|REG-CRC7:' > "$STUB/fixtures/ident_cidread.log"
# a stuck line: the formatter read a CID whose bytes 0-14 are all equal, printed it, and refused it unread
{ echo "[2026-11-20T10:00:00.000] Cog0  REG-CID: \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55 \$55"
  sed 's/CID-READ: status=-7/CID-READ: status=0/' "$STUB/fixtures/fmt_refused_unread.log"; } > "$STUB/fixtures/fmt_refused_stuck.log"
# the formatter could not initialize the card: no CID, no FORMAT-REFUSED line (isp_format_utility openCard)
{ echo "[2026-11-20T10:00:00.000] Cog0  CLOCK: 270000000"
  echo "[2026-11-20T10:00:00.000] Cog0  ERROR: Could not initialize SD card"
  echo "[2026-11-20T10:00:00.000] Cog0  FORMAT FAILED!"; } > "$STUB/fixtures/fmt_initfail.log"
# a gate identify whose card answered only the third CMD0 of init
sed 's/CMD0 tries 1 replies \$FFFF_FF01 last \$01/CMD0 tries 3 replies $FFFF_FF01 last $01/' \
    "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_cmd0retry.log"
# an identify whose init drew no reply to any of its five CMD0s and that still answered (an older driver's transcript)
sed 's/CMD0 tries 1 replies \$FFFF_FF01 last \$01/CMD0 tries 5 replies $FFFF_FFFF last $FF/' \
    "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_noreply.log"
# a census that exited 0 with 'instrument ok' and names the card, and printed no capability row: no answer
grep -av 'op=capability' "$STUB/fixtures/census_yes.log" > "$STUB/fixtures/census_nocap.log"
mkfix ident_lerdisk ident_max.log --psn 5BFECCD8
# the real $0000_0E2F CID bytes under an L1 that names $0000_0F14: what the card gate's table row must stop
sed 's/REG-CID: .*/REG-CID: $12 $34 $56 $41 $53 $54 $43 $00 $20 $00 $00 $0E $2F $01 $76 $A1/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_e2f_real.log"
# a near miss of that row (bytes 0-7 equal, another serial number, CRC-7 computed) under a text that names the same serial number
mkfix ident_violet ident_near.log --psn 00000E30
# a CID that carries $0000_0E2F in bytes 9-12 (one bit from that row's key: byte 0 changed) under an L1 that names
# $0000_0F14: the table's never-format-psn rule, reported as FLOOR, refuses it before the near-miss distance is judged
mkfix ident_violet ident_floor.log --cid-psn 00000E2F --set-byte 0=13
# the CID's own serial number is not the one the text prints (a CRC-7 that checks): the join
mkfix ident_lerdisk ident_join.log --cid-psn 000001F5
grep -av 'CLOCK' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_noclock.log"
# a failing register test that the generator sets aside on a dummy-CRC card (its premise is a real data CRC)
sed 's/Test #4: .*/Test #4: Register reads recover from one corrupt CRC and return the register a clean read does/' "$STUB/fixtures/suite_fail.log" > "$STUB/fixtures/suite_fail_setaside.log"
# a mid_match of 0: this read's manufacturer ID is not the one the driver holds from init
sed 's/mid_match=1/mid_match=0/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_midmatch0.log"
# incomplete cold identifies
grep -av 'IDENTIFY-RESULT' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_noresult.log"
sed 's/instrument ok/instrument BROKEN: the clock/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_broken.log"
grep -av 'instrument ok' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_nook.log"
sed 's/crc_on_after_stop=0/crc_on_after_stop=1/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_crcon.log"
sed 's/STOP: status=0/STOP: status=-3/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_stopbad.log"
grep -av 'STOP:' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_nostop.log"
sed 's/SN:\$0000_0F14/SN:$0F14/' "$STUB/fixtures/ident_violet.log" > "$STUB/fixtures/ident_shortsn.log"
# the counterfeit's census and load arm, which name the counterfeit
mkfix census_decline census_decline_l.log --from-psn 00000F14 --psn 000001F4 --cid-line-from ident_lerdisk.log
mkfix census_yes census_yes_l.log --from-psn 00000F14 --psn 000001F4 --cid-line-from ident_lerdisk.log
mkfix census_yes census_other.log --from-psn 00000F14 --psn 000001C7
mkfix load_ok load_ok_l.log --from-psn 00000F14 --psn 000001F4
# a census that exited 0 and names no card by its CID; a load arm that names another card
grep -av 'REG-CID' "$STUB/fixtures/census_yes.log" > "$STUB/fixtures/census_nocid.log"
sed 's/psn=\$00000F14/psn=$000001C7/' "$STUB/fixtures/load_ok.log" > "$STUB/fixtures/load_other.log"
# instruments whose self-check failed
for fx in census_yes census_decline load_ok cap_ok; do
    sed 's/instrument ok/instrument BROKEN: the clock/' "$STUB/fixtures/$fx.log" > "$STUB/fixtures/${fx}_broken.log"
done

# mkbench <8 hex digit PSN> <arm> <out>: a benchmark transcript in the form SD_performance_benchmark prints (its CLOCK line
# first, in the suites' form, then its CATALOG-CARD line with sysclk=), with four rows each stamped arm=<arm> and the SPI
# clock that arm means (hs_ok: 50 MHz, every other arm a standard-speed clock)
mkbench() {
    local ts="[2026-11-20T10:00:00.000] Cog0  " hz=25000000
    [ "$2" != hs_ok ] || hz=50000000
    {
        echo "${ts}* CLOCK: clkfreq=320000000 RT_CLKFREQ=320000000"
        echo "${ts}  SD Card Performance Benchmark v2.0"
        echo "${ts}CATALOG-CARD: tool=performance_benchmark drv=1.8.0 mid=\$12 pnm=ASTC prv=2.0 psn=\$$1 mdt=2023/6 sysclk=320000000 spi_hz=22857143"
        echo "${ts}CATALOG-ROW: instr=throughput run=1 op=raw_read bytes=512 avg_us=702 min_us=647 max_us=1197 kbps=729 pct_bus=23 limiter=CARD-bound spi_hz=$hz crc_val=1 crc_retries=0 crc_mismatch=0 moved=512 arm=$2"
        echo "${ts}CATALOG-ROW: instr=throughput run=1 op=raw_write bytes=512 avg_us=1529 min_us=1178 max_us=4387 kbps=334 pct_bus=10 limiter=CARD-bound spi_hz=$hz crc_val=1 crc_retries=0 crc_mismatch=0 moved=512 arm=$2"
        echo "${ts}CATALOG-ROW: instr=throughput run=1 op=file_write bytes=4096 avg_us=3227 min_us=2836 max_us=5637 kbps=1269 pct_bus=40 limiter=mixed spi_hz=$hz crc_val=1 crc_retries=0 crc_mismatch=0 moved=4096 arm=$2"
        echo "${ts}CATALOG-ROW: instr=throughput run=1 op=file_read bytes=4096 avg_us=2438 min_us=2390 max_us=2875 kbps=1680 pct_bus=53 limiter=mixed spi_hz=$hz crc_val=1 crc_retries=0 crc_mismatch=0 moved=4096 arm=$2"
        echo "${ts}  Benchmark Complete"
    } > "$STUB/fixtures/$3"
}
mkbench 00000F14 std bench_std.log
mkbench 00000F14 hs_ok bench_hs.log
mkbench 00000F14 hs_declined bench_hs_declined.log
mkbench 00000F14 hs_failed bench_hs_failed.log
mkbench 000001F4 std bench_std_l.log
mkbench 000001F4 hs_ok bench_hs_l.log
mkbench 000001C7 std bench_other.log
mkbench 00000F14 hs_ok bench_std_wrongarm.log             # a default-speed run whose rows say hs_ok
{ cat "$STUB/fixtures/bench_std.log"; echo "[2026-11-20T10:00:00.000] Cog0  ERROR: file_write moved 2048 of 4096 (status -4)"; } > "$STUB/fixtures/bench_error.log"
grep -av 'CATALOG-ROW' "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_norows.log"
# a transcript with its rows and no CATALOG-CARD line (the judge's own check: a run that exited 0 and never named the card)
grep -av 'CATALOG-CARD' "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_nocard.log"
# no clock line anywhere: not the benchmark's transcript as far as the runner can prove (its CLOCK line comes first)
grep -av 'CLOCK:' "$STUB/fixtures/bench_std.log" | sed 's/sysclk=320000000//' > "$STUB/fixtures/bench_noclock.log"
# a benchmark that printed its CLOCK line and its banner and then hung in mount or init: no CATALOG-CARD line, no rows
{ echo "[2026-11-20T10:00:00.000] Cog0  * CLOCK: clkfreq=320000000 RT_CLKFREQ=320000000"
  echo "[2026-11-20T10:00:00.000] Cog0  SD Card Performance Benchmark v2.0"
  echo "[2026-11-20T10:00:00.000] Cog0  Driver version: 1.8.0"; } > "$STUB/fixtures/bench_hang_early.log"
# the same, ending as the program ends when the card will neither mount nor initialize
{ cat "$STUB/fixtures/bench_hang_early.log"
  echo "[2026-11-20T10:00:00.000] Cog0  ERROR: mount refused for a reason other than a missing FAT32 volume (status -7)"
  echo "[2026-11-20T10:00:00.000] Cog0  ERROR: initCardOnly() also failed -- the card is not readable (status -7)"
  echo "[2026-11-20T10:00:00.000] Cog0  ERROR: the card will neither mount nor initialize -- it is not readable (status -7)"; } \
    > "$STUB/fixtures/bench_nomount.log"
# the run that fell back to the raw tier because the card holds no FAT32 volume
{ cat "$STUB/fixtures/bench_std.log"; echo "[2026-11-20T10:00:00.000] Cog0    NO FAT32 VOLUME -- the card holds no FAT32 volume to mount (mount status -9)"; } > "$STUB/fixtures/bench_novolume.log"
# the high-speed benchmark's negotiation that ended in an error (not a decline): its own line, its rows stamped arm=hs_failed
{ cat "$STUB/fixtures/bench_hs_failed.log"; echo "[2026-11-20T10:00:00.000] Cog0  ERROR: HIGH-SPEED NEGOTIATION FAILED, not a decline (status -7); this arm ran at standard speed, 22857 kHz"; } > "$STUB/fixtures/bench_hs_negfail.log"
# rows whose clock does not match their arm: a default-speed row above 25 MHz, a high-speed row at or below it
sed 's/spi_hz=25000000 crc_val/spi_hz=50000000 crc_val/' "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_std_fast.log"
sed 's/spi_hz=50000000 crc_val/spi_hz=25000000 crc_val/' "$STUB/fixtures/bench_hs.log" > "$STUB/fixtures/bench_hs_slow.log"
{ cat "$STUB/fixtures/bench_std.log"; echo "[2026-11-20T10:00:00.000] Cog0  CATALOG-ROWS-WITHHELD: the card could not be identified, so no CATALOG-ROW can be placed"; } > "$STUB/fixtures/bench_withheld.log"

git -C "$P" init -q . && git -C "$P" add -A >/dev/null 2>&1 && \
    git -C "$P" -c user.name=t -c user.email=t@t commit -q -m scratch >/dev/null 2>&1 || { echo "git setup failed"; exit 1; }
gitc() { git -C "$P" -c user.name=t -c user.email=t@t "$@"; }

# the expected-md5 table, from the runner's own mode (this is the mode the container uses)
TABLE_OUT="$("$T/catalog_pass.sh" --write-md5-table 2>&1)"; TABLE_RC=$?
expect_eq "--write-md5-table exits 0" "$TABLE_RC" 0
expect_has "--write-md5-table names the source and pnut-ts" "$TABLE_OUT" "pnut-ts v1.55.13"
expect_has "table header carries the FULL source sha" "$(head -1 "$T/catalog_md5_expected.md")" "source-sha=$(git -C "$P" log --format=%H -1) "
expect_has "a table written from a clean tree says dirty=0" "$(head -1 "$T/catalog_md5_expected.md")" "dirty=0"
expect_eq "the full sha is 40 hex digits" "$(head -1 "$T/catalog_md5_expected.md" | sed -n 's/^<!-- catalog-md5-table source-sha=\([0-9a-f]*\) .*/\1/p' | tr -d '\n' | wc -c | tr -d ' ')" 40
expect_eq "table holds the 13 binaries that are the same for every card" "$(grep -c '^| `\.\./' "$T/catalog_md5_expected.md")" 13
expect_has "the table holds the benchmark's one path (the default-speed build)" "$(cat "$T/catalog_md5_expected.md")" "SD_performance_benchmark.bin"
expect_eq "the default-speed benchmark's row is its own build, not the high-speed one" \
    "$(grep 'SD_performance_benchmark.bin' "$T/catalog_md5_expected.md" | sed 's/.*| `\([0-9a-f]*\)` |$/\1/')" \
    "$(printf 'BIN SD_performance_benchmark\n' | md5s)"
expect_lacks "the formatter, whose bench build carries the card's serial number, is not in the table" "$(cat "$T/catalog_md5_expected.md")" "SD_format_card.bin"
expect_has "the census is in the table under its define" "$(cat "$T/catalog_md5_expected.md")" "SD_card_census.bin"
expect_eq "census md5 is the -D CENSUS_ONESHOT -D SD_DBG_HSPEED build" \
    "$(grep 'SD_card_census.bin' "$T/catalog_md5_expected.md" | sed 's/.*| `\([0-9a-f]*\)` |$/\1/')" \
    "$(printf 'BIN SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED\n' | md5s)"
expect_eq "--list-binaries lists 14 files (15 builds: the benchmark's two are one source file, listed once)" "$("$T/catalog_pass.sh" --list-binaries | wc -l | tr -d ' ')" 14
expect_eq "--list-binaries names the benchmark once" "$("$T/catalog_pass.sh" --list-binaries | grep -c 'SD_performance_benchmark.bin')" 1
expect_has "--list-binaries names lifecycle" "$("$T/catalog_pass.sh" --list-binaries)" "SD_RT_lifecycle_tests.bin"
expect_has "--list-binaries names speed" "$("$T/catalog_pass.sh" --list-binaries)" "SD_RT_speed_tests.bin"
# the table is a file of the repository like the tools: committed, so a visit can pin it
gitc add tools/catalog_md5_expected.md >/dev/null 2>&1 && gitc commit -q -m table >/dev/null 2>&1

# --- scenario plumbing ------------------------------------------------------------------------------
IDN="SD_card_identify"; FMT="SD_format_card"; CEN="SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED"
CRC="SD_RT_crc_validation_tests"; REG="SD_RT_register_tests"; MB="SD_RT_multiblock_tests"; RAW="SD_RT_raw_sector_tests"
MNT="SD_RT_mount_tests"; EI="SD_RT_error_injection_tests"; HS="SD_hs_load_arm"; CAP="SD_capacity_check"
LIFE="SD_RT_lifecycle_tests"; SPD="SD_RT_speed_tests"; BEN="SD_performance_benchmark"; BENHS="SD_performance_benchmark HIGH_SPEED"
reset() {
    rm -rf "$STUB/q" "$STUB/default" "$STUB/calls.txt" "$STUB/args.txt" "$STUB/term_calls.txt" "$STUB/count" "$T/logs" "$P/tools/logs" \
           "$STUB/date_armed"
    unset STUB_DRIFT STUB_NOCLOCK STUB_NOUNIQUE CATALOG_EXPECT CATALOG_CARDS_DIR STUB_BO_FAIL STUB_BO_LIE STUB_HOOK_AT STUB_HOOK FAKE_TS \
          STUB_BO_HOOK_AT STUB_BO_HOOK STUB_DATE_HOOK
    mkdir -p "$STUB/q" "$STUB/default"
    # a healthy card: violet by default
    printf '0 ident_violet.log\n' > "$STUB/default/SD_card_identify"
    printf '0 fmt_violet.log\n' > "$STUB/default/SD_format_card"
    for s in crc_validation register multiblock raw_sector mount lifecycle speed error_injection; do
        printf '0 suite_pass.log\n' > "$STUB/default/SD_RT_${s}_tests"
    done
    # the stub's queue is per program source, so the default-speed build (3h) takes the first outcome and the -D HIGH_SPEED
    # build (5b) the second
    printf '0 bench_std.log\n' > "$STUB/default/SD_performance_benchmark"
    printf '0 bench_std.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
    printf '0 census_yes.log\n' > "$STUB/default/SD_card_census"
    printf '0 load_ok.log\n' > "$STUB/default/SD_hs_load_arm"
    printf '0 cap_ok.log\n' > "$STUB/default/SD_capacity_check"
    cp "$STUB/fixtures/CARD-STATE-NOTES.md" "$P/DOCs/cards/CARD-STATE-NOTES.md"
}
lerdisk() {   # the counterfeit $000001F4 is seated
    printf '0 ident_lerdisk.log\n' > "$STUB/default/SD_card_identify"
    printf '0 fmt_lerdisk.log\n' > "$STUB/default/SD_format_card"
    printf '0 census_decline_l.log\n' > "$STUB/default/SD_card_census"
    printf '0 load_ok_l.log\n' > "$STUB/default/SD_hs_load_arm"
    printf '0 bench_std_l.log\n' > "$STUB/default/SD_performance_benchmark"
    printf '0 bench_std_l.log\n0 bench_hs_l.log\n' > "$STUB/q/SD_performance_benchmark"
}
queue() { echo "$2" >> "$STUB/q/$1"; }       # queue <program base> "<exit> <log>"
idq() {   # idq <n> "<exit> <log>": the next n identifies answer that
    local i=0
    while [ "$i" -lt "$1" ]; do queue SD_card_identify "$2"; i=$((i + 1)); done
}
# the programs run, in order; the formatter's per-card defines are left out here and asserted on their own
calls() { [ -f "$STUB/calls.txt" ] && sed 's/ FORMAT_EXPECT_CID\( FORMAT_PSN_[0-7]_[0-9A-F]\)*//' "$STUB/calls.txt" | tr '\n' ' ' || echo ""; }
fmt_defs() {   # fmt_defs <8 hex digits>: the formatter's bench defines for that serial number, as the stub records them
    local i=0 out="FORMAT_EXPECT_CID"
    while [ "$i" -lt 8 ]; do out="$out FORMAT_PSN_${i}_$(printf '%s' "$1" | cut -c$((i + 1)))"; i=$((i + 1)); done
    echo "$out"
}
# writes_gated <calls>: "ok" when every program that writes is straight after an identify, else the first that is not
writes_gated() {
    printf '%s\n' "$1" | awk '{
        prev = ""
        for (i = 1; i <= NF; i++) {
            w = $i
            if (w == "CENSUS_ONESHOT" || w == "SD_DBG_HSPEED" || w == "HIGH_SPEED") continue
            if ((w ~ /^SD_RT_/ || w == "SD_format_card" || w == "SD_hs_load_arm" || w == "SD_capacity_check" || w == "SD_performance_benchmark") && prev != "SD_card_identify") {
                print "write " w " at word " i " follows " (prev == "" ? "nothing" : prev); exit
            }
            prev = w
        }
        print "ok"
    }'
}
# the order of a green seating of the violet card: an identify before every write (step 1 is the first format's)
# (the suites that fault the card run last: 3c, 3a, 6, then the closing identify)
HAPPY="$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
run() {   # run <args...>: sets OUTTXT and RC
    OUTTXT="$("$T/catalog_pass.sh" "$@" 2>&1)"; RC=$?
}
cdir() {   # the folder of the visit for a PSN: the seating, else the newest partial or refused folder
    local c="$T/logs/catalog" d
    if [ -d "$c/$1" ]; then echo "$c/$1"; return; fi
    d="$(ls -d "$c"/_refused/"$1"-* "$c"/_census-only/"$1"-* "$c"/_step1-only/"$1"-* 2>/dev/null | tail -1)"
    echo "$d"
}
canary() { cat "$(cdir "$1")/CANARY" 2>/dev/null; }
nfolders() { ls -d "$T/logs/catalog/$1"* 2>/dev/null | wc -l | tr -d ' '; }
tools_edit() { case "$1" in *.json) printf '\n' >> "$T/$1" ;; *) echo "# edited" >> "$T/$1" ;; esac; }
tools_restore() { gitc -C "$P" checkout -q -- "tools/$1" 2>/dev/null || git -C "$P" checkout -q -- "tools/$1"; }

# --- dry runs run nothing ---------------------------------------------------------------------
reset
run --dry-run '$00000F14'
expect_eq "dry run violet exits 0" "$RC" 0
expect_has "dry run names violet" "$OUTTXT" "Gigastone \"Camera Plus\" 64GB SDXC"
expect_has "dry run lists the census with its define" "$OUTTXT" "-D CENSUS_ONESHOT"
expect_has "dry run lists the census with the trace define" "$OUTTXT" "-D SD_DBG_HSPEED"
expect_has "dry run says every step passes --expect-md5" "$OUTTXT" "--expect-md5"
expect_has "dry run names the work folder and the promotion" "$OUTTXT" "promoted to 00000F14/"
expect_has "dry run names the pinned judging code" "$OUTTXT" "judging code pinned"
expect_has "dry run says what the reformat is preceded by" "$OUTTXT" "an identify and the card gate, then a reformat"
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
expect_has "counterfeit: the capacity check has a 600 s ceiling" "$OUTTXT" "SD_capacity_check.spin2 -t 600"
expect_has "counterfeit: dummy-CRC rule printed" "$OUTTXT" "dummy-CRC"
expect_has "counterfeit: flag sources printed" "$OUTTXT" "COUNTERFEIT-CARDS.md Known examples"
run --dry-run 00000E2F
expect_eq "never-format PSN is refused in a dry run" "$RC" 20
expect_has "never-format refusal says so" "$OUTTXT" "never-format"
expect_has "the floor layer names itself" "$OUTTXT" "the PSN floor"
run --dry-run 0000058F
expect_eq "a card that cannot run is refused" "$RC" 20
run --dry-run 33549024
expect_eq "a retired card is refused" "$RC" 20
expect_has "a retired card names its scope" "$OUTTXT" "scope retired"
run --dry-run 12345678
expect_eq "an unlisted PSN is refused" "$RC" 20
expect_has "an unlisted PSN names the override" "$OUTTXT" "--allow-unlisted"
run --dry-run --allow-unlisted 12345678
expect_eq "an unlisted PSN is planned with --allow-unlisted" "$RC" 0
expect_has "an unlisted PSN is named as such" "$OUTTXT" "not in the expectation table"
run --dry-run 'xyz'
expect_eq "a malformed PSN is a usage error" "$RC" 64
run --dry-run 5BFECCD8
expect_has "the conditional card plans step 1 only" "$OUTTXT" "conditional card; step 1 only"
run --dry-run --confirm-conditional 5BFECCD8
expect_lacks "--confirm-conditional plans the whole pass" "$OUTTXT" "conditional card; step 1 only"
expect_eq "no dry run called the stub" "$(calls)" ""

# --- every never-format layer refuses in its own words -------------------------------------------------------
reset
python3 -I - "$T/catalog_expect.json" "$W/expect_floor.json" "$W/expect_never.json" <<'PY'
import json, sys
src = json.load(open(sys.argv[1]))
a = json.loads(json.dumps(src)); a.setdefault("never_format_floor", []).append("00000F14")
json.dump(a, open(sys.argv[2], "w"))
b = json.loads(json.dumps(src)); b["cards"]["00000F14"]["flags"]["never_format"] = True
json.dump(b, open(sys.argv[3], "w"))
PY
CATALOG_EXPECT="$W/expect_floor.json" run --dry-run '$00000F14'
expect_eq "the expectation table's floor list refuses" "$RC" 20
expect_has "the expectation floor layer names itself" "$OUTTXT" "never_format_floor flag"
CATALOG_EXPECT="$W/expect_never.json" run --dry-run '$00000F14'
expect_eq "the expectation table's never_format flag refuses" "$RC" 20
expect_has "the expectation flag layer names itself" "$OUTTXT" "never_format flag"
expect_lacks "the expectation flag layer is not the floor" "$OUTTXT" "the PSN floor"
# the CARD-STATE marker, in every notation the project uses
for marker in 'Never-format: `$0000_0F14` held back' 'never format 0x00000F14' 'never-format $00000F14' 'never-format $F14'; do
    reset
    printf '\n%s\n' "$marker" >> "$P/DOCs/cards/CARD-STATE-NOTES.md"
    run --dry-run '$00000F14'
    expect_eq "marker [$marker] refuses" "$RC" 20
    expect_has "marker [$marker] names its layer" "$OUTTXT" "never-format marker in CARD-STATE"
    expect_lacks "marker [$marker] is not the floor" "$OUTTXT" "the PSN floor"
done
reset
printf '\nnever-format `$0000_03FB`\n' >> "$P/DOCs/cards/CARD-STATE.md"
run --dry-run '$00000F14'
expect_eq "a marker for another card does not refuse this one" "$RC" 0
run --dry-run '$000003FB'
expect_eq "the underscore notation marks the card it names" "$RC" 20
printf '\n$0000_0F14 is a fine card, nothing marks it\n' >> "$P/DOCs/cards/CARD-STATE.md"
run --dry-run '$00000F14'
expect_eq "a line that does not say never-format marks nothing" "$RC" 0
cp "$STUB/fixtures/CARD-STATE.md" "$P/DOCs/cards/CARD-STATE.md"

# --- refusals before anything writes ----------------------------------------------------------
reset
run '$00000E2F'
expect_eq "never-format PSN refused for a real run" "$RC" 20
expect_eq "never-format PSN: nothing ran" "$(calls)" ""
expect_eq "never-format PSN: no folder was made" "$(nfolders 00000E2F)" 0

reset
queue SD_card_identify "0 ident_other.log"      # the card seated is 000001C7, the argument says 00000F14
run '$00000F14'
expect_eq "PSN mismatch exits 20" "$RC" 20
expect_eq "PSN mismatch: only the cold identify ran" "$(calls)" "$IDN "
expect_has "PSN mismatch is a CANARY" "$(canary 00000F14)" "PSN-MISMATCH"
expect_eq "a refused visit is never a seating: no <PSN>/ folder" "$([ -d "$T/logs/catalog/00000F14" ] && echo yes || echo no)" no
expect_eq "a refused visit is kept whole under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
expect_eq "a refused visit leaves no work folder" "$(ls -d "$T/logs/catalog"/_work-* 2>/dev/null | wc -l | tr -d ' ')" 0
expect_has "a refused visit's transcript is in its folder" "$(ls "$(cdir 00000F14)")" "1-identify-cold.log"

reset
queue SD_card_identify "0 ident_never.log"      # a CID with PSN $00000E2F under another card's text: the PSN check stops it
run '$00000F14'
expect_eq "a seated never-format card exits 20" "$RC" 20
expect_eq "a seated never-format card: nothing but the identify ran" "$(calls)" "$IDN "

# the gate's layers, each reached by a transcript the earlier checks let through (L1 and the argument say $00000F14)
reset
queue SD_card_identify "0 ident_e2f_real.log"   # the real $0000_0E2F CID under an L1 of $00000F14
run '$00000F14'
expect_eq "the real E2F CID under another L1 exits 20" "$RC" 20
expect_eq "the real E2F CID: nothing but the identify ran" "$(calls)" "$IDN "
expect_has "the real E2F CID is stopped by the table row" "$(canary 00000F14)" "never-format row"
expect_has "the real E2F CID is a CARD-GATE canary" "$(canary 00000F14)" "CARD-GATE"

reset
queue SD_card_identify "0 ident_near.log"
run --allow-unlisted '$00000E30'
expect_eq "a near miss of the E2F row exits 20" "$RC" 20
expect_eq "a near miss: nothing but the identify ran" "$(calls)" "$IDN "
expect_has "a near miss is stopped as a near miss" "$(canary 00000E30)" "near miss"
expect_lacks "a near miss is not the floor" "$(canary 00000E30)" "FLOOR"

reset
queue SD_card_identify "0 ident_floor.log"
run '$00000F14'
expect_eq "a CID that carries the never-format serial number exits 20" "$RC" 20
expect_has "the never-format serial number is stopped as FLOOR" "$(canary 00000F14)" "FLOOR"
expect_has "the never-format serial number is stopped by the table's row of that card" "$(canary 00000F14)" "the serial number of the card that table line"
expect_lacks "the never-format serial number is not the never-format row's key" "$(canary 00000F14)" "never-format row"
expect_eq "the never-format serial number: nothing but the identify ran" "$(calls)" "$IDN "

reset
queue SD_card_identify "0 ident_join.log"       # CID bytes 9-12 say $01F5, every text says $01F4
run '$000001F4'
expect_eq "a CID that names another serial number exits 20" "$RC" 20
expect_has "the join is stopped as a join" "$(canary 000001F4)" "PSN-JOIN"
expect_eq "the join: nothing but the identify ran" "$(calls)" "$IDN "

reset
queue SD_card_identify "0 ident_midmatch0.log"
run '$00000F14'
expect_eq "a mid_match of 0 exits 20" "$RC" 20
expect_has "mid_match=0 is named" "$(canary 00000F14)" "MID-MATCH"
expect_eq "mid_match=0: nothing but the identify ran" "$(calls)" "$IDN "

# step 1 must be a whole identify
for fx in noresult broken nook crcon stopbad nostop; do
    reset
    queue SD_card_identify "0 ident_$fx.log"
    run '$00000F14'
    expect_eq "an incomplete cold identify ($fx) exits 20" "$RC" 20
    expect_eq "an incomplete cold identify ($fx): nothing but the identify ran" "$(calls)" "$IDN "
    expect_has "an incomplete cold identify ($fx) is a CARD-GATE canary" "$(canary 00000F14)" "step-1 transcript"
done
reset
queue SD_card_identify "0 ident_shortsn.log"
run '$00000F14'
expect_eq "a serial number printed in 4 digits exits 20, not zero-padded into a match" "$RC" 20
expect_eq "a short serial number: nothing but the identify ran" "$(calls)" "$IDN "
for code in 4 5; do
    reset
    queue SD_card_identify "$code ident_violet.log"
    run '$00000F14'
    expect_eq "a cold identify that ends with run_test.sh exit $code exits 20" "$RC" 20
    expect_has "exit $code at step 1 is an instrument fault" "$(canary 00000F14)" "INSTRUMENT FAULT"
    expect_eq "exit $code at step 1: nothing but the identify ran" "$(calls)" "$IDN "
done
reset
queue SD_card_identify "3 ident_violet.log"
run '$00000F14'
expect_eq "a hung cold identify exits 10 even with an L1 printed" "$RC" 10
expect_eq "a hung cold identify: nothing but the identify ran" "$(calls)" "$IDN "

reset
queue SD_card_identify "0 ident_none.log"
run '$00000F14'
expect_eq "no answer at step 1 exits 10" "$RC" 10
expect_eq "no answer at step 1: nothing else ran" "$(calls)" "$IDN "
expect_has "no answer at step 1 is recorded" "$(canary 00000F14)" "did not answer the cold identify"
expect_eq "no answer at step 1: the folder is under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1

# a cold identify that answers, names the card, and one of whose reads failed: READ-FAILED is the card's side failing,
# never a refusal of the card: nothing written, the rest skipped and recorded, a power cycle owed (plan 4.1 and 8: 10)
reset
queue SD_card_identify "0 ident_sdstatus.log"
run '$00000F14'
expect_eq "a failed read at step 1 ends the visit 10, not 20" "$RC" 10
expect_eq "a failed read at step 1: nothing but the identify ran" "$(calls)" "$IDN "
expect_has "a failed read at step 1 is a READ-FAILED canary with the gate's line" "$(canary 00000F14)" "step 1: READ-FAILED: card gate: READ-FAILED (step-1 transcript: the ID-READ line shows sdstatus=-2"
expect_has "a failed read at step 1 names the plan's end" "$(canary 00000F14)" "a power cycle and one retry are Stephen's (plan section 8"
expect_lacks "a failed read at step 1 is not a refusal of the card" "$OUTTXT" "the card gate refuses"
expect_has "a failed read at step 1: every later step is recorded as skipped for it" "$(grep '^3a	' "$(cdir 00000F14)/steps.tsv")" "a read of the card failed at the cold identify (READ-FAILED)"
expect_eq "a failed read at step 1: the folder is under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
expect_eq "a failed read at step 1: no seating folder" "$([ -d "$T/logs/catalog/00000F14" ] && echo yes || echo no)" no
# a cold identify whose CID read failed says answers=0: the same exit, 10, as a card that does not answer, never 20
reset
queue SD_card_identify "0 ident_cidread.log"
run '$00000F14'
expect_eq "a failed CID read at step 1 ends the visit 10, not 20" "$RC" 10
expect_eq "a failed CID read at step 1: nothing but the identify ran" "$(calls)" "$IDN "
expect_lacks "a failed CID read at step 1 is not a refusal of the card" "$OUTTXT" "REFUSED"

reset
queue SD_card_identify "0 ident_badcid.log"      # the serial number is right, the CID's CRC-7 byte is not
run '$00000F14'
expect_eq "a CID the card gate refuses exits 20" "$RC" 20
expect_eq "a refused CID: nothing but the identify ran" "$(calls)" "$IDN "
expect_has "a refused CID is a CANARY naming the gate" "$(canary 00000F14)" "CARD-GATE"
expect_has "the gate's reason is the CRC-7" "$(canary 00000F14)" "CRC-7"
expect_has "a refused CID says nothing was written" "$OUTTXT" "nothing was written"

reset
queue SD_card_identify "0 ident_nocid.log"       # an answer with no REG-CID line: the gate cannot judge it
run '$00000F14'
expect_eq "an identify with no REG-CID exits 20" "$RC" 20
expect_eq "no REG-CID: nothing but the identify ran" "$(calls)" "$IDN "
expect_has "no REG-CID is a CANARY naming the gate" "$(canary 00000F14)" "CANNOT JUDGE"

reset
mv "$T/catalog_md5_expected.md" "$W/table.keep"
run '$00000F14'
expect_eq "no md5 table refuses" "$RC" 20
expect_eq "no md5 table: nothing ran" "$(calls)" ""
cp "$W/table.keep" "$T/catalog_md5_expected.md"

reset
sed 's/`[0-9a-f]\{32\}` |$/`00000000000000000000000000000000` |/' "$T/catalog_md5_expected.md" > "$W/table.bad"
run --allow-dirty --md5-table "$W/table.bad" '$00000F14'
expect_eq "a moved md5 refuses" "$RC" 20
expect_has "the refusal names the binary" "$OUTTXT" "md5 differs"
expect_eq "a moved md5: nothing ran on the card" "$(calls)" ""
expect_eq "a moved md5: the folder is kept under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1

reset
sed 's/source-sha=[0-9a-f]*/source-sha=0000000000000000000000000000000000000000/' "$T/catalog_md5_expected.md" > "$W/table.stale"
run --allow-dirty --md5-table "$W/table.stale" '$00000F14'
expect_eq "a table written for another source refuses" "$RC" 20
expect_has "the stale table refusal names both shas" "$OUTTXT" "the md5 table was written for source 0000000000000000000000000000000000000000"
expect_eq "a stale table: nothing ran" "$(calls)" ""

reset
sed 's/dirty=0/dirty=1/' "$T/catalog_md5_expected.md" > "$W/table.dirty"
run --allow-dirty --md5-table "$W/table.dirty" '$00000F14'
expect_eq "a table that carries dirty=1 refuses, even with --allow-dirty" "$RC" 20
expect_has "the dirty table refusal says dirty" "$OUTTXT" "uncommitted changes"
expect_eq "a dirty table: nothing ran" "$(calls)" ""
sed 's/ dirty=0//' "$T/catalog_md5_expected.md" > "$W/table.nodirty"
run --allow-dirty --md5-table "$W/table.nodirty" '$00000F14'
expect_eq "a table that does not say dirty=0 refuses" "$RC" 20

reset
PNUT_STUB_VERSION="PNut-TS: v1.55.11" run '$00000F14'
expect_eq "a wrong pnut-ts refuses" "$RC" 20
expect_has "the refusal names the pin" "$OUTTXT" "v1.55.13"
expect_eq "a wrong pnut-ts: nothing ran" "$(calls)" ""

reset
PNUT_STUB_VERSION="PNut-TS: v1.55.12" run '$00000F14'
expect_eq "the former pin v1.55.12 is now a wrong pnut-ts and refuses" "$RC" 20
expect_has "that refusal names the new pin" "$OUTTXT" "v1.55.13"
expect_eq "the former pin: nothing ran" "$(calls)" ""

reset
mv "$W/bin/pnut-term-ts" "$W/pnut-term-ts.keep"
run '$00000F14'
mv "$W/pnut-term-ts.keep" "$W/bin/pnut-term-ts"
expect_eq "a missing pnut-term-ts refuses" "$RC" 20
expect_has "the refusal names the terminal" "$OUTTXT" "pnut-term-ts"
expect_eq "a missing pnut-term-ts: nothing ran" "$(calls)" ""

reset
echo "' edited" >> "$P/src/UTILS/SD_card_identify.spin2"
run '$00000F14'
expect_eq "a dirty source tree refuses" "$RC" 20
expect_has "the refusal names uncommitted changes" "$OUTTXT" "uncommitted"
git -C "$P" checkout -q -- src/UTILS/SD_card_identify.spin2

reset
mv "$P/.claude/baton-flip.conf" "$W/conf.keep"
run '$00000F14'
mv "$W/conf.keep" "$P/.claude/baton-flip.conf"
expect_eq "an unreadable source scope refuses (the source SHA is unknown)" "$RC" 20
expect_has "the unknown-source refusal says so" "$OUTTXT" "source SHA is unknown"

# --- the judging code is pinned -----------------------------------------------------------------------------------
for tool in card_gate.py catalog_generate.py catalog_pass.sh catalog_expect.json lib_verdict.sh run_test.sh; do
    reset
    tools_edit "$tool"
    run '$00000F14'
    expect_eq "a modified $tool refuses the visit" "$RC" 20
    expect_has "the $tool refusal names it" "$OUTTXT" "$tool(modified)"
    expect_eq "a modified $tool: nothing ran" "$(calls)" ""
    git -C "$P" checkout -q -- "tools/$tool"
done
reset
tools_edit card_gate.py
run --allow-dirty '$00000F14'
expect_eq "--allow-dirty runs the visit with a modified card_gate.py" "$RC" 0
expect_has "--allow-dirty records a DIRTY-TOOLS canary" "$(canary 00000F14)" "DIRTY-TOOLS"
expect_has "build.txt says which tool was not clean" "$(cat "$T/logs/catalog/00000F14/build.txt")" "dirty_tools=card_gate.py(modified)"
git -C "$P" checkout -q -- tools/card_gate.py

# --- the happy path ---------------------------------------------------------------------------------
reset
run '$00000F14'
expect_eq "happy path exits 0" "$RC" 0
expect_eq "happy path order (an identify and the gate precede every write; step 1 is the first format's)" "$(calls)" "$HAPPY"
expect_eq "happy path: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
expect_eq "happy path: every format step builds the formatter with this card's bench defines" \
    "$(grep -c "^SD_format_card $(fmt_defs 00000F14) --expect-md5 " "$STUB/args.txt")" "$(grep -c '^SD_format_card' "$STUB/args.txt")"
expect_eq "happy path: two format steps ran" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 2
D="$T/logs/catalog/00000F14"
expect_eq "happy path: each format step is pinned to this visit's own build of the formatter" \
    "$(grep '^SD_format_card' "$STUB/args.txt" | sed 's/.*--expect-md5 //' | sort -u)" \
    "$(printf 'BIN SD_format_card %s\n' "$(fmt_defs 00000F14)" | md5s)"
expect_has "happy path: md5.tsv names the formatter's md5 as this visit's build" "$(grep '^format' "$D/md5.tsv")" "this visit's build (FORMAT_EXPECT_CID FORMAT_PSN_0_0"
expect_has "happy path: build.txt records the formatter's defines" "$(cat "$D/build.txt")" "format_card_defs=$(fmt_defs 00000F14)"
expect_has "happy path: the dry plan's formatter line carries the defines" "$("$T/catalog_pass.sh" --dry-run '$00000F14' 2>&1)" "-D FORMAT_EXPECT_CID -D FORMAT_PSN_0_0"
expect_eq "happy path: promoted to <PSN>/, no work folder left" "$(ls -d "$T/logs/catalog"/_work-* 2>/dev/null | wc -l | tr -d ' ')" 0
expect_eq "happy path: census built with both defines" "$(grep -c '^SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED$' "$STUB/calls.txt")" 1
expect_eq "happy path: every step passed --expect-md5 with a hash" "$(grep -c -- '--expect-md5 [0-9a-f]\{32\}$' "$STUB/args.txt")" "$(grep -c . "$STUB/args.txt")"
expect_lacks "happy path: no step ran without an expected md5" "$(cat "$STUB/args.txt")" "NONE"
expect_has "happy path: the census step carries its hash" "$(grep '^SD_card_census' "$STUB/args.txt")" "--expect-md5 $(printf 'BIN SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED\n' | md5s)"
expect_has "happy path: the run log ends with one CANARY count and one PREMISE-INVALID count" "$(tail -4 "$D/run.log")" "CANARY lines: 0; PREMISE-INVALID: 0"
expect_eq "happy path: no canary" "$(cat "$D/CANARY" | wc -l | tr -d ' ')" 0
expect_eq "happy path: steps.tsv has a header, a row per step run or gate, the skipped 6b, and the visit's end" "$(grep -c . "$D/steps.tsv")" 31
expect_eq "happy path: steps.tsv's last row is the visit's end with its exit code" "$(tail -1 "$D/steps.tsv" | cut -f1,3,4)" "visit	end	0"
expect_eq "happy path: build.txt ends with the visit's exit code" "$(tail -1 "$D/build.txt")" "visit_exit=0"
expect_has "steps.tsv records the census clock" "$(grep -P '^4\t' "$D/steps.tsv" 2>/dev/null || grep '^4	' "$D/steps.tsv")" "320000000"
expect_eq "every transcript was kept (28 and run.log)" "$(ls "$D"/*.log | wc -l | tr -d ' ')" 29
expect_has "build.txt records the source sha" "$(cat "$D/build.txt")" "source_sha="
expect_has "build.txt pins catalog_pass.sh by hash and state" "$(cat "$D/build.txt")" "pin: catalog_pass.sh hash="
expect_has "build.txt pins card_gate.py as clean" "$(cat "$D/build.txt")" "state=clean"
expect_eq "build.txt pins fourteen files (catalog_labels.py among them)" "$(grep -c '^pin: ' "$D/build.txt")" 14
for f in lib_scope.sh lib_baton.sh lib_seal.sh run_regression.sh sheet_md5_table.sh isp_rt_cards.spin2; do
    expect_has "build.txt pins $f" "$(cat "$D/build.txt")" "pin: $f hash="
done
expect_has "build.txt records the scope declaration by its hash" "$(cat "$D/build.txt")" "pin-info: baton-flip.conf hash=$(git -C "$P" hash-object "$P/.claude/baton-flip.conf")"
expect_has "build.txt pins the md5 table" "$(cat "$D/build.txt")" "pin: catalog_md5_expected.md hash="
for f in tools/card_gate.py tools/catalog_generate.py src/regression-tests/isp_rt_cards.spin2; do
    expect_eq "the visit ran a pinned copy of $f, equal to the pin" "$(git -C "$P" hash-object "$D/pinned/$f" 2>/dev/null)" "$(git -C "$P" hash-object "$P/$f")"
done
expect_eq "the visit ran a pinned copy of the expectation table" "$(git -C "$P" hash-object "$D/pinned/tools/catalog_expect.json" 2>/dev/null)" "$(git -C "$P" hash-object "$T/catalog_expect.json")"
expect_eq "build.txt: a clean visit lists no dirty tool" "$(grep '^dirty_tools=' "$D/build.txt")" "dirty_tools="
expect_has "build.txt records the expectation table path" "$(cat "$D/build.txt")" "catalog_expect_path=$T/catalog_expect.json"
expect_has "build.txt records the card-state directory" "$(cat "$D/build.txt")" "catalog_cards_dir="
expect_eq "the pin hash is git's own" "$(grep '^pin: card_gate.py' "$D/build.txt" | sed 's/.*hash=\([0-9a-f]*\) .*/\1/')" "$(git -C "$P" hash-object "$T/card_gate.py")"
expect_eq "md5.tsv has the 15 binaries" "$(grep -c . "$D/md5.tsv")" 16
expect_has "happy path: the pre-write identifies have their own transcripts" "$(ls "$D")" "pre-3b-identify-before-3b.log"
# a reformat followed the load arm (always): the second format call is after SD_hs_load_arm
seq_str="$(tr '\n' ' ' < "$STUB/calls.txt")"
expect_lacks "happy path: no reformat after a green run except the one the load arm forces" "${seq_str%SD_hs_load_arm*}" "SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED SD_format_card"
expect_has "happy path: the pre-reformat identify has its own transcript" "$(ls "$D")" "pre-rf1-identify-before-rf1.log"
expect_has "happy path says every step ran" "$OUTTXT" "DONE: every step ran or was skipped by scope"

# --- lifecycle, speed and the benchmark: steps 3f, 3g, 3h and 5b (visit 2) ------------------------------------------------
reset
run '$00000F14'
D="$T/logs/catalog/00000F14"
for s in 3f 3g 3h 5b; do
    expect_eq "step $s ran, exit 0" "$(grep "^$s	" "$D/steps.tsv" | cut -f3,4)" "ran	0"
done
expect_has "lifecycle takes the roster's timeout" "$(cat "$D/run.log")" "SD_RT_lifecycle_tests.spin2 -t 120"
expect_has "speed takes the roster's timeout" "$(cat "$D/run.log")" "SD_RT_speed_tests.spin2 -t 120"
expect_has "the benchmark takes 300 s" "$(cat "$D/run.log")" "[step 3h] benchmark: run_test.sh src/UTILS/SD_performance_benchmark.spin2 -t 300 --expect-md5"
expect_has "the high-speed benchmark is the same source built -D HIGH_SPEED" "$(cat "$STUB/calls.txt")" "SD_performance_benchmark HIGH_SPEED"
expect_eq "the default-speed benchmark has no -D symbol (a bare build runs at 320 MHz)" "$(grep -c '^SD_performance_benchmark$' "$STUB/calls.txt")" 1
expect_eq "the two benchmark builds expect two different md5s" "$(grep '^SD_performance_benchmark' "$STUB/args.txt" | sed 's/.*--expect-md5 //' | sort -u | wc -l | tr -d ' ')" 2
expect_has "the high-speed benchmark is pinned to this visit's own build of it" "$(grep 'benchmark_hs' "$D/md5.tsv")" "-D HIGH_SPEED"
expect_eq "a green seating: no reformat follows the benchmarks (the program restores what it writes)" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 2
expect_has "the benchmark's clock is named by the CLOCK line it prints first" "$(grep '^3h	' "$D/steps.tsv")" "320000000"
expect_has "5b's clock is named the same way" "$(grep '^5b	' "$D/steps.tsv")" "320000000"
expect_eq "a green seating: the benchmark steps drew no CANARY (the clock the plan names for them is the clock they ran at)" "$(canary 00000F14 | grep -c -E 'step (3h|5b):')" 0
expect_eq "the benchmarks' transcripts are kept" "$(ls "$D" | grep -Ec '^(3h-benchmark|5b-benchmark-hs).log$')" 2
# the benchmark's default timeout is run_shipped_programs.sh's, and CATALOG_BENCH_TIMEOUT overrides it
expect_eq "the benchmark's timeout is run_shipped_programs.sh's own" "$(sed -n 's/.*SD_performance_benchmark.spin2"; SP_TIMEOUT=\([0-9]*\).*/\1/p' "$REAL_ROOT/tools/run_shipped_programs.sh")" 300
CATALOG_BENCH_TIMEOUT=88 run --dry-run '$00000F14'
expect_has "CATALOG_BENCH_TIMEOUT sets 3h's timeout" "$OUTTXT" "SD_performance_benchmark.spin2 -t 88"
expect_has "the dry plan lists step 3h" "$OUTTXT" "3h  benchmark"
expect_has "the dry plan lists step 5b with its define" "$OUTTXT" "-t 88 -D HIGH_SPEED"
expect_has "the dry plan lists lifecycle and speed" "$OUTTXT" "3g  speed"

# a red in one of the new steps ends that step, not the seating
for pair in "lifecycle:3f" "speed:3g"; do
    sname="${pair%%:*}"; id="${pair##*:}"; s="$sname"
    reset
    queue SD_RT_${sname}_tests "5 suite_fail.log"
    run '$00000F14'
    expect_eq "a red ${sname} ends the step, not the seating" "$RC" 0
    expect_has "a red ${sname} is a CANARY at step $id" "$(canary 00000F14)" "step $id: FAIL in test(s)"
    expect_eq "a red $sname: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
    expect_eq "a red $sname: the seating went on to error_injection" "$(calls | grep -c SD_RT_error_injection_tests)" 1
    expect_eq "a red $sname: the card was reformatted before the next writing step" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 3
done
reset
queue SD_RT_lifecycle_tests "3 suite_hang.log"
run '$00000F14'
expect_eq "a lifecycle hang with an answering card goes on" "$RC" 0
expect_has "a lifecycle hang is a CANARY at 3f" "$(canary 00000F14)" "step 3f: run_test.sh exit 3"
reset
printf '5 bench_std.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
run '$00000F14'
expect_eq "a red benchmark (exit 5) ends the step, not the seating" "$RC" 0
expect_has "a red benchmark is a CANARY at 3h" "$(canary 00000F14)" "step 3h: run_test.sh exit 5"
expect_has "the seating went on to the high-speed benchmark" "$(calls)" "$BENHS"
expect_eq "a red benchmark: the card was reformatted before the next writing step (3 formats: step 2, that one, the load arm's)" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 3
reset
printf '0 bench_std.log\n5 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
run '$00000F14'
expect_eq "a red high-speed benchmark (exit 5) ends the step, not the seating" "$RC" 0
expect_has "a red high-speed benchmark is a CANARY at 5b" "$(canary 00000F14)" "step 5b: run_test.sh exit 5"
expect_eq "a red high-speed benchmark: reformatted before the next writing step, then the faulting suites" "$(calls | sed 's/.*SD_performance_benchmark HIGH_SPEED//')" " $IDN $FMT $IDN $MB $IDN $CRC $IDN $EI $IDN "
reset
printf '3 bench_norows.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
run '$00000F14'
expect_eq "a benchmark hang with an answering card goes on" "$RC" 0
expect_has "a benchmark hang is a CANARY at 3h" "$(canary 00000F14)" "step 3h: run_test.sh exit 3"
# A benchmark that hangs before it names the card (the transcript has its CLOCK line and banner, NO CATALOG-CARD line and
# no rows) is still the benchmark's own transcript: the step takes the hang path (the recovery identify, the reformat),
# the seating goes on, and the figures it recorded for the step are withheld. Not an infrastructure stop (exit 30).
for fx in bench_hang_early bench_nomount; do
    reset
    printf '3 %s.log\n0 bench_hs.log\n' "$fx" > "$STUB/q/SD_performance_benchmark"
    run '$00000F14'
    D="$T/logs/catalog/00000F14"
    expect_eq "a benchmark that hung before its CATALOG-CARD ($fx): the seating goes on, exit 0 and not 30" "$RC" 0
    expect_has "$fx: the hang is a CANARY at 3h" "$(canary 00000F14)" "step 3h: run_test.sh exit 3"
    expect_lacks "$fx: it is no TRANSCRIPT-IDENTITY stop" "$(canary 00000F14)" "TRANSCRIPT-IDENTITY"
    expect_eq "$fx: the transcript has no CATALOG-CARD line and no rows" "$(grep -acE 'CATALOG-CARD|CATALOG-ROW' "$D/3h-benchmark.log")" 0
    expect_has "$fx: the recovery identify ran" "$(ls "$D")" "R1-identify-after-3h.log"
    expect_eq "$fx: the card was reformatted after the hang (3 formats: step 2, that one, the load arm's)" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 3
    expect_has "$fx: the seating went on to the high-speed benchmark" "$(calls)" "$BENHS"
    expect_eq "$fx: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
    expect_has "$fx: 3h's figures are withheld in fields.tsv" "$(grep '^benchmark.figures	' "$D/fields.tsv")" "figures WITHHELD"
    expect_has "$fx: 5b's figures are recorded" "$(grep '^benchmark_hs.figures	' "$D/fields.tsv")" "rows=4 arms=hs_ok"
done
# the same hang with a card that does not answer afterwards: the remaining steps are skipped and recorded, exit 10
reset
printf '3 bench_hang_early.log\n' > "$STUB/q/SD_performance_benchmark"
idq 7 "0 ident_violet.log"                 # step 1 and the gates of 3b, 3d-3h
queue SD_card_identify "5 ident_none.log"  # R1
run '$00000F14'
expect_eq "a benchmark that hung before its CATALOG-CARD with a card that does not answer afterwards exits 10" "$RC" 10
expect_has "that is a CANARY of the silent identify" "$(canary 00000F14)" "step R1: the card does not answer"
expect_lacks "that is no TRANSCRIPT-IDENTITY stop" "$(canary 00000F14)" "TRANSCRIPT-IDENTITY"
expect_lacks "the high-speed benchmark did not run" "$(calls)" "HIGH_SPEED"
expect_has "the later steps are recorded as skipped" "$(grep '^5b	' "$T/logs/catalog/00000F14/steps.tsv")" "skipped"
# what the runner judges of a benchmark that exited 0
benchcase() {   # benchcase <title> <3h/5b fixture pair queue text> <canary text> [<3h|5b>]
    reset
    printf '%b' "$2" > "$STUB/q/SD_performance_benchmark"
    run '$00000F14'
    expect_eq "$1: the seating goes on" "$RC" 0
    expect_has "$1: is a CANARY" "$(canary 00000F14)" "$3"
}
benchcase "default-speed rows that are not arm=std" "0 bench_std_wrongarm.log\n0 bench_hs.log\n" "step 3h: BENCHMARK-ARM: 4 of 4 CATALOG-ROW line(s) are not arm=std"
benchcase "a high-speed benchmark whose card declined" "0 bench_std.log\n0 bench_hs_declined.log\n" "step 5b: BENCHMARK-ARM: 4 of 4 CATALOG-ROW line(s) are not arm=hs_ok"
benchcase "a high-speed benchmark whose negotiation failed" "0 bench_std.log\n0 bench_hs_failed.log\n" "step 5b: BENCHMARK-ARM"
benchcase "a benchmark with an ERROR: line" "0 bench_error.log\n0 bench_hs.log\n" "step 3h: BENCHMARK: 1 ERROR: line(s)"
expect_eq "an ERROR: line (a region not restored) forces a reformat before the next writing step" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 3
# the program's own skipped tiers and the write rows a non-READ_ONLY build must print
{ cat "$STUB/fixtures/bench_std.log"; echo "[2026-11-20T10:00:00.000] Cog0  TIER SKIPPED: the raw write tier did not run: no run of free clusters"; } > "$STUB/fixtures/bench_tier.log"
grep -av 'op=raw_write' "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_noraw.log"
grep -av 'op=file_write' "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_nofile.log"
benchcase "a benchmark that printed TIER SKIPPED:" "0 bench_tier.log\n0 bench_hs.log\n" "step 3h: BENCHMARK-TIER: 1 TIER SKIPPED: line(s)"
benchcase "a high-speed benchmark that printed TIER SKIPPED:" "0 bench_std.log\n0 bench_tier.log\n" "step 5b: BENCHMARK-TIER: 1 TIER SKIPPED: line(s)"
benchcase "a benchmark with no raw_write row" "0 bench_noraw.log\n0 bench_hs.log\n" "step 3h: BENCHMARK-TIER: no op=raw_write CATALOG-ROW line"
benchcase "a benchmark with no file_write row" "0 bench_std.log\n0 bench_nofile.log\n" "step 5b: BENCHMARK-TIER: no op=file_write CATALOG-ROW line"
benchcase "a benchmark with no rows" "0 bench_norows.log\n0 bench_hs.log\n" "step 3h: BENCHMARK: no CATALOG-ROW line"
benchcase "a benchmark that withheld its rows" "0 bench_withheld.log\n0 bench_hs.log\n" "CATALOG-ROWS-WITHHELD"
# every branch of the judge is reachable: a run that exited 0 and printed its CLOCK line but never named the card (rows and
# no CATALOG-CARD line), one that fell back to the raw tier for want of a volume, and one that ended on its mount error
benchcase "a benchmark that exited 0 with no CATALOG-CARD line" "0 bench_nocard.log\n0 bench_hs.log\n" "step 3h: BENCHMARK: the transcript has no CATALOG-CARD line naming a serial number"
benchcase "a benchmark that found no FAT32 volume" "0 bench_novolume.log\n0 bench_hs.log\n" "step 3h: BENCHMARK: no FAT32 volume after the format"
benchcase "a benchmark that ended on 'the card will neither mount nor initialize'" "0 bench_nomount.log\n0 bench_hs.log\n" "step 3h: BENCHMARK: 3 ERROR: line(s)"
expect_has "that run has no CATALOG-CARD line either" "$(canary 00000F14)" "step 3h: BENCHMARK: the transcript has no CATALOG-CARD line"
expect_has "and no rows" "$(canary 00000F14)" "step 3h: BENCHMARK: no CATALOG-ROW line"
# the SPI clock each arm's rows ran at: std at most 25 MHz, hs_ok above it
benchcase "default-speed rows that ran above 25 MHz" "0 bench_std_fast.log\n0 bench_hs.log\n" "step 3h: BENCHMARK-SPEED: 4 arm=std CATALOG-ROW line(s)"
benchcase "high-speed rows that ran at 25 MHz" "0 bench_std.log\n0 bench_hs_slow.log\n" "step 5b: BENCHMARK-SPEED: 4 arm=hs_ok CATALOG-ROW line(s)"
# the high-speed negotiation's own error line is the arm's canary, never a failed transfer: no reformat on its account
benchcase "a high-speed benchmark whose negotiation ended in an error" "0 bench_std.log\n0 bench_hs_negfail.log\n" "step 5b: BENCHMARK-HS: the high-speed negotiation failed with an error"
expect_lacks "a failed negotiation is not a transfer that was not whole" "$(canary 00000F14)" "ERROR: line(s)"
expect_eq "a failed negotiation forces no reformat on its own (the 2 formats are step 2 and the load arm's)" "$(grep -c '^SD_format_card' "$STUB/args.txt")" 2
# the figures of a run the judge did not pass are withheld, in fields.tsv, from the figures of a run it passed
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "a 5b the judge did not pass: its figures are withheld" "$(grep '^benchmark_hs.figures	' "$F")" "figures WITHHELD"
expect_has "a 3h the judge passed: its figures are recorded" "$(grep '^benchmark.figures	' "$F")" "raw_read:512:729"
benchcase "default-speed rows that are not arm=std" "0 bench_std_wrongarm.log\n0 bench_hs.log\n" "step 3h: BENCHMARK-ARM"
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "a 3h the judge did not pass: its figures are withheld, and the text says the run exited 0" "$(grep '^benchmark.figures	' "$F")" "figures WITHHELD: the run exited 0 and the judge (or the clock check) did not pass step 3h"
# a run at another clock than the plan names (the checker's CANARY, not the judge's) withholds the figures too
sed -e 's/clkfreq=320000000 RT_CLKFREQ=320000000/clkfreq=300000000 RT_CLKFREQ=300000000/' -e 's/sysclk=320000000/sysclk=300000000/' \
    "$STUB/fixtures/bench_std.log" > "$STUB/fixtures/bench_std_300.log"
benchcase "a default-speed benchmark that ran at 300 MHz" "0 bench_std_300.log\n0 bench_hs.log\n" "step 3h: ran at 300000000 Hz, the plan names 320000000 Hz"
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "a 3h at the wrong clock: its figures are withheld" "$(grep '^benchmark.figures	' "$F")" "figures WITHHELD"
expect_lacks "a 3h at the wrong clock: the judge's own canaries are absent (the clock check alone withheld it)" "$(canary 00000F14)" "step 3h: BENCHMARK"
# a run that did not exit 0 says so, and is not called a judged run
reset
printf '5 bench_std.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
run '$00000F14'
expect_has "a 3h that exited 5: its figures are withheld, and the text says it exited 5" "$(grep '^benchmark.figures	' "$T/logs/catalog/00000F14/fields.tsv")" "figures WITHHELD: the run exited 5, so it was not judged"
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "a 5b the judge passed: its figures are recorded" "$(grep '^benchmark_hs.figures	' "$F")" "arms=hs_ok"
# another card's serial number, and a transcript with no clock at all, stop the visit
reset
printf '0 bench_other.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
run '$00000F14'
expect_eq "a benchmark that names another card stops the visit with 30" "$RC" 30
expect_has "that is an IDENTITY-CHANGED canary at 3h (the card gate's same-card check meets the CATALOG-CARD first)" "$(canary 00000F14)" "step 3h: IDENTITY-CHANGED"
reset
printf '0 bench_noclock.log\n0 bench_hs.log\n' > "$STUB/q/SD_performance_benchmark"
export STUB_NOCLOCK="SD_performance_benchmark"       # the stub adds no clock line of its own to it
run '$00000F14'
unset STUB_NOCLOCK
expect_eq "a benchmark transcript with no sysclk= and no CLOCK line stops the visit with 30" "$RC" 30
expect_has "that is a TRANSCRIPT-IDENTITY canary" "$(canary 00000F14)" "step 3h: TRANSCRIPT-IDENTITY"
# the high-speed benchmark runs only when step 4 switched and verified
reset
queue SD_card_census "0 census_decline.log"
run '$00000F14'
expect_eq "a census that declined: exit 0" "$RC" 0
expect_lacks "a census that declined: no high-speed benchmark" "$(calls)" "HIGH_SPEED"
expect_has "5b is skipped by scope, naming the census" "$(grep '^5b	' "$T/logs/catalog/00000F14/steps.tsv")" "skipped	"
expect_has "5b's note is the scope note" "$(grep '^5b	' "$T/logs/catalog/00000F14/steps.tsv")" "step 4 did not switch and verify high speed"
expect_eq "a scope skip of 5b is no canary" "$(canary 00000F14 | grep -c 'step 5b')" 0
reset
printf '0 census_spec0.log\n' > "$STUB/default/SD_card_census"
run '$00000F14'
expect_lacks "SD_SPEC 0: no high-speed benchmark" "$(calls)" "HIGH_SPEED"
expect_has "SD_SPEC 0: 5b is skipped as no CMD6" "$(grep '^5b	' "$T/logs/catalog/00000F14/steps.tsv")" "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"
expect_has "SD_SPEC 0: the default-speed benchmark still ran" "$(calls)" "$BEN"
reset
run --census-only '$00000F14'
expect_lacks "census-only: no benchmark ran" "$(calls)" "SD_performance_benchmark"
expect_eq "census-only: 3f, 3g, 3h and 5b are recorded as skipped" "$(grep -Ec '^(3f|3g|3h|5b)	.*census-only run' "$T/logs/catalog/_census-only"/00000F14-*/steps.tsv)" 4

# --- the driver paths of each recorded field --------------------------------------------------------------------------------
DRVNAMES="$W/driver_names.txt"
sed -n -E 's/^(PUB|PRI) +([A-Za-z0-9_]+).*/\2/p' "$REAL_ROOT/src/micro_sd_fat32_fs.spin2" | sort -u > "$DRVNAMES"
expect_has "the driver's own method list was read" "$(cat "$DRVNAMES")" "attemptHighSpeed"
reset
run '$00000F14'
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "fields.tsv has its header" "$(head -1 "$F")" "field	step	value	driver_paths"
for f in init_replies.cold init_replies.closing canary.crc_validation canary.register canary.multiblock canary.raw_sector canary.mount \
         lifecycle.outcome speed.outcome benchmark.figures hs.class hs.load_arm benchmark_hs.figures error_injection.outcome capacity.outcome; do
    expect_eq "fields.tsv records $f once, with driver paths" "$(grep -c "^$f	" "$F") $(grep "^$f	" "$F" | cut -f4 | grep -c .)" "1 1"
done
expect_has "a card's own facts carry no label" "$(grep '^card.identity' "$F")" "	-"
expect_has "the high-speed class names the negotiation it depends on" "$(grep '^hs.class	' "$F")" "attemptHighSpeed"
expect_has "the high-speed class records the census's verdict" "$(grep '^hs.class	' "$F")" "hs_verified=1"
labelhas() {   # labelhas <field> <method>: yes when that field's label (fields.tsv, last column) names the method
    if grep "^$1	" "$F" | cut -f4 | tr ',' '\n' | grep -qx -- "$2"; then echo yes; else echo no; fi
}
# the labels are derived (catalog_labels.py), not listed: each field's label holds what its own program reaches
for m in start stop unmount spiFollowClock initCardOnly do_unmount; do
    expect_eq "the lifecycle outcome's label names $m" "$(labelhas lifecycle.outcome $m)" yes
done
for f in canary.mount canary.raw_sector; do
    expect_eq "$f's label names the SPI speed methods its suite calls" "$(labelhas $f setSPISpeed)$(labelhas $f getSPIFrequency)" yesyes
done
expect_eq "the load arm's label names createFileContiguous and lastStatusUnverified" "$(labelhas hs.load_arm createFileContiguous)$(labelhas hs.load_arm lastStatusUnverified)" yesyes
for f in init_replies.cold init_replies.closing canary.crc_validation canary.register canary.multiblock canary.raw_sector canary.mount \
         lifecycle.outcome speed.outcome benchmark.figures hs.class hs.load_arm benchmark_hs.figures error_injection.outcome capacity.outcome; do
    expect_eq "$f's label holds the clock follow the worker runs before any command (spiFollowClock)" "$(labelhas $f spiFollowClock)" yes
    expect_eq "$f's label holds the worker (fs_worker)" "$(labelhas $f fs_worker)" yes
done
expect_has "the benchmark field records the figures it measured" "$(grep '^benchmark.figures	' "$F")" "raw_read:512:729"
expect_has "the benchmark field records its arm" "$(grep '^benchmark.figures	' "$F")" "arms=std"
expect_has "the high-speed benchmark's arm is recorded" "$(grep '^benchmark_hs.figures	' "$F")" "arms=hs_ok"
expect_eq "the two benchmark builds are one source and carry one label (a call under #ifdef is a call: the label is the safe side)" \
    "$(grep '^benchmark.figures	' "$F" | cut -f4)" "$(grep '^benchmark_hs.figures	' "$F" | cut -f4)"
expect_eq "both benchmark labels name the negotiation the high-speed build calls" "$(labelhas benchmark.figures attemptHighSpeed)$(labelhas benchmark_hs.figures attemptHighSpeed)" yesyes
expect_eq "the visit's labels.tsv has a line for each of the 15 programs" "$(grep -c . "$T/logs/catalog/00000F14/labels.tsv")" 15
expect_has "build.txt records the labels tool by its hash" "$(cat "$T/logs/catalog/00000F14/build.txt")" "labels_tool=catalog_labels.py hash=$(git -C "$P" hash-object "$T/catalog_labels.py")"
expect_eq "a field's label is the program's own derivation (the same bytes catalog_labels.py prints for it)" \
    "$(grep '^lifecycle.outcome	' "$F" | cut -f4 | tr ',' '\n' | LC_ALL=C sort -u -f | tr '\n' ' ')" \
    "$(python3 -I "$T/catalog_labels.py" --driver "$P/src/micro_sd_fat32_fs.spin2" --program "$P/src/regression-tests/SD_RT_lifecycle_tests.spin2" --root "$P" | LC_ALL=C sort -u -f | tr '\n' ' ')"
expect_has "the init replies are recorded from the transcript" "$(grep '^init_replies.cold	' "$F")" "init replies: CMD12"
expect_eq "the init replies' label names the card's initialisation" "$(labelhas init_replies.cold initCard)$(labelhas init_replies.closing initCard)" yesyes
expect_eq "every driver path named in fields.tsv is a method the driver declares" \
    "$(sed 1d "$F" | cut -f4 | tr ',' '\n' | grep -vx -- '-' | grep -vxF -f "$DRVNAMES" | sort -u | tr '\n' ' ')" ""
# labels that cannot be derived refuse the visit before anything runs: nothing is written on unlabelled fields
reset
mv "$P/src/micro_sd_fat32_fs.spin2" "$W/driver.hold"
run --allow-dirty '$00000F14'
mv "$W/driver.hold" "$P/src/micro_sd_fat32_fs.spin2"
expect_eq "a tree whose labels cannot be derived refuses the visit (20), and nothing ran" "$RC $(calls)" "20 "
expect_has "the refusal names the cause and the program" "$OUTTXT" "cannot be derived: identify: catalog_labels.py: cannot read"
# a driver queueing a command the worker has no arm for: the tool fails loudly, and so does the visit
reset
printf '\nPUB zzNoArm() : s\n  s := send_command(CMD_ZZ_NO_ARM, 0, 0, 0)\n' >> "$P/src/micro_sd_fat32_fs.spin2"
run --allow-dirty '$00000F14'
gitc -C "$P" checkout -q -- src/micro_sd_fat32_fs.spin2
expect_eq "a driver with a command that has no arm refuses the visit (20), and nothing ran" "$RC $(calls)" "20 "
expect_has "the refusal names the command" "$OUTTXT" "CMD_ZZ_NO_ARM (queued by zzNoArm)"
expect_eq "the tree is whole again" "$(git -C "$P" status --porcelain | grep -c micro_sd_fat32_fs)" 0
# the unsealed pre-flight runs the pinned copy of the tool: an edit to catalog_labels.py is a judging-code change
reset
tools_edit catalog_labels.py
run '$00000F14'
tools_restore catalog_labels.py
expect_eq "an edited catalog_labels.py refuses the visit as judging code" "$RC" 20
expect_has "that names it" "$OUTTXT" "catalog_labels.py(modified)"
# a CANARY takes the paths of the step it names
reset
queue SD_RT_speed_tests "5 suite_fail.log"
run '$00000F14'
F="$T/logs/catalog/00000F14/fields.tsv"
expect_has "a CANARY at step 3g is a field of its own with that step's paths" "$(grep '^canary@3g	' "$F")" "setSPISpeed"
expect_eq "every method named in the canary rows is declared too" "$(sed 1d "$F" | cut -f4 | tr ',' '\n' | grep -vx -- '-' | grep -vxF -f "$DRVNAMES" | sort -u | tr '\n' ' ')" ""
reset
run --census-only '$00000F14'
expect_has "a census-only visit records its fields too" "$(ls "$T/logs/catalog"/_census-only/00000F14-*/)" "fields.tsv"
reset
queue SD_card_identify "0 ident_other.log"
run '$00000F14'
expect_lacks "a visit refused at step 1 records no fields" "$(ls "$(cdir 00000F14)")" "fields.tsv"

# an earlier seating is moved aside, never overwritten, and only when the next visit ends as a full one ending 0, 10 or 11
reset
run '$00000F14'
run '$00000F14'
expect_eq "the earlier seating was kept" "$(ls "$T/logs/catalog/_superseded" | grep -c '^00000F14-')" 1
expect_eq "the new seating took <PSN>/" "$(ls "$T/logs/catalog/00000F14"/*.log | wc -l | tr -d ' ')" 29
reset
run '$00000F14'
before="$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')"
queue SD_card_identify "0 ident_other.log"
run '$00000F14'
expect_eq "a refused visit does not touch the live seating" "$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')" "$before"
expect_eq "a refused visit supersedes nothing" "$([ -d "$T/logs/catalog/_superseded" ] && echo yes || echo no)" no
expect_eq "a refused visit after a seating is kept under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1

# --- --census-only: the identity confirmation, then the census and nothing else, in a folder of its own ----------
reset
run '$00000F14'
before="$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')"
reset_calls() { rm -f "$STUB/calls.txt" "$STUB/args.txt" "$STUB/count"; }
reset_calls
run --census-only '$00000F14'
expect_eq "census-only exits 0" "$RC" 0
expect_eq "census-only: the cold identify, then the census, and nothing else ran" "$(calls)" "$IDN $CEN "
D="$(ls -d "$T/logs/catalog"/_census-only/00000F14-*/ | head -1)"
expect_eq "census-only: a folder of its own" "$(ls -d "$T/logs/catalog"/_census-only/00000F14-*/ | wc -l | tr -d ' ')" 1
expect_eq "census-only never supersedes a full seating" "$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')" "$before"
expect_eq "census-only: nothing was superseded" "$([ -d "$T/logs/catalog/_superseded" ] && echo yes || echo no)" no
expect_has "census-only: the identity was confirmed before the census" "$(cat "$D/run.log")" "identity confirmed: \$00000F14"
expect_eq "census-only: the census passed --expect-md5 with a hash" "$(grep -c -- '^SD_card_census.*--expect-md5 [0-9a-f]\{32\}$' "$STUB/args.txt")" 1
expect_eq "census-only: steps.tsv has steps 1 and 4 run and every other step skipped" \
    "$(grep -c '	ran	' "$D/steps.tsv") $(grep -c '	skipped	.*census-only run' "$D/steps.tsv")" "2 14"
expect_has "census-only: build.txt records the mode" "$(cat "$D/build.txt")" "mode=census-only"
expect_has "census-only: the run says nothing was written" "$OUTTXT" "nothing was written to the card"
reset
queue SD_card_identify "0 ident_other.log"
run --census-only '$00000F14'
expect_eq "census-only: a PSN mismatch is refused before the census" "$RC" 20
expect_eq "census-only: a PSN mismatch runs only the identify" "$(calls)" "$IDN "
reset
queue SD_card_census "3 suite_hang.log"
run --census-only '$00000F14'
expect_eq "census-only: a census hang with a card that answers afterwards exits 11, not 0" "$RC" 11
expect_eq "census-only: a census hang is followed by a read-only identify and never by a reformat" "$(calls)" "$IDN $CEN $IDN "
expect_has "census-only: the hang is a CANARY" "$(canary 00000F14)" "exit 3"
expect_has "census-only: the census that did not end clean is named" "$(canary 00000F14)" "CENSUS INCOMPLETE"
expect_eq "census-only: a failed census-only visit still files under _census-only/" "$(ls -d "$T/logs/catalog"/_census-only/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
reset
queue SD_card_census "3 suite_hang.log"
idq 1 "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"
run --census-only '$00000F14'
expect_eq "census-only: a census hang after which the card does not answer exits 10" "$RC" 10
expect_eq "census-only: a wedged census: no reformat" "$(calls)" "$IDN $CEN $IDN "
for fx in "5 census_yes.log" "0 census_yes_broken.log"; do
    reset
    queue SD_card_census "$fx"
    run --census-only '$00000F14'
    expect_eq "census-only: a census that did not end clean ($fx) exits 11" "$RC" 11
    expect_eq "census-only: a census that did not end clean ($fx): nothing else ran" "$(calls)" "$IDN $CEN "
done
reset
run --dry-run --census-only '$00000F14'
expect_eq "census-only dry run exits 0" "$RC" 0
expect_has "census-only dry run plans the census" "$OUTTXT" "4   census"
expect_has "census-only dry run names what it does not run" "$OUTTXT" "NOT RUN: --census-only"
expect_has "census-only dry run names its own folder" "$OUTTXT" "_census-only/00000F14-"
expect_lacks "census-only dry run plans no format" "$OUTTXT" "2   format"
expect_eq "census-only dry run calls nothing" "$(calls)" ""

# --- a red suite triggers an identify, the gate and a reformat; the run continues ----------------------------------
reset
queue SD_RT_register_tests "5 suite_fail.log"
run '$00000F14'
expect_eq "a red suite does not stop the visit" "$RC" 0
expect_eq "red suite: identify and reformat before the next writing step, run goes on" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $FMT $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
expect_eq "red suite: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
expect_has "red suite: a CANARY names the failed test" "$(canary 00000F14)" "step 3b: FAIL in test(s) #4"
# exit 4 (terminal anomaly) is a canary too
reset
queue SD_RT_multiblock_tests "4 suite_pass.log"
run '$00000F14'
expect_eq "exit 4 goes on" "$RC" 0
expect_has "exit 4 is a CANARY" "$(canary 00000F14)" "exit 4"

# --- a reformat is preceded by an identify and the gate ---------------------------------------------------------------
# identifies before the pre-reformat one: the cold one, and the gate of 3b
PRE_RF="$IDN $FMT $IDN $REG $IDN "
reset
queue SD_RT_register_tests "5 suite_fail.log"
idq 2 "0 ident_violet.log"
queue SD_card_identify "0 ident_other.log"       # the pre-reformat identify finds another card
run '$00000F14'
expect_eq "another card at the pre-reformat identify stops the visit with 30" "$RC" 30
expect_has "the change of card is a CANARY" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_eq "another card: no reformat followed the identify" "$(calls)" "$PRE_RF"
expect_eq "a stopped visit is never a seating: no <PSN>/ folder" "$([ -d "$T/logs/catalog/00000F14" ] && echo yes || echo no)" no
expect_eq "a stopped visit goes to _refused/ with its exit code" "$(tail -1 "$(cdir 00000F14)/build.txt")" "visit_exit=30"
reset
queue SD_RT_register_tests "5 suite_fail.log"
idq 2 "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"        # and one that does not answer
run '$00000F14'
expect_eq "a silent card at the pre-reformat identify exits 10" "$RC" 10
expect_eq "a silent card: no reformat and no later writing step" "$(calls)" "$PRE_RF"
expect_has "the silent card is recorded" "$(canary 00000F14)" "does not answer the identify before step rf1"
expect_has "the skipped writing steps are canaries" "$(canary 00000F14)" "skipped"
expect_eq "a wedged seating is a seating: it takes <PSN>/" "$(tail -1 "$T/logs/catalog/00000F14/build.txt")" "visit_exit=10"
# the card gate itself, at the pre-reformat identify: a whole transcript is required, as at step 1
for fx in nocid broken crcon stopbad nostop noresult midmatch0; do
    reset
    queue SD_RT_register_tests "5 suite_fail.log"
    idq 2 "0 ident_violet.log"
    queue SD_card_identify "0 ident_$fx.log"
    run '$00000F14'
    expect_eq "a pre-reformat identify that is not whole ($fx) stops the visit with 30" "$RC" 30
    expect_eq "a pre-reformat identify that is not whole ($fx): no reformat" "$(calls)" "$PRE_RF"
done
reset
queue SD_RT_register_tests "5 suite_fail.log"
idq 2 "0 ident_violet.log"
queue SD_card_identify "0 ident_nocid.log"
run '$00000F14'
expect_has "an answer with no CID before the reformat cannot be judged" "$(canary 00000F14)" "CANNOT JUDGE"
reset
queue SD_RT_register_tests "5 suite_fail.log"
idq 2 "0 ident_violet.log"
queue SD_card_identify "0 ident_broken.log"
run '$00000F14'
expect_has "a broken instrument before the reformat is a CARD-GATE canary" "$(canary 00000F14)" "CARD-GATE"
expect_has "the gate names the step-1 standard" "$(canary 00000F14)" "step-1 transcript"
# an identify that is not exit 0 is not an answer, whatever it printed
for code in 3 4 5; do
    reset
    queue SD_RT_register_tests "5 suite_fail.log"
    idq 2 "0 ident_violet.log"
    queue SD_card_identify "$code ident_violet.log"
    run '$00000F14'
    expect_eq "a pre-reformat identify that exits $code with an answer printed exits 10" "$RC" 10
    expect_eq "a pre-reformat identify that exits $code: no reformat" "$(calls)" "$PRE_RF"
    expect_has "a pre-reformat identify that exits $code is no answer" "$(canary 00000F14)" "run_test.sh exit $code, answers=1; only exit 0 with answers=1 is an answer"
done
for code in 1 2 64 137; do
    reset
    queue SD_RT_register_tests "5 suite_fail.log"
    idq 2 "0 ident_violet.log"
    queue SD_card_identify "$code none"
    run '$00000F14'
    expect_eq "a pre-reformat identify that exits $code stops the visit with 30" "$RC" 30
    expect_eq "a pre-reformat identify that exits $code: no reformat" "$(calls)" "$PRE_RF"
done

# --- a write gate whose identify answers but one of whose reads failed (READ-FAILED): the card's side, not 30 ----------
reset
idq 1 "0 ident_violet.log"
queue SD_card_identify "0 ident_sdstatus.log"    # the gate of 3b, the first suite: the SD Status read failed
run '$00000F14'
expect_eq "a failed read at a write gate ends the visit 10, not 30" "$RC" 10
expect_eq "a failed read at the gate of 3b: 3b and everything after it are not run" "$(calls)" "$IDN $FMT $IDN "
expect_has "the gate of 3b records READ-FAILED with the gate's line" "$(canary 00000F14)" "step pre-3b: READ-FAILED: card gate: READ-FAILED (step-1 transcript: the ID-READ line shows sdstatus=-2"
expect_has "the READ-FAILED canary names the plan's end" "$(canary 00000F14)" "the next swap is its power cycle (plan section 4.1, exit 3's row, and section 8: exit 10)"
expect_lacks "a failed read at a write gate is no CARD-GATE refusal" "$(canary 00000F14)" "CARD-GATE"
expect_lacks "a failed read at a write gate is no infrastructure stop" "$OUTTXT" "infrastructure fault"
expect_has "the skipped steps name the failed read" "$(grep '^3b	' "$T/logs/catalog/00000F14/steps.tsv")" "a read of the card failed at the identify before step 3b (READ-FAILED)"
expect_has "the census is skipped and recorded too" "$(grep '^4	' "$T/logs/catalog/00000F14/steps.tsv")" "skipped"
expect_has "the run's last line names the failed read" "$OUTTXT" "DONE WITH SKIPS: a read of the card failed at the identify before step 3b (READ-FAILED)"
expect_eq "a failed read at a write gate: a seating, under <PSN>/, ending 10" "$(tail -1 "$T/logs/catalog/00000F14/build.txt")" "visit_exit=10"
# a gate whose CID read failed says answers=0: a card that does not answer (10), never a card gate stop (30)
reset
idq 3 "0 ident_violet.log"
queue SD_card_identify "0 ident_cidread.log"     # the gate of 3e (after the cold identify and the gates of 3b and 3d)
run '$00000F14'
expect_eq "a failed CID read at a write gate ends the visit 10, not 30" "$RC" 10
expect_eq "a failed CID read at the gate of 3e: 3e is not run" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW $IDN "
expect_has "the failed CID read is a card that does not answer" "$(canary 00000F14)" "step pre-3e: the card does not answer the identify before step 3e"
expect_lacks "a failed CID read is not taken for a card that prints another serial number" "$(canary 00000F14)" "prints serial number ''"
expect_lacks "a failed CID read is not IDENTITY-CHANGED" "$(canary 00000F14)" "IDENTITY-CHANGED"
# a failed read in a transcript that names another card is still the other card: 30
reset
idq 1 "0 ident_violet.log"
sed 's/sdstatus=0/sdstatus=-2/' "$STUB/fixtures/ident_other.log" > "$STUB/fixtures/ident_other_sdstatus.log"
queue SD_card_identify "0 ident_other_sdstatus.log"
run '$00000F14'
expect_eq "a failed read in an identify that names another card stops the visit 30" "$RC" 30
expect_eq "another card with a failed read: 3a never ran" "$(calls)" "$IDN $FMT $IDN "

# --- every write has its own gate: a card swapped between two writes is found before the second ----------------------
reset
idq 3 "0 ident_violet.log"
queue SD_card_identify "0 ident_other.log"       # the gate of 3e finds another card
run '$00000F14'
expect_eq "another card at a suite's gate stops the visit with 30" "$RC" 30
expect_eq "another card at a suite's gate: the suite never ran" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW $IDN "
expect_has "the gate of 3e is the one that found it" "$(canary 00000F14)" "step pre-3e: IDENTITY-CHANGED"
reset
idq 7 "0 ident_violet.log"
queue SD_card_identify "0 ident_e2f_real.log"    # the never-format card's CID, swapped in before the load arm
run '$00000F14'
expect_eq "the never-format card at the load arm's gate stops the visit with 30" "$RC" 30
expect_lacks "the never-format card: the load arm never ran" "$(calls)" "$HS"
expect_has "the never-format card: the gate that found it is the load arm's" "$(canary 00000F14)" "step pre-5"
reset
idq 7 "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"        # silent at the load arm's gate
printf '5 ident_none.log\n' > "$STUB/default/SD_card_identify"
run '$00000F14'
expect_eq "a silent card at the load arm's gate exits 10" "$RC" 10
expect_lacks "a silent card at the load arm's gate: no load arm, no later write" "$(calls)" "$HS"
expect_lacks "a silent card at the load arm's gate: no error_injection" "$(calls)" "$EI"

# --- the formatter's transcript names the card; every transcript is compared with step 1's -----------------------------------
reset
queue SD_format_card "0 fmt_other.log"           # the formatter says it formatted another card
run '$00000F14'
expect_eq "a formatter transcript that names another card stops the visit" "$RC" 30
expect_has "the change is recorded" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_eq "nothing ran after the formatter named another card" "$(calls)" "$IDN $FMT "
reset
queue SD_format_card "0 fmt_nocid.log"           # FORMAT SUCCESSFUL with no REG-CID line: the card is unnamed
run '$00000F14'
expect_eq "a successful format that prints no CID stops the visit" "$RC" 30
expect_has "the unnamed format is recorded" "$(canary 00000F14)" "prints no REG-CID"
# a format whose failure lay on the card's side names no card when it stopped before the CID read: plan section 4.1's
# "ran, and did not pass", a CANARY and a retry behind its own gate, never the infrastructure stop
for fx in "0 format_fail.log" "5 fmt_initfail.log" "4 fmt_initfail.log"; do
    reset
    queue SD_format_card "$fx"
    run '$00000F14'
    expect_eq "a failed format that prints no CID ($fx) is retried and the visit goes on" "$RC" 0
    expect_eq "a failed format that prints no CID ($fx): its gate, then the retry, then the suites" "$(calls | sed 's/SD_RT_.*//')" "$IDN $FMT $IDN $FMT $IDN "
    expect_lacks "a failed format that prints no CID ($fx) is no identity fault" "$(canary 00000F14)" "IDENTITY-UNKNOWN"
done
reset
queue SD_format_card "5 fmt_initfail.log"
run '$00000F14'
expect_has "a failed format's exit 5 is a CANARY" "$(canary 00000F14)" "step 2: run_test.sh exit 5 (ran, did not pass cleanly)"
reset
queue SD_format_card "5 fmt_initfail.log"
queue SD_format_card "5 fmt_initfail.log"
run '$00000F14'
expect_eq "a format that fails twice on the card's side ends 11, not 30" "$RC" 11
expect_has "the second failure is the formatter failing twice" "$(canary 00000F14)" "step 2: the formatter failed twice"
expect_lacks "two failures on the card's side write nothing more" "$(calls)" "SD_RT_"
expect_eq "two failures on the card's side: a seating, under <PSN>/" "$(tail -1 "$T/logs/catalog/00000F14/build.txt")" "visit_exit=11"
# a failed format that names another card, or prints a damaged CID, stops the visit: it need not name the card, and it
# names another one, so it is never retried
reset
queue SD_format_card "5 format_fail_other.log"
run '$00000F14'
expect_eq "a failed format whose REG-CID is another card's stops the visit with 30" "$RC" 30
expect_has "a failed format that names another card is IDENTITY-CHANGED" "$(canary 00000F14)" "step 2: IDENTITY-CHANGED"
expect_eq "a failed format that names another card is not retried" "$(calls)" "$IDN $FMT "
reset
queue SD_format_card "5 format_fail_damaged.log"
run '$00000F14'
expect_eq "a failed format whose REG-CID line is damaged stops the visit with 30" "$RC" 30
expect_has "a failed format with a damaged CID is IDENTITY-UNKNOWN" "$(canary 00000F14)" "step 2: IDENTITY-UNKNOWN"
expect_eq "a failed format with a damaged CID is not retried" "$(calls)" "$IDN $FMT "
# the bench build's FORMAT-PERMITTED line for the visit's PSN is the evidence its write guard was compiled in
reset
queue SD_format_card "0 fmt_unguarded.log"
run '$00000F14'
expect_eq "a format that read the card and printed no FORMAT-PERMITTED line blocks the writes (11)" "$RC" 11
expect_has "the missing guard line is a FORMAT-UNGUARDED canary" "$(canary 00000F14)" "step 2: FORMAT-UNGUARDED: the formatter read the card and printed no FORMAT-PERMITTED line"
expect_eq "a format with no guard line: nothing more is written, the read-only steps run" "$(calls)" "$IDN $FMT $CEN $IDN "
expect_has "the skipped writing steps name the missing guard" "$(grep '^3a	' "$T/logs/catalog/00000F14/steps.tsv")" "does not show its write guard"
expect_has "step 2 says what blocked the writes" "$OUTTXT" "writing steps will be skipped: the formatter's transcript does not show its write guard"
expect_lacks "a format that said FORMAT SUCCESSFUL is not reported as one that failed" "$(canary 00000F14)" "the formatter failed twice"
expect_lacks "a format that said FORMAT SUCCESSFUL is not retried" "$(canary 00000F14)" "retried once"
reset
queue SD_format_card "0 fmt_guard_other.log"
run '$00000F14'
expect_eq "a FORMAT-PERMITTED line for another serial number blocks the writes (11)" "$RC" 11
expect_has "the other serial number is named" "$(canary 00000F14)" "printed FORMAT-PERMITTED for 000001F4, not one for \$00000F14"
expect_eq "a guard for another card: nothing more is written" "$(calls)" "$IDN $FMT $CEN $IDN "
reset
queue SD_RT_register_tests "5 suite_fail.log"
queue SD_format_card "0 fmt_violet.log"
queue SD_format_card "0 fmt_unguarded.log"       # the reformat's transcript has no guard line
run '$00000F14'
expect_eq "a mid-visit reformat with no guard line blocks the writes (11)" "$RC" 11
expect_has "the reformat's missing guard is named" "$(canary 00000F14)" "step rf1: FORMAT-UNGUARDED"
expect_lacks "no suite ran after the unguarded reformat" "$(calls | sed 's/.*SD_RT_register_tests//')" "SD_RT_"
# a stuck line: the formatter printed the CID it read and refused it unread; the refusal, not a change of card
reset
queue SD_format_card "5 fmt_refused_stuck.log"
run '$00000F14'
expect_eq "a formatter that refuses a stuck CID as unread blocks the writes (11), not 30" "$RC" 11
expect_has "the stuck-CID refusal is recorded" "$(canary 00000F14)" "FORMAT-REFUSED reason=unread"
expect_has "the stuck-CID refusal carries the identity comparison" "$(canary 00000F14)" "SAME-CARD REFUSED"
expect_lacks "a stuck-CID refusal is not an identity fault" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_eq "a stuck-CID refusal is not retried; the read-only steps run" "$(calls)" "$IDN $FMT $CEN $IDN "
reset
queue SD_card_census "0 census_nocid.log"        # a census that exited 0 must name the card by its CID
run '$00000F14'
expect_eq "a clean census that prints no CID stops the visit" "$RC" 30
expect_has "the unnamed census is IDENTITY-UNKNOWN" "$(canary 00000F14)" "IDENTITY-UNKNOWN"
expect_lacks "nothing ran after the unnamed census" "$(calls)" "$HS"
reset
queue SD_hs_load_arm "0 load_other.log"          # a load arm that prints another card's serial number
run '$00000F14'
expect_eq "a load arm that names another card stops the visit" "$RC" 30
expect_has "the load arm's other card is IDENTITY-CHANGED" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_lacks "nothing wrote after that load arm" "$(calls | sed 's/.*SD_hs_load_arm//')" "SD_format_card"

# --- the formatter's own refusal: nothing written, never retried ----------------------------------------------------
reset
queue SD_format_card "5 fmt_refused_wrong.log"
run '$00000F14'
expect_eq "a formatter that refuses another card ends the visit 20" "$RC" 20
expect_eq "a formatter refusal is never retried, and nothing runs after it" "$(calls)" "$IDN $FMT "
expect_has "the refusal is a CANARY saying nothing was written" "$(canary 00000F14)" "FORMAT-REFUSED reason=wrong-card: the formatter refused the card before its first write; nothing was written to the card"
expect_has "the refusal carries the identity comparison" "$(canary 00000F14)" "SAME-CARD REFUSED"
expect_eq "a refused format's visit goes to _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
# the card table's words for the never-format card, a near miss of it and a table that cannot be trusted end the visit;
# these fixtures refuse step 1's own CID, which the card gate permitted, so each is a GATE-DISAGREEMENT
for w in never-format-row never-format-psn near-miss bad-table; do
    reset
    queue SD_format_card "5 fmt_refused_$w.log"
    run '$00000F14'
    expect_eq "a formatter refusal reason=$w ends the visit 20" "$RC" 20
    expect_has "the $w refusal of step 1's own CID is a GATE-DISAGREEMENT" "$(canary 00000F14)" "step 2: GATE-DISAGREEMENT: FORMAT-REFUSED reason=$w: card_gate.py permitted this card's CID and the formatter's card table refused that same CID (card gate: same card as the cold identify"
    expect_eq "a $w refusal is never retried: nothing runs after it" "$(calls)" "$IDN $FMT "
    expect_has "the $w refusal ends the visit naming the disagreement" "$OUTTXT" "REFUSED: the card gate and the formatter's card table disagree on \$00000F14 (reason=$w)"
done
# a word the runner does not know ends the visit as a refusal too
reset
queue SD_format_card "5 fmt_refused_never.log"
run '$00000F14'
expect_eq "a refusal word the runner does not know (never-format) ends the visit 20" "$RC" 20
expect_has "the unknown-word refusal is recorded" "$(canary 00000F14)" "FORMAT-REFUSED reason=never-format: the formatter refused the card before its first write"
expect_eq "an unknown refusal word: nothing runs after it" "$(calls)" "$IDN $FMT "
# bad-crc and degenerate: a misread of a CID the card gate permitted, retried once behind its own write gate as a format
# whose failure lay on the card's side is; twice blocks the writes
for w in bad-crc degenerate; do
    reset
    queue SD_format_card "5 fmt_refused_$w.log"
    run '$00000F14'
    expect_eq "a formatter refusal reason=$w is retried and the visit goes on" "$RC" 0
    expect_eq "a $w refusal: its gate, then the retry's gate and the retry, then the suites" "$(calls | sed 's/SD_RT_.*//')" "$IDN $FMT $IDN $FMT $IDN "
    expect_has "the $w refusal is a CANARY that says it is retried" "$(canary 00000F14)" "step 2: FORMAT-REFUSED reason=$w: the formatter read a CID it could not trust and refused it before its first write; nothing was written to the card, and it is retried once behind its own write gate"
    expect_lacks "a $w refusal is not recorded as a refusal that is not retried" "$(canary 00000F14)" "it is not retried"
    expect_lacks "a $w refusal does not end the visit as a refusal" "$OUTTXT" "REFUSED: the formatter refused the card"
    reset
    queue SD_format_card "5 fmt_refused_$w.log"
    queue SD_format_card "5 fmt_refused_$w.log"
    run '$00000F14'
    expect_eq "two $w refusals block the writes (11)" "$RC" 11
    expect_has "the second $w refusal is recorded at the retry" "$(canary 00000F14)" "step 2-retry: FORMAT-REFUSED reason=$w: the formatter read a CID it could not trust and refused it before its first write; nothing was written to the card, a second time"
    expect_has "two $w refusals are the formatter failing twice" "$(canary 00000F14)" "step 2: the formatter failed twice"
    expect_lacks "two $w refusals write nothing more" "$(calls)" "SD_RT_"
done
# a misread, then never-format-row of step 1's own CID at the retry (a GATE-DISAGREEMENT): the retry's refusal ends
# the visit
reset
queue SD_format_card "5 fmt_refused_bad-crc.log"
queue SD_format_card "5 fmt_refused_never-format-row.log"
run '$00000F14'
expect_eq "a bad-crc refusal, then never-format-row of step 1's own CID at the retry, ends the visit 20" "$RC" 20
expect_eq "a never-format-row refusal at the retry: nothing runs after it" "$(calls)" "$IDN $FMT $IDN $FMT "
# bad-crc and degenerate of step 1's own CID, which the card gate permitted: the host and target gates disagree. That
# is never a misread: no retry, the visit ends 20
for w in bad-crc degenerate; do
    reset
    queue SD_format_card "5 fmt_refused_same_$w.log"
    run '$00000F14'
    expect_eq "a $w refusal of step 1's own CID ends the visit 20" "$RC" 20
    expect_eq "a $w refusal of step 1's own CID is not retried" "$(calls)" "$IDN $FMT "
    expect_has "a $w refusal of step 1's own CID is a GATE-DISAGREEMENT" "$(canary 00000F14)" "step 2: GATE-DISAGREEMENT: FORMAT-REFUSED reason=$w: card_gate.py permitted this card's CID and the formatter's card table refused that same CID (card gate: same card as the cold identify"
    expect_lacks "a $w refusal of step 1's own CID is not called a misread" "$(canary 00000F14)" "could not trust"
    expect_has "a $w refusal of step 1's own CID ends as a refusal naming the disagreement" "$OUTTXT" "REFUSED: the card gate and the formatter's card table disagree on \$00000F14 (reason=$w)"
    expect_eq "a $w disagreement: the folder is under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
done
# the misread fixtures refuse a CID that really fails as their word says, and is not step 1's
expect_has "the bad-crc misread's CID is not step 1's" "$(grep -a 'REG-CID' "$STUB/fixtures/fmt_refused_bad-crc.log")" "\$76 \$4F"
# a format whose failure lay on the card's side after it read the card, then a misread at the retry: the retry's record says
# what is known of the first attempt (it may have written), never "nothing was written ... a second time"
reset
queue SD_format_card "0 format_fail_cid.log"
queue SD_format_card "5 fmt_refused_bad-crc.log"
run '$00000F14'
expect_eq "a card-side failure, then a misread at the retry, is the formatter failing twice (11)" "$RC" 11
expect_has "the retry's misread says this attempt wrote nothing and the first may have" "$(canary 00000F14)" "step 2-retry: FORMAT-REFUSED reason=bad-crc: the formatter read a CID it could not trust and refused it before its first write; nothing was written to the card by this attempt; the first attempt was a format that read the card and then failed on the card's side, and it may have written"
expect_lacks "the retry's misread does not say the card was kept clean twice" "$(canary 00000F14)" "a second time"
# the same after a first attempt that could not initialize the card: that one wrote nothing
reset
queue SD_format_card "5 fmt_initfail.log"
queue SD_format_card "5 fmt_refused_degenerate.log"
run '$00000F14'
expect_has "after an init failure, the retry's misread says the first attempt wrote nothing" "$(canary 00000F14)" "nothing was written to the card by this attempt; the first attempt was a format that could not initialize the card and stopped before its write guard, so it wrote nothing"
# a misread whose step the visit stops on (run_test.sh exit 2, a partial run) is not retried, and its record says so
reset
queue SD_format_card "2 fmt_refused_bad-crc.log"
run '$00000F14'
expect_eq "a misread refusal under run_test.sh exit 2 stops the visit 30" "$RC" 30
expect_eq "a misread refusal under exit 2 is not retried" "$(calls)" "$IDN $FMT "
expect_has "that misread's record says it is not retried and the visit stops" "$(canary 00000F14)" "step 2: FORMAT-REFUSED reason=bad-crc: the formatter read a CID it could not trust and refused it before its first write; nothing was written to the card, and it is not retried: the visit stops"
expect_lacks "that misread's record never says it is retried" "$(canary 00000F14)" "retried once behind its own write gate"
# a misread word over a CID that cannot be compared with step 1's (two REG-CID lines): not shown to be a misread
reset
{ grep -a 'REG-CID:' "$STUB/fixtures/ident_other.log" | head -1; cat "$STUB/fixtures/fmt_refused_bad-crc.log"; } > "$STUB/fixtures/fmt_refused_twocid.log"
queue SD_format_card "5 fmt_refused_twocid.log"
run '$00000F14'
expect_eq "a bad-crc refusal whose CID cannot be compared ends the visit 20" "$RC" 20
expect_eq "a bad-crc refusal whose CID cannot be compared is not retried" "$(calls)" "$IDN $FMT "
expect_has "that refusal says it is not shown to be a misread" "$(canary 00000F14)" "cannot be compared with step 1's"
reset
queue SD_format_card "5 fmt_refused_unread.log"
run '$00000F14'
expect_eq "a formatter that could not read the CID blocks the writes (11)" "$RC" 11
expect_has "the unread refusal is recorded" "$(canary 00000F14)" "FORMAT-REFUSED reason=unread"
expect_eq "an unread refusal is not retried; no writing step runs; the read-only steps do" "$(calls)" "$IDN $FMT $CEN $IDN "
expect_lacks "an unread refusal is not an identity fault" "$(canary 00000F14)" "IDENTITY-UNKNOWN"
expect_has "the writing steps skipped after a refusal say the formatter refused" "$(canary 00000F14)" "step 3a: skipped: the formatter refused the card (FORMAT-REFUSED reason=unread)"
expect_lacks "a refusal is never recorded as a failed format" "$(cat "$T/logs/catalog/00000F14/steps.tsv")" "format failed"
expect_has "an unread refusal at step 2: the skip says no volume was written" "$(grep '^3a	' "$T/logs/catalog/00000F14/steps.tsv")" "so no volume was written"
reset
queue SD_RT_register_tests "5 suite_fail.log"
queue SD_format_card "0 fmt_violet.log"
queue SD_format_card "5 fmt_refused_unread.log"  # the reformat's formatter cannot read the CID
run '$00000F14'
expect_eq "an unread refusal at a mid-visit reformat blocks the writes (11)" "$RC" 11
expect_has "an unread refusal at a reformat: the skip says the reformat wrote nothing" "$(grep '^3d	' "$T/logs/catalog/00000F14/steps.tsv")" "so the reformat wrote nothing and the volume the steps before it left is not clean"
expect_lacks "an unread refusal at a reformat: the skip does not say no volume was written" "$(cat "$T/logs/catalog/00000F14/steps.tsv")" "no volume was written"
reset
queue SD_RT_register_tests "5 suite_fail.log"
queue SD_format_card "0 fmt_violet.log"
queue SD_format_card "5 fmt_refused_wrong.log"   # the reformat's formatter refuses
run '$00000F14'
expect_eq "a refusal at a mid-visit reformat ends the visit 20" "$RC" 20
expect_eq "a refusal at a mid-visit reformat: nothing after it" "$(calls)" "$PRE_RF$FMT "
reset
queue SD_card_census "0 census_other.log"        # the census names another card
run '$00000F14'
expect_eq "a census that names another card stops the visit" "$RC" 30
expect_has "the census change is recorded" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_lacks "nothing ran after that census" "$(calls)" "$HS"
reset
sed 's/psn=\$00000F14/psn=$F14/' "$STUB/fixtures/census_yes.log" > "$STUB/fixtures/census_shortpsn.log"
queue SD_card_census "0 census_shortpsn.log"      # a census that prints a serial number in 3 digits
run '$00000F14'
expect_eq "a census that prints a short PSN stops the visit" "$RC" 30
expect_has "the short PSN is recorded" "$(canary 00000F14)" "PSN-INVALID"
expect_lacks "nothing ran after that census" "$(calls)" "$HS"
reset
queue SD_card_identify "0 ident_violet.log"
queue SD_card_identify "0 ident_violet.log"
queue SD_card_identify "0 ident_other.log"       # the closing identify finds another card
run '$00000F14'
expect_eq "a closing identify that names another card stops the visit" "$RC" 30
expect_has "the closing change is recorded" "$(canary 00000F14)" "IDENTITY-CHANGED"
reset
queue SD_format_card "5 fmt_violet.log"          # run_test.sh's exit 5 over FORMAT SUCCESSFUL: the vehicle, not a canary
run '$00000F14'
expect_eq "a format that exits 5 with FORMAT SUCCESSFUL goes on" "$RC" 0
expect_lacks "that exit 5 is not a canary" "$(canary 00000F14)" "step 2: run_test.sh exit 5"
expect_has "the suites ran" "$(calls)" "$CRC"
reset
queue SD_format_card "4 fmt_violet.log"          # exit 4 is not the vehicle's scan
run '$00000F14'
expect_has "a format that exits 4 is a canary" "$(canary 00000F14)" "step 2: run_test.sh exit 4"

# --- a transcript must be this step's own ----------------------------------------------------------------------------------
reset
STUB_NOUNIQUE="$REG $RAW" run '$00000F14'
expect_eq "a transcript identical to an earlier step's stops the visit with 30" "$RC" 30
expect_has "the identical transcript is a CANARY naming the step" "$(canary 00000F14)" "byte-identical to step 3b"
expect_eq "nothing ran after the repeated transcript" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW "
reset
STUB_NOCLOCK="$REG" run '$00000F14'
expect_eq "a transcript with no CLOCK line stops the visit with 30" "$RC" 30
expect_has "the missing CLOCK line is a CANARY" "$(canary 00000F14)" "no CLOCK line"
reset
queue SD_card_identify "0 ident_noclock.log"
STUB_NOCLOCK="$IDN" run '$00000F14'
expect_eq "a cold identify with no CLOCK line is not accepted" "$RC" 30

# --- exit codes outside lib_verdict's set stop the visit ------------------------------------------------------------------
for code in 137 143 126 127 130; do
    reset
    queue SD_RT_raw_sector_tests "$code none"
    run '$00000F14'
    expect_eq "run_test.sh exit $code stops the visit with 30" "$RC" 30
    expect_has "run_test.sh exit $code is infrastructure" "$(canary 00000F14)" "not one lib_verdict.sh defines"
    expect_lacks "nothing writes after exit $code" "$(calls)" "$MNT"
done

# --- exit 1 and 2 stop the visit ---------------------------------------------------------------------------------------
reset
queue SD_RT_raw_sector_tests "1 none"
run '$00000F14'
expect_eq "exit 1 stops the visit with 30" "$RC" 30
expect_eq "exit 1: nothing ran after the failing step" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW "
expect_has "exit 1 is recorded" "$(canary 00000F14)" "INFRASTRUCTURE"
expect_has "exit 1 is named as a failed compile" "$(canary 00000F14)" "run_test.sh exit 1: the compile failed"
reset
queue SD_card_census "2 none"
run '$00000F14'
expect_eq "exit 2 stops the visit with 30" "$RC" 30
expect_lacks "exit 2: the load arm never ran" "$(calls)" "SD_hs_load_arm"
expect_has "exit 2 names the partial run, which may have written" "$(canary 00000F14)" "did not reach END_SESSION and may have written"
expect_has "exit 2 carries run_test.sh's own cause line" "$(canary 00000F14)" "EXIT 2 CAUSE: partial-run"
reset
queue SD_format_card "1 none"
run '$00000F14'
expect_eq "exit 1 in the format stops the visit" "$RC" 30
expect_eq "exit 1 in the format: no suite ran" "$(calls)" "$IDN $FMT "

# --- a board that is not up: the same call again, before the step's row, only for a download that never began ----------
# The terminal's own log of a download that found no P2: no CLOCK line, no completed download. The stub gives it no CLOCK
# line (STUB_NOCLOCK) and the pause is none, so the cases run at once.
printf '=== Headless Mode Session Started ===\n[2026-11-27T13:26:16.484] [SYSTEM] Starting download: /tmp/x.bin to RAM\n[2026-11-27T13:26:20.559] [ERROR] Download failed: No Propeller v2 device found - check connection and try again\n[2026-11-27T13:26:20.559] [ERROR] Download failed - aborting\n' \
    > "$STUB/fixtures/nodevice.log"
printf '=== Headless Mode Session Started ===\n[2026-11-27T13:26:16.484] [SYSTEM] Starting download: /tmp/x.bin to RAM\n[SYSTEM] Download completed successfully\n[2026-11-27T13:26:20.559] [ERROR] No Propeller v2 device found\n' \
    > "$STUB/fixtures/nodevice_after_download.log"
export CATALOG_BOARD_PAUSE=0
reset
export STUB_NOCLOCK="$IDN"
queue SD_card_identify "2 nodevice.log"
run '$00000F14'
expect_eq "a board not up at the first attempt, then up: the visit goes on and exits 0" "$RC" 0
expect_eq "a board not up at the first attempt: the identify ran twice, the visit is the happy path after it" "$(calls)" "$IDN $HAPPY"
expect_eq "a board not up at the first attempt: one step row for step 1, not two" "$(grep -c '^1	' "$(cdir 00000F14)/steps.tsv")" 1
expect_has "a board not up: the retry is said" "$OUTTXT" "no P2 was found and no download began (call 1 of at most 4)"
expect_eq "a board not up: both attempts stay in the step's console (two Log file: lines)" "$(grep -c 'Log file:' "$(cdir 00000F14)/1-identify-cold.console")" 2
expect_has "a board not up: the first attempt's own log is the one the console names first" "$(grep -a 'Log file:' "$(cdir 00000F14)/1-identify-cold.console" | head -1)" "SD_card_identify_stub1.log"
expect_lacks "a board not up, then up: no infrastructure CANARY" "$(canary 00000F14)" "INFRASTRUCTURE"
reset
export STUB_NOCLOCK="$IDN"
for i in 1 2 3 4 5; do queue SD_card_identify "2 nodevice.log"; done
run '$00000F14'
expect_eq "a board that is never up stops the visit with 30" "$RC" 30
expect_eq "a board that is never up: the same call was made four times and nothing else ran" "$(calls)" "$IDN $IDN $IDN $IDN "
expect_has "a board that is never up: the CANARY names the missing download" "$(canary 00000F14)" "NO-DOWNLOAD"
expect_has "a board that is never up: the CANARY carries the terminal's own line" "$(canary 00000F14)" "No Propeller v2 device found"
expect_has "a board that is never up: the CANARY says how many calls were made" "$(canary 00000F14)" "after 4 call(s)"
expect_lacks "a board that is never up: the CANARY does not blame the transcript identity" "$(canary 00000F14)" "TRANSCRIPT-IDENTITY"
expect_eq "a board that is never up: one step row, not four" "$(grep -c '^1	' "$(cdir 00000F14)/steps.tsv")" 1
reset
export STUB_NOCLOCK="$IDN"
queue SD_card_identify "2 nodevice_after_download.log"
run '$00000F14'
expect_eq "an exit 2 whose log holds a completed download is not retried: it stops the visit with 30" "$RC" 30
expect_eq "a completed download is not a board that is not up: the call was made once" "$(calls)" "$IDN "
expect_has "a completed download with no CLOCK line is still a TRANSCRIPT-IDENTITY canary" "$(canary 00000F14)" "TRANSCRIPT-IDENTITY"
expect_lacks "a completed download is not a NO-DOWNLOAD canary" "$(canary 00000F14)" "NO-DOWNLOAD"
reset
queue SD_card_identify "2 none"
run '$00000F14'
expect_eq "an exit 2 with no log is not retried: it stops the visit with 30" "$RC" 30
expect_eq "an exit 2 with no log: the call was made once" "$(calls)" "$IDN "
# the stale log: attempt 1 found no board and left a log, attempt 2 exits 2 and names none; the first attempt's log must not
# make the second a board that is not up
reset
export STUB_NOCLOCK="$IDN"
queue SD_card_identify "2 nodevice.log"
queue SD_card_identify "2 none"
run '$00000F14'
expect_eq "an exit 2 with no log of its own after a no-device attempt stops the visit with 30" "$RC" 30
expect_eq "an exit 2 with no log of its own is not judged by the attempt before it: two calls, no third" "$(calls)" "$IDN $IDN "
unset CATALOG_BOARD_PAUSE STUB_NOCLOCK

# --- a counterfeit -----------------------------------------------------------------------------------------------------
reset
lerdisk
queue SD_RT_crc_validation_tests "5 suite_fail.log"
queue SD_RT_error_injection_tests "5 suite_fail.log"
queue SD_RT_register_tests "5 suite_fail_setaside.log"
run '$000001F4'
expect_eq "counterfeit exits 0" "$RC" 0
expect_eq "counterfeit: no load arm, capacity check and reformats in place" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $FMT $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $CAP $IDN $FMT $IDN $MB $IDN $CRC $IDN $FMT $IDN $EI $IDN "
expect_eq "counterfeit: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
expect_eq "counterfeit: every format step carries the counterfeit's own serial number" \
    "$(grep -c "^SD_format_card $(fmt_defs 000001F4) --expect-md5 " "$STUB/args.txt")" "$(grep -c '^SD_format_card' "$STUB/args.txt")"
D="$T/logs/catalog/000001F4"
expect_lacks "dummy-CRC: crc_validation failure is not set aside as premise-invalid" "$(cat "$D/PREMISE-INVALID" 2>/dev/null)" "step 3a"
expect_has "dummy-CRC: crc_validation failure is a canary" "$(canary 000001F4)" "step 3a: FAIL"
expect_has "dummy-CRC: a data-CRC test of the register suite is premise-invalid" "$(cat "$D/PREMISE-INVALID")" "step 3b"
expect_has "step 5 skipped because the census did not switch (not because of the SD_SPEC)" "$(grep '^5	' "$D/steps.tsv")" "did not switch and verify"
expect_lacks "no canary on the class of a card August never asked" "$(canary 000001F4)" "high-speed result"
expect_lacks "the counterfeit's own transcripts are the same card" "$(canary 000001F4)" "IDENTITY-CHANGED"

# --- an SD_SPEC 1 counterfeit that switches and verifies gets its load arm ---------------------------------------------
reset
lerdisk
printf '0 census_yes_l.log\n' > "$STUB/default/SD_card_census"
run '$000001F4'
expect_eq "counterfeit that switches exits 0" "$RC" 0
expect_has "counterfeit that switched: the load arm ran" "$(calls)" "SD_hs_load_arm"
expect_has "counterfeit that switched: capacity check too" "$(calls)" "SD_capacity_check"
expect_lacks "no canary on the class" "$(canary 000001F4)" "high-speed result"

# --- an SD_SPEC 0 card is never asked: step 5 skipped as no CMD6 ----------------------------------------------------------
reset
printf '0 census_spec0.log\n' > "$STUB/default/SD_card_census"
run '$00000F14'
expect_eq "SD_SPEC 0 census exits 0" "$RC" 0
expect_lacks "SD_SPEC 0: no load arm" "$(calls)" "SD_hs_load_arm"
expect_has "SD_SPEC 0: skipped as SD 1.0x, no CMD6" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "SD 1.0x card (SD_SPEC 0): no CMD6, class not asked"
expect_has "the census's SD_SPEC differing from the cold identify's is a canary" "$(canary 00000F14)" "SD_SPEC DISAGREEMENT"
expect_has "build.txt records the census's change of the card flags" "$(cat "$T/logs/catalog/00000F14/build.txt")" "card flags after the census: no_cmd6=1"

# the table says no_cmd6 and the card's own SCR says SD_SPEC 2: a canary, and the card's register is taken
reset
python3 -I - "$T/catalog_expect.json" "$W/expect_nocmd6.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
d["cards"]["00000F14"]["flags"]["no_cmd6"] = True
json.dump(d, open(sys.argv[2], "w"))
PY
CATALOG_EXPECT="$W/expect_nocmd6.json" run --allow-dirty '$00000F14'
expect_eq "a stale no_cmd6 table entry does not stop the visit" "$RC" 0
expect_has "the no_cmd6 / SD_SPEC disagreement is a canary" "$(canary 00000F14)" "NO-CMD6 DISAGREEMENT"
expect_has "the card's SD_SPEC is taken: the load arm ran" "$(calls)" "$HS"
expect_has "an overridden expectation table is a canary" "$(canary 00000F14)" "OVERRIDE: CATALOG_EXPECT"
expect_has "build.txt records the overridden table" "$(cat "$T/logs/catalog/00000F14/build.txt")" "(set by CATALOG_EXPECT)"

# --- a hang ------------------------------------------------------------------------------------------------------------
reset
queue SD_RT_mount_tests "3 suite_hang.log"
run '$00000F14'
expect_eq "a hang with an answering card goes on" "$RC" 0
expect_eq "hang: identify, reformat, then the rest" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $FMT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
expect_has "hang is a CANARY" "$(canary 00000F14)" "exit 3"
expect_eq "hang: every write is straight after an identify" "$(writes_gated "$(calls)")" ok

# identifies before the one after a hang in 3e: the cold one and the gates of 3b, 3d, 3e
HUNG_3E="$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN "
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"      # the identify after the hang does not answer
printf '5 ident_none.log\n' > "$STUB/default/SD_card_identify"
run '$00000F14'
expect_eq "a hang with a silent card exits 10" "$RC" 10
expect_eq "silent card: the remaining steps were skipped" "$(calls)" "$HUNG_3E"
expect_has "the skip is recorded" "$(canary 00000F14)" "does not answer after the hang"
# the identify after a hang must itself be exit 0: an exit 3 that printed an L1 and an answer is no answer
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "3 ident_violet.log"
run '$00000F14'
expect_eq "an identify after a hang that itself hit the timeout exits 10, whatever it printed" "$RC" 10
expect_eq "that identify's timeout: no reformat, nothing after it" "$(calls)" "$HUNG_3E"
expect_has "that identify's own timeout is a CANARY" "$(canary 00000F14)" "step R1: run_test.sh exit 3"
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "137 none"
run '$00000F14'
expect_eq "an identify after a hang that exits 137 stops the visit with 30" "$RC" 30
expect_has "exit 137 there is infrastructure, not a silent card" "$(canary 00000F14)" "step R1: INFRASTRUCTURE: run_test.sh exit 137"
expect_lacks "exit 137 there is not a silent card" "$(canary 00000F14)" "does not answer after the hang"
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "0 ident_other.log"     # another card answers after the hang
run '$00000F14'
expect_eq "another card at the identify after a hang stops the visit with 30" "$RC" 30
expect_has "the change at the recovery identify is recorded" "$(canary 00000F14)" "step R1: IDENTITY-CHANGED"
expect_eq "another card after a hang: no reformat" "$(calls)" "$HUNG_3E"
for fx in nocid broken crcon; do
    reset
    queue SD_RT_mount_tests "3 suite_hang.log"
    idq 4 "0 ident_violet.log"
    queue SD_card_identify "0 ident_$fx.log"
    run '$00000F14'
    expect_eq "an identify after a hang that is not whole ($fx) stops the visit with 30" "$RC" 30
    expect_eq "an identify after a hang that is not whole ($fx): no reformat" "$(calls)" "$HUNG_3E"
done
# an identify after a hang that answers but one of whose reads failed: the card answers, so the hang is recorded and the
# reformat follows (plan 4.1, exit 3's row), but behind a write gate of its own, since that identify clears no write
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "0 ident_sdstatus.log"   # R1
run '$00000F14'
expect_eq "a failed read at the identify after a hang does not stop the visit (30): the pass goes on" "$RC" 0
expect_eq "a failed read at R1: its own gate, then the reformat, then the rest" "$(calls)" \
    "$HUNG_3E$IDN $FMT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
expect_eq "a failed read at R1: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
expect_has "R1 records READ-FAILED and that it clears no write" "$(canary 00000F14)" "step R1: READ-FAILED: card gate: READ-FAILED (step-1 transcript: the ID-READ line shows sdstatus=-2"
expect_has "R1's record says the reformat waits on its own gate" "$(canary 00000F14)" "this identify clears no write, so the reformat that follows the hang waits on a write gate of its own"
expect_has "the reformat after R1 had its own gate identify" "$(ls "$T/logs/catalog/00000F14")" "pre-rf-after-3e-identify-before-rf-after-3e.log"
expect_lacks "a failed read at R1 is no CARD-GATE stop" "$(canary 00000F14)" "CARD-GATE"
# and when the reformat's own gate fails a read too, the card's remaining steps are skipped (10)
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
idq 2 "0 ident_sdstatus.log"                    # R1 and the reformat's gate (the cold identify and 3b, 3d, 3e before it)
run '$00000F14'
expect_eq "a failed read at R1 and at the reformat's gate ends the visit 10" "$RC" 10
expect_eq "a failed read at R1 and at the reformat's gate: no reformat" "$(calls)" "$HUNG_3E$IDN "
expect_has "the reformat's gate records the failed read" "$(canary 00000F14)" "step pre-rf-after-3e: READ-FAILED"
# a --census-only census hang whose identify after it answers with a failed read: no reformat follows, so it ends as a
# write gate's failed read does (10, a power cycle owed), never an infrastructure stop
reset
queue SD_card_census "3 suite_hang.log"
idq 1 "0 ident_violet.log"
queue SD_card_identify "0 ident_sdstatus.log"
run --census-only '$00000F14'
expect_eq "census-only: a failed read at the identify after a census hang ends 10, not 30" "$RC" 10
expect_eq "census-only: a failed read at R1: no reformat" "$(calls)" "$IDN $CEN $IDN "
expect_has "census-only: R1 records READ-FAILED and the plan's end" "$(canary 00000F14)" "step R1: READ-FAILED: card gate: READ-FAILED (step-1 transcript: the ID-READ line shows sdstatus=-2"
expect_has "census-only: R1's record says no reformat follows and a power cycle is owed" "$(canary 00000F14)" "no reformat follows (a --census-only visit writes nothing): nothing more is written; the card's remaining steps are skipped and recorded, and the next swap is its power cycle"
expect_lacks "census-only: R1's record promises no reformat" "$(canary 00000F14)" "waits on a write gate of its own"
expect_has "census-only: the run's last line names the failed read" "$OUTTXT" "STOPPED: the census hung, and a read of the card failed at the identify after the hang in step 4 (READ-FAILED)"
# the same in a full visit whose writes are already blocked: no reformat follows, the read-only steps after it are
# skipped and recorded (10)
reset
queue SD_format_card "0 fmt_unguarded.log"
queue SD_card_census "3 suite_hang.log"
idq 1 "0 ident_violet.log"
queue SD_card_identify "0 ident_sdstatus.log"   # R1, after the census hang
run '$00000F14'
expect_eq "writes blocked: a failed read at the identify after a census hang ends 10" "$RC" 10
expect_eq "writes blocked: a failed read at R1: no reformat and no closing identify" "$(calls)" "$IDN $FMT $CEN $IDN "
expect_has "writes blocked: R1's record says no reformat follows" "$(canary 00000F14)" "no reformat follows (the writes are blocked)"
expect_has "writes blocked: the closing identify is skipped for the failed read" "$(grep '^7	' "$T/logs/catalog/00000F14/steps.tsv")" "a read of the card failed at the identify after the hang in step 4 (READ-FAILED)"
# the marker check is made at a READ-FAILED identify after a hang too
reset
queue SD_card_census "3 census_yes.log"
idq 1 "0 ident_violet.log"
queue SD_card_identify "0 ident_sdstatus.log"
STUB_HOOK_AT=3 STUB_HOOK='echo "a line added during the visit" >> "$SD/../DOCs/cards/CARD-STATE.md"' run --census-only '$00000F14'
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE.md
expect_eq "census-only: a marker changed before a READ-FAILED identify after a hang ends the visit 20" "$RC" 20
expect_has "census-only: that identify names the changed marker file" "$(canary 00000F14)" "step R1: MARKER-FILE-CHANGED: CARD-STATE.md"

# hangs in each later step
reset
queue SD_card_census "3 census_yes.log"        # a census that hung after it verified high speed: its facts are kept
run '$00000F14'
expect_eq "a census hang with an answering card exits 0" "$RC" 0
expect_eq "census hang: identify, reformat, and the load arm still runs on the census's own facts" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $FMT $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
reset
queue SD_card_census "3 suite_hang.log"
idq 7 "0 ident_violet.log"                       # the cold identify and the gates of 3b, 3d-3h
queue SD_card_identify "5 ident_none.log"
printf '5 ident_none.log\n' > "$STUB/default/SD_card_identify"
run '$00000F14'
expect_eq "a wedge at the census exits 10" "$RC" 10
expect_eq "a wedge at the census: nothing after the recovery identify" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN "
expect_eq "steps 5, 5b, 3c, 3a, 6 and 7 are skipped as a wedge" "$(grep -c '	skipped	.*card stopped answering' "$T/logs/catalog/00000F14/steps.tsv")" 6
expect_eq "a wedge at the census: steps.tsv lists the rows in execution order" "$(cut -f1 "$T/logs/catalog/00000F14/steps.tsv" | grep -E '^(5|5b|3c|3a|6|7)$' | tr '\n' ' ')" "5 5b 3c 3a 6 7 "
reset
queue SD_hs_load_arm "3 suite_hang.log"
run '$00000F14'
expect_eq "a hang in the load arm with an answering card exits 0" "$RC" 0
expect_eq "load arm hang: identify, reformat, then the reformat the arm always forces, then error_injection" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN "
reset
queue SD_RT_error_injection_tests "3 suite_hang.log"
run '$00000F14'
expect_eq "a hang in error_injection with an answering card exits 0" "$RC" 0
expect_eq "error_injection hang: identify, reformat, then the closing identify" "$(calls)" \
    "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT $IDN $LIFE $IDN $SPD $IDN $BEN $CEN $IDN $HS $IDN $FMT $IDN $BENHS $IDN $MB $IDN $CRC $IDN $EI $IDN $FMT $IDN "
reset
lerdisk
queue SD_capacity_check "3 suite_hang.log"
run '$000001F4'
expect_eq "a hang in the capacity check with an answering card exits 0" "$RC" 0
expect_has "capacity check hang: the identify and a reformat follow" "$(calls)" "$CAP $IDN $FMT"
expect_eq "capacity check hang: every write is straight after an identify" "$(writes_gated "$(calls)")" ok
reset
idq 13 "0 ident_violet.log"                     # the cold identify and every gate of the seating, as HAPPY lists them
queue SD_card_identify "5 ident_none.log"      # the closing identify does not answer
run '$00000F14'
expect_eq "an unanswered closing identify exits 10" "$RC" 10
expect_has "the closing identify's silence is recorded" "$(canary 00000F14)" "closing identify did not answer"
expect_has "the run says the card stopped answering" "$OUTTXT" "the card stopped answering"

# --- a format that fails -------------------------------------------------------------------------------------------------
reset
queue SD_format_card "0 format_fail_cid.log"
queue SD_format_card "0 format_fail_cid.log"
run '$00000F14'
expect_eq "two failed formats end the visit with NOT PUT THROUGH EVERY STEP (11), not 0" "$RC" 11
expect_has "the final message says the card was not put through every step" "$OUTTXT" "NOT PUT THROUGH EVERY STEP"
expect_has "the final message says writes were blocked" "$OUTTXT" "the writes were blocked"
expect_lacks "two failed formats: no writing suite ran" "$(calls)" "SD_RT_"
expect_has "the census still ran (read-only)" "$(calls)" "SD_card_census"
expect_has "the skipped writing steps are canaries" "$(canary 00000F14)" "skipped: the volume is unknown"
expect_eq "two failed formats: the retry had its own identify" "$(calls | sed 's/SD_card_census.*//')" "$IDN $FMT $IDN $FMT "
reset
queue SD_format_card "0 format_fail_cid.log"
run '$00000F14'
expect_eq "a format that fails once and then succeeds ends 0" "$RC" 0
expect_eq "fail then succeed: an identify, then the formatter's retry, then the suites" "$(calls | sed 's/SD_RT_.*//')" "$IDN $FMT $IDN $FMT $IDN "
expect_has "the suites ran" "$(calls)" "$MNT"
expect_has "the retry's identify has its own transcript" "$(ls "$T/logs/catalog/00000F14")" "pre-2-retry-identify-before-2-retry.log"
# a format that hung: the retry waits on an identify that answers
reset
queue SD_format_card "3 suite_hang.log"
run '$00000F14'
expect_eq "a format hang with an answering card goes on" "$RC" 0
expect_eq "format hang: an identify between the hung format and its retry" "$(calls | sed 's/SD_RT_.*//')" "$IDN $FMT $IDN $FMT $IDN "
reset
queue SD_format_card "3 suite_hang.log"
queue SD_card_identify "0 ident_violet.log"
queue SD_card_identify "5 ident_none.log"      # silent after the hung format
printf '5 ident_none.log\n' > "$STUB/default/SD_card_identify"
run '$00000F14'
expect_eq "a format hang with a silent card exits 10" "$RC" 10
expect_eq "format hang with a silent card: the retry never ran" "$(calls | sed 's/ $//')" "$IDN $FMT $IDN"
expect_has "the format hang's silence is recorded as a wedge" "$(canary 00000F14)" "does not answer the identify before step 2-retry"
reset
queue SD_format_card "3 suite_hang.log"
queue SD_card_identify "0 ident_violet.log"
queue SD_card_identify "0 ident_e2f_real.log"  # the never-format card seated while the format hung
run '$00000F14'
expect_eq "the never-format card seated during a hung format stops the visit before the retry" "$RC" 30
expect_eq "the never-format card: the retry never ran" "$(calls | sed 's/ $//')" "$IDN $FMT $IDN"
# a mid-visit reformat that fails twice
reset
queue SD_RT_register_tests "5 suite_fail.log"
queue SD_format_card "0 fmt_violet.log"
queue SD_format_card "0 format_fail_cid.log"
queue SD_format_card "0 format_fail_cid.log"
run '$00000F14'
expect_eq "a mid-visit reformat that fails twice ends 11" "$RC" 11
expect_has "the mid-visit reformat's failure is recorded" "$(canary 00000F14)" "step rf1: the formatter failed twice"
expect_lacks "no suite ran after the failed reformat" "$(calls | sed 's/.*SD_RT_register_tests//')" "SD_RT_"

# --- a conditional card -------------------------------------------------------------------------------------------------
reset
printf '0 ident_max.log\n' > "$STUB/default/SD_card_identify"
run '$5BFECCD8'
expect_eq "the conditional card exits 12 (partial by scope) with step 1 only" "$RC" 12
expect_eq "conditional: cold identify only" "$(calls)" "$IDN "
expect_has "conditional: the run says it was partial" "$OUTTXT" "PARTIAL: conditional card"
expect_eq "conditional: its step-1-only visit has a folder of its own" "$(ls -d "$T/logs/catalog"/_step1-only/5BFECCD8-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
expect_eq "conditional: no <PSN>/ seating was made" "$([ -d "$T/logs/catalog/5BFECCD8" ] && echo yes || echo no)" no
reset
printf '0 ident_max.log\n' > "$STUB/default/SD_card_identify"
printf '0 fmt_max.log\n' > "$STUB/default/SD_format_card"
mkfmt ident_max fmt_max.log
mkfix census_decline census_max.log --from-psn 00000F14 --psn 5BFECCD8 --cid-line-from ident_max.log
printf '0 census_max.log\n' > "$STUB/default/SD_card_census"
mkbench 5BFECCD8 std bench_std_max.log; mkbench 5BFECCD8 hs_ok bench_hs_max.log
printf '0 bench_std_max.log\n' > "$STUB/default/SD_performance_benchmark"
printf '0 bench_std_max.log\n0 bench_hs_max.log\n' > "$STUB/q/SD_performance_benchmark"
run --confirm-conditional '$5BFECCD8'
expect_eq "--confirm-conditional runs the whole pass on the conditional card" "$RC" 0
expect_has "--confirm-conditional formats it" "$(calls)" "$FMT"
reset
run --allow-unlisted '$12345678'
expect_eq "an unlisted card, run with --allow-unlisted, is still named by its CID: the violet identify is another card" "$RC" 20
expect_has "the unlisted card is stopped as a mismatch" "$(canary 12345678)" "PSN-MISMATCH"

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
expect_eq "the visit stopped at the refused step" "$(calls)" "$IDN $FMT $IDN $REG $IDN $RAW $IDN $MNT "
reset
STUB_DRIFT=SD_format_card run '$00000F14'
expect_eq "a format step whose build is not this visit's own pre-flight build stops the visit with 30" "$RC" 30
expect_has "the formatter's drift is a binary md5 mismatch" "$(canary 00000F14)" "BINARY-MD5-MISMATCH"
expect_eq "the visit stopped at the refused format" "$(calls)" "$IDN $FMT "

# --- --manifest: the visit's binaries are a seal's, and nothing is compiled -------------------------------------------------
# mkseal <PSN>: a seal (tools/lib_seal.sh) of the visit's fifteen programs, the formatter's for that PSN, each binary the
# bytes the stub's own build of it writes (so the thirteen table binaries are the table's md5), its header this tree's.
SEALM="$W/seal/manifest.tsv"
. "$T/lib_scope.sh" && seal_scope_load "$P" 2>/dev/null
# mrun <manifest> <args...>: a visit from that seal, pinned to the manifest's md5 as a sheet line pins it
mrun() { local m="$1"; shift; run --manifest "$m" --manifest-md5 "$(md5s < "$m")" "$@"; }
mkseal() {
    local n=0 spec src defs d base syms x
    rm -rf "$W/seal"; mkdir -p "$W/seal"
    printf '# seal head=%s scope=%s pnut=v1.55.13 dirty=0 gate=single-driver made=2026-11-24T00:00:00Z\n' \
        "$(gitc rev-parse HEAD)" "$(gitc log -1 --format=%H -- "${SEAL_PATHS[@]}")" > "$SEALM"
    for spec in "src/UTILS/SD_card_identify|" "src/UTILS/SD_format_card|$(fmt_defs "$1")" \
                "src/regression-tests/SD_RT_crc_validation_tests|" "src/regression-tests/SD_RT_register_tests|" \
                "src/regression-tests/SD_RT_multiblock_tests|" "src/regression-tests/SD_RT_raw_sector_tests|" \
                "src/regression-tests/SD_RT_mount_tests|" "src/regression-tests/SD_RT_lifecycle_tests|" \
                "src/regression-tests/SD_RT_speed_tests|" "src/UTILS/SD_performance_benchmark|" \
                "src/UTILS/SD_performance_benchmark|HIGH_SPEED" "src/regression-tests/SD_RT_error_injection_tests|" \
                "diagnostic-tests/SD_card_census|CENSUS_ONESHOT SD_DBG_HSPEED" "diagnostic-tests/SD_hs_load_arm|" \
                "diagnostic-tests/SD_capacity_check|"; do
        src="${spec%%|*}"; defs="${spec#*|}"; base="$(basename "$src")"
        n=$((n + 1)); d="$(printf '%04d' "$n")"; mkdir -p "$W/seal/$d"
        # the benchmark's two rows share a base name: each is told apart by its -D set and its own directory
        printf 'BIN %s%s\n' "$base" "$(for x in $defs; do printf ' %s' "$x"; done)" > "$W/seal/$d/$base.bin"
        syms="$(printf '%s' "$defs" | tr ' ' ',')"
        printf '%s/%s.bin\t%s\t320000000\t%s\t%s.spin2\t-\n' "$d" "$base" "$(md5s < "$W/seal/$d/$base.bin")" "${syms:--}" "$src" >> "$SEALM"
    done
    # the labels --seal derives beside the manifest: a sealed visit reads them and refuses a seal without
    for x in identify format crc_validation register multiblock raw_sector mount lifecycle speed benchmark benchmark_hs error_injection census hs_load capacity; do
        printf '%s\tstart,stop,spiFollowClock\n' "$x"
    done > "$W/seal/labels.tsv"
}
reset
mkseal 00000F14
mv "$W/seal/labels.tsv" "$W/seal/labels.hold"
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a seal with no labels.tsv refuses the visit before anything runs" "$RC $(calls)" "20 "
expect_has "--manifest: the refusal names the missing labels" "$OUTTXT" "the seal has no labels.tsv beside its manifest"
mv "$W/seal/labels.hold" "$W/seal/labels.tsv"
grep -v '^census	' "$W/seal/labels.tsv" > "$W/seal/labels.short"; mv "$W/seal/labels.tsv" "$W/seal/labels.hold"; mv "$W/seal/labels.short" "$W/seal/labels.tsv"
reset
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a labels.tsv that lacks a program refuses the visit" "$RC $(calls)" "20 "
expect_has "--manifest: the refusal names the program" "$OUTTXT" "has no line for the program census"
mv "$W/seal/labels.hold" "$W/seal/labels.tsv"
reset
mrun "$SEALM" '$00000F14'
D="$T/logs/catalog/00000F14"
expect_has "--manifest: the visit's fields carry the seal's labels" "$(grep '^lifecycle.outcome	' "$D/fields.tsv")" "spiFollowClock,start,stop"
expect_eq "--manifest: a seal of every program runs the whole seating" "$RC" 0
expect_eq "--manifest: the steps are the happy path's, in order" "$(calls)" "$HAPPY"
expect_eq "--manifest: every step is a download" "$(grep -c -- '--download-only$' "$STUB/args.txt")" "$(grep -c . "$STUB/args.txt")"
expect_has "--manifest: the pre-flight is the seal's row, not a build" "$(cat "$D/build-census.txt")" "SEALED: $W/seal/0013/SD_card_census.bin"
expect_lacks "--manifest: no pre-flight build was made" "$(cat "$D"/build-*.txt)" "BUILD-ONLY:"
expect_has "--manifest: every format step is pinned to the seal's formatter for this card" \
    "$(grep '^SD_format_card' "$STUB/args.txt" | sort -u)" "--expect-md5 $(md5s < "$W/seal/0002/SD_format_card.bin") --download-only"
expect_has "--manifest: md5.tsv names the formatter as the seal's row" "$(grep '^format' "$D/md5.tsv")" "the seal's row for this card"
expect_has "--manifest: build.txt records the seal" "$(cat "$D/build.txt")" "seal_manifest=$SEALM md5=$(md5s < "$SEALM")"
expect_has "--manifest: build.txt says the md5 table is not used" "$(cat "$D/build.txt")" "md5_table_source_sha=not used (--manifest"
expect_lacks "--manifest: the md5 table is not pinned" "$(cat "$D/build.txt")" "pin: catalog_md5_expected.md"
expect_has "--manifest: md5.tsv's expected md5s are the seal's rows" "$(grep '^census' "$D/md5.tsv")" "the seal's row"
DRY="$("$T/catalog_pass.sh" --dry-run --manifest "$SEALM" --manifest-md5 "$(md5s < "$SEALM")" '$00000F14' 2>&1)"
expect_has "--manifest: the dry plan says every step is a download" "$DRY" "every step is run_test.sh --download-only"
expect_has "--manifest: the dry plan's census line is the download of its sealed row" "$DRY" \
    "run_test.sh --download-only $W/seal/0013/SD_card_census.bin --expect-md5 $(md5s < "$W/seal/0013/SD_card_census.bin") --manifest-md5 $(md5s < "$SEALM")"
expect_lacks "--manifest: the dry plan names no compile" "$DRY" "SD_card_census.spin2 -t"
expect_has "--manifest: the dry plan says the seal passes the bench check" "$DRY" "the seal: passes the bench check"
DRY="$("$T/catalog_pass.sh" --dry-run --manifest "$SEALM" --manifest-md5 ffffffffffffffffffffffffffffffff '$00000F14' 2>&1)"
expect_has "--manifest: a dry plan of a seal of another md5 says a real run refuses it" "$DRY" "the seal: a real run would REFUSE it"
OUTTXT="$("$T/catalog_pass.sh" --dry-run --manifest "$SEALM" '$00000F14' 2>&1)"; RC=$?
expect_eq "--manifest without --manifest-md5 is a usage error" "$RC" 64
# the manifest is pinned for the visit: one that changes after the pins stops the visit before the next step
reset
mkseal 00000F14
STUB_HOOK_AT=2 STUB_HOOK="echo '# edited' >> '$SEALM'" mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a manifest changed during the visit stops it (infrastructure)" "$RC" 30
expect_has "--manifest: that stop names the manifest" "$(canary 00000F14)" "JUDGING-CODE-CHANGED: manifest.tsv"
# a sealed binary whose md5 is not its row's when the step comes: run_test.sh refuses it (exit 6), never retried
reset
mkseal 00000F14
STUB_HOOK_AT=2 STUB_HOOK="echo moved >> '$W/seal/0004/SD_RT_register_tests.bin'" mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a sealed binary refused at its step stops the visit (infrastructure)" "$RC" 30
expect_has "--manifest: the refusal is a BINARY-REFUSED canary with run_test.sh's line" "$(canary 00000F14)" "BINARY-REFUSED: === REFUSED: sealed binary md5"
expect_eq "--manifest: the refused step is not retried" "$(grep -c "^$REG --expect-md5" "$STUB/args.txt")" 1
# the sealed branch of the board-not-up loop: a download of a sealed binary that found no board is made again
reset
mkseal 00000F14
export CATALOG_BOARD_PAUSE=0 STUB_NOCLOCK="$IDN"
queue SD_card_identify "2 nodevice.log"
mrun "$SEALM" '$00000F14'
unset CATALOG_BOARD_PAUSE STUB_NOCLOCK
expect_eq "--manifest: a sealed download that found no board, then did, exits 0" "$RC" 0
expect_eq "--manifest: the sealed identify was downloaded twice, then the happy path" "$(calls)" "$IDN $HAPPY"
expect_eq "--manifest: every call of the board-not-up loop was a download" "$(grep -c -- '--download-only$' "$STUB/args.txt")" "$(grep -c . "$STUB/args.txt")"
# the seal is the one owner of the md5s: a sealed binary the table does not hold, with no table at all, is the visit's
reset
mkseal 00000F14
printf 'BIN SD_RT_register_tests sealed elsewhere\n' > "$W/seal/0004/SD_RT_register_tests.bin"
REGMD5="$(md5s < "$W/seal/0004/SD_RT_register_tests.bin")"
awk -v m="$REGMD5" 'BEGIN { FS = OFS = "\t" } $1 == "0004/SD_RT_register_tests.bin" { $2 = m } { print }' "$SEALM" > "$SEALM.t" && mv "$SEALM.t" "$SEALM"
mrun "$SEALM" --md5-table "$W/no-such-table.md" '$00000F14'
expect_eq "--manifest: no md5 table and a binary the table does not hold, and the visit runs" "$RC" 0
expect_has "--manifest: the register step is pinned to its sealed row, not the table" "$(grep '^SD_RT_register_tests' "$STUB/args.txt")" "--expect-md5 $REGMD5 --download-only"
# and without --manifest the table is still required
reset
run --md5-table "$W/no-such-table.md" '$00000F14'
expect_eq "an unsealed visit with no md5 table is refused" "$RC" 20
reset
mkseal 00000F14
grep -v SD_card_census "$SEALM" > "$SEALM.t" && mv "$SEALM.t" "$SEALM"
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a seal lacking a program refuses the visit" "$RC" 20
expect_has "--manifest: the refusal names the program" "$OUTTXT" "census(no sealed binary in the manifest"
expect_eq "--manifest: a refused seal ran nothing" "$(calls)" ""
reset
mkseal 000001F4
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a seal whose formatter is another card's refuses the visit" "$RC" 20
expect_has "--manifest: that refusal names the formatter" "$OUTTXT" "format(no sealed binary in the manifest"
expect_eq "--manifest: nothing ran for another card's seal" "$(calls)" ""
reset
mkseal 00000F14
echo "changed" >> "$W/seal/0004/SD_RT_register_tests.bin"
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a sealed binary that is not its row's md5 refuses the visit" "$RC" 20
expect_has "--manifest: that refusal names it" "$OUTTXT" "register(the sealed binary"
reset
mkseal 00000F14
sed "s/scope=[0-9a-f]*/scope=$(printf '%040d' 5)/" "$SEALM" > "$SEALM.t" && mv "$SEALM.t" "$SEALM"
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a seal of other source refuses the visit" "$RC" 20
expect_has "--manifest: that refusal says the seal cannot run here" "$OUTTXT" "the seal cannot be run here"
reset
mkseal 00000F14
sed 's/ pnut=v1.55.13 / pnut=v1.55.11 /' "$SEALM" > "$SEALM.t" && mv "$SEALM.t" "$SEALM"
mrun "$SEALM" '$00000F14'
expect_eq "--manifest: a seal built by another compiler refuses the visit" "$RC" 20
expect_has "--manifest: that refusal names the compiler" "$OUTTXT" "the seal was built by pnut-ts v1.55.11"
rm -rf "$W/seal"
run --write-md5-table --manifest "$SEALM"
expect_eq "--write-md5-table with --manifest is a usage error" "$RC" 64
# --seal: the container's own seal of a visit, and that seal run as the visit's binaries
reset
rm -rf "$W/seal2"
run --seal "$W/seal2" '$00000F14'
expect_eq "--seal seals the visit's binaries" "$RC" 0
expect_eq "--seal writes a row for each of the fifteen programs" "$(grep -vc '^#' "$W/seal2/manifest.tsv")" 15
expect_eq "--seal derives the driver labels of the fifteen programs, beside the manifest" "$(grep -c . "$W/seal2/labels.tsv")" 15
expect_has "--seal's labels hold what the lifecycle suite reaches (unmount, spiFollowClock)" "$(grep '^lifecycle	' "$W/seal2/labels.tsv")" ",unmount,"
expect_has "--seal says it derived the labels" "$OUTTXT" "driver labels derived for 15 programs"
expect_eq "--seal holds the benchmark twice, the second by its -D HIGH_SPEED" "$(grep -c 'SD_performance_benchmark' "$W/seal2/manifest.tsv") $(grep 'SD_performance_benchmark' "$W/seal2/manifest.tsv" | grep -c 'HIGH_SPEED')" "2 1"
expect_has "--seal seals the formatter for the visit's PSN" "$(grep 'SD_format_card' "$W/seal2/manifest.tsv")" "$(fmt_defs 00000F14 | tr ' ' ',')"
expect_eq "--seal runs nothing on the card" "$(calls)" ""
mrun "$W/seal2/manifest.tsv" '$00000F14'
expect_eq "a visit from --seal's own seal runs the whole seating" "$RC" 0
expect_eq "a visit from --seal's own seal runs the happy path's steps" "$(calls)" "$HAPPY"
expect_has "--seal's header records the single-driver gate" "$(head -1 "$W/seal2/manifest.tsv")" " gate=single-driver "
rm -rf "$W/seal2"
STUB_SINGLE_DRIVER_FAIL=1 run --seal "$W/seal2" '$00000F14'
expect_eq "--seal on a tree that fails the single-driver gate is refused" "$RC" 20
expect_eq "a tree that fails the single-driver gate gets no seal" "$([ -e "$W/seal2/manifest.tsv" ] && echo sealed || echo none)" none
rm -rf "$W/seal2"
run --seal "$W/seal2" --dry-run '$00000F14'
expect_eq "--seal with --dry-run is a usage error" "$RC" 64
run --seal "$W/seal2" --list-binaries
expect_eq "--seal with a second mode is a usage error" "$RC" 64
PNUT_STUB_VERSION="PNut-TS: v1.55.11" run --seal "$W/seal2" '$00000F14'
expect_eq "--seal by a compiler that is not the catalog's pin is refused" "$RC" 20
expect_has "that refusal names the compiler" "$OUTTXT" "pnut-ts must report v1.55.13 to seal"
rm -rf "$W/seal2"

# --- --identity: the identity pass, one holder position a call, the census only, nothing written ----------------------
IDD="$T/logs/catalog/_identity"
mkfix census_yes census_unknown.log --psn 12345678          # a sound CID whose PSN the catalog does not hold
reset
run --identity --position 1
expect_eq "identity: a matched card with a clean census exits 0" "$RC" 0
expect_eq "identity: the census and nothing else ran (no identify, no format, no suite)" "$(calls)" "$CEN "
expect_eq "identity: the census passed --expect-md5 with a hash" "$(grep -c -- '^SD_card_census.*--expect-md5 [0-9a-f]\{32\}$' "$STUB/args.txt")" 1
expect_eq "identity: the last line names the position, the card and its high-speed indicator" "$(printf '%s\n' "$OUTTXT" | tail -1)" \
    "IDENTITY: position 1 (holder 1, slot 1): \$0000_0F14 Gigastone \"Camera Plus\" 64GB SDXC [full] -- matched by CID; high speed: claims yes; switch accepted; verify ok [yes]"
expect_has "identity: the summary's line comes before it" "$(printf '%s\n' "$OUTTXT" | tail -2 | head -1)" "identity-summary: 1 of 35 positions seated"
expect_eq "identity: the seating's folder is pos-01/" "$([ -d "$IDD/pos-01" ] && echo yes || echo no)" yes
for f in census.log census.console record.txt build.txt md5.tsv run.log pinned/tools/catalog_generate.py; do
    expect_eq "identity: pos-01/ holds $f" "$([ -f "$IDD/pos-01/$f" ] && echo yes || echo no)" yes
done
expect_has "identity: record.txt says matched" "$(cat "$IDD/pos-01/record.txt")" "result=matched"
expect_has "identity: build.txt records the mode and the position" "$(cat "$IDD/pos-01/build.txt")" "mode=identity
position=1
holder=1
slot=1"
expect_eq "identity: build.txt ends with the seating's exit" "$(tail -1 "$IDD/pos-01/build.txt")" "visit_exit=0"
expect_has "identity: the summary is written" "$(cat "$IDD/SUMMARY.md" 2>/dev/null)" '| 1 | 1.1 | `$0000_0F14` |'
expect_eq "identity: no seating folder of the full pass is made" "$(ls "$T/logs/catalog" | tr '\n' ' ')" "_identity "
# the same position seated again supersedes the earlier record; another position with the same card is a duplicate
FAKE_TS=261128-120000 run --identity --position 1
expect_eq "identity: a position seated again exits by its own result" "$RC" 0
expect_eq "identity: the earlier seating of the position moves to _superseded/" "$(ls -d "$IDD"/_superseded/pos-01-* 2>/dev/null | wc -l | tr -d ' ')" 1
# a seating whose earlier record cannot be moved aside ends 30, and its build.txt records 30, the exit it ends with
touch "$IDD/_superseded.hold"; mv "$IDD/_superseded" "$IDD/_superseded.dir"; mv "$IDD/_superseded.hold" "$IDD/_superseded"
FAKE_TS=261128-130000 run --identity --position 1
expect_eq "identity: an earlier record that cannot be moved to _superseded/ ends the seating 30" "$RC" 30
WD="$(ls -d "$IDD"/_work-pos-01-* 2>/dev/null | tail -1)"
expect_eq "identity: that seating stays at its _work- folder" "$([ -n "$WD" ] && [ -d "$WD" ] && echo left || echo gone)" left
expect_eq "identity: its build.txt records the exit it ended with, 30, once" \
    "$(tail -1 "$WD/build.txt" 2>/dev/null) $(grep -c '^visit_exit=' "$WD/build.txt" 2>/dev/null)" "visit_exit=30 1"
expect_has "identity: its run.log says why the exit is not the census's" "$(cat "$WD/run.log" 2>/dev/null)" "the seating's exit is 30, not 0"
expect_has "identity: the earlier record is kept as it was" "$(tail -1 "$IDD/pos-01/build.txt")" "visit_exit=0"
rm -f "$IDD/_superseded"; mv "$IDD/_superseded.dir" "$IDD/_superseded"; rm -rf "$WD"
run --identity --position 12
expect_eq "identity: a CID another position already read exits 13" "$RC" 13
expect_has "identity: the duplicate is named" "$OUTTXT" "DUPLICATE: position(s) 1 read the same CID"
expect_has "identity: the summary places position 12 in holder 2, slot 2" "$(grep '^| 12 |' "$IDD/SUMMARY.md")" "| 12 | 2.2 |"
reset
queue SD_card_census "0 census_unknown.log"
run --identity --position 3
expect_eq "identity: a PSN the catalog does not hold exits 13" "$RC" 13
expect_has "identity: it is reported unmatched and placed on no entry" "$OUTTXT" "\$1234_5678 -- UNMATCHED: PSN \$1234_5678 is not in the expectation table. It is placed on no entry"
expect_lacks "identity: an unmatched card's line names no card the operator never seats" "$OUTTXT" "Kingston"
expect_eq "identity: an unmatched card's seating is still the position's record" "$([ -d "$IDD/pos-03" ] && echo yes || echo no)" yes
reset
queue SD_card_census "0 census_decline.log"
run --identity --position 13
expect_eq "identity: a card that declines exits 0" "$RC" 0
expect_has "identity: a decliner's line carries the switch asked anyway, and its refusal" "$OUTTXT" \
    "high speed: claims no; switch asked anyway: refused (result \$F, nothing changed); verify n/a [decline]"
reset
queue SD_card_census "0 census_other.log"          # a PSN the catalog holds, in a CID that is not its card's
run --identity --position 4
expect_eq "identity: a held PSN with another CID exits 13" "$RC" 13
expect_has "identity: it is a MISMATCH, never a match" "$OUTTXT" "MISMATCH: PSN \$0000_01C7 is Gigastone Camera Plus 32GB, and the CID differs"
reset
queue SD_card_census "5 census_noinit.log"
run --identity --position 5
expect_eq "identity: a card that does not initialize exits 10" "$RC" 10
expect_has "identity: the operator is told to power-cycle and seat it again" "$OUTTXT" "no identity -- the card did not initialize (CENSUS-NOINIT): no register was read. Power-cycle, seat the same card again, and run position 5 again"
expect_lacks "identity: the no-identity line asks the operator to name no card" "$OUTTXT" "Kingston"
expect_has "identity: the no-identity line is the last line" "$(printf '%s\n' "$OUTTXT" | tail -1)" "IDENTITY: position 5 (holder 1, slot 5): no identity"
expect_has "identity: the summary records it unidentified" "$(grep '^| 5 |' "$IDD/SUMMARY.md")" "unidentified"
# a retry that reads no identity never takes the place of a matched record of the same position
reset
run --identity --position 5
expect_eq "identity: position 5 is matched first" "$RC $(grep -c '^result=matched$' "$IDD/pos-05/record.txt")" "0 1"
queue SD_card_census "5 census_noinit.log"
FAKE_TS=261128-140000 run --identity --position 5
expect_eq "identity: a retry with no identity still exits 10" "$RC" 10
expect_eq "identity: the matched record stays pos-05/" "$(grep -c '^result=matched$' "$IDD/pos-05/record.txt")" 1
expect_eq "identity: the retry is kept under _superseded/" "$(ls -d "$IDD"/_superseded/pos-05-*-noidentity 2>/dev/null | wc -l | tr -d ' ')" 1
expect_has "identity: the retry's line says the earlier match stands" "$(printf '%s\n' "$OUTTXT" | tail -1)" "The earlier record of position 5 (matched) stands"
expect_has "identity: the summary keeps the match" "$(grep '^| 5 |' "$IDD/SUMMARY.md")" "matched by CID"
# an earlier record of any sound CID (here unmatched) is protected the same way
reset
queue SD_card_census "0 census_unknown.log"
run --identity --position 6
expect_eq "identity: position 6 first reads a sound CID the catalog does not hold" "$RC $(grep -c '^result=unmatched$' "$IDD/pos-06/record.txt")" "13 1"
queue SD_card_census "5 census_noinit.log"
FAKE_TS=261128-150000 run --identity --position 6
expect_eq "identity: the no-identity retry exits 10 and leaves the unmatched record pos-06/" \
    "$RC $(grep -c '^result=unmatched$' "$IDD/pos-06/record.txt")" "10 1"
expect_has "identity: the retry's line names the record that stands" "$(printf '%s\n' "$OUTTXT" | tail -1)" "The earlier record of position 6 (unmatched) stands"
# a retry that cannot be filed under _superseded/ ends 30, stays at _work-, and does not claim it was kept
reset
run --identity --position 7
rm -rf "$IDD/_superseded"; touch "$IDD/_superseded"
queue SD_card_census "5 census_noinit.log"
FAKE_TS=261128-160000 run --identity --position 7
expect_eq "identity: a no-identity retry that cannot be filed aside ends 30" "$RC" 30
WD="$(ls -d "$IDD"/_work-pos-07-* 2>/dev/null | tail -1)"
expect_eq "identity: that retry stays at its _work- folder and records 30" \
    "$([ -n "$WD" ] && [ -d "$WD" ] && echo left || echo gone) $(tail -1 "$WD/build.txt" 2>/dev/null)" "left visit_exit=30"
expect_lacks "identity: that retry's line does not claim it was kept under _superseded/" "$(printf '%s\n' "$OUTTXT" | tail -1)" "is kept under"
expect_eq "identity: the matched record of position 7 is untouched" "$(grep -c '^result=matched$' "$IDD/pos-07/record.txt")" 1
rm -f "$IDD/_superseded"
# an all-zero CID (a read that did not happen) matches no entry, not even the one that records 16 x $00
reset
sed -e 's/REG-CID: \(\$[0-9A-F][0-9A-F] *\)\{16\}/REG-CID: $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00 $00/' \
    -e 's/psn=\$00000F14/psn=$00000000/' "$STUB/fixtures/census_yes.log" > "$STUB/fixtures/census_zero_cid.log"
expect_has "identity: the all-zero fixture carries the zero CID" "$(cat "$STUB/fixtures/census_zero_cid.log")" "REG-CID: \$00 \$00 \$00 \$00"
queue SD_card_census "0 census_zero_cid.log"
run --identity --position 8
expect_eq "identity: an all-zero CID is no identity (exit 10)" "$RC" 10
expect_has "identity: the all-zero CID is named as a read that did not happen" "$(printf '%s\n' "$OUTTXT" | tail -1)" "bytes 0-14 are all \$00: a read that did not happen"
reset
queue SD_card_census "3 census_yes.log"
run --identity --position 6
expect_eq "identity: a matched card whose census hung exits 11" "$RC" 11
expect_has "identity: the census that did not end clean is named" "$OUTTXT" "the census did not end clean (run_test.sh exit 3"
reset
queue SD_card_census "1 census_yes.log"
run --identity --position 7
expect_eq "identity: run_test.sh exit 1 stops the seating (infrastructure)" "$RC" 30
expect_eq "identity: an infrastructure stop files under _identity/_refused/" "$(ls -d "$IDD"/_refused/pos-07-* 2>/dev/null | wc -l | tr -d ' ') $([ -d "$IDD/pos-07" ] && echo kept || echo none)" "1 none"
reset
export CATALOG_BOARD_PAUSE=0 STUB_NOCLOCK="SD_card_census"
queue SD_card_census "2 nodevice.log"
run --identity --position 8
unset CATALOG_BOARD_PAUSE STUB_NOCLOCK
expect_eq "identity: a board not yet up after the swap is called again, then the census runs" "$RC $(calls)" "0 $CEN $CEN "
# usage and refusals: nothing runs
reset
for args in "--identity" "--identity --position 0" "--identity --position 36" "--identity --position x" \
            "--identity --position 1 \$00000F14" "--position 1" "--identity --position 1 --census-only" \
            "--identity --position 1 --confirm-conditional" "--identity-summary --position 1"; do
    # shellcheck disable=SC2086
    run $args
    expect_eq "identity: '$args' is a usage error and runs nothing" "$RC $(calls)" "64 "
done
run --dry-run --identity --position 12
expect_eq "identity: a dry run exits 0 and runs nothing" "$RC $(calls)" "0 "
expect_has "identity: the dry run names the position and its holder" "$OUTTXT" "IDENTITY PASS PLAN for position 12 (holder 2, slot 2)"
expect_has "identity: the dry run's census is the census build" "$OUTTXT" "census: ./run_test.sh diagnostic-tests/SD_card_census.spin2 -t 120 -D CENSUS_ONESHOT -D SD_DBG_HSPEED"
tools_edit card_gate.py
run --identity --position 2
expect_eq "identity: a dirty judging tool refuses the seating before the census" "$RC $(calls)" "20 "
tools_restore card_gate.py
STUB_DRIFT=SD_card_census run --identity --position 2
expect_eq "identity: a census build that is not the table's stops the seating" "$RC" 30
reset
run --identity --position 9
run --identity-summary
expect_eq "identity: --identity-summary writes the summary again and runs nothing" "$RC $(calls)" "0 $CEN "
expect_has "identity: --identity-summary names the seated count" "$OUTTXT" "1 of 35 positions seated"
# --seal --identity seals the census alone, and a seating runs from it with nothing compiled
reset
rm -rf "$W/seal3"
run --seal "$W/seal3" --identity
expect_eq "identity: --seal --identity exits 0" "$RC" 0
expect_eq "identity: --seal --identity seals one program, the census" "$(grep -vc '^#' "$W/seal3/manifest.tsv") $(grep -c 'SD_card_census' "$W/seal3/manifest.tsv")" "1 1"
run --seal "$W/seal3" --identity --position 2
expect_eq "identity: --seal --identity takes no position" "$RC" 64
mrun "$W/seal3/manifest.tsv" --identity --position 10
expect_eq "identity: a seating from the identity seal exits 0" "$RC" 0
expect_eq "identity: the sealed census was downloaded, nothing compiled" "$(grep -c -- '--download-only$' "$STUB/args.txt") $(calls)" "1 $CEN "
expect_has "identity: build.txt records the seal" "$(cat "$IDD/pos-10/build.txt")" "seal_manifest=$W/seal3/manifest.tsv"
rm -rf "$W/seal3"

# --- the real run_test.sh: --build-only, --expect-md5, a quoted cache directory, a log this run made ----------------------
reset
CSRC="$P/diagnostic-tests/SD_card_census.spin2"
WANT_MD5="$(printf 'STUBBIN SD_card_census\n' | md5s)"
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --build-only -D CENSUS_ONESHOT 2>&1)"; RC=$?
expect_eq "run_test.sh --build-only exits 0" "$RC" 0
expect_has "run_test.sh --build-only prints the binary's path and md5" "$OUTTXT" "BUILD-ONLY: $P/diagnostic-tests/SD_card_census.bin md5=$WANT_MD5"
expect_lacks "run_test.sh --build-only downloads nothing" "$OUTTXT" "Running test"
expect_eq "run_test.sh --build-only never starts the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
expect_has "run_test.sh reads the build's clock from the compiler's listing" "$OUTTXT" "Clock:   320000000 Hz"
# a build that leaves no listing has no clock to record: refused with exit 1 before anything is downloaded
OUTTXT="$(STUB_NO_LISTING=1 "$T/run_test_real.sh" "$CSRC" --build-only 2>&1)"; RC=$?
expect_eq "a build with no listing is refused with exit 1, --build-only included" "$RC" 1
expect_has "the refusal says no build clock was read" "$OUTTXT" "REFUSED: no build clock"
expect_lacks "a build with no clock prints no BUILD-ONLY line" "$OUTTXT" "BUILD-ONLY:"
OUTTXT="$(STUB_NO_LISTING=1 "$T/run_test_real.sh" "$CSRC" 2>&1)"; RC=$?
expect_eq "a run with no listing is refused with exit 1" "$RC" 1
expect_lacks "a run with no clock never starts" "$OUTTXT" "Running test"
expect_eq "a run with no clock never starts the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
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
# the download is a private copy of the binary, not the shared .bin, and the copy is gone once the run ends
TERM_BIN="$(sed -n 's/^term --headless -r \([^ ]*\) .*/\1/p' "$STUB/term_calls.txt" 2>/dev/null | tail -1)"
expect_has "the terminal is given a private copy, not the shared .bin" "$TERM_BIN" "run_test."
expect_lacks "the terminal is not given the shared .bin path" "$TERM_BIN" "$P/diagnostic-tests/"
expect_eq "the private copy keeps the program's basename" "$(basename "$TERM_BIN")" "SD_card_census.bin"
expect_eq "the private copy is removed when the run ends" "$([ -e "$TERM_BIN" ] || [ -d "$(dirname "$TERM_BIN")" ] && echo left || echo gone)" gone
OUTTXT="$("$T/run_test_real.sh" "$CSRC" --expect-md5 xyz 2>&1)"; RC=$?
expect_eq "a malformed --expect-md5 is a usage error" "$RC" 64

# --download-only: a sealed binary (tools/lib_seal.sh) is downloaded with nothing compiled, held to --expect-md5 and to
# its manifest row, whose clock is the one recorded
cp "$REAL_ROOT/tools/lib_seal.sh" "$T/lib_seal.sh"
SEALD="$P/tools/logs/seal/t"
mkdir -p "$SEALD/0001"
"$T/run_test_real.sh" "$CSRC" --build-only > /dev/null 2>&1
cp "$P/diagnostic-tests/SD_card_census.bin" "$SEALD/0001/SD_card_census.bin"
SMD5="$(md5s < "$SEALD/0001/SD_card_census.bin")"
printf '# seal head=%s scope=%s pnut=v1.55.13 dirty=0 gate=single-driver made=2026-11-24T00:00:00Z\n0001/SD_card_census.bin\t%s\t300000000\tCENSUS_ONESHOT\tdiagnostic-tests/SD_card_census.spin2\t-\n' \
    "$(gitc rev-parse HEAD)" "$(gitc log -1 --format=%H -- "${SEAL_PATHS[@]}")" "$SMD5" > "$SEALD/manifest.tsv"
SMM="$(md5s < "$SEALD/manifest.tsv")"
rm -f "$STUB/term_calls.txt" "$W/pnut_dl.txt"
OUTTXT="$(STUB_ARGS_LOG="$W/pnut_dl.txt" "$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 "$SMM" -t 30 2>&1)"
expect_has "--download-only reaches the terminal" "$(cat "$STUB/term_calls.txt" 2>/dev/null)" "--headless"
expect_eq "--download-only gives the terminal a private copy of the sealed binary" \
    "$(sed -n 's/^term --headless -r \([^ ]*\) .*/\1/p' "$STUB/term_calls.txt" 2>/dev/null | tail -1 | sed 's|.*/run_test\.[^/]*/||')" "SD_card_census.bin"
expect_eq "--download-only never starts the compiler" "$([ -s "$W/pnut_dl.txt" ] && echo compiled || echo none)" none
expect_has "--download-only records the manifest row's clock" "$OUTTXT" "Clock:   300000000 Hz (the manifest row's"
rm -f "$STUB/term_calls.txt"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 00000000000000000000000000000000 --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "--download-only with another --expect-md5 is refused (exit 6)" "$RC" 6
expect_has "the refusal names both hashes" "$OUTTXT" "REFUSED: sealed binary md5 $SMD5 is not the expected 00000000000000000000000000000000"
expect_eq "a refused sealed binary never reaches the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
RLOG="$(printf '%s\n' "$OUTTXT" | tr -d '\033' | sed -n 's/^.*Log file: //p' | sed 's/\[[0-9;]*m$//' | tail -1)"
expect_has "a refusal leaves a log holding its REFUSED line" "$(cat "$RLOG" 2>/dev/null)" "[SYSTEM] run_test.sh REFUSED: sealed binary md5 $SMD5"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 ffffffffffffffffffffffffffffffff 2>&1)"; RC=$?
expect_eq "a manifest that is not the md5 given is refused (exit 6)" "$RC" 6
expect_eq "a manifest of another md5 never reaches the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
echo "changed" >> "$SEALD/0001/SD_card_census.bin"
SMD5B="$(md5s < "$SEALD/0001/SD_card_census.bin")"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5B" --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "a sealed binary that is not its manifest row's is refused (exit 6), whatever --expect-md5 says" "$RC" 6
expect_has "that refusal names the row's hash" "$OUTTXT" "is not its manifest row's $SMD5"
expect_eq "a binary that is not its row's never reaches the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
cp "$P/diagnostic-tests/SD_card_census.bin" "$SEALD/0001/SD_card_census.bin"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "--download-only with no --expect-md5 is a usage error" "$RC" 64
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" 2>&1)"; RC=$?
expect_eq "--download-only with no --manifest-md5 is a usage error" "$RC" 64
# a tree whose seal scope is not clean, or has moved on since the seal, refuses every sealed download (exit 6)
echo "' an edit not committed" >> "$P/diagnostic-tests/SD_card_census.spin2"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "a sealed download on a tree with an uncommitted source edit is refused (exit 6)" "$RC" 6
expect_has "that refusal names the dirty scope" "$OUTTXT" "diagnostic-tests/SD_card_census.spin2"
expect_eq "a dirty tree's sealed download never reaches the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
gitc checkout -q -- diagnostic-tests/SD_card_census.spin2
echo "# an untracked tool" > "$T/stray_tool.sh"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "a sealed download with an untracked file in tools/ is refused (exit 6)" "$RC" 6
rm -f "$T/stray_tool.sh"
echo "' a later commit" >> "$P/src/UTILS/SD_card_identify.spin2"
gitc commit -q -am "stale the seal" >/dev/null 2>&1
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 "$SMM" 2>&1)"; RC=$?
expect_eq "a seal made before the scope's last commit is stale: refused (exit 6)" "$RC" 6
expect_eq "a stale seal's download never reaches the terminal" "$([ -e "$STUB/term_calls.txt" ] && echo started || echo no)" no
gitc reset -q HEAD~1 && gitc checkout -q -- src/UTILS/SD_card_identify.spin2   # the commit undone, HEAD the table's again
sed -i.bak 's/dirty=0/dirty=1/' "$SEALD/manifest.tsv"
OUTTXT="$("$T/run_test_real.sh" --download-only "$SEALD/0001/SD_card_census.bin" --expect-md5 "$SMD5" --manifest-md5 "$(md5s < "$SEALD/manifest.tsv")" 2>&1)"; RC=$?
expect_eq "a dirty seal is refused (exit 6)" "$RC" 6
rm -rf "$SEALD"

# a log that was already in the directory before the run is never this run's transcript
mkdir -p "$P/diagnostic-tests/logs"
echo "[2026-11-20T10:00:00.000] Cog0  END_SESSION" > "$P/diagnostic-tests/logs/headless_old.log"
OUTTXT="$("$T/run_test_real.sh" "$CSRC" 2>&1)"; RC=$?
expect_has "an older log in the shared directory is not taken as this run's transcript" "$OUTTXT" "No log file found"
rm -f "$P/diagnostic-tests/logs/headless_old.log"

# the cache directory reaches the compiler as one argument, a space in the path included
SP="$W/sp ace/proj"
mkdir -p "$SP/tools" "$SP/diagnostic-tests"
cp "$T/run_test_real.sh" "$T/lib_verdict.sh" "$T/lib_baton.sh" "$SP/tools/"
echo "' placeholder" > "$SP/diagnostic-tests/SD_card_census.spin2"
USE_CACHE=1 STUB_ARGS_LOG="$W/pnut_args.txt" "$SP/tools/run_test_real.sh" "$SP/diagnostic-tests/SD_card_census.spin2" --build-only > "$W/sp.out" 2>&1
expect_has "a cache directory with a space in its path is one compiler argument" "$(cat "$W/pnut_args.txt" 2>/dev/null)" "$SP/.pnut-cache"
expect_eq "that argument is on a line of its own" "$(grep -cxF "$SP/.pnut-cache" "$W/pnut_args.txt" 2>/dev/null)" 1
expect_has "the build with a space in the path succeeded" "$(cat "$W/sp.out")" "BUILD-ONLY: "

# --- checkers that fail are recorded, never silenced --------------------------------------------------------------
reset
cp "$T/catalog_generate.py" "$W/catalog_generate.real"
cat > "$T/catalog_generate.py" <<'EOF'
import os, subprocess, sys
if os.path.basename(sys.argv[0]) == "card_gate.py":
    # imported by the card gate, which needs the real module's functions: be the real module
    import importlib.util
    _spec = importlib.util.spec_from_file_location("catalog_generate_real", os.environ["REAL_GEN"])
    _real = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_real)
    globals().update({k: v for k, v in vars(_real).items() if not k.startswith("__")})
else:
    args = sys.argv[1:]
    if args[:1] == ["check-step"] and args[args.index("--step") + 1] == "3b":
        sys.stderr.write("boom: injected failure\n")
        sys.exit(2)
    if args[:1] == ["facts"] and args[args.index("--step") + 1] == os.environ.get("FAKE_FACTS_FAIL", "3c"):
        sys.exit(0)
    sys.exit(subprocess.call([sys.executable, "-I", os.environ["REAL_GEN"]] + args))
EOF
REAL_GEN="$REAL_ROOT/tools/catalog_generate.py" run --allow-dirty '$00000F14'
expect_eq "a failing checker does not stop the visit" "$RC" 0
expect_has "a check-step that exits non-zero is a CANARY with its stderr" "$(canary 00000F14)" "checker failed on step 3b: exit 2: boom: injected failure"
expect_has "a facts call that prints nothing is a CANARY" "$(canary 00000F14)" "checker failed on step 3c: no output"
reset
FAKE_FACTS_FAIL=pre-3d REAL_GEN="$REAL_ROOT/tools/catalog_generate.py" run --allow-dirty '$00000F14'
expect_eq "a facts call that fails on a write gate's identify stops the visit with 30" "$RC" 30
expect_has "that failure is a checker fault, not a silent card" "$(canary 00000F14)" "CHECKER-FAULT"
expect_lacks "that failure is not read as a card that does not answer" "$(canary 00000F14)" "does not answer"
expect_eq "nothing wrote after the checker fault" "$(calls)" "$IDN $FMT $IDN $REG $IDN "
cp "$W/catalog_generate.real" "$T/catalog_generate.py"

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

# --- dummy-CRC cards: only a CRC-titled failure is premise-invalid ---------------------------------------------------------------
reset
lerdisk
queue SD_RT_crc_validation_tests "5 suite_fail_other.log"
run '$000001F4'
expect_has "a non-CRC failure in the CRC suite of a dummy-CRC card is a CANARY" "$(canary 000001F4)" "step 3a: FAIL in test(s) #9"
expect_eq "a non-CRC failure there is not premise-invalid" "$(cat "$T/logs/catalog/000001F4/PREMISE-INVALID" 2>/dev/null | grep -c 'step 3a')" 0

# --- step 5 is skipped by scope only behind a census that ended clean ----------------------------------------------------
reset
queue SD_card_census "5 census_decline.log"
run '$00000F14'
expect_eq "a census that exited 5 and did not switch: the visit ends 11, not 0" "$RC" 11
expect_has "step 5 is skipped by failure, naming the census's exit" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "step 4 did not end clean (run_test.sh exit 5"
expect_has "that skip is a canary" "$(canary 00000F14)" "step 5: skipped: step 4 did not end clean"
expect_has "a skip by failure with no blocked write is named as one" "$OUTTXT" "NOT PUT THROUGH EVERY STEP: 2 step(s) were skipped by failure"
expect_has "step 5b is skipped by failure with it" "$(canary 00000F14)" "step 5b: skipped: step 4 did not end clean"
expect_lacks "nothing blocked the writes there, and the final line does not say so" "$OUTTXT" "WRITES BLOCKED"
expect_lacks "nothing blocked the writes there: no blocked-writes clause" "$OUTTXT" "the writes were blocked"
reset
queue SD_card_census "0 census_decline_broken.log"
run '$00000F14'
expect_eq "a census whose instrument is broken and did not switch: the visit ends 11" "$RC" 11
expect_has "the broken census's skip names the instrument" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "instrument BROKEN"
reset
printf '0 census_decline.log\n' > "$STUB/default/SD_card_census"
run '$00000F14'
expect_eq "a clean census that did not switch: step 5 is skipped by scope and the visit ends 0" "$RC" 0
# a census that did not end clean cannot make the card SD_SPEC 0: its SCR is recorded, and step 5 is skipped by failure
reset
queue SD_card_census "5 census_spec0.log"
run '$00000F14'
expect_eq "a census that exited 5 with an SD_SPEC-0 SCR over a cold SD_SPEC 2: the visit ends 11, not 0" "$RC" 11
expect_has "that census's step 5 skip is by failure" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "step 4 did not end clean (run_test.sh exit 5"
expect_lacks "that census does not skip step 5 as an SD 1.0x card" "$(grep '^5	' "$T/logs/catalog/00000F14/steps.tsv")" "SD 1.0x"
expect_has "the SD_SPEC disagreement is still recorded" "$(canary 00000F14)" "SD_SPEC DISAGREEMENT"
expect_lacks "a census that did not end clean changes no card flag" "$(cat "$T/logs/catalog/00000F14/build.txt")" "card flags after the census"

# --- an instrument that says BROKEN is a canary and the pass goes on ------------------------------------------------------
reset
queue SD_card_census "0 census_yes_broken.log"
queue SD_hs_load_arm "0 load_ok_broken.log"
run '$00000F14'
expect_eq "broken census and load arm instruments do not stop the visit" "$RC" 0
expect_has "a broken census is a canary" "$(canary 00000F14)" "step 4: instrument BROKEN"
expect_has "a broken load arm is a canary" "$(canary 00000F14)" "step 5: instrument BROKEN"
reset
lerdisk
queue SD_capacity_check "0 cap_ok_broken.log"
run '$000001F4'
expect_eq "a broken capacity check does not stop the visit" "$RC" 0
expect_has "a broken capacity check is a canary" "$(canary 000001F4)" "step 6b: instrument BROKEN"
# the capacity check is judged against the census: a claim the census's driver sector count does not hold is a canary
reset
lerdisk
sed 's/claimed=[0-9]*/claimed=7777777/g' "$STUB/fixtures/cap_ok.log" > "$STUB/fixtures/cap_claim_other.log"
queue SD_capacity_check "0 cap_claim_other.log"
run '$000001F4'
expect_has "the capacity claim is held to the census's sector count" "$(canary 000001F4)" "step 6b: the capacity check's claim 7777777 differs from the census's driver sector count"

# --- the judging code: what runs is what was pinned --------------------------------------------------------------------
for tool in lib_scope.sh lib_baton.sh lib_seal.sh run_regression.sh sheet_md5_table.sh catalog_md5_expected.md; do
    reset
    tools_edit "$tool"
    run '$00000F14'
    expect_eq "a modified $tool refuses the visit" "$RC" 20
    expect_has "the $tool refusal names it" "$OUTTXT" "$tool(modified)"
    expect_eq "a modified $tool: nothing ran" "$(calls)" ""
    git -C "$P" checkout -q -- "tools/$tool"
done
reset
echo "' edited" >> "$P/src/regression-tests/isp_rt_cards.spin2"
run '$00000F14'
expect_eq "a modified card table refuses the visit" "$RC" 20
expect_eq "a modified card table: nothing ran" "$(calls)" ""
run --allow-dirty '$00000F14'
expect_has "--allow-dirty names the modified card table" "$(canary 00000F14)" "isp_rt_cards.spin2(modified)"
git -C "$P" checkout -q -- src/regression-tests/isp_rt_cards.spin2
reset
STUB_HOOK_AT=3 STUB_HOOK='echo "# edited" >> "$SD/lib_baton.sh"' run '$00000F14'
git -C "$P" checkout -q -- tools/lib_baton.sh
expect_eq "a file run_test.sh sources, edited during the visit, stops it with 30" "$RC" 30
expect_has "the change is named" "$(canary 00000F14)" "JUDGING-CODE-CHANGED: lib_baton.sh"
expect_eq "the step after the edit never ran" "$(calls)" "$IDN $FMT $IDN "
reset
STUB_HOOK_AT=3 STUB_HOOK='echo "# edited" >> "$SD/lib_seal.sh"' run '$00000F14'
git -C "$P" checkout -q -- tools/lib_seal.sh
expect_eq "lib_seal.sh, which run_test.sh sources for a download, edited during the visit, stops it with 30" "$RC" 30
expect_has "that change is named" "$(canary 00000F14)" "JUDGING-CODE-CHANGED: lib_seal.sh"
reset
idq 1 "0 ident_violet.log"
queue SD_card_identify "0 ident_other.log"       # the gate of 3b finds another card, after the tree's card gate was made to permit anything
STUB_HOOK_AT=2 STUB_HOOK='printf "import sys\nprint(\"card gate: PERMITTED (edited)\")\nsys.exit(0)\n" > "$SD/card_gate.py"' run '$00000F14'
git -C "$P" checkout -q -- tools/card_gate.py
expect_eq "an edit to the tree's card gate during the visit does not change it: the pinned copy refuses" "$RC" 30
expect_has "the pinned copy's refusal" "$(canary 00000F14)" "IDENTITY-CHANGED"
expect_lacks "the edited gate never answered" "$(cat "$(cdir 00000F14)/run.log")" "PERMITTED (edited)"
reset
STUB_HOOK_AT=3 STUB_HOOK='printf "echo HIJACKED; exit 77\n" > "$SD/catalog_pass.sh"' run '$00000F14'
git -C "$P" checkout -q -- tools/catalog_pass.sh
expect_eq "an edit to catalog_pass.sh during the visit does not change it" "$RC" 0
expect_lacks "the edited script never ran" "$OUTTXT" "HIJACKED"
expect_eq "the visit ran to its end" "$(calls)" "$HAPPY"

# --- --write-md5-table refusals ---------------------------------------------------------------------------------------
wt() { OUTTXT="$("$T/catalog_pass.sh" --write-md5-table "$W/wt.md" 2>&1)"; RC=$?; }
reset; rm -f "$W/wt.md"
PNUT_STUB_VERSION="PNut-TS: v1.55.11" wt
expect_eq "--write-md5-table refuses a wrong pnut-ts" "$RC" 20
expect_has "--write-md5-table names the pnut-ts pin" "$OUTTXT" "v1.55.13"
echo "' edited" >> "$P/src/UTILS/SD_card_identify.spin2"
wt
git -C "$P" checkout -q -- src/UTILS/SD_card_identify.spin2
expect_eq "--write-md5-table refuses a dirty source scope" "$RC" 20
expect_has "--write-md5-table names the uncommitted source" "$OUTTXT" "uncommitted changes"
tools_edit card_gate.py
wt
git -C "$P" checkout -q -- tools/card_gate.py
expect_eq "--write-md5-table refuses dirty judging code" "$RC" 20
expect_has "--write-md5-table names the judging code" "$OUTTXT" "card_gate.py(modified)"
mv "$P/.claude/baton-flip.conf" "$W/conf.keep"
wt
mv "$W/conf.keep" "$P/.claude/baton-flip.conf"
expect_eq "--write-md5-table refuses an unknown source SHA" "$RC" 20
expect_has "--write-md5-table names the unknown SHA" "$OUTTXT" "source SHA is unknown"
STUB_BO_FAIL=SD_RT_mount_tests wt
expect_eq "--write-md5-table refuses a build that fails" "$RC" 20
expect_has "--write-md5-table names the failed build" "$OUTTXT" "build failed: mount"
STUB_BO_LIE=SD_RT_mount_tests wt
expect_eq "--write-md5-table refuses a binary on disk that is not the build's" "$RC" 20
expect_has "--write-md5-table names the disagreement" "$OUTTXT" "on disk is"
expect_eq "no refused --write-md5-table wrote a table" "$([ -e "$W/wt.md" ] && echo written || echo none)" none
expect_eq "no refused --write-md5-table left its temporary table" "$([ -e "$W/wt.md.tmp" ] && echo left || echo none)" none

# --- usage errors -----------------------------------------------------------------------------------------------------
reset
run --bogus '$00000F14'
expect_eq "an unknown option is a usage error" "$RC" 64
run '$00000F14' '$00000F15'
expect_eq "a second PSN is a usage error" "$RC" 64
run '$00000F14' --md5-table
expect_eq "--md5-table without its file is a usage error" "$RC" 64
run
expect_eq "no PSN is a usage error" "$RC" 64
mkdir -p "$W/elsewhere"
cp "$T/catalog_pass.sh" "$W/elsewhere/catalog_pass.sh"
OUTTXT="$("$W/elsewhere/catalog_pass.sh" --dry-run '$00000F14' 2>&1)"; RC=$?
expect_eq "the script outside tools/ is a usage error" "$RC" 64
expect_eq "no usage error ran anything" "$(calls)" ""

# --- canaries for what a visit was allowed to vary ---------------------------------------------------------------------
reset
echo "' edited" >> "$P/src/UTILS/SD_card_identify.spin2"
run --allow-dirty '$00000F14'
git -C "$P" checkout -q -- src/UTILS/SD_card_identify.spin2
expect_eq "--allow-dirty runs a visit over a dirty source scope" "$RC" 0
expect_has "a dirty source scope is a DIRTY-SOURCE canary" "$(canary 00000F14)" "DIRTY-SOURCE"
reset
mkdir -p "$W/cards"
cp "$P/DOCs/cards/CARD-STATE.md" "$P/DOCs/cards/CARD-STATE-NOTES.md" "$W/cards/"
CATALOG_CARDS_DIR="$W/cards" run '$00000F14'
expect_eq "a CATALOG_CARDS_DIR override runs" "$RC" 0
expect_has "a CATALOG_CARDS_DIR override is a canary" "$(canary 00000F14)" "OVERRIDE: CATALOG_CARDS_DIR"
rm -f "$W/cards/CARD-STATE-NOTES.md"
CATALOG_CARDS_DIR="$W/cards" run --dry-run '$00000F14'
expect_eq "a missing never-format marker file refuses, in a dry run too" "$RC" 20
expect_has "the missing marker file is named" "$OUTTXT" "CARD-STATE-NOTES.md cannot be read"
reset
CATALOG_CENSUS_TIMEOUT=77 CATALOG_HS_LOAD_TIMEOUT=88 CATALOG_CAPACITY_TIMEOUT=99 run --dry-run '$000001F4'
expect_has "CATALOG_CENSUS_TIMEOUT sets the census's timeout" "$OUTTXT" "SD_card_census.spin2 -t 77"
expect_has "CATALOG_HS_LOAD_TIMEOUT sets the load arm's timeout" "$OUTTXT" "SD_hs_load_arm.spin2 -t 88"
expect_has "CATALOG_CAPACITY_TIMEOUT sets the capacity check's timeout" "$OUTTXT" "SD_capacity_check.spin2 -t 99"
for s in crc_validation register multiblock raw_sector mount error_injection; do
    want="$(grep -o "\"SD_RT_${s}_tests.spin2:[0-9]*\"" "$T/run_regression.sh" | head -1 | sed 's/.*:\([0-9]*\)"$/\1/')"
    expect_has "the $s timeout is the roster's ($want)" "$OUTTXT" "SD_RT_${s}_tests.spin2 -t $want"
done

# --- folders: two visits in one second, an empty <PSN>/ ------------------------------------------------------------------
reset
queue SD_card_identify "0 ident_other.log"
queue SD_card_identify "0 ident_other.log"
FAKE_TS=261121-000000 run '$00000F14'
FAKE_TS=261121-000000 run '$00000F14'
expect_eq "two visits in one second: the first folder" "$([ -d "$T/logs/catalog/_refused/00000F14-261121-000000" ] && echo yes || echo no)" yes
expect_eq "two visits in one second: the second folder is -2, never shared" "$([ -d "$T/logs/catalog/_refused/00000F14-261121-000000-2" ] && echo yes || echo no)" yes
reset
mkdir -p "$T/logs/catalog/00000F14"
run '$00000F14'
expect_eq "an empty <PSN>/ is replaced by the seating" "$RC" 0
expect_eq "the seating is <PSN>/ itself, not nested in it" "$(ls "$T/logs/catalog/00000F14"/*.log | wc -l | tr -d ' ')" 29
expect_eq "no work folder nested in <PSN>/" "$(ls -d "$T/logs/catalog/00000F14"/_work-* 2>/dev/null | wc -l | tr -d ' ')" 0
expect_eq "an empty <PSN>/ is not superseded" "$([ -d "$T/logs/catalog/_superseded" ] && echo yes || echo no)" no
reset
run '$00000F14'
before="$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')"
queue SD_RT_raw_sector_tests "137 none"
run '$00000F14'
expect_eq "a visit that stops mid-way (30) leaves the earlier seating untouched" "$(ls "$T/logs/catalog/00000F14" | tr '\n' ' ')" "$before"
expect_eq "a visit that stops mid-way supersedes nothing" "$([ -d "$T/logs/catalog/_superseded" ] && echo yes || echo no)" no
expect_eq "a visit that stops mid-way is kept under _refused/" "$(tail -1 "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ | tail -1)build.txt")" "visit_exit=30"

# --- step 1's PSN-INVALID canary prints what was printed ---------------------------------------------------------------
reset
queue SD_card_identify "0 ident_shortsn.log"
run '$00000F14'
expect_lacks "a short serial number's canary never prints the literal flag value" "$(canary 00000F14)" "serial number '1'"

# --- a hang after the writes are blocked: the identify after it runs, and no reformat --------------------------------------
reset
queue SD_format_card "5 fmt_refused_unread.log"
queue SD_card_census "3 census_yes.log"
run '$00000F14'
expect_eq "a census hang after an unread refusal ends 11" "$RC" 11
expect_eq "a census hang after an unread refusal: the identify after it, the closing identify, and no reformat" "$(calls)" "$IDN $FMT $CEN $IDN $IDN "
expect_lacks "no format ran after the census" "$(calls | sed 's/.*SD_card_census CENSUS_ONESHOT SD_DBG_HSPEED//')" "$FMT"
expect_has "the run says why it did not reformat" "$OUTTXT" "the writes are blocked, so no reformat"

# --- a write gate's identify and a recovery identify are judged as identifies ----------------------------------------------
reset
idq 2 "0 ident_violet.log"
queue SD_card_identify "0 ident_cmd0retry.log"   # the gate of 3d: the card answered only the third CMD0 of init
run '$00000F14'
expect_eq "a gate identify whose init needed CMD0 retries is a canary, and the visit goes on" "$RC" 0
expect_has "the retries at the gate of 3d are a CANARY naming that gate" "$(canary 00000F14)" "step pre-3d: init replies not in the well-behaved form: CMD0 tries 3"
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
queue SD_card_identify "0 ident_noreply.log"     # the identify after the hang: no CMD0 of its init drew a reply
run '$00000F14'
expect_has "a recovery identify is judged as any identify: its init replies are a CANARY" "$(canary 00000F14)" "step R1: init replies not in the well-behaved form: CMD0 tries 5"
expect_lacks "and no NOTE excuses them" "$(cat "$(cdir 00000F14)/NOTES" 2>/dev/null)" "step R1: init"

# --- one definition of a census that ended clean ---------------------------------------------------------------------------
reset
queue SD_card_census "0 census_nocap.log"
run --census-only '$00000F14'
expect_eq "census-only: a census that exited 0 with no answer ends 11" "$RC" 11
expect_has "census-only: the census's missing answer is named" "$(canary 00000F14)" "CENSUS INCOMPLETE: the census did not end clean (run_test.sh exit 0, instrument ok, answers=0)"

# --- the never-format marker files are on record, and a change refuses at step 1, a gate, a recovery identify or a write's call
reset
run '$00000F14'
for f in CARD-STATE.md CARD-STATE-NOTES.md; do
    expect_has "build.txt records the marker file $f by its hash" "$(cat "$T/logs/catalog/00000F14/build.txt")" \
        "pin-info: $f hash=$(git -C "$P" hash-object "$P/DOCs/cards/$f") state=clean"
done
reset
STUB_HOOK_AT=1 STUB_HOOK='echo "a line added during the visit" >> "$SD/../DOCs/cards/CARD-STATE.md"' run '$00000F14'
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE.md
expect_eq "a marker file that changed during the visit refuses it before anything is written" "$RC" 20
expect_has "the changed marker file is named" "$(canary 00000F14)" "MARKER-FILE-CHANGED: CARD-STATE.md"
expect_eq "a changed marker file: nothing but the identify ran" "$(calls)" "$IDN "
# a marker added after step 1 is found by the next write gate, before its write
reset
STUB_HOOK_AT=3 STUB_HOOK='printf "\nnever-format \$0000_0F14\n" >> "$SD/../DOCs/cards/CARD-STATE-NOTES.md"' run '$00000F14'
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE-NOTES.md
expect_eq "a marker added during the visit refuses it at the next write gate (20)" "$RC" 20
expect_has "the gate of 3b names the changed marker file" "$(canary 00000F14)" "step pre-3b: MARKER-FILE-CHANGED: CARD-STATE-NOTES.md"
expect_eq "a marker added during the visit: the suite after that gate never ran" "$(calls)" "$IDN $FMT $IDN "
expect_eq "a marker added during the visit: the visit's records end 20" "$(tail -1 "$(cdir 00000F14)/build.txt")" "visit_exit=20"
expect_eq "a marker added during the visit: the folder is under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
expect_eq "a marker added during the visit: no seating folder" "$([ -d "$T/logs/catalog/00000F14" ] && echo yes || echo no)" no
reset
queue SD_RT_mount_tests "3 suite_hang.log"
idq 4 "0 ident_violet.log"
STUB_HOOK_AT=9 STUB_HOOK='echo "a line added during the visit" >> "$SD/../DOCs/cards/CARD-STATE.md"' run '$00000F14'
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE.md
expect_eq "a marker file changed before the identify after a hang refuses the reformat (20)" "$RC" 20
expect_has "the recovery identify names the changed marker file" "$(canary 00000F14)" "step R1: MARKER-FILE-CHANGED: CARD-STATE.md"
expect_eq "a marker file changed before the recovery identify: no reformat" "$(calls)" "$HUNG_3E"
# a marker added after a gate's own check, before its write's run_test.sh call, refuses the card before that write
reset
STUB_HOOK_AT=3 STUB_HOOK='touch "$STUB/date_armed"' \
    STUB_DATE_HOOK="echo 'never-format \$0000_0F14 (added during the visit)' >> '$P/DOCs/cards/CARD-STATE-NOTES.md'" run '$00000F14'
notes_after="$(cat "$P/DOCs/cards/CARD-STATE-NOTES.md")"
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE-NOTES.md
expect_has "the marker was added after the gate of 3b had run its checks" "$notes_after" "added during the visit"
expect_eq "a marker added after the gate of 3b, before its write, refuses the visit (20)" "$RC" 20
expect_eq "a marker added after the gate of 3b: the suite that gate cleared never ran" "$(calls)" "$IDN $FMT $IDN "
expect_has "step 3b's own check names the changed marker file" "$(canary 00000F14)" "step 3b: MARKER-FILE-CHANGED: CARD-STATE-NOTES.md"
expect_has "step 3b is recorded as not run" "$(grep '^3b	' "$(cdir 00000F14)/steps.tsv")" "not-run"
expect_eq "a marker added after the gate of 3b: the visit's records end 20" "$(tail -1 "$(cdir 00000F14)/build.txt")" "visit_exit=20"
expect_eq "a marker added after the gate of 3b: the folder is under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1
expect_eq "a marker added after the gate of 3b: no seating folder" "$([ -d "$T/logs/catalog/00000F14" ] && echo yes || echo no)" no
# the same after step 1, the gate of the first format
reset
STUB_HOOK_AT=1 STUB_HOOK='touch "$STUB/date_armed"' \
    STUB_DATE_HOOK="echo 'never-format \$0000_0F14 (added during the visit)' >> '$P/DOCs/cards/CARD-STATE-NOTES.md'" run '$00000F14'
notes_after="$(cat "$P/DOCs/cards/CARD-STATE-NOTES.md")"
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE-NOTES.md
expect_has "the marker was added after step 1 had run its checks" "$notes_after" "added during the visit"
expect_eq "a marker added after step 1, before the format, refuses the visit (20)" "$RC" 20
expect_eq "a marker added after step 1: the format never ran" "$(calls)" "$IDN "
expect_has "step 2's own check names the changed marker file" "$(canary 00000F14)" "step 2: MARKER-FILE-CHANGED: CARD-STATE-NOTES.md"
# the identify after a census hang in a --census-only visit makes the marker check too, though no write follows it
reset
queue SD_card_census "3 census_yes.log"
STUB_HOOK_AT=3 STUB_HOOK='echo "a line added during the visit" >> "$SD/../DOCs/cards/CARD-STATE.md"' run --census-only '$00000F14'
git -C "$P" checkout -q -- DOCs/cards/CARD-STATE.md
expect_eq "census-only: a marker file changed before the identify after a census hang ends the visit 20" "$RC" 20
expect_has "census-only: the recovery identify names the changed marker file" "$(canary 00000F14)" "step R1: MARKER-FILE-CHANGED: CARD-STATE.md"
expect_eq "census-only: nothing but the identifies and the census ran" "$(calls)" "$IDN $CEN $IDN "
expect_eq "census-only: that visit is filed under _refused/" "$(ls -d "$T/logs/catalog"/_refused/00000F14-*/ 2>/dev/null | wc -l | tr -d ' ')" 1

# --- the md5s each step expects are read from the pinned table ----------------------------------------------------------
reset
sed "/SD_RT_mount_tests.bin/s/\`[0-9a-f]\{32\}\` |\$/\`00000000000000000000000000000000\` |/" "$T/catalog_md5_expected.md" > "$W/table.edited"
expect_eq "the edited table differs from the committed one in one row" "$(diff "$T/catalog_md5_expected.md" "$W/table.edited" | grep -c '^>')" 1
STUB_BO_HOOK_AT=SD_card_identify STUB_BO_HOOK="cp '$W/table.edited' \"\$SD/catalog_md5_expected.md\"" run '$00000F14'
expect_eq "the hook edited the tree's md5 table during the pre-flight builds" "$(cat "$T/catalog_md5_expected.md" | grep -c '00000000000000000000000000000000')" 1
git -C "$P" checkout -q -- tools/catalog_md5_expected.md
expect_eq "an md5 table edited during the pre-flight builds: the visit runs from the pinned copy" "$RC" 0
expect_eq "an md5 table edited during the pre-flight builds: every step ran" "$(calls)" "$HAPPY"

# --- a folder that cannot be moved: the records say the exit the script gives ---------------------------------------------
reset
run '$00000F14'
: > "$T/logs/catalog/_superseded"                 # a file where the superseded folder must go
run '$00000F14'
rm -f "$T/logs/catalog/_superseded"
expect_eq "a visit whose folder cannot be moved exits 30" "$RC" 30
WD="$(ls -d "$T/logs/catalog"/_work-00000F14-* 2>/dev/null | tail -1)"
expect_eq "the unmoved folder's build.txt ends with the exit the script gave" "$(tail -1 "$WD/build.txt" 2>/dev/null)" "visit_exit=30"
expect_eq "the unmoved folder's steps.tsv ends with that exit" "$(tail -1 "$WD/steps.tsv" 2>/dev/null | cut -f1,3,4)" "visit	end	30"
expect_has "the end row names the failed move" "$(tail -1 "$WD/steps.tsv" 2>/dev/null)" "could not be moved"
# a refusal before step 1, after the work folder exists, whose folder cannot be moved: left at _work-, its records say 20
reset
mkdir -p "$T/logs/catalog"
: > "$T/logs/catalog/_refused"                    # a file where the refused folder must go
STUB_BO_LIE=SD_RT_mount_tests run '$00000F14'
rm -f "$T/logs/catalog/_refused"
expect_eq "a pre-flight refusal whose folder cannot be moved exits 20" "$RC" 20
expect_has "the failed move is named" "$OUTTXT" "could not be moved to _refused/"
WD="$(ls -d "$T/logs/catalog"/_work-00000F14-* 2>/dev/null | tail -1)"
expect_eq "the refusal's folder is left at _work-" "$([ -n "$WD" ] && [ -d "$WD" ] && echo left || echo gone)" left
expect_eq "the unmoved refusal's build.txt ends with 20" "$(tail -1 "$WD/build.txt" 2>/dev/null)" "visit_exit=20"
expect_eq "the unmoved refusal's steps.tsv ends with 20" "$(tail -1 "$WD/steps.tsv" 2>/dev/null | cut -f1,3,4)" "visit	end	20"
expect_eq "a pre-flight refusal ran nothing" "$(calls)" ""

# --- run_regression.sh's reformat: its own card gate, the formatter's bench build for that card, its refusal ------------
rr() { OUTTXT="$(cd "$T" && ./run_regression.sh --reformat-only 2>&1)"; RC=$?; }
reset
rr
expect_eq "run_regression --reformat-only formats a card its gate permits" "$RC" 0
expect_eq "run_regression: the gate's identify, then the formatter" "$(calls)" "$IDN $FMT "
expect_has "run_regression: the formatter is the bench build for the card the gate named" "$(grep '^SD_format_card' "$STUB/args.txt" 2>/dev/null)" "SD_format_card $(fmt_defs 00000F14) --expect-md5"
reset
lerdisk
rr
expect_has "run_regression: another card's gate gives the formatter that card's serial number" "$(grep '^SD_format_card' "$STUB/args.txt" 2>/dev/null)" "SD_format_card $(fmt_defs 000001F4) --expect-md5"
for fx in fmt_refused_wrong fmt_refused_never fmt_refused_unread; do
    reset
    queue SD_format_card "5 $fx.log"
    rr
    expect_eq "run_regression: a formatter refusal ($fx) ends it" "$RC" 1
    expect_has "run_regression: the refusal ($fx) is named" "$OUTTXT" "FORMAT REFUSED (reason="
done
for fx in "3 ident_violet.log" "5 ident_violet.log" "0 ident_e2f_real.log" "0 ident_broken.log" "0 ident_crcon.log" "0 ident_nocid.log" "0 ident_none.log" "0 ident_sdstatus.log"; do
    reset
    queue SD_card_identify "$fx"
    rr
    expect_eq "run_regression: a gate that does not pass ($fx) ends it before the formatter" "$RC" 20
    expect_eq "run_regression: a gate that does not pass ($fx): nothing was formatted" "$(calls)" "$IDN "
done

echo "test_catalog_pass: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
