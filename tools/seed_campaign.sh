#!/bin/bash
#
# seed_campaign.sh - run the seeded-fault campaign on the bench: each mutation in
#                    seed_fault_expected.json against each suite it names, batched
#
# Usage (from tools/, or by absolute path; it finds its own tree):
#   ./seed_campaign.sh [--only NAME[,NAME...]] [--from NAME] [--single]   run the campaign (hardware)
#   ./seed_campaign.sh --dry-run [--only ...] [--from ...] [--single]     print the plan and every command
#   ./seed_campaign.sh --summary [--only ...] [--from ...] [--single]     summarise the results file
#   ./seed_campaign.sh --selftest                                check the classifier chain, no hardware
#
# BATCHES. The pairs of one suite share one suite run when no two of them conflict: two conflict
#   when they edit the same file and either text contains the other's target, or when they name a
#   common must_fail title. The plan is a greedy colouring, most-conflicted first, at most 8 to a
#   batch; a pair with no partner runs alone as before. A batch's tree holds every member's edit
#   (seed_fault.py --batch); its one log is classified once per member, with that member's own
#   titles. A member that is not KILLED in its batch runs again alone after the batches, so a kill
#   another member's edit caused, or a crash it shared, is never the member's verdict. What a batch
#   KILLED gives up: the kill is in a build that carried other edits too. --single plans one run
#   per pair, the shape before batches.
#
# WHAT A RESULT CLAIMS
#   One line per (mutation, suite) pair, with the verdict tools/seed_verdict.py gives that suite's
#   log when the suite ran against the mutated tree:
#     KILLED        every must_fail title of the pair failed
#     SURVIVED      at least one must_fail title passed against the wrong driver
#     INCONCLUSIVE  a title never started, or the suite did not run to its end
#   Plus three verdicts of the campaign's own:
#     NOT-BUILT      seed_fault.py refused to build the mutation's tree; nothing ran
#     VERDICT-ERROR  the classifier could not be run, its exit status and its VERDICT line
#                    disagree, or the log it was given names a different suite
#     STOPPED        the reformat before the pair failed; the campaign stopped there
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
#   The control   the first pair of the plan, run against the UNMUTATED live tree:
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
#                 run_regression.sh retries it. A failed reformat stops the campaign.
#   Then          the tree is removed. After the last pair the card is reformatted once more by
#                 the live formatter, so the campaign never leaves it as a mutant left it.
#
# WHERE THINGS GO (all under tools/logs/seed-campaign/)
#   results.tsv     appended, one line per pair: mutation, suite, verdict, log, run_test.sh exit,
#                   kind (control or mutant), UTC time, and the batch it ran in ("-" when alone).
#                   Lines starting with # record each start.
#   logs/           each suite log, copied out of its tree before the tree is removed, with the
#                   classifier's report (.verdict.txt) and run_test.sh's console (.console.txt)
#   campaign_<stamp>.txt   the transcript of one invocation
#
# RESUMING. The results file is appended, never rewritten. A stopped campaign continues with
#   --from <the mutation it stopped in>; that mutation's suites run again and the summary keeps
#   the LAST line of each pair. --summary prints which pairs of the plan have no result yet.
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
#   The hardware control: the run described above, first in every campaign.
#
# Exit status:
#   0  every pair of the plan ran and was KILLED (and the control said SURVIVED)
#   1  the campaign ran to its end and some pair is not KILLED: the summary lists them
#   2  usage, an unreadable manifest or roster, or a plan or preflight refusal
#   3  stopped: the control did not say SURVIVED, a reformat failed, or a tree path was refused
#   For --selftest: 0 every case behaved, 1 a case did not. For --dry-run: 0, or 2 on a refusal.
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
FROM=""
RUN_EXIT=""
RUN_LOG=""
VERDICT=""

usage() {
    sed -n '6,10p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --only)
            [[ -n "${2:-}" && "${2:-}" != -* ]] || { echo "seed_campaign.sh: --only needs a comma list of mutation names" >&2; exit 2; }
            ONLY="$2"; shift 2 ;;
        --from)
            [[ -n "${2:-}" && "${2:-}" != -* ]] || { echo "seed_campaign.sh: --from needs a mutation name" >&2; exit 2; }
            FROM="$2"; shift 2 ;;
        --single)   SINGLE=1; shift ;;
        --dry-run)  MODE=dry; DRY_RUN=true; shift ;;
        --summary)  MODE=summary; shift ;;
        --selftest) MODE=selftest; shift ;;
        -h|--help)  usage ;;
        *) echo "seed_campaign.sh: unknown option $1" >&2; usage ;;
    esac
done

# --- The plan ------------------------------------------------------------------------------
# P <n> <mutation> <suite> <timeout>   a pair to run, in manifest order
# S <mutation> <suite> <reason>        a pair not run, and why
# The timeout is the suite's entry "SD_RT_<name>.spin2:<secs>" in run_regression.sh, the same
# text that runner splits with ${entry##*:}.
PLAN_PY='
import json, re, sys
manifest_path, roster_path, only_arg, from_arg, single_arg = sys.argv[1:6]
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
if from_arg:
    if from_arg not in selected:
        fail("--from %s is not a mutation of this plan" % from_arg)
    selected = selected[selected.index(from_arg):]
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
        index += 1
        if len(b) == 1:
            print("P\t%d\t%s\t%s\t%s" % (index, b[0], suite, roster[suite]))
        else:
            k += 1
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

_plan() {   # _plan <only> <from>: print the plan, or refuse (exit 2)
    python3 -I -c "$PLAN_PY" "$MANIFEST" "$ROSTER" "$1" "$2" "$SINGLE"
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

_build_tree() {   # _build_tree <name>: 0 when seed_fault.py made the tree
    _show "$ROOT" python3 -I tools/seed_fault.py "$1"
    [[ "$DRY_RUN" == true ]] && return 0
    ( cd "$ROOT" && python3 -I tools/seed_fault.py "$1" ) </dev/null 2>&1 | sed 's/^/    /'
    [[ -d "$SEED_BASE/$1/tools" ]]
}

# --- Card, suite, classifier -----------------------------------------------------------------
_reformat() {   # the live formatter, through the only script that formats
    _show "$TOOLS" ./run_regression.sh --reformat-only
    [[ "$DRY_RUN" == true ]] && return 0
    ( cd "$TOOLS" && ./run_regression.sh --reformat-only ) </dev/null 2>&1 | sed 's/^/    /'
    return "${PIPESTATUS[0]}"
}

_run_suite() {   # _run_suite <tools dir> <suite> <timeout> <console file>; sets RUN_EXIT and RUN_LOG
    local tdir="$1" suite="$2" timeout="$3" console="$4" before f attempt=1
    RUN_EXIT=""
    RUN_LOG=""
    _show "$tdir" ./run_test.sh "../src/regression-tests/${suite}.spin2" -t "$timeout"
    [[ "$DRY_RUN" == true ]] && return 0
    # The log must be one THIS run wrote: the set of the suite's logs before, against after.
    before=$'\n'
    for f in "$tdir/logs/${suite}_"*.log; do
        [[ -e "$f" ]] && before="$before$f"$'\n'
    done
    while :; do
        ( cd "$tdir" && ./run_test.sh "../src/regression-tests/${suite}.spin2" -t "$timeout" ) </dev/null >>"$console" 2>&1
        RUN_EXIT=$?
        if [[ $RUN_EXIT -eq 2 && $attempt -eq 1 ]]; then
            echo "    run_test.sh exit 2: the binary did not reach the P2. Retried once, as run_regression.sh does:"
            _show "$tdir" ./run_test.sh "../src/regression-tests/${suite}.spin2" -t "$timeout"
            attempt=2
            continue
        fi
        break
    done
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

_append_result() {   # _append_result <file> <mutation> <suite> <verdict> <log> <run exit> <kind> [<batch>]
    printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$2" "$3" "$4" "${5:-none}" "${6:--}" "$7" "$(_utc)" "${8:--}" >>"$1"
}

_keep_log() {   # _keep_log <mutation> <suite> <log or ""> <stamp>: copy the log out; print the copy
    local dest
    [[ -n "$3" && -f "$3" ]] || return 0
    dest="$CAMPAIGN_DIR/logs/${1}__$(basename "$3")"
    cp "$3" "$dest" && echo "$dest"
}

# One pair, the same way for the control and for a mutant: reformat, run, keep, classify, record.
# Returns 3 when the reformat failed (the card is then in no known state).
_run_pair() {   # _run_pair <kind> <tools dir> <mutation> <suite> <timeout> <label>
    local kind="$1" tdir="$2" mutation="$3" suite="$4" timeout="$5" label="$6" stamp console kept report
    stamp="$(_stamp)"
    console="$CAMPAIGN_DIR/logs/${mutation}__${suite}__${stamp}.console.txt"
    _baton_beat "seed campaign: $label (${mutation} / ${suite}) reformat"
    if ! _reformat; then
        echo "  REFORMAT FAILED before ${mutation} / ${suite}. The card is in no known state; the campaign stops."
        echo "  Recover with: (cd tools && ./run_regression.sh --reformat-only), then resume with --from ${mutation}"
        [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "$mutation" "$suite" STOPPED "" "" "$kind"
        return 3
    fi
    _baton_beat "seed campaign: $label (${mutation} / ${suite}) suite"
    _run_suite "$tdir" "$suite" "$timeout" "$console"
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
        echo "  Recover with: (cd tools && ./run_regression.sh --reformat-only), then resume with --from <its first member>"
        [[ "$DRY_RUN" == true ]] || _append_result "$RESULTS" "${members%%,*}" "$suite" STOPPED "" "" mutant "$batch"
        return 3
    fi
    _baton_beat "seed campaign: $label (${batch} / ${suite}) suite"
    _run_suite "$tdir" "$suite" "$timeout" "$console"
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
# Reads every line of the results file and keeps the LAST verdict of each pair. Exit 0 when every
# pair of the plan has a KILLED line, 1 otherwise.
_summary() {   # _summary <results file> <plan text>
    local results="$1" plan="$2" keys skips
    keys="$(_plan_keys "$plan")"
    skips="$(printf '%s\n' "$plan" | awk 'BEGIN { FS = "\t" } $1 == "S" { print $2 " / " $3 ": " $4 }')"
    echo "summary: results file $(_rel "$results")"
    if [[ -n "$skips" ]]; then
        printf '%s\n' "$skips" | sed 's/^/summary: not run by design: /'
    fi
    if [[ ! -f "$results" ]]; then
        echo "summary: no results yet"
        return 1
    fi
    PLAN_KEYS="$keys" awk '
        BEGIN {
            FS = "\t"
            n = split(ENVIRON["PLAN_KEYS"], k, "\n")
            for (i = 1; i <= n; i++) if (k[i] != "") { planned[k[i]] = 1; order[++np] = k[i] }
        }
        /^#/ { next }
        NF < 6 { next }
        $6 == "control" { control = $3 "  " $1 " / " $2 "  log " $4 "  run_test.sh exit " $5; next }
        $6 == "mutant" { key = $1 "\t" $2; verdict[key] = $3; logname[key] = $4; runexit[key] = $5 }
        END {
            print "summary: control (last): " (control != "" ? control : "none recorded")
            ran = 0; notrun = 0; first = ""
            for (i = 1; i <= np; i++) {
                key = order[i]
                if (key in verdict) { ran++; count[verdict[key]]++ }
                else { notrun++; if (first == "") first = key }
            }
            print "summary: planned pairs " np "; with a result " ran "; not yet run " notrun
            split("KILLED SURVIVED INCONCLUSIVE NOT-BUILT VERDICT-ERROR STOPPED", words, " ")
            for (w = 1; w <= 6; w++) print "summary: " words[w] " " (count[words[w]] + 0)
            for (i = 1; i <= np; i++) {
                key = order[i]
                if ((key in verdict) && verdict[key] != "KILLED") {
                    split(key, part, "\t")
                    print "summary: not killed: " verdict[key] "  " part[1] " / " part[2] "  log " logname[key] "  run_test.sh exit " runexit[key]
                }
            }
            if (first != "") {
                split(first, part, "\t")
                print "summary: first pair with no result: " part[1] " / " part[2] "  (resume with --from " part[1] ")"
            }
            exit (np > 0 && notrun == 0 && (count["KILLED"] + 0) == np) ? 0 : 1
        }' "$results"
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

    # The plan, from the real manifest and the real roster.
    plan="$(_plan "" "")"
    _expect "the plan is built from the manifest and the roster" $?
    count_p="$(_plan_keys "$plan" | grep -c .)"
    count_s="$(printf '%s\n' "$plan" | grep -c '^S')"
    [[ "$(_plan_keys "$plan" | sort | uniq -d | grep -c .)" -eq 0 ]]
    _expect "no pair is planned twice across the single runs and the batches" $?
    local single_plan
    single_plan="$(SINGLE=1 _plan "" "")"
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

    ! _plan "no-such-mutation" "" >/dev/null 2>&1
    _expect "--only with an unknown name is refused" $?
    ! _plan "" "no-such-mutation" >/dev/null 2>&1
    _expect "--from with an unknown name is refused" $?
    ! _plan "$mutation" "$second" >/dev/null 2>&1
    _expect "--from outside the --only list is refused" $?
    [[ "$(_plan_keys "$(_plan "$mutation" "")" | cut -f1 | sort -u)" == "$mutation" ]]
    _expect "--only $mutation plans that mutation alone" $?
    [[ "$(SINGLE=1 _plan "" "$second" | awk 'BEGIN { FS = "\t" } $1 == "P" && !done { print $3; done = 1 }')" == "$second" ]]
    _expect "--from $second starts the plan there" $?

    # A stub run_test.sh in a tree of its own: it copies STUB_LOG into its logs/ under a name no
    # earlier call used (when given), counts its calls in STUB_COUNT, and exits STUB_EXIT.
    fake="$work/fake/tools"
    mkdir -p "$fake/logs"
    stub="$fake/run_test.sh"
    {
        echo '#!/bin/bash'
        echo 'n=$(cat "$STUB_COUNT" 2>/dev/null || echo 0); n=$((n + 1)); echo "$n" > "$STUB_COUNT"'
        echo 'all=$(cat "$STUB_COUNT.all" 2>/dev/null || echo 0); all=$((all + 1)); echo "$all" > "$STUB_COUNT.all"'
        echo 'base=$(basename "$1" .spin2)'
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
    [[ "$(awk 'BEGIN { FS = "\t" } NF != 8 { bad++ } END { print bad + 0 }' "$results")" == 0 ]]
    _expect "every results line has its eight fields" $?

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
        printf 'a\ts1\tSURVIVED\tl1\t0\tmutant\tt\n'
        printf 'a\ts1\tKILLED\tl2\t0\tmutant\tt\n'
        printf 'a\ts2\tINCONCLUSIVE\tl3\t3\tmutant\tt\n'
        printf 'b\ts1\tKILLED\tl4\t0\tmutant\tt\n'
        printf 'a\ts1\tSURVIVED\tl5\t0\tcontrol\tt\n'
    } >"$sr"
    line="$(_summary "$sr" "$sp")"
    [[ $? -eq 1 ]] && printf '%s\n' "$line" | grep -q '^summary: KILLED 2$' \
        && printf '%s\n' "$line" | grep -q '^summary: INCONCLUSIVE 1$' \
        && printf '%s\n' "$line" | grep -q '^summary: SURVIVED 0$' \
        && printf '%s\n' "$line" | grep -q 'not yet run 1' \
        && printf '%s\n' "$line" | grep -q 'first pair with no result: c / s1' \
        && printf '%s\n' "$line" | grep -q 'not killed: INCONCLUSIVE  a / s2  log l3' \
        && printf '%s\n' "$line" | grep -q 'not run by design: d / s1' \
        && printf '%s\n' "$line" | grep -q 'control (last): SURVIVED'
    _expect "the summary keeps each pair's last line and names what is missing (exit 1)" $?
    printf 'a\ts2\tKILLED\tl6\t0\tmutant\tt\nc\ts1\tKILLED\tl7\t0\tmutant\tt\n' >>"$sr"
    _summary "$sr" "$sp" >/dev/null
    _expect "every planned pair KILLED is exit 0" $?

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

PLAN="$(_plan "$ONLY" "$FROM")" || exit 2
NPAIRS="$(_plan_keys "$PLAN" | grep -c .)"
NMUT="$(_plan_keys "$PLAN" | cut -f1 | sort -u | wc -l | tr -d ' ')"
NRUNS="$(printf '%s\n' "$PLAN" | grep -c -E '^(P|B)')"
NBATCH="$(printf '%s\n' "$PLAN" | grep -c '^B')"
NSKIP="$(printf '%s\n' "$PLAN" | grep -c '^S')"
if [[ "$NPAIRS" -eq 0 ]]; then
    echo "seed_campaign.sh: the plan holds no pair to run" >&2
    exit 2
fi

if [[ "$MODE" == summary ]]; then
    _summary "$RESULTS" "$PLAN"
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
echo "seed campaign: plan $NPAIRS pair(s) from $NMUT mutation(s) in $NRUNS suite run(s), $NBATCH of them batches; $NSKIP pair(s) not run by design${ONLY:+; --only $ONLY}${FROM:+; --from $FROM}$( [[ "$SINGLE" == 1 ]] && echo "; --single")"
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

if [[ "$MODE" == run ]]; then
    printf '# campaign %s  args:%s%s  build: %s  driver md5 %s  manifest md5 %s\n' "$(_utc)" \
        "${ONLY:+ --only $ONLY}" "${FROM:+ --from $FROM}" \
        "$(_build_id)" \
        "$(_md5 "$ROOT/src/micro_sd_fat32_fs.spin2")" "$(_md5 "$MANIFEST")" >>"$RESULTS"
fi

# The control: the first pair, against the live tree. It must say SURVIVED.
FIRST="$(printf '%s\n' "$PLAN" | grep -m1 -E '^(P|B)')"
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
        _show "$ROOT" python3 -I tools/seed_fault.py --batch "$MUT" "$MEMBERS"
        if [[ "$DRY_RUN" != true ]]; then
            ( cd "$ROOT" && python3 -I tools/seed_fault.py --batch "$MUT" "$MEMBERS" ) </dev/null 2>&1 | sed 's/^/    /'
            if [[ ! -d "$SEED_BASE/$MUT/tools" ]]; then
                echo "  seed_fault.py made no tree for ${MUT}; its members run alone after the batches"
                for M in ${MEMBERS//,/ }; do RERUN="${RERUN}${M}"$'\t'"${SUITE}"$'\t'"${TIMEOUT}"$'\n'; done
                continue
            fi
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
_summary "$RESULTS" "$PLAN"
exit $?
