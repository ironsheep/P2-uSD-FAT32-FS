#!/bin/bash
#
# seed_campaign.sh - run the seeded-fault campaign on the bench: each mutation in
#                    seed_fault_expected.json against each suite it names, batched
#
# Usage (from tools/, or by absolute path; it finds its own tree):
#   ./seed_campaign.sh [--only NAME[,NAME...]] [--single] [--resume]     run the campaign (hardware)
#   ./seed_campaign.sh --manifest FILE --manifest-md5 HEX [--card PSN]... [--only ...] [--single] [--resume]
#                                                                run it from sealed binaries (hardware); --card names
#                                                                a card it may run on (8 hex digits), whose formatter
#                                                                the preflight then requires (a prebuild seals it)
#   ./seed_campaign.sh --prebuild DIR --seal-card PSN [--seal-card PSN]... [--only ...] [--single]
#                                                                seal its binaries (container, no hardware)
#   ./seed_campaign.sh --dry-run [--only ...] [--single] [--resume]       print the plan and every command
#   ./seed_campaign.sh --summary [--only ...] [--single]         summarise the plan's last campaign
#   ./seed_campaign.sh --selftest                                check the classifier chain, no hardware
#   --dry-run, --summary, --selftest and --prebuild are modes: two different ones are a usage error (exit 2).
#   --from is withdrawn (a usage error): a resume is --resume.
#
# SEALED BINARIES (tools/lib_seal.sh). The bench compiles nothing: the container prebuilds every binary the campaign
#   can download, and the bench downloads them.
#   --prebuild DIR   (container) for the plan of the --only and --single given: every suite of the plan from the live
#                    tree (the control is the first run's suite, and a resume begins with another run); each pair's
#                    suite from its mutation's tree, and each batch's suite from the batch's tree;
#                    and, because a batch member that is not KILLED runs again alone, every batch member's suite from
#                    its own tree. Each tree is built by seed_fault.py (its exit status read: a mutation it refuses is
#                    no tree, and NOT SEALED), its suite built through that tree's own run_test.sh --build-only (the
#                    tree's include paths, so the mutated driver is the one linked), the binary sealed with content
#                    seed=<the tree's edits>, and the tree removed. A mutant whose binary is its suite's live binary
#                    (the edit changed nothing the suite links) is REFUSED. The live formatter and identify for each
#                    --seal-card card are sealed through run_regression.sh --reformat-only --seal. The seal is
#                    re-checked at its close (the tree must still be the one its header records). One prebuild
#                    serves every --resume of the plan. Exit 0 every binary sealed; 1 a tree or a build failed, a
#                    mutant built the live binary, or the tree changed while sealing; 2 usage, a plan refusal, or a
#                    tree that cannot be sealed (uncommitted, staged or untracked changes in the seal scope).
#   --manifest FILE --manifest-md5 HEX
#                    (bench) every suite run is run_test.sh --download-only of its sealed binary with the row's md5
#                    and the manifest's, from tools/ (its log is written to tools/logs/), and every reformat is
#                    run_regression.sh --reformat-only --manifest FILE --manifest-md5 HEX. No tree is built. Before
#                    anything runs, the seal must pass lib_seal.sh's bench check (its md5 the one given, dirty=0, the
#                    single-driver gate, the tree's seal-scope commit with that scope clean; the seal scope holds
#                    tools/, so seed_fault_expected.json's edits are the sealed ones) and hold every run the plan
#                    can make -- the control, each pair, each batch, each batch member alone -- each binary its
#                    row's md5 and each mutant's another than its suite's live one, and the reformat's identify and
#                    a formatter (with --card, each named card's own); otherwise nothing runs (exit 2). A row gone or
#                    damaged after the preflight is a refusal too (REFUSED, the campaign stops). A download the seal refuses (run_test.sh exit 6)
#                    is never retried: the pair is recorded REFUSED and the campaign stops (exit 3).
#
# BATCHES. The pairs of one suite share one suite run when no two of them conflict: two conflict
#   when they edit the same file and either text contains the other's target, or when they name a
#   common must_fail title. The plan is a greedy colouring, most-conflicted first, at most 8 to a
#   batch; a pair with no partner runs alone as before. A batch's tree holds every member's edit
#   (seed_fault.py --batch); its one log is classified once per member, with that member's own
#   titles. A member that is not KILLED in its batch runs again alone after the batches, so a kill
#   another member's edit caused, or a crash it shared, is never the member's verdict. What a batch
#   KILLED gives up: the kill is in a build that carried other edits too. --single plans one run
#   per pair, the shape before batches. The batches are made from the --only selection alone, so
#   a resume plans the same batches, of the same trees, as the first start.
#
# WHAT A RESULT CLAIMS
#   One line per (mutation, suite) pair, with the verdict tools/seed_verdict.py gives that suite's
#   log when the suite ran against the mutated tree:
#     KILLED        every must_fail title of the pair failed
#     SURVIVED      at least one must_fail title passed against the wrong driver
#     INCONCLUSIVE  a title never started, or the suite did not run to its end
#   Plus four verdicts of the campaign's own:
#     NOT-BUILT      seed_fault.py refused to build the mutation's tree; nothing ran
#     VERDICT-ERROR  the classifier could not be run, its exit status and its VERDICT line
#                    disagree, or the log it was given names a different suite
#     STOPPED        the reformat before the pair failed; the campaign stopped there
#     REFUSED        the seal refused the pair's binary before the download (run_test.sh exit 6);
#                    the campaign stopped there. STOPPED and REFUSED are no verdict: a resume runs
#                    the pair, and neither replaces a verdict the pair already has
#
# WHAT IT DOES NOT MEASURE
#   - That a test is sound. KILLED says the titles failed against that edit, not that they
#     failed for the reason the edit introduced.
#   - The live driver. The control run (below) shows the setup can report SURVIVED for one
#     suite on the seated card; it certifies nothing.
#   - Pairs whose manifest entry has survivor_check instead of must_fail. They name no title,
#     so seed_verdict.py can say only INCONCLUSIVE of them, whatever happens; they are not run,
#     and the plan and the summary list them.
#   - Any card layout but the live formatter's own size-based choice, on the seated card.
#
# HOW IT RUNS. Every command is printed, verbatim, before it runs.
#   Preflight     python3 -I tools/seed_fault.py --check     (every target occurs exactly once)
#   The control   the first run still owed (at a first start, the plan's first), run against the
#                 UNMUTATED live tree on that run's suite and its first mutation's titles:
#                   (cd tools && ./run_regression.sh --reformat-only)
#                   (cd tools && ./run_test.sh ../src/regression-tests/<suite>.spin2 -t <timeout>)
#                   python3 -I tools/seed_verdict.py <mutation> <log> --run-exit <exit>
#                 Its expected verdict is SURVIVED: the live driver passes the titles. Any other
#                 verdict stops the campaign, because a setup that fails those titles on a correct
#                 driver would score every mutation KILLED.
#   Per mutation  remove tools/logs/seed/<name>/ if it is there (refused unless it is a real
#                 directory directly under tools/logs/seed/), then
#                   python3 -I tools/seed_fault.py <name>
#   Per suite     (cd tools && ./run_regression.sh --reformat-only)        the LIVE formatter
#                   (cd tools/logs/seed/<name>/tools && ./run_test.sh ../src/regression-tests/<suite>.spin2 -t <timeout>)
#                   python3 -I tools/seed_verdict.py <name> <log> --run-exit <exit>
#                 The timeout is the suite's own entry in run_regression.sh's roster, read from it.
#                 A run_test.sh exit 2 (the binary never reached the P2) is retried once, as
#                 run_regression.sh retries it; an exit 6 (the seal refused the binary) is not.
#                 A failed reformat stops the campaign.
#   Then          the tree is removed. After the last pair the card is reformatted once more by
#                 the live formatter, so the campaign never leaves it as a mutant left it.
#   With --manifest no tree is built or removed; the suite command is
#                   (cd tools && ./run_test.sh --download-only <seal>/<NNNN>/<suite>.bin --expect-md5 <md5>
#                    --manifest-md5 <manifest md5> -t <timeout>)
#                 and the reformat (cd tools && ./run_regression.sh --reformat-only --manifest FILE --manifest-md5 HEX).
#
# WHERE THINGS GO (all under tools/logs/seed-campaign/)
#   results.tsv     appended, one line per pair: mutation, suite, verdict, log, run_test.sh exit,
#                   kind (control or mutant), UTC time, the batch it ran in ("-" when alone), and the
#                   campaign's tag. Lines starting with # record each start ("# campaign") and each
#                   resume ("# resume"), with the tag and the campaign's identity.
#   logs/           each suite log, copied out of its tree before the tree is removed, with the
#                   classifier's report (.verdict.txt) and run_test.sh's console (.console.txt)
#   campaign_<stamp>.txt   the transcript of one invocation
#
# RESUMING. The results file is appended, never rewritten. A campaign's identity is the md5 of its
#   build (the last commit of the source scope and tools/), the driver's md5, the seeded-fault
#   manifest's md5, --only and --single; every start of it gets a tag, "<identity>-<stamp>".
#   A stopped campaign continues with --resume (and the same --only and --single): it continues
#   the LAST campaign of that identity (refused, exit 2, when there is none), runs the whole plan's
#   runs that have no verdict in it yet -- a single run whose pair has no line run alone, a batch
#   some member of which has no line from the batch -- and owes each member its batch did not KILL
#   that has no line run alone its run alone. A run with its verdict is never run again, so no
#   verdict is overwritten; a STOPPED or REFUSED line is no verdict. The control runs first in
#   every start and resume, on the suite of the first run still owed. The summary (at the end, and
#   --summary) reads that campaign's lines across every resume, keeps the LAST verdict of each pair,
#   and judges the whole plan: exit 0 only when every pair of it is KILLED.
#
# HEARTBEAT. When BATON_FILE (absolute) and BATON_HOLDER are exported and the token exists, the
#   campaign beats the baton before each reformat and each suite, the same way and through the
#   same call as run_regression.sh's _baton_beat. Unset is a deliberate silent no-op.
#
# THE TWO CONTROLS
#   --selftest (no hardware): the real seed_verdict.py and the real manifest, driven through this
#     script's own run, log-discovery, classify, results and summary functions, with a stub
#     run_test.sh writing synthetic logs. It must say KILLED, SURVIVED and INCONCLUSIVE where
#     each is due, must not pick up a log a previous run left, must refuse a log of another
#     suite and every unsafe tree path, and must read the same timeout as a grep of the roster.
#     It also holds the resume (the runs with verdicts skipped, the member owed its run alone, a
#     STOPPED line and another campaign's lines not taken, the last campaign of the identity
#     continued), the summary over one campaign, the mode and --from usage errors, and the sealed
#     path: a sealed run downloads the row of its tree, suite and edits with that row's md5 and the
#     manifest's and builds nothing; an exit 6 is not retried and its pair is REFUSED; a run with
#     no row is never started; a batch row for other edits is not taken; the manifest preflight
#     names every run the seal lacks, the reformat's binaries, and a mutant row that is the live
#     binary; and the prebuild (its seal and builds stubbed) refuses a mutation seed_fault.py
#     refuses and a mutant that builds the live binary.
#   The hardware control: the run described above, first in every campaign.
#
# Exit status:
#   0  every pair of the plan ran and was KILLED (and the control said SURVIVED)
#   1  the campaign ran to its end and some pair is not KILLED: the summary lists them
#   2  usage, an unreadable manifest or roster, or a plan or preflight refusal (with --manifest: a
#      seal that fails the bench check, or a run the seal has no binary for); --resume with no
#      campaign of this identity
#   3  stopped: the control did not say SURVIVED, a reformat failed, the seal refused a download,
#      or a tree path was refused
#   For --selftest: 0 every case behaved, 1 a case did not. For --dry-run: 0, or 2 on a refusal.
#   For --prebuild: see SEALED BINARIES above.
#
# Bash 3.2 clean (macOS /bin/bash): no mapfile, no associative arrays, no ${var,,}.

set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ "$(basename "$SCRIPT_DIR")" != "tools" ]]; then
    echo "seed_campaign.sh: this script must sit in the tree's tools/ directory" >&2
    exit 2
fi
TOOLS="$SCRIPT_DIR"
ROOT="$(cd "$TOOLS/.." && pwd)"
# The build id is the last commit touching the source-SHA scope (read from its one owner by
# lib_scope.sh) and tools/. An unreadable scope prints "unknown", never a stale-looking id.
. "$TOOLS/lib_scope.sh" || { echo "seed_campaign.sh: cannot source lib_scope.sh" >&2; exit 2; }
_build_id() {
    if scope_load "$ROOT"; then
        git -C "$ROOT" log --oneline -1 -- "${SOURCE_SCOPE[@]}" tools/ 2>/dev/null || echo unknown
    else
        echo unknown
    fi
}
MANIFEST="$TOOLS/seed_fault_expected.json"
ROSTER="$TOOLS/run_regression.sh"
SEED_BASE="$TOOLS/logs/seed"
CAMPAIGN_DIR="$TOOLS/logs/seed-campaign"
RESULTS="$CAMPAIGN_DIR/results.tsv"
NO_LOG="$CAMPAIGN_DIR/no-log-was-written"     # never created: the path seed_verdict.py is given when a run wrote no log

DRY_RUN=false
MODE=run
SINGLE=0
ONLY=""
RUN_EXIT=""
RUN_LOG=""
VERDICT=""
SEAL_MANIFEST=""   # --manifest: the seal the bench downloads from (MANIFEST is the seeded-fault manifest)
SEAL_MANIFEST_MD5="" # --manifest-md5: the md5 the sheet gives that seal's manifest
SEAL_DIR=""        # --prebuild: the seal the container builds into
SEAL_CARDS=()      # --prebuild: the PSNs whose formatter is sealed
RUN_CARDS=()       # --card: the cards the campaign may run on (a sealed run's preflight needs each one's formatter)
RESUME=0           # --resume: continue this plan's last campaign from its results
CAMPAIGN_TAG=""    # the campaign every results line of this invocation belongs to (field 9)
MODE_FLAG=""       # the mode option given; a second, different one is a usage error

usage() {
    sed -n '/^# Usage/,/^#$/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'
    exit 2
}
_mode() {   # _mode <mode> <option>
    if [[ -n "$MODE_FLAG" && "$MODE_FLAG" != "$2" ]]; then
        echo "seed_campaign.sh: $MODE_FLAG and $2 are two modes; give one" >&2
        exit 2
    fi
    MODE="$1"; MODE_FLAG="$2"
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --only)
            [[ -n "${2:-}" && "${2:-}" != -* ]] || { echo "seed_campaign.sh: --only needs a comma list of mutation names" >&2; exit 2; }
            ONLY="$2"; shift 2 ;;
        --from)
            echo "seed_campaign.sh: --from is withdrawn: a resume is --resume, which reads results.tsv and runs exactly the runs with no verdict yet" >&2
            exit 2 ;;
        --resume)   RESUME=1; shift ;;
        --single)   SINGLE=1; shift ;;
        --dry-run)  _mode dry "$1"; DRY_RUN=true; shift ;;
        --summary)  _mode summary "$1"; shift ;;
        --selftest) _mode selftest "$1"; shift ;;
        --manifest)
            [[ -n "${2:-}" && "${2:-}" != -* ]] || { echo "seed_campaign.sh: --manifest needs the seal's manifest.tsv" >&2; exit 2; }
            SEAL_MANIFEST="$2"; shift 2 ;;
        --manifest-md5)
            [[ "${2:-}" =~ ^[0-9a-fA-F]{32}$ ]] || { echo "seed_campaign.sh: --manifest-md5 needs the manifest's md5, 32 hex digits" >&2; exit 2; }
            SEAL_MANIFEST_MD5="$(printf '%s' "$2" | tr 'A-F' 'a-f')"; shift 2 ;;
        --prebuild)
            [[ -n "${2:-}" && "${2:-}" != -* ]] || { echo "seed_campaign.sh: --prebuild needs the seal directory" >&2; exit 2; }
            _mode prebuild "$1"; SEAL_DIR="$2"; shift 2 ;;
        --seal-card)
            [[ "${2:-}" =~ ^[0-9A-Fa-f]{8}$ ]] || { echo "seed_campaign.sh: --seal-card needs a PSN of 8 hex digits (0000_0F14 is 00000F14)" >&2; exit 2; }
            SEAL_CARDS+=("$2"); shift 2 ;;
        --card)
            [[ "${2:-}" =~ ^[0-9A-Fa-f]{8}$ ]] || { echo "seed_campaign.sh: --card needs a PSN of 8 hex digits (0000_0F14 is 00000F14)" >&2; exit 2; }
            RUN_CARDS+=("$(printf '%s' "$2" | tr 'a-f' 'A-F')"); shift 2 ;;
        -h|--help)  usage ;;
        *) echo "seed_campaign.sh: unknown option $1" >&2; usage ;;
    esac
done
if [[ "$MODE" == prebuild && ( -n "$SEAL_MANIFEST" || "$RESUME" == 1 ) ]]; then
    echo "seed_campaign.sh: --prebuild seals the plan of --only and --single; it takes no --manifest or --resume (a resume runs the same runs)" >&2
    exit 2
fi
if [[ "$RESUME" == 1 && "$MODE" != run && "$MODE" != dry ]]; then
    echo "seed_campaign.sh: --resume is for a run or a dry run" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" && -z "$SEAL_MANIFEST_MD5" ]]; then
    echo "seed_campaign.sh: --manifest needs --manifest-md5 <hex>, the sheet's md5 of the manifest" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST_MD5" && -z "$SEAL_MANIFEST" ]]; then
    echo "seed_campaign.sh: --manifest-md5 pins a --manifest, and none is given" >&2
    exit 2
fi
# A --card given to a prebuild is a card whose formatter it seals.
if [[ "$MODE" == prebuild ]]; then
    for c in ${RUN_CARDS[@]+"${RUN_CARDS[@]}"}; do SEAL_CARDS+=("$c"); done
fi
if [[ "$MODE" == prebuild && ${#SEAL_CARDS[@]} -eq 0 ]]; then
    echo "seed_campaign.sh: --prebuild needs --seal-card for each card the campaign may run on: every pair reformats the card" >&2
    exit 2
fi
if [[ ${#SEAL_CARDS[@]} -gt 0 && "$MODE" != prebuild ]]; then
    echo "seed_campaign.sh: --seal-card names a formatter to seal, and needs --prebuild" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" && ( "$MODE" == selftest || "$MODE" == summary ) ]]; then
    echo "seed_campaign.sh: --manifest is for a run or a dry run" >&2
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" || "$MODE" == prebuild || "$MODE" == selftest ]]; then
    . "$TOOLS/lib_seal.sh" || { echo "seed_campaign.sh: cannot source lib_seal.sh" >&2; exit 2; }
fi
if [[ -n "$SEAL_MANIFEST" && -f "$SEAL_MANIFEST" ]]; then
    SEAL_MANIFEST="$(cd "$(dirname "$SEAL_MANIFEST")" && pwd)/$(basename "$SEAL_MANIFEST")"
fi

# --- The plan ------------------------------------------------------------------------------
# P <n> <mutation> <suite> <timeout>   a pair to run, in manifest order
# S <mutation> <suite> <reason>        a pair not run, and why
# The timeout is the suite's entry "SD_RT_<name>.spin2:<secs>" in run_regression.sh, the same
# text that runner splits with ${entry##*:}.
PLAN_PY='
import json, re, sys
manifest_path, roster_path, only_arg, single_arg = sys.argv[1:5]
BATCH_CAP = 8
def fail(msg):
    sys.stderr.write("plan: %s\n" % msg)
    sys.exit(2)
try:
    with open(manifest_path, "rb") as handle:
        data = json.loads(handle.read().decode("utf-8"))
    with open(roster_path, "rb") as handle:
        roster_text = handle.read().decode("utf-8")
except (OSError, ValueError) as exc:
    fail("unreadable input: %s" % exc)
roster = {}
for suite, secs in re.findall(r"\"(SD_RT_[A-Za-z0-9_]+)\.spin2:([0-9]+)\"", roster_text):
    if roster.get(suite, secs) != secs:
        fail("the roster gives %s two timeouts" % suite)
    roster[suite] = secs
mutations = data.get("mutations", [])
names = [m.get("name", "") for m in mutations]
folded = {}
for name in names:
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$", name) or ".." in name:
        fail("mutation name %r cannot be a directory under tools/logs/seed/" % name)
    if name.lower() in folded:
        fail("mutation names %s and %s differ only in case, and the bench filesystem ignores case" % (folded[name.lower()], name))
    folded[name.lower()] = name
selected = names
if only_arg:
    wanted = [w for w in only_arg.split(",") if w]
    unknown = [w for w in wanted if w not in names]
    if unknown:
        fail("--only names no such mutation: %s" % ", ".join(unknown))
    selected = [n for n in names if n in wanted]
by_name = dict((m["name"], m) for m in mutations)
pairs = []
for name in selected:
    for suite, groups in by_name[name].get("suites", {}).items():
        if not re.match(r"^SD_RT_[A-Za-z0-9_]+$", suite):
            fail("mutation %s names a suite %r that is not a regression suite name" % (name, suite))
        must = groups.get("must_fail") or []
        if not must:
            reason = "survivor_check: it names no must_fail title, so every outcome is INCONCLUSIVE" \
                if "survivor_check" in groups else "it names no must_fail title"
            print("S\t%s\t%s\t%s" % (name, suite, reason))
            continue
        if suite not in roster:
            fail("%s (mutation %s) has no timeout in %s" % (suite, name, roster_path))
        pairs.append((name, suite))
index = 0
if single_arg == "1":
    for name, suite in pairs:
        index += 1
        print("P\t%d\t%s\t%s\t%s" % (index, name, suite, roster[suite]))
    sys.exit(0)
# Batches: the pairs of one suite share one run when no two of them conflict. Two conflict when
# they edit the same file and either text contains the other target (the edits would overlap),
# or when they name a common must_fail title (a kill could not be told apart). A greedy colouring,
# most-conflicted first, at most BATCH_CAP to a batch.
def edit_file(m):
    return m.get("file", data.get("driver", ""))
def conflict(a, b, suite):
    ma, mb = by_name[a], by_name[b]
    if edit_file(ma) == edit_file(mb):
        ta, tb = ma["target"], mb["target"]
        if ta in tb or tb in ta or ta in mb["replacement"] or tb in ma["replacement"]:
            return True
    fa = set(ma["suites"][suite]["must_fail"])
    return bool(fa & set(mb["suites"][suite]["must_fail"]))
suites = []
for name, suite in pairs:
    if suite not in suites:
        suites.append(suite)
for suite in suites:
    members = [n for n, s in pairs if s == suite]
    degree = dict((n, sum(1 for o in members if o != n and conflict(n, o, suite))) for n in members)
    order = sorted(members, key=lambda n: (-degree[n], members.index(n)))
    batches = []
    for n in order:
        for b in batches:
            if len(b) < BATCH_CAP and not any(conflict(n, o, suite) for o in b):
                b.append(n)
                break
        else:
            batches.append([n])
    k = 0
    for b in batches:
        b.sort(key=members.index)
        if len(b) > 1:
            k += 1
        index += 1
        if len(b) == 1:
            print("P\t%d\t%s\t%s\t%s" % (index, b[0], suite, roster[suite]))
        else:
            tree = "batch-%s-%d" % (suite[len("SD_RT_"):], k)
            if tree.lower() in folded:
                fail("the batch tree name %s is a mutation name" % tree)
            print("B\t%d\t%s\t%s\t%s\t%s" % (index, tree, suite, roster[suite], ",".join(b)))
'

TITLES_PY='
import json, sys
with open(sys.argv[1], "rb") as handle:
    data = json.loads(handle.read().decode("utf-8"))
mutation = [m for m in data["mutations"] if m["name"] == sys.argv[2]][0]
for title in mutation["suites"][sys.argv[3]]["must_fail"]:
    print(title)
'

_plan() {   # _plan <only>: print the plan, or refuse (exit 2)
    python3 -I -c "$PLAN_PY" "$MANIFEST" "$ROSTER" "$1" "$SINGLE"
}

# _plan_keys <plan>: every planned pair, "mutation<TAB>suite", from P lines and from each B line's members
_plan_keys() {
    printf '%s\n' "$1" | awk 'BEGIN { FS = "\t" }
        $1 == "P" { print $3 "\t" $4 }
        $1 == "B" { n = split($6, m, ","); for (i = 1; i <= n; i++) print m[i] "\t" $4 }'
}

# --- Printing and running commands ---------------------------------------------------------
_show() {   # _show <dir or ""> <words...>: print the command as one line that can be pasted
    local dir="$1" line="" word
    shift
    for word in "$@"; do
        line="$line $(printf '%q' "$word")"
    done
    if [[ -n "$dir" ]]; then
        echo "  + (cd $(printf '%q' "$dir") &&$line)"
    else
        echo "  +$line"
    fi
}

_utc() { date -u +%Y-%m-%dT%H:%M:%SZ; }
_stamp() { date -u +%y%m%d-%H%M%S; }
_rel() {    # a path under tools/ written relative to it, as run_regression.sh's logs are
    case "$1" in
        "$TOOLS"/*) echo "${1#"$TOOLS"/}" ;;
        *) echo "$1" ;;
    esac
}
_md5() {
    if command -v md5sum >/dev/null 2>&1; then
        md5sum "$1" | cut -d' ' -f1
    else
        md5 -q "$1"
    fi
}

# --- Baton heartbeat: the same call as run_regression.sh's _baton_beat ----------------------
# No-op unless BATON_FILE is exported AND the token exists; never fails the campaign; warns
# once when a beat is refused, because a refused beat and an unset one are otherwise the same
# silence.
_BATON_WARNED=false
_baton_beat() {
    [[ -n "${BATON_FILE:-}" && -f "$BATON_FILE" ]] || return 0    # not configured: silent, deliberate
    local holder="${BATON_HOLDER:-bench}"
    if ! "$HOME/.claude/skills/dual-agent-handoff/references/baton.sh" \
            beat "$BATON_FILE" "$holder" "$1" >/dev/null 2>&1; then
        if [[ "$_BATON_WARNED" != true ]]; then
            echo "  WARNING baton: beat REFUSED -- '${holder}' does not hold ${BATON_FILE}."
            echo "     This campaign will emit NO heartbeats. Take custody first:"
            echo "     baton.sh hold --from <current holder, see baton.sh show> \"\$BATON_FILE\" ${holder} \"seed campaign\""
            _BATON_WARNED=true
        fi
    fi
    return 0
}

# --- Tree paths ------------------------------------------------------------------------------
_safe_tree_path() {   # _safe_tree_path <base> <name>: print <base>/<name>, or refuse (return 1)
    local base="$1" name="$2" real_base path real_path
    case "$name" in
        ""|.|..|*/*|*..*) echo "refused: '$name' is not a single directory name" >&2; return 1 ;;
    esac
    [[ "$name" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]*$ ]] || { echo "refused: '$name' holds a character a tree name may not" >&2; return 1; }
    real_base="$(cd "$base" 2>/dev/null && pwd -P)" || { echo "refused: $base is not a directory" >&2; return 1; }
    path="$base/$name"
    if [[ -L "$path" ]]; then
        echo "refused: $path is a symbolic link" >&2
        return 1
    fi
    if [[ -e "$path" ]]; then
        [[ -d "$path" ]] || { echo "refused: $path is not a directory" >&2; return 1; }
        real_path="$(cd "$path" && pwd -P)" || return 1
        [[ "$real_path" == "$real_base/$name" ]] || { echo "refused: $path resolves to $real_path, outside $real_base" >&2; return 1; }
    fi
    echo "$path"
}

_drop_tree() {   # _drop_tree <base> <name>: remove the tree if it is there; 1 when refused
    local path
    path="$(_safe_tree_path "$1" "$2")" || return 1
    _show "" rm -rf -- "$path"
    if [[ "$DRY_RUN" == true ]]; then
        echo "    (only if it is there)"
        return 0
    fi
    [[ -e "$path" ]] || { echo "    not there; nothing removed"; return 0; }
    rm -rf -- "$path"
}

# _build_tree <name> [<members, comma list>]: 0 when seed_fault.py made the tree (a mutation's, or with members the
# batch's, by --batch): its exit status 0 AND the tree there. A refused edit exits non-zero; a tree a refusal leaves
# behind is never taken for the mutation's.
_build_tree() {
    local -a cmd=(python3 -I tools/seed_fault.py "$1")
    local status
    [[ -n "${2:-}" ]] && cmd=(python3 -I tools/seed_fault.py --batch "$1" "$2")
    _show "$ROOT" "${cmd[@]}"
    [[ "$DRY_RUN" == true ]] && return 0
    ( cd "$ROOT" && "${cmd[@]}" ) </dev/null 2>&1 | sed 's/^/    /'
    status="${PIPESTATUS[0]}"
    if [[ "$status" -ne 0 ]]; then
        echo "    seed_fault.py exit $status: the tree is not the mutation's"
        _drop_tree "$SEED_BASE" "$1" >/dev/null 2>&1
        return 1
    fi
    [[ -d "$SEED_BASE/$1/tools" ]]
}

# --- Card, suite, classifier -----------------------------------------------------------------
_reformat() {   # the live formatter, through the only script that formats
    local -a cmd=(./run_regression.sh --reformat-only)
    [[ -n "$SEAL_MANIFEST" ]] && cmd+=(--manifest "$SEAL_MANIFEST" --manifest-md5 "$SEAL_MANIFEST_MD5")
    _show "$TOOLS" "${cmd[@]}"
    [[ "$DRY_RUN" == true ]] && return 0
    ( cd "$TOOLS" && "${cmd[@]}" ) </dev/null 2>&1 | sed 's/^/    /'
    return "${PIPESTATUS[0]}"
}

# _seed_row <tree> <suite> <edits>: with --manifest, the sealed binary of the suite built in that tree, into lib_seal.sh's
# SEAL_ variables; 1 when the manifest holds no such row or the binary is not the row's md5 (SEAL_WHY says which). The
# tree "" is the live tree, whose source is the suite's own and whose content is "-"; any other tree's source is the
# suite inside tools/logs/seed/<tree>/ and its content seed=<edits> (the mutation, or a batch's members in order).
_seed_row() {
    local src content="-"
    if [[ -z "$1" ]]; then
        src="src/regression-tests/$2.spin2"
    else
        src="tools/logs/seed/$1/src/regression-tests/$2.spin2"
        content="seed=$3"
    fi
    seal_find "$SEAL_MANIFEST" "$src" "" "$content" || return 1
    if [[ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
        SEAL_WHY="$SEAL_BIN does not have its row's md5"
        return 1
    fi
    return 0
}

_run_suite() {   # _run_suite <tools dir> <suite> <timeout> <console file> [<tree> <edits>]; sets RUN_EXIT and RUN_LOG
    local tdir="$1" suite="$2" timeout="$3" console="$4" tree="${5:-}" edits="${6:-}" before f attempt=1
    local -a cmd
    RUN_EXIT=""
    RUN_LOG=""
    if [[ -n "$SEAL_MANIFEST" ]]; then
        # The tree's sealed binary, downloaded by the live tools/ (tdir), which compile nothing.
        if ! _seed_row "$tree" "$suite" "$edits"; then
            # The preflight found every row; one gone or damaged since is the seal refusing, as run_test.sh's exit 6
            # is: recorded REFUSED, and the campaign stops.
            echo "    no sealed binary for ${tree:-the live tree} / ${suite}: ${SEAL_WHY}; nothing was run (a refusal, as exit 6)"
            RUN_EXIT=6
            return 0
        fi
        cmd=(./run_test.sh --download-only "$SEAL_BIN" --expect-md5 "$SEAL_MD5" --manifest-md5 "$SEAL_MANIFEST_MD5" -t "$timeout")
    else
        cmd=(./run_test.sh "../src/regression-tests/${suite}.spin2" -t "$timeout")
    fi
    _show "$tdir" "${cmd[@]}"
    [[ "$DRY_RUN" == true ]] && return 0
    # The log must be one THIS run wrote: the set of the suite's logs before, against after.
    before=$'\n'
    for f in "$tdir/logs/${suite}_"*.log; do
        [[ -e "$f" ]] && before="$before$f"$'\n'
    done
    while :; do
        ( cd "$tdir" && "${cmd[@]}" ) </dev/null >>"$console" 2>&1
        RUN_EXIT=$?
        if [[ $RUN_EXIT -eq 2 && $attempt -eq 1 ]]; then
            echo "    run_test.sh exit 2: the binary did not reach the P2. Retried once, as run_regression.sh does:"
            _show "$tdir" "${cmd[@]}"
            attempt=2
            continue
        fi
        break
    done
    if [[ $RUN_EXIT -eq 6 ]]; then
        # The seal refused the binary: nothing was downloaded, and it is never retried. Its log holds the REFUSED
        # line and is no suite transcript, so it is not taken as the run's log; the line goes to the transcript.
        echo "    run_test.sh exit 6: REFUSED before the download, not retried: $(grep -a 'REFUSED' "$console" 2>/dev/null | tail -1 | sed 's/^[^A-Za-z=]*//')"
        return 0
    fi
    for f in "$tdir/logs/${suite}_"*.log; do
        [[ -e "$f" ]] || continue
        case "$before" in
            *$'\n'"$f"$'\n'*) continue ;;
        esac
        if [[ -z "$RUN_LOG" || "$f" -nt "$RUN_LOG" ]]; then
            RUN_LOG="$f"
        fi
    done
    echo "    run_test.sh exit $RUN_EXIT; log: ${RUN_LOG:-none written}"
}

_classify() {   # _classify <mutation> <suite> <log or ""> <run exit> <report file>; sets VERDICT
    local mutation="$1" suite="$2" log="$3" run_exit="$4" report="$5" status word against
    if [[ "$DRY_RUN" == true ]]; then
        echo "  + python3 -I $(printf '%q' "$TOOLS/seed_verdict.py") $mutation LOG --run-exit EXIT    (LOG and EXIT are the run's)"
        VERDICT="(dry run)"
        return 0
    fi
    # With a log, the suite is NOT given: seed_verdict.py reads it from the log, and it must be
    # the suite this pair ran. Without one, the suite is given so the titles can be named.
    if [[ -n "$log" ]]; then
        _show "" python3 -I "$TOOLS/seed_verdict.py" "$mutation" "$log" --run-exit "$run_exit"
        python3 -I "$TOOLS/seed_verdict.py" "$mutation" "$log" --run-exit "$run_exit" </dev/null >"$report" 2>&1
    else
        _show "" python3 -I "$TOOLS/seed_verdict.py" "$mutation" "$NO_LOG" --suite "$suite" --run-exit "$run_exit"
        python3 -I "$TOOLS/seed_verdict.py" "$mutation" "$NO_LOG" --suite "$suite" --run-exit "$run_exit" </dev/null >"$report" 2>&1
    fi
    status=$?
    word="$(sed -n 's/^VERDICT: \([A-Z]*\).*/\1/p' "$report" | head -1)"
    against="$(sed -n 's/^mutation .* against \(SD_RT_[A-Za-z0-9_]*\)$/\1/p' "$report" | head -1)"
    case "$status:$word" in
        0:KILLED|1:SURVIVED|3:INCONCLUSIVE) VERDICT="$word" ;;
        *) VERDICT="VERDICT-ERROR" ;;
    esac
    if [[ "$VERDICT" != "VERDICT-ERROR" && "$against" != "$suite" ]]; then
        VERDICT="VERDICT-ERROR"
    fi
    sed 's/^/    /' "$report"
    echo "    => $VERDICT"
}

_control_ok() { [[ "$1" == "SURVIVED" ]]; }

# Each line ends with the campaign it belongs to (CAMPAIGN_TAG, written on the campaign's "# campaign" line), so a
# resume and the summary read that campaign's lines and no other's.
_append_result() {   # _append_result <file> <mutation> <suite> <verdict> <log> <run exit> <kind> [<batch>]
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$2" "$3" "$4" "${5:-none}" "${6:--}" "$7" "$(_utc)" "${8:--}" "${CAMPAIGN_TAG:--}" >>"$1"
}

_keep_log() {   # _keep_log <mutation> <suite> <log or ""> <stamp>: copy the log out; print the copy
    local dest
    [[ -n "$3" && -f "$3" ]] || return 0
    dest="$CAMPAIGN_DIR/logs/${1}__$(basename "$3")"
    cp "$3" "$dest" && echo "$dest"
}

# One pair, the same way for the control and for a mutant: reformat, run, keep, classify, record.
# Returns 3 when the reformat failed (the card is then in no known state). <tree> is the tree whose
# sealed binary a --manifest run downloads: "" for the live tree (the control), the mutation's name
# for a mutant.
_run_pair() {   # _run_pair <kind> <tools dir> <mutation> <suite> <timeout> <label> [<tree>]
    local kind="$1" tdir="$2" mutation="$3" suite="$4" timeout="$5" label="$6" tree="${7:-}" stamp console kept report
    stamp="$(_stamp)"
    console="$CAMPAIGN_DIR/logs/${mutation}__${suite}__${stamp}.console.txt"
    _baton_beat "seed campaign: $label (${mutation} / ${suite}) reformat"
    if ! _reformat; then
        echo "  REFORMAT FAILED before ${mutation} / ${suite}. The card is in no known state; the campaign stops."
        echo "  Recover with: (cd tools && ./run_regression.sh --reformat-only), then continue with --resume (and the same --only and --single)"
        [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "$mutation" "$suite" STOPPED "" "" "$kind"
        return 3
    fi
    _baton_beat "seed campaign: $label (${mutation} / ${suite}) suite"
    _run_suite "$tdir" "$suite" "$timeout" "$console" "$tree" "$mutation"
    if [[ "$RUN_EXIT" == 6 ]]; then
        echo "  REFUSED: the seal refused ${mutation} / ${suite} before the download; nothing reached the card and the campaign stops."
        _append_result "$RESULTS" "$mutation" "$suite" REFUSED "" 6 "$kind"
        VERDICT=REFUSED
        return 3
    fi
    kept=""
    report="$CAMPAIGN_DIR/logs/${mutation}__${suite}__${stamp}.verdict.txt"
    if [[ "$DRY_RUN" != true ]]; then
        kept="$(_keep_log "$mutation" "$suite" "$RUN_LOG" "$stamp")"
        [[ -n "$kept" ]] && report="${kept%.log}.verdict.txt"
    fi
    _classify "$mutation" "$suite" "$kept" "$RUN_EXIT" "$report"
    if [[ "$DRY_RUN" != true ]]; then
        _append_result "$RESULTS" "$mutation" "$suite" "$VERDICT" "$(_rel "${kept:-}")" "$RUN_EXIT" "$kind"
    fi
    return 0
}

# One batch: reformat, run the suite once in the batch's tree, keep the log, classify EVERY member
# against it with its own titles, record each. A member that is not KILLED is added to RERUN
# ("mutation<TAB>suite<TAB>timeout" lines), to run alone after the batches. Returns 3 when the
# reformat failed.
RERUN=""
_run_batch() {   # _run_batch <tools dir> <batch> <suite> <timeout> <members, comma list> <label>
    local tdir="$1" batch="$2" suite="$3" timeout="$4" members="$5" label="$6" stamp console kept report member
    stamp="$(_stamp)"
    console="$CAMPAIGN_DIR/logs/${batch}__${suite}__${stamp}.console.txt"
    _baton_beat "seed campaign: $label (${batch} / ${suite}) reformat"
    if ! _reformat; then
        echo "  REFORMAT FAILED before ${batch} / ${suite}. The card is in no known state; the campaign stops."
        echo "  Recover with: (cd tools && ./run_regression.sh --reformat-only), then continue with --resume (and the same --only and --single)"
        [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "${members%%,*}" "$suite" STOPPED "" "" mutant "$batch"
        return 3
    fi
    _baton_beat "seed campaign: $label (${batch} / ${suite}) suite"
    _run_suite "$tdir" "$suite" "$timeout" "$console" "$batch" "$members"
    if [[ "$RUN_EXIT" == 6 ]]; then
        echo "  REFUSED: the seal refused ${batch} / ${suite} before the download; nothing reached the card and the campaign stops."
        for member in ${members//,/ }; do
            _append_result "$RESULTS" "$member" "$suite" REFUSED "" 6 mutant "$batch"
        done
        return 3
    fi
    kept=""
    if [[ "$DRY_RUN" != true ]]; then
        kept="$(_keep_log "$batch" "$suite" "$RUN_LOG" "$stamp")"
    fi
    for member in ${members//,/ }; do
        echo "  member ${member}:"
        report="$CAMPAIGN_DIR/logs/${batch}__${member}__${suite}__${stamp}.verdict.txt"
        _classify "$member" "$suite" "$kept" "$RUN_EXIT" "$report"
        if [[ "$DRY_RUN" != true ]]; then
            _append_result "$RESULTS" "$member" "$suite" "$VERDICT" "$(_rel "${kept:-}")" "$RUN_EXIT" mutant "$batch"
        fi
        if [[ "$DRY_RUN" != true && "$VERDICT" != KILLED ]]; then
            RERUN="${RERUN}${member}"$'\t'"${suite}"$'\t'"${timeout}"$'\n'
        fi
    done
    [[ "$DRY_RUN" == true ]] && echo "    (a member that is not KILLED runs again alone, after the batches)"
    return 0
}

# --- Summary -----------------------------------------------------------------------------------
# Reads the lines of the results file that belong to the campaign <tag> (field 9), across every resume of it, and keeps
# the LAST verdict of each pair; a STOPPED or REFUSED line (the pair never ran) never replaces a verdict the pair has.
# Exit 0 when every pair of the whole plan has a KILLED line, 1 otherwise.
_summary() {   # _summary <results file> <plan text> <campaign tag>
    local results="$1" plan="$2" tag="$3" keys skips
    keys="$(_plan_keys "$plan")"
    skips="$(printf '%s\n' "$plan" | awk 'BEGIN { FS = "\t" } $1 == "S" { print $2 " / " $3 ": " $4 }')"
    echo "summary: results file $(_rel "$results")"
    if [[ -n "$skips" ]]; then
        printf '%s\n' "$skips" | sed 's/^/summary: not run by design: /'
    fi
    if [[ ! -f "$results" || -z "$tag" ]]; then
        echo "summary: no results yet for this plan"
        return 1
    fi
    echo "summary: campaign $tag (every resume of it)"
    PLAN_KEYS="$keys" TAG="$tag" awk '
        BEGIN {
            FS = "\t"
            n = split(ENVIRON["PLAN_KEYS"], k, "\n")
            for (i = 1; i <= n; i++) if (k[i] != "") { planned[k[i]] = 1; order[++np] = k[i] }
        }
        /^#/ { next }
        NF < 9 || $9 != ENVIRON["TAG"] { next }
        $6 == "control" { control = $3 "  " $1 " / " $2 "  log " $4 "  run_test.sh exit " $5; next }
        $6 == "mutant" {
            key = $1 "\t" $2
            if (($3 == "STOPPED" || $3 == "REFUSED") && (key in verdict) && verdict[key] != "STOPPED" && verdict[key] != "REFUSED") next
            verdict[key] = $3; logname[key] = $4; runexit[key] = $5
        }
        END {
            print "summary: control (last): " (control != "" ? control : "none recorded")
            ran = 0; notrun = 0; first = ""
            for (i = 1; i <= np; i++) {
                key = order[i]
                if ((key in verdict) && verdict[key] != "STOPPED" && verdict[key] != "REFUSED") { ran++; count[verdict[key]]++ }
                else { notrun++; if (key in verdict) count[verdict[key]]++; if (first == "") first = key }
            }
            print "summary: planned pairs " np "; with a result " ran "; not yet run " notrun
            split("KILLED SURVIVED INCONCLUSIVE NOT-BUILT VERDICT-ERROR STOPPED REFUSED", words, " ")
            for (w = 1; w <= 7; w++) print "summary: " words[w] " " (count[words[w]] + 0)
            for (i = 1; i <= np; i++) {
                key = order[i]
                if ((key in verdict) && verdict[key] != "KILLED" && verdict[key] != "STOPPED" && verdict[key] != "REFUSED") {
                    split(key, part, "\t")
                    print "summary: not killed: " verdict[key] "  " part[1] " / " part[2] "  log " logname[key] "  run_test.sh exit " runexit[key]
                }
            }
            if (first != "") {
                split(first, part, "\t")
                print "summary: first pair with no result: " part[1] " / " part[2] "  (continue with --resume)"
            }
            exit (np > 0 && notrun == 0 && (count["KILLED"] + 0) == np) ? 0 : 1
        }' "$results"
}

# --- Campaigns and resuming ------------------------------------------------------------------------
# A campaign is one plan (the --only and --single given) on one build (the source scope and tools/), one driver and one
# seeded-fault manifest: its identity is the md5 of those, and every start of it gets a tag, "<identity>-<stamp>", on its
# "# campaign" line and on every results line it writes. --resume continues the LAST campaign of the same identity.
_campaign_ident() {
    printf 'build=%s driver=%s manifest=%s only=%s single=%s\n' "$(_build_id)" "$(_md5 "$ROOT/src/micro_sd_fat32_fs.spin2")" \
        "$(_md5 "$MANIFEST")" "$ONLY" "$SINGLE" | { if command -v md5sum >/dev/null 2>&1; then md5sum | cut -c1-32; else md5 -q; fi; }
}
_campaign_last_tag() {   # _campaign_last_tag <results> <ident>: the tag of the last campaign of that identity, or nothing
    [[ -f "$1" ]] || return 0
    awk -v id="$2" '/^# campaign / && index($0, " ident=" id " ") { if (match($0, / tag=[^ ]+/)) t = substr($0, RSTART + 5, RLENGTH - 5) } END { if (t != "") print t }' "$1"
}

# _resume_state <results> <plan> <tag>: what a resume of campaign <tag> runs. Prints "DONE<TAB><run n>" for each run of
# the plan that has its verdicts (a single run: its pair has a line run alone; a batch: every member has a line from the
# batch), and "OWED<TAB><mutation><TAB><suite><TAB><timeout>" for each member of a done batch that its batch did not
# KILL and that has no line run alone yet: it runs alone, as it would have after the batches. A STOPPED or REFUSED line
# is no verdict: the run never happened, and it runs.
_resume_state() {
    local results="$1"
    [[ -f "$results" ]] || results=/dev/null
    TAG="$3" awk 'BEGIN { FS = "\t" }
        FILENAME == ARGV[1] {
            if ($0 ~ /^#/ || NF < 9 || $9 != ENVIRON["TAG"] || $6 != "mutant" || $3 == "STOPPED" || $3 == "REFUSED") next
            key = $1 "\t" $2
            if ($8 == "-") alone[key] = $3; else inbatch[$8 "\t" key] = $3
            next
        }
        $1 == "P" { if (($3 "\t" $4) in alone) print "DONE\t" $2; next }
        $1 == "B" {
            n = split($6, m, ","); done = 1
            for (i = 1; i <= n; i++) if (!(($3 "\t" m[i] "\t" $4) in inbatch)) done = 0
            if (!done) next
            print "DONE\t" $2
            for (i = 1; i <= n; i++)
                if (inbatch[$3 "\t" m[i] "\t" $4] != "KILLED" && !((m[i] "\t" $4) in alone)) print "OWED\t" m[i] "\t" $4 "\t" $5
        }' "$results" <(printf '%s\n' "$2")
}

# --- Sealed binaries -----------------------------------------------------------------------------
# _seal_runs <plan>: every suite run the plan can make, once each, as "<tree><TAB><suite><TAB><edits>": the control,
# on the live tree (written "-" for both tree and edits), for every suite of the plan, because a resume's control is
# the suite of the first run it still owes; each pair (its mutation's tree); each batch (its tree, its members in
# order); and, because a member not KILLED in its batch runs again alone, each batch member alone (its own tree).
_seal_runs() {
    printf '%s\n' "$1" | awk 'BEGIN { FS = "\t"; OFS = "\t" }
        ($1 == "P" || $1 == "B") { k = "-" OFS $4 OFS "-"; if (!(k in seen)) { seen[k] = 1; print k } }
        $1 == "P" { k = $3 OFS $4 OFS $3; if (!(k in seen)) { seen[k] = 1; print k } }
        $1 == "B" {
            k = $3 OFS $4 OFS $6; if (!(k in seen)) { seen[k] = 1; print k }
            n = split($6, m, ",")
            for (i = 1; i <= n; i++) { k = m[i] OFS $4 OFS m[i]; if (!(k in seen)) { seen[k] = 1; alone[++na] = k } }
        }
        END { for (i = 1; i <= na; i++) print alone[i] }'
}

# _manifest_preflight <plan>: 0 when the seal holds every run of _seal_runs, each binary its row's md5 and every
# mutant's binary another than its suite's live one (an edit that changes nothing the suite links would be judged on
# the live driver), and the reformat's binaries (the live identify, and a formatter); else 1, with one line for each
# run it lacks or refuses.
_manifest_preflight() {
    local tree suite edits missing=0 live_md5s="" live n
    while IFS="$(printf '\t')" read -r tree suite edits; do
        [[ -n "$suite" ]] || continue
        [[ "$tree" == - ]] && tree=""
        if ! _seed_row "$tree" "$suite" "$edits"; then
            echo "preflight: the seal has no binary for ${tree:-the live tree} / ${suite}${tree:+ (seed=$edits)}: $SEAL_WHY"
            missing=$((missing + 1))
            continue
        fi
        if [[ -z "$tree" ]]; then
            live_md5s="${live_md5s}${suite} ${SEAL_MD5}"$'\n'
            continue
        fi
        live="$(printf '%s' "$live_md5s" | awk -v s="$suite" '$1 == s { print $2; exit }')"
        if [[ -n "$live" && "$live" == "$SEAL_MD5" ]]; then
            echo "preflight: the seal's binary for ${tree} / ${suite} (seed=$edits) is the live binary, md5 $SEAL_MD5: the edit changed nothing the suite links"
            missing=$((missing + 1))
        fi
    done <<<"$(_seal_runs "$1" | LC_ALL=C sort -s -t "$(printf '\t')" -k1,1)"
    # every reformat is run_regression.sh --reformat-only --manifest: its card gate's identify, and the formatter of
    # the seated card (the seal must hold one; run_regression.sh refuses a card whose formatter it lacks)
    if ! seal_find "$SEAL_MANIFEST" "src/UTILS/SD_card_identify.spin2" "" - || [[ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
        echo "preflight: the seal has no usable binary for the reformat's identify (src/UTILS/SD_card_identify.spin2): ${SEAL_WHY:-the binary is not the row md5}"
        missing=$((missing + 1))
    fi
    # With --card, each named card's own formatter row (its bench build carries the card's serial number); without, at
    # least one formatter row, and the seated card's is found at the first reformat, which refuses a card it lacks.
    local card i syms
    for card in ${RUN_CARDS[@]+"${RUN_CARDS[@]}"}; do
        syms="FORMAT_EXPECT_CID"; i=0
        while [[ $i -lt 8 ]]; do syms="$syms,FORMAT_PSN_${i}_${card:$i:1}"; i=$((i + 1)); done
        if ! seal_find "$SEAL_MANIFEST" "src/UTILS/SD_format_card.spin2" "$syms" - || [[ "$(_seal_md5 "$SEAL_BIN")" != "$SEAL_MD5" ]]; then
            echo "preflight: the seal has no usable formatter for card $card: ${SEAL_WHY:-the binary is not the row md5} (prebuild with --seal-card $card)"
            missing=$((missing + 1))
        fi
    done
    n="$(_seal_rows "$SEAL_MANIFEST" | awk -F '\t' '$5 == "src/UTILS/SD_format_card.spin2" && $6 == "-" { c++ } END { print c + 0 }')"
    if [[ "$n" -eq 0 ]]; then
        echo "preflight: the seal holds no formatter (src/UTILS/SD_format_card.spin2): prebuild with --seal-card for the card"
        missing=$((missing + 1))
    fi
    [[ $missing -eq 0 ]]
}

# _prebuild <plan>: seals every run of _seal_runs, each in its own tree (built, sealed, removed, one tree at a time),
# then the live formatter and identify for each --seal-card card. Exit status as SEALED BINARIES in the header says.
_prebuild() {
    local tree suite edits current="" failed=0 psn live_md5s="" live members
    local -a rr
    mkdir -p "$SEAL_DIR" && SEAL_DIR="$(cd "$SEAL_DIR" && pwd)" || { echo "prebuild: cannot make $SEAL_DIR"; return 2; }
    if ! seal_open "$SEAL_DIR" "$ROOT"; then
        echo "prebuild: REFUSED -- $SEAL_WHY"
        return 2
    fi
    echo "prebuild: sealing into $SEAL_DIR"
    while IFS="$(printf '\t')" read -r -u 5 tree suite edits; do
        [[ -n "$suite" ]] || continue
        if [[ "$tree" == - ]]; then
            echo "prebuild: the control, ${suite} on the live tree"
            if seal_add "$SEAL_DIR" "$ROOT" "$TOOLS/run_test.sh" "$ROOT/src/regression-tests/${suite}.spin2" -; then
                seal_find "$SEAL_DIR/manifest.tsv" "src/regression-tests/${suite}.spin2" "" - && live_md5s="${live_md5s}${suite} ${SEAL_MD5}"$'\n'
            else
                echo "  NOT SEALED: $SEAL_WHY"; failed=1
            fi
            continue
        fi
        if [[ "$tree" != "$current" ]]; then
            if [[ -n "$current" ]]; then
                _drop_tree "$SEED_BASE" "$current" >/dev/null || { echo "prebuild: the tree path was refused"; return 2; }
            fi
            current="$tree"
            echo "prebuild: tree ${tree} (seed=${edits})"
            _drop_tree "$SEED_BASE" "$tree" >/dev/null || { echo "prebuild: the tree path was refused"; return 2; }
            members=""
            [[ "$tree" == batch-* ]] && members="$edits"
            if ! _build_tree "$tree" "$members"; then
                echo "  NOT SEALED: seed_fault.py did not make the tree ${tree}"
                failed=1
                current=""
                continue
            fi
        fi
        if ! seal_add "$SEAL_DIR" "$ROOT" "$SEED_BASE/$tree/tools/run_test.sh" "$SEED_BASE/$tree/src/regression-tests/${suite}.spin2" "seed=$edits"; then
            echo "  NOT SEALED: $SEAL_WHY"; failed=1
            continue
        fi
        # A mutant whose binary is its suite's live one would be judged on the live driver: the edit changed nothing
        # the suite links. It is refused here, and the bench's preflight refuses the row as well.
        live="$(printf '%s' "$live_md5s" | awk -v s="$suite" '$1 == s { print $2; exit }')"
        if seal_find "$SEAL_DIR/manifest.tsv" "tools/logs/seed/$tree/src/regression-tests/${suite}.spin2" "" "seed=$edits" \
                && [[ -n "$live" && "$SEAL_MD5" == "$live" ]]; then
            echo "  REFUSED: ${tree} / ${suite} built the live binary (md5 $live): the edit changed nothing the suite links"
            failed=1
        fi
    done 5<<<"$(_seal_runs "$1" | LC_ALL=C sort -s -t "$(printf '\t')" -k1,1)"
    if [[ -n "$current" ]]; then
        _drop_tree "$SEED_BASE" "$current" >/dev/null || { echo "prebuild: the tree path was refused"; return 2; }
    fi
    rr=(./run_regression.sh --reformat-only --seal "$SEAL_DIR")
    for psn in ${SEAL_CARDS[@]+"${SEAL_CARDS[@]}"}; do
        rr+=(--seal-card "$psn")
    done
    echo "prebuild: the reformat's binaries (the live identify and formatter)"
    _show "$TOOLS" "${rr[@]}"
    ( cd "$TOOLS" && "${rr[@]}" ) </dev/null 2>&1 | sed 's/^/    /'
    [[ "${PIPESTATUS[0]}" -eq 0 ]] || failed=1
    if ! seal_close "$SEAL_DIR" "$ROOT"; then
        echo "prebuild: REFUSED at the close -- $SEAL_WHY"
        failed=1
    fi
    if [[ $failed -ne 0 ]]; then
        echo "prebuild: some binary is NOT SEALED (above); the seal is not complete"
        return 1
    fi
    echo "prebuild: every run of the plan is sealed in $SEAL_DIR/manifest.tsv"
    return 0
}

# --- Selftest ------------------------------------------------------------------------------------
_synth_log() {   # _synth_log <file> <suite in the download line> <allfail|onepass|allpass|cut> <titles file>
    local file="$1" suite="$2" mode="$3" titles="$4" n=0 title score
    {
        echo "=== Headless Mode Session Started ==="
        echo 'End Markers: "END_SESSION", "DEBUG_END_SESSION"'
        echo "[2026-11-04T10:00:00.000] [SYSTEM] Starting download: ${suite}.bin to RAM"
        while IFS= read -r title; do
            n=$((n + 1))
            [[ "$mode" == cut ]] && break        # cut before any title: every title ABSENT, whatever their number
            score=FAIL
            [[ "$mode" == allpass ]] && score=pass
            [[ "$mode" == onepass && $n -eq 1 ]] && score=pass
            printf '[2026-11-04T10:00:01.000] Cog1  * Test #%d: %s\n' "$n" "$title"
            printf '[2026-11-04T10:00:01.001] Cog1     -> %s\n' "$score"
        done <"$titles"
        if [[ "$mode" == cut ]]; then
            echo "[2026-11-04T10:02:00.000] [SYSTEM] Timeout expired"
        else
            echo "[2026-11-04T10:00:09.000] Cog1  * $n Tests - Pass: 0, Fail: 0"
            echo '[2026-11-04T10:00:10.000] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown'
        fi
    } >"$file"
}

_selftest() {
    local work tmpbase fails=0 plan first mutation suite timeout second titles fake stub results
    local verdicts expected roster_t line count_p count_s entries pairs_only path

    _expect() {   # _expect <title> <condition result: 0 true>
        if [[ "$2" -eq 0 ]]; then
            printf 'selftest: %-74s ok\n' "$1"
        else
            printf 'selftest: %-74s WRONG\n' "$1"
            fails=$((fails + 1))
        fi
    }

    tmpbase="${TMPDIR:-/tmp}"
    tmpbase="${tmpbase%/}"
    work="$(mktemp -d "$tmpbase/seed-campaign-selftest.XXXXXX")" || { echo "selftest: no temporary directory"; return 1; }
    CAMPAIGN_DIR="$work/campaign"
    NO_LOG="$CAMPAIGN_DIR/no-log-was-written"
    mkdir -p "$CAMPAIGN_DIR/logs"
    results="$work/results.tsv"
    RESULTS="$results"
    DRY_RUN=false
    CAMPAIGN_TAG="selftest-campaign"

    # The plan, from the real manifest and the real roster.
    plan="$(_plan "")"
    _expect "the plan is built from the manifest and the roster" $?
    count_p="$(_plan_keys "$plan" | grep -c .)"
    count_s="$(printf '%s\n' "$plan" | grep -c '^S')"
    [[ "$(_plan_keys "$plan" | sort | uniq -d | grep -c .)" -eq 0 ]]
    _expect "no pair is planned twice across the single runs and the batches" $?
    local single_plan
    single_plan="$(SINGLE=1 _plan "")"
    [[ "$(printf '%s\n' "$single_plan" | grep -c '^P')" -eq "$count_p" ]]
    _expect "--single plans exactly the pairs the batched plan holds, one run each" $?
    # Every batch: two to eight members, no two sharing a must_fail title of its suite, no two
    # whose edits overlap; checked by a second reading of the manifest.
    printf '%s\n' "$plan" | python3 -I -c '
import json, sys
data = json.load(open(sys.argv[1], "rb"))
by = dict((m["name"], m) for m in data["mutations"])
bad = 0
for line in sys.stdin:
    f = line.rstrip("\n").split("\t")
    if f[0] != "B":
        continue
    suite, members = f[3], f[5].split(",")
    if not 2 <= len(members) <= 8:
        bad += 1
    seen = set()
    for n in members:
        titles = set(by[n]["suites"][suite]["must_fail"])
        if titles & seen:
            bad += 1
        seen |= titles
    for i, a in enumerate(members):
        for b in members[i + 1:]:
            ma, mb = by[a], by[b]
            if ma.get("file", data["driver"]) == mb.get("file", data["driver"]) and (
                    ma["target"] in mb["target"] or mb["target"] in ma["target"]):
                bad += 1
sys.exit(1 if bad else 0)' "$MANIFEST"
    _expect "every batch holds 2 to 8 members, no shared must_fail title, no overlapping target" $?
    entries="$(python3 -I -c 'import json, sys; d = json.load(open(sys.argv[1], "rb")); print(sum(len(m.get("suites", {})) for m in d["mutations"]))' "$MANIFEST")"
    [[ $((count_p + count_s)) -eq "$entries" && "$count_p" -gt 0 ]]
    _expect "every suite entry of the manifest is planned or listed as not run ($count_p + $count_s = $entries)" $?
    [[ "$count_s" -eq "$(python3 -I -c 'import json, sys; d = json.load(open(sys.argv[1], "rb")); print(sum(1 for m in d["mutations"] for g in m.get("suites", {}).values() if not g.get("must_fail")))' "$MANIFEST")" ]]
    _expect "the pairs not run are exactly the entries with no must_fail title" $?

    # Every timeout is the roster's, read a second way (grep, not the plan's regular expression).
    pairs_only=0
    while IFS="$(printf '\t')" read -r tag _n mutation suite timeout _members; do
        [[ "$tag" == P || "$tag" == B ]] || continue
        roster_t="$(grep -o "\"${suite}\.spin2:[0-9]*\"" "$ROSTER" | head -1 | sed 's/.*:\([0-9]*\)"$/\1/')"
        [[ -n "$roster_t" && "$roster_t" == "$timeout" ]] || pairs_only=$((pairs_only + 1))
    done <<<"$plan"
    _expect "every pair's timeout equals a grep of run_regression.sh's roster" "$pairs_only"

    first="$(printf '%s\n' "$single_plan" | grep -m1 '^P')"
    mutation="$(printf '%s\n' "$first" | cut -f3)"
    suite="$(printf '%s\n' "$first" | cut -f4)"
    timeout="$(printf '%s\n' "$first" | cut -f5)"
    second="$(printf '%s\n' "$single_plan" | awk -v m="$mutation" 'BEGIN { FS = "\t" } $1 == "P" && $3 != m { print $3; exit }')"

    ! _plan "no-such-mutation" >/dev/null 2>&1
    _expect "--only with an unknown name is refused" $?
    [[ "$(_plan_keys "$(_plan "$mutation")" | cut -f1 | sort -u)" == "$mutation" ]]
    _expect "--only $mutation plans that mutation alone" $?
    "$TOOLS/seed_campaign.sh" --from "$second" >/dev/null 2>&1
    [[ $? -eq 2 ]]
    _expect "--from is withdrawn: a usage error" $?
    "$TOOLS/seed_campaign.sh" --dry-run --summary >/dev/null 2>&1
    [[ $? -eq 2 ]]
    _expect "two modes (--dry-run and --summary) are a usage error" $?
    "$TOOLS/seed_campaign.sh" --dry-run --manifest "$work/none.tsv" >/dev/null 2>&1
    [[ $? -eq 2 ]]
    _expect "--manifest without --manifest-md5 is a usage error" $?

    # The sealed path's reformat is run_regression.sh's, given the same manifest and its md5.
    local rf
    SEAL_MANIFEST="$work/seal/manifest.tsv"; SEAL_MANIFEST_MD5=0123456789abcdef0123456789abcdef; DRY_RUN=true
    rf="$(_reformat)"
    SEAL_MANIFEST=""; DRY_RUN=false
    [[ "$rf" == *"./run_regression.sh --reformat-only --manifest $work/seal/manifest.tsv --manifest-md5 0123456789abcdef0123456789abcdef"* ]]
    _expect "a sealed campaign's reformat is run_regression.sh --reformat-only --manifest --manifest-md5" $?

    # Resuming: the runs of the plan with their verdicts in the campaign are not run again, a batch member its batch
    # did not KILL owes its run alone, and a STOPPED line, or another campaign's line, is no verdict.
    local rs rsr
    rsr="$work/resume.tsv"
    rs="$(printf 'P\t1\ta\ts1\t60\nB\t2\tbatch-s2-1\ts2\t70\tb,c\nP\t3\td\ts1\t60\nB\t4\tbatch-s3-1\ts3\t80\te,f\n')"
    {
        echo "# campaign t  tag=T1 ident=I  args:"
        printf 'a\ts1\tKILLED\tl\t5\tmutant\tt\t-\tT1\n'
        printf 'b\ts2\tKILLED\tl\t5\tmutant\tt\tbatch-s2-1\tT1\n'
        printf 'c\ts2\tSURVIVED\tl\t5\tmutant\tt\tbatch-s2-1\tT1\n'
        printf 'd\ts1\tSTOPPED\tnone\t-\tmutant\tt\t-\tT1\n'
        printf 'e\ts3\tKILLED\tl\t5\tmutant\tt\tbatch-s3-1\tT0\n'
        printf 'f\ts3\tKILLED\tl\t5\tmutant\tt\tbatch-s3-1\tT0\n'
    } >"$rsr"
    [[ "$(_resume_state "$rsr" "$rs" T1 | tr '\t\n' ' |')" == "DONE 1|DONE 2|OWED c s2 70|" ]]
    _expect "a resume skips runs with verdicts, owes the batch member not KILLED, reruns STOPPED and other campaigns'" $?
    printf 'c\ts2\tKILLED\tl\t5\tmutant\tt\t-\tT1\n' >>"$rsr"
    [[ "$(_resume_state "$rsr" "$rs" T1 | tr '\t\n' ' |')" == "DONE 1|DONE 2|" ]]
    _expect "a member's run alone pays what it owed" $?
    printf 'e\ts3\tNOT-BUILT\tnone\t-\tmutant\tt\tbatch-s3-1\tT1\nf\ts3\tNOT-BUILT\tnone\t-\tmutant\tt\tbatch-s3-1\tT1\n' >>"$rsr"
    [[ "$(_resume_state "$rsr" "$rs" T1 | tr '\t\n' ' |')" == "DONE 1|DONE 2|DONE 4|OWED e s3 80|OWED f s3 80|" ]]
    _expect "a batch whose tree was not built is done, and owes its members their runs alone" $?
    printf '# campaign t2  tag=T2 ident=I  args:\n# campaign t3  tag=T3 ident=J  args:\n' >>"$rsr"
    [[ "$(_campaign_last_tag "$rsr" I)" == T2 && "$(_campaign_last_tag "$rsr" J)" == T3 && -z "$(_campaign_last_tag "$rsr" K)" ]]
    _expect "a resume continues the last campaign of the same identity, and no other" $?

    # A stub run_test.sh in a tree of its own: it copies STUB_LOG into its logs/ under a name no
    # earlier call used (when given), counts its calls in STUB_COUNT, records its arguments in
    # STUB_COUNT.args, and exits STUB_EXIT. A --download-only call names its program by the .bin.
    fake="$work/fake/tools"
    mkdir -p "$fake/logs"
    stub="$fake/run_test.sh"
    {
        echo '#!/bin/bash'
        echo 'n=$(cat "$STUB_COUNT" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_COUNT"'
        echo 'all=$(cat "$STUB_COUNT.all" 2>/dev/null || echo 0); all=$((all + 1)); echo "$all" > "$STUB_COUNT.all"'
        echo 'echo "$*" >> "$STUB_COUNT.args"'
        echo 'if [ "$1" = "--download-only" ]; then base=$(basename "$2" .bin); else base=$(basename "$1" .spin2); fi'
        echo 'mkdir -p logs'
        echo 'if [ -n "$STUB_LOG" ]; then cp "$STUB_LOG" "logs/${base}_stub$all.log"; fi'
        echo 'echo "stub run_test.sh $*"'
        echo 'exit "$STUB_EXIT"'
    } >"$stub"
    chmod +x "$stub"
    export STUB_COUNT="$work/stub-count" STUB_LOG STUB_EXIT

    titles="$work/titles.txt"
    python3 -I -c "$TITLES_PY" "$MANIFEST" "$mutation" "$suite" >"$titles"
    [[ -s "$titles" ]]
    _expect "the must_fail titles of $mutation / $suite are read" $?
    _synth_log "$work/allfail.log" "$suite" allfail "$titles"
    _synth_log "$work/onepass.log" "$suite" onepass "$titles"
    _synth_log "$work/allpass.log" "$suite" allpass "$titles"
    _synth_log "$work/cut.log" "$suite" cut "$titles"
    _synth_log "$work/other.log" "SD_RT_not_this_suite_tests" allfail "$titles"

    _chain() {   # _chain <stub log or ""> <stub exit> <kind>: one pair through run, keep, classify, record
        local kept
        STUB_LOG="$1"
        STUB_EXIT="$2"
        rm -f "$STUB_COUNT"
        _run_suite "$fake" "$suite" "$timeout" "$work/console.txt" >/dev/null
        kept="$(_keep_log "$mutation" "$suite" "$RUN_LOG" x)"
        _classify "$mutation" "$suite" "$kept" "$RUN_EXIT" "$work/report.txt" >/dev/null
        _append_result "$results" "$mutation" "$suite" "$VERDICT" "$(_rel "${kept:-}")" "$RUN_EXIT" "$3"
    }

    # The stub exits what the real run_test.sh exits for each log: 5 for a completed run whose
    # log holds "-> FAIL" lines (lib_verdict.sh), 0 only for the all-pass log.
    _chain "$work/allfail.log" 5 mutant
    [[ "$VERDICT" == KILLED && "$RUN_EXIT" == 5 && -n "$RUN_LOG" ]]
    _expect "every must_fail title failing is KILLED (run_test.sh exit 5)" $?
    _chain "$work/onepass.log" 5 mutant
    [[ "$VERDICT" == SURVIVED ]]
    _expect "one must_fail title passing is SURVIVED" $?
    _chain "$work/cut.log" 3 mutant
    [[ "$VERDICT" == INCONCLUSIVE ]]
    _expect "a run cut off by its timeout is INCONCLUSIVE" $?
    _chain "" 2 mutant
    [[ "$VERDICT" == INCONCLUSIVE && -z "$RUN_LOG" && "$(cat "$STUB_COUNT")" == 2 ]]
    _expect "exit 2 is retried once; no log is INCONCLUSIVE, not a pass" $?
    _chain "" 3 mutant
    [[ "$VERDICT" == INCONCLUSIVE && -z "$RUN_LOG" ]]
    _expect "a KILLED log left by an earlier run is not taken for this run's" $?
    _chain "$work/other.log" 5 mutant
    [[ "$VERDICT" == VERDICT-ERROR ]]
    _expect "a log naming another suite is VERDICT-ERROR" $?
    _chain "$work/allpass.log" 0 control
    _control_ok "$VERDICT"
    _expect "the control's expected outcome, a passing suite, is SURVIVED and accepted" $?
    _chain "$work/allfail.log" 5 control
    ! _control_ok "$VERDICT"
    _expect "a control that says KILLED is not accepted" $?

    verdicts="$(awk 'BEGIN { FS = "\t" } { printf "%s ", $3 }' "$results")"
    expected="KILLED SURVIVED INCONCLUSIVE INCONCLUSIVE INCONCLUSIVE VERDICT-ERROR SURVIVED KILLED "
    [[ "$verdicts" == "$expected" ]]
    _expect "the results file holds one line per run, in order, with its verdict" $?
    [[ "$(awk 'BEGIN { FS = "\t" } NF != 9 || $9 != "selftest-campaign" { bad++ } END { print bad + 0 }' "$results")" == 0 ]]
    _expect "every results line has its nine fields, the last its campaign" $?

    # A batch: one run, every member classified against its log with its own titles. Two real
    # mutations of one batched suite; the log fails the first's titles and passes the second's.
    local bline bsuite bm1 bm2 t1 t2 blog
    bline="$(printf '%s\n' "$plan" | grep -m1 '^B')"
    bsuite="$(printf '%s\n' "$bline" | cut -f4)"
    bm1="$(printf '%s\n' "$bline" | cut -f6 | cut -d, -f1)"
    bm2="$(printf '%s\n' "$bline" | cut -f6 | cut -d, -f2)"
    t1="$work/b1.txt"; t2="$work/b2.txt"; blog="$work/batch.log"
    python3 -I -c "$TITLES_PY" "$MANIFEST" "$bm1" "$bsuite" >"$t1"
    python3 -I -c "$TITLES_PY" "$MANIFEST" "$bm2" "$bsuite" >"$t2"
    {
        echo "=== Headless Mode Session Started ==="
        echo "[2026-11-04T10:00:00.000] [SYSTEM] Starting download: ${bsuite}.bin to RAM"
        n=0
        while IFS= read -r line; do n=$((n + 1)); printf '[2026-11-04T10:00:01.000] Cog1  * Test #%d: %s\n[2026-11-04T10:00:01.001] Cog1     -> FAIL\n' "$n" "$line"; done <"$t1"
        while IFS= read -r line; do n=$((n + 1)); printf '[2026-11-04T10:00:01.000] Cog1  * Test #%d: %s\n[2026-11-04T10:00:01.001] Cog1     -> pass\n' "$n" "$line"; done <"$t2"
        echo "[2026-11-04T10:00:09.000] Cog1  * $n Tests - Pass: 0, Fail: 0"
        echo '[2026-11-04T10:00:10.000] [SYSTEM] End marker "END_SESSION" detected - initiating shutdown'
    } >"$blog"
    STUB_LOG="$blog"; STUB_EXIT=5; rm -f "$STUB_COUNT"; RERUN=""
    mkdir -p "$fake/logs"
    suite="$bsuite"
    _reformat() { return 0; }
    _run_batch "$fake" batch-selftest "$bsuite" 60 "$bm1,$bm2" "selftest" >/dev/null
    [[ "$(cat "$STUB_COUNT")" == 1 ]]
    _expect "a batch is one suite run" $?
    [[ "$(tail -2 "$results" | cut -f1,3,8 | tr '\t\n' ' ')" == "$bm1 KILLED batch-selftest $bm2 SURVIVED batch-selftest " ]]
    _expect "each member is judged on its own titles and recorded with its batch" $?
    [[ "$RERUN" == "$bm2"$'\t'"$bsuite"$'\t'60$'\n' ]]
    _expect "only the member not KILLED is queued to run alone" $?

    # Tree paths: only a real directory directly under the base, by a single plain name.
    mkdir -p "$work/base/good" "$work/outside"
    echo keep >"$work/outside/keep"
    ln -s "$work/outside" "$work/base/evil"
    path=0
    for line in "../x" "a/b" "" "." ".." "x..y" "evil" "-rf"; do
        _safe_tree_path "$work/base" "$line" >/dev/null 2>&1 && path=$((path + 1))
    done
    _expect "every unsafe tree name or path is refused" "$path"
    [[ "$(_safe_tree_path "$work/base" good 2>/dev/null)" == "$work/base/good" && "$(_safe_tree_path "$work/base" absent 2>/dev/null)" == "$work/base/absent" ]]
    _expect "a plain name under the base is accepted, present or not" $?
    _drop_tree "$work/base" evil >/dev/null 2>&1
    [[ $? -ne 0 && -f "$work/outside/keep" && -L "$work/base/evil" ]]
    _expect "removing through a symbolic link is refused and removes nothing" $?
    _drop_tree "$work/base" good >/dev/null 2>&1
    [[ ! -e "$work/base/good" ]]
    _expect "a real tree under the base is removed" $?

    # Summary: the last line of each pair counts; pairs of the plan with no line are named.
    local sp sr
    sp="$(printf 'P\t1\ta\ts1\t60\nP\t2\ta\ts2\t60\nP\t3\tb\ts1\t60\nP\t4\tc\ts1\t60\nS\td\ts1\tsurvivor_check: x')"
    sr="$work/summary.tsv"
    {
        echo "# campaign start"
        printf 'a\ts1\tSURVIVED\tl1\t0\tmutant\tt\t-\tS1\n'
        printf 'a\ts1\tKILLED\tl2\t0\tmutant\tt\t-\tS1\n'
        printf 'a\ts2\tINCONCLUSIVE\tl3\t3\tmutant\tt\t-\tS1\n'
        printf 'b\ts1\tKILLED\tl4\t0\tmutant\tt\t-\tS1\n'
        printf 'b\ts1\tSTOPPED\tnone\t-\tmutant\tt\t-\tS1\n'
        printf 'c\ts1\tKILLED\tl9\t0\tmutant\tt\t-\tS0\n'
        printf 'a\ts1\tSURVIVED\tl5\t0\tcontrol\tt\t-\tS1\n'
    } >"$sr"
    line="$(_summary "$sr" "$sp" S1)"
    [[ $? -eq 1 ]] && printf '%s\n' "$line" | grep -q '^summary: KILLED 2$' \
        && printf '%s\n' "$line" | grep -q '^summary: INCONCLUSIVE 1$' \
        && printf '%s\n' "$line" | grep -q '^summary: SURVIVED 0$' \
        && printf '%s\n' "$line" | grep -q 'not yet run 1' \
        && printf '%s\n' "$line" | grep -q 'first pair with no result: c / s1' \
        && printf '%s\n' "$line" | grep -q 'not killed: INCONCLUSIVE  a / s2  log l3' \
        && printf '%s\n' "$line" | grep -q 'not run by design: d / s1' \
        && printf '%s\n' "$line" | grep -q 'control (last): SURVIVED'
    _expect "the summary keeps each pair's last verdict of its campaign, a STOPPED never over it (exit 1)" $?
    printf 'a\ts2\tKILLED\tl6\t0\tmutant\tt\t-\tS1\nc\ts1\tKILLED\tl7\t0\tmutant\tt\t-\tS1\n' >>"$sr"
    _summary "$sr" "$sp" S1 >/dev/null
    _expect "every planned pair KILLED, across the campaign's resumes, is exit 0" $?
    ! _summary "$sr" "$sp" S0 >/dev/null
    _expect "another campaign's lines are not this campaign's verdicts" $?

    # Sealed binaries: a seal of four rows (the live suite, the mutation's tree, the batch's tree, the
    # batch's first member alone), each binary its row's md5.
    local seal sm row_md5 i rows args
    seal="$work/seal"
    mkdir -p "$seal/0001" "$seal/0002" "$seal/0003" "$seal/0004"
    echo "live $suite" >"$seal/0001/$suite.bin"
    echo "mutant $mutation $suite" >"$seal/0002/$suite.bin"
    echo "batch $bm1 $bm2 $bsuite" >"$seal/0003/$bsuite.bin"
    echo "alone $bm1 $bsuite" >"$seal/0004/$bsuite.bin"
    {
        echo "# seal head=$(printf '%040d' 1) scope=$(printf '%040d' 2) pnut=v1.55.12 dirty=0 gate=single-driver made=2026-11-24T00:00:00Z"
        printf '0001/%s.bin\t%s\t320000000\t-\tsrc/regression-tests/%s.spin2\t-\n' "$suite" "$(_md5 "$seal/0001/$suite.bin")" "$suite"
        printf '0002/%s.bin\t%s\t320000000\t-\ttools/logs/seed/%s/src/regression-tests/%s.spin2\tseed=%s\n' \
            "$suite" "$(_md5 "$seal/0002/$suite.bin")" "$mutation" "$suite" "$mutation"
        printf '0003/%s.bin\t%s\t320000000\t-\ttools/logs/seed/batch-selftest/src/regression-tests/%s.spin2\tseed=%s,%s\n' \
            "$bsuite" "$(_md5 "$seal/0003/$bsuite.bin")" "$bsuite" "$bm1" "$bm2"
        printf '0004/%s.bin\t%s\t320000000\t-\ttools/logs/seed/%s/src/regression-tests/%s.spin2\tseed=%s\n' \
            "$bsuite" "$(_md5 "$seal/0004/$bsuite.bin")" "$bm1" "$bsuite" "$bm1"
    } >"$seal/manifest.tsv"
    SEAL_MANIFEST="$seal/manifest.tsv"
    SEAL_MANIFEST_MD5="$(_md5 "$SEAL_MANIFEST")"
    STUB_LOG="$work/allfail.log"; STUB_EXIT=5; rm -f "$STUB_COUNT" "$STUB_COUNT.args"
    _run_suite "$fake" "$suite" "$timeout" "$work/console.txt" "$mutation" "$mutation" >/dev/null
    [[ "$(cat "$STUB_COUNT.args")" == "--download-only $seal/0002/$suite.bin --expect-md5 $(_md5 "$seal/0002/$suite.bin") --manifest-md5 $SEAL_MANIFEST_MD5 -t $timeout" \
       && "$RUN_EXIT" == 5 && -n "$RUN_LOG" ]]
    _expect "a sealed run downloads its tree's row with the row's md5 and the manifest's, and its log is found" $?
    rm -f "$STUB_COUNT" "$STUB_COUNT.args"
    _run_suite "$fake" "$suite" "$timeout" "$work/console.txt" "" "" >/dev/null
    [[ "$(cat "$STUB_COUNT.args")" == "--download-only $seal/0001/$suite.bin --expect-md5 $(_md5 "$seal/0001/$suite.bin") --manifest-md5 $SEAL_MANIFEST_MD5 -t $timeout" ]]
    _expect "the control's sealed run is the live tree's row" $?
    # A refusal by the seal (run_test.sh exit 6) is never retried, its log is no transcript, and the pair is REFUSED
    # with the campaign stopped (3), not judged.
    rm -f "$STUB_COUNT" "$STUB_COUNT.args"
    STUB_LOG="$work/allfail.log"; STUB_EXIT=6
    _run_suite "$fake" "$suite" "$timeout" "$work/console.txt" "$mutation" "$mutation" >/dev/null
    [[ "$RUN_EXIT" == 6 && "$(cat "$STUB_COUNT")" == 1 && -z "$RUN_LOG" ]]
    _expect "a run the seal refuses (exit 6) is not retried and no log is taken as its transcript" $?
    rm -f "$STUB_COUNT"
    _run_pair mutant "$fake" "$mutation" "$suite" "$timeout" "selftest" "$mutation" >/dev/null
    [[ $? -eq 3 && "$(tail -1 "$results" | cut -f1,3,5 | tr '\t' ' ')" == "$mutation REFUSED 6" && "$(cat "$STUB_COUNT")" == 1 ]]
    _expect "a refused pair is recorded REFUSED, run once, and stops the campaign" $?
    STUB_EXIT=5
    rm -f "$STUB_COUNT" "$STUB_COUNT.args"
    _run_suite "$fake" "$suite" "$timeout" "$work/console.txt" "no-such-tree" "no-such-tree" >/dev/null
    [[ "$RUN_EXIT" == 6 && ! -e "$STUB_COUNT" ]]
    _expect "a sealed run with no row is never started, and is a refusal (6)" $?
    _run_pair mutant "$fake" "no-such-tree" "$suite" "$timeout" "selftest" "no-such-tree" >/dev/null
    [[ $? -eq 3 && "$(tail -1 "$results" | cut -f1,3 | tr '\t' ' ')" == "no-such-tree REFUSED" && ! -e "$STUB_COUNT" ]]
    _expect "a pair whose row has gone since the preflight is REFUSED and stops the campaign" $?
    ! _seed_row batch-selftest "$bsuite" "$bm2,$bm1"
    _expect "a batch row for other edits (here, another order) is not taken" $?
    echo "tampered" >>"$seal/0002/$suite.bin"
    ! _seed_row "$mutation" "$suite" "$mutation"
    _expect "a sealed binary that is not its row's md5 is not taken" $?
    echo "mutant $mutation $suite" >"$seal/0002/$suite.bin"
    rm -f "$STUB_COUNT" "$STUB_COUNT.args"; RERUN=""
    _run_batch "$fake" batch-selftest "$bsuite" 60 "$bm1,$bm2" "selftest" >/dev/null
    [[ "$(cat "$STUB_COUNT.args")" == "--download-only $seal/0003/$bsuite.bin --expect-md5 $(_md5 "$seal/0003/$bsuite.bin") --manifest-md5 $SEAL_MANIFEST_MD5 -t 60" ]]
    _expect "a sealed batch is one download of the batch's row" $?
    # The preflight: a plan of one pair and one batch needs both suites live, the pair, the batch and
    # each member alone. The seal lacks the second member alone, and the batch suite's live build
    # when that suite is not the pair's.
    # It also needs the reformat's identify and a formatter.
    local want_missing=3
    [[ "$bsuite" != "$suite" ]] && want_missing=4
    sm="$(printf 'P\t1\t%s\t%s\t60\nB\t2\tbatch-selftest\t%s\t60\t%s,%s\n' "$mutation" "$suite" "$bsuite" "$bm1" "$bm2")"
    rows="$(_manifest_preflight "$sm")"
    [[ $? -ne 0 && "$(printf '%s\n' "$rows" | grep -c '^preflight:')" == "$want_missing" ]] \
        && printf '%s\n' "$rows" | grep -q "$bm2 / $bsuite" \
        && printf '%s\n' "$rows" | grep -q "the reformat's identify" \
        && printf '%s\n' "$rows" | grep -q "holds no formatter"
    _expect "the manifest preflight names each run the seal lacks, the reformat's binaries too, and refuses" $?
    if [[ "$bsuite" != "$suite" ]]; then
        mkdir -p "$seal/0005"; echo "live $bsuite" >"$seal/0005/$bsuite.bin"
        printf '0005/%s.bin\t%s\t320000000\t-\tsrc/regression-tests/%s.spin2\t-\n' "$bsuite" "$(_md5 "$seal/0005/$bsuite.bin")" "$bsuite" >>"$seal/manifest.tsv"
    fi
    mkdir -p "$seal/0006" "$seal/0007" "$seal/0008"; echo "alone $bm2 $bsuite" >"$seal/0006/$bsuite.bin"
    printf '0006/%s.bin\t%s\t320000000\t-\ttools/logs/seed/%s/src/regression-tests/%s.spin2\tseed=%s\n' \
        "$bsuite" "$(_md5 "$seal/0006/$bsuite.bin")" "$bm2" "$bsuite" "$bm2" >>"$seal/manifest.tsv"
    echo "identify" >"$seal/0007/SD_card_identify.bin"; echo "formatter" >"$seal/0008/SD_format_card.bin"
    printf '0007/SD_card_identify.bin\t%s\t320000000\t-\tsrc/UTILS/SD_card_identify.spin2\t-\n' "$(_md5 "$seal/0007/SD_card_identify.bin")" >>"$seal/manifest.tsv"
    printf '0008/SD_format_card.bin\t%s\t320000000\tFORMAT_EXPECT_PSN_HI\tsrc/UTILS/SD_format_card.spin2\t-\n' "$(_md5 "$seal/0008/SD_format_card.bin")" >>"$seal/manifest.tsv"
    _manifest_preflight "$sm" >/dev/null
    _expect "with every run sealed, the manifest preflight passes" $?
    RUN_CARDS=(00000F14)
    rows="$(_manifest_preflight "$sm")"
    [[ $? -ne 0 ]] && printf '%s\n' "$rows" | grep -q "no usable formatter for card 00000F14"
    _expect "with --card, the preflight refuses a seal that holds another card's formatter" $?
    mkdir -p "$seal/0009"; echo "formatter 0F14" >"$seal/0009/SD_format_card.bin"
    printf '0009/SD_format_card.bin\t%s\t320000000\t%s\tsrc/UTILS/SD_format_card.spin2\t-\n' "$(_md5 "$seal/0009/SD_format_card.bin")" \
        "FORMAT_EXPECT_CID,FORMAT_PSN_0_0,FORMAT_PSN_1_0,FORMAT_PSN_2_0,FORMAT_PSN_3_0,FORMAT_PSN_4_0,FORMAT_PSN_5_F,FORMAT_PSN_6_1,FORMAT_PSN_7_4" >>"$seal/manifest.tsv"
    _manifest_preflight "$sm" >/dev/null
    _expect "with --card, the preflight passes once that card's formatter is sealed" $?
    RUN_CARDS=()
    # A mutant whose binary is its suite's live binary would be judged on the live driver: refused.
    cp "$seal/manifest.tsv" "$work/manifest.keep"
    awk -v live="$(_md5 "$seal/0001/$suite.bin")" -v f="0002/$suite.bin" 'BEGIN { FS = OFS = "\t" } $1 == f { $2 = live } { print }' \
        "$work/manifest.keep" >"$seal/manifest.tsv"
    cp "$seal/0001/$suite.bin" "$seal/0002/$suite.bin"
    rows="$(_manifest_preflight "$sm")"
    [[ $? -ne 0 ]] && printf '%s\n' "$rows" | grep -q "is the live binary"
    _expect "the preflight refuses a mutant row that is its suite's live binary" $?
    cp "$work/manifest.keep" "$seal/manifest.tsv"
    echo "mutant $mutation $suite" >"$seal/0002/$suite.bin"
    SEAL_MANIFEST=""

    # The prebuild, its seal and builds stubbed (nothing is compiled, no tree is made): a mutation seed_fault.py
    # refuses is NOT SEALED, and a mutant that builds its suite's live binary is REFUSED; with neither, it seals.
    local pre_out pre_rc
    _prebuild_case() {   # _prebuild_case <build result 0|1> <mutant md5 same|other>: runs _prebuild in a subshell
        (
            SEAL_DIR="$work/preseal"; rm -rf "$SEAL_DIR"; mkdir -p "$SEAL_DIR"; : >"$SEAL_DIR/manifest.tsv"
            TOOLS="$work/pretools"; mkdir -p "$TOOLS"
            printf '#!/bin/sh\nexit 0\n' >"$TOOLS/run_regression.sh"; chmod +x "$TOOLS/run_regression.sh"
            PRE_BUILD="$1" PRE_MD5="$2"
            seal_open() { return 0; }
            seal_close() { return 0; }
            _drop_tree() { return 0; }
            _build_tree() { return "$PRE_BUILD"; }
            seal_add() {   # seal_add <dir> <root> <rt> <src> <content>: a row whose md5 is the live one, or the mutant's own
                local rel="${4#"$ROOT"/}" n md5=00000000000000000000000000000001
                [[ "$5" != - && "$PRE_MD5" == other ]] && md5=00000000000000000000000000000002
                n=$(( $(grep -c . "$1/manifest.tsv") + 1 ))
                printf '%04d/x.bin\t%s\t320000000\t-\t%s\t%s\n' "$n" "$md5" "$rel" "$5" >>"$1/manifest.tsv"
            }
            _prebuild "$(printf 'P\t1\t%s\t%s\t60\n' "$mutation" "$suite")"
        )
    }
    pre_out="$(_prebuild_case 1 other 2>&1)"; pre_rc=$?
    [[ $pre_rc -eq 1 ]] && printf '%s\n' "$pre_out" | grep -q "NOT SEALED: seed_fault.py did not make the tree $mutation"
    _expect "a prebuild of a mutation seed_fault.py refuses is NOT SEALED (exit 1)" $?
    pre_out="$(_prebuild_case 0 same 2>&1)"; pre_rc=$?
    [[ $pre_rc -eq 1 ]] && printf '%s\n' "$pre_out" | grep -q "REFUSED: $mutation / $suite built the live binary"
    _expect "a prebuild of a mutant that builds the live binary is REFUSED (exit 1)" $?
    pre_out="$(_prebuild_case 0 other 2>&1)"; pre_rc=$?
    [[ $pre_rc -eq 0 ]]
    _expect "a prebuild whose trees build and whose mutants differ from the live binaries seals (exit 0)" $?
    # The real _build_tree reads seed_fault.py's exit: a mutation it refuses is no tree.
    ! _build_tree "no-such-mutation-selftest" >/dev/null 2>&1
    _expect "a tree seed_fault.py refuses (its exit status) is not built" $?

    case "$work" in
        "$tmpbase"/seed-campaign-selftest.*) rm -rf -- "$work" ;;
    esac
    if [[ $fails -eq 0 ]]; then
        echo "selftest: all cases behaved"
        return 0
    fi
    echo "selftest: $fails case(s) WRONG"
    return 1
}

# --- Main ------------------------------------------------------------------------------------------
command -v python3 >/dev/null 2>&1 || { echo "seed_campaign.sh: python3 is not on the PATH" >&2; exit 2; }

if [[ "$MODE" == selftest ]]; then
    _selftest
    exit $?
fi

PLAN="$(_plan "$ONLY")" || exit 2
NPAIRS="$(_plan_keys "$PLAN" | grep -c .)"
NMUT="$(_plan_keys "$PLAN" | cut -f1 | sort -u | wc -l | tr -d ' ')"
NRUNS="$(printf '%s\n' "$PLAN" | grep -c -E '^(P|B)')"
NBATCH="$(printf '%s\n' "$PLAN" | grep -c '^B')"
NSKIP="$(printf '%s\n' "$PLAN" | grep -c '^S')"
if [[ "$NPAIRS" -eq 0 ]]; then
    echo "seed_campaign.sh: the plan holds no pair to run" >&2
    exit 2
fi
IDENT="$(_campaign_ident)"

if [[ "$MODE" == summary ]]; then
    _summary "$RESULTS" "$PLAN" "$(_campaign_last_tag "$RESULTS" "$IDENT")"
    exit $?
fi

if [[ "$MODE" == prebuild ]]; then
    echo "seed campaign: PREBUILD -- the binaries of the plan are sealed; nothing is formatted, run or recorded"
    echo "seed campaign: tree $ROOT"
    echo "seed campaign: build $(_build_id)"
    echo "seed campaign: plan $NPAIRS pair(s) from $NMUT mutation(s) in $NRUNS suite run(s), $NBATCH of them batches${ONLY:+; --only $ONLY}$( [[ "$SINGLE" == 1 ]] && echo "; --single")"
    echo "seed campaign: $(_seal_runs "$PLAN" | grep -c .) suite binaries to seal: the control, every run, and every batch member alone"
    _show "$ROOT" python3 -I tools/seed_fault.py --check
    if ! (cd "$ROOT" && python3 -I tools/seed_fault.py --check) </dev/null >/dev/null 2>&1; then
        echo "prebuild: seed_fault.py --check did not come back clean; nothing is sealed"
        exit 2
    fi
    _prebuild "$PLAN"
    exit $?
fi

if [[ "$MODE" == run ]]; then
    mkdir -p "$CAMPAIGN_DIR/logs"
    TRANSCRIPT="$CAMPAIGN_DIR/campaign_$(_stamp).txt"
    exec > >(tee -a "$TRANSCRIPT") 2>&1
    echo "seed campaign: transcript $(_rel "$TRANSCRIPT")"
else
    echo "seed campaign: DRY RUN -- nothing is built, formatted, run or recorded"
fi
echo "seed campaign: tree $ROOT"
echo "seed campaign: build $(_build_id)"
echo "seed campaign: driver md5 $(_md5 "$ROOT/src/micro_sd_fat32_fs.spin2")  manifest md5 $(_md5 "$MANIFEST")"
if [[ -n "$SEAL_MANIFEST" ]]; then
    echo "seed campaign: sealed binaries $SEAL_MANIFEST -- nothing is compiled, no tree is built"
fi
echo "seed campaign: plan $NPAIRS pair(s) from $NMUT mutation(s) in $NRUNS suite run(s), $NBATCH of them batches; $NSKIP pair(s) not run by design${ONLY:+; --only $ONLY}$( [[ "$SINGLE" == 1 ]] && echo "; --single")"
# The campaign this invocation writes to: a new one, or with --resume the last one of this plan and build, whose runs
# with their verdicts recorded are not run again (RESUMING in the header).
DONE_RUNS=" "
if [[ "$RESUME" == 1 ]]; then
    CAMPAIGN_TAG="$(_campaign_last_tag "$RESULTS" "$IDENT")"
    if [[ -z "$CAMPAIGN_TAG" ]]; then
        echo "seed_campaign.sh: --resume: $(_rel "$RESULTS") holds no campaign of this plan and build (identity $IDENT) to resume" >&2
        exit 2
    fi
    RESUME_STATE="$(_resume_state "$RESULTS" "$PLAN" "$CAMPAIGN_TAG")"
    DONE_RUNS=" $(printf '%s\n' "$RESUME_STATE" | awk -F '\t' '$1 == "DONE" { printf "%s ", $2 }')"
    RERUN="$(printf '%s\n' "$RESUME_STATE" | awk -F '\t' 'BEGIN { OFS = "\t" } $1 == "OWED" { print $2, $3, $4 }')"
    [[ -n "$RERUN" ]] && RERUN="$RERUN"$'\n'
    echo "seed campaign: RESUME of campaign $CAMPAIGN_TAG: $(printf '%s' "$DONE_RUNS" | wc -w | tr -d ' ') of $NRUNS run(s) have their verdicts and are not run again; $(printf '%s' "$RERUN" | grep -c .) batch member(s) owe their run alone"
else
    CAMPAIGN_TAG="${IDENT:0:12}-$(_stamp)"
    echo "seed campaign: campaign $CAMPAIGN_TAG (identity $IDENT)"
fi
_run_is_done() { [[ "$DONE_RUNS" == *" $1 "* ]]; }
printf '%s\n' "$PLAN" | awk 'BEGIN { FS = "\t" } $1 == "S" { print "seed campaign: not run by design: " $2 " / " $3 ": " $4 }'
printf '%s\n' "$PLAN" | awk 'BEGIN { FS = "\t" } $1 == "B" { print "seed campaign: run " $2 " is " $3 " on " $4 ": " $6 }'
# The ceiling: the sum of every time limit the campaign can wait out. The control and each pair
# are one reformat and one suite, and the closing reformat is one more. A suite's limit is its
# roster timeout. A reformat's is run_regression.sh's REFORMAT_TIMEOUT at scale 1, which is how
# --reformat-only is called here. Compile and download time, and the one retry an exit 2 gets,
# are outside it.
REFORMAT_SECS="$(sed -n 's/^REFORMAT_TIMEOUT=\$(( *\([0-9][0-9]*\) *\* *TIMEOUT_SCALE *))$/\1/p' "$ROSTER" | head -1)"
if [[ -z "$REFORMAT_SECS" ]]; then
    echo "seed_campaign.sh: cannot read REFORMAT_TIMEOUT from $ROSTER" >&2
    exit 2
fi
SUITE_SECS="$(printf '%s\n' "$PLAN" | awk 'BEGIN { FS = "\t"; s = 0; c = 0 } $1 == "P" || $1 == "B" { s += $5; if (c == 0) c = $5 } END { print s + c }')"
CEILING_SECS=$(( SUITE_SECS + (NRUNS + 2) * REFORMAT_SECS ))
echo "seed campaign: ceiling $(( CEILING_SECS / 3600 )) h $(( CEILING_SECS % 3600 / 60 )) min (${CEILING_SECS} s): $(( NRUNS + 1 )) suite run(s) at their roster timeouts, the control included, and $(( NRUNS + 2 )) reformat(s) at ${REFORMAT_SECS} s; a batch member's run alone, compile, download and retries are not in it"
if [[ -n "${BATON_FILE:-}" ]]; then
    if [[ -f "$BATON_FILE" ]]; then
        echo "seed campaign: baton $BATON_FILE found; beats as ${BATON_HOLDER:-bench}"
    else
        echo "seed campaign: baton $BATON_FILE NOT FOUND -- no heartbeats will be sent"
    fi
else
    echo "seed campaign: BATON_FILE not exported -- no heartbeats (deliberate outside a crossing)"
fi

echo ""
echo "preflight: every mutation's target occurs exactly once"
_show "$ROOT" python3 -I tools/seed_fault.py --check
CHECK_OUT="$( (cd "$ROOT" && python3 -I tools/seed_fault.py --check) </dev/null 2>&1)"
CHECK_STATUS=$?
printf '%s\n' "$CHECK_OUT" | grep -v ': ok$' | grep -v '[[:space:]]ok[[:space:]]' | sed 's/^/    /'
if [[ $CHECK_STATUS -ne 0 ]]; then
    echo "preflight: seed_fault.py --check did not come back clean; nothing is run"
    exit 2
fi
if [[ -n "$SEAL_MANIFEST" ]]; then
    echo "preflight: the sealed binaries hold every run the plan can make"
    if ! seal_bench_check "$SEAL_MANIFEST" "$ROOT" "$SEAL_MANIFEST_MD5"; then
        echo "preflight: the seal cannot be run here: ${SEAL_WHY}; nothing is run"
        exit 2
    fi
    echo "    $SEAL_MANIFEST (md5 $(_md5 "$SEAL_MANIFEST")): head ${SEAL_HEAD:0:7}, pnut-ts $SEAL_PNUT, made $SEAL_MADE"
    if ! _manifest_preflight "$PLAN"; then
        echo "preflight: the seal lacks a run of this plan (above): prebuild it in the container with these --only and --single; nothing is run"
        exit 2
    fi
fi

if [[ "$MODE" == run ]]; then
    printf '# %s %s  tag=%s ident=%s  args:%s%s  build: %s  driver md5 %s  manifest md5 %s%s\n' \
        "$( [[ "$RESUME" == 1 ]] && echo resume || echo campaign )" "$(_utc)" "$CAMPAIGN_TAG" "$IDENT" \
        "${ONLY:+ --only $ONLY}" "$( [[ "$SINGLE" == 1 ]] && echo " --single")" \
        "$(_build_id)" \
        "$(_md5 "$ROOT/src/micro_sd_fat32_fs.spin2")" "$(_md5 "$MANIFEST")" \
        "${SEAL_MANIFEST:+  sealed binaries $SEAL_MANIFEST md5 $(_md5 "$SEAL_MANIFEST")}" >>"$RESULTS"
fi

# The control: the first run still owed, against the live tree. It must say SURVIVED.
FIRST="$(printf '%s\n' "$PLAN" | awk -F '\t' -v done="$DONE_RUNS" '($1 == "P" || $1 == "B") && index(done, " " $2 " ") == 0 { print; exit }')"
if [[ -z "$FIRST" && -n "$RERUN" ]]; then
    FIRST="$(printf '%s' "$RERUN" | awk -F '\t' 'BEGIN { OFS = "\t" } NF >= 3 { print "P", 0, $1, $2, $3; exit }')"
fi
if [[ -z "$FIRST" ]]; then
    echo ""
    echo "resume: every run of campaign $CAMPAIGN_TAG has its verdict; nothing is run"
    _summary "$RESULTS" "$PLAN" "$CAMPAIGN_TAG"
    exit $?
fi
C_SUITE="$(printf '%s\n' "$FIRST" | cut -f4)"
C_TIMEOUT="$(printf '%s\n' "$FIRST" | cut -f5)"
if [[ "$FIRST" == B* ]]; then
    C_MUT="$(printf '%s\n' "$FIRST" | cut -f6 | cut -d, -f1)"
else
    C_MUT="$(printf '%s\n' "$FIRST" | cut -f3)"
fi
echo ""
echo "control: ${C_MUT} / ${C_SUITE} against the UNMUTATED live tree; expected SURVIVED"
_run_pair control "$TOOLS" "$C_MUT" "$C_SUITE" "$C_TIMEOUT" "control"
[[ $? -eq 3 ]] && exit 3
if [[ "$DRY_RUN" != true ]] && ! _control_ok "$VERDICT"; then
    echo "control: said $VERDICT, not SURVIVED. The setup fails these titles on the live driver, so a"
    echo "control: KILLED from this card would mean nothing. The campaign stops before any mutant runs."
    exit 3
fi

CURRENT=""
BUILT=false
while IFS="$(printf '\t')" read -r -u 3 TAG N MUT SUITE TIMEOUT MEMBERS; do
    if [[ "$TAG" == P || "$TAG" == B ]] && _run_is_done "$N"; then
        echo "run ${N} of ${NRUNS}: ${MUT} / ${SUITE} has its verdict in campaign ${CAMPAIGN_TAG}; not run again"
        continue
    fi
    if [[ -n "$SEAL_MANIFEST" ]]; then
        # Sealed binaries: no tree; each run downloads its tree's binary through the live tools/.
        if [[ "$TAG" == B ]]; then
            echo ""
            echo "run ${N} of ${NRUNS}: batch ${MUT} / ${SUITE} (-t ${TIMEOUT}): ${MEMBERS} (sealed)"
            _run_batch "$TOOLS" "$MUT" "$SUITE" "$TIMEOUT" "$MEMBERS" "run ${N} of ${NRUNS}"
            [[ $? -eq 3 ]] && exit 3
        elif [[ "$TAG" == P ]]; then
            echo ""
            echo "run ${N} of ${NRUNS}: ${MUT} / ${SUITE} (-t ${TIMEOUT}) (sealed)"
            _run_pair mutant "$TOOLS" "$MUT" "$SUITE" "$TIMEOUT" "run ${N} of ${NRUNS}" "$MUT"
            [[ $? -eq 3 ]] && exit 3
        fi
        continue
    fi
    if [[ "$TAG" == B ]]; then
        # MUT is the batch's tree name here
        if [[ -n "$CURRENT" ]]; then
            echo "  tree done: ${CURRENT}"
            _drop_tree "$SEED_BASE" "$CURRENT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
            CURRENT=""
        fi
        echo ""
        echo "run ${N} of ${NRUNS}: batch ${MUT} / ${SUITE} (-t ${TIMEOUT}): ${MEMBERS}"
        _drop_tree "$SEED_BASE" "$MUT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
        if ! _build_tree "$MUT" "$MEMBERS"; then
            echo "  seed_fault.py did not make the tree ${MUT}; its members run alone after the batches"
            # Each member gets the batch's line (NOT-BUILT), so a resume finds the batch done and owes the members
            # their runs alone, rather than building the refused tree again.
            for M in ${MEMBERS//,/ }; do
                RERUN="${RERUN}${M}"$'\t'"${SUITE}"$'\t'"${TIMEOUT}"$'\n'
                [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "$M" "$SUITE" NOT-BUILT "" "" mutant "$MUT"
            done
            continue
        fi
        _run_batch "$SEED_BASE/$MUT/tools" "$MUT" "$SUITE" "$TIMEOUT" "$MEMBERS" "run ${N} of ${NRUNS}"
        [[ $? -eq 3 ]] && exit 3
        echo "  tree done: ${MUT}"
        _drop_tree "$SEED_BASE" "$MUT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
        continue
    fi
    [[ "$TAG" == P ]] || continue
    if [[ "$MUT" != "$CURRENT" ]]; then
        if [[ -n "$CURRENT" ]]; then
            echo "  tree done: ${CURRENT}"
            _drop_tree "$SEED_BASE" "$CURRENT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
        fi
        CURRENT="$MUT"
        echo ""
        echo "mutation: ${MUT}"
        _drop_tree "$SEED_BASE" "$MUT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
        if _build_tree "$MUT"; then
            BUILT=true
        else
            BUILT=false
            echo "  seed_fault.py made no tree for ${MUT}; its pairs are recorded NOT-BUILT"
        fi
    fi
    echo "run ${N} of ${NRUNS}: ${MUT} / ${SUITE} (-t ${TIMEOUT})"
    if [[ "$BUILT" != true ]]; then
        [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "$MUT" "$SUITE" NOT-BUILT "" "" mutant
        continue
    fi
    _run_pair mutant "$SEED_BASE/$MUT/tools" "$MUT" "$SUITE" "$TIMEOUT" "run ${N} of ${NRUNS}"
    [[ $? -eq 3 ]] && exit 3
done 3<<<"$PLAN"

if [[ -n "$CURRENT" ]]; then
    echo "  tree done: ${CURRENT}"
    _drop_tree "$SEED_BASE" "$CURRENT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
fi

# Each batch member that was not KILLED runs alone, the one-mutation shape, so a kill or a survival
# is its own and a member that crashed its batch is judged on its own run. Its line follows the
# batch's in the results, and the summary keeps the last.
if [[ -n "$RERUN" ]]; then
    NRE="$(printf '%s' "$RERUN" | grep -c .)"
    echo ""
    echo "alone: ${NRE} batch member(s) not KILLED in their batch run again alone"
    K=0
    while IFS="$(printf '\t')" read -r -u 4 MUT SUITE TIMEOUT; do
        [[ -n "$MUT" ]] || continue
        K=$((K + 1))
        echo ""
        echo "alone ${K} of ${NRE}: ${MUT} / ${SUITE} (-t ${TIMEOUT})"
        if [[ -n "$SEAL_MANIFEST" ]]; then
            _run_pair mutant "$TOOLS" "$MUT" "$SUITE" "$TIMEOUT" "alone ${K} of ${NRE}" "$MUT"
            [[ $? -eq 3 ]] && exit 3
            continue
        fi
        _drop_tree "$SEED_BASE" "$MUT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
        if ! _build_tree "$MUT"; then
            echo "  seed_fault.py made no tree for ${MUT}; recorded NOT-BUILT"
            _append_result "$RESULTS" "$MUT" "$SUITE" NOT-BUILT "" "" mutant
            continue
        fi
        _run_pair mutant "$SEED_BASE/$MUT/tools" "$MUT" "$SUITE" "$TIMEOUT" "alone ${K} of ${NRE}"
        [[ $? -eq 3 ]] && exit 3
        echo "  tree done: ${MUT}"
        _drop_tree "$SEED_BASE" "$MUT" || { echo "  the tree path was refused; the campaign stops"; exit 3; }
    done 4<<<"$RERUN"
fi
echo ""
echo "closing: the card is formatted by the live formatter, as a sweep leaves it"
_baton_beat "seed campaign: closing reformat"
if ! _reformat; then
    echo "closing: REFORMAT FAILED. Recover with: (cd tools && ./run_regression.sh --reformat-only)"
    exit 3
fi

if [[ "$DRY_RUN" == true ]]; then
    echo ""
    echo "dry run: ${NPAIRS} pair(s) from ${NMUT} mutation(s), plus the control; ${NSKIP} pair(s) not run by design"
    exit 0
fi
echo ""
_summary "$RESULTS" "$PLAN" "$CAMPAIGN_TAG"
exit $?
