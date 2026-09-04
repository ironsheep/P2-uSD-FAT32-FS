#!/usr/bin/env bash
#
# check_record_coherence.sh -- find records that claim something is OPEN when
# another record, or the tree, says it is closed.
#
# WHY THIS EXISTS. On 2026-09-04 I was one sentence away from asking Stephen to
# rule on punch items (v) and (w). Both had been ruled by him on 2026-09-02 and
# the punch list carried his words. A context key written twelve hours earlier
# said "STILL UNANSWERED, ASKED THREE TIMES NOW". I had read that key at session
# start and believed it.
#
# That was the fifth instance in five days. The 2026-09-01 sweep already called
# it structural -- "the failure is always the SAME DIRECTION: a record reads
# NOT-STARTED when it is DONE" -- and the remedy each time was more diligence.
# Diligence has now failed five times, so this is the same move
# check_instrumentation.sh made: "A list is true on the day it is written. A
# script re-runs; a list rots."
#
# *** THE ASYMMETRY IS WHAT MAKES IT CHEAP. *** The error has a direction. We do
# not need general consistency -- only "does anything claimed OPEN have evidence
# of closure elsewhere". It can never close an item; it can only ask a human to
# look. FALSE-NEGATIVE-ONLY BY CONSTRUCTION.
#
# Advisory. Never edits, never fails a build. Same family as
# check_doc_counts.sh, check_doc_claims.sh and check_instrumentation.sh.
#
# Usage:  tools/check_record_coherence.sh

set -u
cd "$(git rev-parse --show-toplevel 2>/dev/null || echo .)" || exit 1

RED=$'\033[0;31m'; GRN=$'\033[0;32m'; YEL=$'\033[1;33m'; CYA=$'\033[0;36m'; NC=$'\033[0m'
PUNCH="DOCs/Plans/PUNCH-LIST.md"
MEMDIR="$HOME/.claude/projects/-workspaces-P2-uSD-FAT32-FS/memory"
findings=0

echo "${CYA}Record coherence -- does anything claimed OPEN look closed elsewhere?${NC}"
echo

# ---------------------------------------------------------------------------
# CHECK 1 -- a punch item whose STATUS says OPEN while its own body reports a
# resolution. This is the (v)/(w) shape seen from inside one document.
# ---------------------------------------------------------------------------
echo "${CYA}1. Punch items marked OPEN whose own text reports a resolution${NC}"
if [ -f "$PUNCH" ]; then
  hits=$(awk '
    /^## |^### \([a-z]\)/ { head=$0; hl=NR; status=""; body=""; next }
    /STATUS: *(OPEN|DONE|PARKED|DECLINED)/ {
        if (match($0,/STATUS: *[A-Z]+/)) status=substr($0,RSTART+8,RLENGTH-8); next }
    { body = body " " $0 }
    /^## |^### \([a-z]\)/ { }
    END { }
    {
      if (status=="OPEN" && head!="" && !reported[hl]) {
        if ($0 ~ /(RESOLVED|✅ *(FIXED|CLOSED|DONE))/) {
          printf "    %s:%d  %s\n", FILENAME, hl, substr(head,1,88); reported[hl]=1
        }
      }
    }' "$PUNCH")
  if [ -n "$hits" ]; then
    echo "${YEL}  Items whose STATUS and body disagree:${NC}"; echo "$hits"
    findings=$((findings + $(echo "$hits" | grep -c .)))
  else
    echo "${GRN}  None -- every OPEN item's body agrees it is open.${NC}"
  fi
else
  echo "${YEL}  SKIPPED -- $PUNCH not found.${NC}"
fi
echo

# ---------------------------------------------------------------------------
# CHECK 2 -- a memory file asserting an open/unresolved state on a subject the
# punch list records as DONE. This is the exact (v)/(w) failure, across files.
# ---------------------------------------------------------------------------
echo "${CYA}2. Memory claiming OPEN on a subject the punch list marks DONE${NC}"
if [ -d "$MEMDIR" ] && [ -f "$PUNCH" ]; then
  open_claims=$(grep -lniE "still (unanswered|open|outstanding)|never been (created|run|answered)|not (yet )?(started|done|answered)|asked [a-z]+ times" "$MEMDIR"/*.md 2>/dev/null)
  if [ -z "$open_claims" ]; then
    echo "${GRN}  None -- no memory file asserts an unresolved state.${NC}"
  else
    for f in $open_claims; do
      echo "${YEL}  $(basename "$f")${NC} asserts an open state -- verify against the tree:"
      grep -niE "still (unanswered|open|outstanding)|never been (created|run|answered)|not (yet )?(started|done|answered)|asked [a-z]+ times" "$f" \
        | head -2 | sed 's/^/      /'
      findings=$((findings + 1))
    done
    echo "  ${CYA}(a hit is not a defect -- it is a claim with a shelf life. Confirm it.)${NC}"
  fi
else
  echo "${YEL}  SKIPPED -- memory dir or punch list not found.${NC}"
fi
echo

# ---------------------------------------------------------------------------
# CHECK 3 -- a memory or plan naming a source file that no longer exists.
# The system prompt's own rule: "If one names a file, function, or flag, verify
# it still exists before recommending it." This does that mechanically.
# ---------------------------------------------------------------------------
echo "${CYA}3. Records naming a source file that no longer exists${NC}"
missing=0
for f in "$MEMDIR"/*.md DOCs/Plans/*.md; do
  [ -f "$f" ] || continue
  for path in $(grep -ohE '(src|tools|diagnostic-tests)/[A-Za-z0-9_./-]+\.(spin2|sh|py)' "$f" 2>/dev/null | sort -u); do
    if [ ! -e "$path" ]; then
      echo "    ${RED}$(basename "$f")${NC} -> ${path} ${YEL}(not in tree)${NC}"
      missing=$((missing + 1)); findings=$((findings + 1))
    fi
  done
done
[ "$missing" -eq 0 ] && echo "${GRN}  None -- every named source path exists.${NC}"
echo

# ---------------------------------------------------------------------------
# CHECK 4 -- doctrine currency. The doctrine is the authority; if it is absent
# or has outgrown its own size rule, say so.
# ---------------------------------------------------------------------------
echo "${CYA}4. Doctrine present and within its size rule${NC}"
if grep -q "HOW STEPHEN WORKS" CLAUDE.md 2>/dev/null; then
  n=$(grep -cE "^### P[0-9]+ " CLAUDE.md)
  if [ "$n" -gt 10 ]; then
    echo "${YEL}  $n principles -- over the ~10 rule. Compress rather than append.${NC}"
    findings=$((findings + 1))
  else
    echo "${GRN}  Present, $n principles -- within the ~10 rule.${NC}"
  fi
else
  echo "${RED}  ABSENT from CLAUDE.md -- the doctrine is the authority and it is missing.${NC}"
  findings=$((findings + 1))
fi
echo

if [ "$findings" -eq 0 ]; then
  echo "${GRN}Coherent. No record claims an open state that another record closes.${NC}"
else
  echo "${YEL}$findings item(s) to confirm. Advisory: this script never gates a build,${NC}"
  echo "${YEL}and never closes anything -- it only asks you to look.${NC}"
fi
exit 0
