#!/usr/bin/env bash
#
# check_doc_sizes.sh — measure each governed working file against its size limit.
#
# WHY THIS EXISTS. Every session reads a set of governing files before it does any work, and
# the working records are read on demand. None of them stops growing by itself: the doctrine
# overlay reached 80 KB, the bench run notes 2.6 MB and the open-items register 800 KB before anyone
# measured them, and every session paid for that in context before it started. The cleanup that
# shrank them only holds if something notices the regrowth, so this script runs at every front
# close (charter §7.3), after the punch sweep and the record move-aside.
#
# THE CLAIM IT MAKES, AND NO MORE. "Each file in the table exists and is no larger than its
# limit." It says nothing about whether the content is current, correct or well organised. A
# file under its limit can still be wrong. Exit 0 means that claim holds for every row. Exit 1
# means at least one row is over its limit or could not be measured. Exit 2 means the script's
# own self-test failed, so no verdict was rendered.
#
# ⛔ A FILE THAT CANNOT BE FOUND FAILS ITS ROW. It is never skipped and never reads as size 0: a
# moved or renamed governing file would otherwise pass this check for ever, measured by nothing.
#
# ⛔ EVERY RUN TESTS ITSELF FIRST. Before the real table is measured, the same row check runs on
# three scratch files: one exactly at its limit (must pass), one a byte over (must fail), and one
# that does not exist (must fail). If any of the three gives the wrong verdict, the script exits 2
# without measuring anything, because a check that cannot fail has proved nothing.
#
# THE LIMITS. Each was set from the file's size after the 2026-11-07 cleanup, plus headroom,
# except where the limit is derived (below). The headroom is stated per row. Raising a limit is a
# decision about how much every session should read, so a raise carries its reason in the row.
#
#   - Governing files (doctrine overlay and evidence, CLAUDE.md, MEMORY.md, the handoff
#     overlay, skill-conventions). Over the limit: move a dated copy aside and split or
#     condense the file, as the cleanup did. Never archive their rules away.
#   - The open-items register, a working register. Over the limit: run its maintenance sweep.
#   - The run notes and the hypothesis ledger, records. They are moved aside whole at every front
#     close and start fresh, so their limits are what a fresh file carries: a header, plus (for the
#     ledger) only the hypothesis lines whose governing status is open, each with its evidence
#     lines. Over the limit after the move-aside means the fresh file
#     carried history it should have left in the archive. The open front's symptom ledger is the
#     same kind: it moves aside whole when its front closes.
#   - The run sheet and the rig state, state records. Over the limit: re-cut the file to the state
#     still live, with a dated copy of the whole file moved aside first.
#   - The candidates buffer. Over the limit: run the buffer's triage (central's triage procedure, §5) on
#     its own, and never cut an entry to get under.
#
# THIS TABLE IS THE PROJECT'S RECORD_LIMITS (.claude/skill-conventions.md points here). Each row
# is one governed record: its path, its limit, and its class (state, register, log or buffer) as
# the first word of its comment. A new governed record gets a row here and nowhere else.
#
# ⭐ THE DOCTRINE OVERLAY'S LIMIT IS DERIVED, NOT SET. Central's WORKING-DOCTRINE.md asks every
# project overlay to be shorter than central's own document. So the limit is the central file's
# size, read at run time, and never above central's 25 KB ceiling for a doctrine overlay (v20).
#
# CENTRAL'S CEILINGS (skills v20, 2026-12-14) bind the rows they name: CLAUDE.md 20 KB, doctrine
# overlay 25 KB, a live plan 100 KB, the open-items register 100 KB, the candidates buffer 50 KB. A row at a
# ceiling is never raised; the record is cut, and only Stephen's ruling, cited in the row, may set
# one above it.
#
# MEMORY.md carries a second limit, in lines, because the harness loads the index at session
# start and truncates a long one without saying so. The line limit sits well below that point.
#
# Run from tools/ on the container side (the auto-memory and central skills paths are the
# container's home). The same paths resolve on the macOS host when its home holds them.
#
# Usage:
#   ./check_doc_sizes.sh              # self-test, then the table
#   ./check_doc_sizes.sh --selftest   # self-test only

set -u

TOOLS_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$TOOLS_DIR/.." && pwd)"

# Claude Code names a project's memory folder after its absolute path, with every character
# that is not a letter or digit replaced by '-'.
MEM_SLUG="$(printf '%s' "$ROOT" | sed 's#[^A-Za-z0-9]#-#g')"
MEMORY_INDEX="$HOME/.claude/projects/$MEM_SLUG/memory/MEMORY.md"
CENTRAL_DOCTRINE="$HOME/.claude/skills-docs/WORKING-DOCTRINE.md"

# check_row <label> <path> <byte-limit> [<line-limit>]
# Prints one line and returns 0 when the file exists and is within every limit given.
check_row() {
    local label="$1" path="$2" limit="$3" line_limit="${4:-}"
    local bytes lines
    if [ ! -f "$path" ]; then
        printf 'FAIL  %-28s NOT FOUND: %s\n' "$label" "$path"
        return 1
    fi
    bytes=$(wc -c < "$path" | tr -d ' ')
    if [ "$bytes" -gt "$limit" ]; then
        printf 'FAIL  %-28s %8d bytes, limit %8d (over by %d)\n' "$label" "$bytes" "$limit" $((bytes - limit))
        return 1
    fi
    if [ -n "$line_limit" ]; then
        lines=$(wc -l < "$path" | tr -d ' ')
        if [ "$lines" -gt "$line_limit" ]; then
            printf 'FAIL  %-28s %8d lines, limit %8d (over by %d)\n' "$label" "$lines" "$line_limit" $((lines - line_limit))
            return 1
        fi
        printf 'ok    %-28s %8d bytes, limit %8d · %d lines, limit %d\n' "$label" "$bytes" "$limit" "$lines" "$line_limit"
        return 0
    fi
    printf 'ok    %-28s %8d bytes, limit %8d\n' "$label" "$bytes" "$limit"
    return 0
}

selftest() {
    local dir rc=0
    dir="$(mktemp -d)" || { echo "SELFTEST: cannot make a scratch directory" >&2; return 1; }
    printf '%100s' '' > "$dir/at_limit"
    printf '%101s' '' > "$dir/over_limit"
    printf 'a\nb\nc\n' > "$dir/three_lines"

    check_row selftest-at-limit    "$dir/at_limit"    100 >/dev/null    || { echo "SELFTEST: a file AT its limit was failed" >&2; rc=1; }
    check_row selftest-over-limit  "$dir/over_limit"  100 >/dev/null    && { echo "SELFTEST: a file one byte OVER its limit was passed" >&2; rc=1; }
    check_row selftest-missing     "$dir/absent"      100 >/dev/null    && { echo "SELFTEST: a MISSING file was passed" >&2; rc=1; }
    check_row selftest-over-lines  "$dir/three_lines" 100 2 >/dev/null  && { echo "SELFTEST: a file OVER its line limit was passed" >&2; rc=1; }

    rm -rf "$dir"
    return $rc
}

if ! selftest; then
    echo "VERDICT: NO VERDICT — the self-test failed, so this check cannot be trusted to fail." >&2
    exit 2
fi
echo "self-test: at-limit passed, one-over failed, missing failed, over-lines failed"
[ "${1:-}" = "--selftest" ] && exit 0

if [ ! -f "$CENTRAL_DOCTRINE" ]; then
    echo "FAIL  central doctrine not found at $CENTRAL_DOCTRINE, so the overlay limit cannot be derived"
    echo "VERDICT: NOT MEASURED — the doctrine overlay's limit is undefined."
    exit 1
fi
DOCTRINE_LIMIT=$(wc -c < "$CENTRAL_DOCTRINE" | tr -d ' ')
[ "$DOCTRINE_LIMIT" -gt 25000 ] && DOCTRINE_LIMIT=25000

echo
echo "Measured against the limits in this script (post-cleanup sizes of 2026-11-07 in brackets):"
fails=0
#         label                        path                                                        bytes   lines   size after cleanup, headroom
check_row "doctrine overlay"           "$ROOT/.claude/doctrine-overlay.md"                         "$DOCTRINE_LIMIT" || fails=$((fails+1))  # state · [22_689] derived: central doctrine's size, capped at central's 25 KB ceiling
check_row "doctrine evidence"          "$ROOT/.claude/doctrine-evidence.md"                        100000  || fails=$((fails+1))  # state · [82_289] +22%: read only when a rule is disputed
check_row "CLAUDE.md"                  "$ROOT/CLAUDE.md"                                           20000   || fails=$((fails+1))  # state · [24_262] central's ceiling (v20, 2026-12-14): loaded every turn
check_row "MEMORY.md"                  "$MEMORY_INDEX"                                             8000 60 || fails=$((fails+1))  # state · [5_199, 40 lines] +54% / +50%: loaded every session
check_row "handoff overlay"            "$ROOT/.claude/skills/dual-agent-handoff/project-overlay.md" 62300  || fails=$((fails+1))  # state · [41_529] +20%: read on skill load; raised 2026-11-20 from 50000 to the condensed file (50_156) +5%: it took in the step rules routed from the doctrine overlay, so the total read per session fell; raised 2026-11-29 from 52700 to 55_657 +5% for the same reason: the doctrine overlay's split moved the bench rules here (that overlay fell from over its limit to 26.5 KB); raised 2026-12-01 from 58500 to 59_294 +5%: the bench's relay-timing rule and the seal's open-discovery step (crossing 176), each a step routed from a rule
check_row "skill-conventions"          "$ROOT/.claude/skill-conventions.md"                        32000   || fails=$((fails+1))  # state · [26_394] +21%: read on skill load
check_row "punch list"                 "$ROOT/DOCs/Plans/PUNCH-LIST.md"                            100000  || fails=$((fails+1))  # register · [555_130] central's ceiling (v20); the cut is deferred by Stephen 2026-12-14 to the 1.9.1 close-out, so this row reads over until then
check_row "run notes (fresh)"          "$ROOT/DOCs/Plans/SOCKET-SHMOO-RUN-NOTES.md"                4000    || fails=$((fails+1))  # log · [988] header only after a move-aside
check_row "hypothesis ledger (fresh)"  "$ROOT/DOCs/Analysis/HYPOTHESIS-LEDGER.md"                  48000   || fails=$((fails+1))  # state · [32_592] +47%: open hypotheses only
# Rows added 2026-12-10, when RECORD_LIMITS was first set; the bracket is that day's size.
check_row "symptom ledger (front S)"   "$ROOT/DOCs/Analysis/FRONT-S-SYMPTOM-LEDGER-2026-11-07.md"  225000  || fails=$((fails+1))  # state · [194_982] +15%: an open front's ledger, appended each crossing
check_row "run sheet (round 16)"       "$ROOT/DOCs/Plans/ROUND-16-RUN-SHEET.md"                    20000   || fails=$((fails+1))  # state · [17_125] +17%: re-cut for each round
check_row "rig state"                  "$ROOT/.claude/rig-state"                                   43000   || fails=$((fails+1))  # state · [37_183] +16%: read at every bench hand-over
check_row "candidates buffer"          "$ROOT/.claude/skill-evolution-candidates.md"               50000   || fails=$((fails+1))  # buffer · [490_035] central's ceiling (v20); over it after the 2026-12-14 triage because every entry left is live; deferred by Stephen 2026-12-14 ("yes A") until central's next sweep stamps entries
# Live plans, added 2026-12-14 at central's ceiling (v20). A live plan over it is cut at its work cycle's next boundary, not mid-cycle.
check_row "release charter (plan)"     "$ROOT/DOCs/Plans/V1.8.0-RELEASE-CHARTER.md"                100000  || fails=$((fails+1))  # state · [94_272] central's ceiling; holds the rulings, fix queue and blockers since the status file was folded (2026-12-14)
check_row "suite-essentials plan"      "$ROOT/DOCs/Plans/SUITE-ESSENTIALS-RETIREMENT-PLAN-2026-12-11.md" 100000 || fails=$((fails+1))  # state · [129_076] central's ceiling; over it mid-cycle, cut at the work cycle's next boundary

echo
if [ "$fails" -eq 0 ]; then
    echo "VERDICT: within limits — every governed file exists and is no larger than its limit."
    exit 0
fi
echo "VERDICT: OVER — $fails file(s) over their limit or not found. Shrink an over-limit file by its kind (header of this script); find a missing one and re-point its row. Both before the next front starts."
exit 1
