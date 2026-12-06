#!/usr/bin/env bash
# lib_baton.sh -- the baton heartbeat, defined once.
#
# Sourced by run_regression.sh (one beat per suite) and run_test.sh (a beat every
# RT_BEAT_SECS while a run is in flight). Bash 3.2 clean.
#
# A heartbeat is wanted while a side holds the hand-off token: a long hardware run looks
# exactly like a crashed agent, and a blocked caller cannot beat for itself, so the long
# run reports its own liveness.
#
# No-op unless BATON_FILE is exported AND the token already exists -- this never creates
# custody, it only reports liveness for custody someone else took. Never fails its caller:
# a heartbeat problem is not a test result.
#
# NOT-CONFIGURED and REFUSED are different states wearing the same silence, and the second
# is the failure the heartbeat exists to prevent. baton.sh refuses a beat from a non-holder
# (correct -- beating for a token you do not hold forges liveness for the side that does),
# but swallowing that refusal means "forgot to `hold` first" reads exactly like "no token
# configured", and the run proceeds with ZERO heartbeats while nothing says so. So a refusal
# is warned about, once per process.
#
# NOT-CONFIGURED WHILE A CAMPAIGN'S TOKEN EXISTS is the third state, and the one a cold resume
# falls into: the exports do not persist between shells, so a session that never re-read where
# they are named runs every step with no heartbeat and nothing said. baton_check_configured,
# called where a runner starts on the hardware, warns once when BATON_FILE is unset and a token
# (.claude/baton-* other than its .conf files) exists in the tree this library sits in. A copy
# of this file outside that tree (pinned copies, test fixtures) finds no token and is silent.
#
#   baton_beat <message>      beat as ${BATON_HOLDER:-bench}; returns 0 always
#   baton_check_configured    warn once if a token exists and BATON_FILE is unset; returns 0
#   BATON_SH                  override the baton.sh path (tests)

BATON_SH="${BATON_SH:-$HOME/.claude/skills/dual-agent-handoff/references/baton.sh}"
_BATON_WARNED=false
_BATON_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"

baton_check_configured() {
    [[ -n "${BATON_FILE:-}" ]] && return 0
    [[ -n "${BATON_UNSET_WARNED:-}" ]] && return 0      # a parent runner (the sweep) already said so
    [[ -n "$_BATON_LIB_DIR" ]] || return 0
    local f
    for f in "$_BATON_LIB_DIR"/../.claude/baton-*; do
        [[ -f "$f" ]] || continue
        case "$f" in *.conf) continue ;; esac
        if [[ "$_BATON_WARNED" != true ]]; then
            echo -e "${YELLOW:-}  ⚠ baton: a token exists ($(basename "$f")) but BATON_FILE is not exported.${NC:-}"
            echo -e "${YELLOW:-}     This run will emit NO heartbeats. Export both first:${NC:-}"
            echo -e "${YELLOW:-}     export BATON_FILE=\"$(cd "$(dirname "$f")" && pwd)/$(basename "$f")\" BATON_HOLDER=<your side>${NC:-}"
            _BATON_WARNED=true
            export BATON_UNSET_WARNED=1                     # once per sweep, not again in each run it starts
        fi
        return 0
    done
    return 0
}

baton_beat() {
    [[ -n "${BATON_FILE:-}" && -f "$BATON_FILE" ]] || return 0    # not configured: silent, deliberate
    local holder="${BATON_HOLDER:-bench}"
    if ! "$BATON_SH" beat "$BATON_FILE" "$holder" "$1" >/dev/null 2>&1; then
        if [[ "$_BATON_WARNED" != true ]]; then
            echo -e "${YELLOW:-}  ⚠ baton: beat REFUSED — '${holder}' does not hold ${BATON_FILE}.${NC:-}"
            echo -e "${YELLOW:-}     This run will emit NO heartbeats. Take custody first:${NC:-}"
            echo -e "${YELLOW:-}     baton.sh hold --from <current holder, see baton.sh show> \"\$BATON_FILE\" ${holder} \"<doing>\"${NC:-}"
            _BATON_WARNED=true
        fi
    fi
    return 0
}
