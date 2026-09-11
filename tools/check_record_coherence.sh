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
echo "${CYA}4. Doctrine reachable, and CLAUDE.md points rather than copies${NC}"
# REWRITTEN 2026-09-11 (skills v12 action (d)). Until then this check asked whether
# CLAUDE.md CONTAINED the doctrine. That inverted at v12: the general principles
# (D1-D10) moved to central and the project's own moved to .claude/doctrine-overlay.md,
# so a COPY in CLAUDE.md is now the defect this check must find, not the state it
# requires. A CLAUDE.md carries no version marker, so a local copy cannot be told
# from a fork. Scope is DERIVED from the files themselves -- no rule list here.
DOCTRINE_CENTRAL="$HOME/.claude/skills-docs/WORKING-DOCTRINE.md"
DOCTRINE_OVERLAY=".claude/doctrine-overlay.md"

if [ -r "$DOCTRINE_CENTRAL" ]; then
  d=$(grep -cE "^## D[0-9]+ " "$DOCTRINE_CENTRAL")
  echo "${GRN}  Central: $d principles (D1-D$d).${NC}"
else
  echo "${RED}  Central WORKING-DOCTRINE.md NOT READABLE -- judgement layer is missing.${NC}"
  findings=$((findings + 1))
fi

if [ -r "$DOCTRINE_OVERLAY" ]; then
  n=$(grep -cE "^## Instantiates D[0-9]+" "$DOCTRINE_OVERLAY")
  if [ "$n" -gt 10 ]; then
    echo "${YEL}  Overlay: $n principles -- over the ~10 rule. An overlay past ten is${NC}"
    echo "${YEL}  telling you a GENERAL principle is missing. Compress, do not append.${NC}"
    findings=$((findings + 1))
  else
    echo "${GRN}  Overlay: $n project principles -- within the ~10 rule.${NC}"
  fi
  # Every overlay principle must name the central principle it instantiates, and
  # that anchor must still EXIST -- a compression at central strands it silently.
  for a in $(grep -oE "^## Instantiates D[0-9]+" "$DOCTRINE_OVERLAY" | grep -oE "D[0-9]+" | sort -u); do
    grep -qE "^## $a " "$DOCTRINE_CENTRAL" 2>/dev/null || {
      echo "${RED}  Overlay anchors $a -- NO SUCH PRINCIPLE at central. Re-anchor it.${NC}"
      findings=$((findings + 1)); }
  done
else
  echo "${YEL}  No .claude/doctrine-overlay.md. Legitimate (project judgement fully${NC}"
  echo "${YEL}  covered by the central ten) -- but say so deliberately, not by accident.${NC}"
fi

# The pointer must be present and the COPY must be gone.
if grep -q "WORKING-DOCTRINE.md" CLAUDE.md 2>/dev/null; then
  echo "${GRN}  CLAUDE.md carries the doctrine pointer.${NC}"
else
  echo "${RED}  CLAUDE.md has NO doctrine pointer -- this project is judgement-blind.${NC}"
  findings=$((findings + 1))
fi
if grep -qE "^### P[0-9]+ . " CLAUDE.md 2>/dev/null; then
  echo "${RED}  CLAUDE.md still holds a doctrine COPY (### P<n> headings). That is a${NC}"
  echo "${RED}  FORK of his judgement with no version marker to detect drift. Split it.${NC}"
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
