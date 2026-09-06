#!/usr/bin/env bash
#
# check_results_landed.sh -- does the document that COMMISSIONED a run record what came back?
#
# ⭐ THE RULE, approved 2026-09-06 (INSTRUMENT-REPAIR-SPRINT-PLAN.md §13.2):
#
#     A CROSSING IS NOT COMPLETE UNTIL THE DOCUMENT THAT COMMISSIONED THE WORK RECORDS
#     WHAT CAME BACK. A hand-back, a run note, a .cap file or a commit message is where a
#     result ARRIVES; it is not where a result LANDS. Retirement is due WHEN THE HAND-BACK
#     IS READ, in the same commit -- because "arbitrarily late" is precisely the defect.
#     Both directions: a commission with no arrival must stay LIVE. Retiring an UNRUN
#     commission hides work exactly as badly as leaving a spent one live. Never by
#     deletion. Where two sites carry the same fact, the DOCUMENT governs and the code
#     cites it (SD-EDGE-MEASUREMENT-RECORD.md:318-321).
#
# WHY THIS EXISTS. The 2026-09-06 audit found four independent instances of a result that
# was produced and a commission that was never retired: round 78 ran crossing 27 while the
# block stayed the run sheet's LIVE order; the bit-centring brief was answered and untouched
# since 2026-08-27; B5 banked t_entry / t_exit / hp=6 into NO research document; #133/#134
# each named a limb no task carried. ⭐⭐ That is also why "the task text went stale" keeps
# firing -- a task goes stale BECAUSE the answer that falsified it landed where the task's
# reader never looks.
#
# ⭐⭐ "ANSWERED NULL" LANDS AS ANSWERED. This checks only THAT a result record exists,
# ⛔ never whether the result was substantive. Round 78 advanced nothing and is LANDED.
# Judging substance would re-create the exact bug being repaired, because feeling that a
# null result is unwritable is what leaves the commission live.
#
# THREE ARENAS, three different commission/arrival/landing triples:
#
#   1  run-sheet crossings   commission ROUND-16-RUN-SHEET.md heading blocks
#                            arrival    SOCKET-SHMOO-RUN-NOTES.md ROUND headings (the BENCH
#                                       writes these -- a different agent, a different file,
#                                       which is the anti-self-certification property)
#                            landing    the run-sheet block itself: SPENT + a RESULT record
#   2  measurement rows      commission cap_measure.py PREREGISTRATION
#                            arrival    check_measurement_coverage.sh over the .cap archive
#                            landing    SD-EDGE-MEASUREMENT-RECORD.md section 2 tables
#   3  the mint              commission <!-- commission: ID -- --> markers
#                            landing    <!-- landed: ID -- --> markers, whose by= MUST
#                                       resolve to an arrival THIS detector finds itself
#
# ⛔ git log subjects are NOT an arrival source, in any arena. The crossing commit marks the
# order being SENT; the hand-back marks the run HAPPENING. They disagree by design, and
# believing the commit is how a commission looks discharged before the bench has run.
#
# ⛔ THE DETECTOR MUST NOT BE STEERABLE BY THE THING IT INSPECTS. Arena 1's live/spent marker
# is read from the HEADING LINE ONLY, exactly as tools/baton_flip.sh:125-133 does, because
# prose explaining this very rule once contained the phrase and made the flip refuse a
# correctly filled sheet. Arena 3 skips fenced code blocks for the same reason.
#
# ⛔ A DISCOVERY FAILURE IS NOT A ZERO. Every empty ledger REFUSES (exit 2). Discovering
# nothing is not the same as nothing being commissioned.
#
# EXIT CODES
#   2  REFUSE -- a ledger is missing, an extractor self-test failed, or a ledger came back
#      empty. Nothing this run printed can be believed.
#   1  at least one NOT-LANDED: a result arrived and its commission is still asking.
#   0  the narrow claim (see the bottom of this file) holds.
#
# ⛔ NOT WIRED INTO tools/baton_flip.sh OR ANY HOOK, and deliberately (§13.4): at the time of
# writing four crossings are NOT-LANDED, so wiring it would refuse the bench's first flip.
# Wiring happens after «#176» normalises them. ADVISORY ONLY until then, and ⛔ do not tune
# the anchors until it is green -- a gate green on arrival would provably have missed
# audit instance 3.
#
# Run it from tools/, or from anywhere: it locates the tree itself.

set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; BOLD=$'\033[1m'; NC=$'\033[0m'

SHEET="DOCs/Plans/ROUND-16-RUN-SHEET.md"
NOTES="DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md"
RECORD="DOCs/Research/SD-EDGE-MEASUREMENT-RECORD.md"
PREREG="tools/cap_measure.py"
CAPDIR="$ROOT/TEMP-NO-COMMIT"

# The historical control. ⭐ FIXED SHAS, BOTH LIMBS, so neither can drift into agreement:
# crossing 27 reads NOT-LANDED (ran, still the live order) at the first, and LANDED at the
# second, after «#174» retired the block in place. An instrument shown only healthy input is
# the defect this sprint exists to repair, so this runs on EVERY invocation, not on request.
HIST_RED_SHA="974bd45";  HIST_RED_WANT="NOT-LANDED (ran, still the live order)"
HIST_GRN_SHA="1e11aae";  HIST_GRN_WANT="LANDED"

NO_CAPS=0
case "${1:-}" in
    "")                   ;;
    --no-caps)  NO_CAPS=1 ;;
    --selftest-history)   ;;   # accepted and ignored: it ALWAYS runs. Retained so an
                               # invocation that names it explicitly still works.
    -h|--help)
        echo "Usage: $0 [--no-caps]"
        echo ""
        echo "  Reports, per commission, whether the document that asked the question"
        echo "  records the answer. Three arenas; see the header of this script."
        echo ""
        echo "  --no-caps            Skip arena 2 (the .cap archive is untracked, so a"
        echo "                       fresh clone legitimately has none)."
        echo "  --selftest-history   No-op: the historical control runs on every invocation."
        echo ""
        echo "  Exit: 2 REFUSE, 1 at least one NOT-LANDED, 0 the claim holds."
        exit 0 ;;
    *)  echo "Unknown option: $1" >&2; echo "Usage: $0 [--no-caps]   (try --help)" >&2; exit 2 ;;
esac

for f in "$SHEET" "$NOTES" "$PREREG" "$RECORD"; do
    if [[ ! -f "$ROOT/$f" ]]; then
        echo ""
        echo -e "${RED}REFUSING -- ledger missing: $f${NC}"
        echo "  A commission ledger that is not there is not a ledger with nothing in it."
        exit 2
    fi
done

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

# ---------------------------------------------------------------------------
# Arenas 1 and 3, plus BOTH mandatory self-tests, in one python pass.
# ---------------------------------------------------------------------------
# The join lives in the scratch dir, not in tools/: this script is one deliverable,
# and a helper left behind on disk is a second thing to keep in step with it.
JOIN="$WORK/join.py"
run_py() { python3 "$JOIN" "$@"; }

cat > "$JOIN" <<'PYEOF'
"""Joins for check_results_landed.sh. Not a standalone tool -- the shell frame owns the
contract, the colours and the exit codes it reports."""
import glob, os, re, subprocess, sys

ROOT, MODE = sys.argv[1], sys.argv[2]
SHEET  = "DOCs/Plans/ROUND-16-RUN-SHEET.md"
NOTES  = "DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md"
RED, GRN, YEL, CYN, BLD, NC = ("\033[0;31m", "\033[0;32m", "\033[1;33m",
                               "\033[0;36m", "\033[1m", "\033[0m")

# --- arena 1 extractors -----------------------------------------------------
# The commission anchor is a HEADING, per baton_flip.sh:125-133. Prose cannot carry it.
CMS = re.compile(r'^#\s.*BENCH RUN ORDER.*CROSSING (\d+)\.')
# The arrival anchor is the bench's own hand-back heading, in the bench's own file.
ARR = re.compile(r'^# ROUND (\d+) — [^—]*?\bCROSSING (\d+)\s*(?:—|\(|$)')
LIVE_MARK, SPENT_MARK = 'THIS IS THE ORDER', 'SPENT'
# A RESULT record in the block body: the sheet's own convention, "**RESULT:" or "**RESULT.",
# optionally behind a run of marker glyphs. ⛔ Tightened by READING the blocks (17-27), never
# by loosening until green: a bare "RESULT" anywhere in prose is NOT a record, or every block
# that merely discusses results would read as landed.
# A result record is **RESULT followed by ANY of : . -- or an em/en dash. The dash forms are
# NOT a loosening toward green -- crossing 24 carries a genuine record written
# `**RESULT -- a textbook sawtooth:**`, and rejecting it on punctuation would make the gate
# report a false absence. The anchor is fixed by READING the blocks (design phase 1's own rule),
# never by widening until the count goes green. What is still refused is a block with NO record.
RES_BODY = re.compile(r'^(?:[^\w\s]+ )?\*\*RESULT\s*[:.—–-]', re.M)

# A commission may also be retired WITHOUT a result, legitimately, when its premise died before it
# ran. Crossing 19 is the worked example: `SUPERSEDED IN ITS PREMISE`. That is RETIRED-UNRUN, not
# NOT-LANDED -- the reason IS the record, and demanding a result it never produced would be
# demanding an invention.
RETIRED_REASON = re.compile(r'\*\*SUPERSEDED IN ITS PREMISE\b|\bSUPERSEDED IN ITS PREMISE\b')
# A heading may carry the record instead, but only when it says the run HAPPENED and then
# names the outcome -- "RAN 2026-09-06 (ROUND 78); RESULT NULL". The bare word was the
# prototype's deliberately loose form and would match any heading that mentions results.
RES_HEAD = re.compile(r'\bRAN\b.*?\bRESULT\b\s*(?::|[A-Z])')


def show(rev, path):
    if rev is None:
        with open(os.path.join(ROOT, path)) as fh:
            return fh.read().split("\n")
    p = subprocess.run(["git", "-C", ROOT, "show", "%s:%s" % (rev, path)],
                       capture_output=True, text=True)
    return p.stdout.split("\n")


def arrivals_of(notes):
    """crossing -> round, from the BENCH's hand-back headings."""
    out = {}
    for line in notes:
        m = ARR.match(line)
        if m:
            out[int(m.group(2))] = int(m.group(1))
    return out


def arena1(rev=None):
    """-> (rows, arrivals) with rows = [(crossing, verdict)], or (None, None) on refusal."""
    sheet, notes = show(rev, SHEET), show(rev, NOTES)
    arr = arrivals_of(notes)
    idx = [(int(m.group(1)), i, line) for i, line in enumerate(sheet)
           for m in [CMS.match(line)] if m]
    if not idx or not arr:
        return None, None
    lowest_arrival = min(arr)
    rows = []
    for n, (c, i, head) in enumerate(idx):
        end = idx[n + 1][1] if n + 1 < len(idx) else len(sheet)
        body = "\n".join(sheet[i:end])
        live = LIVE_MARK in head
        spent = SPENT_MARK in head
        result = bool(RES_HEAD.search(head)) or bool(RES_BODY.search(body)) or bool(RETIRED_REASON.search(body))
        arrived = c in arr
        # ⚠ Crossings below the first one the heading convention covers predate it. They are
        # UNKNOWN-ERA -- never OPEN (that would commission the bench to re-run history) and
        # never LANDED (nothing was checked).
        if not arrived and c < lowest_arrival:
            v = "UNKNOWN-ERA (predates the CROSSING heading convention)"
        elif arrived and live:
            v = "NOT-LANDED (ran, still the live order)"
        elif arrived and spent and result:
            v = "LANDED"
        elif arrived and spent:
            v = "NOT-LANDED (spent, no RESULT record)"
        elif not arrived and live:
            v = "OPEN (commissioned, not yet run -- the plan, not a failure)"
        elif not arrived and spent:
            v = "RETIRED-UNRUN (must carry a reason -- retiring an unrun commission hides work)"
        else:
            v = "UNKNOWN (heading marks the block neither live nor spent)"
        rows.append((c, v))
    return rows, arr


# --- arena 3 extractors -----------------------------------------------------
MARK = re.compile(r'^<!--\s*(commission|landed):\s*([A-Za-z0-9.\-]+)\s*·\s*(.*?)\s*-->\s*$')
IDENT = re.compile(r'^[A-Z][A-Z0-9]*-[A-Z0-9.]+$')
VERDICTS = {"answered", "answered-null", "not-reachable", "superseded", "unknown"}
FENCE = re.compile(r'^\s*(```|~~~)')
# ⭐ Candidate sites are COMPUTED, never listed. A hand-maintained list of places that ought
# to carry a commission certifies only the history of the list.
SITE = re.compile(r'^\*\*HARVEST|^#+ .*[Pp]re-registered')


def scan_markers(lines):
    """-> ([(kind, id, attrs, lineno)], nsites, ncarrying) over ONE file's lines.

    A candidate site CARRIES a commission when a `commission:` marker appears inside that
    site's own block -- from the site line to the next candidate site or the next Markdown
    heading, whichever comes first. ⚠ Co-location IS the link, deliberately: a pointer from
    the marker to the site would be the hand-maintained mapping this gate exists to abolish.
    Fenced blocks are skipped throughout (the idiom is check_doc_counts.sh:111-116) so that a
    document quoting the marker syntax while EXPLAINING it cannot steer the detector."""
    out, sites, fenced, cur = [], [], False, None
    for n, line in enumerate(lines, 1):
        if FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        if SITE.match(line):
            cur = [n, False]
            sites.append(cur)
        elif cur is not None and line.startswith("#"):
            cur = None          # the site's block ends at the next heading
        m = MARK.match(line)
        if m:
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(3)))
            for k, v in re.findall(r'(\w+)=([^\s"]+)', m.group(3)):
                attrs.setdefault(k, v)
            out.append((m.group(1), m.group(2), attrs, n))
            if cur is not None and m.group(1) == "commission":
                cur[1] = True
    return out, len(sites), len([s for s in sites if s[1]])


def by_resolves(by, arrivals, caps):
    """⭐⭐ THE LOAD-BEARING DEFENCE. A landed: marker's by= must name an arrival THIS
    detector finds independently -- a ROUND, a CROSSING, or a .cap on disk. A by= naming
    nothing reachable renders UNKNOWN, never LANDED, so a marker cannot manufacture a green
    by asserting one. ⛔ Do not relax this to "any non-empty string"."""
    tokens = 0
    for r in re.findall(r'\bROUND\s+(\d+)', by):
        tokens += 1
        if int(r) not in set(arrivals.values()):
            return False
    for c in re.findall(r'\bCROSSING\s+(\d+)', by):
        tokens += 1
        if int(c) not in arrivals:
            return False
    for cap in re.findall(r'\b([\w\-.]+\.cap)\b', by):
        tokens += 1
        if cap not in caps:
            return False
    return tokens > 0


def arena3(arrivals, caps):
    """-> (rows, nsites, ncarrying). rows = [(id, verdict, where)]."""
    marks, nsites, ncarrying = [], 0, 0
    for path in sorted(glob.glob(os.path.join(ROOT, "DOCs/Plans/*.md"))):
        with open(path, errors="replace") as fh:
            got, ns, nc = scan_markers(fh.read().split("\n"))
        nsites += ns
        ncarrying += nc
        rel = os.path.relpath(path, ROOT)
        marks += [(k, i, a, "%s:%d" % (rel, n)) for k, i, a, n in got]
    seen = {}
    for _, ident, _, _ in marks:
        seen[ident] = seen.get(ident, 0) + 1
    commissions = {i: w for k, i, a, w in marks if k == "commission"}
    landed = {i: (a, w) for k, i, a, w in marks if k == "landed"}
    rows = []
    for ident in sorted(set(commissions) | set(landed)):
        where = commissions.get(ident) or landed[ident][1]
        if seen[ident] > (2 if ident in commissions and ident in landed else 1):
            rows.append((ident, "UNKNOWN (duplicate id -- an id must be unique tree-wide)", where))
            continue
        if not IDENT.match(ident):
            rows.append((ident, "UNKNOWN (id is not [A-Z][A-Z0-9]*-[A-Z0-9.]+)", where))
        elif ident not in commissions:
            rows.append((ident, "UNKNOWN (landed: with no commission: to retire)", where))
        elif ident not in landed:
            rows.append((ident, "OPEN (commissioned, no landed: marker yet)", where))
        else:
            attrs = landed[ident][0]
            verdict = attrs.get("verdict", "")
            by = attrs.get("by", "")
            if verdict not in VERDICTS:
                rows.append((ident, "UNKNOWN (verdict %r outside the closed set)" % verdict, where))
            elif not by_resolves(by, arrivals, caps):
                rows.append((ident, "UNKNOWN (by=%r resolves to no arrival this detector "
                                    "can find)" % by, where))
            else:
                rows.append((ident, "LANDED", where))
    return rows, nsites, ncarrying


# --- self-test 1: the extractors prove themselves BEFORE they are believed ---
# check_plan_progress.sh:63-75 is the model, and the failure it records is the reason: "no
# marker found" and "the search cannot find the marker" print the same thing, so a broken
# anchor reports a clean tree. They are separated here, and a miss REFUSES.
FIX_SHEET = [
    "# BENCH RUN ORDER — 2026-01-01, CROSSING 91. *** SPENT — collapsed. ***",
    "**RAN.** the fixture arm.",
    "**RESULT:** the fixture answer, recorded where the question was asked.",
    "",
    "# BENCH RUN ORDER — 2026-01-02, CROSSING 92. THIS IS THE ORDER",
    "Prose that says SPENT and THIS IS THE ORDER and RESULT, none of which counts",
    "because none of it is on a heading line.",
]
FIX_NOTES = ["# ROUND 900 — bench. CROSSING 91 — the fixture hand-back",
             "body", "# ROUND 901 — bench. CROSSING 92 — the fixture hand-back"]
FIX_A3 = [
    '<!-- commission: BC-Q2 · asks="the fixture question" -->',
    '<!-- landed: BC-Q2 · verdict=answered · by="ROUND 900, CROSSING 91" · 2026-01-03 -->',
    '<!-- commission: BC-Q3 · asks="a question whose by= names nothing" -->',
    '<!-- landed: BC-Q3 · verdict=answered · by="ROUND 4242" · 2026-01-03 -->',
    '<!-- commission: BC-Q4 · asks="a question with a verdict outside the set" -->',
    '<!-- landed: BC-Q4 · verdict=probably · by="CROSSING 91" · 2026-01-03 -->',
    '<!-- commission: BC-Q5 · asks="never answered" -->',
    "```",
    '<!-- commission: BC-Q9 · asks="inside a fence, must be invisible" -->',
    "```",
    "## 9. Pre-registered readings -- a candidate site that CARRIES one",
    '<!-- commission: BC-Q6 · asks="co-located with its site" -->',
    "**HARVEST:** a candidate site that carries NO commission.",
]


def selftest():
    fails = []
    if not CMS.match(FIX_SHEET[0]):
        fails.append("commission anchor does not match a known-good run-sheet heading")
    if not ARR.match(FIX_NOTES[0]):
        fails.append("arrival anchor does not match a known-good hand-back heading")
    if SPENT_MARK not in FIX_SHEET[0] or LIVE_MARK not in FIX_SHEET[4]:
        fails.append("live/spent heading markers not found on headings that carry them")
    if LIVE_MARK in FIX_SHEET[0] or SPENT_MARK in FIX_SHEET[4]:
        fails.append("live/spent markers found on the WRONG heading")
    if not RES_BODY.search("\n".join(FIX_SHEET[:4])):
        fails.append("RESULT record not found in a body that carries one")
    if RES_BODY.search("\n".join(FIX_SHEET[4:])):
        fails.append("RESULT record found in prose that only mentions the word")
    if not RES_HEAD.search("SPENT — RAN 2026-09-06 (ROUND 78); RESULT NULL."):
        fails.append("heading RESULT record not found in a heading that carries one")
    if RES_HEAD.search("# INSTALL THE RESULT-LANDING MECHANISM"):
        fails.append("heading RESULT record found in a heading that merely says the word")
    marks, nsites, ncarry = scan_markers(FIX_A3)
    if nsites != 2:
        fails.append("candidate-site anchor counted %d, expected 2" % nsites)
    if ncarry != 1:
        fails.append("site/commission co-location counted %d carrying, expected 1" % ncarry)
    if len([m for m in marks if m[1] == "BC-Q9"]):
        fails.append("a marker inside a fenced block was not skipped")
    arr = {91: 900, 92: 901}
    if not by_resolves('ROUND 900, CROSSING 91', arr, set()):
        fails.append("by= that names a real arrival did not resolve")
    if by_resolves('ROUND 4242', arr, set()):
        fails.append("⭐ by= that names NO arrival resolved -- a spoof could manufacture a green")
    if by_resolves('', arr, set()):
        fails.append("an empty by= resolved")
    got = {}
    for k, i, a, _ in marks:
        got.setdefault(i, {})[k] = a
    if got.get("BC-Q4", {}).get("landed", {}).get("verdict") in VERDICTS:
        fails.append("a verdict outside the closed set was accepted")
    if got.get("BC-Q2", {}).get("commission", {}).get("asks") != "the fixture question":
        fails.append("commission attributes did not parse")
    rows, arrn = arena1(rev=None)
    if rows is None:
        fails.append("the live ledgers yielded no commissions or no arrivals")
    return fails


# --- self-test 2: the HISTORICAL control, both limbs, fixed shas -------------
def history(sha, crossing):
    rows, _ = arena1(rev=sha)
    if rows is None:
        return None
    for c, v in rows:
        if c == crossing:
            return v
    return None


# --- modes ------------------------------------------------------------------
if MODE == "selftest":
    f = selftest()
    for line in f:
        print("    %s" % line)
    sys.exit(2 if f else 0)

if MODE == "history":
    sha, crossing, want = sys.argv[3], int(sys.argv[4]), sys.argv[5]
    got = history(sha, crossing)
    print(got if got is not None else "<no verdict produced>")
    sys.exit(0 if got == want else 2)

if MODE == "arena1":
    rows, arr = arena1()
    if rows is None:
        sys.exit(2)
    print("  %-10s %s" % ("crossing", "verdict"))
    bad = 0
    for c, v in rows:
        if v.startswith("NOT-LANDED"):
            col, bad = RED, bad + 1
        elif v.startswith("LANDED"):
            col = GRN
        elif v.startswith("OPEN"):
            col = CYN
        else:
            col = YEL
        print("  %s%-10d %s%s" % (col, c, v, NC))
    print()
    print("  %d commission block(s), %d arrival(s) in the bench's hand-back file."
          % (len(rows), len(arr)))
    sys.exit(1 if bad else 0)

if MODE == "arena3":
    _, arr = arena1()
    caps = set(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "TEMP-NO-COMMIT/*.cap")))
    rows, nsites, ncom = arena3(arr or {}, caps)
    if nsites == 0:
        print("  %sREFUSING -- the computed candidate-site scan found NO sites.%s" % (RED, NC))
        print("  Discovering nothing is not the same as nothing being commissioned.")
        sys.exit(2)
    bad = 0
    for ident, verdict, where in rows:
        if verdict.startswith("NOT-LANDED"):
            col, bad = RED, bad + 1
        elif verdict == "LANDED":
            col = GRN
        elif verdict.startswith("OPEN"):
            col = CYN
        else:
            col = YEL
        print("  %s%-10s %-62s %s%s" % (col, ident, verdict, where, NC))
    if not rows:
        print("  %sNo commission markers exist yet. Minting them is «#176»'s job;%s" % (YEL, NC))
        print("  %sthis run built the scanner only.%s" % (YEL, NC))
    print()
    # ⚠ REPORTED, not gated: an unmarked site is UNKNOWN, never absent. The denominator is
    # computed from the tree, so it moves when the documents do.
    print("  %s%d of %d%s computed candidate site(s) carry a commission id; the rest are UNKNOWN,"
          % (BLD, ncom, nsites, NC))
    print("  which is not the same as having nothing to commission.")
    sys.exit(1 if bad else 0)

print("unknown mode %r" % MODE, file=sys.stderr)
sys.exit(2)
PYEOF

rc=0

echo ""
echo -e "${CYAN}${BOLD}Result landing -- does the document that COMMISSIONED the work record what came back?${NC}"
echo ""

# --- SELF-TEST 1 -- the extractors, before anything they produce is believed ---
if ! out="$(run_py "$ROOT" selftest)"; then
    echo -e "${RED}REFUSING -- an extractor failed its own fixture.${NC}"
    echo "$out"
    echo "  Every commission would read as unlanded, or every one as landed, and neither"
    echo "  finding would be about the tree. An empty match is NOT nothing to match."
    exit 2
fi
echo -e "  ${GREEN}extractor self-test${NC}      passed (commission, arrival, live/spent, RESULT,"
echo    "                             marker syntax, fence skipping, and the by= spoof limb)"

# --- SELF-TEST 2 -- the HISTORICAL control, run on EVERY invocation ---
hist_fail=0
for limb in "RED $HIST_RED_SHA $HIST_RED_WANT" "GRN $HIST_GRN_SHA $HIST_GRN_WANT"; do
    set -- $limb; tag="$1"; sha="$2"; shift 2; want="$*"
    got="$(run_py "$ROOT" history "$sha" 27 "$want")"; lrc=$?
    if [[ $lrc -ne 0 ]]; then
        hist_fail=1
        echo -e "  ${RED}history limb ${tag}${NC}        $sha crossing 27: got \"$got\", wanted \"$want\""
    else
        echo -e "  ${GREEN}history limb ${tag}${NC}        $sha crossing 27 -> $want"
    fi
done
if [[ $hist_fail -ne 0 ]]; then
    echo ""
    echo -e "${RED}REFUSING -- the historical control did not reproduce.${NC}"
    echo "  Both limbs are pinned to fixed shas precisely so they cannot drift into"
    echo "  agreement. A detector that no longer separates them is not measuring anything."
    exit 2
fi

# --- ARENA 1 -----------------------------------------------------------------
echo ""
echo -e "${BOLD}ARENA 1 -- run-sheet crossings${NC}   $SHEET  ->  $NOTES"
echo ""
run_py "$ROOT" arena1; a1=$?
if [[ $a1 -eq 2 ]]; then
    echo -e "${RED}REFUSING -- the run sheet yielded no commission blocks, or the hand-back file"
    echo -e "no arrivals.${NC} Discovering nothing is not the same as nothing being commissioned."
    exit 2
fi
[[ $a1 -eq 1 ]] && rc=1

# --- ARENA 2 -----------------------------------------------------------------
echo ""
echo -e "${BOLD}ARENA 2 -- pre-registered measurement rows${NC}   $PREREG  ->  $RECORD"
echo ""
NCAPS=0
if [[ $NO_CAPS -eq 0 ]]; then
    NCAPS=$(ls -1 "$CAPDIR"/*.cap 2>/dev/null | wc -l | tr -d ' ')
fi
A2_EVALUATED=0
if [[ $NO_CAPS -eq 1 || "$NCAPS" -eq 0 ]]; then
    # ⛔ ZERO CAPTURES MUST NEVER READ AS A PASS. .cap files live untracked in
    # TEMP-NO-COMMIT/, so a fresh clone legitimately has none -- and "no arrival" over an
    # archive that is not there is a fact about the archive, not about the record.
    echo -e "  ${RED}ARENA 2: NOT EVALUATED (0 captures on disk)${NC}"
    echo    "  The .cap archive is untracked (TEMP-NO-COMMIT/), so this arena has no arrival"
    echo    "  source here. It is NOT a pass; the claim below is narrowed to arenas 1 and 3."
else
    # ⛔ The arrival source is check_measurement_coverage.sh itself -- not a reimplementation
    # of it. Two copies of one join is the hand-maintained mapping this whole gate is against.
    "$SCRIPT_DIR/check_measurement_coverage.sh" > "$WORK/cov.txt" 2>&1; covrc=$?
    if [[ $covrc -ne 0 ]]; then
        echo -e "  ${RED}ARENA 2: NOT EVALUATED -- check_measurement_coverage.sh exited $covrc.${NC}"
        echo    "  Its own refusal stands; this gate does not second-guess it."
    else
        A2_EVALUATED=1
        python3 - "$ROOT/$RECORD" "$ROOT/$PREREG" "$WORK/cov.txt" <<'PY2EOF'
import re, sys
record, prereg, cov = (open(p, errors="replace").read() for p in sys.argv[1:4])
RED, GRN, YEL, BLD, NC = "\033[0;31m", "\033[0;32m", "\033[1;33m", "\033[1m", "\033[0m"

# Commission: the pre-registration itself, in the order it declares.
commissions = re.findall(r'PreReg\("([RW]\d+)"', prereg)
# Landing: section 2's tables -- the DOCUMENT, which governs; the code cites it.
sec2 = record.split("## 2. ")[1].split("## 2a.")[0]
landed = set(re.findall(r'^\|\s*\*{0,2}([RW]\d+)\*{0,2}\s*\|', sec2, re.M))
# Arrival: rows check_measurement_coverage.sh reports as answered by a capture on disk.
arrived, inblock = set(), False
for line in cov.split("\n"):
    if re.match(r'^\s+row\s+value\s+verdict', line):
        inblock = True; continue
    if inblock:
        if not line.strip():
            break
        m = re.match(r'^\s+(?:\033\[[0-9;]*m)?([RW]\d+)\s', line)
        if m:
            arrived.add(m.group(1))
if not commissions or not arrived:
    print("  %sREFUSING -- arena 2 discovered no commissions or no arrivals.%s" % (RED, NC))
    sys.exit(2)

bad = 0
for row in commissions:
    if row in arrived and row in landed:
        v, col = "LANDED", GRN
    elif row in arrived:
        v, col = "NOT-LANDED (measured, absent from the record's section 2)", RED; bad += 1
    elif row in landed:
        v, col = "UNKNOWN (recorded, but no capture on disk produces it now)", YEL
    else:
        v, col = "OPEN (registered, never answered -- the plan, not a failure)", "\033[0;36m"
    print("  %s%-6s %s%s" % (col, row, v, NC))
print()
print("  %d registered row(s); %d arrived from the archive; %d land in section 2."
      % (len(commissions), len(arrived), len(landed & set(commissions))))
sys.exit(1 if bad else 0)
PY2EOF
        a2=$?
        [[ $a2 -eq 2 ]] && { echo -e "${RED}REFUSING -- arena 2 ledger empty.${NC}"; exit 2; }
        [[ $a2 -eq 1 ]] && rc=1
    fi
fi

# --- ARENA 3 -----------------------------------------------------------------
echo ""
echo -e "${BOLD}ARENA 3 -- the mint${NC}   computed candidate sites in DOCs/Plans/*.md"
echo ""
run_py "$ROOT" arena3; a3=$?
[[ $a3 -eq 2 ]] && exit 2
[[ $a3 -eq 1 ]] && rc=1

# --- THE CLAIM ---------------------------------------------------------------
echo ""
if [[ $rc -eq 0 ]]; then
    SCOPE="arenas 1, 2 and 3"
    [[ $A2_EVALUATED -eq 0 ]] && SCOPE="arenas 1 and 3 ONLY (arena 2 not evaluated)"
    echo -e "  ${GREEN}CLAIM, over ${SCOPE}: for every commission this detector can"
    echo -e "  enumerate and every run it can observe, no run's commission is still asking.${NC}"
    if [[ $A2_EVALUATED -eq 1 ]]; then
        echo    "  Arena 2 evaluated over ${NCAPS} capture(s)."
    else
        echo    "  Arena 2 evaluated over 0 captures -- which is not a pass."
    fi
    echo    "  ⛔ This does NOT claim every result has landed, and it does NOT claim any"
    echo    "     recorded result is correct. It claims only what it enumerated."
else
    echo -e "  ${YELLOW}VERDICT: at least one result arrived and its commission is still asking.${NC}"
    echo    "  Retire it AT THE SITE THAT ASKED, in the commit that reads the hand-back --"
    echo    "  never by deletion, and never later. \"Answered null\" is a landing: record that"
    echo    "  it ran and advanced nothing. ⛔ Do not silence this by loosening the anchors."
fi
echo ""
exit $rc
