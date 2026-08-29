#!/bin/sh
# baton_flip.sh -- project wrapper around central's baton-flip.sh.
#
# WHAT THIS ADDS, AND WHY IT IS A WRAPPER RATHER THAN A FORK.
# Central `references/baton-flip.sh` (skills v10) owns the publish guard: it refuses
# unless SOURCE_SHA_SCOPE is clean and nothing is staged anywhere, then execs
# `baton.sh hold`. That guard was PROMOTED FROM THIS PROJECT after the baton flipped
# twice with source staged but uncommitted -- so the logic that used to live here is
# now central's, and duplicating it would mean maintaining two copies of a rule only
# one of which gets fixed. Central says it outright: "A project needing further
# preconditions wraps THIS script rather than editing it."
#
# Two preconditions are genuinely local and stay here:
#
#   1. THE FOUR-SHA HANDOFF BANNER. The receiver verifies against these before
#      building, and the run sheet's first gate quotes the buildable SHA. Central
#      prints one SHA; this crossing needs four, split by scope.
#
#   2. THE BLANK-SHA REFUSAL below. It is not tied to any one cause of git failure
#      and outlives all of them -- see the paragraph after this list.
#
# THE dubious-ownership SHIM WAS REMOVED 2026-08-29, AND DO NOT PUT IT BACK.
# This script used to export GIT_CONFIG_COUNT/safe.directory for its own invocation,
# because the repo is a virtiofs bind mount whose ownership git distrusted; it struck
# three times on 2026-08-27, twice blanking the banner and once aborting the flip.
# That cause is now fixed AT THE IMAGE, not per-invocation: .devcontainer/Dockerfile
# runs `git config --system --add safe.directory '/workspaces/*'`, so /etc/gitconfig
# carries it in every container built from that image, and ~/.gitconfig (bind-mounted
# from the Mac) carries the same entry independently. Two sources, both durable, and
# the bench side never needed either. A per-invocation export on top of that is dead
# weight that hides which fix is actually load-bearing. If ownership ever breaks
# again the refusal below turns it into a loud stop rather than a blank banner --
# which is the outcome we want, and is why removing the shim costs nothing.
#
# A BLANK SHA IS WORSE THAN AN ERROR. A failed $(...) inside an echo argument is
# invisible to `set -e`, so the banner once printed "driver    :" with nothing after
# it and carried on. Each value is captured first and the flip REFUSES if any is
# empty. The `|| true` is REQUIRED, not sloppiness: `set -e` kills the script on a
# failing command substitution in an assignment, which would abort with a bare
# `fatal:` and no remedy. Verified by shimming `git log` to fail while `git status`
# succeeds -- the actual shape of the intermittent failure.
#
# Usage:  tools/baton_flip.sh <baton-file> <new-holder> "<doing text>"
set -e
BATON="${1:?usage: baton_flip.sh <baton-file> <holder> <doing>}"
HOLDER="${2:?}"
DOING="${3:?}"

GIT_TOPLEVEL="$(cd "$(dirname "$0")/.." && pwd)"

SCOPE="src/ diagnostic-tests/"
CENTRAL="$HOME/.claude/skills/dual-agent-handoff/references/baton-flip.sh"

[ -x "$CENTRAL" ] || {
    echo "REFUSING TO FLIP -- central baton-flip.sh not found or not executable:" >&2
    echo "  $CENTRAL" >&2
    echo "" >&2
    echo "This wrapper deliberately does NOT carry its own copy of the publish" >&2
    echo "guard. Install/repair the central skill set rather than forking it here." >&2
    exit 4
}

sha_buildable="$(git log -1 --format=%h -- $SCOPE 2>/dev/null || true)"
sha_head="$(git log -1 --format=%h 2>/dev/null || true)"
sha_driver="$(git log -1 --format=%h -- src/micro_sd_fat32_fs.spin2 2>/dev/null || true)"
sha_roster="$(git log -1 --format=%h -- src/regression-tests/ 2>/dev/null || true)"

for __pair in "buildable:$sha_buildable" "repo HEAD:$sha_head" "driver:$sha_driver" "roster:$sha_roster"; do
    if [ -z "${__pair#*:}" ]; then
        echo "REFUSING TO FLIP -- could not read the ${__pair%%:*} SHA from git." >&2
        echo "" >&2
        echo "Check that git can read this tree at all:" >&2
        echo "  git -C $GIT_TOPLEVEL log -1 --format=%h" >&2
        echo "" >&2
        echo "If that reports 'dubious ownership', the image-level safe.directory entry is" >&2
        echo "missing -- see .devcontainer/Dockerfile. Repair it there, not here: a" >&2
        echo "per-invocation export would fix this one script and leave every other gate" >&2
        echo "in the tree reading nothing." >&2
        echo "" >&2
        echo "A handoff banner with a blank SHA is worse than no banner: the receiver" >&2
        echo "verifies against it before building." >&2
        exit 3
    fi
done

echo "SHAs the receiver will see:"
echo "  buildable : $sha_buildable"
echo "  repo HEAD : $sha_head"
echo "  driver    : $sha_driver"
echo "  roster    : $sha_roster"

# Central owns the decision. It re-checks clean+staged and execs `baton.sh hold`;
# if it refuses, the banner above is informational and the exit code is central's.
exec "$CENTRAL" "$BATON" "$HOLDER" "$DOING" $SCOPE
