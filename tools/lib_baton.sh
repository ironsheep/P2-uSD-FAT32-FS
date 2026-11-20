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
#   baton_beat <message>      beat as ${BATON_HOLDER:-bench}; returns 0 always
#   BATON_SH                  override the baton.sh path (tests)

BATON_SH="${BATON_SH:-$HOME/.claude/skills/dual-agent-handoff/references/baton.sh}"
_BATON_WARNED=false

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
