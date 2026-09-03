#!/usr/bin/env bash
#
# check_measurement_coverage.sh -- which pre-registered rows the captures ON DISK already
# answer, and which have never been answered by anything.
#
# WHY THIS EXISTS. On 2026-09-03 three planned bench tasks -- #133, #134 and #135, the
# four-wire campaign -- sat pending for two days while the bench spent ~25 hardware runs on
# regression chasing. ⭐ ALL THREE WERE SUBSTANTIALLY ANSWERABLE FROM TWO CAPTURES TAKEN ON
# 2026-09-01 AND NEVER MEASURED. cap_measure.py already implemented every row they asked for.
# Nobody ran it, because nothing rendered "what do we already know" as a state.
#
# ⭐⭐ A CAPTURE IS A DURABLE ARTIFACT, NOT A ONE-SHOT READING, AND THAT IS THE WHOLE POINT.
# Rows added to cap_measure.py AFTER a capture was taken can still be answered by it. So a
# newly pre-registered question is worth asking of the archive BEFORE it is worth asking of
# the bench, and the archive costs no power cycle and no crossing.
#
# WHAT THE VERDICT MEANS. Every row this reports as never-answered carries cap_measure's own
# `note:` saying WHY -- and on this campaign two of the three turned out to need an INSTRUMENT
# CHANGE or a different measurement modality rather than another run. That distinction is the
# deliverable: "we need more bench time" and "we need a chanmap field" are different work, and
# only one of them is the bench's.
#
# ⛔ RUN THIS BEFORE PUTTING A MEASUREMENT RUN ON A BENCH SHEET. It is the cheapest run there
# is; see also `tools/check_plan_progress.sh`, which renders the other half of the same
# problem.
#
# Exit 1 if no capture could be measured at all. Exit 0 otherwise, including with rows
# outstanding -- outstanding rows are the plan, not a failure. Run it from tools/.

set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
GREEN=$'\033[0;32m'; RED=$'\033[0;31m'; YELLOW=$'\033[1;33m'; CYAN=$'\033[0;36m'; BOLD=$'\033[1m'; NC=$'\033[0m'

CAPDIR="${1:-$ROOT/TEMP-NO-COMMIT}"
PER_CAP_TIMEOUT=90
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

CAPS=(); while IFS= read -r __c; do CAPS+=("$__c"); done < <(ls -1 "$CAPDIR"/*.cap 2>/dev/null | sort)
if [[ ${#CAPS[@]} -eq 0 ]]; then
    echo ""
    echo -e "${RED}No .cap files under $CAPDIR -- REFUSING.${NC}"
    echo "  Discovering nothing is not the same as nothing being measured."
    exit 1
fi

echo ""
echo -e "${CYAN}Measurement coverage -- ${#CAPS[@]} capture(s) under $(basename "$CAPDIR")/${NC}"
echo ""

ok=0; hung=0
for p in "${CAPS[@]}"; do
    b="$(basename "$p" .0.cap)"; b="${b#SD_bus_capture_}"
    if timeout "$PER_CAP_TIMEOUT" python3 "$SCRIPT_DIR/cap_measure.py" "$p" > "$WORK/$b.txt" 2>&1; then :; fi
    if grep -q "^  R1 \|^  W1 " "$WORK/$b.txt" 2>/dev/null; then
        ok=$((ok + 1))
    else
        hung=$((hung + 1))
        echo -e "  ${YELLOW}UNMEASURABLE${NC}  $b -- no rows produced within ${PER_CAP_TIMEOUT}s."
        echo    "                (a capture the measurer cannot read is a finding about one or the other)"
        rm -f "$WORK/$b.txt"
    fi
done
[[ $hung -gt 0 ]] && echo ""

if [[ $ok -eq 0 ]]; then
    echo -e "${RED}No capture yielded a single row -- REFUSING to report coverage.${NC}"
    exit 1
fi

python3 - "$WORK" <<'PYEOF'
import glob, os, re, sys
work = sys.argv[1]
have, allrows, notes = {}, set(), {}
for f in sorted(glob.glob(os.path.join(work, "*.txt"))):
    cap = os.path.basename(f)[:-4]
    txt = open(f).read()
    for m in re.finditer(r"^  ([RW]\d+)\s+(\S+)\s+(.*?)\s{2,}(.*)$", txt, re.M):
        k, v, verd = m.group(1), m.group(2), m.group(4).strip()
        allrows.add(k)
        if v != "--":
            have.setdefault(k, []).append((cap, v, verd))
    for m in re.finditer(r"^  ([RW]\d+)\s.*?\n(?:.*\n)??\s+note:\s+(.*)$", txt, re.M):
        notes.setdefault(m.group(1), m.group(2).strip())
    for m in re.finditer(r"^  ([RW]\d+)\s.*?\n\s+registered:\s+(UNKNOWN[^\n]*)$", txt, re.M):
        notes.setdefault(m.group(1) + "_reg", m.group(2).strip())

never = sorted(allrows - set(have), key=lambda x: (x[0], int(x[1:])))
dep = [k for k in have if any("DEPARTURE" in v[2] for v in have[k])]

def order(x): return (x[0], int(x[1:]))
print("  %-5s %-11s %-34s %s" % ("row", "value", "verdict", "answered by"))
for k in sorted(have, key=order):
    cap, v, verd = sorted(have[k])[-1]
    mark = "\033[0;31m" if "DEPARTURE" in verd else ("\033[0;32m" if "as registered" in verd else "")
    end = "\033[0m" if mark else ""
    print("  %s%-5s %-11s %-34s %s%s" % (mark, k, v[:11], verd[:34], cap, end))

print()
print("  \033[1m%d of %d\033[0m pre-registered rows are answered by captures already on disk."
      % (len(have), len(allrows)))
if dep:
    print("  %d carry a DEPARTURE and want reading, not re-running: %s"
          % (len(dep), " ".join(sorted(dep, key=order))))
print()
if not never:
    print("  \033[0;32mVERDICT: every row this arm can produce has been produced. More captures of the")
    print("           same arm add nothing -- the remaining work is analysis or a new arm.\033[0m")
else:
    print("  \033[1;33mVERDICT: %d row(s) have never been answered by any capture.\033[0m" % len(never))
    print("           Read each note before asking the bench for anything: a row that needs an")
    print("           instrument change or a different modality will NOT be produced by another run.")
    print()
    for k in never:
        why = notes.get(k) or notes.get(k + "_reg") or "no note recorded"
        print("    %-4s %s" % (k, why))
PYEOF
echo ""
exit 0
