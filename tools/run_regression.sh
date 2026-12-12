#!/bin/bash
#
# run_regression.sh - Unified regression runner for SD FAT32 driver
#
# Usage: ./run_regression.sh [options]
#
# Runs all regression suites in dependency order (foundational-first), with
# per-file progress and a final summary table. Designed to run END-TO-END,
# UNATTENDED, in a single invocation — no chunking, no manual resume.
#
# Options:
#   --from <name>      Resume from a specific suite (substring match on basename): the suites
#                      before it are not run (nor compiled by --compile-only, nor sealed by --seal).
#   --include-format   Include the format and fsck tests (WARNING: erases SD card!)
#   --compile-only     Only compile all tests, do not run on hardware (a gate: see COMPILE PHASES)
#   --manifest <file> --manifest-md5 <hex>
#                      Download the sealed binaries of <file>, whose md5 the sheet gives, and compile
#                      nothing but the restore vehicle (see SEALED BINARIES)
#   --seal <dir> [--seal-card <8 hex>]...
#                      Container side: build every binary this invocation would download into the seal
#                      <dir> and touch no hardware (see SEALED BINARIES)
#   --no-reformat      Do NOT reformat the card during the run (see below)
#   --audit-each       Run the read-only audit after each suite (off by default; the closing audit still runs)
#   --clean-each       Reformat before every suite (off by default; a reformat follows any suite that did not pass)
#   --reformat-only    Reformat the card and exit (recovery after a failed run)
#   --stop-on-failure  Halt at the first failing suite (forensic runs — see below)
#   --no-preflight     Skip the preflight card identify, the incoming audit and the closing audit
#   --log <file>       Tee all output to <file> (poll it while a background run works)
#   --layer <L>        Run only the suites in layer L0..L4 of the ladder (comma list allowed)
#   --set <A|B|C>      Run only the suites of one run set (see RUN SETS)
#   --user-build       The build a user ships: no SD_INCLUDE_STACK_CHECK (see BUILD ARMS)
#   --flags <set>      One feature-flag build of the smoke suite (see BUILD ARMS)
#   --max-open-files <1|8>  The handle pool at 1 or 8 slots instead of 6 (see BUILD ARMS)
#   --debug-channels <list>  Driver debug channels lit, at most two (see BUILD ARMS)
#
# BUILD ARMS
# ----------
# The default sweep builds every suite the way the suite asks: each names the feature flags it
# needs and SD_INCLUDE_STACK_CHECK, which puts a check in front of every worker command. No user
# build carries that check, and no user build carries the flag sets below on their own. The
# release charter (section 3.1, 3.2; the flag set is the 2026-11-20 ruling D2, the debug-channel
# build is D3) asks for those builds to be certified, so each is a knob here. An arm is a SUBSET
# and certifies only its own configuration, at the commit it ran (charter section 7.5 step 9, the
# matrix): it builds a roster chosen by what the arm needs, says which suites it left out and
# why, and the verdict names the arm.
#
#   --user-build           Builds the suites with -D RT_USER_BUILD. A suite honors it when its flag
#                          block puts the STACK_CHECK lines behind "#ifndef RT_USER_BUILD" (or names
#                          no STACK_CHECK at all); the roster is the suites that honor it, and the
#                          rest are listed. A test that reads the worker's queue block, which exists only
#                          with STACK_CHECK, is opened and marked NOT RUN in its suite under this symbol
#                          (async, session, multicog, cogcwd, timestamp). Format, fsck, fsck_guards,
#                          fsck_windows and identify (the first four run only with --include-format)
#                          honor it with no test marked NOT RUN: they hand the observer no
#                          worker-stack getter, so the worker's depth, its STACK WATERMARK line and
#                          its end-mark overflow watch are absent; the helper-stack verdicts still print.
#   --flags <set>          Builds SD_RT_smoke_tests (the flag-agnostic suite: what every build must do)
#                          and the suites that test the set's own feature, with the -D flags of the set
#                          and -D RT_FLAGS_FROM_BUILD, which makes a feature suite drop its own flag
#                          block. A feature suite is built only once its flag block honors that symbol
#                          (an "#ifndef RT_FLAGS_FROM_BUILD" line); the rest are listed as owed.
#                          A set carries the flags its feature suites need beyond the named one, and the
#                          flag lists in the option parse say why. Feature suites and flags per set:
#                            async       async, error_handling    ASYNC DEBUG RAW TEST_HOOKS
#                            defrag      defrag                   DEFRAG RAW DEBUG
#                            raw         raw_sector               RAW DEBUG SPEED REGISTERS TEST_HOOKS INSTRUMENT
#                            registers   register                 REGISTERS RAW
#                            speed       speed                    SPEED REGISTERS RAW
#                            debug       error_handling           DEBUG
#                            test_hooks  test_hooks               TEST_HOOKS RAW REGISTERS DEBUG ADVANCED
#                            all        volume, directory, mount, mount_interaction, crc_validation,
#                                        multiblock, recovery, error_injection, cogcwd, stress
#                                                                 ALL TEST_HOOKS
#                            core, health, advanced, instrument, demo   the smoke suite only (health has no suite
#                                        of its own: mount and crc_validation need the raw, debug, speed
#                                        and hook tiers together and run in 'all')
#                          A set with an owed feature suite exits non-zero, with the owed suites printed.
#                          Sets: core, async, defrag, raw, registers, speed (SPEED needs REGISTERS,
#                          the driver refuses it alone, so the set carries both), health, debug,
#                          advanced, instrument, test_hooks, all (SD_INCLUDE_ALL), demo (the flags
#                          src/DEMO/SD_demo_shell.spin2 exports: ASYNC, RAW, REGISTERS, SPEED,
#                          DEFRAG, HEALTH). A flag build is a user build; it does not combine with the
#                          other knobs or with --layer, --only and --set.
#   --max-open-files <n>   Builds the suites with -D RT_MAX_OPEN_FILES_<n>, n = 1 or 8; the driver's
#                          default is 6. A suite honors it when it has an "#ifdef RT_MAX_OPEN_FILES_"
#                          line choosing the driver declaration's override (tokens: pnut-ts -D cannot
#                          carry a value, so each size is a named symbol). The roster is the suites
#                          that honor it.
#   --debug-channels <l>   Builds the L0 suites (unless --layer, --only or --set chose others) with
#                          -D SD_DBG_<NAME> for each channel in the comma list: init, mount, file,
#                          dir, sector, status, ident, hspeed, api, recover. At most two: with
#                          three lit, the L0 suites overrun the 16 KB table of debug() strings
#                          (the build fails with "DEBUG data is too long").
#
# --user-build, --max-open-files and --debug-channels combine; each narrows the roster. Phase 1c
# (the shipped consumers) is the full gate's, so an arm skips it.
#
# RUN SETS
# --------
# The roster is divided into three run sets, and every suite of it is in exactly one of them: set A
# is run on every card, set B on a few nominated cards, set C once per release on one card. The lists
# are _run_set_suites(), and _suite_set() names the set of one suite. A roster suite in no set, or in
# more than one, refuses every run of suites (exit 1), as a suite file outside the roster does.
#   --set <A|B|C>  Runs the suites of that set, in roster order, and no other: a run of each of the
#                  three sets is a run of every suite of the roster. Refused (exit 1) with --layer or
#                  --only (two selections), with --flags (a flag build chooses its own suites), and
#                  for any set but A, B or C. Without --set the whole roster runs.
#   --set C        Holds the format and fsck suites, which erase the card, so it is refused without
#                  --include-format, the opt-in to that erase; the refusal holds under --compile-only,
#                  so set C is never compiled short. Sets A and B hold no suite --include-format adds.
# With the other options a set run is what a roster run is, over the set's suites:
#   --from <name>      resumes inside the set: the match is looked for among the set's suites only,
#                      and the set's suites before it are not run (nor compiled, nor sealed).
#   --clock, --hs-always, --timeout-scale
#                      build and time the set's suites as they do the roster's. --user-build,
#                      --max-open-files and --debug-channels narrow the set to the suites the arm
#                      can build; under --debug-channels the set replaces the L0 default.
#   --seal <dir>       seals what the set run downloads: the set's suites (from --from on), the
#                      identify, the audit and the formatter for each --seal-card.
#   --manifest <file>  needs a row for every suite of the set: a seal made from the whole roster with
#                      --include-format holds every set's suites, and a seal made from another set
#                      lacks this one's and is refused before the card is touched.
#
# COMPILE PHASES
# --------------
# --compile-only runs phases 1 (every suite of the roster), 1b (the support vehicles), 1b2 (the
# singleton-diamond check) and 1c (the shipped consumers) and exits; it is part of the build gate.
# A hardware run does not run them: the gate runs them at the commit the bench runs, the seal builds
# every binary a visit downloads, and run_test.sh compiles each program at its own launch when the
# run is not --manifest. A compile that fails at a launch is that suite's failure (run_test.sh exit
# 1), or a failed reformat, and is reported where it happens. A hardware run that compiles clears
# the object cache once at its start (not on a --from resume), so its builds are made from nothing.
#
# SEALED BINARIES
# ---------------
# The container builds every binary a bench visit runs at the seal (tools/lib_seal.sh states the
# manifest), and the bench downloads them. The bench compiles one program: the restore replay's
# sector write-back vehicle, uncached, and only after a suite ended owing sectors, because what it
# writes is read from that suite's log and cannot be built before the suite has run (--manifest, below).
#   --seal <dir>       Builds, through run_test.sh --build-only, every binary this same invocation
#                      would download: each suite of the roster with its -D set, the identify (card
#                      gate and preflight), the audit, and the formatter's bench build for each card
#                      named by --seal-card (8 hex digits, the PSN; repeatable), with --external and
#                      --format-spc as given. It appends their rows to <dir>/manifest.tsv (a build
#                      the manifest holds is not built again, once its binary is found at the row's
#                      md5), touches no hardware and exits 0, or 1 when a build fails or the tree
#                      changed while sealing. A new seal first runs check_single_driver.sh and records
#                      gate=single-driver in its header. With --reformat-only it seals the identify and
#                      the formatters alone. It refuses (1) a tree whose seal scope (the source scope
#                      and tools/, less tools/logs/) holds uncommitted, staged or untracked changes
#                      (SEAL_ALLOW_DIRTY=1 seals one anyway, as dirty=1: a desk seal no bench reader
#                      runs), and a manifest opened at another commit or compiler.
#   --seal-check [--seal-card <8 hex>]...
#                      Reads this invocation as its --seal would, up to the point where that --seal
#                      builds its first binary, and exits there: every option, build-arm, roster,
#                      --set, --layer, --only and --from refusal a --seal of it meets is met here, with the
#                      same message and exit 1. It then says whether the run formats the card (it does
#                      unless --no-reformat; --reformat-only always) and whether a --seal-card names
#                      the card whose formatter the seal would need: 0 the options, the selection and
#                      the cards are a seal's, 1 it formats and no --seal-card is given. It builds
#                      nothing, opens no seal, makes no directory and writes no transcript. NOT judged
#                      here: what the seal itself refuses when it is opened and closed (lib_seal.sh:
#                      the seal scope clean and committed, a seal of another commit or compiler in
#                      <dir>, check_single_driver.sh) and the builds. It does not combine with --seal,
#                      --manifest or --compile-only.
#   --manifest <file> --manifest-md5 <hex>
#                      Every run_test.sh launch of the run is run_test.sh --download-only of the row
#                      for that source and -D set, with the row's md5 as --expect-md5 and the
#                      manifest's as --manifest-md5. Refused (1) before the card is touched: a
#                      manifest that is not the md5 given, is dirty, records no single-driver gate, was
#                      sealed at another seal-scope commit than the tree's, or a tree whose seal scope
#                      is not clean (lib_seal.sh seal_bench_check); a run some of whose suites,
#                      identify or audit have no row, or whose sealed binary is not its row's md5. The
#                      formatter's row is found for the card the gate names; a card with none fails
#                      its reformat, and the sweep ends. A refused download (run_test.sh exit 6) is a
#                      failure with its REFUSED line, never retried.
#                      ONE PROGRAM IS STILL BUILT ON THE BENCH: the sector write-back vehicle of the
#                      restore replay (below), because the sectors it writes are read from the log of
#                      the suite that owed them, after that suite ran. It is built with the cache off
#                      (USE_CACHE=0 CACHE_VERIFY=0), and only by a pnut-ts that reports the seal's
#                      compiler; another refuses the replay.
#
# HANG SIGNATURES
# ---------------
# A suite that hangs is classified, not just timed out: run_test.sh (or the observer on
# cog 0, for the two kinds it can see) writes one "HANG SIGNATURE:" line into the suite's
# log -- A channel-dead, B suite-silent, C worker-wiped, E suite-cog-dead, S silence-stop -- and this runner
# carries it into the suite's reason and into a HANG SIGNATURES block at the end. In a
# memory-watch build the suite cog writes another, D observer-frozen, when the witness cog
# found cog 0 frozen.
#
# SCORING: SILENCE IS NOT SUCCESS
# -------------------------------
# A suite is scored ok ONLY if it produced a parseable totals line. Two rules
# enforce that, and both exist because the runner used to score silence green:
#
#   * NO-SUMMARY => FAIL. SUITE_STATE defaults to "ok", so a suite that failed
#     its mount, bailed, and printed nothing but END_SESSION exited 0 with no
#     totals and was recorded as ok 0/0. Every mount-fail and every
#     SETUP-NOT-MET path in every suite was therefore a silent pass. A completed
#     run with no "Tests - Pass:" line now scores fail with reason "no-summary".
#   * BAD TEST COUNTS => FAIL. The framework prints that line when the number of
#     tests it started does not match the number it scored -- i.e. a test was
#     counted and then never recorded a result. That now scores fail with
#     reason "count-mismatch" rather than being a warning nobody reads.
#
# Truncation is the reason both matter on real hardware: the serial capture can
# be cut off mid-line, and the line most often lost is the totals line itself.
# A truncated pass and a truncated failure are indistinguishable downstream, so
# the only safe reading of "no totals" is failure.
#
#   * NO TOTALS => THE ROW COUNTS THE PER-TEST LINES. A suite that hangs or dies
#     before its totals still scored the tests it ran ("-> pass" / "-> FAIL"), and
#     its row carries those counts, marked "counted from per-test lines", instead
#     of 0 pass, 0 fail. It still scores fail.
#   * run_test.sh EXIT 5 => FAIL. The run reached END_SESSION but its log holds
#     failure markers (lib_verdict.sh defines every run_test.sh exit code).
#
# The scoring and the final verdict live in lib_verdict.sh and are certified
# against canned logs by check_runner_verdicts.sh.
#
# REFORMAT-AFTER IS CONDITIONAL
# -----------------------------
# REFORMAT_AFTER runs only when the suite did NOT pass. On a green run the
# suite's own verified end state IS a clean baseline, so a reformat there costs
# a minute of wall clock and proves nothing. REFORMAT_BEFORE is a different
# thing and is not conditional: fatchain wants a deterministic FAT layout so a
# chain bug reproduces, not a capacity guarantee.
#
# END-TO-END BY DEFAULT
# ---------------------
# A certification sweep wants every suite's result in ONE pass, so by default a
# failing suite is RECORDED and the run CONTINUES. Two mechanisms make that safe:
#
#   1. Infrastructure failures are retried, not counted as test failures. A
#      run_test.sh exit 2 whose binary never reached the P2 (a serial download /
#      checksum glitch — a known USB transient: no log, or a download that never
#      completed) is retried once. If it fails twice it is reported as INFRA, kept
#      distinct from a real test failure, with its cause and the log of the first
#      attempt, which the retry does not replace. A partial run (it downloaded and
#      started, and stopped short of END_SESSION) is NOT retried: a green retry
#      would hide the death, so it is a failure with its cause.
#   2. After a failing suite that is listed in REFORMAT_AFTER, the card is returned
#      to a clean FAT32 baseline before the next suite.
#
#      THAT LIST HOLDS ONLY fatchain, format AND THE THREE fsck SUITES (fsck, fsck_guards, fsck_windows),
#      AND IT IS NOT THE WHOLE STORY.
#      Any suite that ends in a state other than pass is followed by a reformat before the
#      next suite, printed as "after a red suite". --clean-each is off by default, so a
#      suite that passed leaves the card as it is for the next one; --clean-each starts
#      every suite from a clean card.
#
# Use --stop-on-failure for DETECT-style forensic runs, where the on-card damage
# left by the failing suite IS the evidence and must not be reformatted away.
#
# A HUNG SUITE THAT PLANTS DAMAGE IS ALWAYS FOLLOWED BY A REFORMAT
# ----------------------------------------------------------------
# A suite in PLANTS_DAMAGE writes damaged structures (a boot sector, a FAT, a directory
# entry, FSInfo) raw and puts them back itself. When it hangs or times out, nothing on the
# card side can put them back, so in continue mode the runner reformats the card before the
# next suite, whatever --clean-each says, prints a line saying so, and the verdict lists it.
# Under --stop-on-failure the damage is left as evidence, with the recovery hint.
#
# NOT RUN TESTS
# -------------
# A test the framework marked NOT RUN (the card lacks what it needs) is neither a pass nor a
# failure: it changes no row's state and no exit code. The row says "<n> not run", and the
# verdict lists every NOT RUN test by suite, so a certification states what it did not prove.
#
# PREFLIGHT / CLOSING AUDIT
# -------------------------
# Before anything writes to the card, a hardware run identifies the card
# (SD_card_identify: capacity, geometry, SN, warnings), so the transcript is
# self-labeling. A card-identify failure IS fatal: no card, no run. Under
# --no-reformat, which keeps the card's contents, a read-only SD_FAT32_audit then
# reads the INCOMING state; its findings are informational. With the reformat
# (the default) the incoming card is not checked: the baseline format that follows
# rewrites everything a check would read. What that loses is informational only: a
# card left by an aborted run, or by a tool run outside this runner, is wiped unread
# (a run's own audits judge what a run of this runner leaves; a card-writing suite is
# run through this runner so that its leftovers are judged).
#
# The CLOSING audit is the run's proof that the sweep leaves the card healthy, and
# it must pass. Its reading is the last reading of the card: when the audit after
# the last suite (--audit-each, off by default) is the last thing that touched the
# card, that audit is the closing audit, and it is not run twice. When the card was
# formatted after the last suite (which happens only after a suite that failed or
# hung) and nothing ran since, no audit is run only when the format suite ran and
# passed in this same sweep: that suite then certified the formatter whose fresh
# volume the card is (the reformat confirmed FORMAT SUCCESSFUL). Otherwise
# (--no-audit-each, a last suite whose audit did not run, or a final reformat with no
# passing format suite in the sweep) the read-only SD_FAT32_audit runs after the
# last suite.
#
# CARD GATE (host side, every run that talks to the card)
# -------------------------------------------------------
# Every catalog card may be written except PSN $0000_0E2F, which never is, and a program that writes
# to a card consults the gate first. Some suite builds (the smoke suite's feature-flag builds without
# the register tier) cannot read the CID on the target, so this runner gates on the host: before the
# FIRST suite of a run, before the preflight and before the baseline reformat, it runs the read-only
# SD_card_identify through run_test.sh and judges the transcript with card_gate.py --step1 (a whole
# identify, the CID read, no never-format card, no near miss of one, no unread or stuck CID).
# The one gate covers every build of the invocation, --flags included, while the card in the socket is
# not swapped: nothing gates between suites. If the card gate did not pass (the gate refused the card, or
# the card could not be identified), nothing is written, no suite runs, one line names why and the
# transcript, and the run exits 20. Every reformat, and every restore replay, runs its own gate again and
# must find the card the sweep began with (card_gate.py --same-as). A suite build that has no gate of its
# own on the target (the smoke suite without the register tier) is run only through this script, because
# tools/run_test.sh has no gate. --compile-only, --seal and --help touch no card and run none.
# --no-preflight skips the preflight identify and audits, never the gate. There is no skip flag.
#
# CARD IS SCRATCH (regression runner only)
# ----------------------------------------
# A regression run formats the card.
# So a hardware run treats the card as scratch by default: it establishes a
# clean FAT32 baseline before the first suite and reformats around the suites
# that are genuinely destructive (see REFORMAT_BEFORE / REFORMAT_AFTER), so a
# full run goes end-to-end unattended and leaves the card mountable.
#
# GUARD: this destructive behavior lives in THIS script only. Single-suite
# tools/run_test.sh never reformats — it is used here purely as the launcher
# for the format vehicle (src/UTILS/SD_format_card.spin2), unmodified.
# --compile-only and --seal never touch hardware, so they never reformat.
#
# Reformats are the backstop, not the routine: suites are expected to
# self-establish and self-clean their own fixtures.
#
# Under --stop-on-failure the runner does NOT auto-reformat after a failing
# suite — that would destroy the on-card forensic evidence (e.g. the fatchain
# DETECT run, where the post-failure FAT/VBR damage IS the evidence). It prints
# a recovery hint instead; use --reformat-only when done inspecting the card.
# In the default continue-on-failure mode the card IS returned to baseline after
# a failing destructive suite, because the run has to keep going.
#
# Exit codes:
#   0 - Every selected suite passed (--seal: every build sealed)
#   1 - One or more tests failed, an INFRA failure persisted, a reformat failed,
#       or the closing audit failed; --seal: a build failed or the tree cannot be
#       sealed; --manifest: the manifest was refused before the card was touched
#  20 - The card gate did not pass: the card was refused, or the card could not be identified
#       (the identify timed out, left no log, or ended with a run_test.sh exit other than 0)
#       (tools/catalog_pass.sh's EX_REFUSED): at the start, before the baseline reformat or
#       before --reformat-only's format, nothing ran; before a restore mid-sweep, the sweep
#       ended there. A gate that does not pass before a reformat mid-sweep is a failed
#       reformat (1)
#

set -e

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# Preserve the invocation verbatim for the transcript stamp printed in the banner.
REGRESSION_ARGV="$*"

# --- Verify we're in tools directory ---
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TOOLS_DIR_NAME="$(basename "$SCRIPT_DIR")"

if [[ "$TOOLS_DIR_NAME" != "tools" ]]; then
    echo -e "${RED}Error: This script must be run from the tools/ directory${NC}"
    exit 1
fi

PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
REGTEST_DIR="$PROJECT_ROOT/src/regression-tests"

# The verdict logic shared with run_test.sh and check_runner_verdicts.sh: run_test.sh's exit
# codes, _ungroup (every number in a P2 log is underscore-grouped), _clean_log, _latest_log,
# one suite's scoring (rr_score_suite) and the sweep's final verdict (rr_final_verdict).
if ! . "$SCRIPT_DIR/lib_verdict.sh"; then
    echo -e "${RED}Error: cannot source $SCRIPT_DIR/lib_verdict.sh -- refusing to run a sweep it could not score${NC}"
    exit 1
fi
LOG_DIR="$SCRIPT_DIR/logs"

# --- Parse Arguments ---
INCLUDE_FORMAT=false
COMPILE_ONLY=false
# --manifest: the sealed binaries' manifest the run downloads from; --seal: the seal directory the run builds into,
# with the PSNs of the cards whose formatter it seals (SEALED BINARIES in the header).
MANIFEST=""
MANIFEST_MD5=""         # --manifest-md5: the md5 the sheet gives the manifest
SEAL_DIR=""
SEAL_CARDS=()
SEAL_CHECK=false        # --seal-check: say what a --seal of this invocation needs, and build nothing
FROM_SUITE=""
EXTERNAL_PINS=false
REFORMAT=true
# *** NO REFORMAT BETWEEN SUITES, BY DEFAULT. ***
# The suites are certified at the desk when they are built, so a roster run does not
# re-certify them: the bench runs them, gathers the results and gets off. A reformat
# before every suite costs 8-9 minutes per roster and proves nothing a desk run has not.
#
# What the default sweep still formats: once at the start (the baseline: a card that has
# been off the bench cannot be assumed clean, and a format costs about 13 s), around the
# suites in REFORMAT_BEFORE / REFORMAT_AFTER, and before the next suite after any suite
# that did not pass (a failed suite may leave debris that would be charged to the next one).
#
# --clean-each reformats before EVERY suite, for a run that certifies the suites themselves.
CLEAN_EACH=false
# *** NO AUDIT AFTER EVERY SUITE, BY DEFAULT. ***
# A per-suite audit costs 60-80 s, 40-51 minutes per roster. The closing audit still runs
# after the last suite and proves the card ended healthy.
#
# --audit-each runs the read-only audit after each suite, before anything reformats, and
# anything it reports -- an error, a repair it would make, a warning -- fails THAT suite.
# Use it for a run that certifies the suites themselves.
AUDIT_EACH=false
REFORMAT_ONLY=false
STOP_ON_FAILURE=false
PREFLIGHT=true
TEE_LOG=""
STACK_REPORT=false
MEM_WATCH=false
LAYER_SEL=""
# Sectors per cluster for every reformat of the run; empty keeps the format utility's own
# choice from the volume size. Set by --format-spc, which refuses anything but a power of 2
# from 1 to 64.
FORMAT_SPC=""
FORMAT_SPC_FLAG=""
# Whole number multiplying every per-suite timeout of the roster; 1 leaves them as listed.
# Set by --timeout-scale, for an arm whose suites legitimately run longer (4 KB clusters on a
# large card make every full-FAT scan 8 times longer than at 32 KB).
TIMEOUT_SCALE=1
# Comma list of suite short names (SD_RT_<name>_tests) to run instead of the roster; empty
# runs the roster. Set by --only, which is checked against the roster after it is built.
ONLY_SEL=""
# The run set to run instead of the roster (A, B or C; empty runs the roster). Set by --set; the sets are
# _run_set_suites(), checked against the roster after it is built (RUN SETS in the header).
SET_SEL=""
# The build arms (see BUILD ARMS in the header). USER_BUILD is the build without
# SD_INCLUDE_STACK_CHECK; FLAGS_SET names one feature-flag build of the smoke suite; POOL_SIZE is the
# MAX_OPEN_FILES arm (1 or 8, empty for the driver's default); DEBUG_CHANNELS is the comma list of
# driver debug channels to light.
USER_BUILD=false
# The system clock the suites are built for (--clock), in MHz; empty or 320 is the default build, which passes
# nothing. HS_ALWAYS is --hs-always: every mount negotiates high speed.
CLOCK_MHZ=""
HS_ALWAYS=false
FLAGS_SET=""
POOL_SIZE=""
DEBUG_CHANNELS=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --log)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --log requires a file path${NC}"
                exit 1
            fi
            TEE_LOG="$2"
            shift 2
            ;;
        --from)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --from requires a suite name (substring match)${NC}"
                exit 1
            fi
            FROM_SUITE="$2"
            shift 2
            ;;
        --include-format)  INCLUDE_FORMAT=true; shift ;;
        --compile-only)    COMPILE_ONLY=true; shift ;;
        --run-only)
            echo -e "${RED}Error: --run-only is withdrawn: a hardware run compiles nothing up front (run_test.sh builds each program at its launch), and --manifest <file> runs sealed binaries${NC}"
            exit 1
            ;;
        --manifest)
            if [[ -z "${2:-}" || "$2" == -* ]]; then
                echo -e "${RED}Error: --manifest requires the seal's manifest.tsv${NC}"
                exit 1
            fi
            MANIFEST="$2"
            shift 2
            ;;
        --manifest-md5)
            if [[ ! "${2:-}" =~ ^[0-9a-fA-F]{32}$ ]]; then
                echo -e "${RED}Error: --manifest-md5 requires the manifest's md5, 32 hex digits (the sheet's)${NC}"
                exit 1
            fi
            MANIFEST_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"
            shift 2
            ;;
        --seal)
            if [[ -z "${2:-}" || "$2" == -* ]]; then
                echo -e "${RED}Error: --seal requires the seal directory${NC}"
                exit 1
            fi
            SEAL_DIR="$2"
            shift 2
            ;;
        --seal-card)
            if [[ ! "${2:-}" =~ ^[0-9A-Fa-f]{8}$ ]]; then
                echo -e "${RED}Error: --seal-card requires a card's PSN as 8 hex digits (0000_0F14 is 00000F14); got '${2:-}'${NC}"
                exit 1
            fi
            SEAL_CARDS+=("$(printf '%s' "$2" | tr 'a-f' 'A-F')")
            shift 2
            ;;
        --seal-check)      SEAL_CHECK=true; shift ;;
        --external)        EXTERNAL_PINS=true; shift ;;
        -p|--plug)
            # The PropPlug every run downloads through: exported as P2_PLUG, which run_test.sh reads.
            if [[ -z "${2:-}" || "$2" == -* || "$2" =~ [[:space:]] ]]; then
                echo -e "${RED}Error: $1 requires the PropPlug device, one word as 'pnut-term-ts -n' lists it${NC}"
                exit 1
            fi
            export P2_PLUG="$2"
            shift 2
            ;;
        --no-reformat)     REFORMAT=false; shift ;;
        --clean-each)      CLEAN_EACH=true; shift ;;
        --no-clean-each)   CLEAN_EACH=false; shift ;;
        --audit-each)      AUDIT_EACH=true; shift ;;
        --no-audit-each)   AUDIT_EACH=false; shift ;;
        --reformat-only)   REFORMAT_ONLY=true; shift ;;
        --stop-on-failure) STOP_ON_FAILURE=true; shift ;;
        --no-preflight)    PREFLIGHT=false; shift ;;
        --stack-report)    STACK_REPORT=true; shift ;;
        --mem-watch)       MEM_WATCH=true; shift ;;
        --layer)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --layer requires L0, L1, L2, L3 or L4 (comma list allowed, e.g. L0,L1)${NC}"
                exit 1
            fi
            LAYER_SEL="$2"
            shift 2
            ;;
        --only)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --only requires a comma list of suite names (e.g. seek,file_ops)${NC}"
                exit 1
            fi
            ONLY_SEL="$2"
            shift 2
            ;;
        --set)
            if [[ -z "${2:-}" || "$2" == -* ]]; then
                echo -e "${RED}Error: --set requires a run set: A, B or C${NC}"
                exit 1
            fi
            case "$2" in
                A|B|C) SET_SEL="$2" ;;
                *)
                    echo -e "${RED}Error: --set takes A, B or C (the three run sets of the roster); got '$2'${NC}"
                    exit 1
                    ;;
            esac
            shift 2
            ;;
        --user-build)      USER_BUILD=true; shift ;;
        --hs-always)       HS_ALWAYS=true; shift ;;
        --clock)
            case "$2" in
                200|201|250|251|300|301|320|340) CLOCK_MHZ="$2" ;;
                *)
                    echo -e "${RED}Error: --clock requires one of 200, 201, 250, 251, 300, 301, 320, 340 (MHz); got '$2'${NC}"
                    exit 64
                    ;;
            esac
            shift 2
            ;;
        --flags)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --flags requires a set: core, async, defrag, raw, registers, speed, health, advanced, debug, instrument, test_hooks, all or demo${NC}"
                exit 1
            fi
            FLAGS_SET="$2"
            shift 2
            ;;
        --max-open-files)
            case "$2" in
                1|8) POOL_SIZE="$2" ;;
                *)
                    echo -e "${RED}Error: --max-open-files requires 1 or 8 (the driver's default of 6 is the unmodified build); got '$2'${NC}"
                    exit 1
                    ;;
            esac
            shift 2
            ;;
        --debug-channels)
            if [[ -z "$2" || "$2" == -* ]]; then
                echo -e "${RED}Error: --debug-channels requires a comma list of at most two of: init, mount, file, dir, sector, status, ident, hspeed, api, recover${NC}"
                exit 1
            fi
            DEBUG_CHANNELS="$2"
            shift 2
            ;;
        --format-spc)
            case "$2" in
                1|2|4|8|16|32|64) FORMAT_SPC="$2"; FORMAT_SPC_FLAG="-D FORMAT_SPC_$2" ;;
                *)
                    echo -e "${RED}Error: --format-spc requires 1, 2, 4, 8, 16, 32 or 64 (sectors per cluster); got '$2'${NC}"
                    exit 1
                    ;;
            esac
            shift 2
            ;;
        --timeout-scale)
            case "$2" in
                ''|*[!0-9]*|0|0[0-9]*)
                    echo -e "${RED}Error: --timeout-scale requires a whole number of 1 or more (no sign, no leading zero); got '$2'${NC}"
                    exit 1
                    ;;
                *) TIMEOUT_SCALE="$2" ;;
            esac
            shift 2
            ;;
        -h|--help)
            echo "Usage: $0 [--from <name>] [--include-format] [--compile-only]"
            echo "          [--manifest <file> | --seal <dir> [--seal-card <8 hex>]..."
            echo "           | --seal-check [--seal-card <8 hex>]...]"
            echo "          [--external] [-p <PropPlug>] [--no-reformat] [--reformat-only]"
            echo "          [--stop-on-failure] [--no-preflight] [--log <file>] [--stack-report]"
            echo "          [--mem-watch] [--layer L0|L1|L2|L3|L4[,...]] [--set A|B|C]"
            echo "          [--no-clean-each] [--format-spc 1|2|4|8|16|32|64] [--only <name>[,<name>...]]"
            echo "          [--timeout-scale <n>] [--user-build] [--flags <set>] [--max-open-files 1|8]"
            echo "          [--debug-channels <name>[,<name>]]"
            echo ""
            echo "Options:"
            echo "  --from <name>      Resume from suite matching <name> (substring match)"
            echo "  --include-format   Include the format and fsck tests (WARNING: erases SD card!)"
            echo "  --compile-only     Only compile, do not run on hardware (a gate; a hardware run compiles"
            echo "                     nothing up front)"
            echo "  --manifest <file>  Download the sealed binaries of <file> (a seal's manifest.tsv) and"
            echo "                     compile nothing but the restore replay's write-back vehicle. Needs"
            echo "                     --manifest-md5 <hex>, the sheet's md5 of it. Every suite, identify and"
            echo "                     audit the run needs must have a row, the seal must be of this tree's"
            echo "                     seal-scope commit with that scope clean: refused (1) otherwise."
            echo "  --seal <dir>       Container side: build every binary this invocation would download"
            echo "                     into the seal <dir> (manifest.tsv) and touch no hardware."
            echo "  --seal-card <8 hex>  With --seal: the PSN of a card whose formatter (its bench build)"
            echo "                     is sealed; repeatable."
            echo "  --seal-check       Container side: read this invocation as its --seal would, as far as the"
            echo "                     first build, and stop: every option, roster and selection refusal is"
            echo "                     met (exit 1), and a run that formats needs a --seal-card (exit 1"
            echo "                     without one). Builds nothing, opens no seal, writes no transcript."
            echo "  --external        Compile with -D SD_PINS_EXTERNAL (use external SD header)"
            echo "                     Default (no flag): P2 Edge onboard SD slot."
            echo "  -p, --plug <dev>   The PropPlug every run downloads through ('pnut-term-ts -n' lists them)."
            echo "                     Default: the environment's P2_PLUG; with neither, pnut-term-ts selects"
            echo "                     the device itself (right only with one P2 attached)."
            echo "  --no-reformat      Do not reformat the card during the run"
            echo "                     The default sweep formats once at the start and around the"
            echo "                     destructive suites, reformats after a red suite, and audits"
            echo "                     once at the end."
            echo "  --clean-each       Reformat before EVERY suite. Opt-in, for a run that"
            echo "                     certifies the suites themselves."
            echo "  --no-clean-each    The default: no reformat between suites, except after a"
            echo "                     red suite and around the destructive suites."
            echo "  --audit-each       Run the read-only audit after EVERY suite, before any"
            echo "                     reformat; anything it reports fails that suite. Opt-in,"
            echo "                     for a run that certifies the suites themselves."
            echo "  --no-audit-each    The default: audit once, after the last suite."
            echo "  --reformat-only    Reformat the card and exit (recovery after a failed run)"
            echo "  --stop-on-failure  Halt at the first failing suite, preserving on-card"
            echo "                     evidence. Default: record it and CONTINUE to the end."
            echo "  --format-spc <n>   Format every reformat of the run with n sectors per cluster"
            echo "                     (1, 2, 4, 8, 16, 32 or 64) instead of the size-based choice:"
            echo "                     the format vehicle is built with -D FORMAT_SPC_<n>. Not the"
            echo "                     default layout, so a run with it is an arm, not a certification."
            echo "  --timeout-scale <n>  Multiply every per-suite timeout of the roster by n (a whole"
            echo "                     number, 1 or more); printed in the run header. The reformat,"
            echo "                     identify and audit vehicles keep their own timeouts."
            echo "                     Above 1 the suites are built with -D RT_SUITE_TIMEOUT_SCALED, which"
            echo "                     lifts the suite cog's own observer budget (SUITE_TIMEOUT_MS in"
            echo "                     isp_rt_utilities, 900 s) to 24 hours."
            echo "  --only <names>     Run only these suites, in roster order, with the usual reformat"
            echo "                     and audit around each. Names are the suite names without SD_RT_"
            echo "                     and _tests (seek,file_ops); an unknown name is refused with the"
            echo "                     valid ones. format and fsck need --include-format. Not combinable with"
            echo "                     --layer or --set (refused). Composes with --format-spc and --from. A"
            echo "                     subset: it does not certify."
            echo "  --set <A|B|C>      Run only the suites of one run set, in roster order. Every roster suite"
            echo "                     is in exactly one set, so the three sets together are the roster:"
            echo "                       A  the suites run on every card"
            echo "                       B  the suites run on the nominated cards"
            echo "                       C  the suites run once per release, on one card, format and the fsck"
            echo "                          suites among them, which erase the card: --set C is refused"
            echo "                          without --include-format, under --compile-only too"
            echo "                     The sets' suites are listed in the _run_set_suites function of this script,"
            echo "                     and a --set run's banner lists the suites it runs."
            echo "                     Refused with --layer, --only or --flags, and for any other set name."
            echo "                     --from resumes inside the set. --clock, --hs-always and --timeout-scale"
            echo "                     build and time the set's suites as the roster's; --user-build,"
            echo "                     --max-open-files and --debug-channels narrow it to what the arm builds."
            echo "                     --seal seals what the set run downloads; under --manifest every suite"
            echo "                     of the set needs a row (a seal of the whole roster with --include-format"
            echo "                     holds every set). A roster suite in no set, or in two, refuses every run"
            echo "                     of suites."
            echo "  --user-build       BUILD ARM: the build a user ships. Compiles the suites with"
            echo "                     -D RT_USER_BUILD, which takes SD_INCLUDE_STACK_CHECK out of each"
            echo "                     suite's flag block. The roster is the suites that honor it; the rest"
            echo "                     are listed with the reason. A subset: it does not certify."
            echo "  --flags <set>      BUILD ARM: SD_RT_smoke_tests plus the set's feature suites that take the"
            echo "                     build line's flags (the others are listed as owed), built with"
            echo "                     the -D flags of the set (a user build, without STACK_CHECK):"
            echo "                       core         no flag"
            echo "                       health advanced debug  that flag alone (debug: error_handling too)"
            echo "                       async        ASYNC + DEBUG + RAW + TEST_HOOKS (async, error_handling suites)"
            echo "                       defrag       DEFRAG + RAW + DEBUG (defrag suite)"
            echo "                       raw          RAW + DEBUG + SPEED + REGISTERS + TEST_HOOKS + INSTRUMENT (raw_sector suite)"
            echo "                       registers    REGISTERS + RAW (register suite)"
            echo "                       speed        SPEED + REGISTERS + RAW (speed suite)"
            echo "                       instrument   INSTRUMENT (implies DEBUG and HEALTH)"
            echo "                       test_hooks   TEST_HOOKS + RAW + REGISTERS + DEBUG + ADVANCED (test_hooks suite)"
            echo "                       all          ALL + TEST_HOOKS (volume, directory, mount, mount_interaction,"
            echo "                                    crc_validation, multiblock, recovery, error_injection,"
            echo "                                    cogcwd, stress)"
            echo "                       demo         ASYNC + RAW + REGISTERS + SPEED + DEFRAG + HEALTH, the demo shell's set"
            echo "                     Does not combine with --user-build, --max-open-files, --debug-channels,"
            echo "                     --layer, --only or --set."
            echo "  --max-open-files <n>  BUILD ARM: the handle pool at n slots (1 or 8; the default is 6)."
            echo "                     Compiles with -D RT_MAX_OPEN_FILES_<n>; the roster is the suites that"
            echo "                     honor it (multihandle)."
            echo "  --debug-channels <list>  BUILD ARM: the driver's debug channels lit, comma list of at most"
            echo "                     two of init, mount, file, dir, sector, status, ident, hspeed, api,"
            echo "                     recover. Compiles with -D SD_DBG_<NAME>; runs the L0 suites unless"
            echo "                     --layer, --only or --set chose others."
            echo "  --clock <MHz>      BUILD ARM: the suites' system clock, one of 200 201 250 251 300 301 320 340 (any"
            echo "                     other value exits 64). Passes -D SD_TEST_CLK_<MHz>; 320, the default, passes"
            echo "                     nothing. Combines with every other knob. The format, identify and audit"
            echo "                     vehicles keep their own clocks. Below 320 the suites' roster timeouts, and the"
            echo "                     observer's budget, are stretched by 320 / <MHz> rounded up (200: x2) through the"
            echo "                     --timeout-scale mechanism; printed in the header."
            echo "  --hs-always        BUILD ARM: every mount negotiates high speed. Passes -D SD_TEST_HS_ALWAYS alone: the"
            echo "                     driver takes it to imply SPEED and REGISTERS. Combines with the other knobs but"
            echo "                     --flags (which is the named flag alone). The driver starts and resets every"
            echo "                     mount's negotiation mode at HS_ALWAYS under that symbol."
            echo "  --no-preflight     Skip the card identify, the incoming audit (--no-reformat) and the"
            echo "                     closing audit. Never skips"
            echo "                     the card gate: every hardware run first identifies the card (read-only)"
            echo "                     and card_gate.py judges it; a gate that did not pass (the card refused, or"
            echo "                     not identifiable) runs nothing (exit 20)."
            echo "  --log <file>       Tee output to <file> (pollable during a background run)"
            echo "  --stack-report     MEASUREMENT BUILD: compile every suite with"
            echo "                     -D SD_INCLUDE_STACK_REPORT (enlarged worker stack +"
            echo "                     per-suite watermark line) and collect the watermarks"
            echo "                     into the sweep summary. Release sizing input; see the"
            echo "                     formula at the STACK_SIZE CON in the driver."
            echo "  --mem-watch        DIAGNOSTIC BUILD: compile every suite with"
            echo "                     -D RT_MEM_WATCH. The observer on cog 0 copies hub at the"
            echo "                     start and prints every byte that changes afterwards"
            echo "                     (\"* MEM WATCH\" lines; see isp_rt_utilities.spin2)."
            echo "  --layer <L>        Run only the suites in the given layer(s) of the ladder,"
            echo "                     in the usual order. Comma list allowed: --layer L0,L1"
            echo "                       L0  card and raw I/O: lifecycle mount raw_sector multiblock"
            echo "                           crc_validation register identify speed test_hooks (and format,"
            echo "                           still only with --include-format)"
            echo "                       L1  single-file filesystem: smoke file_write idle_worker read_write"
            echo "                           file_ops seek write_read_seek timestamp clock_start clock_rate"
            echo "                           fatchain directory"
            echo "                           dirhandle volume error_handling"
            echo "                       L2  multi-handle, faults and recovery: multihandle"
            echo "                           recovery error_injection guard_limb defrag"
            echo "                           mount_interaction coherence"
            echo "                       L3  multi-cog: multicog cogcwd async stress hs_integrity"
            echo "                       L4  whole-volume utilities: fsck fsck_guards fsck_windows (only"
            echo "                           with --include-format, because they erase the card)"
            echo "                     fifo is outside the ladder and runs only without --layer."
            echo "                     A layer run is a subset: it does not certify."
            echo ""
            echo "A suite that hangs is CLASSIFIED in its log and in the summary, on the line"
            echo "\"HANG SIGNATURE: <A|B|C|D|E|S> ...\":"
            echo "  A channel-dead     the observer's own ticks stopped too (debug channel died)"
            echo "  B suite-silent     the suite cog stopped moving while the observer ticked"
            echo "  C worker-wiped     the worker was seen running, then its state read never-ran"
            echo "  D observer-frozen  memory-watch builds: the witness found cog 0 frozen, stopped it"
            echo "  E suite-cog-dead   the observer found the suite cog gone without its done flag"
            echo "  S silence-stop     the silence watchdog stopped the run: the log grew by no byte"
            echo "                     for the whole silence budget (ticks=none: a blind run)"
            echo ""
            echo "The card is treated as SCRATCH on hardware runs: a clean FAT32 baseline is"
            echo "established before the first suite and the card is reformatted around the"
            echo "destructive suites. This runner is the ONLY place that reformats;"
            echo "single-suite run_test.sh never does."
            echo ""
            echo "The run is END-TO-END by default: suite failures are recorded and the sweep"
            echo "continues; serial-download transients are retried once and reported as INFRA."
            echo ""
            echo "Examples:"
            echo "  $0                              # Full regression, Edge socket, card as scratch"
            echo "  $0 --include-format             # Full regression + format suite"
            echo "  $0 --from volume                # Resume from SD_RT_volume_tests"
            echo "  $0 --compile-only               # Compile check only (never touches the card)"
            echo "  $0 --set A                      # Run set A, the suites run on every card"
            echo "  $0 --set C --include-format     # Run set C, format and fsck among them (erases the card)"
            echo "  $0 --only defrag --seal logs/seal/x --seal-card 00000F14   # container: seal a run's binaries"
            echo "  $0 --only defrag --manifest logs/seal/x/manifest.tsv       # bench: run them, compiling nothing"
            echo "  $0 --external                   # Full regression on external SD header"
            echo "  $0 --no-reformat                # Preserve card contents across the run"
            echo "  $0 --reformat-only              # Restore a card left dirty by a failed run"
            echo "  $0 --stop-on-failure            # Forensic run: halt + preserve evidence"
            echo "  $0 --log ../DOCs/sweep.txt      # Full sweep, transcript teed to a file"
            echo "  $0 --stack-report               # Measurement sweep: collect stack watermarks"
            echo "  $0 --mem-watch --layer L3       # Memory-watch build, multi-cog suites only"
            exit 0
            ;;
        *) echo -e "${RED}Error: Unknown option: $1${NC}"; exit 1 ;;
    esac
done

# --- Tee all output to a transcript -----------------------------------------
# Done immediately after arg parsing so the banner and every phase land in the
# file. Enables "launch in background, poll the log" instead of chunked runs.
#
# ALWAYS ON, not conditional on --log: without it every per-suite log survives but the
# aggregate -- including the Tree: provenance line, whose entire purpose is tying a
# result to a commit -- goes to the console and is lost. A record that depends on the
# operator remembering a flag is not a record. --log still overrides the default path.
#
# --seal-check runs nothing and builds nothing, so it has no transcript: it writes no file at all.
if [[ "$SEAL_CHECK" != true ]]; then
    if [[ -z "$TEE_LOG" ]]; then
        TEE_LOG="${SCRIPT_DIR}/logs/sweep_$(date +%y%m%d-%H%M%S).txt"
    fi
    mkdir -p "$(dirname "$TEE_LOG")"
    exec > >(tee -a "$TEE_LOG") 2>&1
fi

# Build per-test --external flag pass-through (for run_test.sh) and direct
# pnut-ts preprocessor flag (for compile-only path that calls pnut-ts directly).
EXTERNAL_FLAG=""
PIN_DEFINE_FLAG=""
if [[ "$EXTERNAL_PINS" == "true" ]]; then
    EXTERNAL_FLAG="--external"
    PIN_DEFINE_FLAG="-D SD_PINS_EXTERNAL"
fi

# Measurement-build flag pass-through (--stack-report → run_test.sh) and direct
# pnut-ts define for the compile phases that invoke pnut-ts themselves. Suites
# only — the support vehicles (format/identify/audit) don't use the test
# framework and stay on the release stack size.
STACK_FLAG=""
STACK_DEFINE_FLAG=""
if [[ "$STACK_REPORT" == "true" ]]; then
    STACK_FLAG="--stack-report"
    STACK_DEFINE_FLAG="-D SD_INCLUDE_STACK_REPORT"
fi
# The memory watch rides on the same two variables: run_test.sh passes `-D <sym>` through
# to pnut-ts, and the compile phases append STACK_DEFINE_FLAG to theirs. Suites only, like
# --stack-report: the support vehicles do not use the test framework.
if [[ "$MEM_WATCH" == "true" ]]; then
    STACK_FLAG="$STACK_FLAG -D RT_MEM_WATCH"
    STACK_DEFINE_FLAG="$STACK_DEFINE_FLAG -D RT_MEM_WATCH"
fi
# --timeout-scale above 1 stretches the harness timeouts, so the suite cog's own 900 s observer
# budget (isp_rt_utilities SUITE_TIMEOUT_MS) must not end a healthy suite first: the symbol lifts
# it to 24 hours and leaves the scaled harness timeout as the guard. Suites only, as above.
# The roster's timeouts are set for 320 MHz. A --clock below that runs the suites' waits longer by
# 320 / MHz (a counter wrap is 2^32 / clock), so the suites' timeouts, and with them the observer's
# budget, are stretched by that ratio rounded up, through the same scale --timeout-scale sets. The
# reformat, identify and audit vehicles keep their own clocks and their own timeouts
# (TIMEOUT_SCALE alone). 340 MHz rounds up to 1: nothing changes.
CLOCK_TIMEOUT_SCALE=1
if [[ -n "$CLOCK_MHZ" && "$CLOCK_MHZ" -lt 320 ]]; then
    CLOCK_TIMEOUT_SCALE=$(( (320 + CLOCK_MHZ - 1) / CLOCK_MHZ ))
fi
SUITE_TIMEOUT_SCALE=$(( TIMEOUT_SCALE * CLOCK_TIMEOUT_SCALE ))
if [[ "$SUITE_TIMEOUT_SCALE" -gt 1 ]]; then
    STACK_FLAG="$STACK_FLAG -D RT_SUITE_TIMEOUT_SCALED"
    STACK_DEFINE_FLAG="$STACK_DEFINE_FLAG -D RT_SUITE_TIMEOUT_SCALED"
fi

# --- Build arms (see BUILD ARMS in the header) ----------------------------------------
# Each arm adds -D symbols to every SUITE build, the way the knobs above do: STACK_FLAG goes to
# run_test.sh, STACK_DEFINE_FLAG to the compile phases that call pnut-ts themselves. The support
# vehicles and the shipped consumers keep the default build.
ARM_ACTIVE=false
ARM_SYMBOLS=()          # every -D symbol the arms added, for the banner
ARM_NOTES=()            # one line per arm, for the banner
SMOKE_DEFS=""           # --flags: " -D <symbol>" words for the smoke suite alone
FEATURE_DEFS=""         # --flags: " -D <symbol>" words for the set's feature suites

_set_defs() {   # _set_defs <suite file> -- the --flags set's -D words for that suite, empty outside --flags
    [[ -z "$FLAGS_SET" ]] && return 0
    if [[ "$1" == "SD_RT_smoke_tests.spin2" ]]; then echo "$SMOKE_DEFS"; else echo "$FEATURE_DEFS"; fi
}
ARM_DEFINES_TEXT=""     # " -D <symbol>" for each, for the banner

_arm_define() {   # _arm_define <symbol>
    STACK_FLAG="$STACK_FLAG -D $1"
    STACK_DEFINE_FLAG="$STACK_DEFINE_FLAG -D $1"
    ARM_SYMBOLS+=("$1")
    ARM_DEFINES_TEXT="${ARM_DEFINES_TEXT} -D $1"
}

if [[ -n "$FLAGS_SET" ]]; then
    if [[ "$USER_BUILD" == true || -n "$POOL_SIZE" || -n "$DEBUG_CHANNELS" || -n "$LAYER_SEL" || -n "$ONLY_SEL" || -n "$SET_SEL" ]]; then
        echo -e "${RED}Error: --flags builds the smoke suite alone as a user build; it does not combine with --user-build, --max-open-files, --debug-channels, --layer, --only or --set${NC}"
        exit 1
    fi
    FLAG_SYMBOLS=""
    case "$FLAGS_SET" in
        core)        FLAG_SYMBOLS="" ;;
        # A set carries what its feature suites need beyond the named flag, decided from their code:
        #   async       the suite reads slot state through the debug getters, finds files with raw reads and
        #               holds the worker with the TEST_HOOKS hold command
        #   defrag      raw reads and writes plant the FAT, and the debug getters give its geometry
        #   raw         raw_sector also drives the speed setters (SPEED needs REGISTERS), the debug getters,
        #               the test hooks that force its CMD13 answers and data responses, and the instrument getters
        #   registers   register reads start the card with initCardOnly(), which is RAW
        #   speed       its high-speed write and read-back go through raw sector calls
        #   debug       error_handling builds with DEBUG alone; the async set runs it too, the one
        #               build that holds its isComplete() check
        #   test_hooks  the hook suite plants and reads sectors raw, reads the SCR and uses debug getters
        #   all         ALL does not include TEST_HOOKS; the suites in it use the hooks to build their fixtures
        async)       FLAG_SYMBOLS="SD_INCLUDE_ASYNC SD_INCLUDE_DEBUG SD_INCLUDE_RAW SD_INCLUDE_TEST_HOOKS" ;;
        defrag)      FLAG_SYMBOLS="SD_INCLUDE_DEFRAG SD_INCLUDE_RAW SD_INCLUDE_DEBUG" ;;
        raw)         FLAG_SYMBOLS="SD_INCLUDE_RAW SD_INCLUDE_DEBUG SD_INCLUDE_SPEED SD_INCLUDE_REGISTERS SD_INCLUDE_TEST_HOOKS SD_INCLUDE_INSTRUMENT" ;;
        registers)   FLAG_SYMBOLS="SD_INCLUDE_REGISTERS SD_INCLUDE_RAW" ;;
        speed)       FLAG_SYMBOLS="SD_INCLUDE_SPEED SD_INCLUDE_REGISTERS SD_INCLUDE_RAW" ;;
        health)      FLAG_SYMBOLS="SD_INCLUDE_HEALTH" ;;
        advanced)    FLAG_SYMBOLS="SD_INCLUDE_ADVANCED" ;;
        debug)       FLAG_SYMBOLS="SD_INCLUDE_DEBUG" ;;
        instrument)  FLAG_SYMBOLS="SD_INCLUDE_INSTRUMENT" ;;
        test_hooks)  FLAG_SYMBOLS="SD_INCLUDE_TEST_HOOKS SD_INCLUDE_RAW SD_INCLUDE_REGISTERS SD_INCLUDE_DEBUG SD_INCLUDE_ADVANCED" ;;
        all)         FLAG_SYMBOLS="SD_INCLUDE_ALL SD_INCLUDE_TEST_HOOKS" ;;
        demo)        FLAG_SYMBOLS="SD_INCLUDE_ASYNC SD_INCLUDE_RAW SD_INCLUDE_REGISTERS SD_INCLUDE_SPEED SD_INCLUDE_DEFRAG SD_INCLUDE_HEALTH" ;;
        *)
            echo -e "${RED}Error: --flags: unknown set '${FLAGS_SET}'. Sets: core, async, defrag, raw, registers, speed, health, advanced, debug, instrument, test_hooks, all, demo${NC}"
            exit 1
            ;;
    esac
    USER_BUILD=true
    ARM_ACTIVE=true
    # Two flag lists per set. The smoke suite is built with the named flag ALONE (ruling D2: each optional flag
    # alone), plus only what the driver itself refuses to build without. The only such requirement, measured
    # by compile: SD_INCLUDE_SPEED alone fails with "SD_INCLUDE_SPEED requires SD_INCLUDE_REGISTERS"
    # (micro_sd_fat32_fs.spin2:458). The feature suites get FLAG_SYMBOLS, the expanded list above.
    case "$FLAGS_SET" in
        core)        SMOKE_SYMBOLS="" ;;
        async)       SMOKE_SYMBOLS="SD_INCLUDE_ASYNC" ;;
        defrag)      SMOKE_SYMBOLS="SD_INCLUDE_DEFRAG" ;;
        raw)         SMOKE_SYMBOLS="SD_INCLUDE_RAW" ;;
        registers)   SMOKE_SYMBOLS="SD_INCLUDE_REGISTERS" ;;
        speed)       SMOKE_SYMBOLS="SD_INCLUDE_SPEED SD_INCLUDE_REGISTERS" ;;
        health)      SMOKE_SYMBOLS="SD_INCLUDE_HEALTH" ;;
        advanced)    SMOKE_SYMBOLS="SD_INCLUDE_ADVANCED" ;;
        debug)       SMOKE_SYMBOLS="SD_INCLUDE_DEBUG" ;;
        instrument)  SMOKE_SYMBOLS="SD_INCLUDE_INSTRUMENT" ;;
        test_hooks)  SMOKE_SYMBOLS="SD_INCLUDE_TEST_HOOKS" ;;
        all)         SMOKE_SYMBOLS="SD_INCLUDE_ALL" ;;
        demo)        SMOKE_SYMBOLS="SD_INCLUDE_ASYNC SD_INCLUDE_RAW SD_INCLUDE_REGISTERS SD_INCLUDE_SPEED SD_INCLUDE_DEFRAG SD_INCLUDE_HEALTH" ;;
    esac
    SMOKE_DEFS=""
    for _sym in $SMOKE_SYMBOLS; do SMOKE_DEFS="$SMOKE_DEFS -D $_sym"; done
    FEATURE_DEFS=""
    for _sym in $FLAG_SYMBOLS; do FEATURE_DEFS="$FEATURE_DEFS -D $_sym"; done
    _arm_define "RT_FLAGS_FROM_BUILD"
    ARM_NOTES+=("flags=${FLAGS_SET}: no STACK_CHECK; the smoke suite is built with ${SMOKE_SYMBOLS:-no driver flag (core driver)}; the set's feature suites (the ones that take the build line's flags) with ${FLAG_SYMBOLS:-no driver flag (core driver)}")
fi

if [[ "$USER_BUILD" == true ]]; then
    ARM_ACTIVE=true
    _arm_define "RT_USER_BUILD"
    [[ -z "$FLAGS_SET" ]] && ARM_NOTES+=("user build: no SD_INCLUDE_STACK_CHECK (-D RT_USER_BUILD); roster = the suites that honor it")
fi

if [[ -n "$POOL_SIZE" ]]; then
    ARM_ACTIVE=true
    _arm_define "RT_MAX_OPEN_FILES_${POOL_SIZE}"
    ARM_NOTES+=("handle pool: MAX_OPEN_FILES = ${POOL_SIZE} (-D RT_MAX_OPEN_FILES_${POOL_SIZE}), the driver's default is 6; roster = the suites that honor it")
fi

if [[ -n "$DEBUG_CHANNELS" ]]; then
    ARM_ACTIVE=true
    _chan_count=0
    _chan_seen=","
    for _chan in ${DEBUG_CHANNELS//,/ }; do
        case "$_chan" in
            init|mount|file|dir|sector|status|ident|hspeed|api|recover) ;;
            *)
                echo -e "${RED}Error: --debug-channels: unknown channel '${_chan}'. Channels: init, mount, file, dir, sector, status, ident, hspeed, api, recover${NC}"
                exit 1
                ;;
        esac
        if [[ "$_chan_seen" == *",${_chan},"* ]]; then
            echo -e "${RED}Error: --debug-channels: '${_chan}' is named twice${NC}"
            exit 1
        fi
        _chan_seen="${_chan_seen}${_chan},"
        _chan_count=$((_chan_count + 1))
    done
    if [[ $_chan_count -gt 2 ]]; then
        echo -e "${RED}Error: --debug-channels takes at most two channels (got ${_chan_count}): with three lit the L0 suites overrun the 16 KB table of debug() strings and do not build${NC}"
        exit 1
    fi
    for _chan in ${DEBUG_CHANNELS//,/ }; do
        _arm_define "SD_DBG_$(echo "$_chan" | tr '[:lower:]' '[:upper:]')"
    done
    ARM_NOTES+=("debug channels lit: ${DEBUG_CHANNELS} (-D SD_DBG_*); roster = the L0 suites unless --layer, --only or --set chose others")
fi

if [[ -n "$CLOCK_MHZ" && "$CLOCK_MHZ" != 320 ]]; then
    # Every suite sets _CLKFREQ from this symbol in its own CON (pnut-ts takes no _CLKFREQ from an object
    # constant), and the framework compares clkfreq with its own copy at the start of the run. It combines with
    # every other knob, --flags included: the clock changes no flag. The support vehicles keep their clocks.
    ARM_ACTIVE=true
    _arm_define "SD_TEST_CLK_${CLOCK_MHZ}"
    ARM_NOTES+=("system clock: ${CLOCK_MHZ} MHz (-D SD_TEST_CLK_${CLOCK_MHZ}); the format, identify and audit vehicles keep their own clocks")
fi

if [[ "$HS_ALWAYS" == true ]]; then
    # Under SD_TEST_HS_ALWAYS the driver starts every mount in HS_ALWAYS; high speed needs SPEED, and SPEED needs
    # REGISTERS. The driver's own flag-implication block adds both when SD_TEST_HS_ALWAYS is defined, so the symbol
    # is passed alone. It does not combine with --flags: a flag build is the named flag alone.
    if [[ -n "$FLAGS_SET" ]]; then
        echo -e "${RED}Error: --hs-always does not combine with --flags (a flag build is the named flag alone)${NC}"
        exit 1
    fi
    ARM_ACTIVE=true
    _arm_define "SD_TEST_HS_ALWAYS"
    ARM_NOTES+=("high speed always: every mount starts in HS_ALWAYS (-D SD_TEST_HS_ALWAYS, which the driver takes to imply SPEED and REGISTERS); the driver starts and resets each mount's negotiation mode at HS_ALWAYS")
fi

# _run_formats -- true when this invocation formats the card (its baseline reformat, or --reformat-only), so that a
# seal of it holds a formatter built for each card it may run on
_run_formats() {
    [[ "$REFORMAT" == true || "$REFORMAT_ONLY" == true ]]
}

# --- Sealed binaries (SEALED BINARIES in the header) ----------------------------------------
if [[ "$SEAL_CHECK" == true ]]; then
    if [[ -n "$MANIFEST" || -n "$SEAL_DIR" || "$COMPILE_ONLY" == true ]]; then
        echo -e "${RED}Error: --seal-check reads an invocation before it is sealed; it does not combine with --manifest, --seal or --compile-only${NC}"
        exit 1
    fi
fi

# _seal_check_end -- with --seal-check: the answer, and the exit. It is called at the two places where a --seal of this
# invocation calls _seal_vehicles, its first build: in the --reformat-only block, and after the roster, run-set,
# build-arm, --layer, --only and --from refusals. Between the option parse and those two places --seal-check runs what --seal runs
# but the seal's opening (SEAL_DIR is empty, so no directory is made and seal_open is not called), and the transcript
# is not opened for it: nothing on that path writes a file or starts a program other than grep on the suite sources.
_seal_check_end() {
    if ! _run_formats; then
        echo "--seal-check: the run does not format the card: its seal needs no --seal-card"
        exit 0
    fi
    if [[ ${#SEAL_CARDS[@]} -eq 0 ]]; then
        echo -e "${RED}--seal-check: REFUSED -- the run formats the card, and no --seal-card names one${NC}"
        exit 1
    fi
    echo "--seal-check: the run formats the card: its seal holds the formatter for ${SEAL_CARDS[*]}"
    exit 0
}

if [[ -n "$MANIFEST" && -n "$SEAL_DIR" ]]; then
    echo -e "${RED}Error: --manifest runs a seal and --seal builds one; give one${NC}"
    exit 1
fi
if [[ "$COMPILE_ONLY" == true && ( -n "$MANIFEST" || -n "$SEAL_DIR" ) ]]; then
    echo -e "${RED}Error: --compile-only is the gate's compile, and touches no seal; it does not combine with --manifest or --seal${NC}"
    exit 1
fi
if [[ ${#SEAL_CARDS[@]} -gt 0 && -z "$SEAL_DIR" && "$SEAL_CHECK" != true ]]; then
    echo -e "${RED}Error: --seal-card names a formatter to seal, and needs --seal${NC}"
    exit 1
fi
if [[ -n "$MANIFEST" || -n "$SEAL_DIR" ]]; then
    if ! . "$SCRIPT_DIR/lib_seal.sh"; then
        echo -e "${RED}Error: cannot source $SCRIPT_DIR/lib_seal.sh${NC}"
        exit 1
    fi
fi
if [[ -n "$MANIFEST_MD5" && -z "$MANIFEST" ]]; then
    echo -e "${RED}Error: --manifest-md5 pins a --manifest, and none is given${NC}"
    exit 1
fi
if [[ -n "$MANIFEST" ]]; then
    if [[ -z "$MANIFEST_MD5" ]]; then
        echo -e "${RED}Error: --manifest needs --manifest-md5 <hex>, the sheet's md5 of the manifest: an unpinned seal says nothing about what ran${NC}"
        exit 1
    fi
    # Absolute, so every launch reads the same file whatever directory it starts in.
    if [[ -f "$MANIFEST" ]]; then
        MANIFEST="$(cd "$(dirname "$MANIFEST")" && pwd)/$(basename "$MANIFEST")"
    fi
    if ! seal_bench_check "$MANIFEST" "$PROJECT_ROOT" "$MANIFEST_MD5"; then
        echo -e "${RED}REFUSING TO RUN -- the seal cannot be run here: ${SEAL_WHY}${NC}"
        exit 1
    fi
fi
if [[ -n "$SEAL_DIR" ]]; then
    mkdir -p "$SEAL_DIR" && SEAL_DIR="$(cd "$SEAL_DIR" && pwd)"
    if ! seal_open "$SEAL_DIR" "$PROJECT_ROOT"; then
        echo -e "${RED}REFUSING TO SEAL -- ${SEAL_WHY}${NC}"
        exit 1
    fi
    SEAL_FAILED=()
fi

# _rt <source> <build words> <run words...> -- one run_test.sh launch: the source built with the build words (run_test.sh's
# own --external, --stack-report and -D words), run with the run words (-t, --silence). With --manifest it is the
# download of the source's sealed binary for that -D set, pinned to the row's md5 and the manifest's; a source with no
# row is exit 64, and its reason is on stderr (the check before the card makes that unreachable in a sweep).
_rt() {
    local src="$1" words="$2" rel
    shift 2
    if [[ -z "$MANIFEST" ]]; then
        # shellcheck disable=SC2086  # the build words are flag words
        "$SCRIPT_DIR/run_test.sh" "$src" $words "$@"
        return $?
    fi
    # called directly, not in $(...): the refusal's reason is SEAL_WHY, which a subshell would keep to itself
    seal_src_rel_set "$PROJECT_ROOT" "$src" || { echo "run_regression: $src is refused: $SEAL_WHY" >&2; return 64; }
    rel="$SEAL_REL"
    if ! seal_find_words "$MANIFEST" "$rel" "$words"; then
        echo "run_regression: $MANIFEST has no usable row for $rel ($words) ($SEAL_WHY)" >&2
        return 64
    fi
    "$SCRIPT_DIR/run_test.sh" --download-only "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$MANIFEST_MD5" "$@"
}

# _refused_why <log> -- the reason run_test.sh gave for refusing a sealed download (exit 6), from the log it wrote.
_refused_why() {
    local why=""
    [[ -n "${1:-}" && -f "$1" ]] && why="$(grep -a -m1 'run_test.sh REFUSED:' "$1" 2>/dev/null | sed 's/^.*run_test\.sh REFUSED: *//')"
    echo "${why:-no REFUSED line was read}"
}

# _seal_one <source> <build words> -- with --seal, the source's build for those words into the seal; a failed build is
# recorded in SEAL_FAILED and printed.
_seal_one() {
    if ! seal_add "$SEAL_DIR" "$PROJECT_ROOT" "$SCRIPT_DIR/run_test.sh" "$1" - $2; then
        echo -e "  ${RED}NOT SEALED${NC}  ${SEAL_WHY}"
        SEAL_FAILED+=("$1${2:+ $2}")
    fi
}

# _sealed_has <source> <build words> -- with --manifest, true when the manifest holds that build's row and the binary on
# disk has the row's md5 (checked before the card is touched, so a launch is never refused part-way through a sweep).
_sealed_has() {
    local rel
    seal_src_rel_set "$PROJECT_ROOT" "$1" || return 1
    rel="$SEAL_REL"
    seal_find_words "$MANIFEST" "$rel" "$2" || return 1
    if [[ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
        SEAL_WHY="$SEAL_BIN does not have its row's md5 $SEAL_MD5"
        return 1
    fi
    return 0
}

# --- Card-as-scratch (reformat) machinery -------------------------------------
# DESTRUCTIVE. Regression runner only — see the header block. Nothing here is
# reachable from tools/run_test.sh; it is only used as the launcher below.

FORMAT_VEHICLE_BASE="SD_format_card"
FORMAT_VEHICLE="$PROJECT_ROOT/src/UTILS/${FORMAT_VEHICLE_BASE}.spin2"
# The formatter writes both FATs, whose size grows as the cluster size shrinks (a 64 GB card
# at 4 KB clusters carries eight times the FAT it carries at 32 KB), so --timeout-scale
# stretches it with the audit below.
REFORMAT_TIMEOUT=$(( 300 * TIMEOUT_SCALE ))

# Preflight / closing vehicles (both live in src/UTILS), both read-only: the identify and the
# audit (the incoming audit under --no-reformat, the audit after each suite, the closing audit).
IDENTIFY_VEHICLE_BASE="SD_card_identify"
IDENTIFY_TIMEOUT=60
AUDIT_VEHICLE_BASE="SD_FAT32_audit"
# The audit walks the whole FAT, whose size grows as the cluster size shrinks, so
# --timeout-scale stretches it with the suites.
AUDIT_TIMEOUT=$(( 300 * TIMEOUT_SCALE ))

# Suites that need a freshly-formatted card going IN. fatchain is here for
# FAT-LAYOUT DETERMINISM: its tests build and verify specific cluster-chain
# shapes, and starting from a just-formatted FAT is what makes a failure
# reproduce identically run-to-run. (Not a capacity gate — the suite fits on
# any supported card.)
REFORMAT_BEFORE=(
    "SD_RT_fatchain_tests"
)

# Suites that can leave the card unusable/altered on the way OUT.
#   fatchain — on an unfixed driver its writes damage the FAT/VBR (Bug A)
#   format   — leaves whatever label/geometry the format suite chose
#   fsck     — formats a 512 MB volume and plants damage on it, and a failing run can leave
#              either on the card
# Applied ONLY when the suite did not end ok: a green
# run of these suites leaves a healthy card — the closing audit proves it — so
# the redundant format is skipped.
REFORMAT_AFTER=(
    "SD_RT_fatchain_tests"
    "SD_RT_format_tests"
    "SD_RT_fsck_tests"
    "SD_RT_fsck_guards_tests"
    "SD_RT_fsck_windows_tests"
)

# Suites that write damaged or patched structures raw, outside any scratch region, and restore
# them from the card side: a hang or a timeout leaves the damage on the card. After one of them
# hangs or times out the card is reformatted before the next suite (see the header).
#   mount        — patches the MBR, the VBR, FSInfo and FAT1 raw, and moves the root directory
#   format       — formats the card, and writes raw sectors inside the partition
#   fsck         — plants damaged boot sectors, FATs and directories
#   fatchain     — writes sector images raw inside the volume
#   defrag       — writes FAT1, FAT2 and directory sectors raw, fills each compaction's free destination
#                  run with a poison pattern raw, and writes FAT[1] back after the last unmount
#   multihandle  — writes FAT[1] back in both FATs raw after the last unmount (restoreFat1())
#   session      — ends sessions with the worker stopped and no unmount, and writes FAT[1] back in
#                  both FATs raw after the last unmount (restoreFat1())
#   guard_limb   — zeroes a directory entry's cluster fields raw, writes the VBR and the floor sector
#                  before it back raw with their own bytes, puts back the boot sector, its backup and
#                  the gap and mirror sectors when a refusal failed, and writes FAT[1] of both FATs and
#                  FSInfo back after the last unmount
#   seek         — plants one FAT1 cell and one directory entry's size field raw and puts each back,
#                  plants FAT[1] clean in both FATs before each session and writes it back as found
#                  after the last unmount, and marks a leftover entry deleted raw
#   coherence    — rewrites a root entry's sector raw with the entry renamed, behind the file layer's
#                  back (in the two-block cases with the sector after it, or the sector before it,
#                  written back unchanged)
#   recovery     — writes FAT[1] back in both FATs raw after the last unmount (restoreFat1())
#   file_ops     — writes sector images raw inside the volume
#   directory    — fills directory clusters raw, patches a directory entry and FAT cells raw,
#                  and FAT[1] and FSInfo's next-free hint after the unmount
#   dirhandle    — writes sector images raw inside the volume
#   volume       — writes sector images raw inside the volume
#   test_hooks   — patches a directory entry and FAT cells raw, fills a directory cluster raw,
#                  and erases an erase block
#   file_write   — patches a directory entry and a FAT1 cell raw, plants a chain of about a million cells in
#                  both FATs at a free run it finds and zeroes it again, and FAT[1] after the unmount
#   multiblock   — plants the card's last four sectors raw (outside every partition, in free clusters or in
#                  the partition's slack past the last cluster) and puts them back
#   mount_interaction — moves the root directory off cluster 2 and puts it back: patches the boot sector
#                  and its backup, patches the FAT cells of the moved root and of cluster 2, and copies
#                  the root; writes FAT[1] and FSInfo back after the unmount
#   read_write   — plants a FAT1 cell and a directory entry raw, and FAT[1] clean in both FATs, and
#                  writes FAT[1] back after the last unmount
PLANTS_DAMAGE=(
    "SD_RT_mount_tests"
    "SD_RT_format_tests"
    "SD_RT_fsck_tests"
    "SD_RT_fsck_guards_tests"
    "SD_RT_fsck_windows_tests"
    "SD_RT_fatchain_tests"
    "SD_RT_defrag_tests"
    "SD_RT_multihandle_tests"
    "SD_RT_session_tests"
    "SD_RT_guard_limb_tests"
    "SD_RT_seek_tests"
    "SD_RT_coherence_tests"
    "SD_RT_recovery_tests"
    "SD_RT_file_ops_tests"
    "SD_RT_directory_tests"
    "SD_RT_dirhandle_tests"
    "SD_RT_volume_tests"
    "SD_RT_test_hooks_tests"
    "SD_RT_file_write_tests"
    "SD_RT_multiblock_tests"
    "SD_RT_mount_interaction_tests"
    "SD_RT_read_write_tests"
)

REFORMAT_COUNT=0
REFORMAT_TIME=0

_in_list() {   # _in_list <needle> <haystack...>
    local needle="$1"; shift
    local item
    for item in "$@"; do
        [[ "$item" == "$needle" ]] && return 0
    done
    return 1
}

# Reformat the card to a clean FAT32 baseline. Returns 20 when the card gate before it did not pass, and 1 for any other
# failure (a formatter refusal included); every caller then ends the sweep, and --reformat-only and the baseline pass the 20 on.
# Every reformat is preceded by its own identify and card gate (_card_gate: a whole identify, the CID permitted, and
# the card the sweep began with), and the formatter is its bench build for the card that gate named: -D
# FORMAT_EXPECT_CID and the card's serial number (FORMAT_CARD_DEFS). That build reads the CID again before its first
# write and refuses, writing nothing, with "FORMAT-REFUSED reason=<word>": unread when the CID is unread or reads as a
# stuck line; the card table's own word (isp_rt_cards refusalToken(): never-format-row, never-format-psn, near-miss,
# bad-crc, degenerate, bad-table) when the table's write gate refuses the CID; wrong-card when the CID carries another
# serial number. A FORMAT-REFUSED line in its log, whatever its word, ends the sweep. With no defines the plain
# formatter is never built: no reformat.
_reformat_card() {
    local why="$1"
    local start end elapsed exit_code log clean ok spc console refusal

    if ! _card_gate; then
        echo -e "  ${RED}REFORMAT REFUSED — $why: the card gate before it did not pass. Nothing was written.${NC}"
        return 20
    fi
    if [[ -z "$FORMAT_CARD_DEFS" ]]; then
        echo -e "  ${RED}REFORMAT REFUSED — $why: the card gate named no serial number, so the formatter's bench build has no card. Nothing was written.${NC}"
        return 1
    fi
    if [[ -n "$MANIFEST" ]] && ! _sealed_has "$FORMAT_VEHICLE" "$EXTERNAL_FLAG $FORMAT_SPC_FLAG $FORMAT_CARD_DEFS"; then
        echo -e "  ${RED}REFORMAT REFUSED — $why: $MANIFEST holds no formatter sealed for card ${CARD_GATE_PSN} (seal it with --seal-card ${CARD_GATE_PSN}). Nothing was written.${NC}"
        return 1
    fi
    printf "  ${CYAN}[reformat]${NC} %-36s " "$why"
    start=$(date +%s)
    console=$(mktemp "${TMPDIR:-/tmp}/reformat.XXXXXX") || { printf "${RED}FAILED${NC}\n  cannot create a scratch file\n"; return 1; }
    set +e
    _rt "$FORMAT_VEHICLE" "$EXTERNAL_FLAG $FORMAT_SPC_FLAG $FORMAT_CARD_DEFS" -t "$REFORMAT_TIMEOUT" > "$console" 2>&1
    exit_code=$?
    set -e
    end=$(date +%s)
    elapsed=$((end - start))
    REFORMAT_COUNT=$((REFORMAT_COUNT + 1))
    REFORMAT_TIME=$((REFORMAT_TIME + elapsed))

    # Confirm the card really was formatted — a clean exit is not proof. The log is the one run_test.sh names for this
    # run ("Log file:"), never the newest file of the directory, which can be an older run's.
    ok=false
    log=$(grep -a 'Log file: ' "$console" | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//')
    rm -f "$console"
    [[ -n "$log" && -f "$log" ]] || log=""
    refusal=""
    if [[ -n "$log" ]]; then
        refusal=$(sed -E 's/^\[[-0-9T:.]+\][[:space:]]?//; s/^\.?Cog[0-7][[:space:]]+//; s/^[[:space:]]+//' "$log" | tr -d '\r' \
                  | sed -n 's/^FORMAT-REFUSED reason=\([^[:space:]]*\).*/\1/p' | head -1) || true
    fi
    if [[ -n "$refusal" ]]; then
        printf "${RED}REFUSED${NC} [%3ds]\n" "$elapsed"
        echo ""
        echo -e "${RED}============================================================${NC}"
        echo -e "${RED}  FORMAT REFUSED (reason=$refusal) — $why${NC}"
        echo -e "${RED}============================================================${NC}"
        echo -e "  The formatter's bench build refused the card in the socket before its first write: nothing was written."
        echo -e "  ${CYAN}Log: $log${NC}"
        echo -e "  The sweep is ended."
        echo ""
        return 1
    fi
    if rv_vehicle_completed "$exit_code" && [[ -n "$log" ]]; then
        # pnut-term-ts timestamps can split lines mid-word: strip per-line
        # timestamps, then join so the marker is contiguous again.
        clean=$(sed -E 's/^\[[-0-9T:.]+\] //' "$log" | tr -d '\r\0' | tr -d '\n')
        # The vehicle's own success line is the marker. It lands intact because
        # SD_format_card drains the debug backlog before END_SESSION; without
        # that drain pnut-term-ts stopped logging mid-word and the line was
        # routinely truncated out. "FORMAT FAILED" is decisive regardless.
        if [[ "$clean" != *"FORMAT FAILED"* ]]; then
            if [[ "$clean" == *"FORMAT SUCCESSFUL"* ]]; then
                ok=true
            fi
        fi
    fi

    if [[ "$ok" == true ]]; then
        # The layout the vehicle reports it wrote. With --format-spc it must be the one asked
        # for: a vehicle built without the define would format the size-based default and the
        # arm would run on the wrong clusters without saying so.
        spc=$(_clean_log "$log" | sed -nE 's|.*Sectors/cluster: *([0-9]+).*|\1|p' | head -1) || true
        printf "${GREEN}OK${NC} [%3ds] sectors/cluster: %s\n" "$elapsed" "${spc:-NOT REPORTED}"
        if [[ -n "$FORMAT_SPC" && "$spc" != "$FORMAT_SPC" ]]; then
            echo ""
            echo -e "${RED}============================================================${NC}"
            echo -e "${RED}  CARD REFORMAT WROTE THE WRONG LAYOUT — $why${NC}"
            echo -e "${RED}============================================================${NC}"
            echo -e "  --format-spc asked for ${FORMAT_SPC} sectors per cluster; the format log reports '${spc:-nothing}'."
            echo -e "  ${CYAN}Log: $log${NC}"
            echo -e "  The run would not be the arm it claims to be. Regression aborted."
            echo ""
            return 1
        fi
        return 0
    fi

    printf "${RED}FAILED${NC} [%3ds]\n" "$elapsed"
    echo ""
    echo -e "${RED}============================================================${NC}"
    echo -e "${RED}  CARD REFORMAT FAILED — $why${NC}"
    echo -e "${RED}============================================================${NC}"
    echo -e "  run_test.sh exit code: $exit_code"
    if [[ $exit_code -eq 6 ]]; then
        echo -e "  ${RED}The seal refused the formatter before the download, so nothing was written: $(_refused_why "$log")${NC}"
    fi
    if [[ -n "$log" ]]; then
        echo -e "  ${CYAN}Log: $log${NC}"
    else
        echo -e "  ${YELLOW}No format log found in $LOG_DIR${NC}"
    fi
    echo -e "  The card is NOT in a known state. Regression aborted."
    echo ""
    return 1
}

# --- Log normalization ---------------------------------------------------------
# _clean_log and _latest_log come from lib_verdict.sh.

# --- Preflight / closing vehicles ----------------------------------------------
# Identify and the audit are read-only. Both are run through the unmodified run_test.sh (_rt).
#
# Each vehicle judges its OWN log (FORMAT SUCCESSFUL, the L-lines, the audit's
# summary), so a run counts as having happened on run_test.sh exit 0 or 5 -- see
# rv_vehicle_completed. 5 is what run_test.sh returns when a vehicle's log carries the words
# its prose scan matches, which is exactly what an audit that found damage prints; refusing it
# here would turn "the audit found 2 errors" into "the audit did not run".

# Identify the card in the socket. Echoes the vehicle's own L1/L2/L3 summary into
# the transcript so the run is self-labeling (capacity, geometry, SN, warnings).
# Returns non-zero if the card cannot be identified — no card, no run.
_identify_card() {
    local exit_code log line l1 result
    printf "  ${CYAN}[card]${NC}      %-36s " "identify"
    set +e
    _rt "$PROJECT_ROOT/src/UTILS/${IDENTIFY_VEHICLE_BASE}.spin2" "$EXTERNAL_FLAG" -t "$IDENTIFY_TIMEOUT" > /dev/null 2>&1
    exit_code=$?
    set -e

    log=$(_latest_log "$IDENTIFY_VEHICLE_BASE")
    # *** A vehicle that exits 0 has not necessarily identified the card. *** A card that fails to
    # initialize, or whose CID cannot be read, still ends the program normally; it then prints no L1
    # line and says answers=0 in its IDENTIFY-RESULT line. OK is printed only for a log that has both
    # an L1 line and answers=1.
    l1=""
    result=""
    if [[ -n "$log" ]]; then
        l1=$(_clean_log "$log" | grep -aoE "L1: .*" | sed -E 's/(\[SYSTEM\]|=== Headless).*$//' | head -1 || true)
        result=$(_clean_log "$log" | grep -aoE "IDENTIFY-RESULT: answers=[01] init_status=-?[0-9]+" | tail -1 || true)
    fi
    if ! rv_vehicle_completed "$exit_code" || [[ -z "$log" || -z "$l1" || "$result" != *"answers=1"* ]]; then
        printf "${RED}FAILED${NC}\n"
        echo ""
        echo -e "${RED}============================================================${NC}"
        echo -e "${RED}  CARD IDENTIFY FAILED — is a card seated in the socket?${NC}"
        echo -e "${RED}============================================================${NC}"
        echo -e "  run_test.sh exit code: $exit_code"
        if [[ $exit_code -eq 6 ]]; then
            echo -e "  ${RED}not the card: the seal refused the identify before the download: $(_refused_why "$log")${NC}"
        elif [[ -n "$log" && -z "$l1" ]]; then
            echo -e "  no L1 line in the log: the card did not answer (${result:-no IDENTIFY-RESULT line})"
        fi
        [[ -n "$log" ]] && echo -e "  ${CYAN}Log: $log${NC}"
        echo ""
        return 1
    fi

    printf "${GREEN}OK${NC}\n"
    # L1/L2/L3 are the vehicle's own identification summary lines — echo them
    # into the transcript verbatim so the cert report needs no hand-transcription.
    # Trailing [SYSTEM]/session lines carry no "Cog" prefix, so _clean_log cannot
    # split them off the last L-line — cut them here.
    _clean_log "$log" | grep -aoE "L[123]: .*" | sed -E 's/(\[SYSTEM\]|=== Headless).*$//' \
        | head -3 | sed 's/^/              /'
    return 0
}

# Run the read-only FAT32 audit. Sets AUDIT_PASS / AUDIT_FAIL / AUDIT_LOG, and AUDIT_OUTCOME:
# empty when the audit produced a summary, else what went wrong instead ("did not run",
# "incomplete", "unparseable"). The counts mean something only when AUDIT_OUTCOME is empty.
# Returns non-zero if the audit reported failures or did not complete.
_run_audit() {   # _run_audit <label>
    local why="$1"
    local exit_code clean summary start end elapsed
    AUDIT_PASS=0
    AUDIT_FAIL=0
    AUDIT_LOG=""
    AUDIT_OUTCOME=""
    AUDIT_ERRORS=""; AUDIT_REPAIRS=""; AUDIT_WARNINGS=""

    printf "  ${CYAN}[audit]${NC}     %-36s " "$why"
    start=$(date +%s)
    set +e
    _rt "$PROJECT_ROOT/src/UTILS/${AUDIT_VEHICLE_BASE}.spin2" "$EXTERNAL_FLAG" -t "$AUDIT_TIMEOUT" > /dev/null 2>&1
    exit_code=$?
    set -e
    end=$(date +%s)
    elapsed=$((end - start))

    AUDIT_LOG=$(_latest_log "$AUDIT_VEHICLE_BASE")
    if [[ $exit_code -eq 6 ]]; then
        printf "${RED}REFUSED BY THE SEAL${NC} [%3ds]\n" "$elapsed"
        AUDIT_OUTCOME="did not run: the seal refused the audit before the download (run_test.sh exit 6): $(_refused_why "$AUDIT_LOG")"
        echo "              ${AUDIT_OUTCOME#did not run: }"
        return 1
    fi
    if ! rv_vehicle_completed "$exit_code" || [[ -z "$AUDIT_LOG" ]]; then
        printf "${RED}DID NOT RUN${NC} [%3ds]\n" "$elapsed"
        AUDIT_OUTCOME="did not run (run_test.sh exit $exit_code)"
        return 1
    fi

    clean=$(_clean_log "$AUDIT_LOG")
    # The v1.6.0 audit runs the shared four-pass engine, which emits
    # "FSCK COMPLETE"; the pre-consolidation shallow audit emitted
    # "AUDIT COMPLETE". Either completion line is accepted as a finished audit, but only the
    # deep engine's summary carries the errors, repairs and warnings fields judged below: a
    # shallow audit's log is read as UNPARSEABLE, never as a clean card.
    if ! echo "$clean" | grep -qaE "AUDIT COMPLETE|FSCK COMPLETE"; then
        printf "${RED}INCOMPLETE${NC} [%3ds]\n" "$elapsed"
        AUDIT_OUTCOME="incomplete"
        return 1
    fi

    # Two output vintages are read (the shallow one reaches the UNPARSEABLE check below, since
    # it has no errors, repairs or warnings fields). Deep engine (v1.6.0):
    #   Errors: 0  Repairs: 0
    #   Structural checks: 23 pass, 0 fail
    # Shallow audit (pre-v1.6.0):
    #   Tests: 39  Pass: 39
    #   Fail: 0
    AUDIT_PASS=""; AUDIT_FAIL=""; AUDIT_ERRORS=""; AUDIT_REPAIRS=""; AUDIT_WARNINGS=""
    summary=$(echo "$clean" | grep -aE "Structural checks: *[0-9]+ pass" | tail -1)
    if [[ -n "$summary" ]]; then
        AUDIT_PASS=$(_ungroup "$(echo "$summary" | sed -E 's/.*checks: *([0-9_]+) pass.*/\1/')")
        AUDIT_FAIL=$(_ungroup "$(echo "$summary" | sed -E 's/.*, *([0-9_]+) fail.*/\1/')")
        summary=$(echo "$clean" | grep -aE "Errors: *[0-9]+" | tail -1)
        [[ -n "$summary" ]] && AUDIT_ERRORS=$(_ungroup "$(echo "$summary" | sed -E 's/.*Errors: *([0-9_]+).*/\1/')")
        # Lost/orphaned clusters (Bug-A damage) are counted as REPAIRS, not
        # errors -- a read-only audit reports "Repairs needed: N". Gating only
        # on Errors would pass a damaged card, so the repair count gates too.
        summary=$(echo "$clean" | grep -aE "Repairs( needed)?: *[0-9]+" | tail -1)
        [[ -n "$summary" ]] && AUDIT_REPAIRS=$(_ungroup "$(echo "$summary" | sed -E 's/.*Repairs( needed)?: *([0-9_]+).*/\2/')")
        # Warnings gate too: a regression run leaves a card with nothing to warn about.
        summary=$(echo "$clean" | grep -aE "Warnings: *[0-9]+" | tail -1)
        [[ -n "$summary" ]] && AUDIT_WARNINGS=$(_ungroup "$(echo "$summary" | sed -E 's/.*Warnings: *([0-9_]+).*/\1/')")
    else
        summary=$(echo "$clean" | grep -a "Tests:.*Pass:" | tail -1)
        [[ -n "$summary" ]] && AUDIT_PASS=$(_ungroup "$(echo "$summary" | sed -E 's/.*Pass: *([0-9_]+).*/\1/')")
        summary=$(echo "$clean" | grep -a "Fail:" | tail -1)
        [[ -n "$summary" ]] && AUDIT_FAIL=$(_ungroup "$(echo "$summary" | sed -E 's/.*Fail: *([0-9_]+).*/\1/')")
    fi

    # An unparseable summary is NOT a clean card. Never default these to 0 --
    # a silent zero would let a damaged card pass the closing-audit gate.
    if ! [[ "$AUDIT_PASS" =~ ^[0-9]+$ && "$AUDIT_FAIL" =~ ^[0-9]+$ ]]; then
        printf "${RED}UNPARSEABLE${NC} [%3ds]\n" "$elapsed"
        AUDIT_PASS=0; AUDIT_FAIL=0
        AUDIT_OUTCOME="unparseable"
        return 1
    fi
    # The three pass fields are judged the same way: a field missing from the summary is not a zero.
    if ! [[ "$AUDIT_ERRORS" =~ ^[0-9]+$ && "$AUDIT_REPAIRS" =~ ^[0-9]+$ && "$AUDIT_WARNINGS" =~ ^[0-9]+$ ]]; then
        printf "${RED}UNPARSEABLE${NC} [%3ds]\n" "$elapsed"
        AUDIT_ERRORS=0; AUDIT_REPAIRS=0; AUDIT_WARNINGS=0
        AUDIT_OUTCOME="unparseable"
        return 1
    fi

    # The "structural checks" count is the audit's boot-sector header checks only. The FAT,
    # chain, directory and FSInfo passes report through the errors, repairs and warnings.
    if [[ $AUDIT_FAIL -gt 0 || $AUDIT_ERRORS -gt 0 || $AUDIT_REPAIRS -gt 0 || $AUDIT_WARNINGS -gt 0 ]]; then
        printf "${RED}header checks %d pass, %d FAIL; %d errors, %d repairs needed, %d warnings${NC} [%3ds]\n" \
            "$AUDIT_PASS" "$AUDIT_FAIL" "$AUDIT_ERRORS" "$AUDIT_REPAIRS" "$AUDIT_WARNINGS" "$elapsed"
        return 1
    fi
    printf "${GREEN}OK${NC} (header checks %d pass; 0 errors, 0 repairs needed, 0 warnings) [%3ds]\n" "$AUDIT_PASS" "$elapsed"
    return 0
}

# --- Card gate -------------------------------------------------------------------
# Before anything of a hardware run writes (a reformat, a suite, a repair), the card in the
# socket is identified by its raw CID and judged by card_gate.py with neverFormat()'s rule
# (isp_rt_cards.spin2): a never-format card, a near miss of one, a CID that was not read or
# fails its CRC-7 all refuse the whole run. The in-suite check needs readCIDRaw(), which only an
# SD_INCLUDE_REGISTERS build has; this one holds in every build, flag builds included.
# The vehicle is SD_card_identify (read-only), the program the preflight runs: it prints the raw CID as a
# REG-CID line straight after the read, and prints none when the read failed. Its log is found
# from run_test.sh's own "Log file:" line, so a run that produced none can never be judged from an
# older log. Only run_test.sh exit 0 is an answer (a timed-out or failed identify is never judged as
# one), and the transcript must be a whole identify (card_gate.py --step1: answers=1, 'instrument ok',
# STOP status 0 with crc_on_after_stop=0, mid_match=1, and every read of the card succeeded: a CID-READ line or
# an ID-READ status that is not 0 is READ-FAILED, card_gate.py's exit 3, and refuses like any exit but 0). Every gate after the sweep's first must name the
# card that first one named (card_gate.py --same-as, which fails closed): a card swapped mid-sweep ends it.
# A gate that passes sets FORMAT_CARD_DEFS, the formatter's bench defines for the card it named (CID bytes
# 9-12 of its REG-CID line, as eight FORMAT_PSN_<pos>_<hex digit>); one that refuses clears them.
CARD_GATE_VEHICLE="src/UTILS/SD_card_identify.spin2"
CARD_GATE_TIMEOUT=120
CARD_GATE_FIRST_LOG=""      # the sweep's first passing gate transcript
CARD_GATE_PSN=""            # the serial number the last passing gate read from the CID
FORMAT_CARD_DEFS=""         # only _reformat_card passes these, to SD_format_card alone: never to a suite
_gate_log_psn() {   # _gate_log_psn <identify log>: CID bytes 9-12 of its REG-CID line, as 8 upper-case hex digits
    grep -aoE 'REG-CID:( \$[0-9A-Fa-f]{2}){16}' "$1" | head -1 | awk '{ print $11 $12 $13 $14 }' | tr -d '$' | tr 'a-f' 'A-F'
}
_format_card_defs() {   # _format_card_defs <8 hex digits>: -D FORMAT_EXPECT_CID and the eight digit symbols
    local i=0 out="-D FORMAT_EXPECT_CID"
    [[ "$1" =~ ^[0-9A-F]{8}$ ]] || return 0
    while [[ $i -lt 8 ]]; do
        out="$out -D FORMAT_PSN_${i}_${1:$i:1}"
        i=$((i + 1))
    done
    echo "$out"
}
_card_gate() {
    local console log verdict rc exit_code same psn
    printf "  ${CYAN}[gate]${NC}      %-36s " "card identity (CID)"
    FORMAT_CARD_DEFS=""
    console=$(mktemp "${TMPDIR:-/tmp}/card_gate.XXXXXX") || { printf "${RED}REFUSED${NC}\n  cannot create a scratch file\n"; return 1; }
    set +e
    _rt "$PROJECT_ROOT/$CARD_GATE_VEHICLE" "$EXTERNAL_FLAG" -t "$CARD_GATE_TIMEOUT" > "$console" 2>&1
    exit_code=$?
    set -e
    log=$(grep -a 'Log file: ' "$console" | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//')
    rm -f "$console"
    set +e
    if [[ $exit_code -eq 6 ]]; then
        verdict="card gate: CANNOT JUDGE (not the card: the seal refused the identity program before the download, run_test.sh exit 6: $(_refused_why "$log"))"
        rc=2
    elif [[ -z "$log" || ! -f "$log" ]]; then
        verdict="card gate: CANNOT JUDGE (the identity program left no log)"
        rc=2
    elif [[ $exit_code -ne 0 ]]; then
        verdict="card gate: CANNOT JUDGE (the identity program ended with run_test.sh exit $exit_code: only exit 0 is an answer)"
        rc=2
    else
        verdict=$(python3 -I "$SCRIPT_DIR/card_gate.py" "$log" --step1)
        rc=$?
        if [[ $rc -eq 0 && -n "$CARD_GATE_FIRST_LOG" ]]; then
            same=$(python3 -I "$SCRIPT_DIR/card_gate.py" "$log" --same-as "$CARD_GATE_FIRST_LOG" --require-cid)
            if [[ $? -ne 0 ]]; then
                verdict="$same: the card in the socket is not the one this sweep began with"
                rc=1
            fi
        fi
        if [[ $rc -eq 0 ]]; then
            psn=$(_gate_log_psn "$log")
            if [[ ! "$psn" =~ ^[0-9A-F]{8}$ ]]; then
                verdict="card gate: CANNOT JUDGE (no serial number could be read from the REG-CID line)"
                rc=2
            fi
        fi
    fi
    set -e
    if [[ $rc -eq 0 ]]; then
        [[ -n "$CARD_GATE_FIRST_LOG" ]] || CARD_GATE_FIRST_LOG="$log"
        CARD_GATE_PSN="$psn"
        FORMAT_CARD_DEFS=$(_format_card_defs "$psn")
        printf "${GREEN}OK${NC}\n"
        echo "              ${verdict#card gate: }"
        return 0
    fi
    printf "${RED}REFUSED${NC}\n"
    echo ""
    echo -e "${RED}============================================================${NC}"
    echo -e "${RED}  CARD GATE: this run will not touch the card${NC}"
    echo -e "${RED}============================================================${NC}"
    echo "  $verdict"
    [[ -n "$log" ]] && echo -e "  ${CYAN}Log: $log${NC}"
    echo "  The card gate did not pass: the card was refused, or the card could not be identified."
    echo "  Nothing was written. Only a card whose CID was read, checks out and is no never-format"
    echo "  card (or near miss of one) may be swept."
    echo ""
    return 1
}

# --- Restore replay ----------------------------------------------------------------
# A suite that overwrites a sector it must give back prints the sector's bytes first
# (RESTORE lba=<n> off=<0..448> bytes=<hex>, 8 lines) and RESTORED lba=<n> once nothing is owed for
# it: the sector was written back and read back, was never written, or its record is withdrawn
# (restore_replay.py's docstring gives the three). A suite that ends by timeout, a silence stop or a kill never prints the second, and
# nothing on the card side knows what the sector held. restore_replay.py reads the suite's log
# (for each lba the last event decides; a complete set with no later RESTORED is owed), the sectors
# are written back through diagnostic-tests/SD_sector_restore.spin2, and the vehicle reads each one
# back and compares. The suite names its card once (RESTORE-CARD cid=<hex>) before its first RESTORE
# line; the plan carries that CID, and the vehicle writes nothing to a card whose CID is not it.
# The card is identified afresh first (_card_gate): a never-format card, or a card that is not the one
# the sweep began with, refuses, loudly, and ends the sweep; a pass refreshes the formatter's defines
# for the card it named. A sector that cannot be given back (an incomplete set, a failed write
# or a read-back that differs) fails the sweep, whatever else passed.
RESTORE_VEHICLE="diagnostic-tests/SD_sector_restore.spin2"
RESTORE_PLAN="$PROJECT_ROOT/diagnostic-tests/restore/SD_sector_restore_plan.spin2"
RESTORE_TIMEOUT=180
declare -a RESTORE_FAILURES=()      # "<suite>: <what was not given back>" for the sweep verdict
declare -a RESTORE_DONE=()          # "<suite>: lba <n>, ..." for every sector written back and read back equal
_replay_restores() {   # _replay_restores <suite log> <suite>
    local log="$1" suite="$2" listing rc lbas console vlog vrc vout prc pout
    [[ -n "$log" && -f "$log" ]] || return 0
    # What is owed is read first, with no plan written: the plan is a tracked file in the seal scope, so it is written
    # only after the replay's card gate (a sealed download, which a modified scope file refuses) and the compiler check,
    # straight before the vehicle that includes it, and emptied as soon as the vehicle has run.
    set +e
    listing=$(python3 -I "$SCRIPT_DIR/restore_replay.py" owed "$log")
    rc=$?
    set -e
    if [[ $rc -eq 0 ]]; then
        return 0
    fi
    echo ""
    echo -e "${YELLOW}============================================================${NC}"
    echo -e "${YELLOW}  RESTORE REPLAY — $suite ended before it gave sectors back${NC}"
    echo -e "${YELLOW}============================================================${NC}"
    echo "$listing" | sed 's/^/  /'
    echo -e "  ${CYAN}Log: $log${NC}"
    if [[ $rc -ne 10 && $rc -ne 11 ]]; then          # 2 unreadable; 12, 13, 14 the sectors cannot be tied to one card
        echo -e "  ${RED}The replay could not be planned (see above): nothing was written back.${NC}"
        RESTORE_FAILURES+=("$suite: replay could not be planned")
        return 1
    fi
    if echo "$listing" | grep -q '^INCOMPLETE'; then
        RESTORE_FAILURES+=("$suite: $(echo "$listing" | grep -c '^INCOMPLETE') sector(s) with an incomplete RESTORE set, not written back")
        echo -e "  ${RED}INCOMPLETE sets cannot be written back and are never guessed at: the card holds what the suite left there.${NC}"
    fi
    if [[ $rc -eq 11 ]]; then
        return 1
    fi

    if ! _card_gate; then
        echo -e "${RED}RESTORE REFUSED: the card in the socket is not one this run may write. Sectors owed by $suite were NOT written back.${NC}"
        echo -e "${RED}The sweep is ended.${NC}"
        # The per-suite summary is never reached from here, so name what had already failed.
        [[ ${#FAILED_SUITES[@]} -gt 0 ]] && echo -e "${RED}Suites that had failed before this: ${FAILED_SUITES[*]}${NC}"
        [[ ${#INFRA_SUITES[@]} -gt 0 ]] && echo -e "${RED}Suites with an infrastructure failure before this: ${INFRA_SUITES[*]}${NC}"
        exit 20
    fi

    lbas=$(echo "$listing" | sed -n 's/^OWED lba=\([0-9]*\).*/\1/p' | tr '\n' ',' | sed 's/,$//')
    # Under --manifest the vehicle is the one program built on the bench, so the compiler that builds it must be the one
    # that built the seal (SEALED BINARIES in the header).
    if [[ -n "$MANIFEST" ]]; then
        bench_pnut="$(pnut-ts --version 2>&1 | grep -m1 -oE 'v[0-9]+\.[0-9]+\.[0-9]+' || true)"
        if [[ "$bench_pnut" != "$SEAL_PNUT" ]]; then
            echo -e "  ${RED}RESTORE REFUSED: the bench's pnut-ts is ${bench_pnut:-unreadable}, and the seal was built by $SEAL_PNUT: the write-back vehicle is not built. Sectors owed by $suite were NOT written back.${NC}"
            RESTORE_FAILURES+=("$suite: lba ${lbas} not restored (the bench compiler ${bench_pnut:-unreadable} is not the seal's $SEAL_PNUT)")
            return 1
        fi
    fi
    # The plan, from the same log: it must say what the listing said (exit 10, sectors owed from one card).
    set +e
    pout=$(python3 -I "$SCRIPT_DIR/restore_replay.py" owed "$log" --plan "$RESTORE_PLAN")
    prc=$?
    set -e
    if [[ $prc -ne 10 ]]; then
        python3 -I "$SCRIPT_DIR/restore_replay.py" empty "$RESTORE_PLAN"
        echo "$pout" | sed 's/^/  /'
        echo -e "  ${RED}RESTORE REFUSED: the plan could not be written (restore_replay.py owed --plan exit $prc). Sectors owed by $suite were NOT written back.${NC}"
        RESTORE_FAILURES+=("$suite: lba ${lbas} not restored (the plan could not be written)")
        return 1
    fi
    console=$(mktemp "${TMPDIR:-/tmp}/restore_replay.XXXXXX")
    printf "  ${CYAN}[restore]${NC}   %-36s " "writing back lba ${lbas}"
    set +e
    # Built here, from the plan just written, under --manifest too: the sectors it writes back are this suite's log's
    # (SEALED BINARIES in the header). The cache is off (USE_CACHE=0, and CACHE_VERIFY=0 so no version rule turns a
    # cache-verify build on), so no cache entry can reach it.
    USE_CACHE=0 CACHE_VERIFY=0 "$SCRIPT_DIR/run_test.sh" "$PROJECT_ROOT/$RESTORE_VEHICLE" -t "$RESTORE_TIMEOUT" $EXTERNAL_FLAG > "$console" 2>&1
    vrc=$?
    set -e
    vlog=$(grep -a 'Log file: ' "$console" | tail -1 | tr -d '\033' | sed 's/^.*Log file: //; s/\[[0-9;]*m$//')
    rm -f "$console"
    python3 -I "$SCRIPT_DIR/restore_replay.py" empty "$RESTORE_PLAN"          # the tree keeps the empty plan
    if [[ -z "$vlog" || ! -f "$vlog" ]]; then
        printf "${RED}FAILED${NC}\n"
        echo -e "  ${RED}The write-back vehicle left no log (run_test.sh exit $vrc): the sectors are NOT restored.${NC}"
        RESTORE_FAILURES+=("$suite: lba ${lbas} not restored (vehicle left no log)")
        return 1
    fi
    set +e
    vout=$(python3 -I "$SCRIPT_DIR/restore_replay.py" verify "$vlog" --lbas "$lbas")
    rc=$?
    set -e
    if [[ $rc -ne 0 || $vrc -ne 0 ]]; then
        printf "${RED}FAILED${NC}\n"
        echo "$vout" | sed 's/^/  /'
        if [[ $vrc -ne 0 ]]; then
            echo -e "  ${RED}run_test.sh exit $vrc for the write-back vehicle${NC}"
        fi
        echo -e "  ${RED}Sectors NOT restored and verified. Vehicle log: $vlog${NC}"
        RESTORE_FAILURES+=("$suite: lba ${lbas} not restored and verified; $vlog")
        return 1
    fi
    printf "${GREEN}OK${NC}\n"
    echo -e "  ${GREEN}Restored and read back equal: $suite, lba ${lbas}${NC}  (vehicle log $vlog)"
    RESTORE_DONE+=("$suite: lba ${lbas}")
    return 0
}

# _seal_vehicles -- with --seal: the identify (the card gate's and the preflight's), the audit when the run audits, and
# the formatter's bench build for each --seal-card card when the run formats, each with the run's own vehicle words.
_seal_vehicles() {
    local psn
    echo "  vehicles:"
    _seal_one "$PROJECT_ROOT/$CARD_GATE_VEHICLE" "$EXTERNAL_FLAG"
    if [[ "$REFORMAT_ONLY" != true ]] && [[ "$PREFLIGHT" == true || "$AUDIT_EACH" == true ]]; then
        _seal_one "$PROJECT_ROOT/src/UTILS/${AUDIT_VEHICLE_BASE}.spin2" "$EXTERNAL_FLAG"
    fi
    if _run_formats; then
        if [[ ${#SEAL_CARDS[@]} -eq 0 ]]; then
            echo -e "  ${RED}NOT SEALED${NC}  the formatter: the run formats the card, and no --seal-card names one"
            SEAL_FAILED+=("$FORMAT_VEHICLE (no --seal-card)")
        fi
        for psn in ${SEAL_CARDS[@]+"${SEAL_CARDS[@]}"}; do
            _seal_one "$FORMAT_VEHICLE" "$EXTERNAL_FLAG $FORMAT_SPC_FLAG $(_format_card_defs "$psn")"
        done
    fi
}

# _seal_end -- with --seal: the closing line, and the exit.
_seal_end() {
    echo ""
    if [[ ${#SEAL_FAILED[@]} -gt 0 ]]; then
        echo -e "${RED}--seal: ${#SEAL_FAILED[@]} build(s) not sealed:${NC}"
        for _f in "${SEAL_FAILED[@]}"; do echo "  - $_f"; done
        exit 1
    fi
    if ! seal_close "$SEAL_DIR" "$PROJECT_ROOT"; then
        echo -e "${RED}--seal: REFUSED at the close -- $SEAL_WHY${NC}"
        exit 1
    fi
    echo -e "${GREEN}--seal: every binary this invocation downloads is in $SEAL_DIR/manifest.tsv; nothing touched the hardware${NC}"
    exit 0
}

if [[ "$REFORMAT_ONLY" == true ]]; then
    if [[ "$COMPILE_ONLY" == true ]]; then
        echo -e "${RED}Error: --reformat-only and --compile-only are mutually exclusive${NC}"
        exit 1
    fi
    if [[ "$SEAL_CHECK" == true ]]; then
        _seal_check_end
    fi
    if [[ -n "$SEAL_DIR" ]]; then
        echo ""
        echo -e "${BOLD}  Sealing the reformat's binaries into $SEAL_DIR${NC}"
        _seal_vehicles
        _seal_end
    fi
    # The gate's identify must be sealed before the card is touched; the formatter's row is found for the card it names.
    if [[ -n "$MANIFEST" ]] && ! _sealed_has "$PROJECT_ROOT/$CARD_GATE_VEHICLE" "$EXTERNAL_FLAG"; then
        echo -e "${RED}REFUSING TO RUN -- $MANIFEST has no sealed identify for the card gate ($SEAL_WHY); the card was not touched${NC}"
        exit 1
    fi
    mkdir -p "$LOG_DIR"
    # _reformat_card runs the card gate itself, before the formatter
    echo ""
    echo -e "${BOLD}  Reformatting SD card (erases all data)${NC}"
    if [[ -n "$FORMAT_SPC" ]]; then
        echo "  Format:      ${FORMAT_SPC} sectors per cluster (-D FORMAT_SPC_${FORMAT_SPC}) -- not the default layout"
    fi
    echo ""
    reformat_rc=0
    _reformat_card "on request" || reformat_rc=$?
    if [[ $reformat_rc -eq 0 ]]; then
        echo ""
        echo -e "  ${GREEN}Card reformatted — clean FAT32 baseline restored.${NC}"
        echo ""
        exit 0
    fi
    [[ $reformat_rc -eq 20 ]] && exit 20
    exit 1
fi

# --- Define test suites in dependency order ---
# Format: "filename:timeout_secs"
# Ordered foundational-first so failures in lower layers are caught early.

# Tier 0, in certification order (charter §7.4): the driver's lifecycle, then raw sector and
# multi-block I/O, card CRC, card registers and SPI speed. None of these mounts a volume.
SUITES=(
    "SD_RT_lifecycle_tests.spin2:120"
    "SD_RT_raw_sector_tests.spin2:120"
    "SD_RT_multiblock_tests.spin2:90"
    "SD_RT_crc_validation_tests.spin2:120"
    "SD_RT_register_tests.spin2:120"
    # The card-identify suite reads the card's registers and two sectors and writes nothing; its
    # first five tests need no card. About 20 s; 120 s is six times that, to cover a card's slow init.
    "SD_RT_identify_tests.spin2:120"
    "SD_RT_speed_tests.spin2:120"
)

# Tier 1, first silo: mount and volume (format joins it under --include-format)
SUITES+=(
    # 600 s, the bench's cap on one call: 124 s measured on the 8 GB card before the tier reshape,
    # plus seven added whole-volume passes of about 14 s each (two raw free counts, then three in
    # the maintained-count test and two in the re-seed test), plus about 8 s for the forced-ceiling
    # mount and its 400 kHz reads: about 230 s expected, 2.6 times that
    "SD_RT_mount_tests.spin2:600"
    # The smoke suite: what every build must do (mount, a three-sector file written and read back,
    # a remount, a delete, stop), built with no flag of its own. In the default sweep it is the core
    # driver; --flags builds it once per feature-flag set. About 4 s on silicon (three sectors
    # written and read twice, one remount), estimated and not yet measured; 120 s is the roster's
    # smallest budget.
    "SD_RT_smoke_tests.spin2:120"
)

# Tier 0, the test hooks the file and directory silos use as fixtures. They act on a mounted
# volume, so the roster puts them after the mount silo and before every suite that uses a hook
# (so a broken hook is found here first; no suite needs this one to have run). 600 s, the
# bench's cap on one call: the oracle's self-check, a raw fill and wipe of one directory cluster,
# free-cluster scans from cluster 2, and two erases with a read of every sector of the erase block
# (240 s budgeted before), plus the clock, idle-worker, busy-hold, pre-mount and stager groups,
# the residue controls and a raw FAT1 count before the scan: about 286 s typical and 344 s worst
# case (an unsettled clock, a two-pass FAT scan, and every hook control at its stall expiry).
# The setup also counts the FAT once, so the starting free count is a known one: 10 to 14 s on a
# 64 GB card and about 27 s on the 8 GB card at 8 sectors per cluster. With it, about 300 s
# typical and 371 s worst case, estimated, not yet measured; 600 s is 2.0 times the typical and
# 1.6 times the worst
SUITES+=(
    "SD_RT_test_hooks_tests.spin2:600"
)

# Layer 4: Error handling and recovery
SUITES+=(
    "SD_RT_error_handling_tests.spin2:120"
    # Whole-FAT scans (freeSpaceExact() and the free-count tests), a full two-FAT compare
    # (12.5 s measured) and ~25 remounts. On the 8 GB at 8 sectors per cluster (1.9M clusters)
    # the suite reached its next-to-last test at 176 s, 164 s of it in the six tests that scan
    # the FAT, and the wedge tests now add ~4 s of programming time: about 200 s, and 600 s is
    # 3x that
    "SD_RT_error_injection_tests.spin2:600"
    # The tier-2 recovery suite, estimated. The last survey run measured 8 s on the 8 GB, before it
    # took a whole-FAT freeSpaceExact() in the disk-full test (about 10 to 14 s on a 64 GB card) and
    # the raw FAT compares over at most DF_CAP_MAX clusters (at most 3,072 raw reads, about 4 s).
    # Two remounts and one exhaustive read failure: about 30 s; 120 s is four times that.
    "SD_RT_recovery_tests.spin2:120"
    # The tier-2 mount-interaction suite, estimated. The last survey run measured 55 s on the 8 GB
    # with ten tests; four have since left it (the SPI-ceiling probe, the FSInfo cases). About ten
    # mounts, six unmounts and a few raw-mode inits at up to 1.5 s each: 25 s. Four whole-FAT reads (freeSpaceExact() around
    # the double mount, a raw count of the free cells before the root move, and freeSpaceExact()
    # after the move and after the restore, each about 15 s on a 64 GB card): 60 s. The root move
    # copies a cluster and restores it: 5 s. The raw checks of the handle and directory tests: 5 s.
    # About 95 s; 240 s is about 2.5 times that.
    "SD_RT_mount_interaction_tests.spin2:240"
    # Fault injection against the three chain-safety guards, each provoked through its
    # real code path with a paired disarmed control. Layer 4 because a guard that does
    # not fire is an error-contract failure, and every suite below would then be running
    # against chain handling that is not actually protected.
    # Budget: the last survey run measured 39 s on the 8 GB. Guard 3's cap walk makes one hop
    # per cluster of the volume (about 1.9 M on the 8 GB, near 10 us a hop: about 19 s; the suite
    # prints the measured time), and six whole-FAT reads (freeSpaceExact() and a raw count of the
    # free cells at the start, freeSpaceExact() before each of guards 1fs, 2 and 3, and a raw count
    # at the end) take about 60 s on a 64 GB card. The measured 39 s already held two of those reads
    # and the rest of the suite, so about 39 + 19 + 40 = 100 s; 240 s is 2.4 times that. A volume
    # of much smaller clusters (4 KB on 64 GB, about 16 M clusters) would need about 160 s for the
    # walk alone and does not fit: the bench cards are formatted at the formatter's default.
    "SD_RT_guard_limb_tests.spin2:240"
)

# Layer 5: Basic file I/O
SUITES+=(
    # The delete, rename and move silo, estimated, not yet measured. 600 s, the bench's cap on one
    # call. Each test takes one or two CRC snapshots (a sync(), FSInfo, the FATs' first and
    # last sectors and up to four directories' sectors, taken and read again: at 64 sectors per
    # cluster about 530 raw reads) and a directory or two made and removed, about 45,000 sector
    # transfers in all, 60 to 120 s; about twice that at 128 sectors per cluster. Besides that the
    # suite counts the free cells of FAT1 raw (one read per FAT sector and a short loop per cell,
    # isp_rt_filemap countFree()) twice, once before its fixtures and once after the clean-up, and
    # a third time when the run finds its own FSInfo plant left by an aborted run: two or three
    # passes. On a 64 GB card at 32 KB clusters (64 sectors per cluster, the layout the project's
    # formatter gives that card, src/UTILS/isp_format_utility.spin2, and the baseline the runner
    # reformats to before a sweep) the suite is estimated at about 177 to 200 s, so 600 s is three
    # times that worst case. The worst case of all is a 64 GB card formatted elsewhere at 4 KB
    # clusters: each pass reads 131,072 FAT sectors at about 1 ms, so two or three passes with the
    # rest of the suite come to about 380 to 578 s, which 600 s still covers.
    "SD_RT_file_ops_tests.spin2:600"
    # The file-write silo. The roster is ordered foundational-first, and no suite needs what
    # another left on the card, so a run set or a --from resume can start at any suite. Its 700 s
    # is estimated and not yet measured. At 64 sectors per cluster: each test that plants takes a
    # snapshot of 300 to 900 raw sector reads and reads it again; with the oracle's self-check
    # that is under about 100 s. The three MAX_FILE_SIZE tests each plant a legal chain of 2^32 / cluster bytes
    # clusters (131,072 at 64 sectors per cluster, 1,048,576 at 8, 8.4 million at 1) in both
    # FATs, 8 FAT sectors a transfer, and open the file, which walks
    # the whole chain: at an estimated 13 us a link (the 9.6 us per link the guard-limb suite
    # measured for freeClusterChain()'s heavier loop, and a FAT sector read for each 128 links),
    # 1.7 s an open at 64 sectors per cluster, 14 s at 8. Each case also runs predictAlloc()'s
    # second prediction, which runs findFreeCluster() across the whole planted run: one cell read
    # each, plus one FAT sector read per 128 cells, at the same estimated 13 us a cell, so 1.7 s a
    # case at 64 sectors per cluster and 14 s at 8, once per case, three cases. The chain is
    # checked free (1 MB read at 64 sectors per cluster, 8 MB at 8), planted and put back (2 MB
    # written at 64, 16 MB at 8) at an estimated 1 to 3 MB/s, with Spin2 loops over its cells
    # (about 3 us a cell): 4 to 6 s on the 64 GB card, 20 to 40 s on the 8 GB card. Before the plant the
    # suite scans both FATs for a free run long enough for the chain (capFindRun()), and after the put-back
    # it reads the run's cells again (with the gate's re-read, three passes over about a million cells): about
    # 25 to 35 s at 8 sectors per cluster and 3 to 5 s at 64. So about 125 s on the 64 GB card at 64 sectors
    # per cluster, and 225 to 265 s on the 8 GB card at 8. 700 s is about 2.6 times the top of the 8 GB
    # estimate. At 1 sector per cluster (--format-spc 1) each open and each scan is about 109 s and the added
    # passes about 200 to 280 s, so the whole run is estimated at 1,130 to 1,310 s: past the suite observer's
    # own 900 s limit, so that arm runs with --timeout-scale 2, which makes this ceiling 1,400 s. The suite
    # prints each cap open's elapsed time ("CAP case").
    "SD_RT_file_write_tests.spin2:700"
    # The idle-worker suite, estimated, not yet measured. At 320 MHz: a settle of 15.4 s, the wake rate and the idle-flush
    # wake 13 s, 20 latency rounds 26 s, the lost wake-up 3 s, the COGATN wake 3 s, and the card-deadline test (3 tries of
    # two waits of up to one wrap, 80.5 s, plus the restart's settle 18.4 s) 99 s: 160 s; three times is 480 s. It follows
    # file_write, whose calls it uses as fixtures.
    "SD_RT_idle_worker_tests.spin2:480"
    # The file-read silo, estimated, not yet measured. The setup counts the whole FAT once, to settle
    # the volume's free count: about 10 to 14 s on a 64 GB card, about 27 s on the 8 GB card at 8
    # sectors per cluster. About 45 CRC snapshots,
    # each a sync() and FSInfo, the FATs' first sectors, the root and up to a three-cluster file
    # read twice: at 64 sectors per cluster about 400 raw reads each, at 128 about 800, so 18,000
    # to 36,000 raw reads, 20 to 40 s. The fixtures (up to 128 KB + 1 written once), the raw
    # comparison of every read, the oracle's self-check and the clean-up's directory scans: 20 s.
    # About 60 s at 128 sectors per cluster, and 75 s with the count; 180 s is more than twice that.
    "SD_RT_read_write_tests.spin2:180"
    # The FAT-maintenance silo, estimated, not yet measured. No whole-FAT scan (one raw count only
    # when an earlier run's FSInfo plant is found). About 25 mount cycles at up to 1.5 s each: 40 s.
    # About 70 delete and allocation cases, each a sync() and a CRC snapshot of the chain's FAT
    # sectors, FSInfo and the root read twice (about 150 raw reads each at 64 sectors per cluster):
    # 30 s. Three builds of a four-cluster file, a directory cluster filled and cleared raw, and the
    # oracle's self-check: 15 s. About 85 s in all on the 64 GB card; 240 s is nearly three times that.
    "SD_RT_fatchain_tests.spin2:240"
    "SD_RT_multihandle_tests.spin2:480"         # a 2 GB file built from metadata: at 4 KB clusters its reserve, seeks and delete walk ~4_096 FAT sectors each; ~101 s measured on the 64 GB card, ~250 s on the 8 GB
)

# Layer 6: File operations
SUITES+=(
    # The seek silo, estimated, not yet measured. The setup counts the whole FAT once
    # (freeSpaceExact(): about 10 to 14 s on a 64 GB card, about 27 s on the 8 GB card at 8
    # sectors per cluster). About 25 CRC snapshots, each a
    # sync() and FSInfo, the FATs' first sectors, the root and a four-cluster file read twice: at 64
    # sectors per cluster about 660 raw reads each, at 128 about 1,300, so 16,000 to 33,000 raw
    # reads, 20 to 40 s. Four seeks walk a two-cluster cycle at and above 2 GiB: two near 2 GiB and
    # two near MAX_FILE_SIZE, 3 * 2^32 / cluster bytes hops in all, with no FAT read after the
    # first (the test is NOT RUN when the two cells lie in different FAT sectors, where every hop
    # would read the card): 197,000 at 64 KB clusters, 393,000 at 32 KB, 3.1
    # million at 4 KB and 25.2 million at 512 bytes (8.4 million in one seek), at an unmeasured
    # few microseconds each; the suite prints their time. The
    # fixtures (two of about 100 KB at 64 sectors per cluster, written and confirmed raw), the
    # oracle's self-check, one session of its own and the clean-up: 20 s. About 60 s at 128
    # sectors per cluster, and about 75 s with the setup's count of the FAT; 240 s is three
    # times that.
    "SD_RT_seek_tests.spin2:240"
    # The tier-2 write, read and seek suite, estimated. The last survey run measured 24 s on the
    # 8 GB, before the suite grew to ten tests. No raw write. Two raw whole-FAT counts by the
    # oracle (the free count before the fixtures and after the deletes, about 14 s each on a
    # 64 GB card), and freeSpace() scans only when the count is unknown. One three-cluster file
    # overwritten in place with every sector read back raw (at 128 sectors per cluster about 400
    # sector writes and 1,200 reads), four interleaved files of a few clusters, the refused-write
    # file and the two-step dirty-seek test: about 30 s. About 60 s in all; 240 s is four times that.
    "SD_RT_write_read_seek_tests.spin2:240"
    # The volume silo, estimated, not yet measured. Four whole-FAT freeSpace() scans and one raw
    # read of every FAT1 sector: four such scans and a FAT read were measured at 60-80 s on the
    # 8 GB and 64 GB cards, so 80 s. About 40 mount cycles, each an unmount, an initCardOnly() and a
    # mount, at up to 1.5 s each: 60 s. A CRC snapshot of the reserved area, both FATs' first
    # sectors and the root, read twice in each of about 40 label tests (about 260 raw reads each at
    # 64 sectors per cluster), the root fill and its write-back, and three idle waits: 30 s. About
    # 170 s in all on the 64 GB card; 360 s is twice that, below the suite observer's 900 s limit.
    "SD_RT_volume_tests.spin2:360"
    # The tier-2 cache-coherence suite, estimated, not yet measured: one directory made, two listings of
    # it and a create and a delete between them, then a raw one-sector rewrite of a root entry. No
    # whole-FAT scan: about 10 s; 120 s as before.
    "SD_RT_coherence_tests.spin2:120"
)

# Layer 7: Directory operations
SUITES+=(
    # The directory silo: most tests take a before-state snapshot read twice (300 to 900 raw
    # sector reads at 64 sectors per cluster) and many a directory cluster filled raw. The setup
    # reads the whole FAT twice: the driver's count (freeSpaceExact(): about 10 to 14 s on a 64 GB
    # card, about 27 s on the 8 GB card at 8 sectors per cluster) and the raw count of FAT1's free
    # cells beside it. Estimated at about 135 s with the driver's count, not yet measured, so
    # 300 s with room for 128-sector clusters. The past-4-GiB
    # group runs (an unmount, a raw plant and a mount, and a free-cluster search from the first
    # cluster 4 GiB up: about 5 s), and the limited-allocator test scans the clusters below its
    # growth once for free ones (about 10 us a cluster) and marks up to 256 of them: about 5 s more.
    "SD_RT_directory_tests.spin2:300"
    # The directory-listing silo, estimated, not yet measured. Three whole-FAT reads: the driver's
    # scan at the start and at the clean-up, and the oracle's raw count at the clean-up, each about
    # 10 to 14 s on a 64 GB card. Each test
    # is a sync() and a CRC snapshot of FSInfo, the FATs' first sectors, the root and one or two
    # directories read twice: at 64 sectors per cluster about 400 raw reads each, about 15,000 in all.
    # Eight plants of a directory cluster filled and put back raw (about 200 transfers each), the
    # two-cluster DHPLANT planted and put back, and readDirectory() walking each directory from its
    # start for every index: 4,000. The cycle walks 2 MiB of directory sectors twice, about 8,200
    # reads; the suite prints its time. The oracle's self-check and the fixtures: 20 s. About 60 s
    # at 64 sectors per cluster, twice that at 128, and the three FAT reads 42 s: 162 s; 360 s is 2.2 times that.
    "SD_RT_dirhandle_tests.spin2:360"
)

# Layer 8: Inter-cog
SUITES+=(
    "SD_RT_fifo_tests.spin2:120"
    # The four tier-3 suites below make two free-space scans each (about 10-14 s apiece on the 64 GB card) and run
    # their cogs until both have met mid work; a ceiling, not yet measured. A hang still ends at the silence budget.
    "SD_RT_multicog_tests.spin2:300"
    "SD_RT_cogcwd_tests.spin2:300"
    # The stamp suite, estimated, not re-measured since the date-request tests moved to the clock-start suite; the roster's
    # timeouts are for 320 MHz (one counter wrap 2^32 / 320 MHz = 13.42 s, a hold or scan of "one wrap and 4 s" is 17 s) and a
    # --clock below it stretches them. The file tests and the 5 s advance: 15 s. The per-reading check: the settle and the 2-wrap
    # precondition, counted from reset, at most 2 x 13.42 = 27 s, then two wraps of 14 s = 28 s: 55 s. The hold: 17 + 3 + 3 = 23 s.
    # The FAT scan: 17 s + up to 10 s overshoot on a 64 GB card + 3 + 3 = 33 s. The starting point's whole-FAT scan: 14 s.
    # Sum 15 + 55 + 23 + 33 + 14 = 140 s; three times is 420 s.
    "SD_RT_timestamp_tests.spin2:420"
    # The clock suite, estimated, not re-measured since it took the date-request tests. At 320 MHz (wrap 13.42 s):
    # calendar, session and round-trip tests 50 s. Date requests behind holds, on a settled clock (settle <= 15.4 s): refused
    # getDate() 1 s, getDate() behind a 17 s hold 18 s, setDate() behind holds of 3.3 s, 18.4 s and 2 x 13.42 + 5 = 31.8 s, wrap-phase
    # hold 13.42 + 1.5 = 14.9 s (75 s at its 5 tries), record test 10.5 s: 113 s with one wrap-phase try, 173 s with five.
    # Simulated starts: across a 16 s scan 35 s, across a 16 s hold 25 s, the larger-reading test 2 settles 37 s,
    # straddle 15 s. Stale-group getDate() 3 x 13.42 = 40 s + settle 15.4 s = 56 s. setDate() refused behind a 1 s hold: 1 s.
    # Sum, as the suite's header gives it (the 1 s refused setDate() counted with the holds, 113 + 1 = 114):
    # 50 + 114 + 35 + 25 + 37 + 15 + 56 = 332 s; three times is 996 s, under the 1,062 s given. The suite passes the same
    # 1,062 s to its own observer (SUITE_LIMIT_MS), which is past the framework's 900 s.
    "SD_RT_clock_start_tests.spin2:1062"
    # The clock-rate suite: the driver's clock and bus rate across a clkfreq change it makes itself, between the build's
    # clock and one other (200 MHz, or 320 MHz for a build at 200 or 201 MHz), declared to the framework, the build's clock
    # set back before it scores. An estimate, as its header gives it at 320 MHz (wrap 13.42 s): the mount,
    # the identity gate and the reference read 3 s; the change at once 5 s; the bus rate measured by the bus monitor (cog 7)
    # over three raw reads 2 s; the idle worker's follow, its settle at most one wrap and 2 s,
    # 21.1 s; the write flushed across a clock change 2 s; the last test and the closing unmount() and stop() 1 s. Sum
    # 34.1 s; three times is 102 s, under the 120 s given. A build clock below 320 MHz stretches the settle (one wrap is 21.47 s at 200 MHz). After
    # clock_start, so the clock is certified at one rate before it is held across a change, and in a suite of its own, so a
    # failed restore of the build's clock takes down no other suite's run.
    "SD_RT_clock_rate_tests.spin2:120"
    "SD_RT_stress_tests.spin2:300"                # the main cog keeps working until the worker finishes, each phase bounded by its 30 s budget
    "SD_RT_async_tests.spin2:300"
    "SD_RT_session_tests.spin2:300"              # start, stop, the worker's death and the lock pair's return: its tests stop and restart the worker
    # The high-speed integrity suite, estimated, not yet measured: at most 3 min with the reformat and the
    # audit around it at the slowest clock it runs at (200 MHz; DOCs/Analysis/HS-INTEGRITY-AND-PADMAP-DESIGN-2026-11-20.md
    # section 7), so 540 s is three times that. Built with the flags it names itself (SPEED, REGISTERS, RAW, ASYNC,
    # HEALTH); it honors -D RT_USER_BUILD and the clock symbols, takes no MAX_OPEN_FILES override (pool arms leave it out)
    # and is in no --flags set.
    "SD_RT_hs_integrity_tests.spin2:540"
    # The defrag silo, estimated. The last measured runs took 87 to 94 s, before the compaction
    # failure tests and the unnamed-chain tests: those add about 16 whole-FAT scans
    # (freeSpaceExact(), and freeSpace() rescans after each unclean remount; about 14 s each on a
    # 64 GB card, about 220 s), two 129-cluster fixtures of about 4.2 MB with compaction, copy and
    # raw pattern reads (about 65 s), and an unmount and remount per unnamed-chain test (about 25 s).
    # About 90 + 220 + 65 + 25 = 400 s; 1200 s is three times that.
    "SD_RT_defrag_tests.spin2:1200"
)

# Optional: Format and fsck (destructive!). Both erase the card, so both sit behind
# --include-format. Format: 600 s. 76 s was measured on the 64 GB card for the suite's three
# whole-card formats (about 25 s each); the suite now makes nine, with the capacity check's probes
# in each, plus a stalled format (about 4 s of stall), two small-volume formats and the capacity
# check's refused formats (each stops before the FATs), so about 230 s before the wider poison pass,
# which is not measured. 600 s is about two and a half times that.
# fsck: 1000 s. The suite's worst case is about 841 s, with every full audit or fsck pass at its
# 20 s limit, the output-drop test's audit at its 60 s limit and the card initialisation before each
# of the two read-fault runs (720 + 60 + 2 + 14 + 32 + 3 + 10; the arithmetic is in
# SD_RT_fsck_tests.spin2 beside AUDIT_LIMIT_MS), about 287 s expected; 1000 is that worst case with
# 19% margin. The timeouts are multiplied by
# --timeout-scale with the rest of the roster (TIMEOUT=$(( ${entry##*:} * TIMEOUT_SCALE )) in
# the run loop).
OPTIN_FROM=${#SUITES[@]}   # where the suites this block adds begin in SUITES (OPTIN_NAMES, below)
if [[ "$INCLUDE_FORMAT" == true ]]; then
    SUITES+=("SD_RT_format_tests.spin2:600")
    SUITES+=("SD_RT_fsck_tests.spin2:1000")
    # The fsck guards suite: 37 tests on a 512 MB volume, about 327 s expected, about 1,001 s if every
    # full pass reaches its limit; 1200 s covers that with 20% margin. The windowed-walk suite plants a
    # 2,097,252-cluster volume raw (its FATs in multi-block writes) and walks it twice in two bitmap
    # windows: about 350 s expected, about 650 s on a card that wrote every FAT sector singly at 10 ms;
    # 1950 s is three times that.
    SUITES+=("SD_RT_fsck_guards_tests.spin2:1200")
    SUITES+=("SD_RT_fsck_windows_tests.spin2:1950")
fi
# OPTIN_NAMES: the suite files the block above added, space separated and padded with spaces, for the banner's
# Format+fsck line, which names the ones a run selects.
OPTIN_NAMES=" "
for (( i = OPTIN_FROM; i < ${#SUITES[@]}; i++ )); do
    OPTIN_NAMES="${OPTIN_NAMES}${SUITES[$i]%%:*} "
done

TOTAL_SUITES=${#SUITES[@]}

# --- ROSTER COMPLETENESS -- the array above must cover every suite on disk ---
#
# WHY THIS EXISTS, AND WHY IT IS A HARD STOP RATHER THAN A WARNING.
#
# THERE IS NO GLOB -- SUITES is the hand-maintained array above, so a suite that is
# written and proven green on silicon but never added to it is silently skipped.
#
# The damage is not that a suite was skipped. It is that THE SWEEP WOULD REPORT A CLEAN
# TOTAL FOR A SHORT ROSTER, and nothing anywhere would say so. A regression sweep
# is the project's certification mechanism; one that silently certifies less than it
# claims is worse than one that fails, because the green is believed.
#
# So the check is COMPUTED FROM THE TARGET rather than maintained beside it: the sweep
# asks the filesystem what suites exist and refuses to run if the roster does not cover
# them. A hand-maintained roster can only ever certify the history of its own edits.
# Adding a suite file is now sufficient to make the sweep demand it be placed -- the
# author is told exactly once, at the only moment they can act on it.
#
# It refuses rather than auto-appending on purpose. Placement is a real decision: the
# layers are ordered foundational-first so a lower-layer failure is caught before every
# suite above it is run against a broken surface, and a suite silently appended to the
# end would run last regardless of what it actually tests. The script cannot make that
# call; the person adding the suite can.
#
# format_tests, fsck_tests, fsck_guards_tests and fsck_windows_tests are destructive and opt-in via
# --include-format, so without it they are legitimately absent from the array. The loop below skips
# them (the `continue` lines): the existence check does NOT cover them, whether or not the flag is given.
ROSTER_MISSING=()
for suite_path in "$REGTEST_DIR"/SD_RT_*_tests.spin2; do
    [[ -e "$suite_path" ]] || continue
    suite_file="$(basename "$suite_path")"
    # the four opt-in suites are skipped by the existence check (see above)
    [[ "$suite_file" == "SD_RT_format_tests.spin2" ]] && continue
    [[ "$suite_file" == "SD_RT_fsck_tests.spin2" ]] && continue
    [[ "$suite_file" == "SD_RT_fsck_guards_tests.spin2" ]] && continue
    [[ "$suite_file" == "SD_RT_fsck_windows_tests.spin2" ]] && continue
    found=false
    for entry in "${SUITES[@]}"; do
        [[ "${entry%%:*}" == "$suite_file" ]] && { found=true; break; }
    done
    [[ "$found" == false ]] && ROSTER_MISSING+=("$suite_file")
done

if [[ ${#ROSTER_MISSING[@]} -gt 0 ]]; then
    echo ""
    echo -e "${RED}${BOLD}REFUSING TO RUN -- the suite roster does not cover the tree.${NC}"
    echo ""
    echo "These suites exist in src/regression-tests/ but are not in the SUITES array:"
    for missing in "${ROSTER_MISSING[@]}"; do
        echo -e "  ${RED}${missing}${NC}"
    done
    echo ""
    echo "A sweep that runs a short roster reports a clean total for tests that never"
    echo "ran, and nothing downstream can tell the difference. Add each file to the"
    echo "correct dependency layer in the SUITES array above (the layers are ordered"
    echo "foundational-first -- placement matters, which is why this is not automatic),"
    echo "then re-run."
    echo ""
    exit 1
fi

# --- --layer: run one or more layers of the ladder -----------------------------
#
# The ladder groups suites by what they exercise, lowest first: L0 card and raw I/O, L1 the
# single-file filesystem, L2 multi-handle, faults and recovery, L3 multi-cog, L4 whole-volume
# utilities. Filtering keeps the SUITES order, so a layer still runs foundational-first. It
# runs AFTER the roster check above, which must always see the whole roster, and BEFORE
# --from, which then resumes within the selected layers. format and fsck stay behind
# --include-format: format is in L0 and fsck in L4 only when that flag put them in SUITES.
# fifo is outside the ladder.
_suite_layer() {   # _suite_layer <suite basename> -> L0..L4, or empty when outside the ladder
    case "$1" in
        SD_RT_lifecycle_tests|SD_RT_mount_tests|SD_RT_raw_sector_tests|SD_RT_multiblock_tests|SD_RT_crc_validation_tests|\
        SD_RT_register_tests|SD_RT_identify_tests|SD_RT_speed_tests|SD_RT_format_tests|SD_RT_test_hooks_tests)
            echo "L0" ;;
        SD_RT_file_write_tests|SD_RT_idle_worker_tests|SD_RT_read_write_tests|SD_RT_file_ops_tests|SD_RT_seek_tests|SD_RT_write_read_seek_tests|\
        SD_RT_timestamp_tests|SD_RT_clock_start_tests|SD_RT_clock_rate_tests|SD_RT_fatchain_tests|SD_RT_directory_tests|\
        SD_RT_dirhandle_tests|SD_RT_volume_tests|SD_RT_error_handling_tests|SD_RT_smoke_tests)
            echo "L1" ;;
        SD_RT_multihandle_tests|SD_RT_recovery_tests|SD_RT_error_injection_tests|\
        SD_RT_guard_limb_tests|SD_RT_defrag_tests|SD_RT_mount_interaction_tests|SD_RT_coherence_tests)
            echo "L2" ;;
        SD_RT_multicog_tests|SD_RT_cogcwd_tests|SD_RT_async_tests|SD_RT_stress_tests|SD_RT_session_tests|SD_RT_hs_integrity_tests)
            echo "L3" ;;
        SD_RT_fsck_tests|SD_RT_fsck_guards_tests|SD_RT_fsck_windows_tests)
            echo "L4" ;;
        *)  echo "" ;;
    esac
}

# --- Run sets: the roster divided in three (RUN SETS in the header) ------------------------------
#
# Every roster suite is in exactly one set, so a run of each set is a run of the roster. The lists in
# _run_set_suites() are the one statement of the sets; _suite_set() and the check below read them.
# Each set is one line: its suites' short names (SD_RT_<name>_tests), comma separated, in double
# quotes. A list's order is not the run's order, which is always the SUITES array's.
_run_set_suites() {   # _run_set_suites <A|B|C> -> the set's suites, short names, comma list; empty for any other name
    case "$1" in
        A)  echo "raw_sector,multiblock,crc_validation,register,identify,speed,mount,smoke,recovery,read_write,coherence,hs_integrity" ;;
        B)  echo "error_injection,mount_interaction,file_ops,file_write,fatchain,multihandle,seek,write_read_seek,volume,directory,dirhandle,multicog,cogcwd,timestamp,stress,async,defrag" ;;
        C)  echo "lifecycle,test_hooks,error_handling,guard_limb,idle_worker,fifo,clock_start,clock_rate,session,format,fsck,fsck_guards,fsck_windows" ;;
        *)  echo "" ;;
    esac
}

_suite_set() {   # _suite_set <suite basename> -> every set whose list holds it (A, B, C), space separated; empty in none
    local short="${1#SD_RT_}" s sets=""
    short="${short%_tests}"
    for s in A B C; do
        if [[ ",$(_run_set_suites "$s")," == *",${short},"* ]]; then
            sets="${sets}${sets:+ }${s}"
        fi
    done
    echo "$sets"
}

# EVERY ROSTER SUITE IN EXACTLY ONE SET, checked on every run, with --set or without it. A suite in no
# set is left out of every set run, and the three set runs of a release would certify a short roster
# with nothing saying so; a suite in two runs twice. The suites checked are the SUITES array and the
# suite files on disk, so the four suites the array holds only under --include-format are checked
# without it too (any other suite file outside the array was refused by the roster check above).
# Like the roster check this refuses rather than placing the suite: which set it belongs to is a decision.
# With --set, SET_SIZE counts the roster suites of the chosen set.
SET_NAMES=" "
for entry in "${SUITES[@]}"; do
    SET_NAMES="${SET_NAMES}${entry%%:*} "
done
for suite_path in "$REGTEST_DIR"/SD_RT_*_tests.spin2; do
    [[ -e "$suite_path" ]] || continue
    suite_file="${suite_path##*/}"
    [[ "$SET_NAMES" == *" ${suite_file} "* ]] || SET_NAMES="${SET_NAMES}${suite_file} "
done
SET_NONE=()
SET_TWICE=()
SET_SIZE=0
for suite_file in $SET_NAMES; do
    _sets="$(_suite_set "${suite_file%.spin2}")"
    case "$_sets" in
        "")     SET_NONE+=("$suite_file") ;;
        *" "*)  SET_TWICE+=("$suite_file (sets ${_sets// /, })") ;;
        *)
            if [[ -n "$SET_SEL" && "$_sets" == "$SET_SEL" ]]; then
                SET_SIZE=$((SET_SIZE + 1))
            fi
            ;;
    esac
done
if [[ ${#SET_NONE[@]} -gt 0 || ${#SET_TWICE[@]} -gt 0 ]]; then
    echo ""
    echo -e "${RED}${BOLD}REFUSING TO RUN -- the run sets do not hold every roster suite exactly once.${NC}"
    echo ""
    if [[ ${#SET_NONE[@]} -gt 0 ]]; then
        echo "These roster suites are in no run set:"
        for _s in "${SET_NONE[@]}"; do echo -e "  ${RED}${_s}${NC}"; done
        echo ""
    fi
    if [[ ${#SET_TWICE[@]} -gt 0 ]]; then
        echo "These roster suites are in more than one run set:"
        for _s in "${SET_TWICE[@]}"; do echo -e "  ${RED}${_s}${NC}"; done
        echo ""
    fi
    echo "The three run sets together are the roster: a suite in no set is left out of"
    echo "every set run, and a suite in two runs twice. Put each in exactly one set's"
    echo "list in the _run_set_suites function (which set is a decision, which is why this"
    echo "is not automatic), then re-run."
    echo ""
    exit 1
fi

# --set refuses the other selections, and set C refuses to run without the opt-in to the erase its
# format and fsck suites make. Both are checked here, before any build arm, so the message names the
# rule broken; the set's suites are chosen below, after the build arms.
if [[ -n "$SET_SEL" ]]; then
    if [[ -n "$LAYER_SEL" ]]; then
        echo -e "${RED}Error: --set and --layer cannot be combined; give one selection${NC}"
        exit 1
    fi
    if [[ -n "$ONLY_SEL" ]]; then
        echo -e "${RED}Error: --set and --only cannot be combined; give one selection${NC}"
        exit 1
    fi
    if [[ "$SET_SEL" == C && "$INCLUDE_FORMAT" != true ]]; then
        echo -e "${RED}Error: --set C holds the format and fsck suites, which erase the card, and they join the run only with --include-format: give it to run set C (refused under --compile-only too, so set C is never built short)${NC}"
        exit 1
    fi
fi

# The whole roster's size and the option that narrowed it, kept for the result line: a verdict
# over a subset must name the subset, and cannot say ALL.
ROSTER_SUITES=$TOTAL_SUITES
SELECTION_NOTE=""

# --- Build arms narrow the roster to the suites that can be built that way -----------------------
#
# An arm is useful only if the suites it names really change with it: a suite whose flag block still
# defines SD_INCLUDE_STACK_CHECK would be built as the default and reported as the user build. So
# a suite is in an arm's roster only when its source says it honors the arm, by the preprocessor
# line the arm's -D symbol is read at (not by a comment that mentions the symbol), and the suites
# left out are printed with the reason. Adding the guard to a suite adds it to the arm; nothing here
# is edited.
ARM_LEFT_OUT=()
ARM_OWED=()

# The feature suites each --flags set adds to the smoke suite: the suites whose subject is that flag's feature
# (charter section 3.1, "Proof today"), and the flags the set carries beyond the named one because the suites
# need them (see the flag lists in the --flags parse above). Short names, comma list.
#   health has no suite of its own: mount and crc_validation use raw reads, debug getters, speed and the hooks
#   in one flow, so they run in the 'all' set; the HEALTH-only build is shown by the smoke suite.
_flag_set_suites() {   # _flag_set_suites <set>
    case "$1" in
        async)       echo "async,error_handling" ;;
        defrag)      echo "defrag" ;;
        raw)         echo "raw_sector" ;;
        registers)   echo "register" ;;
        speed)       echo "speed" ;;
        debug)       echo "error_handling" ;;
        test_hooks)  echo "test_hooks" ;;
        all)         echo "volume,directory,mount,mount_interaction,crc_validation,multiblock,recovery,error_injection,cogcwd,stress" ;;
        *)           echo "" ;;
    esac
}

_suite_in_arm() {   # _suite_in_arm <suite file> -> 0 in the roster; else 1 with ARM_WHY set
    local src="$REGTEST_DIR/$1"
    ARM_WHY=""
    if [[ "$USER_BUILD" == true ]]; then
        if grep -qE '^#(define|pragma exportdef)[[:space:]]+SD_INCLUDE_STACK_CHECK' "$src" \
           && ! grep -qE '^#ifndef RT_USER_BUILD' "$src"; then
            ARM_WHY="its flag block defines SD_INCLUDE_STACK_CHECK with no #ifndef RT_USER_BUILD around it"
            return 1
        fi
    fi
    if [[ -n "$POOL_SIZE" ]] && ! grep -qE '^#ifdef RT_MAX_OPEN_FILES_' "$src"; then
        ARM_WHY="it does not choose the driver's MAX_OPEN_FILES override (no #ifdef RT_MAX_OPEN_FILES_ line)"
        return 1
    fi
    return 0
}

if [[ "$ARM_ACTIVE" == true ]]; then
    _ARM_KEPT=()
    for entry in "${SUITES[@]}"; do
        if [[ -n "$FLAGS_SET" ]]; then
            # A flag build runs the smoke suite and the suites that test the set's own feature. A feature suite
            # takes its flags from the build line only once its flag block says so (an "#ifndef RT_FLAGS_FROM_BUILD"
            # line); one that does not yet is listed as owed, never built with flags it would then ignore.
            _base="${entry%%:*}"
            _base="${_base%.spin2}"
            _base="${_base#SD_RT_}"
            _base="${_base%_tests}"
            if [[ "$_base" == smoke ]]; then
                _ARM_KEPT+=("$entry")
            elif [[ ",$(_flag_set_suites "$FLAGS_SET")," == *",${_base},"* ]]; then
                if grep -qE '^#ifndef RT_FLAGS_FROM_BUILD' "$REGTEST_DIR/${entry%%:*}"; then
                    _ARM_KEPT+=("$entry")
                else
                    ARM_LEFT_OUT+=("${entry%%:*}: tests the '${FLAGS_SET}' feature but its flag block does not yet take the build line's flags (owed)")
                    ARM_OWED+=("${entry%%:*}")
                fi
            fi
            continue
        fi
        if _suite_in_arm "${entry%%:*}"; then
            _ARM_KEPT+=("$entry")
        else
            ARM_LEFT_OUT+=("${entry%%:*}: $ARM_WHY")
        fi
    done
    if [[ ${#_ARM_KEPT[@]} -eq 0 ]]; then
        echo -e "${RED}Error: no suite of the roster can be built that way${NC}"
        for _l in "${ARM_LEFT_OUT[@]}"; do echo "  $_l"; done
        exit 1
    fi
    SUITES=("${_ARM_KEPT[@]}")
    TOTAL_SUITES=${#SUITES[@]}
    SELECTION_NOTE="build arm: ${TOTAL_SUITES} suite(s) of ${ROSTER_SUITES} can be built that way"
    # The debug-channel arm is the L0 subset (D3) unless the caller chose layers, suites or a run set.
    if [[ -n "$DEBUG_CHANNELS" && -z "$LAYER_SEL" && -z "$ONLY_SEL" && -z "$SET_SEL" ]]; then
        LAYER_SEL="L0"
    fi
fi

# --- --set: run one run set -------------------------------------------------------------------------
# Filtering keeps the SUITES order. It runs after the build arms, which may have narrowed the roster to
# the suites they can build, and before --from, which then resumes within the set. --layer, --only and
# --flags were refused with it above.
if [[ -n "$SET_SEL" ]]; then
    _SELECTED=()
    for entry in "${SUITES[@]}"; do
        _base="${entry%%:*}"
        _base="${_base%.spin2}"
        if [[ "$(_suite_set "$_base")" == "$SET_SEL" ]]; then
            _SELECTED+=("$entry")
        fi
    done
    if [[ ${#_SELECTED[@]} -eq 0 ]]; then
        echo -e "${RED}Error: --set ${SET_SEL} selects no suite of this build${NC}"
        exit 1
    fi
    SUITES=("${_SELECTED[@]}")
    TOTAL_SUITES=${#SUITES[@]}
    SELECTION_NOTE="--set ${SET_SEL}: ${TOTAL_SUITES} of the ${SET_SIZE} suite(s) of set ${SET_SEL}"
fi

if [[ -n "$LAYER_SEL" ]]; then
    for _l in ${LAYER_SEL//,/ }; do
        case "$_l" in
            L0|L1|L2|L3|L4) ;;
            *) echo -e "${RED}Error: --layer takes L0, L1, L2, L3 or L4 (comma list allowed); got '$_l'${NC}"; exit 1 ;;
        esac
    done
    _SELECTED=()
    _OUTSIDE=()
    for entry in "${SUITES[@]}"; do
        _base="${entry%%:*}"
        _base="${_base%.spin2}"
        _layer="$(_suite_layer "$_base")"
        if [[ -z "$_layer" ]]; then
            [[ "$_base" != "SD_RT_fifo_tests" ]] && _OUTSIDE+=("$_base")
            continue
        fi
        [[ ",${LAYER_SEL}," == *",${_layer},"* ]] && _SELECTED+=("$entry")
    done
    # A suite added to the roster but not to the ladder would never run under --layer.
    # Say so instead of leaving it out silently.
    if [[ ${#_OUTSIDE[@]} -gt 0 ]]; then
        echo -e "${YELLOW}--layer: these suites are in no layer and do NOT run; add them to _suite_layer():${NC}"
        for _s in "${_OUTSIDE[@]}"; do echo -e "  ${YELLOW}${_s}${NC}"; done
        echo ""
    fi
    if [[ ${#_SELECTED[@]} -eq 0 ]]; then
        echo -e "${RED}Error: --layer ${LAYER_SEL} selects no suite${NC}"
        exit 1
    fi
    SUITES=("${_SELECTED[@]}")
    TOTAL_SUITES=${#SUITES[@]}
    SELECTION_NOTE="--layer ${LAYER_SEL}: ${TOTAL_SUITES} suite(s) of the layer selection"
fi

# --- --only: run exactly the named suites ------------------------------------------
# Filtering keeps the SUITES order. It is refused together with --layer, because two
# selections have no single meaning (union or intersection), and it runs before --from,
# which then resumes within the selection.
if [[ -n "$ONLY_SEL" ]]; then
    if [[ -n "$LAYER_SEL" ]]; then
        echo -e "${RED}Error: --only and --layer cannot be combined; give one selection${NC}"
        exit 1
    fi
    _VALID=()
    for entry in "${SUITES[@]}"; do
        _short="${entry%%:*}"
        _short="${_short%.spin2}"
        _short="${_short#SD_RT_}"
        _short="${_short%_tests}"
        _VALID+=("$_short")
    done
    for _n in ${ONLY_SEL//,/ }; do
        _known=false
        for _v in "${_VALID[@]}"; do
            [[ "$_n" == "$_v" ]] && _known=true
        done
        if [[ "$_known" != true ]]; then
            echo -e "${RED}Error: --only: unknown suite '${_n}'. Valid names: ${_VALID[*]}${NC}"
            exit 1
        fi
    done
    _SELECTED=()
    for entry in "${SUITES[@]}"; do
        _short="${entry%%:*}"
        _short="${_short%.spin2}"
        _short="${_short#SD_RT_}"
        _short="${_short%_tests}"
        [[ ",${ONLY_SEL}," == *",${_short},"* ]] && _SELECTED+=("$entry")
    done
    SUITES=("${_SELECTED[@]}")
    TOTAL_SUITES=${#SUITES[@]}
    SELECTION_NOTE="--only ${ONLY_SEL}: ${TOTAL_SUITES} suite(s) named"
fi

# --- Resolve --from to a starting index ---
START_INDEX=0

if [[ -n "$FROM_SUITE" ]]; then
    FOUND_FROM=false
    for i in "${!SUITES[@]}"; do
        FILE="${SUITES[$i]%%:*}"
        if [[ "$FILE" == *"$FROM_SUITE"* ]]; then
            START_INDEX=$i
            FOUND_FROM=true
            break
        fi
    done

    if [[ "$FOUND_FROM" == false ]]; then
        echo -e "${RED}Error: No suite matching '$FROM_SUITE'${NC}"
        echo ""
        echo "Available suites:"
        for entry in "${SUITES[@]}"; do
            echo "  ${entry%%:*}"
        done
        exit 1
    fi

    SKIP_COUNT=$START_INDEX
    RUN_COUNT=$((TOTAL_SUITES - START_INDEX))
    echo -e "${YELLOW}Resuming from: ${SUITES[$START_INDEX]%%:*}${NC}"
    echo -e "${YELLOW}Skipping $SKIP_COUNT suites, running $RUN_COUNT${NC}"
    echo ""
fi

# SET_COMPLETE: true when a --set run's selection is the whole of its set, under no build arm, from the
# set's first suite (no --from). Such a run, if no suite of it fails, has run every suite of
# its set; any other selection, a set run under an arm or resumed with --from among them, leaves it false.
SET_COMPLETE=false
if [[ -n "$SET_SEL" && "$ARM_ACTIVE" != true && -z "$FROM_SUITE" && $TOTAL_SUITES -eq $SET_SIZE ]]; then
    SET_COMPLETE=true
fi

# --seal-check ends here: no refusal stands between this line and the --seal block's first build (the banner between
# them prints, reads git and the apparatus stamp, and refuses nothing).
if [[ "$SEAL_CHECK" == true ]]; then
    _seal_check_end
fi

# --- Banner ---
echo ""
echo -e "${BOLD}============================================================${NC}"
echo -e "${BOLD}  SD FAT32 Driver — Regression Suite${NC}"
echo -e "${BOLD}============================================================${NC}"
echo ""
if [[ -n "$FROM_SUITE" ]]; then
    echo "  Total suites: ${TOTAL_SUITES} (running ${RUN_COUNT} from #$((START_INDEX + 1)))"
else
    echo "  Test suites: ${TOTAL_SUITES}"
fi

# INVOCATION -- the transcript must record the command that produced it.
# Without it, "was this measured bare or with --clean-each?" is unanswerable after the
# fact, and two runs that are NOT comparable look identical in the log.
echo "  Invocation:  ./$(basename "$0")${REGRESSION_ARGV:+ }${REGRESSION_ARGV}"
if [[ "$SET_COMPLETE" == true ]]; then
    # A whole run set under no build arm is what a set's result line certifies (SET <x>: ALL in the verdict).
    echo "  Selection:   ${SELECTION_NOTE} (of ${ROSTER_SUITES} in the roster) -- every suite of set ${SET_SEL}, under no build arm"
elif [[ -n "$SELECTION_NOTE" ]]; then
    echo "  Selection:   ${SELECTION_NOTE} (of ${ROSTER_SUITES} in the roster) -- a subset, not a certification"
fi
if [[ "$ARM_ACTIVE" == true ]]; then
    for _note in "${ARM_NOTES[@]}"; do
        echo "  Build arm:   ${_note}"
    done
    echo "               suites are built with${ARM_DEFINES_TEXT} -- a different build from the default sweep: this run certifies only that configuration, at the commit it ran"
    if [[ ${#ARM_LEFT_OUT[@]} -gt 0 ]]; then
        echo "               left out of this arm (${#ARM_LEFT_OUT[@]}):"
        for _out in "${ARM_LEFT_OUT[@]}"; do
            echo "                 ${_out}"
        done
    fi
fi

# THE FRAMEWORK THIS SWEEP IS JUDGED BY, and whether a green apparatus run is recorded for it
# (rv_framework_digest and rv_apparatus_status in lib_verdict.sh say why a digest and not a git
# revision, and why a missing proof is reported and not refused). The final verdict repeats it.
FRAMEWORK_DIGEST="$(rv_framework_digest "$PROJECT_ROOT")"
rv_apparatus_status "$LOG_DIR/apparatus_green.txt" "$FRAMEWORK_DIGEST"
APPARATUS_STATE="$RV_APP_STATE"
APPARATUS_NOTE="$RV_APP_NOTE"
echo "  Framework:   digest ${FRAMEWORK_DIGEST} -- ${APPARATUS_NOTE}"

# CARD-ISOLATION MODE -- stated OUTRIGHT, not left to be inferred from the invocation.
# The invocation line above answers "was this run bare or with --clean-each?" only while
# the default holds still. If the default ever moves, a bare command would mean the
# OPPOSITE of what it meant in every earlier transcript, and comparing an old log to a new
# one on argv alone gives the wrong answer silently. Print the EFFECTIVE setting: a reader
# needs no knowledge of when the default moved.
if [[ "$CLEAN_EACH" == true ]]; then
    echo "  Card state:  reformatted before EVERY suite -- each result independent"
else
    echo "  Card state:  carried across suites; reformatted at the start, around the destructive suites and after a red suite"
fi

# TREE PROVENANCE -- stamp what was actually built, not just how.
#
# Without the commit in the transcript, pinning which tree produced a sweep means
# compiling candidate commits and matching binary byte sizes. A sweep run on a tree
# matching NO commit -- uncommitted edits -- is the single most important fact about a
# result's exposure. Do not remove this.
#
# --dirty is the load-bearing half. A clean describe is reproducible; a dirty one says
# "this result cannot be tied to any commit" and must be read that way.
#
# SCOPED: `git describe --dirty` sees every TRACKED file, so a document
# edited anywhere in the repo would stamp the run -dirty and print "not reproducible".
# That is false for documentation -- no Markdown file can change a binary -- and the
# unscoped warning reads as a stop signal that serializes people who have no reason
# to serialize. The VERDICT is scoped to the paths that actually
# produce binaries; the full-tree stamp is still printed, because it is honest
# provenance. Do not widen the verdict back to the whole tree.
# Is git usable here AT ALL? Ask once, and treat "cannot tell" as its own outcome.
#
# Two defects are guarded against in this block:
#
#   1. `GIT_SRC_DIRTY=$(... 2>/dev/null)` needs a `||` guard while `set -e` is in
#      force, or any git failure kills the entire run right here, exit 128, with the
#      banner half-printed and no explanation. In a container git reports "dubious
#      ownership" unless safe.directory is set, so it would fire EVERY time and
#      `--compile-only` could not complete at all.
#
#   2. An empty `GIT_SRC_DIRTY` must not be read as "source is clean". That is only true
#      if git actually ran. If git failed, empty means "no idea", and a banner printing
#      "this result IS reproducible" on no evidence is the same false-green shape
#      as run_test.sh's CR-2, in the instrument whose entire job is provenance.
#
# So: probe git once, and if it cannot answer, say UNKNOWN rather than guessing in
# either direction. A provenance stamp that cannot be trusted must not read as clean.
if git -C "$PROJECT_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
    GIT_USABLE=true
else
    GIT_USABLE=false
fi

# The scope is not spelled here: lib_scope.sh reads it from .claude/baton-flip.conf, the one
# place it is declared. An unreadable scope is "provenance unknown", never "nothing moved".
SCOPE_USABLE=true
if ! . "$SCRIPT_DIR/lib_scope.sh" || ! scope_load "$PROJECT_ROOT"; then
    SCOPE_USABLE=false
    SOURCE_SCOPE=(); SOURCE_SCOPE_JOINED="scope unknown"
fi

if [[ "$GIT_USABLE" == true ]]; then
    GIT_STAMP=$(git -C "$PROJECT_ROOT" describe --tags --always --dirty 2>/dev/null || echo "unknown")
    GIT_SHA=$(git -C "$PROJECT_ROOT" rev-parse --short HEAD 2>/dev/null || echo "unknown")
    GIT_BRANCH=$(git -C "$PROJECT_ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
    if [[ "$SCOPE_USABLE" == true ]]; then
        GIT_SRC_SHA=$(git -C "$PROJECT_ROOT" log --format=%h -1 -- "${SOURCE_SCOPE[@]}" 2>/dev/null || echo "unknown")
        GIT_SRC_DIRTY=$(git -C "$PROJECT_ROOT" status --porcelain -- "${SOURCE_SCOPE[@]}" 2>/dev/null || echo "?")
    else
        GIT_SRC_SHA="unknown"; GIT_SRC_DIRTY=""
    fi
else
    GIT_STAMP="unknown"; GIT_SHA="unknown"; GIT_BRANCH="unknown"
    GIT_SRC_SHA="unknown"; GIT_SRC_DIRTY=""
fi
echo "  Tree:        ${GIT_STAMP}  (${GIT_BRANCH} @ ${GIT_SHA})"
echo "  Source:      ${GIT_SRC_SHA}  (${SOURCE_SCOPE_JOINED} -- what produced these binaries)"
if [[ "$SCOPE_USABLE" != true ]]; then
    echo "               ^^ PROVENANCE UNAVAILABLE -- the source-SHA scope could not be read from"
    echo "                  .claude/baton-flip.conf (SOURCE_SHA_SCOPE), so this run canNOT be tied to"
    echo "                  a commit and we do not know whether source was modified."
elif [[ "$GIT_USABLE" != true ]]; then
    echo "               ^^ PROVENANCE UNAVAILABLE -- git could not read this repository,"
    echo "                  so this run canNOT be tied to a commit. Not a false clean:"
    echo "                  we do not know whether source was modified. In the dev"
    echo "                  container this means the image-level safe.directory entry"
    echo "                  is missing: .devcontainer/Dockerfile runs"
    echo "                    git config --system --add safe.directory '/workspaces/*'"
    echo "                  Repair it there. Do NOT paper over it with a per-command"
    echo "                  GIT_CONFIG_COUNT export -- that fixes one caller and leaves"
    echo "                  every other gate in the tree silently reading nothing."
elif [[ -n "$GIT_SRC_DIRTY" ]]; then
    echo "               ^^ UNCOMMITTED SOURCE -- this result is not reproducible from"
    echo "                  any commit. Commit ${SOURCE_SCOPE_JOINED} before a"
    echo "                  certifying run. Files:"
    echo "$GIT_SRC_DIRTY" | sed 's/^/                    /'
elif [[ "$GIT_STAMP" == *-dirty ]]; then
    echo "               ^^ dirty stamp is DOCUMENTATION ONLY -- source is clean at"
    echo "                  ${GIT_SRC_SHA}, so this result IS reproducible. Not a stop."
fi
# The suites --include-format added that this run runs (its selection, from the --from suite on): the option can be
# given to a selection that holds none of them, and the line then says so rather than that they are included.
_optin_held=""
for i in "${!SUITES[@]}"; do
    [[ $i -lt $START_INDEX ]] && continue
    _f="${SUITES[$i]%%:*}"
    if [[ "$OPTIN_NAMES" == *" ${_f} "* ]]; then
        _f="${_f#SD_RT_}"
        _optin_held="${_optin_held}${_optin_held:+ }${_f%_tests.spin2}"
    fi
done
if [[ "$INCLUDE_FORMAT" != true ]]; then
    echo "  Format+fsck: excluded"
elif [[ -n "$_optin_held" ]]; then
    echo "  Format+fsck: INCLUDED (destructive!): ${_optin_held}"
else
    echo "  Format+fsck: none in this selection (--include-format is given, and the selection holds no format or fsck suite)"
fi
echo "  SD pins:     $([[ "$EXTERNAL_PINS" == true ]] && echo "EXTERNAL header (base pin 16)" || echo "P2 Edge onboard slot")"
if [[ "$COMPILE_ONLY" == true ]]; then
    echo "  Card:        untouched (compile only)"
elif [[ -n "$SEAL_DIR" ]]; then
    echo "  Card:        untouched (--seal builds the binaries the run below would download)"
elif [[ "$REFORMAT" == true ]]; then
    echo "  Card:        SCRATCH — baseline reformat + reformat around destructive suites"
else
    echo "  Card:        preserved (--no-reformat) — suites must self-establish"
fi
if [[ "$COMPILE_ONLY" != true ]]; then
    if [[ "$PREFLIGHT" != true ]]; then
        echo "  Preflight:   skipped (--no-preflight)"
    elif [[ "$REFORMAT" == true ]]; then
        echo "  Preflight:   card identify / closing audit (the last suite's audit when nothing touched the card after it)"
    else
        echo "  Preflight:   card identify + incoming audit (read-only) / closing audit (the last suite's audit when nothing touched the card after it)"
    fi
    echo "  On failure:  $([[ "$STOP_ON_FAILURE" == true ]] && echo "STOP (preserve on-card evidence)" || echo "record and CONTINUE to the end")"
fi
if [[ -n "$TEE_LOG" ]]; then
    echo "  Transcript:  $TEE_LOG"
fi
if [[ "$COMPILE_ONLY" == true ]]; then
    echo "  Mode: COMPILE ONLY"
elif [[ -n "$SEAL_DIR" ]]; then
    echo "  Mode: SEAL (build what this run downloads into $SEAL_DIR; no hardware)"
elif [[ -n "$MANIFEST" ]]; then
    echo "  Mode: DOWNLOAD ONLY (sealed binaries, $MANIFEST: head ${SEAL_HEAD:0:7}, pnut-ts $SEAL_PNUT, made $SEAL_MADE)"
    echo "               nothing is compiled but a restore replay's write-back vehicle"
else
    echo "  Mode: COMPILE + RUN (run_test.sh builds each program at its launch)"
fi
if [[ "$STACK_REPORT" == true ]]; then
    echo "  Build:       STACK MEASUREMENT (-D SD_INCLUDE_STACK_REPORT, enlarged worker stack)"
fi
if [[ "$MEM_WATCH" == true ]]; then
    echo "  Build:       MEMORY WATCH (-D RT_MEM_WATCH, cog 0 reports every hub byte that changes)"
fi
if [[ -n "$FORMAT_SPC" ]]; then
    echo "  Format:      ${FORMAT_SPC} sectors per cluster on every reformat (-D FORMAT_SPC_${FORMAT_SPC}) -- not the default layout, NOT certifying"
fi
if [[ "$TIMEOUT_SCALE" -gt 1 ]]; then
    echo "  Timeouts:    every per-suite timeout of the roster, the reformat and the audit, x ${TIMEOUT_SCALE} (--timeout-scale)"
else
    echo "  Timeouts:    per-suite timeouts as listed in the roster (x1)"
fi
if [[ "$CLOCK_TIMEOUT_SCALE" -gt 1 ]]; then
    echo "  Clock scale: every per-suite timeout of the roster x ${CLOCK_TIMEOUT_SCALE} (320 / ${CLOCK_MHZ} MHz, rounded up; suites x ${SUITE_TIMEOUT_SCALE} with --timeout-scale; the observer's budget lifted)"
fi
# The ceiling: the sum of every time limit this sweep can wait out on its first attempts, counted
# the way the run loop below decides. A reformat before a suite is counted even where a fresh card
# would skip it, and the reformat after a failing suite is counted for every suite that has one.
# Compile and download time, and the retry an exit 2 gets, are outside it.
if [[ "$COMPILE_ONLY" != true ]]; then
    CEIL_SECS=0
    CEIL_PARTS=""
    # The closing audit is counted though it runs only when the card's last state was not audited
    # already (PREFLIGHT / CLOSING AUDIT in the header): a last suite that never executed leaves it to run.
    if [[ "$PREFLIGHT" == true ]]; then
        CEIL_SECS=$(( CEIL_SECS + IDENTIFY_TIMEOUT + AUDIT_TIMEOUT ))
        CEIL_PARTS="identify, closing audit"
        if [[ "$REFORMAT" != true ]]; then
            CEIL_SECS=$(( CEIL_SECS + AUDIT_TIMEOUT ))
            CEIL_PARTS="$CEIL_PARTS, incoming audit"
        fi
    fi
    CEIL_SUITES=0
    CEIL_REFORMATS=0
    [[ "$REFORMAT" == true ]] && CEIL_REFORMATS=1      # the baseline reformat ahead of the first suite
    CEIL_AUDITS=0
    for i in "${!SUITES[@]}"; do
        [[ $i -lt $START_INDEX ]] && continue
        ceil_entry="${SUITES[$i]}"
        ceil_base="${ceil_entry%%:*}"
        ceil_base="${ceil_base%.spin2}"
        CEIL_SECS=$(( CEIL_SECS + ${ceil_entry##*:} * SUITE_TIMEOUT_SCALE ))
        CEIL_SUITES=$(( CEIL_SUITES + 1 ))
        if [[ "$REFORMAT" == true ]]; then
            if [[ "$CLEAN_EACH" == true ]] || _in_list "$ceil_base" "${REFORMAT_BEFORE[@]}"; then
                CEIL_REFORMATS=$(( CEIL_REFORMATS + 1 ))
            fi
            # After a suite that does not pass: a destructive suite's, a planted-damage hang's, or the
            # red-suite reformat every suite can earn. At most one of them runs, so one per suite bounds it.
            CEIL_REFORMATS=$(( CEIL_REFORMATS + 1 ))
        fi
        [[ "$AUDIT_EACH" == true ]] && CEIL_AUDITS=$(( CEIL_AUDITS + 1 ))
    done
    CEIL_SECS=$(( CEIL_SECS + CEIL_REFORMATS * REFORMAT_TIMEOUT + CEIL_AUDITS * AUDIT_TIMEOUT ))
    echo "  Ceiling:     $(( CEIL_SECS / 3600 )) h $(( CEIL_SECS % 3600 / 60 )) min (${CEIL_SECS} s): ${CEIL_SUITES} suite(s) at their timeouts, ${CEIL_REFORMATS} reformat(s) and ${CEIL_AUDITS} audit(s) around them${CEIL_PARTS:+, plus $CEIL_PARTS}"
    echo "               every limit waited out; $([[ -n "$MANIFEST" ]] && echo "download" || echo "compile, download") and retries are not in it"
fi
if [[ -n "$ONLY_SEL" ]]; then
    echo "  Suites:      ${ONLY_SEL} only (${TOTAL_SUITES} suites, roster order) -- a subset, NOT certifying"
fi
if [[ -n "$LAYER_SEL" ]]; then
    echo "  Layers:      ${LAYER_SEL} only (${TOTAL_SUITES} suites) -- a subset, NOT certifying"
fi
if [[ -n "$SET_SEL" ]]; then
    _set_list=""
    for entry in "${SUITES[@]}"; do
        _short="${entry%%:*}"
        _short="${_short%.spin2}"
        _short="${_short#SD_RT_}"
        _set_list="${_set_list}${_set_list:+ }${_short%_tests}"
    done
    echo "  Set:         ${SET_SEL} (${TOTAL_SUITES} suites, roster order): ${_set_list}"
fi
echo ""

# --- --seal: build every binary this run would download, then exit (SEALED BINARIES in the header) ---------------
if [[ -n "$SEAL_DIR" ]]; then
    echo -e "${CYAN}--- Sealing into $SEAL_DIR ---${NC}"
    _seal_vehicles
    echo "  suites:"
    for i in "${!SUITES[@]}"; do
        [[ $i -lt $START_INDEX ]] && continue
        FILE="${SUITES[$i]%%:*}"
        _seal_one "$REGTEST_DIR/$FILE" "$EXTERNAL_FLAG $STACK_FLAG $(_set_defs "$FILE")"
    done
    _seal_end
fi

# --- The compile phases: --compile-only alone (COMPILE PHASES in the header) ---------------------------------------
if [[ "$COMPILE_ONLY" == true ]]; then

# --- Compute include paths once ---
_relpath() {
    python3 -c 'import os, sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$2"
}
SRC_PATH="$(_relpath "$PROJECT_ROOT/src" "$REGTEST_DIR")"
UTILS_PATH="$(_relpath "$PROJECT_ROOT/src/UTILS" "$REGTEST_DIR")"
DEMO_PATH="$(_relpath "$PROJECT_ROOT/src/DEMO" "$REGTEST_DIR")"
CACHE_DIR="$PROJECT_ROOT/.pnut-cache"

# --- Phase 1: Compile tests (from START_INDEX onward) ---
# Every suite of the roster, with its -D set, into the .bin beside its source. Nothing compiled
# here is downloaded.
    echo -e "${CYAN}--- Phase 1: Compiling test suites ---${NC}"
    echo ""

    COMPILE_PASS=0
    COMPILE_FAIL=0
    COMPILE_FAILED_FILES=()

    cd "$REGTEST_DIR"

    # Cache toggle: set USE_CACHE=0 to disable pnut-ts object cache. Default: enabled.
    # A --compile-only run keeps the cache: the cached build was verified byte-identical to
    # a clean one on the installed compiler (pnut-ts --cache-verify over every suite), the
    # defect that once made a cache hit drop a child's DEBUG data is fixed there, and
    # nothing compiled in this mode is downloaded. A hardware run that compiles clears it
    # (below, after these phases).
    if [[ "$USE_CACHE" == "0" ]]; then
        CACHE_FLAGS=""
        echo "  Cache DISABLED (override: USE_CACHE=0)"
    else
        CACHE_FLAGS="--cache --cache-dir $CACHE_DIR"
        echo "  Cache kept (--compile-only; $CACHE_DIR)"
    fi

    for i in "${!SUITES[@]}"; do
        if [[ $i -lt $START_INDEX ]]; then
            continue
        fi

        entry="${SUITES[$i]}"
        FILE="${entry%%:*}"
        if [[ ! -f "$FILE" ]]; then
            echo -e "  ${RED}MISSING${NC}: $FILE"
            COMPILE_FAIL=$((COMPILE_FAIL + 1))
            COMPILE_FAILED_FILES+=("$FILE")
            continue
        fi

        BASENAME="${FILE%.spin2}"
        SET_DEFS="$(_set_defs "$FILE")"
        # A stale cache entry is not a compile failure: pnut-ts answers `Invalid object image found`
        # when a cached image of a shared object no longer matches, and fails the target instead of
        # rebuilding it. That one target is built again with the cache off, and the retry is printed;
        # if the uncached build also fails, the failure is reported as any other (check_compiles.sh
        # does the same, and says why the signature is safe: it names an object image, which no
        # source error does).
        COMPILE_RC=0
        COMPILE_OUT="$(pnut-ts -d $CACHE_FLAGS $PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $SET_DEFS -I "$SRC_PATH" -I "$UTILS_PATH" -I "$DEMO_PATH" -I . "$FILE" 2>&1)" || COMPILE_RC=$?
        if [[ $COMPILE_RC -ne 0 && -n "$CACHE_FLAGS" ]] && grep -q "Invalid object image found" <<<"$COMPILE_OUT"; then
            echo -e "  ${YELLOW}CACHE${NC}: $FILE -- stale object image, retrying without the cache"
            COMPILE_RC=0
            # COMPILE_OUT becomes the retry's output: a failure below prints the errors of the build that decided it
            COMPILE_OUT="$(pnut-ts -d $PIN_DEFINE_FLAG $STACK_DEFINE_FLAG $SET_DEFS -I "$SRC_PATH" -I "$UTILS_PATH" -I "$DEMO_PATH" -I . "$FILE" 2>&1)" || COMPILE_RC=$?
        fi
        if [[ $COMPILE_RC -eq 0 ]]; then
            SIZE=$(wc -c < "${BASENAME}.bin" | tr -d ' ')
            echo -e "  ${GREEN}OK${NC}: $FILE (${SIZE} bytes)"
            COMPILE_PASS=$((COMPILE_PASS + 1))
        else
            echo -e "  ${RED}FAIL${NC}: $FILE"
            printf '%s\n' "$COMPILE_OUT" | grep -i error || true
            COMPILE_FAIL=$((COMPILE_FAIL + 1))
            COMPILE_FAILED_FILES+=("$FILE")
        fi
    done

    cd "$SCRIPT_DIR"

    echo ""
    echo -e "  Compile results: ${GREEN}${COMPILE_PASS} pass${NC}, ${RED}${COMPILE_FAIL} fail${NC}"
    echo ""

    if [[ $COMPILE_FAIL -gt 0 ]]; then
        echo -e "${RED}Compile failures:${NC}"
        for f in "${COMPILE_FAILED_FILES[@]}"; do
            echo "  - $f"
        done
        echo ""
        echo -e "${RED}Fix compile errors before running tests.${NC}"
        exit 1
    fi

# --- Phase 1b: Compile the support vehicles ---
# Built here so a broken vehicle fails the gate, not a bench run halfway through.
#   reformat vehicle  — SD_format_card   (needed unless --no-reformat)
#   preflight vehicles— SD_card_identify + SD_FAT32_audit
#                       (unless --no-preflight)
VEHICLES=()
[[ "$REFORMAT"  == true ]] && VEHICLES+=("${FORMAT_VEHICLE_BASE}:reformat vehicle")
if [[ "$PREFLIGHT" == true ]]; then
    VEHICLES+=("${IDENTIFY_VEHICLE_BASE}:preflight: card identify")
    VEHICLES+=("${AUDIT_VEHICLE_BASE}:per-suite/closing: FAT32 audit")
fi

if [[ ${#VEHICLES[@]} -gt 0 ]]; then
    UTILS_DIR="$PROJECT_ROOT/src/UTILS"
    V_SRC_PATH="$(_relpath "$PROJECT_ROOT/src" "$UTILS_DIR")"
    V_DEMO_PATH="$(_relpath "$PROJECT_ROOT/src/DEMO" "$UTILS_DIR")"
    V_REGTEST_PATH="$(_relpath "$PROJECT_ROOT/src/regression-tests" "$UTILS_DIR")"
    cd "$UTILS_DIR"
    for vehicle in "${VEHICLES[@]}"; do
        V_BASE="${vehicle%%:*}"
        V_ROLE="${vehicle#*:}"
        # a stale cache entry is built again once with the cache off, announced, as the suite loop above does
        V_RC=0
        V_OUT="$(pnut-ts -d $CACHE_FLAGS $PIN_DEFINE_FLAG -I "$V_SRC_PATH" -I . -I "$V_DEMO_PATH" -I "$V_REGTEST_PATH" "${V_BASE}.spin2" 2>&1)" || V_RC=$?
        if [[ $V_RC -ne 0 && -n "$CACHE_FLAGS" ]] && grep -q "Invalid object image found" <<<"$V_OUT"; then
            echo -e "  ${YELLOW}CACHE${NC}: ${V_BASE}.spin2 -- stale object image, retrying without the cache"
            V_RC=0
            V_OUT="$(pnut-ts -d $PIN_DEFINE_FLAG -I "$V_SRC_PATH" -I . -I "$V_DEMO_PATH" -I "$V_REGTEST_PATH" "${V_BASE}.spin2" 2>&1)" || V_RC=$?
        fi
        if [[ $V_RC -eq 0 ]]; then
            V_SIZE=$(wc -c < "${V_BASE}.bin" | tr -d ' ')
            echo -e "  ${GREEN}OK${NC}: ${V_BASE}.spin2 (${V_SIZE} bytes) [${V_ROLE}]"
        else
            echo -e "  ${RED}FAIL${NC}: ${V_BASE}.spin2 [${V_ROLE}]"
            printf '%s\n' "$V_OUT" | grep -i error || true
            cd "$SCRIPT_DIR"
            echo ""
            if [[ "$V_BASE" == "$FORMAT_VEHICLE_BASE" ]]; then
                echo -e "${RED}The reformat vehicle does not compile — the runner cannot establish${NC}"
                echo -e "${RED}a clean card. Fix it, or rerun with --no-reformat.${NC}"
            else
                echo -e "${RED}A preflight vehicle does not compile. Fix it, or rerun with${NC}"
                echo -e "${RED}--no-preflight to skip card identify + audit.${NC}"
            fi
            exit 1
        fi
    done
    cd "$SCRIPT_DIR"
    echo ""
fi

# --- Phase 1b2: singleton-diamond check ------------------------------------------
#
# ⛔ A BINARY WITH TWO DRIVERS MUST NOT REACH HARDWARE. micro_sd_fat32_fs is a DAT
# singleton -- one mailbox, one lock, one worker cog, one set of SPI pins -- and several
# top-level files declare it twice. That only works because the compiler MERGES
# byte-identical objects, which is a compiler BEHAVIOUR and not a language guarantee. A
# cache defect that leaves one copy stale presents as an intermittent HARDWARE fault, so
# the hunt goes to the card and the wiring rather than to the build.
#
# ⭐ WHY IT IS HERE AND NOT MERELY AVAILABLE. A check that nothing invokes goes green
# only when a human remembers to type it. A gate nobody calls is a gate that does not
# exist.
#
# Cost: five compiles, because the roster is computed and only roots with two or more
# routes to the driver can exhibit the defect. Against a multi-minute hardware sweep that
# is not a price worth optimising.
if [[ -x "$SCRIPT_DIR/check_single_driver.sh" ]]; then
    echo "Phase 1b2: singleton-diamond check (every exposed target links exactly one driver)"
    if "$SCRIPT_DIR/check_single_driver.sh"; then
        echo ""
    else
        echo ""
        echo -e "${RED}A target links MORE THAN ONE micro_sd_fat32_fs, or the check refused to run.${NC}"
        echo -e "${RED}Two mailboxes, two locks, two worker cogs, one set of pins.${NC}"
        echo -e "${RED}REFUSING to download anything to hardware. See the output above.${NC}"
        exit 1
    fi
else
    echo -e "${YELLOW}check_single_driver.sh not executable -- singleton-diamond check SKIPPED.${NC}"
    echo -e "${YELLOW}This is not a pass. Restore it before trusting a sweep.${NC}"
    echo ""
fi

# --- Phase 1c: Consumer-compatibility compile sweep -----------------------------
#
# The regression suites and the three support vehicles above are OUR code. They are
# not what a user builds. The shipped consumers are src/EXAMPLES/, src/DEMO/ and the
# rest of src/UTILS/ -- and until v1.7.0 NOTHING compiled them, so a driver change
# could rename a public method, ship a green suite sweep, and leave the demo shell
# broken in the release bundle. That is the most invisible kind of break: no test
# names it, and the first person to find it is the user.
#
# Each file is compiled from ITS OWN directory with EXACTLY the include flags its
# README gives the user -- not the harness's everything-on-the-path invocation.
# v1.6.1 found three utilities that built green in the harness for years while
# failing the command in the docs, and this sweep is where that class of defect is
# caught. Do not "simplify" these to a shared -I list.
CONSUMER_PASS=0
CONSUMER_FAIL=0
CONSUMER_FAILED_FILES=()

_sweep_consumer_dir() {
    local dir="$1"; shift
    local includes="$1"; shift      # documented -I flags, verbatim
    local dbg="$1"; shift           # "-d" or ""
    local spin_file base c_rc c_out

    cd "$PROJECT_ROOT/$dir" || return
    for spin_file in *.spin2; do
        [[ -f "$spin_file" ]] || continue
        base="${spin_file%.spin2}"
        # a stale cache entry is built again once with the cache off, announced, as the suite loop above does
        c_rc=0
        c_out="$(pnut-ts $dbg $CACHE_FLAGS $includes "$spin_file" 2>&1)" || c_rc=$?
        if [[ $c_rc -ne 0 && -n "$CACHE_FLAGS" ]] && grep -q "Invalid object image found" <<<"$c_out"; then
            echo -e "  ${YELLOW}CACHE${NC}: $dir/$spin_file -- stale object image, retrying without the cache"
            c_rc=0
            c_out="$(pnut-ts $dbg $includes "$spin_file" 2>&1)" || c_rc=$?
        fi
        if [[ $c_rc -eq 0 ]]; then
            CONSUMER_PASS=$((CONSUMER_PASS + 1))
        else
            echo -e "  ${RED}FAIL${NC}: $dir/$spin_file"
            printf '%s\n' "$c_out" | grep -i error || true
            CONSUMER_FAIL=$((CONSUMER_FAIL + 1))
            CONSUMER_FAILED_FILES+=("$dir/$spin_file")
        fi
    done
    cd "$SCRIPT_DIR"
}

echo -e "${CYAN}--- Phase 1c: Consumer compile sweep (EXAMPLES, DEMO, UTILS) ---${NC}"
echo ""
if [[ "$ARM_ACTIVE" == true ]]; then
    # An arm changes how the SUITES are built; the shipped consumers build one way, and the full gate's
    # run of this phase is the one that covers them.
    echo "  skipped: a build arm builds suites only; the default gate compiles the consumers"
else
    _sweep_consumer_dir "src/EXAMPLES" "-I .."              ""
    _sweep_consumer_dir "src/DEMO"     "-I .. -I ../UTILS"  ""
    _sweep_consumer_dir "src/UTILS"    "-I .."              "-d"
fi

if [[ $CONSUMER_FAIL -gt 0 ]]; then
    echo ""
    echo -e "${RED}Consumer compile failures:${NC}"
    for f in "${CONSUMER_FAILED_FILES[@]}"; do
        echo "  - $f"
    done
    echo ""
    echo -e "${RED}A shipped consumer no longer builds with the command its README${NC}"
    echo -e "${RED}gives the user. Fix the source or the documented command before${NC}"
    echo -e "${RED}running on hardware.${NC}"
    exit 1
fi
if [[ "$ARM_ACTIVE" != true ]]; then
    echo -e "  ${GREEN}${CONSUMER_PASS} consumer program(s) compiled with their documented commands.${NC}"
fi
echo ""

if [[ $COMPILE_PASS -gt 0 ]]; then
    echo -e "${GREEN}All ${COMPILE_PASS} test suites compiled successfully.${NC}"
else
    echo -e "${YELLOW}No test suite was selected, so none was compiled.${NC}"
fi
if [[ -n "$FLAGS_SET" && ${#ARM_OWED[@]} -gt 0 ]]; then
    echo -e "${RED}--flags ${FLAGS_SET}: ${#ARM_OWED[@]} feature suite(s) owed, not built (listed in the banner): exit 1${NC}"
    exit 1
fi
exit 0
fi   # the compile phases, --compile-only

# --- A hardware run: what it needs before the card is touched ------------------------------------------------------
# A run that compiles (no --manifest) clears the object cache once, so its builds are made from nothing (not on a
# --from resume, whose earlier suites' builds are the cache's). A --manifest run builds nothing to clear it for.
CACHE_DIR="$PROJECT_ROOT/.pnut-cache"
if [[ -z "$MANIFEST" && "${USE_CACHE:-1}" != "0" && -z "$FROM_SUITE" && -d "$CACHE_DIR" ]]; then
    rm -rf "$CACHE_DIR"
    echo "  Cache cleared (rm -rf $CACHE_DIR): this run's builds are made from nothing"
    echo ""
fi
# A --manifest run holds a row, of the binary its md5 names, for every suite and vehicle it will download, or it is
# refused here; only the formatter's row waits for the card the gate names (_reformat_card).
if [[ -n "$MANIFEST" ]]; then
    SEAL_MISSING=()
    _sealed_has "$PROJECT_ROOT/$CARD_GATE_VEHICLE" "$EXTERNAL_FLAG" || SEAL_MISSING+=("$CARD_GATE_VEHICLE: $SEAL_WHY")
    if [[ "$PREFLIGHT" == true || "$AUDIT_EACH" == true ]]; then
        _sealed_has "$PROJECT_ROOT/src/UTILS/${AUDIT_VEHICLE_BASE}.spin2" "$EXTERNAL_FLAG" \
            || SEAL_MISSING+=("src/UTILS/${AUDIT_VEHICLE_BASE}.spin2: $SEAL_WHY")
    fi
    for i in "${!SUITES[@]}"; do
        [[ $i -lt $START_INDEX ]] && continue
        FILE="${SUITES[$i]%%:*}"
        _words="$EXTERNAL_FLAG $STACK_FLAG $(_set_defs "$FILE")"
        if ! _sealed_has "$REGTEST_DIR/$FILE" "$_words"; then
            _syms="$(seal_symbols "$_words")"
            SEAL_MISSING+=("src/regression-tests/$FILE${_syms:+ -D ${_syms//,/ -D }}: $SEAL_WHY")
        fi
    done
    if [[ ${#SEAL_MISSING[@]} -gt 0 ]]; then
        echo -e "${RED}REFUSING TO RUN -- $MANIFEST cannot supply ${#SEAL_MISSING[@]} binary(ies) this run downloads; the card was not touched:${NC}"
        for _m in "${SEAL_MISSING[@]}"; do echo "  - $_m"; done
        echo "  Seal this invocation in the container: ./run_regression.sh <the same options> --seal <dir> --seal-card <PSN>"
        exit 1
    fi
    echo -e "  ${GREEN}Sealed binaries: every suite and vehicle of this run is in the manifest, each with its row's md5${NC}"
    echo ""
fi

# --- Phase 2: Run tests on hardware (from START_INDEX onward) ---
echo -e "${CYAN}--- Phase 2: Running tests on hardware ---${NC}"
echo ""

# Arrays to store per-suite results for summary table
declare -a RESULT_NAMES=()
declare -a RESULT_PASS=()
declare -a RESULT_FAIL=()
declare -a RESULT_TIME=()
declare -a RESULT_STATE=()   # ok | fail | infra
declare -a RESULT_REASON=()  # "" | no-summary | count-mismatch | card audit: ...
declare -a RESULT_STACK=()   # worker cog: "<used>/<size>" | "n/a" | "-" | "none" (no driver) -- EVERY sweep
declare -a RESULT_SUITE_STACK=()  # suite cog: "<used>/<size>" | "-" -- EVERY sweep
declare -a RESULT_MD5=()     # the md5 of the binary each suite ran from, as its log records it | unrecorded
SUITE_STACK_MAX=0
SUITE_STACK_MAX_SUITE=""
SUITE_STACK_MAX_SIZE=0
STACK_MAX=0                  # highest watermark seen across the sweep
STACK_MAX_SUITE=""
STACK_MAX_SIZE=0
TOTAL_PASS=0
TOTAL_FAIL=0
TOTAL_TIME=0
SUITES_RUN=0
FAILED_SUITE=""
declare -a FAILED_SUITES=()
declare -a INFRA_SUITES=()
declare -a AUDIT_FAILED_SUITES=()   # suites whose own tests may have passed, but the card audit after them did not
declare -a HANG_LINES=()            # "<suite>: <HANG SIGNATURE payload>" for every suite that hung
declare -a NOT_RUN_LINES=()         # "<suite>: <n> not run (test #...)" for every suite that marked tests NOT RUN
declare -a UNDECLARED_LINES=()      # "<suite>: declares no expected counts" for every suite that declared none
declare -a UNJUDGED_LINES=()        # "<suite>: <n> NOT RUN accepted unjudged (test #...)" for the sweep summary
declare -a PLANTED_REFORMATS=()     # "<suite> (<why>)" for every reformat forced by a hung suite that plants damage
# Suites that RAN and produced a result while pnut-term-ts exited non-zero. Not failures,
# not infra -- reported separately so a flaky terminal is visible without contaminating
# either tally. See run_test.sh's exit 4.
declare -a TERMINAL_ANOMALIES=()
REFORMAT_FAILED=false
CARD_LEFT_DIRTY=false
CARD_IS_FRESH=false        # true = nothing has touched the card since the last format
CARD_AUDITED=false         # true = the last audit read the card as it is now (AUDIT_PASSED says how it found it)
AUDIT_PASSED=false
PREFLIGHT_FSCK_FAIL=false  # the incoming check was not clean (lib_verdict.sh reads it by this name)
CLOSING_AUDIT_FAIL=false
CLOSING_AUDIT_NOTE=""      # what the verdict says of the card's end state, when it is not a closing audit run here
FORMAT_SUITE_PASSED=false  # true once SD_RT_format_tests ran and passed in this sweep

# --- Preflight: identify the card; under --no-reformat, audit its INCOMING state ----
# Identify is fatal (no card, no run). With the baseline reformat (the default) the
# incoming card is not checked: the format rewrites everything a check would read.
# Under --no-reformat the card keeps its contents, so a read-only audit reads them;
# what it finds is informational.
if ! _card_gate; then
    exit 20
fi
if [[ "$PREFLIGHT" == true ]]; then
    if ! _identify_card; then
        exit 1
    fi
    if [[ "$REFORMAT" != true ]]; then
        if ! _run_audit "incoming (read-only)"; then
            PREFLIGHT_FSCK_FAIL=true
            echo -e "              ${YELLOW}incoming card not clean — informational only (--no-reformat:${NC}"
            echo -e "              ${YELLOW}no baseline reformat will run; suites must self-establish).${NC}"
        fi
    fi
    echo ""
fi

# Establish a known-clean FAT32 baseline before the first suite. Also applies
# to a --from resume: suites self-establish their own fixtures, so a clean card
# is the correct starting state. Use --no-reformat to preserve card contents.
if [[ "$REFORMAT" == true ]]; then
    baseline_rc=0
    _reformat_card "baseline (clean FAT32)" || baseline_rc=$?
    if [[ $baseline_rc -ne 0 ]]; then
        [[ $baseline_rc -eq 20 ]] && exit 20
        exit 1
    fi
    CARD_IS_FRESH=true
    echo ""
fi

# --- Baton heartbeat -----------------------------------------------------------
# A heartbeat is wanted while a side holds the hand-off token. Nothing else can emit
# one during a sweep: every caller is blocked in this script for its whole duration, so
# the only thing that can report liveness from inside a long run is the long run itself.
#
# Beats once per suite. A sweep is the longest blocking call in the workflow, and a
# per-suite beat is real progress ("suite 12 of 28"), not a synthetic tick.
#
# No-op unless BATON_FILE is exported AND the token already exists -- this script
# never creates custody, it only reports liveness for custody someone else took.
# Never fails the sweep: a heartbeat problem is not a test result.
# NOT-CONFIGURED and REFUSED are different states wearing the same silence, and the
# second one is the failure the heartbeat exists to prevent. baton.sh refuses a beat from
# a non-holder (correct -- beating for a token you do not hold forges liveness for the
# side that does), but swallowing that refusal means "forgot to `hold` first" reads
# exactly like "no token configured", and the sweep runs with ZERO heartbeats while nothing
# says so. Warn ONCE; never fail --
# a heartbeat problem is still not a test result.
# The beat itself lives in lib_baton.sh, shared with run_test.sh (which beats during a run).
if . "$SCRIPT_DIR/lib_baton.sh"; then
    _baton_beat() { baton_beat "$@"; }
    if declare -F baton_check_configured >/dev/null; then baton_check_configured; fi
else
    echo -e "${YELLOW}  ⚠ baton: cannot source $SCRIPT_DIR/lib_baton.sh -- this sweep will emit NO heartbeats.${NC}"
    _baton_beat() { return 0; }
fi

for i in "${!SUITES[@]}"; do
    if [[ $i -lt $START_INDEX ]]; then
        continue
    fi

    entry="${SUITES[$i]}"
    FILE="${entry%%:*}"
    TIMEOUT=$(( ${entry##*:} * SUITE_TIMEOUT_SCALE ))
    BASENAME="${FILE%.spin2}"
    SUITES_RUN=$((SUITES_RUN + 1))
    SUITE_NUM=$((i + 1))

    _baton_beat "regression sweep: suite ${SUITE_NUM} of ${TOTAL_SUITES} (${BASENAME})"

    # Suites that require a guaranteed-clean card going in. Skipped when the
    # card was just formatted and nothing has run since (avoids a double format
    # at the head of a --from resume).
    if [[ "$REFORMAT" == true && "$CARD_IS_FRESH" == false ]] && \
       { [[ "$CLEAN_EACH" == true ]] || _in_list "$BASENAME" "${REFORMAT_BEFORE[@]}"; }; then
        if ! _reformat_card "before $BASENAME"; then
            REFORMAT_FAILED=true
            break
        fi
    fi

    CARD_IS_FRESH=false
    CARD_AUDITED=false
    START_TIME=$(date +%s)

    # Snapshot this suite's existing logs BEFORE the run. The parse below must read a
    # log THIS run produced -- see the block at LATEST_LOG for why `ls -t` alone was a
    # false-green generator. Set difference, not timestamps: it cannot be fooled by
    # filesystem granularity, and it states the actual requirement.
    _PRE_LOGS=$(ls "$LOG_DIR/${BASENAME}_"*.log 2>/dev/null | sort)

    # Run the test via run_test.sh.
    # run_test.sh exit 2 == download/serial failure: the binary never reached the
    # P2, so the suite did not execute. That is an INFRASTRUCTURE fault (the known
    # USB checksum transient), not a test result — retry it once
    # before believing it. Exit 3 (timeout) is NOT retried: a hang can be a real
    # driver defect and must not be papered over.
    RETRIED=false
    FIRST_ATTEMPT_LOG=""
    FIRST_ATTEMPT_CAUSE=""
    set +e
    _rt "$REGTEST_DIR/$FILE" "$EXTERNAL_FLAG $STACK_FLAG $(_set_defs "$FILE")" -t "$TIMEOUT" > /dev/null 2>&1
    RUN_EXIT=$?
    # Only a genuine no-show is worth a retry. Exit 4 or 5 means it ran; re-running it would
    # spend a minute of hardware time re-proving something already in the log.
    #
    # The first attempt's log is kept and named: a partial run left evidence (how far it got,
    # what it printed), and the retry's log would otherwise be the only one the row points at.
    #
    # Only a run that never downloaded is retried (no log, or a download that never completed). A
    # partial run -- it downloaded, started, and stopped short of END_SESSION -- is a result: a green
    # retry would hide the death, so it is scored as a failure with its cause and run once.
    if [[ $RUN_EXIT -eq 2 ]]; then
        FIRST_ATTEMPT_LOG=$(comm -13 <(echo "$_PRE_LOGS") <(ls "$LOG_DIR/${BASENAME}_"*.log 2>/dev/null | sort) | grep -v '^$' | tail -1)
        FIRST_ATTEMPT_CAUSE="$(rv_exit2_cause "$FIRST_ATTEMPT_LOG")"
        if [[ "$FIRST_ATTEMPT_CAUSE" != "partial-run" ]]; then
            RETRIED=true
            _rt "$REGTEST_DIR/$FILE" "$EXTERNAL_FLAG $STACK_FLAG $(_set_defs "$FILE")" -t "$TIMEOUT" > /dev/null 2>&1
            RUN_EXIT=$?
        fi
    fi
    set -e

    END_TIME=$(date +%s)
    ELAPSED=$((END_TIME - START_TIME))

    # *** DO NOT REVERT THIS TO `ls -t ... | head -1`. ***
    # That picks the newest log whose NAME matches the suite, across ALL history in
    # the log directory -- nothing binds it to the current run. On a genuine download
    # failure no new log is written, so it returns a PREVIOUS RUN'S log, the parse succeeds
    # against stale content, and that old run's passes are added to TOTAL_PASS. The row
    # prints an honest `- -` while the TOTAL silently reads FULL. An incomplete parade
    # could then print exactly the expected total, and the only line contradicting it
    # would sit further down. That is a certification instrument structurally unable to
    # report the illness it exists to catch.
    _POST_LOGS=$(ls "$LOG_DIR/${BASENAME}_"*.log 2>/dev/null | sort)
    LATEST_LOG=$(comm -13 <(echo "$_PRE_LOGS") <(echo "$_POST_LOGS") | grep -v '^$' | tail -1)

    # Score the suite from THIS run's log: counts, totals or per-test lines, BAD TEST COUNTS,
    # hang kind, and the ok / fail / infra outcome with its reason (rr_score_suite in
    # lib_verdict.sh). Sets CLEAN_LOG, which the watermark capture below reads.
    rr_score_suite "$LATEST_LOG" "$RUN_EXIT" "$BASENAME"
    if [[ "$RR_TERMINAL_ANOMALY" == true ]]; then
        TERMINAL_ANOMALIES+=("$BASENAME")
    fi
    if [[ -n "$RR_HANG_LINE" ]]; then
        HANG_LINES+=("$RR_HANG_LINE")
    fi
    if [[ -n "$RR_NOT_RUN_LINE" ]]; then
        NOT_RUN_LINES+=("$RR_NOT_RUN_LINE")
    fi
    if [[ -n "$RR_UNDECLARED_LINE" ]]; then
        UNDECLARED_LINES+=("$RR_UNDECLARED_LINE")
    fi
    if [[ -n "$RR_UNJUDGED_LINE" ]]; then UNJUDGED_LINES+=("$RR_UNJUDGED_LINE"); fi
    # Kept apart from the row's reason, which an audit below may extend.
    SUITE_NOT_RUN_NOTE="${RR_NOT_RUN_NOTE:+  [$RR_NOT_RUN_NOTE]}"
    if [[ -n "$RR_UNDECLARED_LINE" ]]; then
        SUITE_NOT_RUN_NOTE="${SUITE_NOT_RUN_NOTE}  [undeclared]"
    fi
    # A hang or a timeout in a suite that plants damage: the damage is still on the card.
    PLANTED_HANG=false
    if _in_list "$BASENAME" "${PLANTS_DAMAGE[@]}" && [[ -n "$HANG_SIG" || "$RUN_EXIT" -eq 3 ]]; then
        PLANTED_HANG=true
        PLANTED_WHY="${HANG_SIG:+HANG ${HANG_SIG%% last_*}}"
        PLANTED_WHY="${PLANTED_WHY:-timeout}"
    fi

    # A suite that ended without reaching END_SESSION -- a timeout or silence stop (exit 3, or a hang
    # signature), or a run that downloaded and started and was killed short of its end (exit 2, a
    # partial run) -- may owe the card sectors it had printed and not yet written back. They are
    # written back here, before the closing audit and any reformat, so both see the restored card.
    RESTORE_ENDED=false
    if [[ "$RUN_EXIT" -eq 3 || -n "$HANG_SIG" ]]; then
        RESTORE_ENDED=true
    elif [[ "$RUN_EXIT" -eq 2 && -n "$LATEST_LOG" && "$(rv_exit2_cause "$LATEST_LOG")" == "partial-run" ]]; then
        RESTORE_ENDED=true
    fi
    if [[ "$RESTORE_ENDED" == true ]]; then
        _replay_restores "$LATEST_LOG" "$BASENAME" || true
    fi

    # Capture the per-suite worker-stack watermark line (emitted by isp_rt_utilities
    # beside the totals). Absence is NOT a failure here — a suite that died before its
    # totals is already scored by the no-summary rule; "-" just marks the missing datum.
    #
    # *** COLLECTED ON EVERY SWEEP, NOT JUST --stack-report. *** The
    # driver-driving suites name SD_INCLUDE_STACK_CHECK, so an ordinary sweep emits a
    # watermark and discarding it would waste it. The two builds answer different questions
    # and both are worth having: --stack-report enlarges the worker stack and measures
    # PEAK DEMAND (the sizing input), while an ordinary sweep measures CLOSEST APPROACH TO
    # THE SHIPPING LIMIT -- which is the number that says whether what we ship has room.
    # Capturing it costs one grep of a log already in memory.
    SUITE_STACK="-"
    if [[ -n "$LATEST_LOG" ]]; then
        # Single contract point for BOTH line forms the framework emits (numeric and
        # n/a) -- see reportStackWatermark in isp_rt_utilities.spin2.
        # *** ANCHOR ON THE LEADING "* ". *** Two watermark lines now exist and one is a
        # SUBSTRING of the other: "* STACK WATERMARK: ..." (worker cog) and
        # "* SUITE STACK WATERMARK: ..." (the cog the test body runs on). An unanchored
        # match finds both, tail -1 takes whichever came last, and the sweep would report
        # a suite-cog depth against the driver's stack size without any sign of the swap.
        WM_LINE=$(echo "$CLEAN_LOG" | grep -aE "\* STACK WATERMARK: (n/a|[0-9_]+) of [0-9_]+" | tail -1)
        if [[ "$WM_LINE" =~ \*\ STACK\ WATERMARK:\ (n/a|[0-9_]+)\ of\ ([0-9_]+) ]]; then
            WM_USED=$(_ungroup "${BASH_REMATCH[1]}")
            WM_SIZE=$(_ungroup "${BASH_REMATCH[2]}")
            SUITE_STACK="${WM_USED}/${WM_SIZE}"
            if [[ "$WM_USED" != "n/a" ]] && (( WM_USED > STACK_MAX )); then
                STACK_MAX=$WM_USED
                STACK_MAX_SUITE="$BASENAME"
                STACK_MAX_SIZE=$WM_SIZE
            fi
        fi
    fi
    # A suite that declares it has no driver (rv_suite_declares_no_worker reads its own
    # ShowTestEndCounts(0, 0)) can only read "-"; it is marked "none" so the withhold rule below
    # does not take it for a suite that collapsed before reporting.
    if [[ "$SUITE_STACK" == "-" ]] && rv_suite_declares_no_worker "$REGTEST_DIR/$FILE"; then
        SUITE_STACK="none"
    fi
    RESULT_STACK+=("$SUITE_STACK")

    # The suite cog's own stack -- the one the TEST BODY runs on. A suite running on
    # cog 0 would have a stack belonging to the interpreter, with no guard: a test that
    # ran off the end of it would corrupt whatever lay beyond and produce no signal at all.
    SUITE_COG_STACK="-"
    if [[ -n "$LATEST_LOG" ]]; then
        SWM_LINE=$(echo "$CLEAN_LOG" | grep -aE "SUITE STACK WATERMARK: [0-9_]+ of [0-9_]+" | tail -1)
        if [[ "$SWM_LINE" =~ SUITE\ STACK\ WATERMARK:\ ([0-9_]+)\ of\ ([0-9_]+) ]]; then
            SWM_USED=$(_ungroup "${BASH_REMATCH[1]}")
            SWM_SIZE=$(_ungroup "${BASH_REMATCH[2]}")
            SUITE_COG_STACK="${SWM_USED}/${SWM_SIZE}"
            if (( SWM_USED > SUITE_STACK_MAX )); then
                SUITE_STACK_MAX=$SWM_USED
                SUITE_STACK_MAX_SUITE="$BASENAME"
                SUITE_STACK_MAX_SIZE=$SWM_SIZE
            fi
        fi
    fi
    RESULT_SUITE_STACK+=("$SUITE_COG_STACK")

    # The card as this suite left it, before anything reformats it. A suite that passed every
    # test but left a damaged card has failed: the audit's findings are charged to it.
    if [[ "$AUDIT_EACH" == true && "$SUITE_STATE" != "infra" ]]; then
        AUDIT_PASSED=true
        if ! _run_audit "after $BASENAME (read-only)"; then
            AUDIT_PASSED=false
            SUITE_STATE="fail"
            if [[ -n "$AUDIT_OUTCOME" ]]; then
                AUDIT_REASON="card audit ${AUDIT_OUTCOME}, no summary; ${AUDIT_LOG:-no log}"
            else
                AUDIT_REASON="card audit: ${AUDIT_ERRORS:-?} errors, ${AUDIT_REPAIRS:-?} repairs needed, ${AUDIT_WARNINGS:-?} warnings, header ${AUDIT_FAIL:-?} fail; ${AUDIT_LOG:-no log}"
            fi
            SUITE_REASON="${SUITE_REASON:+$SUITE_REASON; }$AUDIT_REASON"
            AUDIT_FAILED_SUITES+=("$BASENAME")
        fi
        # A reading of the card as it is now, clean or not, when the audit produced a summary; one that did not
        # run, or stopped short, read nothing.
        if [[ -z "$AUDIT_OUTCOME" ]]; then
            CARD_AUDITED=true
            CARD_AUDITED_BY="$BASENAME"
        fi
    fi

    # A format suite that passed in this sweep certified the formatter whose volume a final reformat leaves.
    if [[ "$BASENAME" == "SD_RT_format_tests" && "$SUITE_STATE" == "ok" ]]; then
        FORMAT_SUITE_PASSED=true
    fi

    # Store results
    RESULT_NAMES+=("$BASENAME")
    RESULT_PASS+=("$SUITE_PASS")
    RESULT_FAIL+=("$SUITE_FAIL")
    RESULT_TIME+=("$ELAPSED")
    RESULT_STATE+=("$SUITE_STATE")
    RESULT_REASON+=("$SUITE_REASON")
    # Counts accumulate ONLY from a suite that actually produced a result. This used to
    # sit outside the classification and ran for `infra` too, which is the second half of
    # the false-green above: a suite that never executed could still add counts. Elapsed
    # time always accumulates -- the wall clock was really spent.
    if [[ "$SUITE_STATE" != "infra" ]]; then
        TOTAL_PASS=$((TOTAL_PASS + SUITE_PASS))
        TOTAL_FAIL=$((TOTAL_FAIL + SUITE_FAIL))
    fi
    TOTAL_TIME=$((TOTAL_TIME + ELAPSED))

    RETRY_NOTE=""
    if [[ "$RETRIED" == true ]]; then
        RETRY_NOTE="  (retried; first attempt exit 2, ${FIRST_ATTEMPT_CAUSE}${FIRST_ATTEMPT_LOG:+, log ${FIRST_ATTEMPT_LOG}})"
    fi
    RESULT_MD5+=("${RR_BINARY_MD5:-unrecorded}")

    # Print progress line
    case "$SUITE_STATE" in
        infra)
            printf "  ${YELLOW}[%2d/%d] %-38s   INFRA — suite did not execute (%s)  [%3ds]%s${NC}\n" \
                "$SUITE_NUM" "$TOTAL_SUITES" "$BASENAME" "${RR_INFRA_CAUSE:-unknown}" "$ELAPSED" "$RETRY_NOTE"
            INFRA_SUITES+=("$BASENAME — ${RR_INFRA_CAUSE:-unknown}${LATEST_LOG:+, log ${LATEST_LOG}}${FIRST_ATTEMPT_LOG:+, first attempt log ${FIRST_ATTEMPT_LOG}}")
            ;;
        fail)
            printf "  ${RED}[%2d/%d] %-38s %4d pass, %3d fail  [%3ds]%s%s%s${NC}\n" \
                "$SUITE_NUM" "$TOTAL_SUITES" "$BASENAME" "$SUITE_PASS" "$SUITE_FAIL" "$ELAPSED" "$RETRY_NOTE" \
                "$SUITE_NOT_RUN_NOTE" "${SUITE_REASON:+  ($SUITE_REASON)}"
            FAILED_SUITE="$BASENAME"
            FAILED_SUITES+=("$BASENAME")
            ;;
        *)
            printf "  ${GREEN}[%2d/%d]${NC} %-38s %4d pass, %3d fail  [%3ds]%s%s\n" \
                "$SUITE_NUM" "$TOTAL_SUITES" "$BASENAME" "$SUITE_PASS" "$SUITE_FAIL" "$ELAPSED" "$RETRY_NOTE" \
                "$SUITE_NOT_RUN_NOTE"
            ;;
    esac

    # --stop-on-failure: halt here and preserve the on-card evidence that
    # explains the failure (deliberately NO reformat).
    if [[ "$SUITE_STATE" != "ok" && "$STOP_ON_FAILURE" == true ]]; then
        if _in_list "$BASENAME" "${REFORMAT_AFTER[@]}" || [[ "$PLANTED_HANG" == true ]]; then
            CARD_LEFT_DIRTY=true
        fi
        break
    fi

    # A suite that plants damage hung or timed out, so the damage it planted is still on the
    # card and nothing on the card side can put it back: reformat before the next suite,
    # whatever --clean-each says, and say so. The reformat below for REFORMAT_AFTER then has
    # nothing left to do.
    if [[ "$REFORMAT" == true && "$PLANTED_HANG" == true ]]; then
        echo -e "  ${YELLOW}$BASENAME ended in ${PLANTED_WHY} with the damage it plants still on the card — reformatting before the next suite${NC}"
        if ! _reformat_card "after $BASENAME (${PLANTED_WHY})"; then
            REFORMAT_FAILED=true
            break
        fi
        PLANTED_REFORMATS+=("$BASENAME (${PLANTED_WHY})")
        CARD_IS_FRESH=true
        CARD_AUDITED=false
    elif [[ "$PLANTED_HANG" == true ]]; then
        echo -e "  ${YELLOW}$BASENAME ended in ${PLANTED_WHY} with the damage it plants still on the card — NOT reformatted (--no-reformat); later suites run on it${NC}"
    fi

    # Default (continue) mode: return the card to a clean baseline after a
    # destructive suite that did NOT end ok. A GREEN
    # destructive run leaves a healthy card — its own pass plus the closing
    # audit prove it — so the redundant format is skipped. A failing one still
    # reformats, because the run has to keep going and a damaged card would
    # cascade the failure into every suite after it. Forensics on a failed
    # destructive suite need --stop-on-failure.
    if [[ "$REFORMAT" == true && "$SUITE_STATE" != "ok" && "$PLANTED_HANG" != true ]] && _in_list "$BASENAME" "${REFORMAT_AFTER[@]}"; then
        if ! _reformat_card "after $BASENAME"; then
            REFORMAT_FAILED=true
            break
        fi
        CARD_IS_FRESH=true
        CARD_AUDITED=false
    fi

    # A suite that ended in any state other than pass may have left debris that the next
    # suite would be charged with. Reformat before it, on a line of its own, unless a
    # reformat above already did.
    if [[ "$REFORMAT" == true && "$SUITE_STATE" != "ok" && "$CARD_IS_FRESH" != true ]]; then
        echo -e "  ${YELLOW}$BASENAME did not pass — reformatting the card before the next suite${NC}"
        if ! _reformat_card "after a red suite ($BASENAME)"; then
            REFORMAT_FAILED=true
            break
        fi
        CARD_IS_FRESH=true
        CARD_AUDITED=false
    fi
done

# --- Closing audit: prove the sweep leaves the card healthy -------------------
# Skipped when a reformat failed (card state unknown, audit would be meaningless)
# or when --stop-on-failure deliberately preserved a damaged card for inspection.
# The card's last reading is the closing one (PREFLIGHT / CLOSING AUDIT in the header): the
# audit after the last suite, when nothing touched the card after it, is not run again; a card
# the reformat after the last suite left as a fresh volume is not audited when the format suite
# passed in this sweep (that reformat follows only a failed suite, so such a sweep's verdict is
# already a failure and prints no card-health line); otherwise it is.
if [[ "$PREFLIGHT" == true && "$REFORMAT_FAILED" == false && "$CARD_LEFT_DIRTY" == false ]]; then
    echo ""
    if [[ "$CARD_IS_FRESH" == true && "$FORMAT_SUITE_PASSED" == true ]]; then
        printf "  ${CYAN}[audit]${NC}     %-36s %s\n" "closing" "not run: the card is the fresh volume the last reformat wrote, and the format suite passed in this sweep"
    elif [[ "$CARD_AUDITED" == true ]]; then
        printf "  ${CYAN}[audit]${NC}     %-36s %s\n" "closing" "the audit after ${CARD_AUDITED_BY} (${AUDIT_LOG}); nothing touched the card after it"
        if [[ "$AUDIT_PASSED" == true ]]; then
            CLOSING_AUDIT_NOTE="the audit after ${CARD_AUDITED_BY}, the last reading of the card, is clean"
        else
            CLOSING_AUDIT_FAIL=true
        fi
    elif ! _run_audit "closing (read-only)"; then
        CLOSING_AUDIT_FAIL=true
    fi
fi

# --- Summary Table ---
echo ""
echo -e "${BOLD}============================================================${NC}"
echo -e "${BOLD}  Regression Results${NC}"
echo -e "${BOLD}============================================================${NC}"
printf "  %-4s %-38s %5s %5s %5s\n" "#" "Suite" "Pass" "Fail" "Time"
printf "  %-4s %-38s %5s %5s %5s\n" "--" "--------------------------------------" "----" "----" "----"

for j in "${!RESULT_NAMES[@]}"; do
    IDX=$((START_INDEX + j + 1))
    case "${RESULT_STATE[$j]}" in
        infra)
            printf "  ${YELLOW}%2d  %-38s %5s %5s %4ds  INFRA${NC}\n" \
                "$IDX" "${RESULT_NAMES[$j]}" "-" "-" "${RESULT_TIME[$j]}"
            ;;
        fail)
            printf "  ${RED}%2d  %-38s %5d %5d %4ds%s${NC}\n" \
                "$IDX" "${RESULT_NAMES[$j]}" "${RESULT_PASS[$j]}" "${RESULT_FAIL[$j]}" "${RESULT_TIME[$j]}" \
                "${RESULT_REASON[$j]:+  (${RESULT_REASON[$j]})}"
            ;;
        *)
            printf "  %2d  %-38s %5d %5d %4ds\n" \
                "$IDX" "${RESULT_NAMES[$j]}" "${RESULT_PASS[$j]}" "${RESULT_FAIL[$j]}" "${RESULT_TIME[$j]}"
            ;;
    esac
done

printf "  %-4s %-38s %5s %5s %5s\n" "--" "--------------------------------------" "----" "----" "----"
printf "  %-4s %-38s %5d %5d %4ds\n" "" "TOTAL" "$TOTAL_PASS" "$TOTAL_FAIL" "$TOTAL_TIME"
if [[ $REFORMAT_COUNT -gt 0 ]]; then
    printf "  %-4s %-38s %5s %5s %4ds\n" "" "card reformats (${REFORMAT_COUNT})" "" "" "$REFORMAT_TIME"
fi
echo ""

# --- Stack watermarks -----------------------------------------------------------
# Printed on every sweep. What the numbers MEAN depends on the build, and the two
# readings must not be confused:
#
#   --stack-report   the worker stack is ENLARGED, so the watermark is PEAK DEMAND.
#                    This is the release-sizing input, and only this one is. The
#                    sizing formula and its application rules live at the STACK_SIZE
#                    CON in the driver -- the arithmetic below implements it; change
#                    them together.
#
#   ordinary sweep   the worker stack is the SHIPPING size, so the watermark is the
#                    CLOSEST APPROACH TO THE SHIPPING LIMIT. It is bounded above by
#                    STACK_SIZE by construction -- a suite that wanted more would trip
#                    the guard rather than report a larger number -- so it is a safety
#                    margin, NOT a sizing input, and the suggestion is withheld.
if [[ ${#RESULT_NAMES[@]} -gt 0 ]]; then
    if [[ "$STACK_REPORT" == true ]]; then
        echo -e "${BOLD}  Worker-stack watermarks (measurement build -- enlarged stack)${NC}"
    else
        echo -e "${BOLD}  Worker-stack watermarks (shipping stack)${NC}"
    fi
    printf "  %-4s %-38s %-22s %s\n" "#" "Suite" "Worker cog (longs)" "Suite cog (longs)"
    for j in "${!RESULT_NAMES[@]}"; do
        IDX=$((START_INDEX + j + 1))
        printf "  %2d  %-38s %-22s %s\n" "$IDX" "${RESULT_NAMES[$j]}" "${RESULT_STACK[$j]}" "${RESULT_SUITE_STACK[$j]:--}"
    done
    if [[ $STACK_MAX -gt 0 ]]; then
        echo ""
        if [[ "$STACK_REPORT" == true ]]; then
            SUGGESTED=$(( ((STACK_MAX + 32 + 15) / 16) * 16 ))
            echo -e "  Max watermark: ${BOLD}${STACK_MAX}${NC} of ${STACK_MAX_SIZE} longs (${STACK_MAX_SUITE})"

            # ⛔⛔ THE SUGGESTION IS WITHHELD RATHER THAN QUALIFIED, AND HERE IS WHY.
            # A sweep in which several suites collapse and report no watermark at all could
            # print "Suggested release STACK_SIZE: 176" -- with SD_RT_crc_validation_tests,
            # which carries the deepest chain, among the missing. 176 would be BELOW the
            # value already in the tree, and below a figure already measured. An "apply only
            # after a full green sweep" caveat printed underneath it may hold, but a
            # number is adopted far more readily than a caveat is obeyed, and a suggestion
            # that can be lower than what is known to be needed is a trap rather than an
            # instrument. A max over an incomplete set is a FLOOR, not a maximum.
            # A "none" (a suite that declares no driver) has no watermark to give, so it is not
            # missing; it is named on the report so the reader sees it was left out and why.
            MISSING_WM=0
            NO_WORKER_NAMES=""
            for j in "${!RESULT_STACK[@]}"; do
                [[ "${RESULT_STACK[$j]}" == "-" ]] && MISSING_WM=$((MISSING_WM + 1))
                [[ "${RESULT_STACK[$j]}" == "none" ]] && NO_WORKER_NAMES="${NO_WORKER_NAMES}${NO_WORKER_NAMES:+, }${RESULT_NAMES[$j]}"
            done
            if [[ -n "$NO_WORKER_NAMES" ]]; then
                echo    "  Not counted (the suite declares no driver, ShowTestEndCounts(0, 0)): ${NO_WORKER_NAMES}"
            fi
            # ⚠ STRIP THE TRAILING COMMENT BEFORE READING THE NUMBER. The shipping line is
            # `STACK_SIZE = 192   ' 192 longs = 768 bytes (CERTIFIED: ...)` -- a naive number
            # grab returns "192 768" and every later arithmetic test then dies with a syntax
            # error, which in a `[[ ]]` is silent enough to be missed.
            CURRENT_SS=$(grep -A2 '^#else' "$SCRIPT_DIR/../src/micro_sd_fat32_fs.spin2" 2>/dev/null \
                         | grep -m1 'STACK_SIZE' | sed "s/'.*//" \
                         | grep -oE '=[[:space:]]*[0-9_]+' | tr -d '=[:space:]_')

            if [[ $MISSING_WM -gt 0 ]]; then
                echo -e "  ${RED}Suggested release STACK_SIZE: WITHHELD -- ${MISSING_WM} suite(s) reported no watermark.${NC}"
                echo -e "  ${RED}A maximum over an incomplete set is a FLOOR. Suites that did not report:${NC}"
                for j in "${!RESULT_STACK[@]}"; do
                    [[ "${RESULT_STACK[$j]}" == "-" ]] && echo "        ${RESULT_NAMES[$j]}"
                done
                echo    "        The deepest chain has historically been SD_RT_crc_validation_tests."
            elif [[ -n "$CURRENT_SS" && $SUGGESTED -lt $CURRENT_SS ]]; then
                echo -e "  ${RED}Suggested release STACK_SIZE: WITHHELD -- the formula yields ${SUGGESTED},${NC}"
                echo -e "  ${RED}which is BELOW the ${CURRENT_SS} currently in the driver. Shrinking a stack needs${NC}"
                echo -e "  ${RED}a deliberate decision against the history at the STACK_SIZE CON, not a sweep${NC}"
                echo -e "  ${RED}that happened to go shallower. That constant has fallen below its own rule twice.${NC}"
            else
                echo -e "  Suggested release STACK_SIZE: ${BOLD}${SUGGESTED}${NC} (max + 32, rounded up to multiple of 16)"
                echo -e "  ${YELLOW}Apply ONLY after a FULL green sweep; annotate with sweep date + card serial.${NC}"
            fi
        else
            echo -e "  Deepest approach: ${BOLD}${STACK_MAX}${NC} of ${STACK_MAX_SIZE} longs (${STACK_MAX_SUITE}), ${BOLD}$((STACK_MAX_SIZE - STACK_MAX))${NC} longs spare"
            echo -e "  ${YELLOW}Shipping-stack reading -- a safety margin, not a sizing input. Re-run with --stack-report to size.${NC}"
        fi
    fi
    if [[ $SUITE_STACK_MAX -gt 0 ]]; then
        echo -e "  Deepest suite cog: ${BOLD}${SUITE_STACK_MAX}${NC} of ${SUITE_STACK_MAX_SIZE} longs (${SUITE_STACK_MAX_SUITE}), ${BOLD}$((SUITE_STACK_MAX_SIZE - SUITE_STACK_MAX))${NC} longs spare"
        echo -e "  ${YELLOW}SUITE_STACK_LONGS starts generous on purpose. Size it DOWN from these numbers once a full sweep has reported them -- never up from a guess.${NC}"
    else
        echo ""
        echo -e "  ${YELLOW}No watermark lines captured — no suite reached its totals line.${NC}"
    fi
    echo ""
fi

# --- Binaries -------------------------------------------------------------------
# The md5 of the image each suite was downloaded from, as run_test.sh recorded it in that suite's
# own log: the transcript can then say which binary produced a result, and two sweeps can be
# told apart by the builds they ran, not only by the tree they were started on.
if [[ ${#RESULT_NAMES[@]} -gt 0 ]]; then
    echo -e "${BOLD}  Binaries (md5 of the image downloaded; \"unrecorded\" = the log carries none)${NC}"
    for j in "${!RESULT_NAMES[@]}"; do
        IDX=$((START_INDEX + j + 1))
        printf "  %2d  %-38s %s\n" "$IDX" "${RESULT_NAMES[$j]}" "${RESULT_MD5[$j]:-unrecorded}"
    done
    echo -e "  Framework digest: ${FRAMEWORK_DIGEST} (${APPARATUS_STATE}: ${APPARATUS_NOTE})"
    echo ""
fi

# --- Restored sectors ---------------------------------------------------------
# What the restore replay wrote back, and what it could not. A sector not given back fails the
# sweep whatever the suites scored.
if [[ ${#RESTORE_DONE[@]} -gt 0 ]]; then
    echo -e "${BOLD}  Sectors written back after a suite ended early (each read back equal)${NC}"
    for j in "${!RESTORE_DONE[@]}"; do
        echo "    ${RESTORE_DONE[$j]}"
    done
    echo ""
fi
RESTORE_VERDICT_FAIL=false
if [[ ${#RESTORE_FAILURES[@]} -gt 0 ]]; then
    RESTORE_VERDICT_FAIL=true
    echo -e "  ${RED}SECTORS NOT GIVEN BACK (${#RESTORE_FAILURES[@]}) — the card holds what a suite left there:${NC}"
    for j in "${!RESTORE_FAILURES[@]}"; do
        echo -e "    ${RED}- ${RESTORE_FAILURES[$j]}${NC}"
    done
    echo ""
fi

# --- Verdict ------------------------------------------------------------------
# Anything short of "every suite ran and passed, and the card ends healthy" is a
# non-zero exit. Each condition is reported separately so the cause is explicit
# (rr_final_verdict in lib_verdict.sh, which check_runner_verdicts.sh also drives).
if ! rr_final_verdict; then
    exit 1
fi
if [[ "$RESTORE_VERDICT_FAIL" == true ]]; then
    echo -e "${RED}${#RESTORE_FAILURES[@]} sector set(s) not restored: exit 1${NC}"
    exit 1
fi
if [[ -n "$FLAGS_SET" && ${#ARM_OWED[@]} -gt 0 ]]; then
    echo -e "${RED}--flags ${FLAGS_SET}: ${#ARM_OWED[@]} feature suite(s) owed (listed above): exit 1${NC}"
    exit 1
fi
exit 0
