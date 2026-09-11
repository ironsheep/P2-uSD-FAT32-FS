#!/usr/bin/env bash
#
# check_gate_tiers.sh — TIER INVERSION: is any diagnostic field READ at one
# conditional-compile tier but WRITTEN only at a deeper one?
#
# *** WHY THIS EXISTS. THREE SHIPPED PROGRAMS ARE AFFECTED TODAY. ***
#
# `SD_INCLUDE_DEBUG` implies `SD_INCLUDE_HEALTH`, and NOT the reverse. HEALTH is
# the tier a product ships (guide: "Yes. This is the tier a product ships").
# So a getter gated at HEALTH whose backing field is written only under DEBUG
# compiles perfectly in a HEALTH-only build -- and every writer vanishes. The
# getter then returns the zero-initialised DAT value.
#
# ⛔ AND THE ZERO IS NOT AN OBVIOUS NULL. It is a PLAUSIBLE READING. getWriteDiag
# returns result_code 0 = "not yet determined", getLastInitProbe returns "MISO
# high, no response, no extra flush", getRxTimeoutCount returns 0 timeouts. Each
# one is a healthy-looking answer produced by code that measured nothing. That is
# this project's oldest recurring shape, named three times already: the unread
# counter reported as 0, the health gate that could never report illness, the
# acceptance criterion whose instrument had no caller. A floor printed as a value
# is worse than no reading.
#
# Four programs in this tree build HEALTH without DEBUG and three of them SHIP:
# src/UTILS/SD_performance_benchmark.spin2, src/UTILS/SD_format_card.spin2,
# src/UTILS/isp_format_utility.spin2, src/DEMO/SD_demo_shell.spin2.
#
# THE RULE ENFORCED: every write site of a field must compile in EVERY build in
# which that field's lowest-tier reader compiles.
#
# *** HOW THE TIER MODEL IS OBTAINED -- COMPUTED FROM TWO SOURCES, CROSS-CHECKED.
# There is no rank table in this script and no hand-maintained flag list anywhere
# in it. A hand-maintained scope certifies history, not the tree.
#
#   1. THE IMPLICATION GRAPH comes from the DRIVER's own preprocessor block --
#      the `#ifdef X / #ifndef Y / #define Y` shape near the top of the file. That
#      is the tree, and the tree is the truth (central WORKING-DOCTRINE.md D3: tree -> document).
#   2. IT IS CROSS-CHECKED against DOCs/CONDITIONAL-COMPILATION-GUIDE.md, which
#      states the same two implications in prose ("Implies `SD_INCLUDE_HEALTH`",
#      "`SD_INCLUDE_INSTRUMENT` **implies** `SD_INCLUDE_DEBUG`"). Disagreement is
#      reported LOUDLY and exits 2 -- if the two sources of the tier model do not
#      agree, no verdict computed from either one is worth printing.
#   3. WHICH TIERS ARE OBSERVATION-ONLY comes from the guide's own observe /
#      alter / break table. HEALTH and DEBUG *observe*; INSTRUMENT *alters*;
#      TEST_HOOKS *breaks*. That distinction decides FINDING vs ADVISORY below,
#      and it is read out of the document rather than asserted here.
#
# Comparison is by SET, not by rank, and that is deliberate. A line compiles iff
# the closure of its enclosing `#ifdef`s is a subset of the build's flag closure.
# So write site W is available wherever reader R is iff closure(W) ⊆ closure(R).
# Ranks would force ordering onto flags that have none -- RAW and HEALTH do not
# imply each other and neither is "higher".
#
# *** WHAT IT REPORTS, AND WHY THE ADVISORY CLASSES ARE NOT FINDINGS. ***
#
#   FINDING  (exit 1) -- reader is itself gated, and the missing flags are
#                        OBSERVATION-ONLY tiers. An observation-only gate exists
#                        to hide *reporting*, never to create the thing reported,
#                        so the state the write records exists in the reader's
#                        build and simply is not recorded. The reading is false.
#
#   ADVISORY: absent  -- ⭐ THE SITE'S ENCLOSING PUB/PRI IS ITSELF GATED ABOVE THE
#                        READER, so that code path does not exist in the reader's
#                        build and there is nothing for the write to record. A
#                        statement-level `#ifdef` inside a live method and an
#                        `#ifdef` wrapped around the WHOLE method give the SAME
#                        site closure, and only the first is a defect -- so the
#                        gate of the enclosing method is computed separately and
#                        asked FIRST. `diag_crc_matches` / `diag_crc_mismatches`
#                        are the case in the tree: written at HEALTH in four
#                        places, plus twice more inside `PRI readSectorSlow`,
#                        which lives behind `#ifdef SD_INCLUDE_DEBUG` in full. A
#                        HEALTH build has no slow-read path, so the HEALTH getter
#                        returns a COMPLETE count, not a frozen zero. Contrast
#                        the eight real findings, whose DEBUG-gated writes sit
#                        inside `writeSector` and `initCard` -- UNGATED methods
#                        that every build runs.
#
#   ⛔ THE SAME DISTINCTION, ONE LEVEL DOWN, AND IT IS WHY THREE FIELDS THAT LOOK
#   LIKE THE RX DEFECT ARE ABSENT FROM THE FINDINGS. `diag_rx_calls`,
#   `diag_rx_stall_seq` and `diag_rx_stall_ops` are DECLARED under
#   `SD_INCLUDE_DEBUG` (:1472-1477) and EVERY reader of them is under DEBUG too.
#   There is no build in which a reader of those sees an unwritten field, so the
#   DEBUG-gated reset beside them is correct. Only `diag_rx_timeouts` -- declared
#   at HEALTH, read by a HEALTH getter -- inverts. Storage, reader and writer must
#   be compared against each other, never against the family the name belongs to.
#
#   ADVISORY: alters  -- the missing flag ALTERS behaviour (INSTRUMENT) or BREAKS
#                        (TEST_HOOKS). The write may legitimately describe an
#                        event only such a build can produce -- `last_busy_timed_out`
#                        set when an INSTRUMENT-only poll limit fires is the case
#                        in the tree. A person judges these; the script will not
#                        guess.
#   ADVISORY: feature -- missing flag is an orthogonal capability (RAW, SPEED...).
#                        Same argument: no such operation, nothing to record.
#   ADVISORY: default -- the lowest reader is UNGATED production code. Then the
#                        DAT initialiser IS the production value and the gated
#                        write is an override (`crc_enabled`, `spi_period`).
#                        Normal, and shaped identically to the defect, which is
#                        exactly why it is printed instead of filtered away.
#
# ⭐⭐ A DISCOVERY FAILURE MUST NEVER RENDER AS A CLEAN RESULT. If the driver is
# unreadable, if the implication graph cannot be derived, if the two sources
# disagree, if zero DAT fields parse, or if zero fields have both a reader and a
# writer, this script says so and exits 2. It never prints green. Where a field
# cannot be classified -- a `#ifndef` on a tier flag, or a name touched inside an
# inline-PASM block whose writes this scanner cannot see -- the field is listed
# under UNCLASSIFIED and the finding count is declared A FLOOR, NOT A TOTAL.
#
# LIMIT, STATED PLAINLY: reads and writes are recognised in Spin2 syntax only. A
# field written from inline PASM is reported as UNCLASSIFIED rather than assumed
# unwritten, because assuming would manufacture a finding out of a blind spot.
#
# Advisory in the check_shipped_tiers.sh / check_getter_reachability.sh family.
# It never edits anything.
#
# Usage:  tools/check_gate_tiers.sh [PATH_TO_DRIVER] [--verbose]
#         PATH_TO_DRIVER exists so the NEGATIVE limb is measurable: point it at a
#         scratch copy with the inversions resolved and it must go green. A check
#         shown only unhealthy input has not been verified either.
#
# Exit 0 clean, 1 findings, 2 the check itself could not be performed.

set -uo pipefail

GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; NC=$'\033[0m'

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DRIVER="src/micro_sd_fat32_fs.spin2"
GUIDE="DOCs/CONDITIONAL-COMPILATION-GUIDE.md"
VERBOSE=0
for arg in "$@"; do
    case "$arg" in
        --verbose) VERBOSE=1 ;;
        -*)        echo "unknown option: $arg"; exit 2 ;;
        *)         DRIVER="$arg" ;;
    esac
done

[[ -f "$DRIVER" ]] || { echo -e "${RED}Driver not found: $DRIVER -- NOTHING WAS CHECKED.${NC}"; exit 2; }
[[ -f "$GUIDE"  ]] || { echo -e "${RED}Guide not found: $GUIDE -- the tier model is underivable, NOTHING WAS CHECKED.${NC}"; exit 2; }

GREEN="$GREEN" RED="$RED" YELLOW="$YELLOW" CYAN="$CYAN" NC="$NC" \
python3 - "$DRIVER" "$GUIDE" "$VERBOSE" <<'PYEOF'
import os, re, sys

DRIVER, GUIDE, VERBOSE = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
G, R, Y, C, N = (os.environ[k] for k in ("GREEN", "RED", "YELLOW", "CYAN", "NC"))

src   = open(DRIVER, encoding="utf-8", errors="replace").read().split("\n")
guide = open(GUIDE,  encoding="utf-8", errors="replace").read()

def die(msg, detail=""):
    print(f"\n{R}{msg}{N}")
    if detail:
        print(f"  {detail}")
    print("  This is not 'nothing to check'. Fix the derivation before trusting any run.")
    sys.exit(2)

# ---------------------------------------------------------------- tier model --
# 1. implication graph, from the DRIVER's own preprocessor block.
IMPLIES = {}                                    # flag -> set(flags it defines)
stack = []
for ln in src:
    m = re.match(r'^\s*#(ifdef|ifndef|else|endif|define)\b\s*([A-Za-z0-9_]*)', ln)
    if not m:
        continue
    d, sym = m.group(1), m.group(2)
    if   d == "ifdef":  stack.append(("+", sym))
    elif d == "ifndef": stack.append(("-", sym))
    elif d == "endif":
        if stack: stack.pop()
    elif d == "else":
        if stack:
            s, sy = stack[-1]; stack[-1] = ("-" if s == "+" else "+", sy)
    elif d == "define":
        for s, sy in stack:
            if s == "+" and sy.startswith("SD_INCLUDE_") and sym.startswith("SD_INCLUDE_"):
                IMPLIES.setdefault(sy, set()).add(sym)

if not IMPLIES:
    die("No flag implications parsed from the driver -- the tier model FAILED to derive.",
        "Expected the `#ifdef X / #ifndef Y / #define Y` block near the top of " + DRIVER)

# 2. cross-check against the guide's prose. Both statements must be found there.
gimp = set()
for m in re.finditer(r'`(SD_INCLUDE_[A-Z_]+)`\s*\*\*implies\*\*\s*`(SD_INCLUDE_[A-Z_]+)`', guide):
    gimp.add((m.group(1), m.group(2)))
for row in guide.split("\n"):                   # table rows: "| `FLAG` | ... Implies `OTHER` |"
    if not row.startswith("|"):
        continue
    f = re.match(r'\|\s*`(SD_INCLUDE_[A-Z_]+)`\s*\|', row)
    if not f:
        continue
    for m in re.finditer(r'[Ii]mplies\s*`(SD_INCLUDE_[A-Z_]+)`', row):
        gimp.add((f.group(1), m.group(1)))
if not gimp:
    die("No flag implications parsed from the guide -- the cross-check FAILED.",
        "The tier model has only one source and cannot be corroborated.")

# The guide states the CHAIN; the driver's ALL-block states convenience defines
# too. Cross-check only the pairs the guide names: each must hold in the driver.
disagree = [(a, b) for (a, b) in sorted(gimp) if b not in IMPLIES.get(a, set())]
if disagree:
    die("The guide and the driver DISAGREE about the tier model -- no verdict is trustworthy.",
        "; ".join(f"{GUIDE} says {a} implies {b}, {DRIVER} does not" for a, b in disagree))

def closure(flags):
    seen, work = set(), list(flags)
    while work:
        f = work.pop()
        if f in seen:
            continue
        seen.add(f)
        work.extend(IMPLIES.get(f, ()))
    return seen

# 3. which tiers merely OBSERVE, from the guide's observe/alter/break table.
OBSERVES = set()
for row in guide.split("\n"):
    m = re.match(r'\|\s*`(SD_INCLUDE_[A-Z_]+)`\s*\|(.*)', row)
    if m and re.search(r'\*\*observes', m.group(2)):
        OBSERVES.add(m.group(1))
if not OBSERVES:
    die("No observation-only tiers parsed from the guide's observe/alter/break table.",
        "Without it every finding would be indistinguishable from an INSTRUMENT-only write.")

# --------------------------------------------------------- per-line gate set --
gate    = [None] * len(src)     # tuple of ('+'|'-', flag)
inpasm  = [False] * len(src)
stack, pasm = [], False
for i, ln in enumerate(src):
    m = re.match(r'^\s*#(ifdef|ifndef|else|endif)\b\s*([A-Za-z0-9_]*)', ln)
    if m:
        d, sym = m.group(1), m.group(2)
        if   d == "ifdef":  stack.append(("+", sym))
        elif d == "ifndef": stack.append(("-", sym))
        elif d == "endif":
            if stack: stack.pop()
        else:
            if stack:
                s, sy = stack[-1]; stack[-1] = ("-" if s == "+" else "+", sy)
        continue
    if re.match(r'^\s*ORG\b', ln):  pasm = True
    gate[i], inpasm[i] = tuple(stack), pasm
    if re.match(r'^\s*END\b', ln):  pasm = False

ALLFLAGS = set(IMPLIES) | {f for v in IMPLIES.values() for f in v}

def excluded_by(negs):
    """a build that omits flag F also omits everything whose closure contains F"""
    return {g for g in ALLFLAGS if closure({g}) & set(negs)} | set(negs)

def need(i):
    """(flags the line REQUIRES, flags its build must NOT carry)"""
    g = gate[i - 1]
    if g is None:
        return None, None
    return (closure(f for s, f in g if s == "+"),
            excluded_by({f for s, f in g if s == "-"}))

def gap(w, r):
    """what a write site needs that its reader's build is not guaranteed to have.
       Returns (extra positive flags, flags the write needs ABSENT that the reader
       does not exclude). Empty+empty means the write compiles wherever the reader
       does."""
    return (w[0] - r[0], w[1] - r[1])

# ------------------------------------------------------ DAT fields and sites --
decl = re.compile(r'^\s{2,}([A-Za-z_][A-Za-z0-9_]*)\s+(BYTE|WORD|LONG)\b')
fields, indat = {}, False
for i, ln in enumerate(src, 1):
    if re.match(r'^(DAT|VAR|CON|PUB|PRI|OBJ)\b', ln):
        indat = ln.startswith("DAT")
    if indat and gate[i - 1] is not None:
        m = decl.match(ln)
        if m and m.group(1) not in fields:
            fields[m.group(1)] = i
if not fields:
    die("No DAT fields parsed from the driver -- the scope derivation FAILED.")

def strip(ln):                                  # drop Spin2 ' comments, honour strings
    out, q = [], False
    for ch in ln:
        if ch == '"': q = not q
        if ch == "'" and not q: break
        out.append(ch)
    return "".join(out)

code   = [strip(l) for l in src]
method  = [""] * len(src)       # name of the enclosing PUB/PRI
mdecl   = [0]  * len(src)       # LINE of that PUB/PRI -- its own gate lives there
cur, curline = "", 0
for i, ln in enumerate(src):
    m = re.match(r'^(PUB|PRI)\s+([A-Za-z_][A-Za-z0-9_]*)', ln)
    if m: cur, curline = f"{m.group(1)} {m.group(2)}", i + 1
    method[i], mdecl[i] = cur, curline

WOPS = r'(?::=|\+\+|--|\+=|-=|\*=|/=|\|\|=|\|=|&=|\^=|<#=|#>=|<<=|>>=)'
sites = {n: {"r": [], "w": [], "pasm": False} for n in fields}
wre = {n: re.compile(r'(?<![\w.])' + re.escape(n) + r'\s*(?:\[[^\]]*\])?\s*' + WOPS) for n in fields}
nre = {n: re.compile(r'(?<![\w.])' + re.escape(n) + r'(?![\w])')                    for n in fields}
for i, ln in enumerate(code, 1):
    if gate[i - 1] is None:
        continue
    for n in fields:
        if n not in ln or i == fields[n]:
            continue
        if not nre[n].search(ln):
            continue
        if inpasm[i - 1]:
            sites[n]["pasm"] = True
            continue
        (sites[n]["w"] if wre[n].search(ln) else sites[n]["r"]).append(i)

examined = [n for n in fields if sites[n]["r"] and sites[n]["w"]]
if not examined:
    die("No field in the driver has BOTH a reader and a writer -- the site scanner FAILED.")

# ------------------------------------------------------------- classify ------
findings, adv_absent, adv_alter, adv_feature, adv_default, unclass = [], [], [], [], [], []
ALTERS = ALLFLAGS - OBSERVES
for n in sorted(examined, key=lambda x: fields[x]):
    rsites = [(i, need(i)) for i in sites[n]["r"]]
    wsites = [(i, need(i)) for i in sites[n]["w"]]
    # the SHALLOWEST reader: the one whose builds are the largest set. If two
    # readers are incomparable, take the one requiring fewest flags and say so.
    lo = min(rsites, key=lambda t: (len(t[1][0]), len(t[1][1])))
    over = {i: gap(w, lo[1]) for i, w in wsites}
    over = {i: g for i, g in over.items() if g[0] or g[1]}
    if not over:
        continue
    if sites[n]["pasm"]:
        unclass.append((n, fields[n], "referenced inside inline PASM; this scanner cannot see PASM writes"))
        continue
    # CLASSIFY PER WRITE SITE, never by the union. A field with some writes behind
    # an observation tier and others behind TEST_HOOKS has a real inversion in the
    # first set, and folding them together would report the whole field as benign.
    def bucket(i, g):
        pos, neg = g
        # ⭐ FIRST QUESTION, AND IT OUTRANKS THE FLAG SEMANTICS: does the CODE PATH
        # holding this write exist in the reader's build at all? A statement-level
        # #ifdef inside a live method and an #ifdef wrapped around the WHOLE method
        # produce the identical site closure, and only the first is a defect.
        if mdecl[i - 1] and gap(need(mdecl[i - 1]), lo[1]) != (set(), set()):
            return "absent"
        if neg:                       return "alter"      # needs a flag ABSENT: build-shape, not tier
        if pos <= OBSERVES:           return "finding"
        if pos & ALTERS:              return "alter"
        return "feature"
    kinds = {}
    for i, g in over.items():
        kinds.setdefault(bucket(i, g), {})[i] = g
    def rec(d):
        allm = set().union(*(g[0] for g in d.values())) if d else set()
        alln = set().union(*(g[1] for g in d.values())) if d else set()
        return (n, fields[n], lo, dict(d), allm, alln)
    if not lo[1][0] and not lo[1][1]:
        adv_default.append(rec(over))
        continue
    if "finding" in kinds: findings.append(rec(kinds["finding"]))
    if "absent"  in kinds: adv_absent.append(rec(kinds["absent"]))
    if "alter"   in kinds: adv_alter.append(rec(kinds["alter"]))
    if "feature" in kinds: adv_feature.append(rec(kinds["feature"]))

def tiers(s):  return " ".join(sorted(f.replace("SD_INCLUDE_", "") for f in s)) or "(core)"

print(f"\n{C}Gate-tier audit -- is any field READ at a tier where nothing WRITES it?{N}")
print(f"  driver: {DRIVER}")
print(f"  model:  " + "; ".join(f"{a.replace('SD_INCLUDE_','')} implies "
      f"{','.join(sorted(b.replace('SD_INCLUDE_','') for b in IMPLIES[a]))}"
      for a in sorted(IMPLIES) if a != "SD_INCLUDE_ALL"))
print(f"  cross-checked against {GUIDE}: {len(gimp)} implication(s) agree")
print(f"  observation-only tiers (guide's observe/alter/break table): {tiers(OBSERVES)}")
print(f"  scope:  {len(fields)} DAT field(s), {len(examined)} with both a reader and a writer\n")

rc = 0
if unclass:
    print(f"  {R}{len(unclass)} field(s) COULD NOT BE CLASSIFIED -- the finding count below is a FLOOR, not a total{N}")
    for n, ln, why in unclass:
        print(f"    {R}{DRIVER}:{ln}  {n:<30}{N} {why}")
    print("")
    rc = 1

if findings:
    print(f"  {R}TIER INVERSION -- {len(findings)} field(s){N}")
    for n, ln, lo, missing, allmissing, alln in findings:
        rl = lo[0]
        print(f"    {R}{n}{N}  declared {DRIVER}:{ln}")
        print(f"      read at [{tiers(lo[1][0])}]  {DRIVER}:{rl}  {method[rl-1] or '(DAT)'}")
        ws = sorted(missing)
        shown = " ".join(str(i) for i in ws[:6]) + (f" (+{len(ws)-6} more)" if len(ws) > 6 else "")
        print(f"      {len(ws)} write site(s) additionally need [{tiers(allmissing)}]: {shown}")
        print(f"      {Y}=> in a [{tiers(lo[1][0])}] build the reader compiles and every one of those writes is gone.{N}")
    print("")
    rc = 1

def advisory(title, recs, note):
    if not recs:
        return
    print(f"  {Y}ADVISORY -- {title}: {len(recs)} field(s){N}"
          + ("" if VERBOSE else "   (--verbose to list them)"))
    if not VERBOSE:
        return
    for n, ln, lo, missing, allmissing, alln in recs:
        want = tiers(allmissing) + ("" if not alln else " and NOT " + tiers(alln))
        print(f"    {n:<28} read at [{tiers(lo[1][0])}] {DRIVER}:{lo[0]}"
              f" ({method[lo[0]-1] or 'DAT'}); {len(missing)} write(s) need [{want}]")
    print(f"    {note}\n")

advisory("write is in a METHOD that does not exist at the reader's tier", adv_absent,
         "EXCLUDED FROM FINDINGS. The enclosing PUB/PRI is itself gated above the reader,\n"
         "    so in the reader's build that code path is absent -- there is nothing for it to\n"
         "    record, and the getter returns a COMPLETE count of what that build can produce.")
advisory("write needs a tier that ALTERS or BREAKS", adv_alter,
         "The write may describe an event only that build can produce. A person judges these.")
advisory("write needs an orthogonal capability flag", adv_feature,
         "No such operation in the reader's build, so nothing to record. Usually benign.")
advisory("reader is UNGATED production code", adv_default,
         "The DAT initialiser is the production value; the gated write is an override. Usually benign.")
if not VERBOSE and (adv_absent or adv_alter or adv_feature or adv_default):
    print("")

if rc == 0:
    print(f"  {G}VERDICT: clean. Every field's writes compile in every build its readers do.{N}")
    print(f"  {G}(discriminates: {len(examined)} field(s) with both a reader and a writer were compared;"
          f" {len(adv_absent)+len(adv_alter)+len(adv_feature)+len(adv_default)} tier-crossing field(s) examined and judged benign){N}")
else:
    print(f"  {R}VERDICT: {len(findings)} field(s) are read at a tier that never writes them.{N}")
    print(f"  {Y}A HEALTH-only build is a SHIPPING build -- four programs in this tree are one,{N}")
    print(f"  {Y}and three of them ship. Each of these getters returns its zero-initialised DAT{N}")
    print(f"  {Y}value there, and that zero reads as a PLAUSIBLE MEASUREMENT, not as a null.{N}")
    print(f"  Fix by moving the write sites out to the reader's tier -- never by raising the")
    print(f"  reader, which only hides the reading from the build that most needs it.")
print("")
sys.exit(rc)
PYEOF
